import json,gzip,time,urllib.request
def g(u):
    for k in range(3):
        try:return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'idrometri-jalmicco'}),timeout=120))
        except urllib.error.HTTPError as x:e=f'{x.code} {x.read()[:300]}';time.sleep(4)
        except Exception as x:e=str(x);time.sleep(4)
    return {'errore':e}
o={}
P={'jalmicco':(45.91,13.37),'merlana':(45.95,13.32),'trivignano':(45.945,13.34),'percoto':(45.975,13.32),'smlonga':(45.935,13.29),'mereto':(45.925,13.32),'pavia':(45.995,13.30)}
la=','.join(str(v[0]) for v in P.values());lo=','.join(str(v[1]) for v in P.values())
V='soil_moisture_0_to_7cm,soil_moisture_7_to_28cm,soil_moisture_28_to_100cm'
o['ifs']=g(f'https://api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&hourly={V}&models=ecmwf_ifs&past_days=30&forecast_days=1&timezone=UTC')
W='soil_moisture_0_to_1cm,soil_moisture_1_to_3cm,soil_moisture_3_to_9cm,soil_moisture_9_to_27cm,soil_moisture_27_to_81cm'
o['icon_d2']=g(f'https://api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&hourly={W}&models=icon_d2&past_days=30&forecast_days=1&timezone=UTC')
o['punti']=P
for n in('merlana','pavia'):
    a,b=P[n];d=g(f'https://archive-api.open-meteo.com/v1/archive?latitude={a}&longitude={b}&start_date=2017-01-01&end_date=2026-12-15&hourly={V}&models=ecmwf_ifs&timezone=UTC')
    o['arch_'+n]={'lat':d.get('latitude'),'lon':d.get('longitude'),**{k:v[::6] for k,v in d.get('hourly',{}).items() if k!='time'}} if 'hourly' in d else d
    time.sleep(2)
open('storico.json.gz','wb').write(gzip.compress(json.dumps(o).encode(),9))
