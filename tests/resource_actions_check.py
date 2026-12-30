"""Dropped local sources and explicit object requests cannot execute shell text."""
import json,os,tempfile
from pathlib import Path
from unittest.mock import patch
from martin import resource_search as r
with tempfile.TemporaryDirectory() as directory:
 home=Path(directory);file=home/'notes $(touch forbidden).txt';file.write_text('Selected source data')
 with patch.object(r,'home',return_value=home):
  reply=r.dropped({'url':file.as_uri()});assert reply['body']=='Selected source data';obj=reply['resource'];assert obj['kind']=='attachment'
  request=r.context(dict(obj,instruction='Summarize the source'))['request'];assert 'Summarize' in request and json.dumps(str(file)) in request
  for url in ['https://example.com/file','file://remote'+str(file),'file:///etc/passwd',file.as_uri()+'?query=bad']:
   try:r.dropped({'url':url});raise AssertionError(url)
   except ValueError:pass
  file.unlink()
  try:r.context(dict(obj,instruction='Read'));raise AssertionError('Removed source accepted')
  except ValueError:pass
print('PASS local URI selection, special filenames as data, explicit request, remote/removed/outside-home source rejection')
