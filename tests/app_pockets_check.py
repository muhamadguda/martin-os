"""Check pocket placement bounds, rotated/scaled outputs, and saved-state validation."""
import unittest
from martin import app_pockets as P


class Geometry(unittest.TestCase):
    def test_placement_fits_scaled_and_rotated_outputs(self):
        for transform in (0, 1, 2, 3):
            for scale in (1, 1.5, 2):
                screen=dict(width=2560,height=1440,x=-1000,y=200,scale=scale,transform=transform)
                at,size=P.placement({'layout':dict(width=.8,height=.8,x=.9,y=.9)},screen)
                w,h=P.logical(screen)
                self.assertGreaterEqual(at[0],screen['x']+16)
                self.assertGreaterEqual(at[1],screen['y']+46)
                self.assertLessEqual(at[0]+size[0],screen['x']+w-16)
                self.assertLessEqual(at[1]+size[1],screen['y']+h-90)

    def test_offscreen_window_learns_valid_layout(self):
        screen=dict(width=1280,height=720,x=0,y=0,scale=1)
        saved=P.layout(dict(size=[2000,1500],at=[-300,-100]),screen)
        state=dict(schema=1,items=[dict(id='a'*32,name='Notes',member=None,layout=saved)])
        P.validate(state)
        at,size=P.placement(state['items'][0],screen)
        self.assertEqual(at,[16,46])
        self.assertLessEqual(size[0],1248)
        self.assertLessEqual(size[1],584)

    def test_corrupt_layout_and_id_rejected(self):
        for item in [dict(id='a;exit',name='Notes'),dict(id='a'*32,name='Notes',layout={'width':'1;exit'}),dict(id='a'*32,name='Notes',layout={'width':float('nan')})]:
            with self.assertRaises(ValueError):P.validate(dict(schema=1,items=[item]))


if __name__=='__main__':unittest.main()
