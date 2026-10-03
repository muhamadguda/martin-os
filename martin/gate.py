"""MARTIN's confirmation gate: decides which actions need the user's explicit yes.

Independent of the brain. Claude reaches it through a PreToolUse hook
(`martin gate-hook`, configured in ~/Martin/.claude/settings.json); Codex through
app-server approval requests. Risky -> MARTIN asks by voice (or a notification in
quiet mode); no reachable MARTIN or no answer -> denied. Background jobs use
job_talk: deny now, persist a pending decision, then allow one exact approved retry.
"""

import re
import shlex

# (pattern on the command line, spoken description)
RISKY_SHELL = [
    (r"(^|[;&|]\s*|\s)(rm|unlink|rmdir|trash-put|gio\s+trash)\s", "delete files"),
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

SAFE_DELETE_ROOTS = ("/tmp/", "~/Martin/artifacts/", "~/Martin/outputs/")


HEREDOC = re.compile(r"(\S+)?[^\n]*?<<-?\s*(['\"]?)(\w+)\2[^\n]*\n")
SHELLS = re.compile(r"(^|[;&|(]\s*|\s)(ba|z|da|k)?sh(\s|$)|\bssh\b")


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


def classify_shell(cmd: str) -> str | None:
    """Return a spoken description if the shell command needs confirmation, else None."""
    cmd = strip_heredocs(cmd)
    # Normalise wrappers so they can't hide a command: bash -lc '…', "…", `…`, $(…),
    # and absolute paths like /usr/bin/rm.
    c = re.sub(r"[\"'`()$]", " ", cmd)
    c = re.sub(r"(?<![\w.-])/(?:usr/)?(?:local/)?s?bin/", " ", c)
    c = " ".join(c.split())
    for pat, desc in RISKY_SHELL:
        if re.search(pat, c):
            if desc == "delete files" and _only_scratch(c):
                return None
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
    home = "/home/"
    return bool(args) and all(
        a.startswith("/tmp/") or "/Martin/artifacts/" in a or "/Martin/outputs/" in a
        or a.startswith(("~/Martin/artifacts/", "~/Martin/outputs/")) for a in args)


def classify_tool(tool: str, tool_input: dict) -> str | None:
    """Claude tool call -> description if it needs confirmation."""
    if tool == "Bash":
        return classify_shell(str(tool_input.get("command", "")))
    if tool.startswith("mcp__") and RISKY_TOOL.search(tool.split("__")[-1]):
        verb = tool.split("__")[-1].replace("_", " ")
        service = tool.split("__")[1].replace("claude_ai_", "").replace("_", " ")
        return f"{verb} using {service}"
    return None


def describe(cmd: str, desc: str) -> str:
    short = cmd if len(cmd) <= 80 else cmd[:77] + "…"
    return f"{desc} ({short})"
