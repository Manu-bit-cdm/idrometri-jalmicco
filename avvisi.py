"""Confronta dati.json con le soglie e manda gli avvisi sul canale ntfy (Secret NTFY_TOPIC)."""
import json, os, sys, time, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

SERVER = os.getenv('NTFY_URL', 'https://ntfy.sh/')
PAGINA = 'https://manu-bit-cdm.github.io/idrometri-jalmicco/'
# guardia, 1° presidio, 2° presidio in metri: le stesse soglie di index.html
SOGLIE = {
    '203': ('Torre a Viscone', [2.40, 3.00, 3.50]),
    '86': ('Natisone a Manzano', []),   # senza soglie ufficiali: solo salita rapida
    '141': ('Judrio a Prepotto', [2.00, 2.90]),
    '631': ('Judrio a Visinale', []),   # senza soglie ufficiali: solo salita rapida
    '630': ('Judrio a Medea', []),   # nessuna soglia ufficiale: solo il preavviso qui sotto
    '125': ('Judrio a Ponte di Versa', [3.00, 3.50, 4.00]),
    '88': ('Torrente Versa a Mariano', [1.80, 3.00, 4.00]),
    '67': ('Isonzo a Gradisca', [7.80, 8.30, 9.00]),
    '115': ('Isonzo a Pieris', [5.60, 6.30, 7.00]),
}
# preavviso fisso, in metri, dove manca la guardia ufficiale
PREAVVISO = {'630': 2.00}
# salita rapida: almeno 50 cm in un'ora, confermata da due misure, con il livello sopra questo minimo in metri
# (minimi tarati sui 14 mesi da ottobre 2025, per non scattare con le manovre delle dighe sull'Isonzo)
SALITA = 0.50
MINIMO = {'203': 1.0, '86': 0.8, '141': 0.6, '631': 2.2, '630': 0.8, '125': 0.0, '88': 1.0, '67': 5.8, '115': 2.5}
# tempi medi tra i picchi nelle piene da ottobre 2025
DOPO = {
    '86': 'Di solito il colmo arriva a Viscone dopo un\'ora o due.',
    '141': 'Di solito il colmo arriva a Medea dopo quasi 3 ore e a Versa dopo 3-4.',
    '631': 'Di solito il colmo arriva a Medea dopo poco più di un\'ora e a Versa dopo circa 2.',
    '630': 'Versa è a meno di un\'ora.',
    '67': 'Di solito il colmo arriva a Pieris dopo circa 2 ore.',
}
PAUSA = 720       # minuti senza salite rapide prima di poter avvisare di nuovo
# simboli e parole all'inizio del titolo, uno per gradino
GRADINI = ['', "🟠 80% della guardia", '🔴🚨 GUARDIA', '🔴🔴🚨 1° PRESIDIO', '🔴🔴🔴🚨 2° PRESIDIO']
# portate in Slovenia: le tre soglie di piena ufficiali arrivano con i dati di ARSO
SLOVENIA = {'8080': 'Isonzo a Caporetto', '8180': 'Isonzo a Salcano', '8565': 'Vipacco ad Aidussina', '8601': 'Vipacco a Merna'}
# pioggia attorno allo scolmatore di Jalmicco: soglie tarate sui 14 mesi da ottobre 2025
SCOLMATORE = {'casa': 'Jalmicco', '517': 'Palmanova', '216': 'Lauzacco', '111': 'Pavia di Udine'}
MM6, MM12 = 50, 80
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


def instabile(punti):
    """Vero se nelle ultime 24 ore il sensore salta più volte, su e giù, di almeno 25 cm tra due misure."""
    u = [v for t, v in punti if t > punti[-1][0] - 1440]
    d = [b - a for a, b in zip(u, u[1:])]
    return sum(x >= .25 for x in d) > 1 and sum(x <= -.25 for x in d) > 1


def salita(punti, i, matto):
    """Metri saliti nell'ultima ora al punto i, il minore tra due misure di fila; None se mancano dati.
    Con il sensore instabile confronta il minimo delle ultime tre misure con il massimo di un'ora prima."""
    v = dict(punti[max(0, i - 8):i + 1])
    t = punti[i][0]
    if matto:
        ora_, prima_ = [v[x] for x in (t, t - 15, t - 30) if x in v], [v[x] for x in (t - 60, t - 75, t - 90) if x in v]
        return min(ora_) - max(prima_) if len(ora_) == 3 and len(prima_) == 3 else None
    if all(x in v for x in (t, t - 15, t - 60, t - 75)):
        return min(v[t] - v[t - 60], v[t - 15] - v[t - 75])


