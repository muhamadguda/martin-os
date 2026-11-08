"""One persisted, owner-only wake-up; never use the bounded generic alarm loop."""
import asyncio
import re
import time
from datetime import datetime
from zoneinfo import ZoneInfo

KEY = 'wakeup_2026_10_06'
AT = datetime(2026, 10, 6, 15, tzinfo=ZoneInfo('Africa/Cairo')).timestamp()
INTERVAL = 60


def is_awake(text):
    text = text.lower().replace('’', "'").strip(' .!\n\t')
    return text in ("i'm awake", 'i am awake', 'im awake', '/awake', 'انا صاحي', 'أنا صاحي', 'انا صحيت', 'أنا صحيت')


def schedule(store):
    with store() as d:
        owners = list(d['allowed'].items())
        if len(owners) != 1:
            raise ValueError('Wake-up requires exactly one paired owner')
        if KEY not in d:
            uid, owner = owners[0]
            d[KEY] = dict(at=AT, next=AT, status='scheduled', uid=uid,
                          chat=owner['chat'], attempts=0, delivered=0, failures=0)
        return dict(d[KEY])  # idempotent: never rearm an acknowledged wake-up


def acknowledge(store, chat):
    with store() as d:
        a = d.get(KEY)
        if not a or a['chat'] != chat or a['status'] == 'acknowledged':
            return False
        owner = d['allowed'].get(a['uid'], {})
        if owner.get('chat') != chat:
            return False
        a.update(status='acknowledged', acknowledged_at=time.time())
        return True


async def tick(bridge, store):
    now = time.time()
    with store() as d:
        a = d.get(KEY)
        if not a or a['status'] == 'acknowledged' or now < max(a['at'], a['next']):
            return
        if d['allowed'].get(a['uid'], {}).get('chat') != a['chat']:
            return
        # Reserve before network I/O; a crash resumes within a minute.
        a.update(status='ringing', next=now + INTERVAL, attempts=a['attempts'] + 1)
        chat = a['chat']
    try:
        await asyncio.to_thread(bridge.tg.call, 'sendMessage', {
            'chat_id': chat,
            'text': "Wake up, Guda. It's time for your 3 p.m. Cairo wake-up. Reply: I'm awake. I'll repeat every minute until you confirm.",
            'disable_notification': False,
            'reply_markup': {'inline_keyboard': [[{'text': "I'm awake — stop", 'callback_data': 'wake:20261006:awake'}]]},
        }, 20)
    except Exception as exc:
        with store() as d:
            a = d[KEY]
            a['failures'] += 1
            a['last_error'] = type(exc).__name__  # no tokens or network URLs
        return
    with store() as d:
        a = d[KEY]
        a['delivered'] += 1
        a['last_delivered'] = time.time()
        a.pop('last_error', None)
        # Do not overwrite a concurrent acknowledgement.


async def loop(bridge, store):
    while True:
        try:
            await tick(bridge, store)
        except Exception as exc:
            print('wakeup:', type(exc).__name__, flush=True)
        await asyncio.sleep(2)
