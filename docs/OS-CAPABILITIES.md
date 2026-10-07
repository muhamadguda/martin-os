# Martin OS capabilities

User authorized implementing these sequentially on 7 October 2026, with Telegram
updates. Worktree: `~/src/martin-wt/os-capabilities`, branch `codex/os-capabilities`.
The existing UI and agent roadmap remain separate.

| # | Capability | State |
|---|---|---|
| 1 | Window bundles | Live; bc462a5. Nine backend checks and isolated real-window checks pass. |
| 2 | Clear desk with exact return | Live; b2942a7. Isolated tiled/floating return, bundle cycle, real Return click, receipt reload and closed-window checks pass. |
| 3 | Pull-out app pockets | Live; 37dc0ff. real pointer/edge/cross-mission checks, seven realm captures and scaled/rotated geometry checks pass. |
| 4 | Remembered monitor setups | Live; 0fb7648. two-output rotation/placement, floating-window restore, real confirmation, seven realms and shell-independent rollback checks pass. |
| 5 | Desktop map | Live; 7fa2c25. pointer selection, window moves/drag, outsider preservation, keyboard focus, seven realms and actual second-output mapping verified. |
| 6 | Drag-and-drop staging shelf | Live; 8908996. native inbound/outbound multi-file drag, clipboard Unicode round trip, edge drop, collections, seven realms, persistence and unchanged originals verified. |
| 7 | Instant file peek | Implemented; text, image, real PDF/page buttons, archive/folder, paused media metadata, typed path, shelf Space/Escape and seven realms verified. |
| 8 | Bulk file-operation review | Queued |
| 9 | Mission folder portals | Queued |
| 10 | Capture studio | Queued |
| 11 | Audio patchbay | Queued |
| 12 | Device dock | Queued |
| 13 | Network profiles | Queued |
| 14 | Capture-access indicators | Queued |
| 15 | Phone companion panel | Queued |
| 16 | Desktop behavior modes | Queued |
| 17 | Battery planning | Queued |
| 18 | System recovery timeline | Queued |
| 19 | Precision and accessibility tools | Queued |
| 20 | Presentation mode | Queued |

## Window bundles

Open **Window bundles** from universal search, **Bundles** in the window sheet,
or Observatory's Orbits toolbar. Name a group and select its open windows. Edit,
hide, restore, move to a mission, move to a connected display, or dissolve it.
Dissolving a bundle keeps its windows open. Every window belongs to at most one
bundle. Names persist; members expire when windows close or the compositor
session changes. Bundles do not reopen apps or restore unsaved application data.

Moves use free-window mode in the destination mission to preserve arrangement.
Monitor moves proportionally fit the group's bounding box to the destination.
Restore honors individual minimize return locations, including renamed or removed
missions. Fullscreen groups must exit fullscreen before hide/move. A group spread
over displays must first move onto one display before moving to a mission.

Implementation: `martin/window_bundles.py`, shared `BundleSheet.qml` and
`WindowBundles.qml`. No daemon connection or model calls are required.

Checks:

```sh
PYTHONPATH=. python3 tests/window_bundles_check.py
python3 tests/os_nested.py --size 1536x864 --headless
python3 tests/os_bundles_check.py <isolated-runtime>
```

Real checks cover pointer creation, group hide/restore, untouched outsider,
original floating geometry, mission moves, second-display movement, seven realm
captures, Escape, closed-member pruning, and dissolution without closing apps.
Captures: `~/diagnostics/martin-window-bundles`.

The pre-existing `tests/os_realms.mjs` initially failed because its fake
IntentModel lacked `navigationIndex`. The harness now exercises the real
navigation function; all realm model and keyboard checks pass.

## Clear desk

Search **Clear desk**, select a window and use the window view's **Clear desk**,
or choose **Clear desk** on a bundle. A persistent **Return to desk** control
appears above the app. Bundles use Previous/Next to cycle members. Members must
be together in one mission and display; restore minimized members first.

The view uses compositor fullscreen without forcing application fullscreen.
Underlying windows stay in their original workspaces and tiling tree; both
tiled and floating layouts return to their original geometry. The original
focus and fullscreen states are restored. Receipt recovery survives shell
restart in the same compositor session. Closing the active member exits the view.
No model call, daemon operation, or application relaunch is required.

```sh
python3 tests/os_clear_desk_check.py <isolated-runtime>
```

Captures: `~/diagnostics/martin-clear-desk`. The test uses real terminal windows,
actual compositor states, and the real Return button. Other app-specific
fullscreen behavior requires separate runtime evidence.

## App pockets

Search **App pockets** or choose **Pockets** in the window view. Select an open
window and name its pocket. The screen-edge rail pulls it into the current
mission or parks it without closing it. Resize the app, put it away, and its next
appearance uses the learned size. Pockets remain floating when the mission uses
tiles. Parked pockets are excluded from the ordinary window switcher.

The manager can edit names, release an app into the current mission, remove an
empty pocket, or reconnect a named pocket to a new window after its old app
closes. Names/layout persist across compositor sessions; live window identities
do not. There are up to ten pockets. A window cannot simultaneously belong to
a pocket and a bundle. Exit clear desk before moving pockets.

```sh
PYTHONPATH=. python3 tests/app_pockets_check.py
python3 tests/os_pockets_check.py <isolated-runtime>
```

