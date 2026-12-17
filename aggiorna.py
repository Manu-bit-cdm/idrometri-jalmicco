"""Scarica gli ultimi 7 giorni di livelli dalla Protezione Civile FVG in dati.json."""
import json, os, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

BASE = os.getenv('IDRO_BASE', 'https://monitor.protezionecivile.fvg.it/api')
STAZIONI = [203, 35, 141, 631, 630, 125, 88, 67, 115]
PLUVIOMETRI = [221, 193, 515, 610, 36, 189, 141, 48, 594, 517, 217, 216, 111]
SCOLMATORE = [517, 217, 216, 111]   # qui servono anche i sensori 55 = 6 ore e 56 = 12 ore   # sensori 53 = ultima ora, 57 = ultime 24 ore
# Slovenia (ARSO): portate e soglie dei fiumi, pioggia delle ultime 48 ore
ARSO_FIUMI = os.getenv('ARSO_FIUMI', 'https://www.arso.gov.si/xml/vode/hidro_podatki_zadnji.xml')
ARSO_PIOGGIA = os.getenv('ARSO_PIOGGIA', 'https://meteo.arso.gov.si/uploads/probase/www/observ/surface/text/sl/observationAms_{}_history.html')
FIUMI_SI = ['8080', '8180', '8565', '8601']   # Caporetto, Salcano, Dolenje di Aidussina, Merna
PIOGGIA_SI = ['BOVEC', 'KRN', 'AJDOV-INA_DOLENJE']
ora = datetime.now(timezone.utc)
q = urllib.parse.urlencode({
    'from': (ora - timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S'),
    'to': (ora + timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S'),
    'last': 10000, 'offset': 0}, quote_via=urllib.parse.quote)

def scarica(sid, sensore=24, q=q):
    req = urllib.request.Request(
        f'{BASE}/stations/{sid}/sensors/{sensore}/measures?{q}',
        headers={'Accept': 'application/json', 'User-Agent': 'idrometri-jalmicco'})
    for prova in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.load(r)
            if d.get('result') != 'OK':
                raise RuntimeError('risposta non valida')
            punti = {}
            for m in d['measures']:
                if m.get('value') is None:
                    continue
                t = datetime.strptime(m['dt'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc)
                punti[int(t.timestamp()) // 60] = round(float(m['value']), 3)
            return [[t, v] for t, v in sorted(punti.items())]
        except Exception:
            if prova == 2:
                raise
            time.sleep(3 * (prova + 1))

try:
    with open('dati.json', encoding='utf-8') as f:
        vecchio = json.load(f)
        stazioni, pioggia = vecchio.get('stazioni', {}), vecchio.get('pioggia', {})
        slovenia = vecchio.get('slovenia', {})
except (FileNotFoundError, json.JSONDecodeError):
    stazioni, pioggia, slovenia = {}, {}, {}

riuscite = 0
for sid in STAZIONI:
    try:
        punti = scarica(sid)
        if punti:
            stazioni[str(sid)] = punti
            riuscite += 1
        print(sid, len(punti), 'letture')
    except Exception as e:
        print('Stazione', sid, 'non scaricata, tengo i dati precedenti:', e)
q1 = urllib.parse.urlencode({
    'from': (ora - timedelta(hours=3)).strftime('%Y-%m-%d %H:%M:%S'),
    'to': (ora + timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S'),
    'last': 100, 'offset': 0}, quote_via=urllib.parse.quote)
for sid in PLUVIOMETRI:
    try:
        uno, giorno = scarica(sid, 53, q1), scarica(sid, 57, q1)
        if uno and giorno:
            riga = [giorno[-1][0], uno[-1][1], giorno[-1][1]]   # [minuti, mm in 1 ora, mm in 24 ore]
            if sid in SCOLMATORE:
                riga += [scarica(sid, 55, q1)[-1][1], scarica(sid, 56, q1)[-1][1]]
            pioggia[str(sid)] = riga
    except Exception as e:
        print('Pluviometro', sid, 'non scaricato:', type(e).__name__)
def pagina(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'idrometri-jalmicco'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()

try:
    for p in ET.fromstring(pagina(ARSO_FIUMI)).iter('postaja'):
        if p.get('sifra') in FIUMI_SI and p.findtext('pretok') and p.findtext('prvi_vv_pretok'):
            t = datetime.strptime(p.findtext('datum_cet'), '%Y-%m-%d %H:%M').replace(tzinfo=timezone(timedelta(hours=1)))
            slovenia[p.get('sifra')] = [int(t.timestamp()) // 60] + [
                float(p.findtext(k)) for k in ('pretok', 'prvi_vv_pretok', 'drugi_vv_pretok', 'tretji_vv_pretok')]
    print('Slovenia:', len(slovenia), 'fiumi')
except Exception as e:
    print('Fiumi sloveni non scaricati:', type(e).__name__)
for nome in PIOGGIA_SI:
    try:
        righe = re.findall(r'id="valid_UTC">([^<]+)<.*?id="rr_val">([^<]*)<', pagina(ARSO_PIOGGIA.format(nome)).decode(), re.S)
        punti = {int(datetime.strptime(a, '%Y-%m-%d %H:%M').replace(tzinfo=timezone.utc).timestamp()) // 60: float(b or 0) for a, b in righe}
        t = max(punti)
        somma = lambda minuti: round(sum(v for x, v in punti.items() if x > t - minuti), 1)
        pioggia['si_' + nome] = [t, somma(60), somma(1440)]
    except Exception as e:
        print('Pioggia', nome, 'non scaricata:', type(e).__name__)
if not riuscite:
    raise SystemExit('Nessuna stazione raggiunta')
with open('dati.json', 'w', encoding='utf-8') as f:
    json.dump({'scaricato': ora.isoformat(timespec='seconds'), 'stazioni': stazioni, 'pioggia': pioggia, 'slovenia': slovenia},
              f, separators=(',', ':'))
