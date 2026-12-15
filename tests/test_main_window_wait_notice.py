"""Result-card 'working' title: long inputs say how long the wait will be."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from i18n._en import STRINGS as EN
from services import text_operations
from services.config_store import Config
from services.ui_bridge import UIBridge
from ui.history_manager import HistoryManager
from ui.main_window import MainWindow


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp, appdata):
    win = MainWindow(
        ui_bridge=UIBridge(),
        history_manager=HistoryManager(),
        openai_client=None,
        config=Config(),
        icon_path=None,
    )
    yield win
    win.deleteLater()


def _start(window, chars: int) -> None:
    eta = text_operations.estimate_seconds(chars)
    window._result_state = ("working", "translation", {"eta_seconds": eta})
    window._repaint_result_title()


def _hint(window) -> str:
    return window.result_card.text_edit._multiline_placeholder


def test_short_text_keeps_default_hint(window):
    _start(window, 500)
    assert _hint(window) == EN["main.card.result.placeholder"]


def test_long_text_hint_carries_the_number_and_title_stays_short(window):
    eta = text_operations.estimate_seconds(26_000)
    _start(window, 26_000)
    assert f"{eta} s" in _hint(window)
    # Title must stay the short form — a long title was clipped and widened
    # the card.
    assert str(eta) not in window.result_card.title_label.text()


def test_hint_resets_after_the_operation(window):
    _start(window, 26_000)
    window._result_state = ("done", "translation", {})
    window._repaint_result_title()
    assert _hint(window) == EN["main.card.result.placeholder"]
