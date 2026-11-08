# Martin OS capabilities

User authorized implementing these sequentially on 7 October 2026, with Telegram
updates. Worktree: `~/src/martin-wt/os-capabilities`, branch `codex/os-capabilities`.
The existing UI and agent roadmap remain separate. The 9 October continuation
was implemented in `~/src/martin`; existing unrelated work was preserved.

| # | Capability | State |
|---|---|---|
| 1 | Window bundles | Live; bc462a5. Nine backend checks and isolated real-window checks pass. |
| 2 | Clear desk with exact return | Live; b2942a7. Isolated tiled/floating return, bundle cycle, real Return click, receipt reload and closed-window checks pass. |
| 3 | Pull-out app pockets | Live; 37dc0ff. real pointer/edge/cross-mission checks, seven realm captures and scaled/rotated geometry checks pass. |
| 4 | Remembered monitor setups | Live; 0fb7648. two-output rotation/placement, floating-window restore, real confirmation, seven realms and shell-independent rollback checks pass. |
| 5 | Desktop map | Live; 7fa2c25. pointer selection, window moves/drag, outsider preservation, keyboard focus, seven realms and actual second-output mapping verified. |
| 6 | Drag-and-drop staging shelf | Live; 8908996. native inbound/outbound multi-file drag, clipboard Unicode round trip, edge drop, collections, seven realms, persistence and unchanged originals verified. |
| 7 | Instant file peek | Implemented; text, image, real PDF/page buttons, archive/folder, paused media metadata, typed path, shelf Space/Escape and seven realms verified. |
| 8 | Bulk file-operation review | Implemented; clipboard/manual/shelf inputs, real copy/move/prefix rename and reviewed undo pass in all seven realms at both sizes with 125% text. |
| 9 | Mission folder portals | Implemented; saved links, read-only browsing, navigation and unlink pass in seven realms; exact file/folder app opening verified. |
| 10 | Capture studio | Implemented; actual screen/region PNG capture, preview, clipboard, no-overwrite export, private history and lock guard verified. |
| 11 | Audio patchbay | Implemented; three backend guards and real reviewed connect/disconnect pass in seven realms at both sizes with 125% text. |
| 12 | Device dock | Implemented; five backend guards, native mount/unmount review in seven realms at both sizes; physical USB validation remains. |
| 13 | Network profiles | Implemented; five backend checks, seven-realm native trials and service-owned rollback after shell exit pass. |
| 14 | Capture-access indicators | Implemented; real private PipeWire stream, seven-realm taskbar/inspect clicks and stream-exit cleanup pass. |
| 15 | Phone companion panel | Implemented; four backend checks and seven-realm native service/pair/revoke checks pass. |
| 16 | Desktop behavior modes | Implemented; exact Focus/Calm return passes in seven realms at both sizes with 125% text. |
| 17 | Battery planning | Implemented; four backend checks and native duration/reserve calculation pass in seven realms at both sizes. |
| 18 | System recovery timeline | Implemented; two backend checks and real reviewed file undo pass in seven realms at both sizes. |
| 19 | Precision and accessibility tools | Implemented; three backend guards and real text/motion/zoom return pass in seven realms at both sizes. |
| 20 | Presentation mode | Implemented; real start/End passes in seven realms at both sizes; lifecycle checks recorded below. |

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

## Bulk file-operation review

Search **Review file changes**, or select available files in the staging shelf
and choose **Review file changes**. Paste absolute paths or use **Add clipboard
files**. Choose Copy, Move, or Add a prefix, preview every source and destination,
then explicitly apply the reviewed changes. Editing choices clears approval.

Existing files are never overwritten. Previews expire after ten minutes and are
one-use; changed source content or occupied destinations invalidate them. Limits:
100 regular files and 200 MB per batch, no symlink paths, and same-filesystem moves.
Directories and general pattern renaming are outside this implementation.

Private durable receipts record completed, interrupted, and uncertain operations.
**Review undo** previews the inverse before applying it. Undo refuses modified
copies or occupied original paths. Partial batches stop at the first failure;
unconfirmed operations require inspection and are never automatically replayed.

