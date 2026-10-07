# MARTIN OS UX release — authorized 2026-10-07

Implement in order. Finish real behavior, inspect the rendered UI, exercise keyboard and pointer
flows in the isolated preview, and send small milestone updates with `martin hook notify`.
Keep the seven realm identities and agent-first mission model. Preserve unrelated icon,
Telegram, streaming-ASR and wake changes. A UI mockup or a backend without its UX is not done.

| # | Scope | Status |
|---|---|---|
| 1 | Native realm sheets: Atlas, Tide, Vanguard, Monolith, Solace, Halo; Observatory completeness | Complete: all 7 flows at 1536×864 and 1280×720 |
| 2 | Visible agent work, decision, completion, stop and supported undo | Complete: controls and file recovery verified in all 7 realms |
| 3 | Search action semantics and inline outcomes | Complete: outcomes and state acknowledgements verified in all 7 realms |
| 4 | Orb gesture discovery | Complete: hover discovery and actual gestures verified in all 7 realms |
| 5 | Transitions, navigation, input retention and offline recovery | Complete: drafts and recovery verified in all 7 realms at both sizes |
| 6 | Voice states and editable transcript | Complete: actual UI/message flows verified across all 7 realms |
| 7 | Search ranking, aliases and deduplication | Complete: pure ranking and seven-realm real-index overlap verified |
| 8 | Search categories | Complete: keyboard/pointer filtering verified in all 7 realms at both sizes |
| 9 | Explicit contextual suggestions | Complete: goal, decision and saved-result flows verified in all 7 realms at both sizes |
| 10 | Mission window arrangement and working continuity | Complete: actual window arrangement/undo, travel continuity and live mission edits verified |
| 11 | Window switching previews and keyboard behavior | Complete: actual previews, cycling/release, close-safe selection and restore verified across all 7 realms |
| 12 | Notifications, grouping, actions and history | Complete: real app lifecycle/history across all 7 realms at both sizes |
| 13 | Consistent interaction states | Complete: stationary-pointer and keyboard navigation verified across all 7 realms at both sizes |
| 14 | Responsive layouts, scaling and multiple monitors | Complete: all 7 realms on two outputs, 150% scaling, negative origins, removal and guarded undo |
| 15 | Accessibility, reduced motion and text size | Complete: persisted preferences, keyboard/selected states, actual motion stop and large-type flows across all 7 realms |
| 16 | Unified files, recent outputs and indexed memory search | Complete: actual search/preview in all 7 realms at both sizes; exact source/folder app opening |
| 17 | Object actions and dropping files onto the orb | Complete: real external Wayland drops, clipboard and reviewed requests across all 7 realms at both sizes |
| 18 | Inline command parameters | Complete: typed volume/brightness/timer review, validation, retained edits and acknowledgements in all 7 realms at both sizes |
| 19 | Editable agent plans and steering | Complete: private queued revisions, real stream-reported steps and retained-draft steering across all 7 realms at both sizes |
| 20 | Task delegation boundaries | Complete: scoped worker and all 7 native flows at both sizes |
| 21 | Mission results shelf | Complete: offline rich results and explicit mission filing |
| 22 | Change receipts and supported recovery | Complete: partial retry, unique copies, gated job checkpoints |
| 23 | Inspect, correct, forget and pin memory | Complete: real sources, guarded corrections, durable recall policy |
| 24 | Saved routines | Complete |
| 25 | Supported styling throughout apps and system surfaces | Complete: native Qt/GTK/foot, read-only appearance portal, all 7 realms |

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

Items 1–23 are complete. Next: saved routines (item 24).

## Agent activity (item 2)

Shared activity surface adopts each realm’s material, typography and geometry. Agent
presence opens it directly in all seven realms; Now also links to it. Active/decision/
recent-result views show actual job state. Each approval uses its exact job and item ID;
questions accept typed answers. Stop calls actual cancellation. Completed results use a
separate result endpoint, preserving existing job-detail behavior.

Recorded file recovery lists recent checkpoint turns and every affected path before Undo.
Preview tokens expire after two minutes and are one-use. File contents, folder structure,
manifest and backups must still match the preview; changed or missing data fails closed.
New files move into recovery and overwritten versions retain existing redo copies. This
covers recorded file changes, not external actions or all agent engines. Live availability
can be empty: no fabricated checkpoints or Undo promise.

