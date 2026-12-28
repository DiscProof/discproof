"""Checkboxes, switches, combo boxes and icon buttons show their focus ring (eds-
austin/wingbeat#102) whenever they have the focus, unless a click gave it, and a switch to
another window and back changes neither. A ticked box or an on switch swaps its colours, so
the ring is seen on it too."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from conftest import wait_until

pytestmark = pytest.mark.ui

ACCENT = "#4c9aff"
NAMES = ["box", "ticked", "switch", "on", "combo", "icon"]

CONTROLS = b"""
import QtQuick
import DiscProof
Window {
    width: 600; height: 60; color: Theme.bg
    Row {
        x: 20; y: 10; spacing: 20  // clear of the pointer, which starts at 0, 0
        PCheckBox { objectName: "box" }
        PCheckBox { objectName: "ticked"; checked: true }
        PSwitch { objectName: "switch" }
        PSwitch { objectName: "on"; checked: true }
        PComboBox { objectName: "combo"; width: 90; model: ["x", "y"] }
        PIconButton { objectName: "icon"; iconName: "check" }
    }
}
"""


@pytest.fixture
def window(qapp: object) -> Iterator[Any]:
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle

    from discproof.app import QML_DIR, STYLE
    from discproof.ui.backend.theme import IconProvider

    QQuickStyle.setStyle(STYLE)
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(QML_DIR))
    icons = IconProvider()
    engine.addImageProvider("icon", icons)
    engine.loadData(CONTROLS)
    win: Any = engine.rootObjects()[0]
    win.show()
    win.requestActivate()
    wait_until(win.isActive)
    yield win
    win.close()


def _find(window: Any, name: str) -> Any:
    from PySide6.QtCore import QObject

    return window.findChild(QObject, name)


def _ringed(window: Any, name: str) -> bool:
    """Whether the control's top edge is a 2 px accent line with another colour under it."""
    from PySide6.QtCore import QPointF

    control = _find(window, name)
    drawn = control.property("indicator" if name in NAMES[:4] else "background")
    top = drawn.mapToScene(QPointF(drawn.width() / 2, 0)).toPoint()
    image = window.grabWindow()
    ratio = image.devicePixelRatio()
    edge = [
        image.pixelColor(int(top.x() * ratio), int((top.y() + y) * ratio)).name() for y in range(3)
    ]
    return edge[:2] == [ACCENT] * 2 and edge[2] != ACCENT


def _tab_to(window: Any, name: str) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    for _ in range(NAMES.index(name) + 1):
        QTest.keyClick(window, Qt.Key.Key_Tab)
    wait_until(lambda: _find(window, name).property("activeFocus"))


def _click(window: Any, name: str) -> None:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtTest import QTest

    control = _find(window, name)
    middle = control.mapToScene(QPointF(control.width() / 2, control.height() / 2)).toPoint()
    # Twice, so that a box or switch is as it was; on the combo box, to open and close its list.
    for _ in range(2):
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, middle)
    wait_until(lambda: _find(window, name).property("activeFocus"))


def _switch_windows(window: Any) -> None:
    from PySide6.QtGui import QWindow

    other = QWindow()
    other.show()
    other.requestActivate()
    wait_until(other.isActive)
    window.requestActivate()
    wait_until(window.isActive)
    other.close()


@pytest.mark.parametrize("name", NAMES)
def test_the_ring_shows_on_tab_and_outlasts_a_window_switch(window: Any, name: str) -> None:
    assert not _ringed(window, name)
    _tab_to(window, name)
    wait_until(lambda: _ringed(window, name))
    _switch_windows(window)
    wait_until(lambda: _find(window, name).property("activeFocus"))
    wait_until(lambda: _ringed(window, name))


@pytest.mark.parametrize("name", NAMES)
def test_a_click_shows_no_ring_even_after_a_window_switch(window: Any, name: str) -> None:
    _click(window, name)
    assert not _ringed(window, name)
    _switch_windows(window)
    assert not _ringed(window, name)


def test_focus_given_by_the_app_shows_the_ring(window: Any) -> None:
    _find(window, "ticked").forceActiveFocus()
    wait_until(lambda: _ringed(window, "ticked"))
