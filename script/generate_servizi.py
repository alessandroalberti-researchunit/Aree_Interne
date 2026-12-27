"""Prepara ferrovie, scuole superiori e ospedali per la mappa (spec docs/kg/specs/servizi-poli.md).

Sorgenti in DATA/servizi/grezzi/ (scaricate se mancano), risultati in DATA/servizi/.
Nessuna posizione stimata: le scuole che non si abbinano sono contate ed escluse.
"""
import json, re, sys, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
from shapely import STRtree
from shapely.geometry import LineString, Point
from shapely.ops import linemerge, unary_union

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / 'DATA' / 'servizi'
RAW = OUT / 'grezzi'
RAW.mkdir(parents=True, exist_ok=True)

OVERPASS = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter']
ITALIA = '[out:json][timeout:170];area["ISO3166-1"="IT"][admin_level=2]->.i;'
QUERY = {
    'binari': 'way(area.i)[railway~"^(rail|narrow_gauge|light_rail)$"][!service];out geom tags;',
    'stazioni': 'nwr(area.i)[railway~"^(station|halt)$"];out center tags;',
    'ospedali': 'nwr(area.i)[amenity=hospital];out center tags;',
    'scuole': 'nwr(area.i)[amenity~"^(school|college)$"];out center tags;',
}
MIUR = 'https://dati.istruzione.it/opendata/opendata/catalogo/elements1/'
ANAGRAFI = ['SCUANAGRAFESTAT20262720260901', 'SCUANAGRAFEPAR20262720260901',
            'SCUANAAUTSTAT20262720260901', 'SCUANAAUTPAR20262720260901']


def osm(nome):
    f = RAW / f'{nome}.json'
    if not f.exists():
        for url in OVERPASS:
            r = requests.post(url, data={'data': ITALIA + QUERY[nome]}, headers={'User-Agent': 'research-script/1.0'}, timeout=200)
            if r.ok and '"remark"' not in r.text[-600:]:
                f.write_bytes(r.content)
                break
        else:
            sys.exit(f'Overpass non risponde per {nome}')
    return json.loads(f.read_text(encoding='utf-8'))['elements']


def anagrafe(nome):
    f = RAW / f'{nome}.csv'
    if not f.exists():
        r = requests.get(f'{MIUR}{nome}.csv', headers={'User-Agent': 'Mozilla/5.0'}, timeout=120)
        r.raise_for_status()
        f.write_bytes(r.content)
    return pd.read_csv(f, dtype=str, keep_default_na=False, encoding='utf-8', encoding_errors='replace')


