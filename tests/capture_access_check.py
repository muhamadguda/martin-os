import unittest
from martin.capture_access import inspect
class Checks(unittest.TestCase):
    def test_capture_streams_and_paused_access(self):
        objs=[dict(id=i,type='PipeWire:Interface:Node',info=dict(state=state,props={'media.class':media,'application.name':'QA '+str(i)})) for i,media,state in [(1,'Stream/Input/Audio','running'),(2,'Stream/Input/Video','paused'),(3,'Stream/Output/Audio','running'),(4,'Audio/Source','running')]]
        r=inspect(objs);self.assertEqual([s['id'] for s in r['streams']],[1,2]);self.assertTrue(r['streams'][0]['active']);self.assertFalse(r['streams'][1]['active'])
    def test_empty_unknown_and_missing_metadata(self):
        self.assertIn('not covered',inspect([])['text'])
        r=inspect([dict(id=1,type='PipeWire:Interface:Node',info=dict(props={'media.class':'Stream/Input/Audio'})),dict(id=2,type='PipeWire:Interface:Port')]);self.assertEqual(r['streams'][0]['state'],'unknown');self.assertEqual(r['streams'][0]['app'],'Unnamed application')
if __name__=='__main__':unittest.main()
