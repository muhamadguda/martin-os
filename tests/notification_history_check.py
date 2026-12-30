import json
import os
from pathlib import Path
import tempfile
import time
from unittest.mock import patch
from platform_help import only_mine
from martin import notification_history as history

with tempfile.TemporaryDirectory() as directory,patch.dict(os.environ,{'XDG_CONFIG_HOME':directory}):
    row=dict(key='a',noticeId=1,created=time.time(),app='Test',title='Current',body='A notification',active=True)
    assert history.write(dict(items=[row],quiet=True))['ok']
    assert history.read()['items'][0]['body']=='A notification'
    assert history.read()['quiet']
    assert only_mine(history.path())
    rows=[dict(row,key=str(i)) for i in range(150)]
    history.write(dict(items=rows+[dict(row,key='old',created=time.time()-history.MAX_AGE-1)]))
    assert len(history.read()['items'])==100 and history.read()['items'][0]['key']=='50'
    history.write(dict(items=[dict(row,noticeId='broken'),row]))
    assert len(history.read()['items'])==1
    before=history.path().read_bytes()
    try:history.write([])
    except ValueError:pass
    else:raise AssertionError('Malformed input accepted')
    assert history.path().read_bytes()==before
    history.path().write_text('{partial');assert history.read()==dict(quiet=False,items=[])
print('PASS bounded/aged notification metadata, quiet persistence, private permissions and invalid-write protection')
