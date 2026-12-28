import QtQuick
import QtQuick.Controls.Basic as B

B.Switch {
    id: root
    spacing: Theme.s3
    padding: 0
    hoverEnabled: true
    FocusWatch { id: focusWatch; target: root }
    // On the accent fill the ring would not be seen, so the colours are swapped under it.
    indicator: Rectangle {
        implicitWidth: 34
        implicitHeight: 18
        x: root.width - width
        y: (root.height - height) / 2
        radius: height / 2
        color: root.checked && !focusWatch.ringed ? Theme.accent : Theme.surface3
        border.width: focusWatch.ringed ? 2 : 1
        border.color: focusWatch.ringed || root.checked ? Theme.accent : Theme.borderStrong
        Rectangle {
            width: 12
            height: 12
            radius: 6
            y: 3
            x: root.checked ? parent.width - width - 3 : 3
            color: !root.checked ? Theme.textMuted : focusWatch.ringed ? Theme.accent : Theme.textOnAccent
            Behavior on x { NumberAnimation { duration: 120 } }
        }
    }
    contentItem: PLabel {
        text: root.text
        rightPadding: root.indicator.width + root.spacing
        wrapMode: Text.WordWrap
        elide: Text.ElideNone
    }
}
