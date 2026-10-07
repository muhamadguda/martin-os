"""Display identity and saved-mode validation checks without altering a desktop."""
import unittest
from martin import display_setups as D


class Setups(unittest.TestCase):
    def monitor(self):
        return dict(name='HDMI-A-1',make='Example',model='Panel',serial='123',description='Panel 123',
                    width=1920,height=1080,x=1536,y=0,scale=1.25,refreshRate=60,transform=1,activeWorkspace=dict(id=2,name='2'))

    def test_topology_ignores_layout_and_order(self):
        first=self.monitor();second=dict(first,name='eDP-1',serial='456')
        self.assertEqual(D.topology([first,second]),D.topology([dict(second,x=-100),dict(first,width=2560,scale=2)]))

    def test_topology_distinguishes_different_hardware(self):
        first=self.monitor()
        self.assertNotEqual(D.topology([first]),D.topology([dict(first,serial='other')]))

    def test_mode_validation_rejects_invalid_and_injected_values(self):
        first=self.monitor()
        for changed in [dict(name='HDMI-A-1;exit'),dict(scale=float('nan')),dict(width='1920;exit'),dict(transform=9),dict(refreshRate=0)]:
            with self.assertRaises(ValueError):D.monitor_rule(dict(first,**changed))

    def test_invalid_window_geometry_is_rejected_before_restore(self):
        snapshot=dict(monitors=[self.monitor()],windows=[dict(identity={},workspace=dict(id=1,name='1'),floating=True,at=[0,'exit'],size=[400,300])])
        with self.assertRaises(ValueError):D.validate_snapshot(snapshot)


if __name__=='__main__':unittest.main()
