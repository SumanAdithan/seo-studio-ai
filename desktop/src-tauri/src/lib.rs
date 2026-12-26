//! The app shell: opens the window, starts the Python engine (`seo-studio api`) in the background and
//! tells the screens where it listens. The engine prints one line on start: {"port": 51234, "token": "..."}.
//! Everything else (reports, data, Google) lives in the engine; the screens talk to it over HTTP on 127.0.0.1.

use std::io::{BufRead, BufReader, Read};
use std::path::PathBuf;
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::{mpsc, Mutex};
use std::time::Duration;

use serde::{Deserialize, Serialize};
use tauri::menu::{Menu, MenuItem};
use tauri::tray::TrayIconBuilder;
use tauri::{AppHandle, Manager, RunEvent, State};

#[derive(Clone, Serialize, Deserialize)]
struct EngineInfo {
    port: u16,
    token: String,
}

#[derive(Default)]
struct Engine {
    child: Mutex<Option<Child>>,
    /// Held open while the engine should run: when it closes (app quits or crashes) the engine exits by itself.
    stdin: Mutex<Option<ChildStdin>>,
    info: Mutex<Option<EngineInfo>>,
    /// Only one start at a time (the screens may ask twice at once).
    starting: Mutex<()>,
}

/// App settings kept by the shell (the engine keeps everything else in its data folder).
#[derive(Default, Serialize, Deserialize)]
struct Settings {
    #[serde(rename = "dataHome", default)]
    data_home: Option<String>,
}

fn settings_file(app: &AppHandle) -> Option<PathBuf> {
    app.path().app_config_dir().ok().map(|d| d.join("settings.json"))
}

fn load_settings(app: &AppHandle) -> Settings {
    settings_file(app)
        .and_then(|f| std::fs::read_to_string(f).ok())
        .and_then(|t| serde_json::from_str(&t).ok())
        .unwrap_or_default()
}

fn save_settings(app: &AppHandle, s: &Settings) -> Result<(), String> {
    let file = settings_file(app).ok_or("no settings folder")?;
    if let Some(dir) = file.parent() {
        std::fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    }
    std::fs::write(file, serde_json::to_string_pretty(s).unwrap()).map_err(|e| e.to_string())
}

/// The engine program: the repo's .venv while developing, the bundled `seo-studio-engine` next to the app when installed.
fn engine_exe() -> Result<PathBuf, String> {
    let name = if cfg!(windows) { "seo-studio-engine.exe" } else { "seo-studio-engine" };
    if cfg!(debug_assertions) {
        let repo = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..").join("..");
        let venv = if cfg!(windows) { repo.join(".venv/Scripts/seo-studio.exe") } else { repo.join(".venv/bin/seo-studio") };
        if venv.exists() {
            return Ok(venv);
        }
    }
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let path = exe.parent().ok_or("no app folder")?.join(name);
    if path.exists() {
        Ok(path)
    } else {
        Err(format!("The engine was not found at {}", path.display()))
    }
}

fn engine_command(app: &AppHandle, args: &[&str]) -> Result<Command, String> {
    let mut cmd = Command::new(engine_exe()?);
    cmd.args(args);
    if let Some(home) = load_settings(app).data_home {
        cmd.env("SEO_STUDIO_HOME", home);
    }
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW: no black console box
    }
    Ok(cmd)
}

fn stop(engine: &Engine) {
    drop(engine.stdin.lock().unwrap().take());
    if let Some(mut child) = engine.child.lock().unwrap().take() {
        let _ = child.kill();
        let _ = child.wait();
    }
    *engine.info.lock().unwrap() = None;
}