`tests/checkpoint_review_check.py`, existing `tests/job_talk_check.py`, and actual GUI
`tests/os_agent_work_check.py` pass. The GUI check uses disposable Jobs/checkpoint APIs over
WebSocket and actual clicks/typing in all seven realms at 1280×720 and 1536×864. It verifies
exact approval/denial, selected answers, cancellation, opening the actual completed artifact,
file previews and retained Undo receipts. The live read-only checkpoint endpoint also passes.

## Search outcomes (item 3)

Each realm explains the selected action before execution. Command startup reports actual
failure, unavailability, completion or an ongoing process. Failures preserve the query;
successful commands show a brief receipt before dismissal. Offline agent requests remain
visible and explicitly unsent. Listening-mode changes wait for the daemon's state update
and report disconnects or acknowledgement timeouts. Completed agent results dismiss the
activity board so the actual result can be read.

Catalog unit checks and `tests/os_intent_outcomes_check.py` pass, including actual typing,
command execution and daemon acknowledgements in all seven realms at both 1280×720 and
1536×864. Failure screenshots were inspected. The completed-result handoff also passes the
seven-realm activity check on a fresh isolated desktop.

## Orb discovery (item 4)

A passive 650 ms dwell hint shows the three mouse gestures and the global search shortcut.
It follows each realm's typography, color and geometry, flips/slides into the available
screen area, dismisses on departure or press, and never intercepts pointer input. Both the
seat orb and Observatory's large orb use it. The large orb now has the complete accessible
gesture name. No microphone button is added.

