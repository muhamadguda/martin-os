// MARTIN OS panel: the Command Deck (orb, wings, apps, clock, gauges) centred at the
// bottom, then the agents meter and the system tray. Run through
//   qdbus6 org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript "$(cat panel-layout.js)"
// Existing decks are only re-tuned, never rebuilt.
var deck = null;
panels().forEach(function (p) { if (p.widgets("org.martin.horizon").length) deck = p; });
if (!deck) {
    var bottom = panels().filter(function (p) { return p.location === "bottom"; });
    deck = bottom.length ? bottom[0] : new Panel("org.kde.panel");
    deck.widgets().forEach(function (w) { w.remove(); });
    deck.addWidget("org.martin.horizon");
    if (knownWidgetTypes.indexOf("org.omarchy.agents") >= 0) deck.addWidget("org.omarchy.agents");
    var tray = deck.addWidget("org.kde.plasma.systemtray");
    tray.currentConfigGroup = ["General"];
    tray.writeConfig("hiddenItems", ["org.kde.plasma.clipboard", "org.kde.plasma.vault", "org.kde.plasma.cameraindicator",
        "org.kde.plasma.devicenotifier", "org.kde.plasma.manage-inputmethod", "org.kde.plasma.keyboardindicator",
        "org.kde.plasma.weather", "org.kde.kscreen", "org.kde.plasma.keyboardlayout", "org.kde.plasma.printmanager",
        "org.kde.plasma.brightness", "org.kde.plasma.battery", "org.kde.plasma.mediacontroller", "org.kde.plasma.bluetooth",
        "org.kde.plasma.networkmanagement", "org.kde.plasma.volume",
        "Fcitx5 Tray Window", "KRDP Server_krdpserver", "plasmashell_microphone"]);
}
// Breathing room at the end of the deck's right wing, so the tray clears the chamfer.
var ws = deck.widgets(), last = ws[ws.length - 1];
if (!last || last.type !== "org.kde.plasma.panelspacer") {
    var sp = deck.addWidget("org.kde.plasma.panelspacer");
    sp.currentConfigGroup = ["General"];
    sp.writeConfig("expanding", false);
    sp.writeConfig("length", 22);
}
deck.location = "bottom";
deck.height = 84;
deck.lengthMode = "fit";
deck.alignment = "center";
deck.floating = false;
deck.hiding = "none";
// MARTIN lives in the deck now: drop the separate desktop orb widget if present.
desktops().forEach(function (d) { d.widgets("org.omarchy.martin").forEach(function (w) { w.remove(); }); });
print("deck ready");
