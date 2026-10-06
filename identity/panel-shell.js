// MARTIN OS shell panel for a theme layout. theme.sh substitutes LAYOUT/THICK/HIDE.
//   dock     floating glass dock, centred:   orb | apps | status tray clock          (Halo)
//   rail     left edge, full height:          clock / apps / status tray / orb       (Monolith)
//   pill     floating pill, centred:          orb  sentence | apps | status tray clock (Solace)
//   cockpit  bottom edge, full width:         orb sentence | channels ... | status tray clock (Vanguard)
// Pinned apps carry over from the old deck (Horizon) or shell.
var LAYOUT = "__LAYOUT__", THICK = __THICK__;
var HIDE = __HIDE__;
var launchers = null;
panels().forEach(function (p) {
    var mine = false;
    p.widgets().forEach(function (w) {
        if (w.type === "org.martin.horizon" || w.type === "org.martin.shell") {
            mine = true;
            w.currentConfigGroup = ["General"];
            var l = w.readConfig("launchers", "");
            var part = w.type === "org.martin.shell" ? w.readConfig("part", "") : "tasks";
            if (l && l.length && part === "tasks") launchers = l;
        }
    });
    if (mine) p.remove();
});
var p = new Panel("org.kde.panel");
p.location = LAYOUT === "rail" ? "left" : "bottom";
p.height = THICK;
p.hiding = "none";
if (LAYOUT === "dock" || LAYOUT === "pill") {
    p.lengthMode = "fit";
    p.alignment = "center";
    p.floating = true;
} else {
    p.lengthMode = "fill";
    p.floating = false;
}
function part(name) {
    var w = p.addWidget("org.martin.shell");
    w.currentConfigGroup = ["General"];
    w.writeConfig("part", name);
    if (name === "tasks" && launchers) w.writeConfig("launchers", launchers);
    return w;
}
function tray() {
    var t = p.addWidget("org.kde.plasma.systemtray");
    t.currentConfigGroup = ["General"];
    t.writeConfig("hiddenItems", HIDE);
    return t;
}
function spacer(len, expanding) {
    var s = p.addWidget("org.kde.plasma.panelspacer");
    s.currentConfigGroup = ["General"];
    s.writeConfig("expanding", !!expanding);
    if (!expanding) s.writeConfig("length", len);
}
function agents() { if (knownWidgetTypes.indexOf("org.omarchy.agents") >= 0) p.addWidget("org.omarchy.agents"); }

if (LAYOUT === "dock") {
    part("orb"); spacer(4); part("tasks"); spacer(8); part("status"); agents(); tray(); part("clock");
} else if (LAYOUT === "rail") {
    part("clock"); part("tasks"); part("status"); agents(); tray(); part("orb");
} else if (LAYOUT === "pill") {
    part("orb"); part("sentence"); part("tasks"); spacer(6); part("status"); tray(); part("clock"); spacer(6);
} else {
    part("orb"); part("sentence"); part("tasks"); spacer(1, true); part("status"); agents(); tray(); part("clock");
}
desktops().forEach(function (d) { d.widgets("org.omarchy.martin").forEach(function (w) { w.remove(); }); });
print("shell panel ready: " + LAYOUT);
