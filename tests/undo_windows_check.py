#!/usr/bin/env python3
"""Undo through the real hook, with real commands in a throwaway folder: what each one changed comes back."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import checkpoints as C, cli, host  # noqa: E402
import io  # noqa: E402

ps = shutil.which("pwsh") or shutil.which("powershell")


def look(root):
    return {p.relative_to(root).as_posix(): p.read_text() for p in root.rglob("*") if p.is_file()}


with tempfile.TemporaryDirectory(prefix="martin undo ") as name:                # a space in the path, on purpose
    home = Path(name).resolve(); work = home / "my files"
    with patch.object(C, "ROOT", home / "checkpoints"), patch.object(C, "HOME", home):
        def turn(n, tool, inp, do, job=None):
            shutil.rmtree(work, ignore_errors=True)
            (work / "sub").mkdir(parents=True)
            for f in ("one.txt", "two.txt", "sub/deep.txt"):
                (work / f).write_text("before " + f)
            before = look(work)
            C.set_turn(n)
            env = {"MARTIN_JOB": job} if job else {}
            with patch.dict(os.environ, env), patch("sys.stdin", io.StringIO(json.dumps(dict(tool_name=tool, tool_input=inp, cwd=str(work))))):
                assert cli.checkpoint_hook() == 0
            do(inp)
            assert look(work) != before, f"{n} changed nothing"
            return before

        def bash(i): subprocess.run(host.shell(i["command"]), cwd=work, check=True)
        def posh(i): subprocess.run([ps, "-NoProfile", "-NonInteractive", "-Command", i["command"]], cwd=work, check=True)
        one = work / "one.txt"
        cases = [("write", "Write", {"file_path": str(one)}, lambda i: one.write_text("after")),
                 ("new file", "Write", {"file_path": str(work / "new.txt")}, lambda i: (work / "new.txt").write_text("after")),
                 ("edit", "Edit", {"file_path": one.as_posix()}, lambda i: one.write_text("after")),
                 ("bash rm", "Bash", {"command": "rm one.txt"}, bash),
                 ("bash rm -r", "Bash", {"command": f'rm -rf "{(work / "sub").as_posix()}"'}, bash),
                 ("bash mv", "Bash", {"command": "mv one.txt moved.txt"}, bash)]
        if host.WINDOWS:
            cases += [("ps remove", "PowerShell", {"command": "Remove-Item one.txt"}, posh),
                      ("ps remove folder", "PowerShell", {"command": f'Remove-Item -Recurse -Force "{work / "sub"}"'}, posh),
                      ("ps move", "PowerShell", {"command": "Move-Item one.txt moved.txt"}, posh),
                      ("ps set", "PowerShell", {"command": "Set-Content -Path one.txt -Value after"}, posh)]
        bad = []
        for n, tool, inp, do in cases:
            before = turn(n.replace(" ", "-"), tool, inp, do)
            r = C.undo()
            ok = r["ok"] and look(work) == before
            print("PASS" if ok else "FAIL", n, "" if ok else (r, look(work)))
            bad += [] if ok else [n]
        # "Undo that" is about what he just did for you, not about what a check or the nightly tidy-up wrote since.
        before = turn("asked", "Edit", {"file_path": str(one)}, lambda i: one.write_text("after"))
        for job, kind, title in (("chk", "check", "Check: news"), ("drm", "job", "Dream: tidy memory")):
            (home / "Martin/jobs" / job).mkdir(parents=True)
            (home / "Martin/jobs" / job / "job.json").write_text(json.dumps(dict(kind=kind, title=title)))
            C.save([str(work / "two.txt")], "Write", turn="job-" + job)
        r = C.undo()
        assert r["turn"] == "asked" and look(work) == before, r
        assert C.undo("job-chk")["ok"]                                           # still there when asked for by name
    assert not bad, bad
print("PASS undo puts back written, edited, new, deleted and moved files, and skips background errands")
