"""MARTIN's confirmation gate: decides which actions need the user's explicit yes.

Independent of the brain. Claude reaches it through a PreToolUse hook
(`martin gate-hook`, configured in ~/Martin/.claude/settings.json); Codex through
app-server approval requests. Risky -> MARTIN asks by voice (or a notification in
quiet mode); no reachable MARTIN or no answer -> denied. Background jobs use
job_talk: deny now, persist a pending decision, then allow one exact approved retry.
"""

import re
import shlex
import tempfile
from pathlib import Path

from martin.host import WINDOWS

# (pattern on the command line, spoken description)
RISKY_SHELL = [
    (r"(^|[;&|]\s*|\s)(rm|unlink|rmdir|trash-put|gio\s+trash)\s", "delete files"),
    (r"\bfind\b[^|;&]*\s-delete\b", "delete files"),
    (r"\b(shred|wipefs|mkfs(\.\w+)?|fdisk|parted|sgdisk)\b", "wipe or reformat storage"),
    (r"\bdd\b[^|;&]*\bof=", "write raw data to a device or file"),
    (r"\bgit\s+(reset\s+--hard|clean\s+-[a-z]*f|push\b[^|;&]*(--force|-f\b)|branch\s+-D|checkout\s+--\s|restore\b)", "discard or overwrite git history or changes"),
    (r"\bgit\s+push\b", "push code to a remote repository"),
    (r"\bgh\s+(pr|issue|release|repo|gist)\s+(create|merge|close|delete|edit|comment)\b", "publish something on GitHub"),
    (r"\b(pacman|yay|paru)\s+-R\w*\b|\b(pip|pipx|npm|cargo|flatpak|snap|mise)\s+(uninstall|remove)\b", "uninstall software"),
    (r"\b(systemctl|loginctl)\s+(poweroff|reboot|halt|suspend|hibernate|kexec|terminate-session|kill-session)\b"
     r"|\b(shutdown|poweroff|reboot|halt)\b(?!\S)", "shut down, restart or log out"),
    (r"org\.kde\.Shutdown|logoutAndShutdown|logoutAndReboot", "shut down, restart or log out"),
    (r"\bsystemctl\s+(--user\s+)?(stop|disable|mask)\b(?![^|;&]*\bmartin)", "stop or disable a system service"),
    (r"\bcrontab\s+-r\b", "delete all scheduled jobs"),
    (r"\bchmod\s+-R\b|\bchown\s+-R\b", "change permissions on a whole folder"),
    (r"\bcurl\b[^|;&]*(-X\s*(POST|PUT|PATCH|DELETE)|\s--data\b|\s-d\s|\s-F\s|--upload-file|-T\s)"
     r"|\bwget\b[^|;&]*--post", "send data to a website"),
    (r"\b(ssh|scp|rsync|sftp)\b[^|;&]*\w+@|\brsync\b[^|;&]*::", "connect to or copy to another machine"),
    (r"(^|[;&|]\s*|\b(sudo|xargs|env|nohup|exec)\s+)(sendmail|mailx?|msmtp|mutt)\b", "send an email"),
    (r"\bsudo\b", "run a command with administrator rights"),
    (r"(^|[;&|]\s*)>\s*/dev/sd|\b(mv|cp)\b[^|;&]*\s/(etc|usr|boot)/", "change system files"),
]

# Connector (MCP) tools: outward-facing verbs.
RISKY_TOOL = re.compile(r"(send|reply|forward|delete|remove|trash|share|post|publish|invite|"
                        r"create_event|update_event|cancel|purchase|pay|transfer|move_file|rename)", re.I)