Real checks cover pointer creation, actual edge buttons, untouched outsider,
cross-mission movement, learned size, exclusion from tiling/switcher, release
without app closure, closed-member expiry, empty-pocket removal and seven realm
sheets. Unit checks cover bounds on scaled/rotated displays, offscreen-window
normalization, and invalid saved layouts. Captures:
`~/diagnostics/martin-app-pockets`.

## Display setups

Search **Display setups**, name the current connected layout, and save it.
**Try setup** restores output position, resolution, refresh, scale, rotation,
mission placement, and surviving floating windows in the same session.
**Keep setup** confirms the change. Otherwise an independent watchdog restores
the previous layout after 20 seconds, even if the UI shell stops.

Automatic restoration is off initially. When enabled, reconnecting a matching
set of displays tries the most recently saved confirmed setup with the same
rollback protection. Replacing a setup clears its confirmation. Runtime rules
do not rewrite Hyprland config files. Closed applications are not reopened,
and saved live window positions expire with the compositor session.

```sh
PYTHONPATH=. python3 tests/display_setups_check.py
python3 tests/os_displays_check.py <isolated-runtime>
```

Checks cover hardware identity, invalid modes, real two-output save/restore,
rotation, a surviving floating window, the actual Keep control, confirmed-layout
matching with actual output disconnect/reconnect, seven themed sheets, and rollback while the UI process is stopped.
Captures: `~/diagnostics/martin-display-setups`.

## Desktop map

Search **Desktop map** for the physical display arrangement and a spatial view
of every mission. Window previews retain their positions and proportions.
Search by mission, intention, app, or window title. Empty saved missions remain
reachable. Select a preview and choose **Move selected here**, or drag it onto
another mission map. Other windows stay in their missions.

Double-click a window, or focus its preview and press Return, to enter the app.
**Enter mission** continues that mission. Tab reaches preview and action controls;
Space selects a focused preview. Pocket apps must be released before moving,
and clear desk must end before map moves. Previews stop capturing when closed.

```sh
python3 tests/os_map_check.py <isolated-runtime>
```

Real checks cover selection, selected-window movement, actual cross-mission
pointer drag, an untouched outsider, keyboard Return to the selected app,
second-output positioning, Escape, seven realm captures, and shell health after
app closure. Captures: `~/diagnostics/martin-desktop-map`.

## Staging shelf

Search **Staging shelf** or drop local files/folders onto the **Shelf** edge
control. Files become persistent references in Inbox or a named collection.
Create/rename collections, select files, move references between collections,
search by filename/path, open an item, or remove references. Removing a collection
returns its references to Inbox; originals remain where they are.

**Drag to app** exports selected available files as native copy-only file URLs.
The compact side panel leaves other apps visible. **Copy selected files** puts
file URLs on the clipboard for pasting into other apps; **Add clipboard files**
imports copied local files. Missing references remain visible for removable
storage recovery. The edge control can be disabled within the shelf.

Implementation follows Qt's [native Drag API](https://doc.qt.io/qt-6/qml-qtquick-drag.html)
and [DropArea](https://doc.qt.io/qt-6/qml-qtquick-droparea.html). No model or daemon
connection is used. Limits: 500 references, 20 collections, 100 files per drop.

```sh
PYTHONPATH=. python3 tests/staging_shelf_check.py
c++ tests/wayland_file_drag.cpp -o /tmp/martin-file-drag $(pkg-config --cflags --libs Qt6Widgets)
c++ tests/wayland_file_drop.cpp -o /tmp/martin-file-drop $(pkg-config --cflags --libs Qt6Widgets)
python3 tests/os_shelf_check.py <isolated-runtime>
```

Six backend checks cover persistence, atomic validation, duplicate handling,
collection moves/deletion, missing references and original preservation. Native
checks exercise actual cross-process inbound/outbound multi-file drags, real
clipboard import/export with Arabic and encoded filenames, pointer collection
creation, edge drop, seven realms, shell restart persistence, and unchanged
original file hashes. Captures: `~/diagnostics/martin-staging-shelf`.

## File peek

Search **File peek**, enter a local path or drop one file onto the preview.
Within the staging shelf, select one file and press Space or choose **Peek
selected**. Escape returns to the shelf. Text is selectable and read-only;
images fit the view; PDFs have Previous/Next page controls. Folder and ZIP-based
archive listings are bounded and do not extract files. Audio/video have explicit
Play/Pause, seek and mute controls; nothing autoplays. **Open default app** is an
explicit action.

Text previews read at most 64 KB; folder/archive listings show at most 200
entries. PDF previews are capped at 50 MB, images at 30 MB and archives at 100 MB.
PDF page images are cached locally with content-change metadata and a 60-image
retention bound. No file is indexed, modified, or sent to an agent.

```sh
PYTHONPATH=. python3 tests/file_peek_check.py
python3 tests/os_peek_check.py <isolated-runtime>
```

Five backend checks cover bounded Unicode text, archive listings without
extraction, real PDF rendering/page validation, folders/binary files and invalid
sources. Native checks verify image decoding, actual two-page PDF controls,
paused audio duration, typed paths with spaces/hash characters, shelf Space/Escape,
seven realm screenshots and unchanged source file hashes. The isolated desktop
has no audio device; audible playback is not part of this evidence.
Captures: `~/diagnostics/martin-file-peek`.
