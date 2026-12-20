"""Second launch → running copy shows its window (services/single_instance)."""

import threading
import uuid

from services import single_instance as si


def _name():
  return f"omni_verte_test_{uuid.uuid4().hex}"


def test_second_launch_reaches_listener():
  name = _name()
  handle = si.create_show_event(name)
  assert handle
  fired = threading.Event()
  si.start_show_listener(handle, fired.set)

  assert si.signal_running_instance(name) is True
  assert fired.wait(2.0)


def test_launch_before_listener_is_not_lost():
  # A click during the slow startup: event set before anyone waits on it.
  name = _name()
  handle = si.create_show_event(name)
  assert si.signal_running_instance(name) is True

  fired = threading.Event()
  si.start_show_listener(handle, fired.set)
  assert fired.wait(2.0)


def test_each_launch_fires_again():
  name = _name()
  handle = si.create_show_event(name)
  count = 0
  hit = threading.Semaphore(0)

  def on_show():
    nonlocal count
    count += 1
    hit.release()

  si.start_show_listener(handle, on_show)
  for _ in range(3):
    assert si.signal_running_instance(name)
    assert hit.acquire(timeout=2.0)
  assert count == 3


def test_no_running_copy_returns_false():
  assert si.signal_running_instance(_name()) is False


def test_listener_survives_a_failing_callback():
  name = _name()
  handle = si.create_show_event(name)
  calls = []
  hit = threading.Semaphore(0)

  def on_show():
    calls.append(1)
    hit.release()
    if len(calls) == 1:
      raise RuntimeError("boom")

  si.start_show_listener(handle, on_show)
  si.signal_running_instance(name)
  assert hit.acquire(timeout=2.0)
  si.signal_running_instance(name)
  assert hit.acquire(timeout=2.0)
  assert len(calls) == 2
