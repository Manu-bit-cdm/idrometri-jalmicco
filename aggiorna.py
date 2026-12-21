"""Scarica gli ultimi 7 giorni di livelli dalla Protezione Civile FVG in dati.json."""
import json, os, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor

BASE = os.getenv('IDRO_BASE', 'https://monitor.protezionecivile.fvg.it/api')
STAZIONI = [207, 7, 168, 203, 86, 141, 631, 630, 125, 88, 165, 67, 115]
PLUVIOMETRI = [221, 193, 515, 610, 36, 189, 141, 48, 594, 517, 216, 111]
# sensori 53 = ultima ora, 55 = 6 ore, 56 = 12 ore, 57 = ultime 24 ore
# Slovenia (ARSO): portate e soglie dei fiumi, pioggia delle ultime 48 ore
ARSO_FIUMI = os.getenv('ARSO_FIUMI', 'https://www.arso.gov.si/xml/vode/hidro_podatki_zadnji.xml')
ARSO_PIOGGIA = os.getenv('ARSO_PIOGGIA', 'https://meteo.arso.gov.si/uploads/probase/www/observ/surface/text/sl/observationAms_{}_history.html')
FIUMI_SI = ['8080', '8180', '8565', '8601']   # Caporetto, Salcano, Dolenje di Aidussina, Merna
PIOGGIA_SI = ['BOVEC', 'KRN', 'AJDOV-INA_DOLENJE']
# stazione Davis di Jalmicco su ThingSpeak, chiave di sola lettura: il campo 2 è la pioggia da mezzanotte
CASA = os.getenv('CASA', 'https://api.thingspeak.com/channels/3430598/fields/2.json?api_key=Y9NJBIEJECVVQMCD&minutes=4420&timescale=10')
ora = datetime.now(timezone.utc)
q = urllib.parse.urlencode({
    'from': (ora - timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S'),
    'to': (ora + timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S'),
    'last': 10000, 'offset': 0}, quote_via=urllib.parse.quote)

def scarica(sid, sensore=24, q=q, prove=3):
    req = urllib.request.Request(
        f'{BASE}/stations/{sid}/sensors/{sensore}/measures?{q}',
        headers={'Accept': 'application/json', 'User-Agent': 'idrometri-jalmicco'})
    for prova in range(prove):
        try:
            with urllib.request.urlopen(req, timeout=30 if prove > 1 else 20) as r:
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
            if prova == prove - 1:
                raise
            time.sleep(3 * (prova + 1))

try:
    with open('dati.json', encoding='utf-8') as f:
        vecchio = json.load(f)
        stazioni, pioggia = vecchio.get('stazioni', {}), vecchio.get('pioggia', {})
        slovenia = vecchio.get('slovenia', {})
        archivio_si = vecchio.get('archivio_si', {})   # pioggia slovena tenuta da noi: l'ARSO mostra solo 48 ore
except (FileNotFoundError, json.JSONDecodeError):
    stazioni, pioggia, slovenia, archivio_si = {}, {}, {}, {}

riuscite = 0
for sid in STAZIONI:
    try:
        punti = scarica(sid)
        if sid == 207:   # Zompitta: il sensore ogni tanto segna 7 o 14 m per errore
            punti = [p for p in punti if p[1] <= 4]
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
def tre_giorni(sid, t, mm48):
    # 72 ore = ultime 48 ore + le 24 ore misurate 48 ore fa (la Protezione Civile non dà le 72 ore)
    if mm48 is None: return None
    try:
        da = datetime.fromtimestamp((t - 2940) * 60, timezone.utc)
        qv = urllib.parse.urlencode({'from': da.strftime('%Y-%m-%d %H:%M:%S'), 'to': (da + timedelta(hours=2)).strftime('%Y-%m-%d %H:%M:%S'),
                                     'last': 100, 'offset': 0}, quote_via=urllib.parse.quote)
        prima = min(scarica(sid, 57, qv, prove=1), key=lambda p: abs(p[0] - (t - 2880)))
        return round(mm48 + prima[1], 1) if abs(prima[0] - (t - 2880)) <= 30 else None
    except Exception:
        return None
def un_pluviometro(sid):
    try:
        uno, giorno = scarica(sid, 53, q1), scarica(sid, 57, q1)
        if uno and giorno:
            riga = [giorno[-1][0], uno[-1][1], giorno[-1][1]]   # [minuti, mm in 1 ora, mm in 24 ore]
            for s in (55, 56, 58):   # 6, 12 e 48 ore: un solo tentativo, sono dati in più
                try: riga.append(scarica(sid, s, q1, prove=1)[-1][1])
                except Exception: riga.append(None)
            riga.append(tre_giorni(sid, riga[0], riga[5]))
            pioggia[str(sid)] = riga
    except Exception as e:
        print('Pluviometro', sid, 'non scaricato:', type(e).__name__)
with ThreadPoolExecutor(4) as ex:   # quattro pluviometri alla volta, così il controllo resta breve
    list(ex.map(un_pluviometro, PLUVIOMETRI))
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
        nuovi = {int(datetime.strptime(a, '%Y-%m-%d %H:%M').replace(tzinfo=timezone.utc).timestamp()) // 60: float(b or 0) for a, b in righe}
        t = max(nuovi)
        # unisco con quanto salvato nei giri precedenti e tengo poco più di 72 ore
        punti = {int(x): v for x, v in archivio_si.get(nome, []) if int(x) > t - 4400}
        punti.update(nuovi)
        archivio_si[nome] = sorted([x, v] for x, v in punti.items())
        somma = lambda minuti: round(sum(v for x, v in punti.items() if x > t - minuti), 1)
        pioggia['si_' + nome] = [t, somma(60), somma(1440), somma(360), somma(720),
                                 somma(2880) if t - min(punti) >= 2850 else None,   # 48 e 72 ore solo se i dati le coprono
                                 somma(4320) if t - min(punti) >= 4290 else None]
        print(nome, 'ore coperte:', (t - min(punti)) // 60)
    except Exception as e:
        print('Pioggia', nome, 'non scaricata:', type(e).__name__)
try:
    # ThingSpeak dà al massimo 8000 letture per volta: le 72 ore le chiedo in due pezzi
    ieri = (datetime.now(timezone.utc) - timedelta(minutes=2850)).strftime('%Y-%m-%d%%20%H:%M:%S')
    prima = (datetime.now(timezone.utc) - timedelta(minutes=4440)).strftime('%Y-%m-%d%%20%H:%M:%S')
    feeds = json.loads(pagina(CASA.replace('minutes=4420', 'minutes=2890')))['feeds']
    try: feeds += json.loads(pagina(CASA.replace('minutes=4420', f'start={prima}&end={ieri}')))['feeds']
    except Exception: pass
    a = sorted({int(datetime.strptime(f['created_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp()) // 60: float(f['field2'])
                for f in feeds if f.get('field2')}.items())
    t = a[-1][0]
    cresce = [(y[0], y[1] - x[1] if y[1] >= x[1] else y[1]) for x, y in zip(a, a[1:])]   # a mezzanotte riparte da zero
    mm = lambda minuti: round(sum(v for x, v in cresce if x > t - minuti), 1)
    pioggia['casa'] = [t, mm(60), mm(1440), mm(360), mm(720), mm(2880) if t - a[0][0] >= 2850 else None, mm(4320) if t - a[0][0] >= 4290 else None]
    print('Jalmicco:', len(a), 'letture', pioggia['casa'][1:])
except Exception as e:
    print('Stazione di Jalmicco non scaricata:', type(e).__name__)
if not riuscite:
    raise SystemExit('Nessuna stazione raggiunta')
with open('dati.json', 'w', encoding='utf-8') as f:
    json.dump({'scaricato': ora.isoformat(timespec='seconds'), 'stazioni': stazioni, 'pioggia': pioggia, 'slovenia': slovenia, 'archivio_si': archivio_si},
              f, separators=(',', ':'))