# The same, for what PowerShell, cmd and Windows' own programs add. Matched without regard to case, in every
# shell there: Git Bash starts these programs too.
_START = r"(^|[;&|]\s*|\s)"
_WEB = r"\b(invoke-restmethod|invoke-webrequest|irm|iwr|curl|wget)\b"
RISKY_WINDOWS = [
    (r"\bmartin\s+(parts|local)\s+get\b", "download something for me"),
    (r"\b(winget|choco|scoop)\s+(install|upgrade|update|import)\b|\bmartin\s+apps\s+(install|update)\b", "install or update software"),
    (r"\bmartin\s+apps\s+remove\b", "uninstall software"),
    (r"\bmartin\s+repair\s+fix\b", "repair a part of Windows"),
    (r"\bmartin\s+set-setting\b", "change a Windows setting"),
    (r"\bmartin\s+undo-setting\s+(last|\d+)\b", "take back a setting or an install"),
    (r"\bmartin\s+tidy\s+away\b", "move files to the recycle bin"),
    (r"\bmartin\s+code\s+add\b.*--test", "keep a command that will be run again and again"),
    (r"\bmartin\s+update\s+(now|back|auto)\b", "change my own program"),
    (r"\bmartin\s+seen\s+(on|forget)\b", "change the record of what was on your screen"),
    (r"\bmartin\s+phone\s+(on|pair)\b", "open this PC to a phone"),
    (r"\bmartin\s+phone\s+outside\s+on\b", "make this PC reachable from the internet, for your paired phones"),
    (r"\bmartin\s+remote\s+(start|pair|serve)\b", "open this PC to a phone"),
    (r"\bmartin\s+(channel|telegram)\s+(approve|setup|token|hook|start|restart)\b|\bmartin\.telegram_bridge\b", "let somebody reach me over Telegram"),
    (r"\bmartin\s+(vault|people)\s+(rm|forget|level)\b", "change your passwords or known voices"),
    (_START + r"(remove-item|ri|rm|rd|rmdir|del|erase|clear-recyclebin|clear-content)(\s|$)"
     r"|\brobocopy\b[^|;&]*\s/(mir|purge|mov|move)\b|(::|\.)delete(\s|$)|\.(deletefile|deletedirectory|deletefolder)\b",
     "delete files"),
    (r"\b(format-volume|clear-disk|initialize-disk|remove-partition|set-partition|diskpart|bcdedit|bootrec)\b"
     r"|\bformat\s+(/\S+\s+)*[a-z]:|\bcipher\b[^|;&]*\s/w|\bmanage-bde\b", "wipe or reformat storage"),
    (r"\bvssadmin\b[^|;&]*\bdelete\b|\bwbadmin\b[^|;&]*\bdelete\b|\b(disable-computerrestore|clear-eventlog)\b"
     r"|\bwevtutil\b[^|;&]*\b(cl|clear-log)\b", "delete backups or system logs"),
    (r"\b(winget|choco|scoop)\b[^|;&]*\b(uninstall|remove|rm)\b|\buninstall-(package|module|script)\b"
     r"|\bremove-appx\w*|\bmsiexec\b[^|;&]*\s[/-](x|uninstall)\b|\bdisable-windowsoptionalfeature\b", "uninstall software"),
    (r"\b(stop|restart)-computer\b|\bshutdown\s+[-/]|\blogoff\b|\bsetsuspendstate\b", "shut down, restart or log out"),
    (r"\bstop-service\b|\bset-service\b|\bsc\s+(\\\\\S+\s+)?(stop|delete|config)\b|\bnet\s+stop\b"
     r"|\b(unregister|disable)-scheduledtask\b|\bschtasks\b[^|;&]*\s/(delete|end|change)\b", "stop or disable a system service"),
    (r"\b(icacls|takeown|set-acl|cacls)\b", "change permissions on a whole folder"),
    (r"\bset-executionpolicy\b|\b(set|add|remove)-mppreference\b|\bnetsh\b[^|;&]*\b(firewall|advfirewall)\b"
     r"|\b(new|set|remove|disable)-netfirewall\w+", "change Windows security settings"),
    (r"\bnet\s+(user|localgroup)\s+\S+\s+\S|\b(new|remove|set|disable)-localuser\b|\badd-localgroupmember\b",
     "change who can use this PC"),
    (r"\breg\s+(delete|import|restore)\b|\bremove-itemproperty\b|\breg\s+add\s+(hklm|hkey_local_machine)"
     r"|\b(set|new)-item(property)?\b[^|;&]*(hklm:|hkey_local_machine)|\bregedit\b[^|;&]*\s/s\b"
     r"|currentversion\\+run(once)?\b", "change the Windows registry"),
    (_WEB + r"[^|;&]*\s-(m(e(t(h(od?)?)?)?)?)\s+(post|put|patch|delete)\b|" + _WEB + r"[^|;&]*\s-(body|infile|form)\b"
     r"|\.(upload(string|file|data|values)|post|put|patch|send)(async|taskasync)?\s|\bstart-bitstransfer\b[^|;&]*upload",
     "send data to a website"),
    (r"\b(invoke-expression|iex)\b|\s-(e|ec|enc\w*|encodedcommand)\s+[a-z0-9+/=]{16,}"
     r"|\b(mshta|certutil\b[^|;&]*-(urlcache|decode)|regsvr32|bitsadmin)\b", "run a hidden or downloaded script"),
    (r"\b(enter|new)-pssession\b|\b(invoke-command|icm)\b[^|;&]*-(cn|computername|session)\b|\bpsexec\w*|\bmstsc\b",
     "connect to or copy to another machine"),
    (r"\bsend-mailmessage\b", "send an email"),
    (r"\s-verb\s+runas\b|(^|[;&|]\s*)(runas|gsudo)\s", "run a command with administrator rights"),
    (r"(>|\b(mv|cp|move|copy|mi|ci|cpi|xcopy|robocopy|(move|copy|new|rename)-item|(set|add)-content|out-file|tee-object)\b)"
     r"[^|;&]*([a-z]:|/[a-z])[\\/]+(windows|program files)", "change system files"),
]

