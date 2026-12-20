"""Single-instance "show me" handoff between two launches of the app.

A second launch (the pinned taskbar button, the Start-menu shortcut, a double
click on the exe while the app sits in the tray) must not just exit: like any
tray messenger, it should bring the running copy's window up. The running copy
owns a named auto-reset Win32 event and waits on it in a daemon thread; the
second launch opens that event, sets it and exits.

Pure ctypes, no Qt: the second launch never builds a QApplication, so it
exits as fast as the interpreter starts. The listener's callback runs on its
own thread — hand it something thread-safe (a Qt signal emit).
"""

from __future__ import annotations

import ctypes
import logging
import threading
from ctypes import wintypes
from typing import Callable

logger = logging.getLogger(__name__)

# Session-local like the mutex (no "Global\\" prefix): each logged-in user has
# their own running copy.
SHOW_EVENT_NAME = "omni_verte_show_window"

_EVENT_MODIFY_STATE = 0x0002
_INFINITE = 0xFFFFFFFF
_WAIT_OBJECT_0 = 0x00000000
_ASFW_ANY = -1

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_kernel32.OpenEventW.restype = wintypes.HANDLE
_kernel32.SetEvent.argtypes = [wintypes.HANDLE]
_kernel32.SetEvent.restype = wintypes.BOOL
_kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32.WaitForSingleObject.restype = wintypes.DWORD
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL


def create_show_event(name: str = SHOW_EVENT_NAME):
  """Create (in the first instance) the auto-reset, initially unset event.

  Call it right after taking the mutex, before the slow startup: a launch that
  arrives meanwhile sets the event, it stays set, and the listener shows the
  window as soon as it starts. Returns the handle, or None on failure.
  """
  handle = _kernel32.CreateEventW(None, False, False, name)
  if not handle:
    logger.warning(f"Could not create the show-window event (error {ctypes.get_last_error()})")
    return None
  return handle


def start_show_listener(handle, on_show: Callable[[], None]) -> threading.Thread | None:
  """Wait on the event in a daemon thread and call `on_show` each time it is set."""
  if not handle:
    return None

  def _loop():
    while True:
      result = _kernel32.WaitForSingleObject(handle, _INFINITE)
      if result != _WAIT_OBJECT_0:
        logger.warning(f"Show-window listener stopped (wait result {result:#x})")
        return
      logger.info("Another launch asked to show the window")
      try:
        on_show()
      except Exception:
        logger.exception("show-window request failed")

  thread = threading.Thread(target=_loop, name="show-window-listener", daemon=True)
  thread.start()
  return thread


def signal_running_instance(name: str = SHOW_EVENT_NAME) -> bool:
  """From a second launch: ask the running copy to show its window.

  Also lets that copy take the foreground — this process is the one the user
  just clicked, so it holds the right to grant it; without it Windows would
  only flash the running copy's taskbar button. Returns True if the event
  was set.
  """
  try:
    ctypes.windll.user32.AllowSetForegroundWindow(_ASFW_ANY)
  except Exception:
    pass
  handle = _kernel32.OpenEventW(_EVENT_MODIFY_STATE, False, name)
  if not handle:
    # The running copy is older than this handoff, or still before
    # create_show_event. Nothing to do but exit as before.
    return False
  try:
    return bool(_kernel32.SetEvent(handle))
  finally:
    _kernel32.CloseHandle(handle)
