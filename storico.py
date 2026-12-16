import json,gzip,re,urllib.request
import xml.etree.ElementTree as ET
B='https://meteo.arso.gov.si/uploads/probase/www/observ/surface/text/sl/'
out={}
K=('tsValid_issued_UTC','rr_val','rrHh','tp_1h_acc','tp_24h_acc','tp_12h_acc')
for n in ('BREGINJ','KRN','BOVEC','TOLMIN_VOLCE','AJDOV-INA_DOLENJE','OTLICA','PODNANOS','NOVA-GOR'):
    try:
        x=urllib.request.urlopen(urllib.request.Request(B+f'observationAms_{n}_history.xml',headers={'User-Agent':'idrometri-jalmicco'}),timeout=40).read()
        out[n]=[[b.findtext(k) for k in K] for b in ET.fromstring(x).iter('metData')]
    except Exception as e: out[n]=str(e)
x=urllib.request.urlopen('https://www.arso.gov.si/xml/vode/hidro_podatki_zadnji.xml',timeout=40).read()
out['hidro']=[[p.get('sifra')]+[p.findtext(k) for k in('reka','merilno_mesto','datum_cet','pretok','prvi_vv_pretok','drugi_vv_pretok','tretji_vv_pretok')] for p in ET.fromstring(x).iter('postaja') if p.get('sifra') in('8060','8080','8180','8565','8591','8601','8450')]
open('storico.json.gz','wb').write(gzip.compress(json.dumps(out,ensure_ascii=False).encode()))
