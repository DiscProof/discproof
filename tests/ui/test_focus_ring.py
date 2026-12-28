"""A focused primary button shows it (eds-austin/wingbeat#102): the accent ring is set off from
the accent fill by a dark gap, and is still there after a switch to another window and back."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from conftest import wait_until

pytestmark = pytest.mark.ui

ACCENT = "#4c9aff"
GAP = "#0b0e12"
RINGED = [ACCENT] * 2 + [GAP] * 2 + [ACCENT] * 2

BUTTONS = b"""
import QtQuick
import DiscProof
Window {
    width: 300; height: 60; color: Theme.bg
    Row {
        x: 20; y: 10; spacing: 10  // clear of the pointer, which starts at 0, 0
        PButton { objectName: "primary"; variant: "primary"; text: "Rip" }
        PButton { objectName: "secondary"; text: "Eject" }
    }
}
"""


@pytest.fixture
def window(qapp: object) -> Iterator[Any]:
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle

    from discproof.app import QML_DIR, STYLE

    QQuickStyle.setStyle(STYLE)
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(QML_DIR))
    engine.loadData(BUTTONS)
    win: Any = engine.rootObjects()[0]
    win.show()
    win.requestActivate()
    wait_until(win.isActive)
    yield win
    win.close()


def _press_tab(window: Any) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    QTest.keyClick(window, Qt.Key.Key_Tab)


def _left_edge(window: Any, name: str) -> list[str]:
    """The colours of the button's first six pixels, half-way down its left side."""
    from PySide6.QtCore import QObject, QPointF

    button = window.findChild(QObject, name)
    corner = button.mapToScene(QPointF(0, button.height() / 2)).toPoint()
    image = window.grabWindow()
    ratio = image.devicePixelRatio()
    return [
        image.pixelColor(int((corner.x() + x) * ratio), int(corner.y() * ratio)).name()
        for x in range(6)
    ]


def test_a_focused_primary_button_has_a_ring_set_off_from_its_fill(window: Any) -> None:
    wait_until(lambda: _left_edge(window, "primary") == [ACCENT] * 6)
    _press_tab(window)
    wait_until(lambda: _left_edge(window, "primary") == RINGED)
    _press_tab(window)
    wait_until(lambda: _left_edge(window, "primary") == [ACCENT] * 6)
    wait_until(lambda: _left_edge(window, "secondary")[:2] == [ACCENT] * 2)


def test_the_ring_is_still_there_on_coming_back_to_the_window(window: Any) -> None:
    from PySide6.QtGui import QWindow

    _press_tab(window)
    _press_tab(window)
    # A secondary button reached with Tab: it had a ring before, but lost it here.
    wait_until(lambda: _left_edge(window, "secondary")[:2] == [ACCENT] * 2)
    other = QWindow()
    other.show()
    other.requestActivate()
    wait_until(other.isActive)
    wait_until(lambda: window.activeFocusItem() is None or not window.isActive())
    window.requestActivate()
    wait_until(window.isActive)
    wait_until(lambda: _left_edge(window, "secondary")[:2] == [ACCENT] * 2)
    other.close()
