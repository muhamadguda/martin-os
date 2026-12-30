"""Real disk results, stable identities, stale filing and bounded offline previews."""
import json,os,tempfile
from pathlib import Path
from unittest.mock import patch
from platform_help import only_mine
from martin import result_shelf as S,resource_search as R
with tempfile.TemporaryDirectory(prefix='mqa-results-') as name,patch.object(Path,'home',return_value=Path(name)):
    root=Path(name)/'Martin/artifacts';root.mkdir(parents=True)
    raw={'id':'qa-result','title':'Outcome','blocks':[{'type':'table','columns':['A']*30,'rows':[[str(i)]*30 for i in range(300)]},{'type':'image','src':'https://invalid.test/image.png'},{'type':'timer','seconds':10},{'type':'text','text':'x'*60000}]+[{'type':'unsupported'}]*100}
    path=root/'qa-result.json';path.write_text(json.dumps(raw))
    rows=S.listing()['items'];assert len(rows)==1 and rows[0]['mission']==''
    art,limited=S.preview(raw);assert limited and len(art['blocks'])==80
    assert len(art['blocks'][0]['columns'])==12 and len(art['blocks'][0]['rows'])==200 and len(art['blocks'][0]['rows'][0])==12
    assert art['blocks'][1]['src']=='' and art['blocks'][2]['type']=='callout' and len(art['blocks'][3]['text'])==50000
    assert raw['blocks'][1]['src'].startswith('https:') and len(raw['blocks'])==104
    selected=rows[0];result=S.file_result(dict(selected,mission='Research'));assert result['previousMission']==''
    assert json.loads(path.read_text())['mission']=='Research' and only_mine(path)
    assert json.loads(path.read_text())['blocks']==raw['blocks']
    try:S.file_result(dict(selected,mission='Home'));raise AssertionError('stale write allowed')
    except ValueError:pass
    fresh=S.listing()['items'][0];assert fresh['mission']=='Research'
    assert R.inspect(fresh)['truncated']
    # Local cached image only; remote URLs and symlink substitutes never render.
    image=Path(name)/'image.png';image.write_bytes(b'fixture')
    art,_=S.preview({'blocks':[{'type':'image','src':image.as_uri()}]});assert art['blocks'][0]['src']==image.as_uri()
    link=Path(name)/'link.png';link.symlink_to(image)
    art,_=S.preview({'blocks':[{'type':'image','src':link.as_uri()}]});assert art['blocks'][0]['src']==''
print('PASS result identities, private filing, stale guards, original preservation and bounded offline previews')
