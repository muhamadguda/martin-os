---
name: martin-ui
description: See and operate the KDE Plasma desktop and its apps (Dolphin, Konsole, System Settings, Kate, the panel, tray, KRunner…) as compact text through the accessibility tree, KDE D-Bus actions, KWin and global shortcuts — clicking, typing, opening, reading, window management — with screenshots only as a last resort. Use whenever a task needs the GUI on this machine.
---

# martin-ui — the desktop as text

Structure first, pixels last. One call ≈ 0.3 s and a few hundred tokens; a screenshot is
thousands of tokens and less reliable. `martin-ui --help` has everything.

## Loop
1. **Look** — `martin-ui see`: windows (`w1 org.kde.dolphin "Home — Dolphin" [active]`), the
   active window's controls, and the panel/tray. One line per control:
   `#57 item "src" [selected]`, `#91 checkbox "Edit mode" [off]`, `#151 text "Search" [focused,editable] = "abc"`.
   Unnamed layout containers are folded away; long lists stop at 25 with `… +N more`.
2. **Act** — the reply is a diff, so you rarely need to look again:
   - `click #id` (widget's own action; `--right`, `--double`), `open #id` (files/list items)
   - `set #id "text"` (replaces a field / sets a slider or spin box)
   - `key ctrl+l` · `key Return` · `type "text"` (into the focused control; non-ASCII pastes)
   - `focus w3`, `close|min|max|restore|fullscreen w3`, `move w3 X Y [W H]`
   - **Chain** steps you already know into one call, which saves a round trip per step:
     `do "focus dolphin" "key ctrl+l" "type ~/Downloads" "key Return"`. It stops at the first
     failing step, and each step's diff is printed under it.
3. **Narrow** — `find TEXT [T] [--role button]`, `tree #id`, `tree w3 --max 60`, `read #id`
   (full text; a terminal's last lines), `wait TEXT [--gone] [--timeout S]`.
4. **Skip the UI** — `actions [T] [FILTER]` lists a KDE app's menu actions over D-Bus
   (`file_save "Save"`, `show_hidden_files "Show Hidden Files" [off]`); `act [T] NAME` runs one.
   `shortcuts [FILTER]` / `shortcut NAME` for KWin/Plasma global shortcuts
   ("Overview", "Window Maximize", "Switch to Desktop 2", "Show Desktop").
5. **Last resort** — `shot [T] [out.png]` (window/element crop, ≤1280 px), then Read the image.
   Only for apps without a tree (Electron, Spotify, games) or when layout itself matters.

T is `wN`, `#id`, an app name (`dolphin`), or `shell` (panel, tray, desktop widgets, popups).
Default target: the active window.

## Tips
- Ids persist across calls; if one went stale you're told to look again.
- `diff` lines: `+` new, `-` gone, `~` changed; "focus moved to:" prints the new window whole.
- Launch apps with `martin launch APP` (or click the panel button) then `wait`.
- Tray status (Wi-Fi, battery, volume) is in descriptions: `tree shell --desc` or `read #id`.
- Menus: `click` a menubutton/menu, then the popup shows up in the diff; `key Escape` closes.
- Destructive/outward presses (Delete, Send, Empty Trash, Log out…) ask the user through
  MARTIN first. If it's declined, stop — don't work around it with keys or the pointer.
- The user sees a ghost cursor, a ring and a label for each action, plus a soft sound; when
  MARTIN is on screen the driven window is staged to the right of the orb. `release` puts it back.
- Inside a sandbox (Codex), martin-ui relays through the MARTIN daemon automatically.
