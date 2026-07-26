# BLACKBOXAI Project Reference - Reddit Video Maker Bot V0.4

Generated: After reading changelogs/docs (newest first via mod time). Last update: Recent OAuth/GUI/upload fixes.

## Project Summary (from docs/project_overview.md)
- **Core**: Reddit threads → TTS screenshots → vertical videos → multi-platform upload (YouTube/TikTok/IG/FB).
- **UIs**: launcher.py → GUI (`GUInew_optimized.py`), Web (FastAPI `backend/main.py` + React `frontend`).
- **CLI**: `main.py` - lazy-load pipeline (praw/moviepy/playwright).
- **Config**: Modular `config/*.toml` or legacy `config.toml`.
- **Key Modules**: `video_creation/`, `uploads/`, `TTS/`, `config/manager.py`.

## Backend API (backend/app.py - FastAPI)
- `/api/v1/videos`, `/uploads/queue`, `/config`, `/diagnostics`, `/logs`, `/changelogs`.
- WS: `/ws/status`, `/ws/logs`.
- Services wrap core logic, serve React at :8000.

## Frontend Pages (frontend/src/App.js - React)
- Dashboard, Upload, Queue, Settings (tabs: Gen/Creds/TTS/Adv), Logs, Changelog, Diagnostics.
- Full API/WS integration, drag-drop, bulk actions, themes.

## Recent Changes (Changelogs - Newest First)
### Upload/GUI (UPLOADS_TAB_REDESIGN_SUMMARY.md)
- GUI 1920x1080, scrollable.
- Compact platform cards, sortable video table (Filename/Size/Age/Status/Source), multi-source folders.
- Queue spacious.

### YouTube OAuth Fixes (Multiple)
- **SCOPE_DEBUGGING**: Detailed token/scope logs, troubleshooting.
- **PORT_CLEANUP**: SO_REUSEADDR + server_close() for retries.
- **HANG_FIX**: 10s timeouts, connection/browser closure detection, elapsed timing.

### Upload Manager (UPLOAD_FREEZE_RESTART_FIX_SUMMARY.md)
- `stop_workers()` clears queue, marks CANCELLED.
- `start_workers()` allows restart (clears old refs).
- Tests: stop/restart cycles.

### Threading/Piper (THREADING_FIX_DETAILS.md, TICKET_SUMMARY.md)
- Queue-based worker→main comms (`queue.Queue` + `root.after(200ms)` poll).
- Fixes 'main thread not in main loop'.
- Piper config persistence: Direct module save + preservation.

### Backend/Frontend (API_INTEGRATION_SUMMARY.md, BACKEND_IMPLEMENTATION_SUMMARY.md)
- Full React+FastAPI: Dashboard stats/WS logs, Upload DnD, Queue bulk/filter, Settings tabs/creds, etc.
- ChangelogService/API routes.

### Open Tasks (UI_LAYOUT_FIX_TASKS.md)
- Config tab: Fix scrollable area height (flexbox, min top space).

## Commands
```
python launcher.py          # Menu: GUI/Web
python main.py --enable-uploads  # CLI gen+upload
python GUInew_optimized.py # GUI
python -m backend.main     # API :8000
```

## Status
- Production-ready v3.3.0.
- Healthy: Tests, diagnostics, docs.
- Focus: Upload robustness, OAuth, GUI polish.

**Reference for future tasks/edits. Update as needed.**

