# Martin OS capabilities

User authorized implementing these sequentially on 7 October 2026, with Telegram
updates. Worktree: `~/src/martin-wt/os-capabilities`, branch `codex/os-capabilities`.
The existing UI and agent roadmap remain separate.

| # | Capability | State |
|---|---|---|
| 1 | Window bundles | Live; bc462a5. Nine backend checks and isolated real-window checks pass. |
| 2 | Clear desk with exact return | Implemented; isolated tiled, floating, bundle cycle, real Return click, receipt reload and closed-window checks pass. |
| 3 | Pull-out app pockets | Queued |
| 4 | Remembered monitor setups | Queued |
| 5 | Desktop map | Queued |
| 6 | Drag-and-drop staging shelf | Queued |
| 7 | Instant file peek | Queued |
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
