# MARTIN OS UX release — authorized 2026-10-07

Implement in order. Finish real behavior, inspect the rendered UI, exercise keyboard and pointer
flows in the isolated preview, and send small milestone updates with `martin hook notify`.
Keep the seven realm identities and agent-first mission model. Preserve unrelated icon,
Telegram, streaming-ASR and wake changes. A UI mockup or a backend without its UX is not done.

| # | Scope | Status |
|---|---|---|
| 1 | Native realm sheets: Atlas, Tide, Vanguard, Monolith, Solace, Halo; Observatory completeness | Complete: all 7 flows at 1536×864 and 1280×720 |
| 2 | Visible agent work, decision, completion, stop and supported undo | In progress |
| 3 | Search action semantics and inline outcomes | Pending |
| 4 | Orb gesture discovery | Pending |
| 5 | Transitions, navigation, input retention and offline recovery | Pending |
| 6 | Voice states and editable transcript | Pending |
| 7 | Search ranking, aliases and deduplication | Pending |
| 8 | Search categories | Pending |
| 9 | Explicit contextual suggestions | Pending |
| 10 | Mission window arrangement and working continuity | Pending |
| 11 | Window switching previews and keyboard behavior | Pending |
| 12 | Notifications, grouping, actions and history | Pending |
| 13 | Consistent interaction states | Pending |
| 14 | Responsive layouts, scaling and multiple monitors | Pending |
| 15 | Accessibility, reduced motion and text size | Pending |
| 16 | Unified files, recent outputs and indexed memory search | Pending |
| 17 | Object actions and dropping files onto the orb | Pending |
| 18 | Inline command parameters | Pending |
| 19 | Editable agent plans and steering | Pending |
| 20 | Task delegation boundaries | Pending |
| 21 | Mission results shelf | Pending |
| 22 | Change receipts and supported recovery | Pending |
| 23 | Inspect, correct, forget and pin memory | Pending |
| 24 | Saved routines | Pending |
| 25 | Supported styling throughout apps and system surfaces | Pending |

## Current implementation

AtlasSheet: persistent place map and inspector, compact list, create/rename/intention,
travel and close-with-windows-to-Home confirmation; native apps/windows/base-camp tabs.
Shared WindowState + WindowBody preserve the existing live preview/drag/minimize/restore
behavior. ControlsBody shares the actual hardware controls; AppLibrary and PowerActions
provide complete app and session flows inside the realm.

Atlas, Tide, Vanguard and Monolith: actual creation, intention persistence, rename, native
app/control routing, live previews, close confirmation and three-window preservation pass.
Keyboard cycle/reverse, arrows, Enter and Escape pass in all four. Shared legacy preview
drag-to-mission, one-click return, minimize and restore pass. Screenshots reviewed at
1536×864. Isolated preview logs have no QML binding/runtime errors.

Solace chapters, Halo glass expansion and Observatory star editing/tools now pass core
flows at 1536×864. All seven native keyboard switchers pass. Atlas and Observatory
20-mission pagination passes with actual Next/Previous clicks. A disposable application
is now searched and launched by Enter in the native apps tab. All seven smaller-display checks now pass, including actual app search/launch,
mission editing, controls and close confirmation preserving three app windows.
The harness has an isolated virtual-output mode.

Headless-output command source: [Hyprland documentation](https://wiki.hypr.land/configuring/core/advanced-configuration/using-hyprctl/).

Next: finish 1280×720 checks, then visible agent work (item 2). Item 1
remains in progress; items 2–25 have not been implemented in this release.
