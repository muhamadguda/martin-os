"""martin-ui on Windows, against a small window of its own: names, ids, dialogs, passwords and the wrong-window guard."""
import os, subprocess, sys, tempfile, time
from pathlib import Path
if os.name != 'nt':
    print('SKIP Windows only'); sys.exit(0)
os.environ['MARTIN_JOB'] = f'uia-check-{os.getpid()}'      # what the live turn has read must not make this one ask aloud
FORM = r'''
Add-Type -AssemblyName System.Windows.Forms
$f = New-Object Windows.Forms.Form; $f.Text = 'MARTIN hands test'; $f.Width = 420; $f.Height = 420
$t = New-Object Windows.Forms.TextBox; $t.AccessibleName='Notes'; $t.SetBounds(20,20,300,24)
$p = New-Object Windows.Forms.TextBox; $p.AccessibleName='Secret'; $p.UseSystemPasswordChar=$true; $p.Text='hunter2'; $p.SetBounds(20,55,300,24)
$c = New-Object Windows.Forms.CheckBox; $c.Text='Loud'; $c.SetBounds(20,90,120,24)
$b = New-Object Windows.Forms.Button; $b.Text='Count'; $b.SetBounds(20,125,100,30)
$l = New-Object Windows.Forms.Label; $l.Text='pressed 0'; $l.SetBounds(140,130,200,24); $script:n=0
$b.Add_Click({ $script:n++; $l.Text="pressed $($script:n)" })
$m = New-Object Windows.Forms.Button; $m.Text='Ask'; $m.SetBounds(20,165,100,30)
$m.Add_Click({ [void][Windows.Forms.MessageBox]::Show('Inner words','MARTIN inner box') })
$k = New-Object Windows.Forms.Button; $k.Text='Background task'; $k.SetBounds(140,165,150,30)
$d = New-Object Windows.Forms.Panel; $d.BackColor='Red'; $d.SetBounds(20,205,340,120)      # painted: nothing to read
$h = New-Object Windows.Forms.Label; $h.Text='hand idle'; $h.SetBounds(20,335,340,24); $script:x=0
$d.Add_MouseDown({ $script:x=$_.X; [void]$d.Focus() })
$d.Add_MouseUp({ $h.Text = $(if ([Math]::Abs($_.X-$script:x) -gt 50) {'hand dragged'} else {"hand $($_.Button)"}) })
$d.Add_MouseWheel({ $h.Text="hand wheel $($_.Delta)" })
$s = New-Object Windows.Forms.Button; $s.Text='7'; $s.SetBounds(300,125,40,30); $s.Add_Click({ $h.Text='hand seven' })
$f.Controls.AddRange(@($t,$p,$c,$b,$l,$m,$k,$d,$h,$s))
$z = New-Object Windows.Forms.Timer; $z.Interval=90000; $z.Add_Tick({ $f.Close() }); $z.Start()
[void]$f.ShowDialog()
'''


def ui(*args, ok=True):
    r = subprocess.run([sys.executable, '-X', 'utf8', '-m', 'martin.uia', *args], capture_output=True, text=True, encoding='utf8', timeout=30)
    assert (r.returncode == 0) == ok, (args, r.stdout, r.stderr)
    return r.stdout + r.stderr


