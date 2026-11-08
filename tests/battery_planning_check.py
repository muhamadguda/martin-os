from pathlib import Path
import tempfile
import unittest
from martin.battery_planning import handle
class Checks(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def supply(self,name,**fields):
        p=self.root/name;p.mkdir(exist_ok=True)
        for key,value in fields.items():(p/key).write_text(str(value))
        return p
    def test_energy_reserve_and_plan_margin(self):
        self.supply('BAT0',type='Battery',status='Discharging',capacity=50,energy_now=30000000,energy_full=60000000,energy_full_design=75000000,power_now=12000000)
        r=handle(dict(minutes=60,reserve=20),self.root);self.assertEqual(r['usableMinutes'],90);self.assertEqual(r['margin'],30);self.assertEqual(r['batteries'][0]['health'],80)
        self.assertEqual(handle(dict(minutes=120,reserve=20),self.root)['margin'],-30)
    def test_charge_units_and_current_conversion(self):
        self.supply('BAT0',type='Battery',status='Discharging',charge_now=2500000,charge_full=5000000,voltage_now=12000000,voltage_min_design=12000000,current_now=1000000)
        self.assertEqual(handle({},self.root)['usableMinutes'],90)
    def test_unknown_rate_ac_missing_and_reserve_exceeded(self):
        p=self.supply('BAT0',type='Battery',status='Discharging',capacity=10,energy_now=6000000,energy_full=60000000)
        self.assertIsNone(handle({},self.root)['usableMinutes']);(p/'power_now').write_text('10000000')
        self.assertEqual(handle({},self.root)['usableMinutes'],0)
        self.supply('AC',type='Mains',online=1);self.assertIsNone(handle({},self.root)['usableMinutes'])
        self.assertEqual(handle({},Path(self.tmp.name)/'missing')['batteries'],[])
    def test_invalid_plans_and_partial_multiple_batteries(self):
        for request in [dict(minutes=0),dict(minutes=True),dict(reserve=51)]:
            with self.assertRaises(ValueError):handle(request,self.root)
        self.supply('BAT0',type='Battery',status='Discharging',energy_now=30000000,energy_full=60000000,power_now=10000000)
        self.supply('BAT1',type='Battery',status='Discharging',capacity=50)
        self.assertIsNone(handle({},self.root)['usableMinutes'])
if __name__=='__main__':unittest.main()
