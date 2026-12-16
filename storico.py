import gzip,json,urllib.request
B='https://meteo.arso.gov.si/uploads/probase/www/observ/surface/text/sl/'
o={}
for n in ('BREGINJ','AJDOV-INA_DOLENJE','KRN','BOVEC'):
    try: o[n]=urllib.request.urlopen(urllib.request.Request(B+f'observationAms_{n}_history.html',headers={'User-Agent':'idrometri-jalmicco'}),timeout=40).read().decode()
    except Exception as e: o[n]=str(e)
open('storico.json.gz','wb').write(gzip.compress(json.dumps(o).encode()))
