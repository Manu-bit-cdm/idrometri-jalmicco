import json,gzip,time,urllib.parse,urllib.request
from datetime import datetime,timedelta,timezone
from concurrent.futures import ThreadPoolExecutor
def g(u):
    for k in range(4):
        try:return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'idrometri-jalmicco'}),timeout=120))
        except Exception:time.sleep(4)
    return {}
B='https://monitor.protezionecivile.fvg.it/api';Z=datetime(2025,10,16);fine=datetime.now(timezone.utc).replace(tzinfo=None);job=[];out={}
S=(207,550,29,30,91,122,7,55,203)
for s in S:
    out[s]={};a=Z
    while a<fine:job.append((s,a));a+=timedelta(days=45)
def fai(j):
    s,a=j;q=urllib.parse.urlencode({'from':f'{a:%Y-%m-%d %H:%M:%S}','to':f'{a+timedelta(days=45):%Y-%m-%d %H:%M:%S}','last':10000,'offset':0},quote_via=urllib.parse.quote)
    for m in g(f'{B}/stations/{s}/sensors/24/measures?{q}').get('measures',[]):
        if m.get('value') is not None and m['dt'][14:16] in('00','30'):out[s][m['dt'][:16]]=round(float(m['value']),2)
with ThreadPoolExecutor(4) as ex:list(ex.map(fai,job))
out['info']={s:g(f'{B}/stations/{s}') for s in S}
open('storico.json.gz','wb').write(gzip.compress(json.dumps(out).encode(),9))
