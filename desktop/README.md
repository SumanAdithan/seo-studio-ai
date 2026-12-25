# SEO Studio desktop app

A Windows and macOS app for the SEO Studio engine: dashboard with history charts, changes timeline,
reports, pages and settings. Dark theme. Everything stays on your computer.

```
desktop/
├─ src/          React + TypeScript screens (Vite)
│  ├─ pages/     Projects, Dashboard, Changes, Reports, Pages, Settings, Welcome (first-time setup)
│  ├─ components/ layout, charts (SVG), empty and problem states
│  └─ api.ts     talks to the engine over HTTP on 127.0.0.1 with its secret token
└─ src-tauri/    small Rust shell: window, tray icon, starts and stops the engine
```

## How it works

The app starts the Python engine (`seo-studio api --exit-with-stdin`) in the background. The engine
prints `{"port": ..., "token": ...}`; the screens call `http://127.0.0.1:<port>/api/...` with the header
`X-SEO-Studio-Token`. When the app closes, or crashes, the engine's input closes and it stops by itself.

The data folder is the engine's (`%APPDATA%\seo-studio` by default). Pick another one in
Settings → Data folder → Change, or on the welcome screen ("I already have a data folder"). The choice is
saved in the app's own settings file (`%APPDATA%\io.github.sumanadithan.seostudio\settings.json`).

## Develop

Needs Node 20+, Rust (stable) and the repo's Python `.venv` with the engine installed (`pip install -e .`
in the repo root). While developing, the app runs the engine from that `.venv`.

```
cd desktop
npm install
npm run app        # opens the app window with hot reload (tauri dev)
```

Only the screens, in a normal browser (handy for quick UI work):

```
seo-studio api --port 8765 --token dev       # terminal 1, in the repo root
npm run dev                                   # terminal 2, in desktop/
# open http://localhost:1420/?port=8765&token=dev
```

Checks: `npx tsc --noEmit -p .` and `npm run build`.

## Images

`src/assets/img/` holds small WebP copies of the illustrations. The large originals are not in this repo.
App icons in `src-tauri/icons/` are made with `npx tauri icon src-tauri/app-icon.png -o src-tauri/icons`.
