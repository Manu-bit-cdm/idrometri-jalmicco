import json,gzip,time,urllib.parse,urllib.request
from datetime import datetime,timedelta,timezone
from concurrent.futures import ThreadPoolExecutor
def g(u):
    e=None
    for k in range(3):
        try:return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'idrometri-jalmicco'}),timeout=120))
        except urllib.error.HTTPError as x:e=f'{x.code} {x.read()[:300]}';time.sleep(4)
        except Exception as x:e=str(x);time.sleep(4)
    return {'errore':e}
out={'suolo':{},'pioggia':{}}
P={'jalmicco':(45.91,13.37),'cormons':(45.96,13.47),'prepotto':(46.05,13.48),'stregna':(46.12,13.58)}
fine=datetime.now(timezone.utc).replace(tzinfo=None)
V='soil_moisture_0_to_7cm,soil_moisture_7_to_28cm,soil_moisture_28_to_100cm'
for n,(a,b) in P.items():
    for mod,ini in(('era5_land','2016-01-01'),('ecmwf_ifs','2017-01-01')):
        d=g(f'https://archive-api.open-meteo.com/v1/archive?latitude={a}&longitude={b}&start_date={ini}&end_date={fine-timedelta(days=1):%Y-%m-%d}&hourly={V}&models={mod}&timezone=UTC')
        if 'hourly' in d:
            h=d['hourly'];out['suolo'][f'{n}/{mod}']={'t0':h['time'][0],**{k:[None if x is None else round(x,3) for x in h[k][::6]] for k in h if k!='time'}}
        else:out['suolo'][f'{n}/{mod}']=d
        time.sleep(3)
    d=g(f'https://api.open-meteo.com/v1/forecast?latitude={a}&longitude={b}&hourly={V},soil_moisture_0_to_1cm,soil_moisture_3_to_9cm,soil_moisture_9_to_27cm,soil_moisture_27_to_81cm&past_days=60&forecast_days=3&timezone=UTC')
    out['suolo'][f'{n}/prev']={'t0':d['hourly']['time'][0],**{k:v[::6] for k,v in d['hourly'].items() if k!='time'}} if 'hourly' in d else d
    d=g(f'https://api.open-meteo.com/v1/forecast?latitude={a}&longitude={b}&hourly={V}&models=ecmwf_ifs&past_days=60&forecast_days=3&timezone=UTC')
    out['suolo'][f'{n}/prev_ifs']={'t0':d['hourly']['time'][0],**{k:v[::6] for k,v in d['hourly'].items() if k!='time'}} if 'hourly' in d else d
B='https://monitor.protezionecivile.fvg.it/api';Z=datetime(2025,10,16);job=[]
for s in(189,141,48,517,210):
    out['pioggia'][s]={};a=Z
    while a<fine:job.append((s,a));a+=timedelta(days=45)
def fai(j):
    s,a=j;q=urllib.parse.urlencode({'from':f'{a:%Y-%m-%d %H:%M:%S}','to':f'{a+timedelta(days=45):%Y-%m-%d %H:%M:%S}','last':10000,'offset':0},quote_via=urllib.parse.quote)
    for m in g(f'{B}/stations/{s}/sensors/53/measures?{q}').get('measures',[]):
        if m.get('value') is not None and m['dt'][14:16]=='00':out['pioggia'][s][m['dt'][:13]]=round(float(m['value']),1)
with ThreadPoolExecutor(4) as ex:list(ex.map(fai,job))
open('storico.json.gz','wb').write(gzip.compress(json.dumps(out).encode(),9))
