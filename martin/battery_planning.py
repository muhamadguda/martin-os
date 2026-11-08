"""Local battery energy/rate estimates with explicit reserve and workload limits."""
import json
from pathlib import Path
import sys


def number(path):
    try:return int(path.read_text().strip())
    except (OSError,ValueError):return None


def word(path):
    try:return path.read_text().strip()
    except OSError:return ''


def readings(root=Path('/sys/class/power_supply')):
    batteries=[];ac=False
    for supply in sorted(root.glob('*')):
        kind=word(supply/'type')
        if kind!='Battery':
            if number(supply/'online')==1:ac=True
            continue
        if number(supply/'present')==0:continue
        now=number(supply/'energy_now');full=number(supply/'energy_full');design=number(supply/'energy_full_design');rate=number(supply/'power_now')
        voltage=number(supply/'voltage_now')
        if now is None or full is None:
            charge=number(supply/'charge_now');capacity=number(supply/'charge_full');nominal=number(supply/'voltage_min_design') or voltage
            if charge is not None and capacity is not None and nominal and nominal>0:
                now=charge*nominal/1000000;full=capacity*nominal/1000000
                original=number(supply/'charge_full_design');design=original*nominal/1000000 if original else None
        if rate is None:
            current=number(supply/'current_now')
            if current is not None and voltage and voltage>0:rate=abs(current)*voltage/1000000
        status=word(supply/'status');percent=number(supply/'capacity')
        batteries.append(dict(name=supply.name,status=status,percent=percent if percent is not None and 0<=percent<=100 else None,
                              energy=now/1000000 if now is not None and now>=0 else None,
                              full=full/1000000 if full and full>0 else None,
                              rate=abs(rate)/1000000 if rate is not None else None,
                              health=round(100*full/design,1) if full and design and design>0 else None))
    return batteries,ac


def handle(request,root=Path('/sys/class/power_supply')):
    minutes=request.get('minutes',60);reserve=request.get('reserve',20)
    if type(minutes)is not int or not 15<=minutes<=480 or type(reserve)is not int or not 0<=reserve<=50:
        raise ValueError('Plan 15–480 minutes with a reserve of 0–50%.')
    batteries,ac=readings(root);usable=None;margin=None
    if batteries and not ac and all(b['status']=='Discharging' and b['energy'] is not None and b['full'] is not None and b['rate'] is not None and b['rate']>0 for b in batteries):
        energy=sum(max(0,min(b['energy'],b['full'])-b['full']*reserve/100) for b in batteries);draw=sum(b['rate'] for b in batteries)
        usable=round(60*energy/draw);margin=usable-minutes
    if not batteries:text='No battery is available. This computer may be running on mains power.'
    elif ac or any(b['status'] in ('Charging','Full') for b in batteries):text='External power or charging is reported. Runtime planning resumes while discharging.'
    elif usable is None:text='Runtime is unavailable: the battery did not report complete energy and discharge-rate readings.'
    elif margin>=0:text=f'About {usable} minutes above your {reserve}% reserve at the current draw. Your {minutes}-minute plan has about {margin} minutes of margin.'
    else:text=f'About {usable} minutes above your {reserve}% reserve at the current draw. Your plan is about {-margin} minutes longer; connect power or shorten it.'
    return dict(ok=True,batteries=batteries,onAC=ac,minutes=minutes,reserve=reserve,usableMinutes=usable,margin=margin,text=text,caveat='Estimate from the current discharge rate, not a guarantee. Workload, temperature and battery calibration change runtime.')


def main():
    try:
        raw=sys.stdin.read(16385)
        if len(raw)>16384:raise ValueError('Battery request is too large.')
        reply=handle(json.loads(raw))
    except (OSError,ValueError,TypeError,KeyError):reply=dict(ok=False,text='Battery readings or plan inputs are unavailable. Refresh with a valid plan.')
    print(json.dumps(reply))
if __name__=='__main__':main()
