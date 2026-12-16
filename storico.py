import json,gzip,re,urllib.request
out={}
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 idrometri-jalmicco','Origin':'https://manu-bit-cdm.github.io'}),timeout=40)
        return r.status,dict(r.headers),r.read().decode('utf-8','replace')
    except Exception as e: return str(e),{},''
s,h,x=g('https://www.arso.gov.si/xml/vode/hidro_podatki_zadnji.xml')
out['hidro']=[s,h,x[:700],[b for b in re.findall(r'<postaja.*?</postaja>',x,re.S) if re.search('Soča|Vipava|Hubelj|Idrijca|Koren|Bača',b)]]
B='https://meteo.arso.gov.si/uploads/probase/www/observ/surface/text/sl/'
s,h,x=g(B)
out['indice']=[s,sorted(set(re.findall(r'observationAms_([A-Za-z0-9_\-]+)_latest\.xml',x)))]
for n in ('BOVEC','KOBARID','TOLMIN_VOLCE','TOLMIN-VOLCE','TOLMIN','VOLCE','AJDOV-INA_DOLENJE','BILJE','NOVA-GORICA','NOVA_GOR','VRSIC','KANIN','KRN','VOGEL','LIVEK','BREGINJ','KREDA','OTLICA','PODNANOS','VEDRIJAN','VIPAVA','LOKVE','IDRIJA'):
    s,h,x=g(B+f'observationAms_{n}_latest.xml'); out['ams '+n]=[s,h.get('Access-Control-Allow-Origin'),x if n in('BOVEC','AJDOV-INA_DOLENJE') else x[:100] and re.findall(r'<(?:domain_longTitle|tsValid_issued_UTC|tp_1h_acc|tp_24h_acc|tp_12h_acc|rr_val)>.*?<',x)]
s,h,x=g(B+'observationAms_si_latest.xml'); out['si']=[s,h.get('Access-Control-Allow-Origin'),re.findall(r'<domain_(?:longTitle|meteosiId)>(.*?)<',x)]
open('storico.json.gz','wb').write(gzip.compress(json.dumps(out,ensure_ascii=False).encode()))
