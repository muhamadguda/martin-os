"""What wakes MARTIN: being called, not being mentioned. And what is overheard isn't written down."""
import contextlib, io, os, sys, threading
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from martin import daemon
for heard in ('Hey Martin.', 'Martin', 'Mr. Martin.', 'I Martin open', 'Yes. Martin, what time is it', 'and so hey Martin what',
              'What time is it, Martin?', 'what time is it Martin', 'excuse me Martin can', 'Okay, Martin.', 'Leave Martin'):
    assert daemon.called(heard, 'martin'), heard
for heard in ('Are you right here with Dave Martin?', 'The application stores in Martin.', 'I met the famous singer Ricky Martin', 'we talked about Martin.', "I'll leave Martin Gates.", 'Burke has death in Martin D.', 'I bought a smart okay.', '', 'the Martini bar'):
    assert not daemon.called(heard, 'martin'), heard
# He hears two seconds: a name at the edge of them only begins or ends the sentence when it is quiet there.
assert not daemon.called('My brother Martin.', 'martin', ends=False) and daemon.called('what time is it Martin', 'martin') and daemon.called('Hey Martin.', 'martin', False, False)
assert not daemon.called('Martin yesterday in the', 'martin', begins=False) and daemon.called('the day. Martin, what time is it', 'martin', False, False)
import numpy as np
loud, quiet = np.full(16000, 4000, np.int16), np.zeros(16000, np.int16)
class V:                                                # a stand-in: loud is speech
    reset = lambda self: None
    __call__ = lambda self, b: float(abs(int(b[0])) > 100)
at = lambda *parts: daemon.edges(np.concatenate(parts).tobytes(), V())
assert at(loud, quiet) == (False, True) and at(quiet, loud) == (True, False) and at(loud, loud) == (False, False) and at(quiet, loud, quiet) == (True, True)
woken = []
for heard, wakes in (('Our secret is in Martin D.', False), ('Hey Martin.', True)):
    ears = NS(wake_verify=True, word='martin', vad_wake=V(), wake_lock=threading.Lock(), m=NS(asr=NS(name='parakeet', transcribe=lambda w, h=heard: h), state='idle',
                                                  wake=lambda preroll: woken.append(1)))
    out = io.StringIO()
    os.environ.pop('MARTIN_TRACE_WAKE', None)
    with contextlib.redirect_stdout(out):
        daemon.Ears._verify_wake(ears, b'\0' * 64000)
    assert bool(woken) == wakes and 'secret' not in out.getvalue(), out.getvalue()
print('PASS woken when called, not when mentioned, and overheard words stay out of the log')
from martin.daemon import called as _c
assert all(_c(x, "martin") for x in ("Hey Marton.", "Okay Martine.", "Hey Martin.", "Hey, Mark then.", "Hey Markin.")) and not any(_c(x, "martin") for x in ("Hey mom.", "Hey Mark.", "Hey Maria.", "Hi Marcus, come in.", "Hey market is closed", "Mark then left."))
