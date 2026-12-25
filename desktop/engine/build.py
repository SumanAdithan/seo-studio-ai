"""Build the engine as one program for the desktop app:  python desktop/engine/build.py

Output: desktop/src-tauri/binaries/seo-studio-engine-<rust target>.exe, the name Tauri's externalBin expects.
Run it with the repo's .venv (engine installed with `pip install -e .` plus pyinstaller)."""
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "src-tauri" / "binaries"


def target() -> str:
    try:
        host = subprocess.run(["rustc", "-vV"], capture_output=True, text=True, check=True).stdout
        return next(line.split(": ")[1] for line in host.splitlines() if line.startswith("host:"))
    except (OSError, subprocess.CalledProcessError, StopIteration):
        return {"win32": "x86_64-pc-windows-msvc", "darwin": "aarch64-apple-darwin"}.get(sys.platform, "x86_64-unknown-linux-gnu")


def main() -> None:
    work = HERE / "build"
    subprocess.run([
        sys.executable, "-m", "PyInstaller", str(HERE / "entry.py"),
        "--name", "seo-studio-engine", "--onefile", "--console", "--noconfirm", "--clean",
        "--distpath", str(work / "dist"), "--workpath", str(work / "work"), "--specpath", str(work),
        # imported lazily or by name, so PyInstaller can't see them
        "--collect-submodules", "seo_studio",
        "--hidden-import", "google_auth_oauthlib.flow",
        "--collect-data", "certifi",
        # not needed by the engine; keeps the file smaller
        "--exclude-module", "tkinter", "--exclude-module", "playwright",
    ], check=True)
    ext = ".exe" if sys.platform == "win32" else ""
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / f"seo-studio-engine-{target()}{ext}"
    shutil.copy2(work / "dist" / f"seo-studio-engine{ext}", dest)
    print(f"Built {dest} ({dest.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
