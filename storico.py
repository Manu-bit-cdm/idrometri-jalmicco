import json, urllib.request
from concurrent.futures import ThreadPoolExecutor
B='https://monitor.protezionecivile.fvg.it/api'
def g(p):
    for k in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(B+p,headers={'User-Agent':'idrometri-jalmicco'}),timeout=60))
        except Exception as e:
            err=e
    return {'errore':str(err)}
S=g('/stations')
L=S.get('stations') or next(v for v in S.values() if isinstance(v,list))
Z=[s for s in L if 45.75<float(s['lat'])<46.35 and 13.1<float(s['lon'])<13.75]
with ThreadPoolExecutor(3) as ex: R=list(ex.map(lambda s:g(f"/stations/{s['id']}/sensors"),Z))
for s,r in zip(Z,R): s['sensori']=r
json.dump(Z,open('storico.json','w'),ensure_ascii=False)
print(len(L),len(Z))
