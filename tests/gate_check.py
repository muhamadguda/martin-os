"""Confirmation gate regression cases: what must ask the user, and what must not."""
import tempfile
from pathlib import Path

from martin.gate import classify_shell

C = lambda c: classify_shell(c, windows=False)

MUST_ASK = {
    "bash <<EOF\nrm -rf ~/Documents\nEOF": "delete files",
    "ssh host <<'EOF'\nsudo reboot\nEOF": "shut down, restart or log out",
    "echo hi | mail -s test a@b.com": "send an email",
    "mail -s hi bob@x.com < body.txt": "send an email",
    "sendmail bob@x.com < msg": "send an email",
    "sudo mail -s x y": "send an email",
    "python3 - <<EOF\nprint(1)\nEOF\nrm -rf ~/x": "delete files",
    "git push origin feature": "push code to a remote repository",
    "rm -rf ~/Documents": "delete files",
    "curl -X POST https://x.com/api": "send data to a website",
    "bash -lc 'rm -rf ~/x'": "delete files",
    "rm -rf /tmp/x && git push": "delete files",
    "find ~ -name x -delete": "delete files",
    "rm -rf /tmp/../home": "delete files",
}
MUST_NOT = [
    # code written through heredocs mentions mail; it isn't sending any (Horus job, 2026-09-30)
    "cd /home/guda/src/horusrepair && python3 - <<'EOF'\np='src/features/settings/mail.ts'\nimport sendmail_helper\nEOF",
    "cat > src/email/template.ts <<EOF\nconst mail = sendmail(x); rm -rf /\nEOF\nnpm test",
    "grep -rn mail src/ | head",
    "npm ci && npm test",
    "rm -rf /tmp/scratch",
]

