# Shelf integration — 7 October 2026

The persistent floating shelf box has been removed. Shelf access and native file
staging now live in each realm's navigation: Halo's capsule, Monolith's left rail,
Vanguard's telemetry bar, Solace's corner controls, and the Atlas, Tide and
Observatory orb rows. Realm menus also expose the shelf when its control is hidden.

Solace and the shared realm seats now reserve a bottom work area. Their input
masks cover the visible controls, so the transparent part does not intercept clicks.
Halo, Monolith and Vanguard use their existing reserved areas.

Native Wayland drag events reported the centre of large panel surfaces in this
runtime, rather than the actual drop point. OrbSeat now samples the compositor
pointer only during native drags and on release, and routes by the final position
to the shelf or orb. Drops elsewhere no longer activate file review.

Verified in isolated desktops:
- Seven realms: shelf control remains outside a tiled app and opens by actual click,
  at 1536×864 and 1280×720.
- Seven realms: actual external file drop onto the integrated shelf control.
- Clipboard import/copy with Unicode paths, outbound multi-file drag to another app,
  collection creation, persistence after shell restart, unchanged original files.
- Existing realm JavaScript checks, realm Python tests, and six shelf unit tests.

The live desktop was locked at the final visual check, so its unlocked appearance
was not verified. No live compositor, daemon or shell service was restarted.

Reproduce with `tests/os_nested.py --headless --size 1280x720`, then run
`tests/os_shelf_layout_check.py <runtime>` and `tests/os_shelf_check.py <runtime>`.
The pointer and native file fixture binaries are compiled from
`tests/wayland_pointer.c`, `tests/wayland_file_drag.cpp` and
`tests/wayland_file_drop.cpp`. Captures are kept inside the temporary QA directory.

Scope: this checks shelf/navigation integration. It is not a complete visual audit
of every realm sheet, floating window placement, or multi-monitor scaled drag routing.
