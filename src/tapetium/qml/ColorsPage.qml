import QtQuick
import QtQuick.Dialogs
import Ium

Column {
    id: page
    readonly property var t: i18n.t
    readonly property var c: theme.colors
    readonly property var v: settings.values
    property var item: null
    property var sampled: theme.colors
    property string message: ""
    property string said: ""
    spacing: 22

    function say(text) { message = text; fade.restart() }
    readonly property var kind: gallery.formats.find(f => f.id === v.live_format) || gallery.formats[0]
    function look() { if (item) gallery.preview(item.path) }
    onItemChanged: settle.restart()
    Component.onCompleted: look()
    Timer { id: settle; interval: 180; onTriggered: page.look() }
    Timer { id: fade; interval: 1800; onTriggered: page.message = "" }
    Connections { target: gallery; function onPreviewChanged(path, colors) { if (page.item && page.item.path === path) page.sampled = colors } }

    component Saver: FileDialog {
        fileMode: FileDialog.SaveFile
        defaultSuffix: page.kind.suffix
        nameFilters: [page.kind.name + " (*." + page.kind.suffix + ")"]
        onVisibleChanged: gallery.dialog(visible)
    }
    Saver {
        id: saveDialog
        title: page.t.save
        onAccepted: page.say(gallery.savePalette(page.sampled, page.kind.id, page.item ? page.item.title : "", selectedFile.toString()) ? page.t.saved : page.t.save_failed)
    }
    Saver { id: liveDialog; title: page.t.live; onAccepted: settings.write("live_file", gallery.localPath(selectedFile.toString())) }

    Label { dim: true; width: parent.width; wrapMode: Text.Wrap; text: page.t.colors_hint }
    Grid {
        columns: 2; spacing: 10; width: parent.width
        Repeater {
            model: ["accent", "accent2", "text", "muted", "border", "hover", "surface", "base"]
            Rectangle {
                id: swatch
                required property string modelData
                readonly property string value: page.sampled[modelData]
                readonly property color ink: Qt.color(value).hslLightness > 0.5 ? "#101010" : "#f4f4f4"
                width: (page.width - 10) / 2; height: 62; radius: 16
                color: value
                border { width: 1; color: page.c.border }
                scale: tap.pressed ? 0.96 : 1
                Behavior on color { ColorAnimation { duration: 260 } }
                Behavior on scale { NumberAnimation { duration: 120 } }
                Column {
                    x: 14; anchors.verticalCenter: parent.verticalCenter
                    Label { text: page.said === swatch.modelData ? page.t.copied : page.t[swatch.modelData]; color: swatch.ink }
                    Label { text: swatch.value; color: swatch.ink; font.pixelSize: 12; opacity: 0.85 }
                }
                MouseArea { id: tap; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { gallery.copyText(swatch.value); page.said = swatch.modelData; unsay.restart() } }
            }
        }
        Timer { id: unsay; interval: 1200; onTriggered: page.said = "" }
    }
    Column {
        width: parent.width; spacing: 10
        Label { text: page.t.format; color: page.c.accent; font.pixelSize: 13 }
        Flow {
            width: parent.width; spacing: 8
            Repeater {
                model: gallery.formats
                Pill { required property var modelData; text: modelData.name; on: page.kind.id === modelData.id; onClicked: settings.write("live_format", modelData.id) }
            }
        }
        Row {
            spacing: 8
            Pill { strong: true; text: page.t.copy; onClicked: { gallery.copyPalette(page.sampled, page.kind.id, page.item ? page.item.title : ""); page.say(page.t.copied) } }
            Pill { text: page.t.save; onClicked: saveDialog.open() }
            Label { text: page.message; anchors.verticalCenter: parent.verticalCenter; color: page.c.muted }
        }
    }
    Column {
        width: parent.width; spacing: 8
        Label { text: page.t.live; color: page.c.accent; font.pixelSize: 13 }
        Label { dim: true; width: parent.width; wrapMode: Text.Wrap; text: page.t.live_hint }
        Label { visible: page.v.live_file !== ""; width: parent.width; elide: Text.ElideMiddle; text: page.v.live_file; font.pixelSize: 13 }
        Row {
            spacing: 8
            Pill { icon: "folder"; text: page.t.live_choose; onClicked: liveDialog.open() }
            Pill { visible: page.v.live_file !== ""; text: page.t.live_stop; onClicked: settings.write("live_file", "") }
        }
    }
}