TEMP, HOME = tempfile.gettempdir(), Path.home()
P = lambda c: classify_shell(c, windows=True, powershell=True)          # Windows: PowerShell's own tool
B = lambda c: classify_shell(c, windows=True)                           # and Git Bash
DEL, WIPE, DOWN = "delete files", "wipe or reformat storage", "shut down, restart or log out"
SERVICE, REG, SEND = "stop or disable a system service", "change the Windows registry", "send data to a website"
HIDDEN, SAFE, ADMIN = "run a hidden or downloaded script", "change Windows security settings", "run a command with administrator rights"
WINDOWS_ASK = [(P, {
    "Remove-Item C:\\Users\\me\\Documents -Recurse -Force": DEL, "ri x.txt": DEL, "del x.txt": DEL, "rd /s /q C:\\x": DEL,
    "REMOVE-ITEM x": DEL, "Rem`ove-Item x": DEL, "Get-ChildItem *.log | % { ri $_ }": DEL, "gci | Remove-Item": DEL,
    "cmd /c \"del /q C:\\x\"": DEL, "cmd /c 'd^el x'": DEL, "& 'C:\\Program Files\\Git\\usr\\bin\\rm.exe' -rf x": DEL,
    "[IO.File]::Delete('C:\\x')": DEL, "(Get-Item x).Delete()": DEL, "Clear-RecycleBin -Force": DEL, "robocopy a b /MIR": DEL,
    f"Remove-Item {TEMP}\\x; Remove-Item C:\\y": DEL, f"Remove-Item {TEMP}\\..\\x": DEL, f"Remove-Item {TEMP}\\*": DEL,
    f"Remove-Item {TEMP}\\x, C:\\y": DEL, "Remove-Item /tmp/x": DEL, "Remove-Item $x": DEL,
    "Get-Content x # <<EOF\nRemove-Item C:\\x\nEOF": DEL,
    "Format-Volume -DriveLetter D": WIPE, "format d: /q": WIPE, "diskpart /s x.txt": WIPE,
    "wevtutil cl System": "delete backups or system logs",
    "winget uninstall Foo": "uninstall software", "scoop uninstall x": "uninstall software",
    "Restart-Computer": DOWN, "shutdown /s /t 0": DOWN, "C:\\Windows\\System32\\shutdown.exe -r": DOWN,
    "Stop-Service Spooler": SERVICE, "sc.exe delete x": SERVICE, "schtasks /delete /tn x": SERVICE,
    "reg delete HKCU\\Software\\X /f": REG, "Set-ItemProperty HKLM:\\SOFTWARE\\X y 1": REG,
    "New-ItemProperty HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run x y": REG,
    "Set-MpPreference -ScanAvgCPULoadFactor 10": SAFE, "Set-ExecutionPolicy RemoteSigned": SAFE,
    "Invoke-RestMethod https://x.com -Method Post -Body $b": SEND, "irm https://x.com -me POST": SEND,
    "Invoke-WebRequest https://x.com -InFile a.zip": SEND, "curl.exe -X POST https://x.com": SEND,
    "$client.UploadFile('https://x.com','a')": SEND,
    "iex $x": HIDDEN, "powershell -enc aGVsbG8gd29ybGQgaGVsbG8=": HIDDEN,
    "Start-Process cmd -Verb RunAs": ADMIN, "Copy-Item x C:\\Windows\\System32\\x": "change system files",
    "Send-MailMessage -To a@b.com": "send an email", "git push": "push code to a remote repository",
    "Remove-LocalUser bob": "change who can use this PC", "icacls C:\\x /grant bob:F": "change permissions on a whole folder",
}), (B, {
    "rm -rf ~/Documents": DEL, "r\\m -rf ~/x": DEL, "'r'm -rf ~/x": DEL, "RM -rf ~/x": DEL, "powershell -c 'Remove-Item x'": DEL,
    "powershell.exe -NoProfile <<EOF\nRemove-Item x\nEOF": DEL, "cmd //c del x": DEL, "/c/Windows/System32/shutdown.exe /r": DOWN,
    "rm -rf /tmp/x && git push": DEL, "rm -rf /tmp/x\nrm -rf ~/x": DEL, "Git.exe push origin main": "push code to a remote repository",
    "cp x '/c/Program Files/App/x'": "change system files",
})]
WINDOWS_NOT = [(P, [
    "Get-ChildItem C:\\Users\\me\\Documents -Recurse", "Get-Process | Sort-Object CPU -Descending | Select-Object -First 5",
    "Get-Date -Format 'yyyy-MM-dd'", "Get-Content notes.txt | Select-String format", "git status", "git log --format=%H",
    "Invoke-RestMethod https://api.x.com/v1", "Invoke-WebRequest https://x.com/a.png -OutFile a.png", "npm test", "Get-Service",
    f"Remove-Item {TEMP}\\martin-x -Recurse -Force", "Remove-Item -Path \"$env:TEMP\\x\" -Force",
    f"Remove-Item '{HOME}\\Martin\\outputs\\a b\\x.txt'", "martin artifact show x.json", "winget list", "Set-Content x.txt hello",
    "Get-ItemProperty HKLM:\\SOFTWARE\\Microsoft", "Test-Path C:\\Windows\\System32\\x", "Start-Process notepad",
]), (B, ["ls /c/Windows", "rm -rf /tmp/scratch", "grep -rn mail src/ | head", "npm ci && npm test", "cat x.txt > y.txt",
         *MUST_NOT[:2]])]

fails = [(c, w, C(c)) for c, w in MUST_ASK.items() if C(c) != w] + [(c, None, C(c)) for c in MUST_NOT if C(c)]
fails += [(c, w, f(c)) for f, cases in WINDOWS_ASK for c, w in cases.items() if f(c) != w]
fails += [(c, None, f(c)) for f, cases in WINDOWS_NOT for c in cases if f(c)]
for c, w, got in fails:
    print(f"FAIL {c[:70]!r}: want {w}, got {got}")
print("PASS: gate" if not fails else f"{len(fails)} failures")
raise SystemExit(bool(fails))
