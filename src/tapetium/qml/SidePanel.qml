import QtQuick
import Ium

// Sheet on the right with the settings or the colours
Item {
    id: side
    property string page: ""
    property string last: "settings"
    property var item: null
    readonly property var c: theme.colors
    property real shown: page ? 1 : 0
    onPageChanged: { if (page) { last = page; pages.contentY = 0; holder.forceActiveFocus() } }
    signal closed()
    Behavior on shown { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
    visible: shown > 0

    MouseArea { anchors.fill: parent; enabled: side.page !== ""; onClicked: side.closed(); onWheel: w => w.accepted = true }
    Rectangle {
        width: 420; radius: 26
        anchors { top: parent.top; bottom: parent.bottom; margins: 16 }
        x: side.width - (width + 16) * side.shown
        opacity: side.shown
        color: side.c.base  // nothing of the gallery shines through its texts
        border { width: 1; color: side.c.border }
        MouseArea { anchors.fill: parent; onClicked: holder.forceActiveFocus(); onWheel: w => w.accepted = true }
        Label { id: title; x: 26; y: 22; text: i18n.t[side.last]; font.pixelSize: 24; font.weight: Font.Bold }
        Pill { icon: "close"; anchors { right: parent.right; top: parent.top; margins: 18 } onClicked: side.closed() }
        Edges { flick: pages }
        Flickable {
            id: pages
            anchors { fill: parent; topMargin: 72; bottomMargin: 14; leftMargin: 26; rightMargin: 26 }
            contentHeight: holder.height + 12; clip: true; boundsBehavior: Flickable.StopAtBounds
            FocusScope {
                id: holder
                width: pages.width; height: loader.height
                Loader {
                    id: loader
                    width: parent.width
                    active: side.shown > 0
                    sourceComponent: side.last === "colors" ? colorsPage : settingsPage
                }
            }
        }
    }
    Component { id: settingsPage; GallerySettings { width: holder.width } }
    Component { id: colorsPage; ColorsPage { width: holder.width; item: side.item } }
}
