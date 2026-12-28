import QtQuick
import QtQuick.Controls.Basic as B

B.CheckBox {
    id: root
    spacing: Theme.s2
    padding: 0
    hoverEnabled: true
    FocusWatch { id: focusWatch; target: root }
    // On the accent fill the ring would not be seen, so the colours are swapped under it.
    indicator: Rectangle {
        implicitWidth: 16
        implicitHeight: 16
        x: root.leftPadding
        y: (root.height - height) / 2
        radius: Theme.radiusSm
        color: root.checked && !focusWatch.ringed ? Theme.accent : Theme.surface2
        border.width: focusWatch.ringed ? 2 : 1
        border.color: focusWatch.ringed || root.checked ? Theme.accent : Theme.borderStrong
        PIcon {
            anchors.centerIn: parent
            visible: root.checked
            name: "check"
            size: 12
            color: focusWatch.ringed ? Theme.accent : Theme.textOnAccent
        }
    }
    contentItem: PLabel {
        text: root.text
        leftPadding: root.indicator.width + (root.text ? root.spacing : 0)
        color: root.enabled ? Theme.text : Theme.textFaint
    }
}