def scrivi(nome, dati):
    f = OUT / nome
    f.write_text(json.dumps(dati, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')
    print(f'{nome}: {f.stat().st_size // 1024} KB')


CONFINI = gpd.read_file(BASE / 'DATA' / 'comuni_italia.geojson')


def comuni_di(punti):
    """Codice catastale del comune in cui cade ogni punto (lon, lat)."""
    com = CONFINI[['com_catasto_code', 'geometry']]
    g = gpd.GeoDataFrame(geometry=[Point(p) for p in punti], crs=4326)
    j = g.sjoin(com, how='left', predicate='within')
    return j[~j.index.duplicated()].com_catasto_code.tolist()


# ── Ferrovie ──────────────────────────────────────────────────────────────────
def ferrovie():
    vie = [w for w in osm('binari') if w['tags'].get('usage') not in ('industrial', 'military', 'test')]
    g = gpd.GeoSeries([LineString([(p['lon'], p['lat']) for p in w['geometry']]) for w in vie], crs=4326).to_crs(3035)
    # Doppi binari: di due tracciati a meno di 15 m ne resta uno.
    ordine = sorted(range(len(g)), key=lambda i: -g[i].length)
    linee, tree, tenuti = list(g), STRtree(list(g)), {}
    for i in ordine:
        vicini = [tenuti[j] for j in tree.query(linee[i].buffer(15)) if j in tenuti]
        resto = linee[i].difference(unary_union(vicini).buffer(15)) if vicini else linee[i]
        if resto.length > 40:
            tenuti[i] = resto
    # Tolti i monconi, le estremita' a meno di 25 m diventano un punto solo: cosi' i tratti si uniscono.
    parti = [p for i, r in tenuti.items() for p in getattr(r, 'geoms', [r]) if p.length > 120 or r is linee[i]]
    capi = [Point(p.coords[k]) for p in parti for k in (0, -1)]
    nodi, capo = STRtree(capi), {}
    for i, c in enumerate(capi):
        if i not in capo:
            for j in nodi.query(c, predicate='dwithin', distance=25):
                capo.setdefault(int(j), c.coords[0])
    parti = [LineString([capo[2 * i], *p.coords[1:-1], capo[2 * i + 1]]) for i, p in enumerate(parti)]
    parti = [p for p in parti if p.length > 0]
    unite = linemerge(parti)
    unite = gpd.GeoSeries(list(getattr(unite, 'geoms', [unite])), crs=3035).simplify(30).to_crs(4326)
    # Ogni linea: lat e lon del primo punto, poi le differenze, in decimillesimi di grado.
    coord = []
    for l in unite:
        pt = [(round(y * 1e4), round(x * 1e4)) for x, y in l.coords]
        coord.append([*pt[0], *(v for a, b in zip(pt, pt[1:]) for v in (b[0] - a[0], b[1] - a[1]))])
    print(f'Binari: {len(vie)} tratti, {g.length.sum() / 1000:.0f} km di binario, {sum(p.length for p in parti) / 1000:.0f} km di tracciato, {len(coord)} linee')
    scrivi('ferrovie.json', coord)

    fuori = {'subway', 'funicular', 'monorail', 'miniature', 'tram'}
    staz, visti = [], defaultdict(list)
    def in_uso(t):
        chiuse = ('disused', 'abandoned', 'razed', 'demolished', 'construction', 'proposed')
        return not any(k.split(':')[0] in chiuse and v != 'no' for k, v in t.items()) and t.get('state') not in chiuse and not re.match(r'(?i)ex[ -]', t.get('name', ''))
    for x in sorted(osm('stazioni'), key=lambda x: x['type'] != 'node'):
        t, c = x['tags'], x.get('center', x)
        if t.get('station') in fuori or t.get('subway') == 'yes' and t.get('train') != 'yes' or t.get('usage') in fuori or not t.get('name') or not in_uso(t):
            continue
        k = re.sub(r'\b(STAZIONE|FERMATA|FERROVIARIA|FS|DI)\b', '', norm(t['name'])).replace(' ', '')
        if any(abs(c['lat'] - a) + abs(c['lon'] - b) < .01 for a, b in visti[k]):
            continue
        visti[k].append((c['lat'], c['lon']))
        staz.append([round(c['lat'], 4), round(c['lon'], 4), t['name'], int(t['railway'] == 'halt')])
    # Una stazione lontana piu' di 500 m da ogni linea disegnata non e' in uso.
    pt = gpd.GeoSeries([Point(s[1], s[0]) for s in staz], crs=4326).to_crs(3035)
    vicine = STRtree(parti).query(pt.values, predicate='dwithin', distance=500)[0]
    print(f'Escluse perche lontane dalle linee: {len(staz) - len(set(vicine))}')
    staz = [staz[i] for i in sorted(set(vicine))]
    print(f'Stazioni {sum(not s[3] for s in staz)}, fermate {sum(s[3] for s in staz)}')
    scrivi('stazioni.json', sorted(staz))


# ── Scuole ────────────────────────────────────────────────────────────────────
VUOTE = set('VIA VIALE V LE PIAZZA P ZZA PZZA PIAZZALE PLE CORSO C SO LARGO STRADA CONTRADA CDA LOC LOCALITA VICOLO SALITA DEL DELLA DELLE DEI DEGLI DELL DI DE DA AL ALLA E SNC N NR S SAN SANTA'.split())
GENERICHE = VUOTE | set('LICEO LICEI ISTITUTO ISTITUTI IST TECNICO TECNICA PROFESSIONALE PROF SCIENTIFICO CLASSICO ARTISTICO LINGUISTICO MAGISTRALE STATALE STATO SUPERIORE SUPERIORI IIS ISIS ISISS ITIS ITC ITG ITCG ITE ITT IPSIA IPSSAR IPSAR IPC IPIA IPSEOA SCUOLA SECONDARIA SECONDO GRADO ISTRUZIONE POLO SEZ SEZIONE ASSOCIATA COORD SEDE SERALE CORSO DIURNO OMNICOMPRENSIVO PARITARIO PARITARIA COMMERCIALE INDUSTRIALE GEOMETRI AGRARIO ALBERGHIERO ARTE SCIENZE UMANE APPLICATE ECONOMICO TECNOLOGICO SERVIZI PER LA IL LO L D CASA CIRCONDARIALE'.split())
MINORI = re.compile(r'PRIMARIA|ELEMENTAR|INFANZIA|MATERNA|MEDIA|PRIMO GRADO|NIDO|ASILO|COMPRENSIVO|MUSICA|UNIVERSIT|GUIDA|NAUTICA CLUB')
# Sezioni in carcere o in ospedale: nel nome basta poco, nell'indirizzo "Carceri" e' anche un toponimo.
SEZ_NOME = re.compile(r'\bCARC|CIRCOND|RECLUS|PENITEN|\bPENAL|\bOSPED')
SEZ_VIA = re.compile(r'CASA CIRC|CASA (DI )?RECLUS|ISTITUTO PENAL|PENITENZ')
TIPO = {'PC': 0, 'PS': 0, 'PM': 1, 'PL': 1, 'PQ': 1, 'SD': 1, 'SL': 1, 'T': 2, 'R': 3}  # 3a-4a lettera del codice


def norm(t):
    t = unicodedata.normalize('NFD', t.upper())
    return re.sub(r'[^A-Z0-9]+', ' ', ''.join(c for c in t if unicodedata.category(c) != 'Mn')).strip()


def via(t):
    p = norm(t).split()
    nums = [x for x in p if re.match(r'\d', x)]
    parole = [x for x in p if len(x) > 1 and x not in VUOTE and not re.match(r'\d', x)]
    return (parole[-1] if parole else '', frozenset(parole), re.match(r'\d+', nums[-1]).group() if nums else '')


def stessa_via(a, b):
    return a[0] and b[0] and (a[1] <= b[1] or b[1] <= a[1]) and a[0] == b[0]


def nome_proprio(t):
    return frozenset(x for x in norm(t).split() if len(x) > 2 and x not in GENERICHE and not re.match(r'\d', x))


def tipo(cod):
    s = cod[2:4]
    return TIPO.get(s, TIPO.get(s[0])) if not cod[2:4] in ('IS', 'RE') else None


def abbina(scuole, luoghi, usa_codici=True):
    """Per ogni scuola: (luogo, metodo), cercando solo nel suo comune."""
    per_com, per_cod = defaultdict(list), {}
    for l in luoghi:
        per_com[l['com']].append(l)
        for c in l['cod']:
            per_cod.setdefault((l['com'], c), l)
    esito, vie = {}, defaultdict(set)
    for s in scuole:
        vie[s['com'], s['np']].add(s['via'])
    for s in scuole:
        if usa_codici and (l := per_cod.get((s['com'], s['cod']))):
            esito[s['cod']] = (l, 'codice')
            continue
        cand = [l for l in per_com[s['com']] if not l['minore']]
        ind = [l for l in cand if stessa_via(s['via'], l['via'])]
        num = [l for l in ind if s['via'][2] and s['via'][2] == l['via'][2]]
        nom = [l for l in cand if s['np'] and l['np'] and (s['np'] <= l['np'] or l['np'] <= s['np'])]
        cv = [l for l in nom if l in ind]
        for scelta, m in ((num, 'civico'), (cv, 'nome e via'), (nom, 'nome')):
            if not scelta:
                continue
            vicini = max(abs(a['lat'] - scelta[0]['lat']) + abs(a['lon'] - scelta[0]['lon']) for a in scelta) < .003
            if vicini or m == 'civico':
                # Un nome solo non basta se la fonte e OSM danno due vie diverse.
                l = scelta[0]
                # Ne' basta se quel nome ha piu' sedi nel comune.
                if m == 'nome' and (len(vie[s['com'], s['np']]) > 1 or l['via'][0] and not stessa_via(s['via'], l['via'])):
                    continue
                esito[s['cod']] = (l, m)
                break
    # Stesso indirizzo di una scuola gia' trovata nello stesso comune.
    sede = {}
    for s in scuole:
        if s['cod'] in esito and s['via'][0] and s['via'][2]:
            sede.setdefault((s['com'], s['via']), esito[s['cod']][0])
    for s in scuole:
        if s['cod'] not in esito and (l := sede.get((s['com'], s['via']))) and s['via'][2]:
            esito[s['cod']] = (l, 'stessa sede')
    return esito


def leggi_scuole():
    d = pd.concat([anagrafe(a).assign(statale='STAT' in a) for a in ANAGRAFI], ignore_index=True)
    grado = d.DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA
    d = d[~grado.str.contains('PRIMARIA|INFANZIA|PRIMO GRADO|COMPRENSIVO|TERRITORIALE|CONVITTO|EDUCANDATO|CRIA')]
    scuole = []
    for r in d.itertuples():
        nome = norm(r.DENOMINAZIONESCUOLA)
        # Statali: l'ottavo carattere 5 indica il corso serale della stessa scuola.
        serale = 'SERAL' in nome or r.statale and r.CODICESCUOLA[7] == '5'
        t = tipo(r.CODICESCUOLA)
        iis = r.CODICESCUOLA[2:4] == 'IS'
        if SEZ_NOME.search(nome) or SEZ_VIA.search(norm(r.INDIRIZZOSCUOLA)) or serale or t is None and not iis:
            continue
        scuole.append(dict(cod=r.CODICESCUOLA, com=r.CODICECOMUNESCUOLA, nome=r.DENOMINAZIONESCUOLA.strip(' "'), tipo=t,
                           via=via(r.INDIRIZZOSCUOLA), np=nome_proprio(r.DENOMINAZIONESCUOLA)))
    luoghi = []
    for x in osm('scuole'):
        t, c = x['tags'], x.get('center', x)
        cod = {y for k in ('ref', 'operator:ref', 'ref:miur', 'designation') for y in re.split(r'[;,/ ]+', t.get(k, '').upper()) if re.fullmatch(r'[A-Z]{4}[A-Z0-9]{6}', y)}
        n = t.get('name', '') + ' ' + t.get('official_name', '')
        liv = t.get('isced:level', '')
        luoghi.append(dict(lat=c['lat'], lon=c['lon'], cod=cod, np=nome_proprio(t.get('name', '')), nome=t.get('name', ''),
                           via=via(t.get('addr:street', '') + ' ' + t.get('addr:housenumber', '')),
                           minore=bool(MINORI.search(norm(n))) or bool(liv) and '3' not in liv))
    for l, com in zip(luoghi, comuni_di([(l['lon'], l['lat']) for l in luoghi])):
        l['com'] = com
    return scuole, luoghi


def scuole():
    elenco, luoghi = leggi_scuole()
    esito = abbina(elenco, luoghi)
    corsi = [s for s in elenco if s['tipo'] is not None]
    trovate = [s for s in corsi if s['cod'] in esito]
    print(f'Scuole superiori: {len(corsi)} codici, con posizione {len(trovate)} ({100 * len(trovate) / len(corsi):.1f}%)',
          Counter(esito[s['cod']][1] for s in trovate).most_common())
    # Controprova: le scuole con codice in OSM, cercate senza usare il codice.
    senza, gradi = abbina(elenco, luoghi, usa_codici=False), 111_000
    dist = [((esito[s['cod']][0]['lat'] - l['lat']) ** 2 + (.74 * (esito[s['cod']][0]['lon'] - l['lon'])) ** 2) ** .5 * gradi
            for s in elenco if s['cod'] in senza and esito[s['cod']][1] == 'codice' for l in [senza[s['cod']][0]]]
    for m in ('civico', 'nome e via', 'nome', 'stessa sede'):
        x = [d for d, c in zip(dist, [c for c in (s['cod'] for s in elenco) if c in senza and esito[c][1] == 'codice']) if senza[c][1] == m]
        print(f'  {m}: {sum(v < 300 for v in x)} su {len(x)} entro 300 m')
    if dist:
        print(f'Controprova: {len(dist)} ritrovate senza codice, entro 300 m {100 * sum(x < 300 for x in dist) / len(dist):.1f}%')
    com_tot, com_ok = {s['com'] for s in corsi}, {s['com'] for s in trovate}
    print(f'Comuni con scuole superiori {len(com_tot)}, con almeno una posizione {len(com_ok)}')
    punti = defaultdict(list)
    for s in trovate:
        l = esito[s['cod']][0]
        punti[(round(l['lat'], 4), round(l['lon'], 4), l['nome'] or s['nome'])].append(s['tipo'])
    # Le altre restano attribuite al comune, senza una posizione: [codice ISTAT, tipi, numero].
    istat, resto = dict(zip(CONFINI.com_catasto_code, CONFINI.com_istat_code)), defaultdict(list)
    for s in corsi:
        if s['cod'] not in esito:
            resto[istat.get(s['com'])].append(s['tipo'])
    print(f"Senza posizione: {sum(map(len, resto.values()))} in {len(resto)} comuni; comune non riconosciuto {len(resto.pop(None, []))}",
          {s['com'] for s in corsi if s['com'] not in istat})
    print(f'Punti {len(punti)}')
    scrivi('scuole.json', {
        'punti': sorted([a, b, n, sorted(set(t)), len(t)] for (a, b, n), t in punti.items()),
        'comuni': sorted([pc, sorted(set(t)), len(t)] for pc, t in resto.items()),
        'conteggi': {'tutte': len(corsi), 'posizione': len(trovate)}})


# ── Ospedali della rete dell'emergenza ────────────────────────────────────────
OSP_GENERICHE = VUOTE | set('OSPEDALE OSPEDALI OSPEDALIERO OSPEDALIERA OSPEDALIERI OSPED OSP PRESIDIO PRESIDI PO STABILIMENTO CIVILE CIVICO GENERALE ZONA AZIENDA AZ UNIVERSITARIA UNIVERSITARIO UNIVERSITA POLICLINICO CASA CURA CLINICA RIUNITI RIUNITO UNICO UNIFICATO SEDE ASL AUSL AUO AOU IRCCS FONDAZIONE ISTITUTO NUOVO SPA SRL COMUNALE PROVINCIALE REGIONALE OSPEDALIERE SANTO SS E AO ASST DIPARTIMENTO EMERGENZA PRONTO SOCCORSO INTEGRATA PER IL LA'.split())

NON_OSPEDALE = re.compile(r'GUARDIA MEDICA|ASSISTENZA|DISTRETTO|COMUNITA|\bREMS\b|CASA DEL SOLE|CROCE (ROSSA|VERDE|BIANCA)|\bSERD\b|AMBULATORIO|RIPOSO|\bEX\b|VACCINAL|SANITARIA LOCALE|CASA DELLA SALUTE|DIPENDENZE|SOCIO ?SANITARIO|PRIMO SOCCORSO|^ASL|^ASP$|^AUSL')
VERO_OSPEDALE = re.compile(r'OSPEDAL|OSPITAL|POLICLINICO|KRANKENHAUS')
MINUSCOLE = set('di del della dello dell dei degli delle all da e ed in per al alla l d'.split())
SIGLE = set('CTO IRCCS AOU ASL II XXIII SS AUO EE AO OO RR SPA'.split())
COMUNI_CAMBIATI = {('IESOLO', 'VE'): 'JESOLO', ('NEGRAR', 'VR'): 'NEGRAR DI VALPOLICELLA', ('SAN REMO', 'IM'): 'SANREMO'}


def nome_ospedale(t, comune):
    tronco = '…' if len(t) >= 40 else ''  # il campo della fonte si ferma a 40 caratteri
    maiuscolo = sum(c.isupper() for c in t) > sum(c.islower() for c in t)
    if maiuscolo:
        t = re.sub(r"[^\W\d_]+(?=(\.?))", lambda m: m[0] if m[0] in SIGLE or m[1] and len(m[0]) == 1 else m[0].lower() if m[0].lower() in MINUSCOLE else m[0].capitalize(), t)
    t = re.sub(r'\bOSP(ED)?\.( ?LE\b)?', 'Ospedale ', t, flags=re.I)
    t = re.sub(r'\bP\. ?O\.|\bPO\b', 'Presidio ospedaliero ', t, flags=re.I)
    t = re.sub(rf'\s*-\s*({re.escape(comune)})?$', '', re.sub(r' +', ' ', t).strip(), flags=re.I)
    return t[0].upper() + t[1:] + tronco


def ospedali():
    # File scaricato a mano: il sito del Ministero della Salute blocca gli accessi automatici.
    d = pd.read_excel(RAW / 'Strutture_Emergenza_2025.xlsx', sheet_name=0, dtype=str, keep_default_na=False)
    d.columns = d.columns.str.strip()
    d = d.apply(lambda c: c.str.strip())
    nomi = {(norm(n), p): c for n, p, c in zip(CONFINI.name, CONFINI.prov_acr, CONFINI.com_catasto_code)}
    for n, p, c in zip(CONFINI.name, CONFINI.prov_acr, CONFINI.com_catasto_code):
        for parte in n.split('/'):
            nomi.setdefault((norm(parte), p), c)
    unici = defaultdict(set)
    for (n, _), c in nomi.items():
        unici[n].add(c)

    def proprio(testo, comune):
        return frozenset(x for x in norm(testo).split() if len(x) > 2 and x not in OSP_GENERICHE and x not in norm(comune).split())
    luoghi = []
    for x in osm('ospedali'):
        t, c = x['tags'], x.get('center', x)
        if NON_OSPEDALE.search(norm(t.get('name', ''))):
            continue
        luoghi.append(dict(lat=c['lat'], lon=c['lon'], nome=t.get('name', ''), ps=t.get('emergency') == 'yes',
                           via=via(t.get('addr:street', '') + ' ' + t.get('addr:housenumber', ''))))
    for l, com in zip(luoghi, comuni_di([(l['lon'], l['lat']) for l in luoghi])):
        l['com'] = com
    righe = []
    per_com = Counter()
    for r in d.to_dict('records'):
        n = norm(r['Comune'])
        n = COMUNI_CAMBIATI.get((n, r['Sigla provincia']), n)
        r['com'] = nomi.get((n, r['Sigla provincia'])) or (min(unici[n]) if len(unici[n]) == 1 else None)
        per_com[r['com']] += 1
        righe.append(r)
    coppie = []
    for i, r in enumerate(righe):
        cand = [(j, l) for j, l in enumerate(luoghi) if l['com'] and l['com'] == r['com']]
        veri = [l for _, l in cand if VERO_OSPEDALE.search(norm(l['nome']))]
        vicini = bool(veri) and max(abs(l['lat'] - veri[0]['lat']) + abs(l['lon'] - veri[0]['lon']) for l in veri) < .006
        v, np = via(r['Recapito']), proprio(r['Denominazione struttura'], r['Comune'])
        for j, l in cand:
            nl = proprio(l['nome'], r['Comune'])
            strada = bool(stessa_via(v, l['via']))
            comuni_nome = len(np & nl) / min(len(np), len(nl)) if np and nl else 0
            punti = 3 * (comuni_nome >= .5) + comuni_nome + 2 * strada + 2 * (strada and v[2] != '' and v[2] == l['via'][2]) + .5 * l['ps']
            solo = per_com[r['com']] == 1 and l['nome'] != '' and (len(cand) == 1 or vicini and l in veri)
            if punti >= 2 or solo and not (len(cand) == 1 and np and nl and l['via'][0] and not strada):
                coppie.append((punti + .1 * solo, i, j, 'nome' if comuni_nome >= .5 else 'via' if strada else 'unico nel comune'))
    # Le posizioni trovate a mano in OpenStreetMap (terzo campo: oggetto; quarto: comune
    # vero, se il Ministero ne dichiara un altro) hanno la precedenza.
    integrazioni = json.loads((OUT / 'ospedali_integrazioni.json').read_text(encoding='utf-8'))
    esito, presi = {}, set()
    for i, r in enumerate(righe):
        if p := integrazioni.get(f"{r['Codice struttura']}/{r['Subcodice']}"):
            esito[i] = (dict(lat=p[0], lon=p[1], comune=p[3] if len(p) > 3 else None), 'a mano')
            presi |= {j for j, l in enumerate(luoghi) if abs(l['lat'] - p[0]) + abs(l['lon'] - p[1]) < 1e-5}
    for i, com in zip(esito, comuni_di([(l['lon'], l['lat']) for l, _ in esito.values()])):
        if com != righe[i]['com']:
            print('Fuori dal comune dichiarato:', righe[i]['Denominazione struttura'], righe[i]['Comune'])
    for punti, i, j, m in sorted(coppie, key=lambda c: (-c[0], c[1], c[2])):
        if i not in esito and j not in presi:
            esito[i] = (luoghi[j], m)
            presi.add(j)
    comuni = dict(zip(CONFINI.com_catasto_code, CONFINI.name))
    punti, senza = [], []
    for i, r in enumerate(righe):
        livello = {'DEA2': 2, 'DEA1': 1, 'PS': 0, '': 0}[r['Livello Emergenza']]
        solo_ped = int(r['Livello Emergenza'] == '')
        if i not in esito:
            senza.append(f"{r['Denominazione struttura']}, {r['Comune']} ({r['Livello Emergenza'] or 'PS pediatrico'})")
            continue
        l = esito[i][0]
        punti.append([round(l['lat'], 4), round(l['lon'], 4), nome_ospedale(r['Denominazione struttura'], r['Comune']), l.get('comune') or comuni[r['com']].split('/')[0], livello, solo_ped])
    punti.sort(key=lambda p: (p[4], p[2]))
    livelli = Counter(p[4] for p in punti)
    print(f'Strutture {len(righe)}, con posizione {len(punti)}', Counter(m for _, m in esito.values()).most_common(), livelli)
    print('Senza posizione:', *senza, sep='\n  ')
    scrivi('ospedali.json', {'punti': punti, 'conteggi': {
        'tutti': len(righe), 'posizione': len(punti), 'dea': sum(r['Livello Emergenza'].startswith('DEA') for r in righe)}})


if __name__ == '__main__':
    for passo in sys.argv[1:] or ['ferrovie', 'scuole', 'ospedali']:
        globals()[passo]()