fn start(app: &AppHandle, engine: &Engine) -> Result<EngineInfo, String> {
    let mut child = engine_command(app, &["api", "--exit-with-stdin"])?
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("Could not start the engine: {e}"))?;
    let stdout = child.stdout.take().ok_or("no engine output")?;
    let mut stderr = child.stderr.take().ok_or("no engine errors")?;
    let (tx, rx) = mpsc::channel();
    std::thread::spawn(move || {
        let mut line = String::new();
        let mut reader = BufReader::new(stdout);
        let _ = tx.send(reader.read_line(&mut line).map(|_| line));
        // keep reading so the engine never blocks on a full pipe
        let mut sink = String::new();
        while reader.read_line(&mut sink).unwrap_or(0) > 0 {
            sink.clear();
        }
    });
    match rx.recv_timeout(Duration::from_secs(60)) {
        Ok(Ok(line)) if !line.trim().is_empty() => {
            let info: EngineInfo = serde_json::from_str(line.trim()).map_err(|e| format!("Engine said: {line} ({e})"))?;
            std::thread::spawn(move || {
                let mut sink = Vec::new();
                let _ = stderr.read_to_end(&mut sink);
            });
            *engine.stdin.lock().unwrap() = child.stdin.take();
            *engine.child.lock().unwrap() = Some(child);
            *engine.info.lock().unwrap() = Some(info.clone());
            Ok(info)
        }
        _ => {
            let _ = child.kill();
            let mut err = String::new();
            let _ = stderr.read_to_string(&mut err);
            let last = err.lines().rev().find(|l| !l.trim().is_empty()).unwrap_or("no message");
            Err(format!("The engine stopped while starting: {last}"))
        }
    }
}

/// Where the engine listens; starts it on first use.
#[tauri::command]
async fn engine_info(app: AppHandle, engine: State<'_, Engine>) -> Result<EngineInfo, String> {
    let _one = engine.starting.lock().unwrap();
    if let Some(info) = engine.info.lock().unwrap().clone() {
        let alive = engine.child.lock().unwrap().as_mut().map(|c| c.try_wait().ok().flatten().is_none()).unwrap_or(false);
        if alive {
            return Ok(info);
        }
    }
    stop(&engine);
    start(&app, &engine)
}

#[tauri::command]
async fn restart_engine(app: AppHandle, engine: State<'_, Engine>) -> Result<EngineInfo, String> {
    let _one = engine.starting.lock().unwrap();
    stop(&engine);
    start(&app, &engine)
}

/// The data folder chosen in the app (None = the engine's default folder).
#[tauri::command]
fn get_data_home(app: AppHandle) -> Option<String> {
    load_settings(&app).data_home
}

#[tauri::command]
async fn set_data_home(app: AppHandle, engine: State<'_, Engine>, path: Option<String>) -> Result<EngineInfo, String> {
    save_settings(&app, &Settings { data_home: path })?;
    let _one = engine.starting.lock().unwrap();
    stop(&engine);
    start(&app, &engine)
}

/// Google sign-in: runs `seo-studio login`, which opens the browser and waits for the user.
#[tauri::command]
async fn google_login(app: AppHandle) -> Result<String, String> {
    let out = engine_command(&app, &["login"])?.output().map_err(|e| e.to_string())?;
    let text = format!("{}{}", String::from_utf8_lossy(&out.stdout), String::from_utf8_lossy(&out.stderr));
    if out.status.success() {
        Ok(text.trim().to_string())
    } else {
        Err(text.trim().lines().last().unwrap_or("Sign-in failed").to_string())
    }
}

pub fn run() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_window_state::Builder::default().build())
        .manage(Engine::default())
        .invoke_handler(tauri::generate_handler![engine_info, restart_engine, get_data_home, set_data_home, google_login])
        .setup(|app| {
            let open = MenuItem::with_id(app, "open", "Open SEO Studio", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open, &quit])?;
            // Some Linux desktops have no tray: the app still runs, just without the tray icon.
            if let Err(err) = TrayIconBuilder::new()
                .icon(app.default_window_icon().unwrap().clone())
                .tooltip("SEO Studio")
                .menu(&menu)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "open" => {
                        if let Some(w) = app.get_webview_window("main") {
                            let _ = w.unminimize();
                            let _ = w.show();
                            let _ = w.set_focus();
                        }
                    }
                    "quit" => app.exit(0),
                    _ => {}
                })
                .build(app) {
                eprintln!("No tray icon: {err}");
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building SEO Studio");

    app.run(|app, event| {
        if let RunEvent::Exit = event {
            stop(&app.state::<Engine>());
        }
    });
}