# MARTIN must not take off his own limits (guardrails.py): only what adds to them goes without a question.
LOOSER = re.compile(r"\bmartin(\.exe)?\s+(panic\s+off|private\s+off|limits\s+(rm|set\b[^|;&\n]*\bnormal)|vault\s+(rm|show|export))\b"
                    r"|\.config[\\/]+martin[\\/]+(limits|PANIC|PRIVATE|claude-settings|vault|tools)|\b47800\b", re.I)

# Buttons and keys martin-ui asks about before it presses them.
RISKY_PRESS = re.compile(r"\b(delete|remove|erase|wipe|format|uninstall|send|submit|post|publish|reply|forward|"
                   r"pay|purchase|buy|order|checkout|transfer|empty trash|discard|don.?t save|overwrite|"
                   r"sign out|log ?out|shut ?down|restart|reboot|power ?off|factory|reset|revoke|"
                   r"permanently|move to trash|trash|allow|approve|authori[sz]e|grant)\b", re.I)
RISKY_KEYS = {"shift+delete", "ctrl+return", "ctrl+enter", "ctrl+shift+delete"}


HEREDOC = re.compile(r"(\S+)?[^\n]*?<<-?\s*(['\"]?)(\w+)\2[^\n]*\n")
SHELLS = re.compile(r"(^|[;&|(/\\]\s*|\s)((ba|z|da|k)?sh|pwsh|powershell|cmd)(\.exe)?(\s|$)|\bssh\b", re.I)


def strip_heredocs(cmd: str) -> str:
    """Drop heredoc bodies fed to anything but a shell: `python3 - <<EOF` code and
    `cat > file <<EOF` contents are data for another program, not shell commands, and
    matching words inside them ("mail", "rm") made false alarms. A body fed to bash/sh/ssh
    is shell, so it stays."""
    out, pos = [], 0
    while True:
        m = HEREDOC.search(cmd, pos)
        if not m:
            out.append(cmd[pos:])
            return "".join(out)
        line_start = cmd.rfind("\n", 0, m.start()) + 1
        head = cmd[line_start:m.end()]
        end = re.compile(r"^\t*" + re.escape(m.group(3)) + r"\s*$", re.M).search(cmd, m.end())
        body_end = end.start() if end else len(cmd)
        out.append(cmd[pos:m.end()])
        if SHELLS.search(head.split("<<")[0]):
            out.append(cmd[m.end():body_end])
        pos = body_end


_PROGRAMS = "|".join(("rm", "rmdir", "rd", "del", "unlink", "find", "format", "diskpart", "shutdown", "reg", "sc", "net", "curl",
                      "wget", "git", "gh", "ssh", "scp", "rsync", "robocopy", "schtasks", "runas", "msiexec", "winget"))


def _windows_forms(cmd: str) -> list[str]:
    """The command as the shells there may read it: quotes and brackets as gaps; then without the characters a
    shell drops inside a word (Rem`ove-Item, d^el, "r"m); then without backslashes too, which Git Bash drops.
    Programs come out as their plain lower-case name, whatever folder or .exe they were called with."""
    joined = re.sub(r"[\"'`^]", "", cmd)
    forms = []
    for c in (cmd, joined, joined.replace("\\", "")):
        c = re.sub(r"[\"'`^(){}$@]", " ", c)
        c = re.sub(rf"(?i)(?:\S*[\\/])?\b({_PROGRAMS})(?:\.(?:exe|com|cmd|bat))?(?=\s|$)", lambda m: m.group(1).lower(), c)
        forms.append(" ".join(re.sub(r"(?i)\.(exe|com|cmd|bat)(?=\s|$)", "", c).split()))
    return forms