```sh
PYTHONPATH=. python3 tests/file_operations_check.py
python3 tests/os_file_operations_check.py <isolated-runtime>
```

Six backend checks exercise collisions, stale previews, one-use/expired approval,
symlinks, partial failure, receipt permissions and guarded undo. Native pointer and
keyboard checks pass in all seven realms at 1280×720 and 1536×864 with 125% text:
clipboard import, Unicode paths, Copy/Move/prefix-rename review, actual Apply,
reviewed undo and unchanged original bytes after undo. Captures:
`~/diagnostics/martin-file-operations`.

Clipboard writers now detach stdout/stderr from worker and test output pipes.
This prevents a surviving clipboard owner from making a finished check appear hung.

## Mission folder portals

Search **Mission folder** to link an absolute local folder to the current mission,
or choose **Link mission folder** in a mission editor. Browse child folders, go Up
within the linked root, refresh, or explicitly open a file or the folder app.
The saved link follows mission renames; unlinking or closing a mission leaves
files unchanged. Returning to a mission does not launch its folder automatically.

The browser reads at most 200 direct entries, marks hidden files, and disables
symlinks and special files. It does not recurse, modify files, index contents or
send them to an agent. Missing storage remains linked so Refresh can recover it.

```sh
PYTHONPATH=. python3 tests/mission_portals_check.py
python3 tests/os_mission_portals_check.py <isolated-runtime>
python3 tests/os_mission_portal_open_check.py <isolated-runtime>
```

Backend checks cover folder bounds, symlink rejection, Unicode, hidden entries,
read limits and explicit app invocation. Native checks exercise actual Link,
Browse, Up, persistent reopen and Unlink controls in all seven realms. The app
opening check maps a real application and verifies the exact file/folder path;
its saved association is also verified on disk. Captures:
`~/diagnostics/martin-mission-portals`.

## Capture studio

Search **Capture studio**. Capture the current screen or explicitly choose a
region; the studio hides before taking the screenshot. Escape cancels selection.
Inspect the image, copy its PNG bytes, or export to an absolute PNG filename.
Existing destinations are never overwritten. Images remain local in the private
`~/.local/share/martin/captures` directory; the newest 50 appear in history.
The studio closes on lock and refuses reopening while locked.

This implementation captures still images. Annotation and video recording remain
outside its scope.

```sh
PYTHONPATH=. python3 tests/capture_studio_check.py
python3 tests/os_capture_studio_check.py <isolated-runtime>
python3 tests/os_capture_studio_region_check.py <isolated-runtime>
python3 tests/os_capture_studio_lock_check.py <isolated-runtime>
```

Screen capture, decoded preview, exact PNG clipboard bytes, export collisions and
history reopen pass in all seven realms at both resolutions with 125% text.
Actual pointer region selection produces an exact 300×200 PNG; Escape adds no
capture. A real private-session lock hides the studio and blocks reopening.
The lock check ends with its disposable desktop locked. Captures:
`~/diagnostics/martin-capture-studio`.


## Audio patchbay — 9 October continuation

Search **Audio patchbay**, select an output and an input channel, review the
exact connection, then explicitly apply it. Existing connections have a reviewed
disconnect action. Reviews are one-use, expire after two minutes and reject
changed ports, links or audio-server identity. This is single-channel routing;
stereo channels must be reviewed individually. It does not save routing presets.

Three backend checks pass. Real pointer selection, no-effect preview, actual
PipeWire connection and reviewed disconnect passed in all seven realms at
1280×720 with 125% text. Evidence: `~/diagnostics/martin-audio-patchbay/1280x720`.
Dummy ports exercise the native graph but do not prove audible hardware output.

The native test now owns a private PipeWire server and two dummy devices, refuses
an existing server in the disposable runtime and cleans up its server on exit.
Compile `tests/wayland_pointer.c` to `/tmp/martin-bundle-pointer` with
`cc tests/wayland_pointer.c -o /tmp/martin-bundle-pointer -lwayland-client`.
Then start a fresh `tests/os_nested.py --size 1536x864 --headless` runtime and run
`python3 tests/os_audio_patchbay_check.py <runtime>`.

