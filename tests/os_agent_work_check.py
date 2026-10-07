"""Real desktop controls against isolated Jobs and checkpoint APIs over WebSocket."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from unittest.mock import patch
import websockets
from martin import jobs as J, checkpoints as cp, checkpoint_review as review, artifacts as A

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("runtime", type=Path)
args = parser.parse_args()
runtime = args.runtime.resolve()
assert runtime.parent.parent == Path("/tmp") and runtime.parent.name.startswith("mqa-")
home = runtime.parent / "home"
env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"), XDG_RUNTIME_DIR=str(runtime), MARTIN_OS_TEST="1")
env.pop("HYPRLAND_INSTANCE_SIGNATURE", None)

def run(command):
    return subprocess.check_output(command, env=env, text=True, timeout=10).strip()
instance = json.loads(run(["hyprctl", "instances", "-j"]))[0]
env.update(HYPRLAND_INSTANCE_SIGNATURE=instance["instance"], WAYLAND_DISPLAY=instance["wl_socket"])
subprocess.run(["cc", str(ROOT / "tests/wayland_pointer.c"), "-o", "/tmp/martin-qa-pointer", "-lwayland-client"], check=True)

def ipc(verb, *arguments):
    for _ in range(40):
        value=run(["quickshell", "-p", str(ROOT / "os/shell"), "ipc", "call", "shell", verb, *arguments])
        if "Not ready" not in value and (value or verb!="workForm"):return value
        time.sleep(.1)
    raise AssertionError("Shell IPC did not become ready: "+verb)

async def call(verb, *arguments):
    return await asyncio.to_thread(ipc, verb, *arguments)

async def form():
    return json.loads(await call("workForm"))

async def until(predicate):
    end = time.monotonic() + 8
    while not predicate():
        assert time.monotonic() < end, "Backend action did not arrive"
        await asyncio.sleep(.05)

async def click(point):
    assert point, "Control unavailable"
    monitor = json.loads(await asyncio.to_thread(run, ["hyprctl", "monitors", "-j"]))[0]
    await asyncio.to_thread(run, ["/tmp/martin-qa-pointer", "click", str(round(point["x"])), str(round(point["y"])), str(monitor["width"]), str(monitor["height"])])
    await asyncio.sleep(.25)

class Daemon:
    cfg = {"jobs_speak":False}
    state = "idle"
    def push(self, *args, **kwargs): pass
    def notice(self, *args, **kwargs): pass
    def log(self, *args, **kwargs): pass
    def show_artifact(self, artifact): self.opened = artifact

async def main():
    output = Path.home() / "diagnostics/martin-ux-release/02-agent-work"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="martin-agent-work-") as temp, patch.object(J, "ROOT", Path(temp) / "jobs"), patch.object(J, "HOME", Path(temp)), patch.object(cp, "ROOT", Path(temp) / "checkpoints"), patch.object(cp, "HOME", Path(temp)), patch.object(A, "ROOT", Path(temp) / "artifacts"):
        daemon = Daemon()
        jobs = J.Jobs(daemon)
        jobs._pump = lambda: None
        job = J.Job(dict(id="qa-job", title="Prepare the studio", instructions="Review the project", status="running", created=time.time(), started=time.time(), finished=None, activity="Reviewing the files", steps=3, summary="", brain="claude", error="", artifact=None, pid=None, kind="job"))
        job.save(); jobs.jobs[job.id] = job
        artifact = A.prepare(dict(title="Studio ready", blocks=[dict(type="text", text="Completed result contents")]))
        completed = J.Job(dict(job.public(full=True), id="qa-completed", title="Studio ready", status="done", finished=time.time(), summary="The studio is ready.", artifact=artifact["id"]))
        completed.save(); jobs.jobs[completed.id] = completed
        approvals = [dict(id=f"approval-{i}", kind="approval", text=f"Approve isolated action {i}", state="pending", created=time.time(), invocation=dict(tool="Bash", input={"command":f"echo isolated-{i}"}, cwd=temp)) for i in (1,2)]
        jobs._save_pending(job, approvals)
        document = Path(temp) / "document.txt"
        document.write_text("before")
        cp.save([document], "Edit", "qa-file-turn")
        document.write_text("after")
        received = []

        async def handler(socket):
            await socket.send(json.dumps(dict(type="state", state="idle", jobs=jobs.list())))
            async for raw in socket:
                command = json.loads(raw); received.append(command)
                if command.get("cmd") == "job":
                    if command.get("action") == "cancel":
                        jobs.cancel(command["ref"])
                    else:
                        await socket.send(json.dumps(jobs.request(command)))
                elif command.get("cmd") == "checkpoint":
                    await socket.send(json.dumps(review.request(command)))
                await socket.send(json.dumps(dict(type="jobs", jobs=jobs.list())))

        async with websockets.serve(handler, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            await asyncio.sleep(2)  # settle any config reload before overriding the QA endpoint
            await call("previewAgentEndpoint", f"ws://127.0.0.1:{port}")
            deadline = time.monotonic() + 8
            while not (await form())["online"]:
                assert time.monotonic() < deadline, "Activity WebSocket did not reconnect"
                await asyncio.sleep(.1)
            try:
                for realm in ("halo", "monolith", "solace", "vanguard", "atlas", "tide", "observatory"):
                    config = home / ".config/martin/os"
                    for source,target in (("shell/theme.json","theme.json"),("hypr/theme.conf","hypr-theme.conf")):
                        staging = config / (target + ".tmp")
                        shutil.copy2(ROOT / "identity/themes" / realm / source, staging); staging.replace(config / target)
                    await asyncio.to_thread(run,["hyprctl","reload"])
                    await asyncio.sleep(.8)
                    await call("work"); await asyncio.sleep(.4)
                    state = await form()
                    await click(state["filters"][0])
                    state = await form()
                    assert state["open"] and state["online"] and len(state["decisions"]) == 2, state
                    await asyncio.to_thread(run,["grim",str(output / (realm+"-decisions.png"))])
                    await asyncio.to_thread(run,["wtype","-k","Escape"])
                    assert not (await form())["open"]
                await call("work"); await asyncio.sleep(.3)
                state = await form()
                await click(state["decisions"][0]["approve"])
                await until(lambda: any(x.get("action")=="approve" for x in received))
                assert any(x.get("action")=="approve" and x.get("item")=="approval-1" for x in received)
                assert len(jobs.pending(job)) == 1 and jobs.pending(job)[0]["id"] == "approval-2"
                state = await form(); await click(state["decisions"][0]["deny"])
                await until(lambda: not jobs.pending(job))
                jobs.ask(job.id,"Which layout should I use?")
                await call("work"); await asyncio.sleep(.4)
                state = await form()
                assert state["decisions"][0]["id"] == jobs.pending(job)[0]["id"]
                await click(state["decisions"][0]["answer"])
                await asyncio.to_thread(run,["wtype","Use the calm layout."])
                await click((await form())["decisions"][0]["send"])
                await until(lambda: not jobs.pending(job))
                assert any("Use the calm layout." in message for message in jobs.inbox[job.id])
                await click((await form())["stop"])
                await until(lambda: job.status == "cancelled")
                await click((await form())["filters"][2])
                assert (await form())["selected"] == "qa-job" or (await form())["selected"] == "qa-completed"
                state = await form()
                # Explicitly select the completed result if the cancelled job is first.
                if state["selected"] != "qa-completed":
                    await click(next(choice for choice in state["choices"] if choice["id"]=="qa-completed"))
                await click((await form())["result"])
                await until(lambda: hasattr(daemon, "opened"))
                assert daemon.opened["id"] == artifact["id"]
                assert not (await form())["open"]
                await call("work"); await asyncio.sleep(.2)
                await click((await form())["recovery"])
                await asyncio.sleep(.3)
                await click((await form())["choices"][0])
                await asyncio.sleep(.3)
                state = await form()
                assert state["review"]["files"][0]["path"] == str(document)
                await asyncio.to_thread(run,["grim",str(output / "review-files.png")])
                await click(state["undo"])
                await until(lambda: document.read_text() == "before")
                assert (await form())["receipt"].startswith("Undone:")
                print("PASS all seven realm activity layouts, exact approve/deny, selected answer, actual job cancel and reviewed file undo",flush=True)
            finally:
                await call("dismiss")
                await call("previewAgentEndpoint","ws://127.0.0.1:1")

if __name__=="__main__":asyncio.run(main())
