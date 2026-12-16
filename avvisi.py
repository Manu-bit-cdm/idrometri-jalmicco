"""Confronta dati.json con le soglie e manda gli avvisi sul canale ntfy (Secret NTFY_TOPIC)."""
import json, os, sys, time, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

SERVER = os.getenv('NTFY_URL', 'https://ntfy.sh/')
PAGINA = 'https://manu-bit-cdm.github.io/idrometri-jalmicco/'
# guardia, 1° presidio, 2° presidio in metri: le stesse soglie di index.html
SOGLIE = {
    '203': ('Torre a Viscone', [2.40, 3.00, 3.50]),
    '141': ('Judrio a Prepotto', [2.00, 2.90]),
    '630': ('Judrio a Medea', []),   # nessuna soglia ufficiale: solo il preavviso qui sotto
    '125': ('Judrio a Ponte di Versa', [3.00, 3.50, 4.00]),
    '67': ('Isonzo a Gradisca', [7.80, 8.30, 9.00]),
    '115': ('Isonzo a Pieris', [5.60, 6.30, 7.00]),
}
# preavviso fisso, in metri, dove manca la guardia ufficiale
PREAVVISO = {'630': 2.00}
# simboli e parole all'inizio del titolo, uno per gradino
GRADINI = ['', "🟠 80% della guardia", '🔴🚨 GUARDIA', '🔴🔴🚨 1° PRESIDIO', '🔴🔴🔴🚨 2° PRESIDIO']
ISTERESI = 0.10   # per scendere di gradino serve stare 10 cm sotto la soglia
FERMO = 120       # minuti senza letture prima di avvisare

adesso = int(os.getenv('ADESSO') or time.time() // 60)
ora = lambda t: datetime.fromtimestamp(t * 60, ZoneInfo('Europe/Rome')).strftime('%H:%M')
m = lambda v: f'{v:.2f}'.replace('.', ',') + ' m'


def manda(titolo, testo, priorita, tag=None):
    corpo = {'topic': os.environ['NTFY_TOPIC'].strip(), 'title': titolo, 'message': testo,
             'priority': priorita, 'tags': [tag] if tag else [], 'click': PAGINA}
    req = urllib.request.Request(SERVER, json.dumps(corpo).encode(), {'Content-Type': 'application/json'})
    for prova in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20):
                print('Inviato:', titolo)
                return
        except Exception:
            if prova == 2:
                raise
            time.sleep(3)


def gradino(prima, a, b, passi):
    """Sale solo se due misure di fila superano la soglia, scende solo se due di fila sono sotto di 10 cm."""
    su = sum(min(a, b) >= s for s in passi)
    giu = sum(max(a, b) >= s - ISTERESI for s in passi)
    return max(su, min(prima, giu))


def controlla(dati, stato):
    errori = 0
    fermi, ripresi = [], []
    for sid, (nome, soglie) in SOGLIE.items():
        punti = dati.get(sid) or []
        if len(punti) < 2:
            continue
        s = stato.setdefault(sid, {'gradino': 0, 'fino': punti[-2][0], 'fermo': False})
        t, v = punti[-1]
        passi = [PREAVVISO.get(sid) or soglie[0] * 0.8] + soglie
        prima = g = alto = s['gradino']
        for (_, a), (tb, b) in zip(punti, punti[1:]):
            if tb > s['fino']:
                g = gradino(g, a, b, passi)
                alto = max(alto, g)
        fermo = adesso - t > FERMO
        try:
            if alto > prima and not soglie:
                manda(f'🟠 LIVELLO ALTO · {nome}',
                      f'{m(v)} alle {ora(t)}, ha superato {m(passi[0])}. Soglia indicativa, non ufficiale. Tieni d\'occhio anche Ponte di Versa, poco più a valle.', 4)
            elif alto > prima:
                dopo = f'Prossima soglia: {m(soglie[alto - 1])}. ' if alto <= len(soglie) and v < soglie[alto - 1] else ''
                manda(f'{GRADINI[alto]} · {nome}',
                      f'{m(v)} alle {ora(t)}. Guardia: {m(soglie[0])}. {dopo}Segui gli avvisi della Protezione Civile.',
                      5 if alto >= 2 else 4)
            if alto >= 2 > g:
                manda(f'{nome} sotto la guardia', f'{m(v)} alle {ora(t)}. Guardia: {m(soglie[0])}.', 3, 'white_check_mark')
            stato[sid] = {'gradino': g, 'fino': t, 'fermo': s['fermo']}
        except Exception as e:   # stato non aggiornato: riprova al prossimo giro
            errori += 1
            print('Avviso non inviato per', nome, '-', type(e).__name__)
        if fermo != s['fermo']:
            (fermi if fermo else ripresi).append((sid, f'{nome}: {m(v)} alle {ora(t)}'))
    for gruppo, valore, titolo, coda, pr, tag in (
            (fermi, True, 'Idrometri: dati fermi', '\nPer ora qui non posso avvisarti.', 4, 'hourglass'),
            (ripresi, False, 'Idrometri: dati di nuovo attivi', '', 2, 'white_check_mark')):
        if gruppo:
            try:
                manda(titolo, '\n'.join(r for _, r in gruppo) + coda, pr, tag)
                for sid, _ in gruppo:
                    stato[sid]['fermo'] = valore
            except Exception as e:
                errori += 1
                print('Avviso dati fermi non inviato -', type(e).__name__)
    return errori


if __name__ == '__main__':
    if not os.getenv('NTFY_TOPIC', '').strip():
        sys.exit('Manca il Secret NTFY_TOPIC')
    with open('dati.json', encoding='utf-8') as f:
        dati = json.load(f)['stazioni']
    if os.getenv('PROVA') == 'true':
        righe = [f'{n}: {m(dati[i][-1][1])} ({"guardia " + m(s[0]) if s else "senza guardia ufficiale"})' for i, (n, s) in SOGLIE.items() if dati.get(i)]
        manda(f'{GRADINI[2]} · PROVA, non è un allarme', 'Ecco come si vede un avviso di guardia. Livelli veri adesso:\n' + '\n'.join(righe), 5)
    try:
        with open('avvisi.json', encoding='utf-8') as f:
            stato = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        stato = {}
    errori = controlla(dati, stato)
    with open('avvisi.json', 'w', encoding='utf-8') as f:
        json.dump(stato, f, indent=1)
    sys.exit(1 if errori else 0)
