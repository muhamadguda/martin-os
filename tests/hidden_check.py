#!/usr/bin/env python3
"""MARTIN's own desktop: a small window is opened, read, filled in and pictured there, and nothing shows on the user's."""
import subprocess, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import hidden as H, uia  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="hidden-check-"))
H.NAME = "MARTINCHECK"; H.FILE = tmp / "h.json"
form = tmp / "form.ps1"
form.write_text('''Add-Type -A System.Windows.Forms; $f=New-Object Windows.Forms.Form -Property @{Text="Hidden test";Width=420;Height=260}
$t=New-Object Windows.Forms.TextBox -Property @{Name="Who";AccessibleName="Who";Top=20;Left=20;Width=200}; $b=New-Object Windows.Forms.Button -Property @{Text="Greet";Top=60;Left=20}
$l=New-Object Windows.Forms.Label -Property @{Text="nothing yet";Top=100;Left=20;Width=300}; $b.Add_Click({$l.Text="Hello "+$t.Text}); $f.Controls.AddRange(@($t,$b,$l)); [void]$f.ShowDialog()''')
H._command = lambda t: ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(form)]
code = f"import sys;from pathlib import Path;from martin import hidden as H, uia;uia.gate=lambda w: sys.exit('asked: '+w);H.NAME='MARTINCHECK';sys.exit(H.ui(sys.argv[1:]))"
def ui(*a, ok=True):
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", code, *a], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert (r.returncode == 0) == ok, (a, r.stdout[-600:], r.stderr[-900:])
    return r.stdout + r.stderr
front = uia.user32.GetForegroundWindow()
try:
    assert "own desktop" in H.open_("test")
    for _ in range(60):
        if "Hidden test" in ui("windows"): break
        time.sleep(0.3)
    see = ui("see"); assert "Greet" in see, see
    assert not [w for w in uia.windows() if "Hidden test" in w["title"]], "it shows on the user's desktop"
    ui("set", "Who", "Lena"); out = ui("click", "Greet"); assert "Hello Lena" in out or "Hello Lena" in ui("see"), out
    pic = tmp / "p.png"; ui("shot", "--out", str(pic))
    from PIL import Image
    im = Image.open(pic); assert im.width > 200 and len(im.convert("RGB").getcolors(1 << 20)) > 3, "an empty picture"
    assert "real pointer" in ui("drag", "1,1", "2,2", ok=False)
finally:
    said = H.end()
assert "Closed 1" in said and H.started() == []
print("hidden: ok")
