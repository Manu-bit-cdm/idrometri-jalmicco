import json, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
out = {}
fine = datetime.now(timezone.utc).replace(tzinfo=None)
for sid in (630, 125, 141):
    p = {}
    a = datetime(2026, 3, 18)
    while a < fine:
        b = a + timedelta(days=14)
        q = urllib.parse.urlencode({'from': f'{a:%Y-%m-%d %H:%M:%S}', 'to': f'{b:%Y-%m-%d %H:%M:%S}', 'last': 10000, 'offset': 0}, quote_via=urllib.parse.quote)
        for k in range(4):
            try:
                r = urllib.request.Request(f'https://monitor.protezionecivile.fvg.it/api/stations/{sid}/sensors/24/measures?{q}', headers={'User-Agent': 'idrometri-jalmicco'})
                d = json.load(urllib.request.urlopen(r, timeout=60)); break
            except Exception as e:
                if k == 3: raise
                time.sleep(5)
        for m in d['measures']:
            if m.get('value') is not None:
                p[int(datetime.strptime(m['dt'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc).timestamp()) // 60] = float(m['value'])
        print(sid, a.date(), len(d['measures'])); a = b; time.sleep(1)
    out[sid] = sorted(p.items())
json.dump(out, open('storico.json', 'w'), separators=(',', ':'))
