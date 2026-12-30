---
name: pc-care
description: Find out why this Windows PC is slow, hot, full, noisy or crashing, and look after updates and startup programs. Use for "why is it slow", "what's using my disk", "what starts with Windows", "update my apps", "it crashed".
---
# Looking after the PC

Measure first, name the cause, then offer one fix. Change nothing until the user agrees.

Slow, hot or loud
- Now: `mcp__argus__get_overview`, then `mcp__argus__list_processes`. Earlier: `mcp__argus__find_history_events`,
  then `mcp__argus__get_history_moment` for the time they mention.
- Without Argus: `Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 Name,CPU,WorkingSet`. CPU there
  is total seconds since the program started, not the current load.

Disk full
- `Get-PSDrive -PSProvider FileSystem`. Then the big folders of one place at a time, not the whole disk at once.
- Never delete to find out. Show what's large and what it's for. Safe to suggest: Settings > System > Storage
  (`martin open ms-settings:storagesense`), the recycle bin, old downloads the user recognises.

Startup: `mcp__argus__list_startup_items`; switching them off is in `martin open ms-settings:startupapps`.

Updates: `winget upgrade` lists; `winget upgrade --id <id> --exact` does one. Close the app first. Windows' own:
`martin open ms-settings:windowsupdate`.

Crashes and restarts
- `Get-WinEvent -FilterHashtable @{LogName='System';Level=1,2;StartTime=(Get-Date).AddDays(-2)} -MaxEvents 20`
- `Get-WinEvent -FilterHashtable @{LogName='Application';ProviderName='Application Error'} -MaxEvents 10`
- An unknown code or event: search it with `mcp__learn__microsoft_docs_search`, without names or paths from this PC.

Don't suggest registry cleaners, "optimizers", or turning off Defender, updates or User Account Control.
