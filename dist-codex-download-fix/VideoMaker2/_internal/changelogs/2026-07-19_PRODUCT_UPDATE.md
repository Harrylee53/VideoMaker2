# Product update — 19 July 2026

This update focuses on making VideoMaker2 easier to understand, safer to configure, and much more practical for creating and publishing videos.

## A clearer workflow

- Reorganised the web app around **Setup → Create → Review → Publish**.
- Replaced the crowded navigation with five clear areas: **Create, Library, Publish, Assets, and Settings**.
- Added a lightweight dashboard that shows readiness, recent work, failures, and the next recommended action.
- Preserved older URLs with redirects so bookmarks continue to work.

## Publish workspace rebuilt

- Replaced the broken video picker with a file-explorer style library connected to the real video index.
- Added folders, search, sorting, ready-to-upload filtering, pagination, multi-select, and an in-place video preview.
- Kept selected videos and draft metadata when moving between Publish steps or refreshing the browser session.
- Consolidated selection, details, platform choice, queue progress, cancellation, and retry into one Publish workflow.
- Added platform-readiness checks before queueing so missing credentials are explained before a job starts.

## Platform connections simplified

- Removed duplicated video and queue controls from the Platforms screen.
- Rebuilt the screen around one connection card per platform with clear connected, saved, and needs-attention states.
- Added named account management with test, make-default, edit, and remove actions.
- Simplified credential forms and kept secret fields write-only; saved secrets are never loaded back into the browser.
- Added clearer guidance for Reddit, YouTube OAuth, TikTok sessions, Instagram, and Facebook setup.

## Settings made easier to use

- Replaced overlapping tab bars with one grouped Settings navigator.
- Split everyday settings, profiles, connections, and advanced system tools into distinct pages.
- Added a connection summary and a clearer profile manager.
- Moved logs, diagnostics, build, restart, shutdown, and other technical controls into **Advanced System**.
- Put destructive controls behind an explicit disclosure and confirmation flow.

## Reliability and performance

- Stabilised the generator launch path and improved errors when generation finishes without producing a video.
- Reduced repeated media probing by indexing generated videos and refreshing only new or changed files.
- Normalised upload API responses and persisted queue state so jobs survive backend restarts.
- Consolidated live progress around the shared WebSocket service with bounded polling fallback.
- Moved blocking diagnostics and system operations away from the main request loop.

## Security improvements

- Removed secrets from normal configuration responses and changed credential inputs to write-only handling.
- Added redacted setup and credential-status APIs that report only whether a connection is configured.
- Tightened ignored files and packaged application inputs so local credentials, caches, builds, and generated files are not bundled accidentally.
- Added repository-cleanup and verification tooling for removing historic credentials and generated artefacts before any future release.

## Still to come

- Continue polishing the Create form and video Review screen.
- Complete keyboard-only and mobile acceptance passes across the full workflow.
- Repair the remaining obsolete integration mocks without weakening production checks.
- Keep this product update at the top of the changelog as each user-visible milestone is completed.