def classify_shell(cmd: str, windows: bool = WINDOWS, powershell: bool = False) -> str | None:
    """Return a spoken description if the shell command needs confirmation, else None."""
    if not powershell:                       # PowerShell has no heredocs: there `<<` is just text
        cmd = strip_heredocs(cmd)
    # Normalise wrappers so they can't hide a command: bash -lc '…', "…", `…`, $(…),
    # and absolute paths like /usr/bin/rm.
    c = re.sub(r"[\"'`()$]", " ", cmd)
    c = re.sub(r"(?<![\w.-])/(?:usr/)?(?:local/)?s?bin/", " ", c)
    c = " ".join(c.split())
    for pat, desc in RISKY_SHELL:
        if re.search(pat, c):
            if desc == "delete files" and (_only_scratch_windows(cmd, powershell) if windows else _only_scratch(c)):
                continue                     # the rest of the line still counts: "rm /tmp/x && git push"
            return desc
    if windows:
        for c in _windows_forms(cmd):
            for flags, (pat, desc) in [*((re.I, r) for r in RISKY_WINDOWS), *((0, r) for r in RISKY_SHELL)]:
                if re.search(pat, c, flags):
                    if desc == "delete files" and _only_scratch_windows(cmd, powershell):
                        continue
                    return desc
    return None


def _only_scratch(c: str) -> bool:
    """rm -rf limited to scratch places MARTIN owns is fine."""
    try:
        verb = re.search(r"\b(rm|unlink|rmdir|trash-put)\b", c)
        args = [a for a in shlex.split(c[verb.end():]) if not a.startswith("-")] if verb else []
        if any(ch in c[verb.end():] for ch in ";&|") if verb else True:
            return False                     # compound command: don't risk it
    except ValueError:
        return False
    return bool(args) and all(".." not in a and (
        a.startswith("/tmp/") or "/Martin/artifacts/" in a or "/Martin/outputs/" in a
        or a.startswith(("~/Martin/artifacts/", "~/Martin/outputs/"))) for a in args)


def _only_scratch_windows(cmd: str, powershell: bool = False) -> bool:
    """One plain delete, whose every path is inside the temp folder or MARTIN's own outputs."""
    m = re.fullmatch(r"\s*(rm|unlink|rmdir|rd|ri|del|erase|remove-item)\s+([^;&|\n`^(){}<>]+)", cmd, re.I)
    if not m:
        return False
    home, temp = Path.home().as_posix().lower(), Path(tempfile.gettempdir()).as_posix().lower()
    roots = [temp + "/", *(f"{home}/martin/{d}/" for d in ("artifacts", "outputs"))]
    if not powershell:
        roots.append("/tmp/")                # Git Bash's name for the temp folder; C:\tmp in PowerShell
    paths = 0
    for a in re.findall(r"\"[^\"]*\"|'[^']*'|[^\s,]+", m.group(2)):
        a = a.strip("\"'").replace("\\", "/").lower()
        if re.fullmatch(r"-[\w:]+|/[a-z]", a):
            continue                         # -Recurse, -rf, /s
        for name, real in (("$env:temp", temp), ("%temp%", temp), ("$home", home), ("$env:userprofile", home),
                           ("%userprofile%", home)):
            if a.startswith(name + "/"):
                a = real + a[len(name):]
        if a.startswith("~/"):
            a = home + a[1:]
        a = re.sub(r"^/([a-z])/", r"\1:/", a)
        root = next((r for r in roots if a.startswith(r)), None)
        if not root or ".." in a or "$" in a or "%" in a or re.match(r"[*?/]|$", a[len(root):]):
            return False
        paths += 1
    return paths > 0


def classify_tool(tool: str, tool_input: dict) -> str | None:
    """Claude tool call -> description if it needs confirmation."""
    if tool in ("Bash", "Monitor", "PowerShell"):          # Monitor runs a shell command until it prints
        cmd = str(tool_input.get("command", ""))
        if LOOSER.search(re.sub(r"[\"'`^]", "", cmd)):
            return "loosen the limits you set for me"
        if m := re.search(r"\btools?\W{1,3}keep\W+([a-z0-9-]+)", cmd):
            from martin import tools
            return tools.question(m[1])
        return classify_shell(cmd, WINDOWS or tool == "PowerShell", tool == "PowerShell")
    path = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit") and re.search(r"[\\/]\.config[\\/]+martin[\\/]", path):
        return "change my own settings"
    if tool.startswith("mcp__") and RISKY_TOOL.search(tool.split("__")[-1]):
        verb = tool.split("__")[-1].replace("_", " ")
        service = tool.split("__")[1].replace("claude_ai_", "").replace("_", " ")
        return f"{verb} using {service}"
    return None


def describe(cmd: str, desc: str) -> str:
    short = cmd if len(cmd) <= 80 else cmd[:77] + "…"
    return f"{desc} ({short})"