def controlla(dati, stato):
    errori = 0
    fermi, ripresi = [], []
    for sid, (nome, soglie) in SOGLIE.items():
        punti = dati.get(sid) or []
        if len(punti) < 2:
            continue
        s = stato.setdefault(sid, {'gradino': 0, 'fino': punti[-2][0], 'fermo': False})
        t, v = punti[-1]
        passi = [PREAVVISO.get(sid) or soglie[0] * 0.8] + soglie if soglie or sid in PREAVVISO else []
        matto = instabile(punti)
        rapida, ultima = None, s.get('salita', 0)
        for i, (tb, b) in enumerate(punti):
            su = salita(punti, i, matto) if tb > s['fino'] and b >= MINIMO[sid] else None
            if su is not None and su >= SALITA:
                if tb - ultima > PAUSA:
                    rapida = su
                ultima = tb
        prima = g = alto = s['gradino']
        n = 4 if matto else 2   # misure di fila richieste
        for i in range(n - 1, len(punti)):
            if punti[i][0] > s['fino']:
                w = [v_ for _, v_ in punti[i - n + 1:i + 1]]
                g = gradino(g, min(w), max(w), passi)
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
            if rapida:
                manda(f'🌊⬆️ SALE IN FRETTA · {nome}',
                      f'+{m(rapida)} in un\'ora, ora {m(v)} (alle {ora(t)}).' + (f' Guardia: {m(soglie[0])}.' if soglie else ' Soglie ufficiali non disponibili.')
                      + (f' {DOPO[sid]}' if sid in DOPO else ''), 4)
            if alto >= 2 > g:
                manda(f'{nome} sotto la guardia', f'{m(v)} alle {ora(t)}. Guardia: {m(soglie[0])}.', 3, 'white_check_mark')
            stato[sid] = {'gradino': g, 'fino': t, 'fermo': s['fermo'], 'salita': ultima}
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


def controlla_slovenia(fiumi, stato):
    errori = 0
    for sid, nome in SLOVENIA.items():
        if sid not in fiumi or adesso - fiumi[sid][0] > FERMO:
            continue
        t, q, *soglie = fiumi[sid]
        prima = stato.get('si_' + sid, 0)
        su, giu = sum(q >= s for s in soglie), sum(q >= s * 0.9 for s in soglie)
        g = max(su, min(prima, giu))
        try:
            if g > prima:
                manda(f'{"🟠" if g == 1 else "🔴🚨"} SLOVENIA, {g}ª SOGLIA DI PIENA · {nome}',
                      f'{q:.0f} m³/s alle {ora(t)}, soglia {soglie[g - 1]:.0f}. L\'acqua deve ancora arrivare a Gradisca e Pieris.', 4 if g == 1 else 5)
            stato['si_' + sid] = g
        except Exception as e:
            errori += 1
            print('Avviso non inviato per', nome, '-', type(e).__name__)
    return errori


def controlla_pioggia(pioggia, stato):
    """1: almeno 50 mm in 6 ore in un punto. 2: almeno 80 mm in 12 ore. Torna a zero quando smette davvero."""
    letti = [(n, pioggia[s]) for s, n in SCOLMATORE.items() if len(pioggia.get(s, [])) >= 5 and None not in pioggia[s][:5] and adesso - pioggia[s][0] <= FERMO]
    if not letti:
        return 0
    n6, p6 = max(letti, key=lambda x: x[1][3])
    n12, p12 = max(letti, key=lambda x: x[1][4])
    prima = stato.get('scolmatore', 0)
    g = 2 if p12[4] >= MM12 else 1 if p6[3] >= MM6 else 0
    g = max(g, prima) if p6[3] >= 30 or p12[4] >= 50 else g
    try:
        if g > prima:
            if g == 2:
                manda('🔴🚨 PIOGGIA ECCEZIONALE · scolmatore di Jalmicco',
                      f'{n12}: {p12[4]:.0f} mm in 12 ore (alle {ora(p12[0])}). Nella notte del 17 novembre 2025 furono 185. Possibili allagamenti: segui la Protezione Civile.', 5)
            else:
                manda('🟠 PIOGGIA FORTE · scolmatore di Jalmicco',
                      f'{n6}: {p6[3]:.0f} mm in 6 ore (alle {ora(p6[0])}). Il livello del canale non è pubblico: tieni d\'occhio la zona.', 4)
        stato['scolmatore'] = g
    except Exception as e:
        print('Avviso pioggia non inviato -', type(e).__name__)
        return 1
    return 0


if __name__ == '__main__':
    if not os.getenv('NTFY_TOPIC', '').strip():
        sys.exit('Manca il Secret NTFY_TOPIC')
    with open('dati.json', encoding='utf-8') as f:
        tutto = json.load(f)
    dati = tutto['stazioni']
    if os.getenv('PROVA') == 'true':
        righe = [f'{n}: {m(dati[i][-1][1])} ({"guardia " + m(s[0]) if s else "senza guardia ufficiale"})' for i, (n, s) in SOGLIE.items() if dati.get(i)]
        manda(f'{GRADINI[2]} · PROVA, non è un allarme', 'Ecco come si vede un avviso di guardia. Livelli veri adesso:\n' + '\n'.join(righe), 5)
    try:
        with open('avvisi.json', encoding='utf-8') as f:
            stato = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        stato = {}
    errori = controlla(dati, stato) + controlla_slovenia(tutto.get('slovenia', {}), stato) \
        + controlla_pioggia(tutto.get('pioggia', {}), stato)
    with open('avvisi.json', 'w', encoding='utf-8') as f:
        json.dump(stato, f, indent=1)
    sys.exit(1 if errori else 0)
