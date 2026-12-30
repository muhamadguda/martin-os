---
name: desktop
description: Operate any Windows app with martin-ui, by its controls or, when it has none, by a picture. Use when a task needs clicking, typing, dragging or reading in a program on this PC.
---
# Operating Windows apps

Order of preference: a command (PowerShell, winget, the app's own CLI), then controls, then a picture.

1. `martin-ui see` lists windows (`w1`) and the active window's controls (`#12 button "Save"`).
2. Press by name, several in one call: `click "1" "2" "Multiply" "7" "Equals"`. Never one call per press.
   Use ids where a name repeats: `click #12`, `set #9 "text"`, `key ctrl+s`, `type "hello"`, `focus w3`. Read the printed changes.
3. Chain what you already know: `martin-ui do "focus notepad" "key ctrl+n" "type hello"`. It stops at the first failure.
4. Slow dialogs: `martin-ui wait "Save as" --timeout 8`.
5. Few or no controls (games, some music and drawing apps): `martin-ui shot w3`, read the picture, then
   `click 420,310 "Play"`, `double`, `right`, `drag X,Y X,Y`, `scroll down 5 X,Y`. Positions are pixels of that
   picture. After anything moves, take a new one.

Check the result before saying it's done: read the field back, or `find` the text that should have appeared.

Traps
- Start apps by their Start menu name (`martin launch calculator`), not the program's (`calc`), which may be a leftover. It prints the window that opened, so no `wait` is needed.
- A menu closes when another window takes the focus. Open it and pick from it in one `do`.
- "nothing changed" after a press usually means a dialog opened in another window: `see`.
- Not sure a press worked? Look again before repeating it: the second one may undo it or send twice. After two
  failures of the same step, take another route (a shortcut, the menu, a command).
- Long text belongs in a file: write it with your file tools and open that, instead of typing into an editor.
- Windows that run as administrator, and the sign-in and permission screens, can't be operated. Tell the user.
- The user may be typing. If the active window isn't yours, `focus` first, and stop if they take it back.