Larger-screen routing passed in all seven realms at 1536×864 with 125% text.
The virtual pointer must remain alive for one second after release so Qt consumes
its tap event before device removal. The helper's `click-settled` action now does
this; ordinary pointer actions retain their timing. Evidence:
`~/diagnostics/martin-audio-patchbay/1536x864`. No live service was restarted.

Capabilities #12–20 are implemented below; the capability queue is complete.


## Device dock

Search **Device dock** to see removable USB/card filesystems, mounted folders,
capacity and available space. Review Mount or Unmount, then explicitly apply the
reviewed change. Open folder launches only the currently mounted folder.
UDisks2 performs the operation through its stable D-Bus Filesystem API. Busy
volumes are never force-unmounted. Internal/system/home storage is excluded.
Reviews last two minutes, are one-use and reject changed UUID, device number,
drive identity, service owner or mount state. Unmount affects one filesystem;
other volumes on the drive may remain in use. No format, unlock, power-off or
Bluetooth management is included in this storage dock.

Five backend tests and real pointer review/apply checks pass in all seven realms
at 1280×720 and 1536×864 with 125% text. The native check uses a private D-Bus
UDisks service fixture, verifies exact Mount/Unmount calls and unchanged fixture
bytes; it does not prove physical USB mount/eject behavior. A read-only check of
the live UDisks service returned the expected empty removable-volume list.

```sh
PYTHONPATH=. python3 tests/device_dock_check.py
python3 tests/os_device_dock_check.py <isolated-runtime>
```

Evidence: `~/diagnostics/martin-device-dock`. No live service was restarted.


## Network profiles

Search **Network profiles**, select a compatible saved wired/Wi-Fi connection,
review it, then choose **Try reviewed profile**. Check connectivity and choose
**Keep connection** within 30 seconds. **Return to previous connection** restores
the previous interface configuration. NetworkManager owns the checkpoint timeout,
so closing the view or terminating the UI does not disable rollback. Saved
profile configuration and secrets are never edited. VPN, profile creation and
password entry remain in the existing network settings.

Five backend checks cover stale/restarted/expired reviews, explicit activation,
Keep, Return, concurrent trials and failed activation. Native pointer checks pass
in all seven realms at 1536×864 with 125% text against a private NetworkManager
D-Bus service. The fixture service restored the previous profile after the entire
shell was terminated. This proves protocol/UI behavior and the modeled service
timeout; the installed NetworkManager checkpoint API provides the actual timeout.
Live-network switching was not attempted. A read-only live service query passed.

```sh
PYTHONPATH=. python3 tests/network_profiles_check.py
python3 tests/os_network_profiles_check.py <isolated-runtime>
```

Evidence: `~/diagnostics/martin-network-profiles`. No live service was restarted.


## Capture-access indicators

A compact, muted control appears inside each realm’s reserved taskbar while
PipeWire capture streams are
observed. It labels audio-only streams **Mic** and mixed/video streams **Capture**
(with a compact symbol in narrow rails);
the count is streams, not distinct applications. Click it or search **Capture access** to inspect application labels,
audio/video stream type and running versus open/paused state. Stop capture in the
application to end access. The view and taskbar control hide on lock. Observation is local,
refreshes every 2.5 seconds and never sends names or media to the agent.

This is a PipeWire observer, not a complete privacy monitor: direct ALSA/V4L2,
non-PipeWire screen grabs and other capture paths are outside its coverage. Video
streams are labeled video/screen because that metadata does not reliably identify
camera versus screen. Missing service responses are reported as unavailable,
never as proof that no capture exists.

Two backend checks and all seven realm native views/taskbar clicks pass at
1280×720 with 125% text. A real `pw-cat` capture stream on a private PipeWire
server appears in the observer; exiting that client clears access and the taskbar control.
The unconnected stream proves open access, not audible recording.

```sh
PYTHONPATH=. python3 tests/capture_access_check.py
python3 tests/os_capture_access_check.py <isolated-runtime>
```

Evidence: `~/diagnostics/martin-capture-access`. No live service was restarted.


## Phone companion panel

