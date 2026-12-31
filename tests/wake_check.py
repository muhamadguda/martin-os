"""What wakes MARTIN: being called, not being mentioned. And what is overheard isn't written down."""
import contextlib, io, os, sys
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import daemon
for heard in ('Hey Martin.', 'Martin', 'Mr. Martin.', 'I Martin open', 'Yes. Martin, what time is it', 'and so hey Martin what',
              'What time is it, Martin?', 'what time is it Martin', 'excuse me Martin can', 'Okay, Martin.', 'Leave Martin'):
    assert daemon.called(heard, 'martin'), heard
for heard in ('Are you right here with Dave Martin?', 'The application stores in Martin.', 'I met the famous singer Ricky Martin', 'we talked about Martin.', "I'll leave Martin Gates.", 'Burke has death in Martin D.', 'I bought a smart okay.', '', 'the Martini bar'):
    assert not daemon.called(heard, 'martin'), heard
woken = []
for heard, wakes in (('Our secret is in Martin D.', False), ('Hey Martin.', True)):
    ears = NS(wake_verify=True, word='martin', m=NS(asr=NS(name='parakeet', transcribe=lambda w, h=heard: h), state='idle',
                                                  wake=lambda preroll: woken.append(1)))
    out = io.StringIO()
    os.environ.pop('MARTIN_TRACE_WAKE', None)
    with contextlib.redirect_stdout(out):
        daemon.Ears._verify_wake(ears, b'\0' * 64000)
    assert bool(woken) == wakes and 'secret' not in out.getvalue(), out.getvalue()
print('PASS woken when called, not when mentioned, and overheard words stay out of the log')
from martin.daemon import called as _c
assert all(_c(x, "martin") for x in ("Hey Marton.", "Okay Martine.", "Hey Martin.", "Hey, Mark then.", "Hey Markin.")) and not any(_c(x, "martin") for x in ("Hey mom.", "Hey Mark.", "Hey Maria.", "Hi Marcus, come in.", "Hey market is closed", "Mark then left."))
