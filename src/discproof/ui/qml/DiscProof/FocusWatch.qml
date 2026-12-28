// Says when a control that a click also focuses should show its focus ring: whenever it has
// the focus, unless a click gave it. Not visualFocus: that goes false when the window is
// activated, at launch or on coming back to it. Here that changes nothing, and neither does
// closing the control's own popup.
import QtQuick

Connections {
    property bool clicked: false
    readonly property bool ringed: target.activeFocus && !clicked

    function look() {
        if (!target.activeFocus || target.focusReason === Qt.ActiveWindowFocusReason
                || target.focusReason === Qt.PopupFocusReason)
            return
        clicked = target.focusReason === Qt.MouseFocusReason
    }
    function onActiveFocusChanged() { look() }
    function onFocusReasonChanged() { look() }
}
