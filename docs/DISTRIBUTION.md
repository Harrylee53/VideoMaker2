# VideoMaker2 Distribution (Single Executable)

This project supports bundling **VideoMaker2** (launcher + tkinter GUI + FastAPI backend + React frontend) into a **single executable** using **PyInstaller**.

> PyInstaller is not a cross-compiler. Build on the same OS you plan to distribute (Windows builds on Windows, etc.).

## What gets bundled

- `launcher.py` as the entry point
- Original tkinter GUI (`GUInew_optimized.py`)
- FastAPI backend (`backend/`)
- Built React frontend (Create React App build output)
- Project assets (fonts, changelogs, config templates)
- Optional: a bundled `ffmpeg` binary (recommended)

## Quick start (build locally)

### 1) Install Python dependencies

```bash
python -m venv .venv
source .venv/bin/activate  # (Windows: .venv\Scripts\activate)

pip install -r requirements.txt
pip install -r requirements-build.txt
```

### 2) Build the frontend

```bash
cd frontend
npm ci
npm run build
cd ..
```

This creates `frontend/build/`.

### 3) (Recommended) Provide an ffmpeg binary to bundle

Place `ffmpeg` in one of these locations:

- `vendor/ffmpeg/<platform>/ffmpeg` (Linux/macOS)
- `vendor/ffmpeg/<platform>/ffmpeg.exe` (Windows)

Where `<platform>` is typically one of:
- `win32`
- `darwin`
- `linux`

At runtime, the launcher sets `FFMPEG_BINARY` and `IMAGEIO_FFMPEG_EXE` if a bundled ffmpeg is found.

### 4) Build the executable

```bash
python build_executable.py --frontend --clean
```

Output will be in `dist/VideoMaker2/`. Keep the folder together and launch
`dist/VideoMaker2/VideoMaker2.exe`; the one-folder layout avoids re-extracting
the full application for every generated video.

On Windows, `Start VideoMaker2.cmd` launches that optimized build and opens the
web interface without requiring the user to find the executable manually.

## Running the executable

- Double-click the executable, or run from a terminal.
- You can also start directly in a mode:

```bash
VideoMaker2 --mode gui
VideoMaker2 --mode web --open-browser
VideoMaker2 --mode web --no-open-browser
```

## How the bundled web UI works

- The backend resolves the built frontend directory via `VIDEOMAKER2_FRONTEND_DIR`.
- In a bundled build, the React build is packaged under `frontend_build/` and served by FastAPI.
- SPA routing is supported (unknown routes fall back to `index.html`).

## Platform notes

### Windows

- Build on Windows.
- Recommended installers:
  - **NSIS** (script template in `installer/windows/VideoMaker2.nsi`)
  - Alternatively: Inno Setup / WiX
- Code signing is optional but recommended for reduced SmartScreen warnings.

### macOS

- Build on macOS.
- You can package the output into a `.app` and optionally a DMG.
- Code signing and notarization are recommended for public distribution.

### Linux

- Build on Linux.
- Distribute the single binary directly, or wrap it as an AppImage.

## Playwright browsers (uploads / credential automation)

The Python `playwright` package does **not** automatically include browser binaries.

If you need browser-driven upload/credential flows:

```bash
python -m playwright install chromium
```

For truly “no-setup” distribution you will likely want to ship Playwright browsers alongside the app (this increases bundle size significantly) or provide an in-app first-run download step.

## Troubleshooting

### "Frontend is blank" / 404s on refresh

- Ensure you built the frontend (`frontend/build/`).
- Ensure `VIDEOMAKER2_FRONTEND_DIR` points at a directory that contains `index.html`.

### "ffmpeg not found"

- Provide a bundled ffmpeg in `vendor/ffmpeg/...`.
- Or install ffmpeg system-wide and ensure it is on PATH.

### "Module not found" in a bundled build

- Add missing modules to `hiddenimports` in `pyinstaller_config.spec`.
- Rebuild with `python build_executable.py --clean`.
