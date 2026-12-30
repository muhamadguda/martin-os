"""File recovery guards; every file is inside a disposable temporary directory."""
import tempfile
from pathlib import Path
from unittest.mock import patch
from martin import checkpoints as cp
from martin import checkpoint_review as review

with tempfile.TemporaryDirectory(prefix="martin-recovery-check-") as temp:
    root = Path(temp)
    with patch.object(cp, "ROOT", root / "checkpoints"), patch.object(cp, "HOME", root):
        existing = root / "document.txt"
        created = root / "new.txt"
        existing.write_text("before")
        cp.save([existing, created], "Write", "turn-1")
        existing.write_text("after")
        created.write_text("new content")
        preview = review.preview("turn-1")
        assert len(preview["files"]) == 2
        existing.write_text("later edit")
        rejected = review.request(dict(action="undo", token=preview["token"]))
        assert not rejected["ok"] and existing.read_text() == "later edit" and created.exists()
        fresh = review.preview("turn-1")
        result = review.apply(fresh["token"])
        assert result["ok"] and existing.read_text() == "before" and not created.exists()
        assert (cp.ROOT / "turn-1" / "redo").exists()
        assert next((cp.ROOT / "turn-1" / "removed").glob("*/new.txt")).read_text() == "new content"
        assert not review.request(dict(action="undo", token=fresh["token"]))["ok"]
        assert review.recent()[0]["undone"]
        cp.save([existing], "Edit", "turn-2")
        existing.write_text("another version")
        selected = review.preview("turn-2")
        cp.save([root / "extra.txt"], "Write", "turn-2")
        assert not review.request(dict(action="undo", token=selected["token"]))["ok"]
        assert existing.read_text() == "another version"
        missing = review.preview("turn-2")
        backup = next((cp.ROOT / "turn-2" / "files").iterdir())
        backup.unlink()
        assert not review.request(dict(action="undo", token=missing["token"]))["ok"]
        assert not review.request(dict(action="preview", turn="../../arbitrary"))["ok"]
print("PASS reviewed file restore, recovery copies, changed-file/manifest/backup guards and one-use tokens")
