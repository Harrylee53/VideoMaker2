# Bundled FFmpeg

To ship VideoMaker2 as a truly standalone executable, bundle an **FFmpeg** binary.

## Where to place it

Place an ffmpeg executable in one of:

- `vendor/ffmpeg/<platform>/ffmpeg` (Linux/macOS)
- `vendor/ffmpeg/<platform>/ffmpeg.exe` (Windows)

Where `<platform>` is `sys.platform` for the build machine, for example:

- `win32`
- `darwin`
- `linux`

You may also place it directly in `vendor/ffmpeg/ffmpeg(.exe)`.

## Runtime behavior

- The launcher searches for a bundled ffmpeg via `backend.utils.runtime.resolve_bundled_ffmpeg()`.
- If found, it sets:
  - `FFMPEG_BINARY`
  - `IMAGEIO_FFMPEG_EXE`
  - prepends the ffmpeg folder to `PATH`

This helps MoviePy / ffmpeg-python find ffmpeg when running from a single executable.