Search **Phone companion** for the existing HTTPS companion service, its paired
devices and reviewed Start, Stop and Revoke actions. **Create pairing link** shows
a five-minute one-use URL and QR; copy it explicitly or scan it with your phone.
**Cancel unused links** invalidates unused codes. Closing the panel removes the
link from the UI. Token hashes never enter the device list or UI test geometry.
The existing companion's certificate and pairing behavior are unchanged.

Four backend tests and native checks pass in all seven realms at 1280×720 with
125% text. Native checks use the real pairing store and a private service-command
fixture, proving review-before-effect, cancellation and token invalidation without
starting the user's listener. An actual phone connection and certificate trust
remain hardware/network validation tasks. The pre-existing HTTPS companion tests
cover its server behavior separately.

```sh
PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/phone_companion_check.py
PYTHONPATH=. ~/.local/share/martin/venv/bin/python tests/os_phone_companion_check.py <isolated-runtime>
```

Evidence: `~/diagnostics/martin-phone-companion`. No live service was restarted.

## Desktop behavior modes

Search **Desktop behavior**. Everyday, Focus and Calm coordinate existing banner
and motion preferences. Focus pauses banners; Calm also reduces motion. Return
to Everyday restores the exact preferences captured before the first mode change.
The private mode receipt survives shell restart. Notification history remains;
voice listening and agent execution are unchanged.

## Battery planning

Search **Battery planning**, select a duration and reserve, then calculate.
Read-only sysfs energy/power or charge/voltage/current readings produce a current
workload estimate, battery health and explicit unknown states. AC operation,
missing discharge rate and incomplete multi-battery readings never produce a
confident runtime estimate. No charging or power-policy settings are changed.
Four backend checks cover units, reserves, AC and incomplete readings. Actual
battery calibration and changing-workload accuracy remain hardware checks.

## System recovery timeline

Search **Recovery timeline** for bounded file receipts, agent checkpoints,
display trials and observed failed-user-service transitions. Sources that cannot
be read produce warnings while other entries remain available. Service events
are locked and bounded. A file entry opens the exact inverse preview; it requires
explicit Apply. Agent/display entries open their existing recovery views.
This timeline is not a full system backup and does not restart failed services.
Two backend checks cover real receipts, service transitions and partial sources.

## Precision and accessibility tools

Search **Precision tools** for text scale, reduced motion and compositor cursor
zoom. Zoom changes the current Hyprland runtime only. Its private receipt retains
the original factor across adjustments. Return, or Escape while this view is
open, restores it only in the same session and if no outside change occurred.
Three backend checks cover baseline restoration, outside changes, session changes
and invalid input. Native checks query the real compositor before and after Escape.

## Presentation mode

Search **Presentation mode** and choose 30, 60 or 120 minutes. A visible End
control appears on every display. While active, passive banners and agent cards
are hidden and a Wayland idle inhibitor is attached to the visible control.
Pending decisions remain available in agent work. App content remains visible;
this is not a screen privacy filter and it does not change microphone access.
End, expiry, explicit lock and shell exit release the presentation state/inhibitor.
Native timer-expiry and actual private-session lock checks pass, retaining the
pending decision and refusing view reopening while locked. The test-only expiry
hook advances the deadline; the ordinary production timer performs cleanup.
The mode does not alter saved preferences. Real long-duration idle-policy behavior
on physical displays remains a hardware validation task.

Shared implementation: `DesktopTools.qml`, `DesktopModes.qml`, `Presentation.qml`,
`PresentationSeat.qml`, `battery_planning.py`, `recovery_timeline.py` and
`precision_tools.py`. All five shared views pass in seven realms at 1280×720 and 1536×864 with
125% text. The native suite uses real pointer/keyboard input, actual
Hyprland zoom, exact mode return and real reviewed file undo in isolated sessions.

```sh
PYTHONPATH=. python3 tests/battery_planning_check.py
PYTHONPATH=. python3 tests/recovery_timeline_check.py
PYTHONPATH=. python3 tests/precision_tools_check.py
PYTHONPATH=. python3 tests/os_desktop_tools_check.py <isolated-runtime>
PYTHONPATH=. python3 tests/os_presentation_lifecycle_check.py <isolated-runtime>
```

Evidence: `~/diagnostics/martin-desktop-tools`. No live service was restarted.
