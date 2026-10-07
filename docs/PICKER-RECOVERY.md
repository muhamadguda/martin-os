# Realm picker: opening freeze and visual refinement

## Observed failure

The live shell logged millions of `QSocketNotifier: Invalid socket 139` warnings.
Its service recorded a 5.9 GiB memory peak. Its text log reached 1,620,467,712
bytes, filling the 1.6 GiB `/run/user/1000` tmpfs. Replacement shell registration
files were empty while this filesystem was full. A bounded first/last diagnostic
sample is retained in `~/diagnostics/martin-picker-freeze/`.

Opening a fresh isolated picker did not reproduce the failure: 20 baseline cycles
had stable RSS. An upstream report for Quickshell 0.3.1 / Qt 6.11.2 describes
Loader/Repeater and asynchronous FileView lifetime failures, but does not prove
that MARTIN has the identical cause:
https://github.com/quickshell-mirror/quickshell/issues/1183

## Changes

- Keep picker previews resident; opening no longer constructs and tears down a
  Loader containing seven asynchronous FileViews and poster delegates.
- Use two bounded full-screen backdrop textures, replacing seven simultaneous
  full-screen decodes. Delay hover preview by 90 ms and crossfade after decode.
- Reduce poster decodes to 512 px; center the four/three rows, align typography,
  add restrained selection motion and a clear entry action. Click previews;
  double-click, Enter or the entry button travels. Existing apps stay open.
- Fade the entire gallery over a transparent surface on entrance and exit.
  Closing releases exclusive keyboard focus immediately; the 160 ms exit keeps
  the resident window visible only until the fade finishes. Reopening interrupts
  the exit and animates from its current opacity.
- Supervise the shell: encountering the exact invalid-socket warning terminates
  the broken child and returns failure so systemd restarts the realm shell.
- Bound shell memory and journal rate. Do not use LimitFSIZE: it also limits
  GPU memory-backed files and caused a verified SIGXFSZ during Vulkan startup.

## Validation

`python3 tests/os_shell_recovery_check.py` verifies normal exit, error propagation
and prompt invalid-socket recovery with a disposable child.
`python3 tests/os_picker_check.py /tmp/mqa-<id>/run 20` verifies actual opening,
keyboard preview wrapping, Escape, response time and bounded memory in a disposable
Hyprland instance. Live opening and dismissing also succeeded after restoration.
The final transition pass completed another 20 cycles at 1280×720: opening checks
took 0.148–0.317 seconds, with RSS falling from 245.7 to 240.1 MiB. These are IPC
responsiveness measurements, not frame-time measurements. The final 1280×720
gallery screenshot was visually inspected.

The underlying upstream descriptor/thread failure has not been reproduced in a
fresh shell. The lifecycle change reduces its suspected trigger; supervision
contains the observed failure if it recurs. Overnight stability remains to verify.

After the complete UX/application styling changes, another isolated 1280×720 pass
completed 20 opens, seven keyboard previews per opening, and Escape. Opening checks
were 0.198–0.367 seconds; RSS stayed within 310.2–318.4 MiB, ending at 314.8 MiB.
The test checks new log output during its run, preserving earlier diagnostic history.
