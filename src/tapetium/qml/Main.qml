import QtQuick
import QtQuick.Effects
import QtQuick.Dialogs
import Ium

Item {
    id: root

    readonly property var t: i18n.t
    readonly property var c: theme.colors
    readonly property real cardW: Math.min(340, width * 0.2)
    readonly property real cardH: cardW * 9 / 16
    readonly property real small: 0.70                      // size of the cards that are not selected
    readonly property real spacing: cardW * small + 16
    readonly property real bottomGap: 58
    readonly property string uiFont: "Segoe UI Variable"
    readonly property var dayParts: ["morning", "day", "evening", "night"]

    property var shownItems: []
    property string tab: ""                                 // "" all, "*" favourites, otherwise a folder
    property int selected: 0
    property real position: 0                               // follows `selected` on a spring
    property real speed: 0
    property bool active: false
    property bool applying: false
    property real curtain: 0                                // opacity of the whole window
    property real chrome: 0                                 // cards, tabs and texts
    property real arrival: 0                                // cards coming up, 0 to 1
    property real breath: 1.035                             // slight zoom of the scene
    property bool showFps: false
    property string panel: ""
    property int copyTick: 0
    property string notice: ""
    readonly property var item: shownItems.length ? shownItems[Math.min(selected, shownItems.length - 1)] : null
    readonly property bool firstRun: gallery.folders.length === 0

    function faded(hex, a) { const q = Qt.color(hex); return Qt.rgba(q.r, q.g, q.b, a) }
    function limit(v, a, b) { return Math.max(a, Math.min(b, v)) }

    readonly property var tabs: {
        const names = []
        for (const i of gallery.items) if (i.tab && names.indexOf(i.tab) < 0) names.push(i.tab)
        return [{ id: "", name: t.all }, { id: "*", name: t.favorites }].concat(names.map(n => ({ id: "/" + n, name: n })))
    }

    function filter(path) {
        if (tab.startsWith("/") && !gallery.items.some(i => "/" + i.tab === tab)) tab = ""
        const list = gallery.items.filter(i => tab === "" || (tab === "*" ? gallery.isFavorite(i.path) : "/" + i.tab === tab))
        const at = list.findIndex(i => i.path === path)
        shownItems = list
        selected = at < 0 ? 0 : at
        position = selected; speed = 0
        showScene(true)
    }
    function select(i) {
        if (!shownItems.length || applying) return
        const next = limit(i, 0, shownItems.length - 1)
        if (next === selected) return
        selected = next
        spring.running = true
        showScene(false)
    }
    function chooseTab(id) {
        if (id === tab || applying) return
        const path = item ? item.path : ""
        tab = id
        filter(path)
        cardsArrive.restart()
    }
    function say(text) { notice = text; noticeEnd.restart() }
    Timer { id: noticeEnd; interval: 2600; onTriggered: root.notice = "" }

    // --- called by the window ---
    function prepare() {
        opening.stop(); openWait.stop(); closing.stop(); applyMove.stop(); reveal.stop(); guard.stop()
        curtain = 0; chrome = 0; arrival = 0; applying = false; active = true; panel = ""; notice = ""
        forceActiveFocus()
    }
    function dismiss() {
        if (!active || applying) return
        active = false
        opening.stop(); openWait.stop(); closing.restart()
    }
    function focusLost() { if (active && !applying && curtain > 0.95) dismiss() }

    function apply() {
        if (!item || applying || !active || gallery.broken(item.path)) return
        applying = true
        panel = ""
        spring.running = false
        opening.stop()
        curtain = 1
        applyMove.restart()
        gallery.apply(item.path)
        guard.restart()
    }

    // Opens as soon as the picture is ready, after 250 ms at the latest
    Timer { id: openWait; interval: 250; onTriggered: if (root.active) opening.restart() }
    function tryOpening() {
        if (openWait.running && item && layers.itemAt(front).ready) { openWait.stop(); opening.restart() }
    }

    ParallelAnimation {
        id: opening
        NumberAnimation { target: root; property: "curtain"; to: 1; duration: 220; easing.type: Easing.OutCubic }
        NumberAnimation { target: root; property: "chrome"; to: 1; duration: 380; easing.type: Easing.OutCubic }
        NumberAnimation { target: root; property: "breath"; from: 1.0; to: 1.035; duration: 900; easing.type: Easing.OutCubic }
        NumberAnimation { target: root; property: "arrival"; from: 0; to: 1; duration: 720 }
    }
    NumberAnimation { id: cardsArrive; target: root; property: "arrival"; from: 0.15; to: 1; duration: 560 }
    SequentialAnimation {
        id: closing
        ParallelAnimation {
            NumberAnimation { target: root; property: "chrome"; to: 0; duration: 160; easing.type: Easing.InCubic }
            NumberAnimation { target: root; property: "curtain"; to: 0; duration: 240; easing.type: Easing.InOutCubic }
        }
        ScriptAction { script: root.finish() }
    }
    // After choosing, the controls go down and the picture settles exactly where the wallpaper will be
    ParallelAnimation {
        id: applyMove
        NumberAnimation { target: root; property: "chrome"; to: 0; duration: 300; easing.type: Easing.InCubic }
        NumberAnimation { target: root; property: "breath"; to: 1.0; duration: 520; easing.type: Easing.InOutCubic }
    }
    SequentialAnimation {
        id: reveal
        PauseAnimation { duration: 950 }                    // Windows fades its own wallpaper underneath
        NumberAnimation { target: root; property: "curtain"; to: 0; duration: 520; easing.type: Easing.InOutCubic }
        ScriptAction { script: { root.active = false; root.finish() } }
    }
    Timer { id: guard; interval: 6000; onTriggered: if (!reveal.running) reveal.restart() }

    function finish() {
        applying = false
        panel = ""
        spring.running = false
        for (let i = 0; i < layers.count; i++) layers.itemAt(i).clear()
        shownItems = []
        gallery.close()
    }

    Connections {
        target: gallery
        function onOpened(path) {
            if (root.tab === "*" && !gallery.items.some(i => gallery.isFavorite(i.path))) root.tab = ""
            root.filter(path)
            if (path && root.item && root.item.path !== path) { root.tab = ""; root.filter(path) }
            openWait.restart()
            root.tryOpening()
        }
        function onItemsChanged() {
            if (!root.active || root.applying) return
            root.filter(root.item ? root.item.path : gallery.current())
        }
        function onApplied(path, ok) {
            if (!root.applying) return
            guard.stop()
            if (ok) { reveal.restart(); return }
            root.applying = false                           // back to the gallery, with the reason
            opening.restart()
            root.say(root.t.failed)
        }
        function onCopyReady(path, card, scene) { root.copyTick++; if (root.item && root.item.path === path) root.tryOpening() }
        function onFavoriteChanged(path, on) {
            if (root.tab !== "*" || on || !root.active) return
            const near = root.shownItems[root.selected + 1] || root.shownItems[root.selected - 1]
            root.filter(near ? near.path : "")
        }
    }

    // Critically damped spring. It uses the real time of every frame, so the motion
    // is the same at 60 Hz and 240 Hz, only smoother on the faster screen.
    FrameAnimation {
        id: spring
        running: false
        onTriggered: {
            const dt = Math.min(frameTime, 0.05), w = 15
            const x = root.position - root.selected, e = Math.exp(-w * dt), k = (root.speed + w * x) * dt
            root.speed = (root.speed - w * k) * e
            root.position = root.selected + (x + k) * e
            if (Math.abs(root.position - root.selected) < 0.0005 && Math.abs(root.speed) < 0.005) {
                root.position = root.selected; root.speed = 0; running = false
            }
        }
    }

    opacity: curtain
    layer.enabled: curtain > 0 && curtain < 1               // fade as one picture

    // --- SCENE: the selected picture fills the screen ---
    Rectangle { anchors.fill: parent; color: root.c.base }

    property int front: 0
    property int order: 1
    function showScene(now) {
        if (!item) { for (let i = 0; i < layers.count; i++) layers.itemAt(i).clear(); return }
        if (layers.itemAt(front).item && layers.itemAt(front).item.path === item.path && layers.itemAt(front).opacity > 0) { layers.itemAt(front).item = item; return }
        // Never touch the layer that covers the screen right now, or fast browsing would show a hole
        let base = -1
        for (let i = 0; i < layers.count; i++) {
            const a = layers.itemAt(i)
            if (a.opacity >= 1 && a.ready && (base < 0 || a.z > layers.itemAt(base).z)) base = i
        }
        let free = -1
        for (let i = 0; i < layers.count; i++)
            if (i !== base && (free < 0 || layers.itemAt(i).z < layers.itemAt(free).z)) free = i
        front = free
        order += 1
        layers.itemAt(front).show(item, order, now)
    }

    Item {
        id: stage
        anchors.fill: parent
        clip: true
        Repeater {
            id: layers
            model: 4
            Item {
                id: layerItem
                required property int index
                property var item: null
                readonly property bool ready: picture.status === Image.Ready
                onReadyChanged: if (ready) { if (index === root.front) root.tryOpening(); appearIfReady() }
                width: stage.width; height: stage.height
                opacity: 0
                scale: root.breath
                // Like "Fill" in Windows: centred, and a third of what does not fit is cut at the top
                readonly property real ratio: ready ? Math.max(width / picture.implicitWidth, height / picture.implicitHeight) : 1
                function show(next, order, now) {
                    appear.stop()
                    item = next; z = order; opacity = 0
                    picture.source = gallery.scene(next.path)
                    gallery.prepare(next, 100)
                    if (now && ready) opacity = 1
                    else appearIfReady()
                }
                function appearIfReady() { if (item && opacity === 0 && !appear.running && ready) appear.restart() }
                function clear() { appear.stop(); opacity = 0; picture.source = ""; item = null }
                NumberAnimation { id: appear; target: layerItem; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic }
                Image {
                    id: picture
                    width: layerItem.ready ? implicitWidth * layerItem.ratio : 0; height: layerItem.ready ? implicitHeight * layerItem.ratio : 0
                    x: (layerItem.width - width) / 2; y: (layerItem.height - height) / 3
                    asynchronous: true; cache: true; smooth: true
                }
                Connections {
                    target: gallery
                    function onCopyReady(path, card, scene) { if (layerItem.item && layerItem.item.path === path) picture.source = scene }
                }
            }
        }
    }

    // The neighbours are loaded ahead, so they appear at once
    Repeater {
        model: [1, -1, 2, -2]
        Image {
            required property int modelData
            readonly property var near: root.shownItems[root.selected + modelData]
            visible: false; asynchronous: true; cache: true
            source: root.active && root.copyTick >= 0 && near ? gallery.scene(near.path) : ""
        }
    }

    // Dark theme colour behind the texts
    Rectangle {
        anchors { left: parent.left; right: parent.right; top: parent.top }
        height: parent.height * 0.2; opacity: root.chrome
        gradient: Gradient {
            GradientStop { position: 0; color: root.faded(root.c.base, 0.72) }
            GradientStop { position: 1; color: root.faded(root.c.base, 0) }
        }
    }
    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: parent.height * 0.60; opacity: root.chrome
        gradient: Gradient {
            GradientStop { position: 0; color: root.faded(root.c.base, 0) }
            GradientStop { position: 0.5; color: root.faded(root.c.base, theme.light ? 0.74 : 0.68) }  // enough under the title on the lightest and the darkest picture
            GradientStop { position: 1; color: root.faded(root.c.base, 0.94) }
        }
    }

    MouseArea {
        anchors.fill: parent
        onDoubleClicked: root.apply()
        property real rest: 0
        onWheel: w => {
            rest += w.angleDelta.y !== 0 ? w.angleDelta.y : w.angleDelta.x
            const steps = Math.trunc(rest / 120)
            if (steps) { rest -= steps * 120; root.select(root.selected - steps) }
        }
    }

    // --- TABS ---
    Item {
        id: tabMask
        width: tabBar.width; height: tabBar.height; visible: false; layer.enabled: tabBar.longer
        readonly property real soft: Math.min(0.2, 56 / Math.max(1, width))
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 1 - Math.min(1, tabBar.contentX / 24)) }
                GradientStop { position: tabMask.soft; color: "white" }
                GradientStop { position: 1 - tabMask.soft; color: "white" }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 1 - Math.max(0, Math.min(1, (tabBar.contentWidth - tabBar.width - tabBar.contentX) / 24))) }
            }
        }
    }
    Flickable {
        id: tabBar
        visible: gallery.items.length > 0
        function whole(n) { return Math.round(n * Screen.devicePixelRatio) / Screen.devicePixelRatio }  // on whole pixels, or the layer below is blurred
        readonly property real room: whole(root.width - 2 * 130)
        readonly property bool longer: tabRow.width > room
        width: Math.min(room, tabRow.width); height: 40
        contentWidth: tabRow.width; clip: longer; boundsBehavior: Flickable.StopAtBounds
        x: whole((parent.width - width) / 2)
        // With more folders than fit, the row melts away at the side where it goes on
        layer.enabled: longer
        layer.effect: MultiEffect { maskEnabled: true; maskSource: tabMask; maskThresholdMin: 0.5; maskSpreadAtMin: 1 }
        y: 28 - (1 - root.chrome) * 26
        opacity: root.chrome
        Behavior on contentX { enabled: !tabBar.moving; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        Row {
            id: tabRow
            y: 2; spacing: 8
            Repeater {
                model: root.tabs
                Pill {
                    required property var modelData
                    text: modelData.name; icon: modelData.id === "*" ? "heart" : ""
                    on: root.tab === modelData.id
                    onOnChanged: if (on) tabBar.contentX = tabBar.whole(root.limit(x + width / 2 - tabBar.width / 2, 0, Math.max(0, tabBar.contentWidth - tabBar.width)))
                    onClicked: root.chooseTab(modelData.id)
                }
            }
        }
    }
    Row {
        anchors { right: parent.right; rightMargin: 28 }
        y: 30 - (1 - root.chrome) * 26
        opacity: root.chrome; spacing: 8
        Pill { objectName: "colorsButton"; icon: "colors"; visible: root.item !== null; onClicked: root.panel = "colors" }
        Pill { objectName: "settingsButton"; icon: "settings"; onClicked: root.panel = "settings" }
    }

    // --- TITLE ---
    Column {
        id: heading
        anchors.horizontalCenter: parent.horizontalCenter
        y: (root.item ? root.height - root.bottomGap - root.cardH - 34 : root.height * 0.5 + height / 2) - height + (1 - root.chrome) * 30
        opacity: root.chrome
        spacing: 2
        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.item ? (root.item.group || root.item.tab) : ""; visible: text !== ""
            color: theme.light ? root.c.text : Qt.tint(root.c.text, root.faded(root.c.accent, 0.45)); opacity: theme.light ? 0.8 : 1   // the plain accent is lost on some pictures
        }
        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(implicitWidth, root.width * 0.7); elide: Text.ElideMiddle
            text: root.item ? root.item.title : root.firstRun ? root.t.welcome : root.tab === "*" ? root.t.no_favorites : root.t.no_pictures
            font { pixelSize: 34; weight: Font.Bold }
        }
        Label {
            anchors.horizontalCenter: parent.horizontalCenter
            readonly property bool broken: root.item && root.copyTick >= 0 && gallery.broken(root.item.path)
            visible: text !== ""; font.weight: Font.Medium; color: root.c.muted
            text: root.notice ? root.notice : !root.item ? (root.firstRun ? root.t.welcome_hint : root.tab === "*" ? root.t.no_favorites_hint : root.t.no_pictures_hint)
                : broken ? root.t.broken : root.item.cloud && root.copyTick >= 0 && !gallery.scene(root.item.path) ? root.t.cloud : ""
        }
        Item { width: 1; height: 8 }
        // Which screen gets it; only there with more than one
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.item !== null && gallery.screens.length > 1; spacing: 8; bottomPadding: 4
            Pill { objectName: "screenAll"; implicitHeight: 32; side: 13; text: root.t.all_screens; on: gallery.screen === ""; onClicked: gallery.chooseScreen("") }
            Repeater {
                model: gallery.screens
                Pill {
                    required property var modelData
                    required property int index
                    objectName: "screen" + index
                    implicitHeight: 32; side: 13
                    text: root.t.screen.replace("{0}", index + 1) + "  ·  " + modelData.size
                    on: gallery.screen === modelData.id
                    onClicked: gallery.chooseScreen(modelData.id)
                }
            }
        }
        // Parts of the day of this picture
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.item !== null; spacing: 8
            Repeater {
                model: root.dayParts
                Pill {
                    required property string modelData
                    required property int index
                    objectName: "part" + index
                    implicitHeight: 32
                    icon: modelData; text: root.t[modelData]; side: 13
                    on: root.item !== null && (gallery.parts[modelData] || []).indexOf(root.item.path) >= 0
                    onClicked: gallery.togglePart(modelData, root.item.path)
                }
            }
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: !root.item && root.tab !== "*"; spacing: 10
            Pill { strong: true; icon: "folder"; text: root.t.choose_folder; onClicked: welcomeDialog.open() }
            Pill { visible: root.firstRun && gallery.suggestion !== ""; text: root.t.use_folder.replace("{0}", gallery.suggestion.split(/[\\/]/).pop()); onClicked: gallery.addFolder(gallery.suggestion) }
        }
    }
    FolderDialog {
        id: welcomeDialog
        title: root.t.choose_folder
        onVisibleChanged: gallery.dialog(visible)
        onAccepted: gallery.addFolder(selectedFolder.toString())
    }

    // --- CARDS ---
    // A fixed number of cards goes round, so a folder with thousands of pictures costs the same as a small one
    Item {
        id: strip
        width: root.width; height: root.cardH
        y: root.height - root.bottomGap - root.cardH
        readonly property int half: Math.ceil((width / 2 + root.cardW) / root.spacing) + 1
        readonly property int slots: half * 2 + 1
        readonly property int first: Math.round(root.position) - half
        Repeater {
            model: strip.slots
            Item {
                id: card
                required property int index
                readonly property int place: strip.first + (((index - strip.first) % strip.slots) + strip.slots) % strip.slots
                readonly property var item: root.shownItems[place] || null
                readonly property string path: item ? item.path : ""
                onItemChanged: if (item) gallery.prepare(item, 50 - Math.abs(Math.round(d)))
                readonly property real d: place - root.position
                readonly property real near: 1 - Math.min(1, Math.abs(d))
                readonly property real g: {                  // the far cards arrive a little later
                    const k = root.limit((root.arrival - Math.min(Math.abs(d), 6) * 0.055) / 0.65, 0, 1)
                    return 1 - Math.pow(1 - k, 4)
                }
                property bool favorite: false
                onPathChanged: favorite = gallery.isFavorite(path)
                visible: item !== null && Math.abs(d) * root.spacing < root.width / 2 + root.cardW
                width: root.cardW; height: root.cardH
                x: root.width / 2 - width / 2 + d * root.spacing + root.limit(d, -1, 1) * root.cardW * (1 - root.small) / 2
                y: (1 - g) * 150 + (1 - root.chrome) * 130 + (1 - near) * height * (1 - root.small) / 2 - lift
                z: 100 - Math.abs(d)
                opacity: g * root.chrome
                scale: root.small + (1 - root.small) * near
                property real lift: hover.containsMouse && near < 0.5 ? 10 : 0
                Behavior on lift { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                Connections { target: gallery; function onFavoriteChanged(path, on) { if (path === card.path) card.favorite = on } }

                Rectangle {
                    anchors { fill: parent; margins: -5 }
                    radius: 22; color: "transparent"
                    border { width: 3; color: root.c.accent }
                    opacity: Math.pow(card.near, 3)
                }
                Rectangle { anchors.fill: parent; radius: root.cardW * 34 / 640; color: root.c.surface; visible: cover.status !== Image.Ready }
                Image {
                    id: cover
                    anchors.fill: parent
                    source: card.item && root.copyTick >= 0 ? gallery.card(card.path) : ""
                    asynchronous: true; smooth: true; mipmap: true
                    opacity: status === Image.Ready ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 180 } }
                }
                Rectangle {
                    anchors.fill: parent; radius: root.cardW * 34 / 640
                    color: root.c.base
                    opacity: (1 - card.near) * (hover.containsMouse ? 0.05 : 0.38)
                    Behavior on opacity { enabled: !spring.running; NumberAnimation { duration: 160 } }
                }
                MouseArea {
                    id: hover
                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: card.place === root.selected ? root.apply() : root.select(card.place)
                }
                Rectangle {
                    anchors { right: parent.right; top: parent.top; margins: 10 }
                    width: 34; height: 34; radius: 17
                    color: root.faded(root.c.base, 0.82)
                    opacity: card.favorite || hover.containsMouse || heart.containsMouse ? 1 : 0
                    scale: heart.pressed ? 0.85 : 1
                    Behavior on opacity { NumberAnimation { duration: 140 } }
                    Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack } }
                    Icon { anchors.centerIn: parent; name: "heart"; size: 19; filled: card.favorite; color: card.favorite ? root.c.accent : root.c.text }
                    MouseArea { id: heart; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: gallery.toggleFavorite(card.path) }
                }
            }
        }
    }

    Label {
        x: 130; width: parent.width - 260; horizontalAlignment: Text.AlignHCenter  // beside the count, smaller on a small screen
        fontSizeMode: Text.HorizontalFit; minimumPixelSize: 8; elide: Text.ElideRight
        y: root.height - 34; opacity: root.chrome * 0.9; dim: true
        visible: root.item !== null
        text: [["←  →", root.t.key_browse], ["Enter", root.t.key_apply], ["F", root.t.key_favorite], ["1-4", root.t.key_parts], ...(gallery.screens.length > 1 ? [["M", root.t.key_screen]] : []), ["C", root.t.key_colors], ["Tab", root.t.key_tab], ["Esc", root.t.key_close]].map(p => p.join("  ")).join("      ")
    }
    Label {
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: 28; bottomMargin: 18 }
        opacity: root.chrome; visible: root.shownItems.length > 0; color: root.c.muted; font.pixelSize: 13
        text: (root.selected + 1) + " / " + root.shownItems.length
    }

    SidePanel {
        anchors.fill: parent
        opacity: root.chrome
        page: root.panel; item: root.item
        onClosed: { root.panel = ""; root.forceActiveFocus() }
    }

    // F12: the real frame rate
    Rectangle {
        visible: root.showFps; x: 24; y: 24; width: fps.implicitWidth + 24; height: 32; radius: 10
        color: root.faded(root.c.base, 0.85)
        Label { id: fps; anchors.centerIn: parent; color: root.c.accent; text: "fps" }
        FrameAnimation {
            running: root.showFps && root.active
            property int n: 0
            property real s: 0
            onTriggered: { n++; s += frameTime; if (s >= 0.5) { fps.text = Math.round(n / s) + " fps"; n = 0; s = 0 } }
        }
    }

    focus: true
    Keys.onPressed: e => {
        e.accepted = true
        if (e.key === Qt.Key_Escape) {
            if (panel) { panel = ""; forceActiveFocus() } else dismiss()
            return
        }
        if (e.key === Qt.Key_F12) { showFps = !showFps; return }
        if (panel === "settings") { e.accepted = false; return }   // keys belong to the fields there
        switch (e.key) {
        case Qt.Key_Left: select(selected - 1); break
        case Qt.Key_Right: select(selected + 1); break
        case Qt.Key_PageUp: select(selected - 5); break
        case Qt.Key_PageDown: select(selected + 5); break
        case Qt.Key_Home: select(0); break
        case Qt.Key_End: select(shownItems.length - 1); break
        case Qt.Key_Return: case Qt.Key_Enter: if (!e.isAutoRepeat) apply(); break
        case Qt.Key_F: if (!e.isAutoRepeat && item) gallery.toggleFavorite(item.path); break
        case Qt.Key_C: if (!e.isAutoRepeat && item) panel = panel ? "" : "colors"; break
        case Qt.Key_S: if (!e.isAutoRepeat) panel = "settings"; break
        case Qt.Key_M: if (!e.isAutoRepeat) gallery.nextScreen(); break
        case Qt.Key_1: case Qt.Key_2: case Qt.Key_3: case Qt.Key_4:
            if (!e.isAutoRepeat && item) gallery.togglePart(dayParts[e.key - Qt.Key_1], item.path); break
        case Qt.Key_Tab: case Qt.Key_Backtab: {
            const at = tabs.findIndex(x => x.id === tab)
            chooseTab(tabs[(at + (e.key === Qt.Key_Tab ? 1 : tabs.length - 1)) % tabs.length].id); break
        }
        default: e.accepted = false
        }
    }
}