Actual hover appearance/dismissal, right-click, double-click, middle-click, search and
logout confirmation pass in all seven realms. Solace and Vanguard hint screenshots were
visually inspected at 1280×720.
Implementation uses the documented [Quickshell popup anchoring](https://quickshell.org/docs/v0.2.1/types/Quickshell/PopupAnchor/).

## Continuity and recovery (item 5)

Unsent search drafts survive Escape and changes of realm in a session-only shared model.
The draft is not written to disk. Reconnecting updates the inline message with an explicit
retry action and never replays the request automatically. A submitted thought clears only
after the explicit action. An older command/mode result cannot dismiss newer input typed
while it was starting. Existing native opening transitions remain, with the picker exit
also refined in 8dc97e6.

`tests/os_intent_continuity_check.py` exercises actual typing, Escape, cross-realm switching,
offline failure, a real disposable WebSocket reconnect, exactly one explicit retry, sent
draft clearing and delayed mode acknowledgement while typing a new thought. All seven
realms pass at 1280×720 and 1536×864. The mission/navigation unit checks also pass.

## Voice review (item 6)

Search and agent activity open a shared realm-themed voice review surface. Live partial
words, the final request, actual activity and the spoken portion of the reply follow
daemon state. Start/finish/interrupt/stop call the existing voice protocol. Editing captures
the words before cancellation, retains the revision on Escape and offers explicit resend
or transfer into the unsent search draft. Long revisions scroll with the caret; controls
remain pinned while long content scrolls. Offline send is disabled, and an offline orb
voice gesture opens the recovery surface.

Actual pointer/keyboard checks with a disposable WebSocket daemon pass in all seven realms
at both sizes, including exact revised text and cancellation before resend. The smaller
pass includes a 20-line revision, visible caret and actual offline right-click recovery.
Solace and Observatory screenshots were inspected. Existing job/checkpoint tests and the
seven-realm approval/answer/cancel/recovery regression also pass.

Shared buttons now use [Qt TapHandler](https://doc.qt.io/qt-6/qml-qtquick-taphandler.html),
which emits every completed tap; the reproducer previously lost rapid button clicks through
MouseArea double-click handling. Disabled keyboard and accessibility activation is guarded.
The voice checks validate UI and protocol behavior; this item does not replace or evaluate
the existing microphone capture, speech recognition or speech synthesis engines.

## Search ranking (item 7)

App, mission and catalog results share Unicode-normalized ranking. Exact canonical names
and aliases precede token, prefix, substring and description matches. App frequency is
bounded so it cannot displace a materially stronger name match. Polite launch requests
work through the same normalization. App desktop IDs and stored command IDs drive
deduplication: native app icons/launch behavior are preserved, known native system routes
merge with their catalog entries, and distinct actions with equal labels stay separate.

`tests/os_search_rank.mjs` exercises exact/alias precedence, token matching, Unicode,
polite requests and identity semantics. `tests/os_search_rank_check.py` creates disposable
desktop/catalog overlaps and verifies actual search results in every realm, including
exact-command precedence, alias matching, native app deduplication and separate equal-label
commands. Both pass. The backend exact → bounded Laya → LLM routing remains unchanged.
Saved missions use their names when the compositor's placeholder ID is zero, keeping
multiple inactive saved missions independently reachable. Pure and actual UI regression
checks cover that case.

## Search categories (item 8)

All, Apps, Missions, Commands and Ask filter the same ranked model in every realm.
Compact realm-themed chips work with pointer input or Alt+1–5 from the query field.
Changing a category resets result selection, empty categories explain how to recover,
and reopening restores All while retaining the draft. App-backed catalog actions count as
Apps; mission creation stays with Missions. Older completions cannot dismiss a newly
selected category. Native bottom prompts keep category controls near the input.

The expanded seven-realm search check passes keyboard filtering, actual chip clicks,
empty feedback, reopening, ranking and saved-mission identity at 1280×720 and 1536×864.
Halo, Monolith, Solace and Atlas screenshots were inspected. Button tap handlers explicitly
grab their input so background dismissal handlers cannot consume filter clicks. All seven
native mission/app/control/close-preservation flows pass after this input change.

## Contextual suggestions (item 9)

The six native directions use explicit sources: current mission/window count, the declared
mission goal, an actual pending decision, or a completed job with a saved artifact. Pending
decisions take priority over results. Selecting either opens the exact recorded job in the
work surface. Goal suggestions quote the goal and ask for one next step without execution;
nothing is submitted merely by opening search. Source descriptions remain visible, and
these directions are searchable alongside the original routes. Offline requests stay open.

Pure construction tests and real keyboard/isolated WebSocket tests pass across all seven
realms at 1536×864 and 1280×720. Rendered Halo, Atlas and Observatory were inspected;
Halo explicitly shows the goal source above the brief. Tests use disposable jobs and do
not submit requests to the user's live agent.

## Mission arrangement and continuity (item 10)

Arrange this mission lays out its actual non-fullscreen windows in a bounded grid on
their existing displays and selects Free windows. It keeps other missions and minimized
windows intact. The receipt offers Undo: it reads fresh compositor state before restoring
positions, sizes, floating state and the previous mission style; changed, moved, closed or
reused windows invalidate the receipt. Undo is session-local and applies to this recorded
arrangement. Compact preview cards retain their titles and actions above the receipt.

Explicit mission travel restores the last surviving focused app, guarded by process ID
and workspace identity. Renaming a mission keeps its style and minimized-window home;
closing it redirects those minimized-window homes to Home. Existing apps stay alive.
Mission data now observes external edits and keeps the last valid state during incomplete
or failed reads. This follows the nonblocking, atomic defaults documented by
[Quickshell FileView](https://quickshell.org/docs/v0.3.1/types/Quickshell.Io/FileView/).

Pure geometry and actual QML-function tests cover negative display origins, non-overlap,
invalid undo targets, rename and close associations. Disposable real-window tests cover
arrangement, restoration, immediate manual-move protection, focused-app continuity,
fullscreen/minimized preservation and external/invalid mission edits across all seven
realms. Native creation, rename, launcher, controls and close-preservation regression
also passes across all seven realms at 1536×864. Earlier 1280×720 sweeps cover all seven;
final asynchronous-undo compact checks additionally exercise Halo and Observatory.
Keyboard continuity fixtures disable mouse-follow focus only inside the disposable
compositor. Default pointer/keyboard interaction remains tracked for item 13.

A prior long-lived preview exited with a Wayland invalid-object error; its bounded logs
are retained under the diagnostic artifacts. The fresh preview completed the seven-realm
runs, and the live shell remained active. No identical root cause is claimed.

## Window switching (item 11)

Window order freezes by address across the full MRU list while the switcher is open.
Selection retains its window identity when an earlier window closes, chooses a surviving
neighbor when the selected window closes, and starts at the first window for a fresh
overview. Deferred opening resets cannot interrupt cycling. Home/End and forward/reverse
cycling work consistently; actual Alt-key release commits the shown window. Empty or
already-closed targets do not dismiss the overview.

Visible preview cards capture live app frames; off-viewport cards stop live capture. QA
reports actual ScreencopyView content instead of the former child-object placeholder.
Floating title bars stay hidden in fullscreen. Observatory now loads its app search only
on the Applications page, removing a hidden focused input from Orbits and avoiding an
unneeded app grid. Its keyboard selection also follows the shared window identity.

Real-window tests pass in all seven realms at 1280×720 and 1536×864: live content,
frozen MRU, Escape without focus change, earlier-window closure retaining selection,
and one-step minimized restore. The larger sweep additionally checks both forward and
reverse cycling with raw Alt key release. Tests exercise compositor IPC plus unconsumed
virtual-keyboard events; they do not claim that a virtual keyboard reproduces hardware
shortcut delivery. Observatory's actual mission/app-launch regression also passes.
Pure tests exercise the actual reconciliation/opening handlers, including an empty list
and a cycle beginning before the deferred overview reset. QA waits for fresh keyboard
readiness rather than using an old view's geometry.

## App notifications (item 12)

Notifications opens from search, Now, or a banner. It groups actual app messages,
searches their source text, separates live notices from finished history, and exposes
only the sender’s current action objects. Replacement updates one record. Closing,
expiry or a nonresident action removes action buttons; archived metadata cannot replay
an app action. Pause banners keeps incoming history and agent decisions available.
Clear finished has a session-local metadata undo. Expanded message text remains scrollable.

History is written atomically with private permissions, capped at 100 entries and 14 days;
transient notifications are excluded. Reload restores a surviving live notification once
and still observes its replacement. A fresh history load marks saved records inactive.
The implementation follows the [notification protocol](https://specifications.freedesktop.org/notification/latest-single/)
for replacement IDs, actions and expiry. Quickshell 0.3.1’s installed implementation
forwards timeout milliseconds unchanged, despite documentation describing seconds;
this is verified against [its source](https://github.com/quickshell-mirror/quickshell/blob/v0.3.1/src/services/notifications/notification.cpp).

Actual persistent app senders on a private test session bus verify delivery of action and
close signals, replacement, expiry, grouping, live filtering, clear/undo, typed search,
banner preference and private persistence in all seven realms at 1280×720 and 1536×864.
Transient exclusion passes; a corrected explicit-reload check additionally verifies the actual reload lifecycle in Halo. Pure tests cover grouping,
prototype-safe app keys, bounded retention and malformed metadata. Halo and Vanguard
screenshots were inspected; the live shell remains active. Tests never claim the host
notification bus or send fixture notifications to the user’s real desktop.

## Input consistency (item 13)

Result rows change selection on actual pointer movement, rather than layout-generated
hover entry. Typing, filtering or keyboard navigation beneath a stationary pointer no
longer silently selects another action. The same movement contract protects mission
cards and Observatory windows. Pointer clicks still activate their actual targets.
Tab advances through action order, Shift+Tab reverses it, and Home/End select the first
or last result in all realms. Up/Down respect each realm’s physical list direction.
Selection is bounded even for an empty list. Disabled text actions reject keyboard and
accessibility activation as the shared buttons already do.

Actual pointer/keyboard tests pass in all seven realms at 1280×720 and 1536×864,
covering query and category reconstruction, stationary-pointer keyboard choices,
Tab/Shift+Tab/Home/End, and deliberate movement restoring pointer selection.
Observatory and Halo real-window regressions also pass after the hover change,
including previews, MRU identity, Alt release, Escape and minimized restore.

## Displays and scaling (item 14)

Realm sheets register per display instead of overwriting one global reference. Native
routes select the focused display; common overlays pin to it while open. Search broadcasts
open to that display once, with dismissal clearing previous views globally. Removing the
selected display falls back to a surviving screen. The resident picker retains its bounded
resource behavior. Theme/config publication now uses atomic file replacement to avoid
partial JSON reads during realm changes. Window-frame visibility tolerates a disappearing
toplevel or monitor. Arrangement undo also checks monitor identity and the recorded display
geometry/scale before restoring windows.

Actual two-output tests pass in every realm: native mission/app/window/control routes,
one search, search-selected notification action, voice, activity, notifications, picker and
horizontal/vertical wallpaper coverage. One output has a negative origin and 150% scaling
(1920×1080 pixels, 1280×720 logical units); removal of the selected output preserves routing.
Actual pointer category clicks pass on that scaled output in all seven realms. Real windows
arrange within its negative-origin bounds, and display reconfiguration makes Undo refuse
without changing the current arrangement. Native creation/rename/app-launch/window-
preservation regression also passes across all seven realms at 1536×864. Rendered scaled
picker and native surfaces were inspected. These checks use disposable compositor outputs,
following [Hyprland’s documented output controls](https://wiki.hypr.land/configuring/core/advanced-configuration/using-hyprctl/)
and [Quickshell’s monitor mapping](https://quickshell.org/docs/v0.3.1/types/Quickshell.Hyprland/Hyprland/).

## Reading, motion and accessibility (item 15)

Reading & motion opens from native controls or search aliases. 100%, 110% and 125%
text retain each realm’s fonts and apply throughout the shell. Buttons grow with their
labels; settings scroll focused controls into view. Shared buttons and text actions also
reveal themselves within a scrollable ancestor, with themed interactive scroll cues.
Atlas’s close action stays pinned outside its inspector’s scrolling content.

Reduced motion makes transitions immediate, stops looping live-indicator animations,
and freezes the orb’s renderer clock and idle/voice pulse while retaining its state
colors. Settings persist atomically across realm changes and actual shell reloads;
malformed external settings retain the last valid view. Explicit zero theme timings
are preserved. Text-size choices expose radio selected states; motion exposes switch
state; search fields, result selection and sliders expose names and matching actions,
following [Qt’s accessibility contract](https://doc.qt.io/qt-6/qml-qtquick-accessible.html).
Scroll cues use [Qt’s attached scrollbar behavior](https://doc.qt.io/qt-6/qml-qtquick-controls-scrollbar.html).

Actual seven-realm settings tests cover larger type, Tab/Shift+Tab/Enter/Space/Escape,
selected states, focus visibility, private-preview persistence and invalid-file retention.
They also read the actual orb clock while motion is stopped and after it resumes.
Runs cover 1536×864 and 1280×720; the final compact run additionally checks selected
accessibility states and an explicit shell reload. Native creation, intention, rename,
app launch, window previews, close confirmation and window preservation pass in all
seven realms with 125% text at 1280×720, including Atlas’s corrected footer. Pure tests
cover actual preference validation, timing fallback/zero values and focus-scroll bounds.
Rendered settings, controls and compact native layouts were inspected. These checks
exercise QML accessibility metadata and keyboard behavior; external screen-reader speech
is outside this verification run.

## Local source search (item 16)

Files, Memory and Results join the existing five search categories (Alt+6/7/8).
Search runs a debounced, read-only FTS query against the existing Recall database and
checks the newest 100 saved artifacts. It loads no embedding model, starts no indexing
and sends no agent/network request. Recall and search share the canonical Arabic/Latin
lexical normalization. Missing or unavailable indexes have explicit feedback.

Selected sources open a native, selectable plain-text preview that reads the current
file, labels stale indexed excerpts, bounds large previews and exposes source/folder
actions. Source identity and index membership are rechecked before actions; missing
files, forged IDs and substituted symlinks are rejected. Saved structured results can
use the existing agent artifact viewer when online; full offline result viewing belongs
to item 21. A rapidly replaced query cannot receive an older process's results; async
result insertion preserves the selected object's identity.

`resource_search_check.py` passes real FTS, Arabic/prefix, source-change, hostile-query,
symlink, forged-ID and malformed-output checks. Existing `recall_check.py` passes.
`os_resource_search_check.py` passes actual keyboard/category/preview/Escape/rapid-query
flows in all seven realms at 1280×720 and 1536×864. Screenshots were inspected.
`os_resource_open_check.py` verifies Open source and Reveal folder actually map an app
on the private QA display with the exact selected path. No host app defaults are changed.

## Selected-source actions and file drops (item 17)

The native source preview adds Copy path and Use with Martin. A request is typed,
reviewed and explicitly sent with the selected local path as data. The source is
revalidated at send time. Offline requests remain editable and never replay on
reconnect. Closing/reopening the same source retains its request draft (20-object bound).
Rapid source changes have distinct pending identities and cannot replace a newer file
with an older reader's reply. No file-drop or clipboard action sends to an agent.

Every orb's visible panel accepts one external local file and opens that preview.
The panel-wide drop receiver handles an installed Hyprland behavior: initial data-device
enter coordinates use the surface centre, so a small orb-only DropArea is never entered
on some drags. The orb lights when subsequent motion reaches it; review still requires
an explicit request. Remote URLs, outside-home sources and substituted symlinks fail.
[Installed Hyprland source](https://github.com/hyprwm/Hyprland/blob/efb50993780079460b0cbed1363e2166a2de1d9f/src/protocols/core/DataDevice.cpp#L712),
[Qt external drag/drop](https://doc.qt.io/qt-6.5/qtquick-externaldraganddrop-example.html).

The object-action approach was informed by [Raycast's selected Quicklink actions](https://www.raycast.com/core-features/quicklinks),
adapted to explicit agent requests and local source identities.
`resource_actions_check.py` passes URI validation, hostile filenames as data and removed
source checks. `os_object_actions_check.py` uses an actual external Qt application and
Wayland drag, not injected QML events: all seven realms pass at both sizes, including
exact clipboard path, offline editing, no reconnect autosend and exactly one explicit
request. Halo additionally verifies Escape/re-drop draft retention and rendered review.

## Command parameters (item 18)

The catalog declares native parameter schemas for volume, brightness and timers.
Searching a name opens editable fields; `volume 35`, `brightness 40`, or
`timer 7 Tea time` prefill them. Fields validate whole numbers and ranges, keep edits
on Escape/failure, and require explicit Run. Device commands execute fixed argv, never
interpolated shell code. Unknown IDs and missing/extra parameters fail. Existing catalog
actions and power confirmations keep their behavior. Anchored simple spoken forms use
the same local parser; compound requests still fall through.

Timers require an online daemon and a matching request acknowledgement. The backend
checks the actual saved reminder before reporting success. A missing acknowledgement
says to check reminders before retrying; nothing retries automatically. Hardware commands
report command completion, not a fabricated observed device value. Preview hardware
changes are explicitly refused.

`command_params_check.py` passes bounded inputs, literal argv, anchored matching and
the actual daemon reminder writer against a disposable file. Existing six catalog tests
pass. `os_command_parameters_check.py` passes actual typing, invalid-range rejection,
hardware-failure receipts, retained edits, offline timers and exact acknowledgements
across all seven realms at both sizes; rendered Halo form inspected. The idle live daemon
was reloaded with no active jobs; its new endpoint acknowledges/rejects an unknown ID
without acting.

## Editable task briefs and agent plans (item 19)

Agent activity opens a native task brief editor. Queued revisions save privately, with
a fingerprint check under the same queue lock that starts work. A stale brief or a job
that already started is refused; the draft remains available. Running Claude jobs receive
an explicit revised-plan guidance message through the existing acknowledged worker
stream. Completed and unsupported Codex jobs show their actual limits. Nothing claims
that guidance rewinds completed actions. Escape/reopen retains drafts; Reload latest
is explicit. Matching request/job IDs prevent unrelated replies from replacing the editor.

Claude TodoWrite stream entries persist as agent-reported steps, with their reported
status. They are distinct from verified outcomes. Plans are fetched for the selected job,
not added to every state broadcast. Job files are mode 0600 and concurrent saves serialize
before atomic replacement. Save/guidance receipts remain visible; missing acknowledgements
never cause automatic retries.

`job_plan_check.py` passes private/concurrent saves, stale-version/start guards and exact
selected guidance. The existing real-subprocess `job_talk_check.py` now also verifies
reported steps arriving from worker stdout and persisting; all previous conversation,
approval, cancellation and fallback checks pass. `os_job_plan_check.py` passes actual
pointer/keyboard edits, disk persistence, draft retention, queued-to-running steering,
reported steps and Codex boundaries in every realm at both sizes. The compact test
explicitly reloads the newer fixture version after the stale-version guard rejects it.
Rendered Halo editor inspected.

## Delegation boundaries (item 20)

Every realm provides an explicit task title, editable brief, starting folder, mission,
connected-service choice and Read & report / Review changes scope. Escape and offline
states retain drafts. Creation requires a matching acknowledgement; missing replies
never trigger retries. The starting folder is a tool boundary, not an OS sandbox.

Scoped Claude workers use restricted configuration and an explicit all-tool Martin
gate. Read-only tasks allow reads and task-local result files; other actions are denied.
Review tasks require exact one-time approval for other actions. Symlink escapes and
unincluded connected services are refused. Scoped tasks cannot fall back to an
unscoped engine. Installed Claude 2.1.284 help and the
[official CLI reference](https://code.claude.com/docs/en/cli-reference) and
[hook reference](https://code.claude.com/docs/en/hooks) verified these controls.

`job_boundaries_check.py`, `job_scoped_worker_check.py` and existing
`job_talk_check.py` pass, including a real isolated worker subprocess.
`os_delegation_check.py` passes actual keyboard/pointer interactions in all seven
realms at 1280×720 and 1536×864: scope selection, service choice, retained drafts
and exactly one explicitly created task persisted with its reviewed metadata.
Rendered Halo sheet inspected.

## Mission results shelf (item 21)

Every realm opens a local results shelf from search or Agent activity. Current mission,
All results and Unassigned filters use persisted metadata; older artifacts stay Unassigned
until explicitly filed. Keep in mission and Unassign use content fingerprints and private
atomic replacement, preserve every original block and acknowledge only completed writes.
New job artifacts carry their actual mission and job ID. The shelf reads the newest
100 saved files in a background process and states that limit.

Saved artifacts render offline in their realm palette with all 21 supported block types,
text scaling, reduced motion and keyboard scrolling. Old choice cards are display-only;
reopening a relative timer does not restart it. Preview limits bound block counts, tables,
charts, text and local image decodes. Remote images are not fetched by preview, including
Markdown/HTML images; source files retain the complete original. Unsupported blocks and
large previews explain how to open the source. Open source, reveal, copy and explicit
agent composition retain their source identity checks.

`result_shelf_check.py` passes real disk identities, private filing, stale-write guards,
original preservation and preview limits. Existing resource search/actions checks pass.
`os_results_shelf_check.py` passes actual filing, Unassign, offline structured reading,
keyboard scroll and Escape in all seven realms at both sizes. The large-display run
refreshes monitor dimensions per pointer action after a resolution transition.
`os_result_blocks_check.py` verifies all 21 actual loaded block delegates across every
realm; a missing-image URL warning found in that sweep was corrected. Halo and Solace
rendered results were inspected.

## Change receipts and recovery (item 22)

Recorded changes now keep distinct recovery copies for same-name paths. Failed restores
put the displaced current file back, persist the actual partial receipt and leave the
checkpoint retryable. A fresh preview lists already recovered paths and only grants
a retry over remaining files; later independent edits to completed paths are untouched.
Copies are retained under the displayed recovery folder, whose path can be copied.
No completion marker is written while supported paths still fail. Unsupported paths
remain explicitly listed; app/external actions and arbitrary scripts are not covered.

Allowed job file writes checkpoint into their own job turn using the worker cwd.
Denied writes do not snapshot. Scoped writes fail closed if checkpoint saving fails.
Turn locking serializes snapshots/recovery and private folders/receipts protect copies.
Review fingerprints are checked inside the recovery lock; tokens remain one-use and
short-lived. Active jobs and workers that have not exited cannot be recovered.
The activity UI matches request IDs, disables duplicate actions while awaiting a reply
and reports missing acknowledgement without retries.

`checkpoint_review_check.py` and `checkpoint_partial_check.py` pass collision, partial
rollback/retry, subsequent-edit preservation, active-worker guards and job hook tests.
Existing scope and real worker checks pass. The full activity regression again passes
approvals, answers, cancellation and reviewed undo in every realm.
`os_recovery_receipts_check.py` passes actual partial receipts, copied clipboard path,
fresh previews and exact retries in all seven realms at both sizes. Halo rendered
retry preview inspected.

## Inspect, correct, exclude and pin memory (item 23)

A native offline library in every realm shows up to 100 notes and 100 recorded
exchanges from the latest 14 log files, with source paths and Remembered/Pinned/Excluded
views. Notes edit their actual source; correcting an exchange saves a new note and
excludes its old chunks from recall, preserving conversation history. Saving is explicit
and version guarded. Escape retains drafts with their original version; Refresh cannot
grant permission to overwrite a newer source. Reload source explicitly replaces the draft.
Search suppresses obsolete query replies and cannot select old results under a new query.

Forget from recall has an inline review: original sources stay on disk and existing
conversation context remains. A private persistent policy excludes notes/chunks from
future search and reindexing; Restore reverses that policy. Immediate lexical index
updates do not load or download a model. Semantic indexing resumes on normal refresh.
Pinning prioritizes the library and contributes up to three relevant, source-checked
pins to future requests when Recall is enabled. Recall caching now includes policy,
index and pinned-source signatures, so repeating an identical request cannot reuse
a newly excluded memory. Note edits have recorded file checkpoints.

`memory_control_check.py` passes real notes/logs, lexical search, stale guards,
correction files, untouched history, exclusion across extraction/search, restoration,
pin context and the actual daemon cache method. Existing Recall regression checks
pass, including incremental indexing, FTS/Arabic, migration, model switching and
concurrent updates; resource search checks also pass.
`os_memory_library_check.py` and `os_memory_correction_check.py` pass real pointer/
keyboard editing, retained offline drafts, pins, reviewed exclusion/restoration and
correction notes in all seven realms at both sizes. The exchange fixtures use distinct
record identities between runs because the exclusion policy correctly survives them.
The native stale-draft test verifies refusal, retained text, and explicit reload of the
independent newer source. Halo rendered library inspected.

## Reviewed saved routines (item 24)

Every realm has a native offline editor for up to eight stored actions, ordered steps,
validated parameters and a mission label. Opening, saving, and selecting a routine
never executes it. Running checks the saved definition and current catalog action
versions. Sensitive steps pause for approval; launching an app pauses before the next
step. Stop prevents future steps. Receipts survive restarts; unconfirmed or interrupted
effects cannot be automatically replayed. Deleting a definition retains run receipts
and records a recoverable file checkpoint. Escape retains the unsaved draft.

`routines_check.py` passes actual ordered command effects, approvals, stop, duplicate
step refusal, catalog change refusal, interruption and parameter validation.
`os_routines_check.py` passes in all seven realms at compact and larger sizes with
real pointer/keyboard input, literal parameters, the actual reminder writer, ordered
commands, approval pauses and durable receipts. Halo approval screen inspected.

## Supported application appearance (item 25)

The realm forge now produces GTK3 widget themes and foot profiles from the same
palette, fonts and shape tokens as Qt/Kvantum. GTK3 inherits the installed Adwaita
base and supplies explicit focus, hover, selected, disabled, switch and field states.
Kvantum no longer inherits dark-template white labels in light-realm checkboxes,
radio buttons, toolboxes, progress and other uncovered widget sections. The native
delegation switch uses realm tokens and keyboard focus; routine fields support Tab
navigation, and saved-routine search identities use their stable definition IDs.

`martin-experience` applies GTK settings, GNOME appearance preferences and XSettings
alongside the existing Qt/KDE styling. A managed final foot include supplies realm
fonts and colors while preserving user bindings, scrollback and other settings.
The complete terminal config is validated before replacement. Private snapshots
retain previous settings; application failure restores the changed config files.
Realm application preserves existing icon SVGs, including hand-edited icons; a fresh
install builds missing icons. Existing terminal windows require reopening to read
their new config; applications with their own styling retain their supported limits.

GTK4/libadwaita receives appearance through a Martin read-only XDG Settings backend:
exact realm RGB accent, light/dark preference, reduced motion and supported font,
icon and cursor settings. It watches complete atomic realm/preference files and
publishes changes. Unknown settings are refused, and incomplete files retain the
last complete values. A Martin-session portal preference selects it only for Settings;
other portal handlers retain existing defaults. Backend discovery includes user data,
and first installation reloads the frontend. No global GTK4 CSS is injected.
Libadwaita maps RGB accents to its supported nearest accent color; it cannot reproduce
the complete Kvantum/GTK3 widget design. The live Halo portal returns
`(0.6039215686, 0.6666666667, 1.0)`; GTK4 reports Geist 10 and dark mode.

`app_appearance_check.py` passes real foot validation, retained GTK settings,
terminal bindings and scaling, repeated realm application, private backups, and
actual invalid-config rollback. `appearance_portal_check.py` passes the real backend
and standard XDG frontend on a private bus across all seven realms, including
accent values, light/dark, reduced motion, unknown-key refusal and incomplete-file
retention. `os_app_appearance_check.py` renders actual installed Qt/Kvantum, GTK3,
GTK4/libadwaita through that frontend, and foot in every realm. Qt palette/font,
GTK font/scheme/accent and native-window presence are checked. Halo GTK3, Solace Qt,
Monolith libadwaita and Tide foot renders inspected.

The final compact accessibility pass exercises routines, delegation, memory and rich
results in all seven realms at 125% text with reduced motion. The final picker pass
opens/previews/closes 20 times: IPC opening checks 0.198–0.367 seconds, RSS
310.2–318.4 MiB and ending at 314.8 MiB. These are responsiveness checks, not frame
render-time measurements. The long-running disposable compositor was killed during
an earlier rendering attempt; its SIGKILL has no compositor core or confirmed OOM
evidence. Private Hyprland portal helpers showed teardown crashes. Restricting the
appearance test frontend to its Settings backend and restarting the disposable desktop
allowed the complete render pass; the live compositor and services stayed healthy.

Integration references: [XDG Settings backend](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.impl.portal.Settings.html),
[portal selection](https://flatpak.github.io/xdg-desktop-portal/docs/portals.conf.html),
[GTK settings](https://docs.gtk.org/gtk4/class.Settings.html), and
[libadwaita portal accent conversion](https://github.com/GNOME/libadwaita/blob/main/src/adw-settings-impl-portal.c).

Final `os_preview_check.py --native-sheets` passes actual create, intention, rename,
window previews, app/control routes, close confirmation and preservation of three real
app windows in every realm. Shell supervisor normal exit, error propagation and
invalid-socket recovery checks pass. Live Martin, shell and portal services are active
with zero restarts; Hyprland reports no configuration errors. All 25 items complete.
