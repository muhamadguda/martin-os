# Verification status

Physical login exposed a deployment failure: the isolated session's enabled-extension list was empty. On October 10 the extension was enabled in the live session and reported ACTIVE with no extension errors. The session launcher now runs installation against its own settings database before GNOME starts.

The desktop orb and Talk/Stop assistant actions were added after this login. Their installed code requires a fresh GNOME session because the live shell rejected ReloadExtension as unimplemented. The private GNOME integration test passed, including orb attachment and click-to-open; screenshots were inspected. Martin status confirmed the assistant is reachable. Fresh login with the updated code and an actual assistant response remain unverified.

| Item | Status | Evidence |
|---|---|---|
| Three realms, original base wallpapers, animated layers | Working (nested GNOME) | [Passing result](/home/guda/diagnostics/martin-gnome/result.json) |
| Martin intent save/reopen/park | Working (nested GNOME) | [Passing result](/home/guda/diagnostics/martin-gnome/result.json) |
| Native overview, Quick Settings, calendar, app window | Working (nested GNOME) | [Passing result](/home/guda/diagnostics/martin-gnome/result.json) |
| Motion pause for fullscreen / accessibility / overview | Working (nested GNOME) | [Passing result](/home/guda/diagnostics/martin-gnome/result.json) |
| Disable restores owned appearance | Working (nested GNOME) | [Passing result](/home/guda/diagnostics/martin-gnome/result.json) |
| GDM next boot, both login entries | Prepared | `display-manager.service` points to GDM; active SDDM preserved |
| Fresh GDM login, lock/unlock, physical input, screen reader | Unverified | Requires physical-session verification |
| Actual assistant response from Ask Martin | Unverified | Uses installed CLI; no real automated request sent |

Runtime result is passing and screenshots have been reviewed. Next deliverable: user login after reboot. Reboot/login/lock verification usually takes 5–10 minutes; troubleshooting time cannot be known until that session starts.
