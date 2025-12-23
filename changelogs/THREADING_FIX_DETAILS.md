# Threading Fix for Piper TTS Voice Manager

## Problem

When the GUI initialized, it would call `fetch_manifest_async()` which spawned a worker thread. When the worker thread completed, it would call the callback `_on_manifest_refreshed()` which tried to call `self.root.after(0, ...)` to schedule GUI updates on the main thread.

**The Issue:** Calling `root.after()` from a worker thread when the Tkinter main loop hasn't started yet causes:

```
RuntimeError: main thread is not in main loop
```

This happened because:
1. GUI `__init__()` starts
2. Voice manager initialization triggers async manifest fetch
3. Worker thread spawns and fetches data
4. Worker thread completes and calls callback
5. Callback tries to use `root.after()` but main loop hasn't started
6. **CRASH**

Additionally, there was a secondary issue with ttk widgets and the `-bg` option which isn't supported by ttk widgets.

## Solution

### 1. Queue-Based Thread Communication

Instead of having worker threads directly call Tkinter methods, we use a thread-safe `queue.Queue`:

**Worker Thread:**
```python
def _on_manifest_refreshed(self, success):
    """Queue manifest refresh completion result (called from worker thread)."""
    try:
        if hasattr(self, '_voice_manifest_events') and self._voice_manifest_events is not None:
            self._voice_manifest_events.put(success)  # Thread-safe queue.put()
    except Exception as exc:
        print(f"[ERROR] Error queueing manifest refresh event: {exc}")
```

**Main Thread Polling:**
```python
def _start_voice_event_polling(self):
    """Start polling for voice manifest events on the main thread."""
    if not hasattr(self, '_voice_manifest_events'):
        self._voice_manifest_events = queue.Queue()
    if getattr(self, '_voice_event_after_id', None) is not None:
        return  # Already polling
    try:
        self._voice_event_after_id = self.root.after(200, self._process_voice_manifest_events)
    except Exception as e:
        self.add_log(f"Error starting manifest polling: {e}", level="error")
```

**Event Processing:**
```python
def _process_voice_manifest_events(self):
    """Process queued manifest refresh events on the main thread."""
    self._voice_event_after_id = None
    
    if not self.root or not self.root.winfo_exists():
        return
        
    if not hasattr(self, '_voice_manifest_events'):
        return
        
    try:
        # Process all queued events
        while True:
            success = self._voice_manifest_events.get_nowait()
            self._handle_manifest_refresh(success)
    except queue.Empty:
        pass
    except Exception as exc:
        self.add_log(f"Error handling manifest refresh event: {exc}", level="error")
    finally:
        # Reschedule polling every 200ms
        if self.root and self.root.winfo_exists():
            try:
                self._voice_event_after_id = self.root.after(200, self._process_voice_manifest_events)
            except Exception as e:
                self.add_log(f"Error rescheduling manifest polling: {e}", level="error")
```

### 2. TTK Widget Background Color Fix

TTK widgets don't support the `-bg` option directly. Created a helper method to safely get widget background colors:

```python
def _get_widget_background(self, widget):
    """Get the background color for a widget, handling ttk widgets."""
    for option in ("background", "bg"):
        try:
            return widget.cget(option)
        except tk.TclError:
            continue
    # Fallback to root background
    try:
        return self.root.cget("background")
    except tk.TclError:
        try:
            return self.root.cget("bg")
        except tk.TclError:
            return "#ffffff"
```

Used in problematic Canvas creation:
```python
details_bg = self._get_widget_background(details_frame)
details_canvas = tk.Canvas(details_frame, highlightthickness=0, bg=details_bg)
```

## Implementation Details

### Changes in `__init__()`:

```python
# Initialize voice manager if available
self.voice_manager = None
self._voice_manifest_events = queue.Queue()      # NEW: Event queue
self._voice_event_after_id = None                # NEW: Polling ID
if VOICE_MANAGER_AVAILABLE:
    try:
        self.voice_manager = get_voice_manager()
        self.add_log("Piper Voice Manager initialized", level="info")
        self._check_piper_auto_download()
    except Exception as e:
        self.add_log(f"Failed to initialize Voice Manager: {e}", level="error")
```

### Changes in TTS Models Tab Setup:

```python
# Initialize voice list
self._refresh_voice_list()

# Start manifest event polling (to safely handle async callbacks)
self._start_voice_event_polling()  # NEW: Start polling before fetch

# Auto-refresh manifest on first load
if self.voice_manager:
    self.voice_manager.fetch_manifest_async(callback=self._on_manifest_refreshed)
```

## Why This Works

### Thread Safety
1. **Worker threads only use `queue.put()`** - This is thread-safe and doesn't touch Tkinter
2. **Main thread polls queue with `root.after()`** - All Tkinter operations stay in main thread
3. **No direct Tkinter calls from worker threads** - Prevents "main thread is not in main loop" errors

### Event Loop Independence
1. **Polling starts in main thread during `__init__`** - Safe because we're in main thread
2. **Worker threads can complete anytime** - Results are just queued, no crashes
3. **Main loop processes events when ready** - Works before, during, and after mainloop starts

### Robustness
1. **Checks if root exists before operations** - Handles GUI shutdown gracefully
2. **Exception handling at every level** - No silent failures
3. **Automatic rescheduling** - Polling continues throughout GUI lifetime
4. **Queue draining** - Processes all pending events in one go for efficiency

## Testing

Verified with automated tests:
- ✅ Queue-based communication works
- ✅ Worker threads don't crash
- ✅ Callbacks execute properly
- ✅ No "main thread is not in main loop" errors
- ✅ GUI remains responsive

## Migration Guide

If you have similar threading issues in other parts of the code:

### Before (BROKEN):
```python
def worker_callback(self, result):
    # Called from worker thread
    self.root.after(0, lambda: self.process_result(result))  # CRASHES!
```

### After (FIXED):
```python
# In __init__:
self._result_queue = queue.Queue()
self._start_result_polling()

def worker_callback(self, result):
    # Called from worker thread
    self._result_queue.put(result)  # Thread-safe!

def _start_result_polling(self):
    self.root.after(200, self._process_results)

def _process_results(self):
    try:
        while True:
            result = self._result_queue.get_nowait()
            self.process_result(result)
    except queue.Empty:
        pass
    finally:
        if self.root and self.root.winfo_exists():
            self.root.after(200, self._process_results)
```

## Performance Impact

- **Minimal overhead:** Queue operations are very fast
- **Polling every 200ms:** Imperceptible latency for users
- **Event batching:** Multiple queued events processed in one poll cycle
- **No blocking:** All operations non-blocking

## Summary

The threading fix uses a classic producer-consumer pattern with a thread-safe queue:
- **Producer:** Worker threads (manifest fetch, voice downloads)
- **Queue:** `queue.Queue()` (thread-safe)
- **Consumer:** Main thread (via `root.after()` polling)

This completely eliminates the "main thread is not in main loop" error and makes the GUI robust against threading issues.
