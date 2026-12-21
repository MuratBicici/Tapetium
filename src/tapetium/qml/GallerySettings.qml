import QtQuick
import QtQuick.Dialogs
import Ium

Column {
    id: page
    readonly property var t: i18n.t
    readonly property var c: theme.colors
    readonly property var v: settings.values
    spacing: 14

    function addFolder() { folderDialog.open() }
    FolderDialog {
        id: folderDialog
        title: page.t.choose_folder
        onVisibleChanged: gallery.dialog(visible)
        onAccepted: gallery.addFolder(selectedFolder.toString())
    }
    SettingsGroup {
        title: page.t.folders
        Repeater {
            model: gallery.folders
            Rectangle {
                id: line
                required property var modelData
                width: parent.width; height: 44; radius: 14; color: page.c.base
                Icon { id: sign; name: "folder"; size: 18; x: 14; anchors.verticalCenter: parent.verticalCenter; color: page.c.muted }
                Label {
                    anchors { left: sign.right; leftMargin: 10; right: remove.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                    elide: Text.ElideMiddle; font.pixelSize: 13
                    text: line.modelData.path + (line.modelData.missing ? "  (" + page.t.missing + ")" : "")
                    color: line.modelData.missing ? page.c.accent2 : page.c.text
                }
                Pill { id: remove; icon: "close"; implicitHeight: 28; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } onClicked: gallery.removeFolder(line.modelData.path) }
            }
        }
        Pill { icon: "plus"; text: page.t.add_folder; onClicked: page.addFolder() }
    }

    SettingsGroup {  // the parts of the day
        title: page.t.day_parts
        SettingSwitch { key: "schedule"; text: page.t.schedule; hint: page.t.schedule_hint }
        Repeater {
            model: ["morning", "day", "evening", "night"]
            Rectangle {
                id: part
                required property string modelData
                required property int index
                readonly property int count: (gallery.parts[modelData] || []).length
                readonly property bool now: gallery.activePart === modelData
                property bool bad: false
                width: parent.width; height: 48; radius: 14; color: page.c.base
                border { width: 1; color: bad ? page.c.accent2 : now ? page.c.accent : "transparent" }
                opacity: page.v.schedule ? 1 : 0.6
                Icon { id: partIcon; name: part.modelData; x: 14; size: 20; color: part.now ? page.c.accent : page.c.muted; anchors.verticalCenter: parent.verticalCenter }
                Column {
                    anchors { left: partIcon.right; leftMargin: 12; verticalCenter: parent.verticalCenter }
                    Label { text: page.t[part.modelData] }
                    Label { dim: true; text: part.bad ? page.t.bad_time : part.count === 0 ? page.t.no_picture : part.count === 1 ? page.t.one_picture : page.t.pictures.replace("{0}", part.count) }
                }
                Rectangle {
                    anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                    width: 66; height: 32; radius: 10; color: page.c.surface
                    border { width: 1; color: time.activeFocus ? page.c.accent : page.c.border }
                    TextInput {
                        id: time
                        objectName: "time" + part.index
                        anchors.fill: parent
                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                        text: page.v.starts[part.index]
                        color: page.c.text; selectionColor: page.c.accent; selectedTextColor: page.c.base; selectByMouse: true
                        maximumLength: 5
                        font { family: "Segoe UI Variable"; pixelSize: 14; weight: Font.DemiBold }
                        validator: RegularExpressionValidator { regularExpression: /[0-9]{0,2}:?[0-9]{0,2}/ }
                        onActiveFocusChanged: if (activeFocus) selectAll(); else save()
                        Keys.onReturnPressed: save()
                        Keys.onEnterPressed: save()
                        function save() {
                            const digits = /^[0-9]{3,4}$/.test(text) ? text.slice(0, -2) + ":" + text.slice(-2) : text
                            part.bad = !gallery.setStart(part.index, digits)
                            if (part.bad) forget.restart()
                            text = Qt.binding(() => page.v.starts[part.index])
                        }
                    }
                }
                Timer { id: forget; interval: 2600; onTriggered: part.bad = false }
            }
        }
    }

    SharedSettings { width: parent.width }
}
