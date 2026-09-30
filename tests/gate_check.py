"""Confirmation gate regression cases: what must ask the user, and what must not."""
from martin.gate import classify_shell as C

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
}
MUST_NOT = [
    # code written through heredocs mentions mail; it isn't sending any (Horus job, 2026-09-30)
    "cd /home/guda/src/horusrepair && python3 - <<'EOF'\np='src/features/settings/mail.ts'\nimport sendmail_helper\nEOF",
    "cat > src/email/template.ts <<EOF\nconst mail = sendmail(x); rm -rf /\nEOF\nnpm test",
    "grep -rn mail src/ | head",
    "npm ci && npm test",
    "rm -rf /tmp/scratch",
]

fails = [(c, w, C(c)) for c, w in MUST_ASK.items() if C(c) != w] + [(c, None, C(c)) for c in MUST_NOT if C(c)]
for c, w, got in fails:
    print(f"FAIL {c[:70]!r}: want {w}, got {got}")
print("PASS: gate" if not fails else f"{len(fails)} failures")
raise SystemExit(bool(fails))