with tempfile.TemporaryDirectory(prefix='mqa-uia-') as folder:
    script = Path(folder) / 'form.ps1'
    script.write_text(FORM)
    form = subprocess.Popen(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script)], creationflags=0x08000000)
    try:
        end = time.monotonic() + 20
        while 'MARTIN hands test' not in (seen := ui('windows')) and time.monotonic() < end:
            time.sleep(.3)
        w = next(l.split()[0] for l in seen.splitlines() if 'MARTIN hands test' in l)
        ui('focus', w)
        tree = ui('tree', w)
        ID = {name: next(l.split()[0] for l in tree.splitlines() if f'"{name}"' in l) for name in ('Notes', 'Secret', 'Loud', 'Count', 'Ask')}
        assert 'hunter2' not in tree + ui('read', w), 'a password was shown'
        assert 'pressed 1' in ui('click', ID['Count'])
        many = ui('click', '7', 'Count', 'Count')               # by name, a number too, one after the other
        assert 'hand seven' in many and 'pressed 3' in many, many
        assert 'not run' in ui('click', 'Nowhere', 'Count', ok=False)
        assert 'on' in ui('click', ID['Loud'])
        said = ui('set', ID['Notes'], 'hello Gouda')
        assert 'hello Gouda' in said + ui('tree', w), said     # another window may have changed first
        assert 'user fills it in' in ui('set', ID['Secret'], 'x', ok=False)
        t = time.monotonic()
        assert 'Inner words' in ui('click', ID['Ask']) and time.monotonic() - t < 6, 'a dialog held it up'
        # The user switches to another window: a name or a key must not land there.
        box = next(l.split()[0] for l in ui('windows').splitlines() if 'inner box' in l)
        code = ("import ctypes,sys;from martin import uia;w=uia.front();uia.ids.front=w['id']+1;"
                "\nfor a in (['click','OK'],['type','stray'],['key','enter']):\n try:uia.main(a);sys.exit('went to the wrong window')\n"
                " except uia.Stop as e:assert 'last looked at' in str(e),e")
        assert subprocess.run([sys.executable, '-c', code], timeout=30).returncode == 0
        ok = next(l.split()[0] for l in ui('tree', box).splitlines() if 'button "OK"' in l or 'button "Ok"' in l)
        ui('click', ok)
        assert 'inner box' not in ui('windows')
        # "Ask" is a word, not three letters of "Background task".
        import re
        assert not re.search(r'(?<!\w)ask(?!\w)', 'Background task', re.I)
        # A painted area, by the pixels of a picture.
        from PIL import Image
        no = ui('click', '5,5', ok=False)
        assert 'positions come from' in no or 'moved or closed' in no, no       # no picture yet, or one from before
        pic = Path(folder) / 'pic.png'
        assert 'click by its pixels' in ui('shot', w, '--out', str(pic))
        im = Image.open(pic).convert('RGB')
        red = [(x, y) for y in range(0, im.height, 4) for x in range(0, im.width, 4) if im.getpixel((x, y)) == (255, 0, 0)]
        (x1, y1), (x2, y2) = red[0], red[-1]
        a, b = f'{x1 + 20},{(y1 + y2) // 2}', f'{x2 - 20},{(y1 + y2) // 2}'
        assert 'Say what it is' in ui('click', a, ok=False)
        assert 'hand Left' in ui('click', a, 'red area')
        assert 'hand Right' in ui('right', a, 'red area')
        assert 'hand wheel -' in ui('scroll', 'down', '2', a)
        ask = ("import sys;from martin import uia,taint;asked=[];uia.gate=asked.append;taint.sources=lambda *a:SRC;"
               "\nuia.user32.SetProcessDpiAwarenessContext(uia.ctypes.c_void_p(-4))"
               "\nuia.main(sys.argv[1:]);print('asked',asked)")
        def asked(src, *args):
            r = subprocess.run([sys.executable, '-X', 'utf8', '-c', ask.replace('SRC', src), *args], capture_output=True, text=True, encoding='utf8', timeout=30)
            assert r.returncode == 0, r.stderr
            return r.stdout.rsplit('asked', 1)[1]
        assert 'dragged' in ui('drag', a, b) or 'dragged' in ui('tree', w)
        assert '[]' in asked('[]', 'click', a, 'red area')
        assert 'Delete all' in asked('[]', 'click', a, 'Delete all'), 'a risky spot was pressed without asking'
        assert 'red area' in asked('["a page"]', 'click', a, 'red area'), 'outside text could steer an unreadable press'
        subprocess.run([sys.executable, '-c', "from martin import uia;w=uia.find_window('MARTIN hands test');uia.focus(w);next(n for n in uia.tree(w) if n.password).el.SetFocus()"], timeout=30)
        ui('see')
        assert 'user fills it in' in ui('type', 'x', ok=False), 'typed into a password field'
        assert 'MARTIN hands test' not in (ui('close', w), time.sleep(.5), ui('windows'))[2]
    finally:
        form.kill()
print('PASS ids, presses, fields, dialogs without waiting, hidden passwords, no stray clicks or keys, and pressing by picture')
