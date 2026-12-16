"""Scarica gli ultimi 7 giorni di livelli dalla Protezione Civile FVG in dati.json."""
import json, os, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

BASE = os.getenv('IDRO_BASE', 'https://monitor.protezionecivile.fvg.it/api')
STAZIONI = [203, 141, 631, 630, 125, 88, 67, 115]
PLUVIOMETRI = [610, 36, 517, 189, 48, 594]   # sensori 53 = ultima ora, 57 = ultime 24 ore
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
except (FileNotFoundError, json.JSONDecodeError):
    stazioni, pioggia = {}, {}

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
            pioggia[str(sid)] = [giorno[-1][0], uno[-1][1], giorno[-1][1]]   # [minuti, mm in 1 ora, mm in 24 ore]
    except Exception as e:
        print('Pluviometro', sid, 'non scaricato:', type(e).__name__)
if not riuscite:
    raise SystemExit('Nessuna stazione raggiunta')
with open('dati.json', 'w', encoding='utf-8') as f:
    json.dump({'scaricato': ora.isoformat(timespec='seconds'), 'stazioni': stazioni, 'pioggia': pioggia},
              f, separators=(',', ':'))
