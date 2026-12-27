"""
Genera dashboard-aree-interne.html (in root) con GeoJSON SNAI embedded come variabile JS.
Arricchisce ogni area con dati calcolati dall'Excel: n_comuni, pop_2020, distribuzione SNAI 2020.
"""
import json, os
import pandas as pd

# Radice del repo, calcolata da __file__: gli script funzionano da qualsiasi cwd.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda *p: os.path.join(ROOT, *p)

GEOJSON_PATH        = R('geo', 'aree-snai-perimetri.geojson')
COMUNI_GEOJSON_PATH = R('geo', 'comuni-snai-perimetri.geojson')
SLL_GEOJSON_PATH    = R('geo', 'sll-perimetri.geojson')
ACC_JSON_PATH       = R('DATA', 'accessibility_data.json')
EXCEL_08            = R('DATA', '08_elenco-aree-comuni.xlsx')
EXCEL_72            = R('DATA', 'elenco_aree_snai_14-20-e-21-27.xlsx')
EXCEL_MAPPA         = R('DATA', 'mappa-ai-2020-elenco-classificazione-comuni.xlsx')
OUT_HTML            = R('dashboard-aree-interne.html')

# ── GeoJSON ────────────────────────────────────────────────────────────────────
with open(GEOJSON_PATH, encoding='utf-8') as f:
    geojson_str = f.read().strip()
gj = json.loads(geojson_str)

with open(COMUNI_GEOJSON_PATH, encoding='utf-8') as f:
    comuni_geojson_str = f.read().strip()

with open(SLL_GEOJSON_PATH, encoding='utf-8') as f:
    sll_geojson_str = f.read().strip()

with open(ACC_JSON_PATH, encoding='utf-8') as f:
    acc_json_str = f.read().strip()

# ── Per-area stats from Excel ──────────────────────────────────────────────────
def load_sheet_totale():
    COLS = ["_drop","pro_com","pro_com_t","comune","macroarea","regione","provincia",
            "pop_2020","macro_ai_2020","snai_2020","area_snai","note","gia_area_1420"]
    df = pd.read_excel(EXCEL_08, sheet_name="Elenco Aree 21-27 TOTALE",
                       header=None, skiprows=2, names=COLS, dtype=str)
    df = df.drop(columns=["_drop"])
    # Alcuni codici sono salvati come numeri, senza lo zero iniziale (es. 69006 Bomba)
    df["pro_com_t"] = df["pro_com_t"].str.strip().str.zfill(6)
    for c in ("area_snai","snai_2020"):
        df[c] = df[c].str.strip()
    df["pop_2020"] = pd.to_numeric(df["pop_2020"], errors="coerce")
    return df[df["pro_com_t"].notna() & df["pro_com_t"].str.match(r"^\d{6}$")].copy()

def load_sheet_no():
    COLS = ["_drop","pro_com","pro_com_t","comune","regione","provincia",
            "pop_2020","macro_ai_2020","snai_2020","area_snai","note"]
    raw = pd.read_excel(EXCEL_08, sheet_name="Comuni 13 Aree 21-27 NO finanz.", header=None, dtype=str)
    hdr = int((raw.iloc[:, 2] == "PRO_COM_T").idxmax()) + 1
    df = raw.iloc[hdr:].copy().reset_index(drop=True)
    df.columns = COLS
    df = df.drop(columns=["_drop"])
    # Alcuni codici sono salvati come numeri, senza lo zero iniziale (es. 69006 Bomba)
    df["pro_com_t"] = df["pro_com_t"].str.strip().str.zfill(6)
    for c in ("area_snai","snai_2020"):
        df[c] = df[c].str.strip()
    df["pop_2020"] = pd.to_numeric(df["pop_2020"], errors="coerce")
    return df[df["pro_com_t"].notna() & df["pro_com_t"].str.match(r"^\d{6}$")].copy()

AREE_SOLO_1420 = ['Alta Valtellina', 'Val Bormida', 'Val di Lanzo', "Val d'Ossola", 'Valli Grana e Maira']

def load_sheet_1420():
    COLS = ["pro_com_t","comune","regione","provincia","pop_2020","macro_ai_2020","snai_2020","_prov","area_snai","_km2"]
    df = pd.read_excel(EXCEL_72, sheet_name="Comuni 72 Aree SNAI 14-20",
                       header=None, skiprows=2, names=COLS, dtype=str)
    for c in ("area_snai","snai_2020"):
        df[c] = df[c].str.strip()
    df["pro_com_t"] = df["pro_com_t"].str.strip().str.zfill(6)
    df["pop_2020"] = pd.to_numeric(df["pop_2020"], errors="coerce")
    return df[df["area_snai"].isin(AREE_SOLO_1420)].drop(columns=["_prov","_km2"])

df_all = pd.concat([load_sheet_totale(), load_sheet_no(), load_sheet_1420()], ignore_index=True)

# ── Extra per-comune data: superficie km², tempi di percorrenza ────────────────
_mappa = pd.read_excel(EXCEL_MAPPA, sheet_name="DATI", header=2, dtype=str)
_mappa.columns = [str(c).strip() for c in _mappa.columns]
_km2_col  = [c for c in _mappa.columns if 'superficie' in c.lower()][0]
_min_col  = [c for c in _mappa.columns if 'tempi' in c.lower()][0]
_mappa['_procom'] = _mappa['PROCOM_T'].str.zfill(6)
_mappa['_km2']    = pd.to_numeric(_mappa[_km2_col], errors='coerce')
_mappa['_min']    = pd.to_numeric(_mappa[_min_col], errors='coerce')
_comuni_extra = {row['_procom']: {'km2': row['_km2'], 'min': row['_min']}
                 for _, row in _mappa.iterrows() if pd.notna(row['_procom'])}

# ── Area-level investments from "Assegnazioni per Aree" ───────────────────────
_inv_raw = pd.read_excel(EXCEL_08, sheet_name="Assegnazioni per Aree", header=None, skiprows=5, dtype=str)
_inv_raw.columns = ['macroarea', 'regione', 'area', 'totale', 'fsc', 'fdr']
_area_inv = {}
for _, row in _inv_raw.iterrows():
    area = str(row.get('area') or '').strip()
    tot  = pd.to_numeric(row.get('totale'), errors='coerce')
    if area and pd.notna(tot):
        _area_inv[area] = int(tot)

def snai_letter(s):
    return s[0] if isinstance(s, str) and s.strip() else None

area_stats = {}
for area_name, grp in df_all.groupby("area_snai"):
    dist = {}
    for s in grp["snai_2020"]:
        ltr = snai_letter(s)
        if ltr:
            dist[ltr] = dist.get(ltr, 0) + 1
    area_stats[area_name] = {
        "n": int(len(grp)),
        "pop": int(grp["pop_2020"].sum()),
        "snai_dist": {k: dist[k] for k in sorted(dist)},
    }

# ── Base area list (regione, area, status; lat/lon only for solo-1420) ─────────
AREE_BASE = [
    # SI (43 aree)
    {"regione":"Abruzzo",               "area":"Piana del Cavaliere - Alto Liri",                                       "status":"SI"},
    {"regione":"Abruzzo",               "area":"Valle del Sagittario e dell'Alto Sangro",                               "status":"SI"},
    {"regione":"Basilicata",            "area":"Medio Agri",                                                            "status":"SI"},
    {"regione":"Basilicata",            "area":"Medio Basento",                                                         "status":"SI"},
    {"regione":"Calabria",              "area":"Alto Jonio Cosentino",                                                  "status":"SI"},
    {"regione":"Calabria",              "area":"Versante Tirrenico Aspromonte",                                         "status":"SI"},
    {"regione":"Campania",              "area":"Alto Matese",                                                           "status":"SI"},
    {"regione":"Campania",              "area":"Fortore Beneventano",                                                   "status":"SI"},
    {"regione":"Campania",              "area":"Sele Tanagro",                                                          "status":"SI"},
    {"regione":"Emilia-Romagna",        "area":"Appennino Forlivese e Cesenate",                                        "status":"SI"},
    {"regione":"Emilia-Romagna",        "area":"Appennino Modenese",                                                    "status":"SI"},
    {"regione":"Emilia-Romagna",        "area":"Appennino Parma Est",                                                   "status":"SI"},
    {"regione":"Friuli-Venezia Giulia", "area":"Valli del Torre e Natisone",                                            "status":"SI"},
    {"regione":"Lazio",                 "area":"Monti Lepini",                                                          "status":"SI"},
    {"regione":"Lazio",                 "area":"Pre.gio",                                                               "status":"SI"},
    {"regione":"Liguria",               "area":"Fontanabuona",                                                          "status":"SI"},
    {"regione":"Liguria",               "area":"Imperiese",                                                             "status":"SI"},
    {"regione":"Lombardia",             "area":"Lario Intelvese - Lario Ceresio",                                       "status":"SI"},
    {"regione":"Lombardia",             "area":"Valcamonica",                                                           "status":"SI"},
    {"regione":"Lombardia",             "area":"Valtrompia",                                                            "status":"SI"},
    {"regione":"Marche",                "area":"Appennino Alto Fermano",                                                "status":"SI"},
    {"regione":"Marche",                "area":"Montefeltro e Alta Valle del Metauro",                                  "status":"SI"},
    {"regione":"Molise",                "area":"Isernia - Venafro",                                                     "status":"SI"},
    {"regione":"Molise",                "area":"Medio Basso Molise",                                                    "status":"SI"},
    {"regione":"Piemonte",              "area":"Terre del Giarolo",                                                     "status":"SI"},
    {"regione":"Piemonte",              "area":"Valsesia",                                                              "status":"SI"},
    {"regione":"Puglia",                "area":"Alto Salento",                                                          "status":"SI"},
    {"regione":"Sardegna",              "area":"Barbagia",                                                              "status":"SI"},
    {"regione":"Sardegna",              "area":"Valle del Cedrino",                                                     "status":"SI"},
    {"regione":"Sicilia",               "area":"Bronte",                                                                "status":"SI"},
    {"regione":"Sicilia",               "area":"Corleone",                                                              "status":"SI"},
    {"regione":"Sicilia",               "area":"Troina",                                                                "status":"SI"},
    {"regione":"Toscana",               "area":"Alta Valdera - Alta Valdicecina - Colline Metallifere - Valdimerse",    "status":"SI"},
    {"regione":"Toscana",               "area":"Amiata Valdorcia - Amiata Grossetana - Colline del Fiora",             "status":"SI"},
    {"regione":"PA Bolzano",            "area":"Alta Val Venosta",                                                      "status":"SI"},
    {"regione":"PA Bolzano",            "area":"Val d'Ultimo - Alta Val di Non - Tesimo - Lana",                       "status":"SI"},
    {"regione":"PA Trento",             "area":"Giudicarie centrali ed esteriori",                                      "status":"SI"},
    {"regione":"PA Trento",             "area":"Valle Rendena",                                                         "status":"SI"},
    {"regione":"Umbria",                "area":"Media Valle del Tevere e Umbria meridionale",                           "status":"SI"},
    {"regione":"Umbria",                "area":"Unione di Comuni del Trasimeno",                                        "status":"SI"},
    {"regione":"Valle d'Aosta",         "area":"Mont Cervin",                                                           "status":"SI"},
    {"regione":"Veneto",                "area":"Alpago Zoldo",                                                          "status":"SI"},
    {"regione":"Veneto",                "area":"Cadore",                                                                "status":"SI"},
    # NO (13 aree)
    {"regione":"Basilicata",            "area":"Vulture",                                                               "status":"NO"},
    {"regione":"Calabria",              "area":"Alto Tirreno-Pollino",                                                  "status":"NO"},
    {"regione":"Emilia-Romagna",        "area":"Alta Val Trebbia e Val Tidone",                                         "status":"NO"},
    {"regione":"Emilia-Romagna",        "area":"Appennino Bolognese",                                                   "status":"NO"},
    {"regione":"Lazio",                 "area":"Etrusco Cimina",                                                        "status":"NO"},
    {"regione":"Liguria",               "area":"Val Bormida Ligure",                                                    "status":"NO"},
    {"regione":"Liguria",               "area":"Valle Scrivia",                                                         "status":"NO"},
    {"regione":"Marche",                "area":"Potenza Esino Musone",                                                  "status":"NO"},
    {"regione":"Sicilia",               "area":"Mussomeli",                                                             "status":"NO"},
    {"regione":"Sicilia",               "area":"Palagonia",                                                             "status":"NO"},
    {"regione":"Sicilia",               "area":"Santa Teresa di Riva",                                                  "status":"NO"},
    {"regione":"Toscana",               "area":"Valdichiana Senese",                                                    "status":"NO"},
    {"regione":"PA Bolzano",            "area":"Val Passiria - Tirolo",                                                 "status":"NO"},
    # CONF (67 aree)
    {"regione":"Abruzzo",               "area":"Alto Aterno - Gran Sasso Laga",                                        "status":"CONF"},
    {"regione":"Abruzzo",               "area":"Basso Sangro - Trigno",                                                "status":"CONF"},
    {"regione":"Abruzzo",               "area":"Gran Sasso - Valle Subequana",                                         "status":"CONF"},
    {"regione":"Abruzzo",               "area":"Valfino-Vestina",                                                       "status":"CONF"},
    {"regione":"Abruzzo",               "area":"Valle del Giovenco - Valle Roveto",                                    "status":"CONF"},
    {"regione":"Basilicata",            "area":"Alto Bradano",                                                          "status":"CONF"},
    {"regione":"Basilicata",            "area":"Marmo Platano",                                                         "status":"CONF"},
    {"regione":"Basilicata",            "area":"Mercure - Alto Sinni - Val Sarmento",                                   "status":"CONF"},
    {"regione":"Basilicata",            "area":"Montagna Materana",                                                     "status":"CONF"},
    {"regione":"Calabria",              "area":"Versante Ionico - Serre",                                               "status":"CONF"},
    {"regione":"Calabria",              "area":"Grecanica",                                                             "status":"CONF"},
    {"regione":"Calabria",              "area":"Reventino - Savuto",                                                    "status":"CONF"},
    {"regione":"Calabria",              "area":"Sila e Presila",                                                        "status":"CONF"},
    {"regione":"Campania",              "area":"Alta Irpinia",                                                          "status":"CONF"},
    {"regione":"Campania",              "area":"Cilento Interno",                                                       "status":"CONF"},
    {"regione":"Campania",              "area":"Tammaro - Titerno",                                                     "status":"CONF"},
    {"regione":"Campania",              "area":"Vallo di Diano",                                                        "status":"CONF"},
    {"regione":"Emilia-Romagna",        "area":"Alta Valmarecchia",                                                     "status":"CONF"},
    {"regione":"Emilia-Romagna",        "area":"Appennino Emiliano",                                                    "status":"CONF"},
    {"regione":"Emilia-Romagna",        "area":"Appennino Piacentino Parmense",                                        "status":"CONF"},
    {"regione":"Emilia-Romagna",        "area":"Basso Ferrarese",                                                       "status":"CONF"},
    {"regione":"Friuli-Venezia Giulia", "area":"Alta Carnia",                                                           "status":"CONF"},
    {"regione":"Friuli-Venezia Giulia", "area":"Dolomiti Friulane",                                                     "status":"CONF"},
    {"regione":"Friuli-Venezia Giulia", "area":"Canal del Ferro - Val Canale",                                         "status":"CONF"},
    {"regione":"Lazio",                 "area":"Alta Tuscia Antica Città del Castro",                                   "status":"CONF"},
    {"regione":"Lazio",                 "area":"Monti Reatini",                                                         "status":"CONF"},
    {"regione":"Lazio",                 "area":"Monti Simbruini",                                                       "status":"CONF"},
    {"regione":"Lazio",                 "area":"Valle del Comino",                                                      "status":"CONF"},
    {"regione":"Liguria",               "area":"Beigua SOL",                                                            "status":"CONF"},
    {"regione":"Liguria",               "area":"Alta Valle Arroscia",                                                   "status":"CONF"},
    {"regione":"Liguria",               "area":"Antola-Tigullio",                                                       "status":"CONF"},
    {"regione":"Liguria",               "area":"Val di Vara",                                                           "status":"CONF"},
    {"regione":"Lombardia",             "area":"Alto Lago di Como e Valli del Lario",                                   "status":"CONF"},
    {"regione":"Lombardia",             "area":"Appennino Lombardo - Alto Oltrepò Pavese",                             "status":"CONF"},
    {"regione":"Lombardia",             "area":"Valchiavenna",                                                          "status":"CONF"},
    {"regione":"Marche",                "area":"Appennino Basso Pesarese e Anconetano",                                "status":"CONF"},
    {"regione":"Marche",                "area":"Alto Maceratese",                                                       "status":"CONF"},
    {"regione":"Marche",                "area":"Piceno",                                                                "status":"CONF"},
    {"regione":"Molise",                "area":"Alto Medio Sannio",                                                     "status":"CONF"},
    {"regione":"Molise",                "area":"Fortore",                                                               "status":"CONF"},
    {"regione":"Molise",                "area":"Mainarde",                                                              "status":"CONF"},
    {"regione":"Molise",                "area":"Matese",                                                                "status":"CONF"},
    {"regione":"Puglia",                "area":"Alta Murgia",                                                           "status":"CONF"},
    {"regione":"Puglia",                "area":"Gargano",                                                               "status":"CONF"},
    {"regione":"Puglia",                "area":"Monti Dauni",                                                           "status":"CONF"},
    {"regione":"Puglia",                "area":"Sud Salento",                                                           "status":"CONF"},
    {"regione":"Sardegna",              "area":"Alta Marmilla",                                                         "status":"CONF"},
    {"regione":"Sardegna",              "area":"Gennargentu - Mandrolisai",                                             "status":"CONF"},
    {"regione":"Sicilia",               "area":"Calatino",                                                              "status":"CONF"},
    {"regione":"Sicilia",               "area":"Madonie",                                                               "status":"CONF"},
    {"regione":"Sicilia",               "area":"Nebrodi",                                                               "status":"CONF"},
    {"regione":"Sicilia",               "area":"Valle del Simeto",                                                      "status":"CONF"},
    {"regione":"Sicilia",               "area":"Terre Sicane",                                                          "status":"CONF"},
    {"regione":"Toscana",               "area":"Casentino - Valtiberina",                                               "status":"CONF"},
    {"regione":"Toscana",               "area":"Garfagnana-Lunigiana - Media Valle del Serchio - Appennino Pistoiese", "status":"CONF"},
    {"regione":"Toscana",               "area":"Valdarno e Valdisieve, Mugello, Val Bisenzio",                         "status":"CONF"},
    {"regione":"PA Trento",             "area":"Tesino",                                                                "status":"CONF"},
    {"regione":"PA Trento",             "area":"Val di Sole",                                                           "status":"CONF"},
    {"regione":"Umbria",                "area":"Nord Est Umbria",                                                       "status":"CONF"},
    {"regione":"Umbria",                "area":"Sud Ovest Orvietano",                                                   "status":"CONF"},
    {"regione":"Umbria",                "area":"Val Nerina",                                                            "status":"CONF"},
    {"regione":"Valle d'Aosta",         "area":"Grand Paradis",                                                         "status":"CONF"},
    {"regione":"Valle d'Aosta",         "area":"Bassa Valle",                                                           "status":"CONF"},
    {"regione":"Veneto",                "area":"Agordino",                                                              "status":"CONF"},
    {"regione":"Veneto",                "area":"Comelico",                                                              "status":"CONF"},
    {"regione":"Veneto",                "area":"Contratto di Foce - Delta del Po",                                      "status":"CONF"},
    {"regione":"Veneto",                "area":"Spettabile Reggenza",                                                   "status":"CONF"},
    # solo-1420 (5 aree)
    {"regione":"Lombardia",             "area":"Alta Valtellina",     "status":"1420", "n":5},
    {"regione":"Piemonte",              "area":"Val Bormida",         "status":"1420", "n":33},
    {"regione":"Piemonte",              "area":"Val di Lanzo",        "status":"1420", "n":19},
    {"regione":"Piemonte",              "area":"Val d'Ossola",        "status":"1420", "n":10},
    {"regione":"Piemonte",              "area":"Valli Grana e Maira", "status":"1420", "n":18},
]

# ── Compute totals ─────────────────────────────────────────────────────────────
def total_n(status):
    return sum(area_stats.get(a['area'], {}).get('n', 0) for a in AREE_BASE if a['status'] == status)

si_n    = total_n('SI')
conf_n  = total_n('CONF')
no_n    = total_n('NO')
known_n = si_n + conf_n + no_n
n_1420  = total_n('1420')
tot_n   = known_n + n_1420

# ── Generate AREE JS array ─────────────────────────────────────────────────────
def jv(v):
    if v is None:
        return 'null'
    return json.dumps(v, ensure_ascii=False)

aree_lines = []
for a in AREE_BASE:
    stats = area_stats.get(a['area'], {})
    n    = stats.get('n', a.get('n'))
    pop  = stats.get('pop', a.get('pop'))
    dist = stats.get('snai_dist')
    parts = [
        f'regione:{jv(a["regione"])}',
        f'area:{jv(a["area"])}',
        f'n:{jv(n)}',
        f'pop:{jv(pop)}',
        f'status:{jv(a["status"])}',
        f'snai_dist:{jv(dist)}',
    ]
    if 'lat' in a:
        parts += [f'lat:{a["lat"]}', f'lon:{a["lon"]}']
    aree_lines.append('  {' + ','.join(parts) + '}')

AREE_JS = 'const AREE = [\n' + ',\n'.join(aree_lines) + '\n];'

# ── Generate COMUNI_BY_AREA JS object ─────────────────────────────────────────
# Keys: n=nome, p=provincia(2 chars), pop=popolazione, s=snai letter,
#       km2=superficie, min=tempi percorrenza
comuni_by_area = {}
for area_name, grp in df_all.groupby("area_snai"):
    entries = []
    for _, row in grp.sort_values("comune").iterrows():
        prov   = str(row.get("provincia") or "").strip()
        snai   = str(row.get("snai_2020") or "").strip()
        pop    = int(row["pop_2020"]) if pd.notna(row.get("pop_2020")) else None
        procom = str(row.get("pro_com_t") or "").strip().zfill(6)
        extra  = _comuni_extra.get(procom, {})
        km2_v  = extra.get('km2')
        min_v  = extra.get('min')
        entry  = {
            "n":   str(row["comune"]).strip(),
            "p":   prov[:2] if prov else "",
            "pop": pop,
            "s":   snai[0] if snai else "",
            "pc":  procom,
        }
        if km2_v is not None and not pd.isna(km2_v):
            entry["km2"] = round(float(km2_v), 1)
        if min_v is not None and not pd.isna(min_v):
            entry["min"] = round(float(min_v), 1)
        entries.append(entry)
    comuni_by_area[area_name] = entries

COMUNI_JS = 'const COMUNI_BY_AREA = ' + json.dumps(comuni_by_area, ensure_ascii=False, separators=(',', ':')) + ';'

# ── Area investments JS object ─────────────────────────────────────────────────
AREA_INV_JS = 'const AREA_INV = ' + json.dumps(_area_inv, ensure_ascii=False, separators=(',', ':')) + ';'

# ── HTML template ──────────────────────────────────────────────────────────────
HTML = r"""<!DOCTYPE html>
<html lang="it" data-theme="mediterraneo">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Dashboard Aree Interne SNAI</title>
<script>
// Prima del disegno, cosi' la pagina non lampeggia con un altro tema
const TEMI = ['mediterraneo','appennino'];
{ let t = null; try { t = localStorage.getItem('snai-theme'); } catch(e) {}
  if (TEMI.includes(t)) document.documentElement.dataset.theme = t; }
</script>
<style>LEAFLET_CSS_PLACEHOLDER</style>
<script>LEAFLET_JS_PLACEHOLDER</script>
<script>CHART_JS_PLACEHOLDER</script>
<style>
  FONT_CSS_PLACEHOLDER
  /* Temi: mediterraneo e' il predefinito, gli altri ridefiniscono solo i colori propri */
  :root {
    --bg:#E4ECFF; --surface:#FFFFFF; --sunken:#EEF3FF; --line:#CBD7F5; --line-strong:#7C8FC4;
    --ink:#0B1B4D; --ink2:#44537F; --accent:#1238D6; --accent-soft:#DCE5FF;
    --brand:#1238D6; --brand-ink2:#D3DEFF; --brand-line:#5E7BEE;
    --st-si:#006B40; --st-conf:#3D8BFF; --st-no:#F26419; --st-1420:#8C8F99;
    --map-region:#5A6EA8; --sea:#BCD8FF;
    --map-hover:#0B1B4D; --map-comune:#0B1B4D; --sev-ok:#44537F; --sev-nd:#44537F;
    --brand-ink:#FFFFFF; --map-edge:#FFFFFF;
    --is-c:#D9D2E3; --is-d:#C3A6D6; --is-e:#9560B4; --is-f:#57277A;
    --sev-critico:#B3261E; --sev-limitato:#8F5600;
    --sll-a:#B83B77; --sll-b:#5550B5; --sll-c:#77791A; --sll-d:#8A7767;
    --cf:#E0A800; --cf-bg:#FFF3CC; --cf-ink:#5C4300;
    --shadow:0 6px 20px rgba(11,27,77,.18);
    color-scheme:light;
  }
  :root[data-theme="appennino"] {
    --bg:#E6F5E9; --surface:#FFFFFF; --sunken:#EEF8EF; --line:#C6E3CC; --line-strong:#6C9C7A;
    --ink:#08301C; --ink2:#3B604A; --accent:#007A3E; --accent-soft:#D3F2DC;
    --brand:#007A3E; --brand-ink2:#D0F5DC; --brand-line:#4FAE7B;
    --st-si:#005C2E; --st-conf:#3D8BFF; --st-no:#F4511E; --st-1420:#8A8F8C;
    --map-region:#4F7A62; --sea:#A9E0EE;
    --map-hover:#08301C; --map-comune:#08301C; --sev-ok:#3B604A; --sev-nd:#3B604A;
  }
  *, *::before, *::after { box-sizing:border-box; margin:0; padding:0; }
  html { scrollbar-color:var(--line-strong) transparent; }
  body { font-family:'Titillium Web','Segoe UI',system-ui,sans-serif; font-size:.9375rem; line-height:1.45; background:var(--bg); color:var(--ink); height:100dvh; min-height:640px; display:flex; flex-direction:column; accent-color:var(--accent); }
  ::selection { background:var(--accent); color:var(--surface); }
  button, input, select { font:inherit; color:inherit; }
  button { cursor:pointer; }
  :focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
  .ico { width:18px; height:18px; flex:none; fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; }
  h1, h2, h3 { line-height:1.25; text-wrap:balance; }
  h3 { font-size:.9375rem; font-weight:600; }

  /* Intestazione */
  header { background:var(--brand); color:var(--brand-ink); padding:12px 20px; display:flex; align-items:center; gap:10px; }
  .logo { flex:1; min-width:0; }
  .logo h1 { font-size:1.25rem; font-weight:700; }
  .logo p { font-size:.8125rem; color:var(--brand-ink2); }
  header button { display:inline-flex; align-items:center; gap:8px; min-height:38px; padding:0 13px; background:transparent; border:1px solid var(--brand-line); border-radius:6px; font-size:.875rem; font-weight:600; white-space:nowrap; transition:background-color .15s ease-out; }
  header button:hover { background:rgba(255,255,255,.12); }
  header button:focus-visible, header select:focus-visible { outline-color:#fff; }
  header select { min-height:38px; padding:0 8px; background:var(--brand); color:var(--brand-ink); border:1px solid var(--brand-line); border-radius:6px; font:inherit; font-size:.875rem; font-weight:600; cursor:pointer; }
  header select option { background:var(--surface); color:var(--ink); }
  .tema { display:inline-flex; align-items:center; gap:8px; font-size:.875rem; color:var(--brand-ink2); }

  /* Fascia stati: totali, legenda e filtro */
  .status-strip { display:flex; align-items:stretch; background:var(--surface); border-bottom:1px solid var(--line); padding:0 20px; }
  .totals { display:flex; gap:24px; align-items:center; padding:8px 28px 8px 0; font-size:.875rem; color:var(--ink2); white-space:nowrap; }
  .totals strong { font-size:1.375rem; font-weight:700; color:var(--ink); margin-right:3px; }
  .status-keys { flex:1; display:grid; grid-template-columns:repeat(4,1fr); border-left:1px solid var(--line); }
  .status-key { display:flex; align-items:center; gap:9px; padding:10px 14px; background:none; border:0; border-right:1px solid var(--line); text-align:left; font-size:.875rem; line-height:1.2; color:var(--ink2); transition:background-color .15s ease-out; }
  .status-key strong { font-size:1.125rem; font-weight:700; color:var(--ink); }
  .status-key:hover { background:var(--sunken); }
  .status-key:focus-visible { outline-offset:-2px; }
  .status-key[aria-pressed="true"] { background:var(--accent-soft); color:var(--ink); font-weight:600; }
  .status-keys.has-sel .status-key[aria-pressed="false"] .sw { opacity:.4; }
  .sw { display:inline-block; width:14px; height:14px; border-radius:3px; flex:none; background:var(--c); }
  .sw.dash { background:color-mix(in srgb,var(--c) 45%,transparent); border:2px dashed var(--c); }

  /* Struttura */
  .main { flex:1; min-height:0; display:grid; grid-template-columns:288px minmax(0,1fr) 320px; }
  .sidebar, .right-panel { background:var(--surface); overflow-y:auto; }
  .sidebar { border-right:1px solid var(--line); }
  .right-panel { border-left:1px solid var(--line); padding:18px; }
  .sidebar-section { padding:18px; }
  .sidebar-section + .sidebar-section { border-top:1px solid var(--line); }
  .sidebar-section h3 { margin-bottom:10px; }
  .chart-wrap { position:relative; height:180px; }
  .chart-wrap-tall { position:relative; height:400px; }
  .facts { display:grid; gap:9px; }
  .facts div { display:grid; grid-template-columns:64px 1fr; gap:10px; align-items:baseline; }
  .facts dt { grid-column:2; grid-row:1; font-size:.875rem; color:var(--ink2); line-height:1.3; }
  .facts dd { grid-column:1; grid-row:1; font-size:1.125rem; font-weight:700; }
  .note { font-size:.8125rem; color:var(--ink2); line-height:1.5; margin-top:12px; }
  .center-col { display:flex; flex-direction:column; min-width:0; min-height:0; }
  #map { flex:1; min-height:0; z-index:1; background:var(--bg); font-family:inherit; }

  /* Filtri */
  .filter-bar { background:var(--surface); border-bottom:1px solid var(--line); padding:9px 14px; display:flex; align-items:flex-end; gap:8px; flex-wrap:wrap; }
  .fg { display:flex; flex-direction:column; gap:2px; flex:1 1 100px; min-width:0; }
  .fg label { font-size:.8125rem; color:var(--ink2); }
  .fg select, .fg input { width:100%; height:36px; padding:0 9px; background:var(--surface); border:1px solid var(--line-strong); border-radius:6px; font-size:.875rem; text-overflow:ellipsis; }
  .fg select:hover, .fg input:hover { border-color:var(--accent); }
  .fg input::placeholder { color:var(--ink2); opacity:1; }
  .btn-layer, .btn-reset { display:inline-flex; align-items:center; justify-content:center; gap:7px; height:36px; padding:0 11px; background:var(--surface); border:1px solid var(--line-strong); border-radius:6px; font-size:.875rem; white-space:nowrap; transition:background-color .15s ease-out; }
  .scelta-layer { display:grid; grid-auto-flow:column; gap:1px; background:var(--line-strong); border:1px solid var(--line-strong); border-radius:6px; overflow:hidden; }
  .scelta-layer .btn-layer { border:0; border-radius:0; }
  .scelta-layer .btn-layer:focus-visible { outline-offset:-3px; }
  .btn-layer .ico { width:15px; height:15px; display:none; }
  .btn-layer:hover, .btn-reset:hover { background:var(--sunken); }
  .btn-layer.active { background:var(--accent-soft); font-weight:600; }
  .btn-layer.active .ico { display:block; color:var(--accent); }

  /* Pannello di dettaglio */
  .rp-header { display:flex; align-items:center; gap:10px; margin-bottom:4px; color:var(--ink2); min-height:24px; }
  .btn-back { display:inline-flex; align-items:center; gap:5px; height:32px; padding:0 10px 0 6px; background:none; border:1px solid var(--line-strong); border-radius:6px; font-size:.875rem; color:var(--ink); }
  .btn-back:hover { background:var(--sunken); }
  .stats-title, .sll-title { font-size:1.375rem; font-weight:700; line-height:1.2; margin-bottom:6px; overflow-wrap:anywhere; }
  .status-line { display:flex; align-items:center; gap:7px; font-size:.875rem; color:var(--ink2); }
  .sub-line, .sll-region { font-size:.875rem; color:var(--ink2); }
  .link { background:none; border:0; padding:0; color:var(--accent); font-weight:600; text-decoration:underline; text-underline-offset:3px; text-align:left; }
  .s-kpi-row { display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:14px; }
  .s-kpi .val { display:block; font-size:1.25rem; font-weight:700; line-height:1.2; }
  .s-kpi .val.txt { font-size:1rem; }
  .s-kpi .lbl { display:block; font-size:.8125rem; color:var(--ink2); }
  .s-section-title, .econ-title { font-size:.9375rem; font-weight:600; margin:22px 0 8px; }
  .legend { display:flex; flex-direction:column; gap:9px; }
  .legend-item { display:flex; align-items:center; gap:9px; font-size:.875rem; line-height:1.35; }
  .legend-item .sw { align-self:flex-start; margin-top:2px; }
  .legend-item.dim, .legend-item.dim strong { color:var(--ink2); font-weight:400; }
  .legend-item.dim .sw { opacity:.3; }
  .legend-item .cnt { color:var(--ink2); }
  .item-list { border-top:1px solid var(--line); }
  .list-item, .comune-item { display:block; width:100%; text-align:left; background:none; border:0; border-bottom:1px solid var(--line); padding:9px 6px; transition:background-color .15s ease-out; }
  .list-item:hover, .comune-item:hover { background:var(--sunken); }
  .list-item:focus-visible, .comune-item:focus-visible { outline-offset:-2px; }
  .i-name, .c-name { display:flex; align-items:center; gap:8px; font-size:.9375rem; font-weight:600; line-height:1.3; }
  .c-name .prov { font-weight:400; color:var(--ink2); }
  .i-meta, .c-meta { display:block; font-size:.8125rem; color:var(--ink2); margin-top:1px; }
  .i-meta { padding-left:22px; }
  .capofila-row { margin-top:14px; padding:8px 11px; background:var(--cf-bg); color:var(--cf-ink); border-radius:6px; font-size:.875rem; }
  .capofila-val { font-weight:600; }
  .capofila-badge { font-size:.75rem; font-weight:600; background:var(--cf-bg); color:var(--cf-ink); border-radius:4px; padding:1px 7px; }

  /* Accessibilità ai servizi: l'altezza del segno ripete il livello */
  .acc-key { display:flex; flex-wrap:wrap; gap:4px 14px; font-size:.8125rem; color:var(--ink2); margin-bottom:8px; }
  .acc-key span { display:inline-flex; align-items:center; gap:5px; }
  .acc-dots { display:flex; align-items:flex-end; gap:3px; height:14px; margin-top:5px; }
  .acc-dot { display:inline-block; width:10px; height:14px; border-radius:2px; background:var(--sev-ok); }
  .acc-dot.limitato { height:9px; background:var(--sev-limitato); }
  .acc-dot.critico { height:4px; background:var(--sev-critico); }
  .acc-dot.nd { height:2px; background:var(--sev-nd); }
  .acc-table { width:100%; border-collapse:collapse; font-size:.875rem; border-top:1px solid var(--line); }
  .acc-table th, .acc-table td { padding:6px 0; border-bottom:1px solid var(--line); text-align:left; font-weight:400; }
  .acc-table td { padding-left:10px; white-space:nowrap; }
  .acc-table .v { text-align:right; font-weight:700; }
  .acc-table .s { width:92px; }
  .acc-table .s span { display:inline-flex; align-items:center; gap:6px; }
  .acc-table .critico { color:var(--sev-critico); font-weight:600; }
  .acc-table .limitato { color:var(--sev-limitato); font-weight:600; }
  .acc-table .ok, .acc-table .nd { color:var(--ink2); }
  .spec { display:flex; gap:9px; font-size:.875rem; }
  .spec .sw { margin-top:3px; }
  .spec small { display:block; font-size:.8125rem; color:var(--ink2); }
  .econ-row { display:flex; justify-content:space-between; gap:12px; padding:6px 0; border-bottom:1px solid var(--line); font-size:.875rem; }
  .econ-row .ek { color:var(--ink2); }
  .econ-row .ev { font-weight:600; }
  .econ-row.lead .ev { font-size:1.125rem; font-weight:700; }

  /* Tabella */
  .table-panel { background:var(--surface); border-top:1px solid var(--line); max-height:42vh; overflow:auto; flex:none; }
  .table-toggle { display:flex; align-items:center; justify-content:space-between; width:100%; height:42px; padding:0 20px; background:var(--surface); border:0; position:sticky; top:0; left:0; z-index:2; font-size:.875rem; font-weight:600; }
  .table-toggle:hover { background:var(--sunken); }
  .table-toggle:focus-visible { outline-offset:-2px; }
  .table-toggle .ico { transition:transform .2s ease-out; }
  .table-toggle[aria-expanded="false"] .ico { transform:rotate(180deg); }
  #tableContent table { width:100%; border-collapse:collapse; font-size:.875rem; }
  #tableContent th { position:sticky; top:42px; background:var(--sunken); color:var(--ink2); font-weight:600; text-align:left; padding:8px 20px; white-space:nowrap; }
  #tableContent td { padding:7px 20px; border-bottom:1px solid var(--line); }
  #tableContent .num { text-align:right; }
  #tableContent tbody tr:hover { background:var(--sunken); }
  .badge { display:inline-flex; align-items:center; gap:7px; white-space:nowrap; }

  /* Leaflet */
  /* Tile sovrapposte di 1px: evita le giunture agli zoom frazionari */
  .leaflet-container img.leaflet-tile { width:257px !important; height:257px !important; mix-blend-mode:normal; filter:url(#mappa-mediterraneo); }
  [data-theme="appennino"] .leaflet-container img.leaflet-tile { filter:url(#mappa-appennino); }
  #map { background:var(--sea); }
  .leaflet-container { font-family:inherit; font-size:.8125rem; }
  .leaflet-bar { border:1px solid var(--line-strong) !important; border-radius:6px; overflow:hidden; box-shadow:none !important; }
  .leaflet-bar a { background:var(--surface); color:var(--ink); border-bottom-color:var(--line); }
  .leaflet-bar a:hover { background:var(--sunken); color:var(--ink); }
  .leaflet-container .leaflet-control-attribution { background:var(--surface); color:var(--ink2); }
  .leaflet-container .leaflet-control-attribution a { color:var(--accent); }
  .area-fissata .sfondo { pointer-events:none !important; }
  .nome { position:absolute; left:0; top:0; white-space:nowrap; line-height:1; font-size:12px; font-weight:600; color:var(--ink); -webkit-text-stroke:3.5px var(--surface); paint-order:stroke fill; }
  .chiave { background:var(--surface); border:1px solid var(--line-strong); border-radius:6px; padding:8px 11px; font-size:.8125rem; line-height:1.35; color:var(--ink); max-width:270px; }
  .servizio { width:max-content; max-width:min(240px,40vw); white-space:normal; }
  .su-servizio .leaflet-tooltip:not(.etichetta) { display:none; }
  .chiave div { display:flex; align-items:center; gap:8px; }
  .chiave .barra { height:12px; margin:5px 0 3px; border:1px solid var(--line-strong); border-radius:3px; }
  .chiave .estremi { justify-content:space-between; gap:18px; }
  .chiave svg { flex:none; }
  .chiave p { margin:4px 0 0; color:var(--ink2); }
  .nome.citta { font-size:13px; font-weight:700; }
  .cartellino { display:flex; align-items:center; gap:4px; max-width:260px; padding:2px 2px 2px 12px; background:var(--surface); color:var(--ink); border:1px solid var(--line-strong); border-radius:6px; font-size:.875rem; font-weight:600; }
  .cartellino[hidden] { display:none; }
  .cartellino button { display:grid; place-items:center; flex:none; width:32px; height:32px; background:none; border:0; border-radius:4px; color:var(--ink2); }
  .cartellino button:hover { background:var(--sunken); color:var(--ink); }
  .comune-tooltip { background:var(--surface); border:1px solid var(--line-strong); border-radius:6px; color:var(--ink); font-family:inherit; padding:8px 11px; box-shadow:var(--shadow); }
  .comune-tooltip::before { display:none; }
  .ct-name { font-size:.9375rem; font-weight:700; margin-bottom:4px; padding-right:14px; }
  .ct-row { display:flex; justify-content:space-between; gap:16px; font-size:.8125rem; color:var(--ink2); line-height:1.6; }
  .ct-row > span:last-child { color:var(--ink); font-weight:600; }
  .ct-row .badge { color:var(--ink); }

  /* Note metodologiche */
  dialog { margin:auto; width:min(760px,92vw); max-height:86dvh; overflow-y:auto; border:0; border-radius:10px; background:var(--surface); color:var(--ink); box-shadow:var(--shadow); }
  dialog > div { padding:28px 32px; }
  dialog::backdrop { background:rgba(8,24,26,.6); }
  .modal-close { position:sticky; top:0; float:right; display:grid; place-items:center; width:38px; height:38px; background:var(--surface); border:1px solid var(--line-strong); border-radius:6px; }
  .modal-close:hover { background:var(--sunken); }
  .md h2 { font-size:1.375rem; margin-bottom:14px; }
  .md h3 { font-size:1.0625rem; margin:24px 0 8px; }
  .md p, .md li { line-height:1.6; max-width:72ch; }
  .md ul { margin:0 0 10px 20px; }
  .md code { font-family:ui-monospace,Consolas,monospace; font-size:.85em; background:var(--sunken); border-radius:4px; padding:1px 5px; overflow-wrap:anywhere; }
  .md hr { border:0; border-top:1px solid var(--line); margin:22px 0; }
  .tag-row { display:flex; flex-wrap:wrap; gap:7px; }
  .tag { background:var(--sunken); border-radius:5px; padding:3px 10px; font-size:.875rem; }

  /* Tablet: grafici sotto la mappa */
  @media (max-width:1100px) {
    body { height:auto; min-height:100dvh; }
    .main { flex:none; grid-template-columns:minmax(0,1fr) 300px; }
    .center-col, .right-panel { height:max(520px,68dvh); }
    .sidebar { grid-column:1/-1; grid-row:2; display:grid; grid-template-columns:1fr 1fr; border:0; border-top:1px solid var(--line); overflow:visible; }
    .sidebar-section:first-child { grid-row:1/3; border-right:1px solid var(--line); }
    .sidebar-section:nth-child(2) { border-top:0; }
    .status-strip { flex-direction:column; }
    .status-keys { border-left:0; border-top:1px solid var(--line); margin:0 -20px; }
    .table-panel { max-height:70dvh; }
  }
  @media (max-width:760px) {
    header { padding:12px 14px; align-items:flex-start; }
    .logo h1 { font-size:1.0625rem; }
    header button { min-height:44px; min-width:44px; justify-content:center; padding:0 12px; }
    header select { min-height:44px; }
    header button .txt, .tema .txt { display:none; }
    .status-strip { padding:0 14px; }
    .status-keys { margin:0 -14px; grid-template-columns:1fr 1fr; }
    .status-key { min-height:46px; }
    .status-key:nth-child(-n+2) { border-bottom:1px solid var(--line); }
    .main { display:flex; flex-direction:column; }
    .center-col { order:1; } .right-panel { order:2; } .sidebar { order:3; }
    .center-col { height:auto; }
    #map { flex:none; height:58dvh; min-height:340px; }
    .filter-bar { display:grid; grid-template-columns:1fr 1fr; padding:12px 14px; }
    .btn-reset { grid-column:1/-1; }
    .leaflet-bottom .chiave { margin-bottom:46px; }
    .scelta-layer { grid-auto-flow:row; grid-template-columns:repeat(6, auto); }
    .scelta-layer .btn-layer { grid-column:span 2; padding-inline:9px; }
    .scelta-layer .btn-layer:nth-child(n+4) { grid-column:span 3; }
    .fg select, .fg input, .btn-layer, .btn-reset { height:44px; font-size:1rem; }
    .right-panel { height:auto; border:0; border-top:1px solid var(--line); }
    .btn-back { height:44px; padding-right:14px; }
    .sidebar, .sidebar-section:first-child { display:block; border-right:0; }
    .sidebar-section:nth-child(2) { border-top:1px solid var(--line); }
    #tableContent td, #tableContent th { padding-inline:14px; }
    dialog > div { padding:20px; }
  }
  @media (max-width:380px) {
    .scelta-layer .btn-layer { font-size:.875rem; padding-inline:7px; }
    .scelta-layer .ico { display:none; }
  }
  @media (prefers-reduced-motion:reduce) { * { transition:none !important; } }
</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
  <symbol id="i-info" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.6v.1"/></symbol>
  <symbol id="i-reset" viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 2.6-5.9L4 8.5M4 4v4.5h4.5"/></symbol>
  <symbol id="i-check" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></symbol>
  <symbol id="i-back" viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></symbol>
  <symbol id="i-close" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></symbol>
  <symbol id="i-chevron" viewBox="0 0 24 24"><path d="M5 9l7 7 7-7"/></symbol>
FILTRI_MAPPA_PLACEHOLDER
</defs></svg>
<header>
  <div class="logo">
    <h1>Strategia Nazionale Aree Interne</h1>
    <p>Dashboard SNAI, cicli 2014-2020 e 2021-2027</p>
  </div>
  <label class="tema"><span class="txt">Tema</span>
    <select id="selTema" aria-label="Tema dei colori" onchange="cambiaTema(this.value)">
      <option value="mediterraneo">Mediterraneo</option>
      <option value="appennino">Appennino</option>
    </select></label>
  <button type="button" onclick="document.getElementById('infoModal').showModal()" aria-label="Note metodologiche"><svg class="ico" aria-hidden="true"><use href="#i-info"/></svg><span class="txt">Note metodologiche</span></button>
</header>
<div class="status-strip">
  <div class="totals"><span><strong>128</strong> aree totali</span><span><strong>KPI_TOT_N</strong> comuni SNAI</span></div>
  <div class="status-keys" id="statusKeys" role="group" aria-label="Legenda e filtro per stato">
    <button type="button" class="status-key" data-status="SI" aria-pressed="false" title="Filtra: finanziate 21-27"><span class="sw" style="--c:var(--st-si)"></span><span><strong>43</strong> finanziate 21-27</span></button>
    <button type="button" class="status-key" data-status="CONF" aria-pressed="false" title="Filtra: confermate 14-20"><span class="sw" style="--c:var(--st-conf)"></span><span><strong>67</strong> confermate 14-20</span></button>
    <button type="button" class="status-key" data-status="NO" aria-pressed="false" title="Filtra: non finanziate 21-27"><span class="sw" style="--c:var(--st-no)"></span><span><strong>13</strong> non finanziate 21-27</span></button>
    <button type="button" class="status-key" data-status="1420" aria-pressed="false" title="Filtra: solo ciclo 14-20"><span class="sw dash" style="--c:var(--st-1420)"></span><span><strong>5</strong> solo ciclo 14-20</span></button>
  </div>
</div>
<div class="main">
  <aside class="sidebar">
    <div class="sidebar-section">
      <h3>Aree per regione</h3>
      <div class="chart-wrap-tall"><canvas id="chartRegioni" role="img" aria-label="Numero di aree per regione, divise per stato"></canvas></div>
    </div>
    <div class="sidebar-section">
      <h3>Contesto ISTAT 2020</h3>
      <dl class="facts">
        <div><dt>comuni di area interna (D+E+F)</dt><dd>3.834</dd></div>
        <div><dt>popolazione nelle aree interne</dt><dd>22,7%</dd></div>
        <div><dt>superficie nazionale coperta</dt><dd>58,8%</dd></div>
        <div><dt>comuni AI nel Mezzogiorno</dt><dd>67,4%</dd></div>
      </dl>
      <p class="note">Le aree SNAI sono un sottoinsieme finanziato dei 3.834 comuni classificati da ISTAT.<br>Fonte: ISTAT, <em>La geografia delle aree interne nel 2020</em>, 20/07/2022.</p>
    </div>
    <div class="sidebar-section">
      <h3>Cicli a confronto (comuni)</h3>
      <div class="chart-wrap"><canvas id="chartCicli" role="img" aria-label="Comuni finanziati 21-27: KPI_SI_N; confermati 14-20: KPI_CONF_N; non finanziati: KPI_NO_N"></canvas></div>
    </div>
  </aside>
  <div class="center-col">
    <div class="filter-bar">
      <div class="fg"><label for="filtroRegione">Regione</label><select id="filtroRegione"><option value="">Tutte</option></select></div>
      <div class="fg"><label for="filtroFin">Status</label>
        <select id="filtroFin">
          <option value="">Tutti</option>
          <option value="SI">Finanziate 21-27 (43)</option>
          <option value="CONF">Confermate 14-20 (67)</option>
          <option value="NO">Non finanziate 21-27 (13)</option>
          <option value="1420">Solo ciclo 14-20 (5)</option>
        </select>
      </div>
      <div class="fg"><label for="searchArea">Cerca area</label><input type="text" id="searchArea" placeholder="es. Appennino&#8230;"></div>
      <div class="fg"><label for="searchComune">Cerca comune</label><input type="text" id="searchComune" placeholder="es. Fanano&#8230;"></div>
      <div class="fg sll-filter-group" id="sllFilterGroup" style="display:none">
        <label for="filtroSLLClasse">Classe SLL</label>
        <select id="filtroSLLClasse">
          <option value="">Tutte</option>
          <option value="A">A — Made in Italy</option>
          <option value="B">B — Manifatturiero pesante</option>
          <option value="C">C — Non manifatturiero</option>
          <option value="D">D — Non specializzato</option>
        </select>
      </div>
      <button type="button" class="btn-reset" onclick="resetFiltri()"><svg class="ico" aria-hidden="true"><use href="#i-reset"/></svg>Azzera</button>
    </div>
    <div id="map"></div>
  </div>
  <section class="right-panel" id="rightPanel" tabindex="-1" aria-label="Dettaglio"></section>
</div>
<div class="table-panel">
  <button type="button" class="table-toggle" id="tableToggle" aria-expanded="false" aria-controls="tableContent" onclick="toggleTable()">
    <span id="tableCount">Elenco: tutte le 128 aree</span>
    <svg class="ico" aria-hidden="true"><use href="#i-chevron"/></svg>
  </button>
  <div id="tableContent" style="display:none">
    <table>
      <thead><tr><th>Regione</th><th>Area SNAI</th><th class="num">N. Comuni</th><th class="num">Popolazione 2020</th><th>AI 2020</th><th>Status</th></tr></thead>
      <tbody id="tableBody"></tbody>
    </table>
  </div>
</div>

<!-- Info modal -->
<dialog id="infoModal" class="md" aria-labelledby="infoTitle" onclick="if(event.target===this)this.close()">
  <div>
    <button type="button" class="modal-close" aria-label="Chiudi" onclick="document.getElementById('infoModal').close()"><svg class="ico" aria-hidden="true"><use href="#i-close"/></svg></button>
    <h2 id="infoTitle">Dashboard SNAI: note metodologiche</h2>
    <p>Questa dashboard è stata costruita combinando fonti dati ufficiali DPCoe, elaborazione GIS vettoriale e un database semantico locale per l'analisi documentale.</p>

    <h3>Fonti dati</h3>
    <ul>
      <li><strong>DPCoe — Dipartimento per le Politiche di Coesione</strong>: fogli Excel ufficiali con l'elenco comuni per ciclo SNAI
        <ul>
          <li><code>08_elenco-aree-comuni.xlsx</code>: KPI_KNOWN_N comuni delle aree SI, CONF e NO (ciclo 21-27)</li>
          <li><code>elenco_aree_snai_14-20-e-21-27.xlsx</code>: 85 comuni delle 5 aree solo ciclo 14-20</li>
        </ul>
      </li>
      <li><strong>ISTAT — Mappa Aree Interne 2020</strong>: classificazione comune per comune (polo, cintura, intermedio, periferico, ultraperiferico)</li>
      <li><strong>openpolis/geojson-italy</strong>: confini comunali vettoriali (~30 MB, 7.896 comuni italiani)</li>
      <li><strong>OpenStreetMap</strong> (licenza ODbL): tracciati ferroviari non dismessi, stazioni e fermate. Alcune linee possono non avere un servizio passeggeri regolare. Non è indicata la classe Silver richiesta per un polo, perché RFI ha adottato una classificazione diversa</li>
      <li><strong>Ministero dell'Istruzione</strong> (CC BY 4.0): anagrafe delle scuole 2026/27, statali e paritarie, SCUOLE_TUTTE indirizzi di studio di scuola secondaria superiore (esclusi corsi serali e sezioni in carceri e ospedali). SCUOLE_POS hanno una posizione, ricavata da OpenStreetMap con codice, indirizzo o nome; le altre sono attribuite al solo comune. Da lontano una heatmap somma gli indirizzi di studio entro 15 km in linea d'aria, ognuno con un peso che cala con la distanza (scala logaritmica); per le scuole senza posizione la distanza parte dal centro del comune</li>
      <li><strong>Ministero della Salute</strong>: strutture della rete dell'emergenza al 31/12/2025. OSP_TUTTI strutture, di cui OSP_DEA con DEA di I o II livello (il requisito sanitario di un polo è almeno il I livello) e le altre con il solo pronto soccorso; gli ospedali senza pronto soccorso non ci sono. OSP_POS hanno una posizione, ricavata da OpenStreetMap con nome, indirizzo o comune; le altre non sono sulla mappa. Da lontano una heatmap somma i soli ospedali con DEA entro 30 km in linea d'aria, con un peso che cala con la distanza (scala logaritmica)</li>
    </ul>

    <h3>Elaborazione dati</h3>
    <ul>
      <li><strong>Lettura Excel</strong>: i dati comuni sono stati estratti dai fogli Excel DPCoe via <code>pandas</code>, con rilevamento automatico dell'header e validazione dei codici ISTAT a 6 cifre. I totali (SI=KPI_SI_N, CONF=KPI_CONF_N, NO=KPI_NO_N comuni) sono calcolati direttamente dall'Excel a ogni build, non hardcoded.</li>
      <li><strong>Generazione perimetri GIS</strong>: per ciascuna delle 128 aree SNAI, i confini comunali sono stati dissolti con <code>geopandas</code> (tolerance=0.002°) per ottenere il poligono d'area. Un secondo GeoJSON conserva i perimetri dei 1.967 comuni individuali (tolerance=0.003°) per la navigazione nel dettaglio.</li>
      <li><strong>VectorDB locale</strong>: i documenti SNAI (PDF, DOCX, relazioni di area, rapporti di monitoraggio) sono stati indicizzati in un database vettoriale <code>ChromaDB</code> per ricerca semantica ibrida, usando il modello di embedding <code>paraphrase-multilingual-MiniLM-L12-v2</code> (~115 MB). Il VectorDB permette di interrogare i documenti in linguaggio naturale e recuperare passaggi rilevanti con score di similarità.</li>
    </ul>

    <h3>Dashboard</h3>
    <ul>
      <li>Layout a 3 colonne: sidebar sinistra (grafici + contesto ISTAT), mappa centrale con barra filtri, pannello destro dinamico</li>
      <li>Navigazione gerarchica: <strong>Italia → Regione → Area → Comuni</strong>. Il pannello destro si aggiorna a ogni livello; al click su un'area la mappa zooma e sovrappone i confini dei singoli comuni</li>
      <li>Filtri: regione, status ciclo SNAI, nome area, nome comune (ricerca nei KPI_TOT_N comuni indicizzati)</li>
      <li>Dati embedded: GeoJSON aree (645 KB) + GeoJSON comuni (1.845 KB) + metadati comuni (~75 KB) — nessuna dipendenza server, file HTML unico</li>
    </ul>

    <hr>
    <h3>Stack tecnico</h3>
    <div class="tag-row">
      <span class="tag">Python</span><span class="tag">pandas</span><span class="tag">geopandas</span>
      <span class="tag">openpyxl</span><span class="tag">ChromaDB</span><span class="tag">sentence-transformers</span>
      <span class="tag">Leaflet.js</span><span class="tag">Chart.js</span>
    </div>
  </div>
</dialog>

<script>
// ── DATI ──────────────────────────────────────────────────────────────────────
// AREE_JS_PLACEHOLDER
// COMUNI_JS_PLACEHOLDER
// AREA_INV_JS_PLACEHOLDER

const AREA_META = {};
// Ente capofila per area SNAI — popolare da APQ e rapporti istruttoria DPCoe.
const CAPOFILA = {
  // ── Emilia-Romagna ───────────────────────────────────────────────────────
  "Basso Ferrarese":                         "Comune di Copparo",                      // APQ_Basso-Ferrarese.pdf
  // ── Marche ───────────────────────────────────────────────────────────────
  "Appennino Alto Fermano":                  "Comune di Amandola",                     // rapporto-istruttoria_marche.pdf
  "Monti Azzurri":                           "Unione Montana Potenza Esino Musone",    // rapporto-istruttoria_marche.pdf
  // ── Umbria ───────────────────────────────────────────────────────────────
  "Alta Valle del Tevere":                   "Comune di Gubbio",                       // rapporto-istruttoria_umbria.pdf (verif.)
  // ── P.A. Bolzano ─────────────────────────────────────────────────────────
  "Burgraviato":                             "Comunità Comprensoriale Burgraviato",    // snai-dossier_pa-bolzano.pdf
};
// Nome comune del capofila (per matching con COMUNI_GEO e lista comuni).
const CAPOFILA_COMUNE = {
  "Basso Ferrarese":        "Copparo",
  "Appennino Alto Fermano": "Amandola",
  "Alta Valle del Tevere":  "Gubbio",
};
AREE.forEach(a => { AREA_META[a.area] = a; });

function snaiLabel(dist) {
  if (!dist) return '—';
  const order = ['F','E','D','C','B','A'];
  return order.filter(k => dist[k] > 0).map(k => k+':'+dist[k]).join(' ') || '—';
}
// Colori: unica fonte le variabili CSS del tema. C() serve a Leaflet e Chart.js.
const C = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const icon = n => `<svg class="ico" aria-hidden="true"><use href="#i-${n}"/></svg>`;
function snaiVar(s) { return '--is-' + ('DEF'.includes(s) ? s.toLowerCase() : 'c'); }
function snaiName(s) {
  return {F:'Ultraperiferico',E:'Periferico',D:'Intermedio',C:'Cintura',B:'Polo intercomunale',A:'Polo'}[s] || s;
}
const AREA_DISPLAY = {'Pre.gio': 'Terre Di Pregio'};
function adn(a) { return AREA_DISPLAY[a] || a; }
function statusVar(s) { return '--st-' + (['SI','CONF','NO'].includes(s) ? s.toLowerCase() : '1420'); }
function statusSwatch(s) { return `<span class="sw${statusVar(s)==='--st-1420'?' dash':''}" style="--c:var(${statusVar(s)})"></span>`; }
function statusLabel(s) {
  if (s==='SI')   return 'Finanziata 21-27';
  if (s==='CONF') return 'Confermata 14-20';
  if (s==='NO')   return 'Non finanziata 21-27';
  return 'Solo ciclo 14-20';
}
function statusBadge(s) { return `<span class="badge">${statusSwatch(s)}${statusLabel(s)}</span>`; }

// ── MAPPA ─────────────────────────────────────────────────────────────────────
const map = L.map('map', {zoomSnap:0.5});
const vistaItalia = () => map.fitBounds([[36.5,6.6],[47.1,18.6]], {animate:false});
vistaItalia();
// Se la pagina parte senza dimensioni (scheda in secondo piano) l'inquadratura e'
// sbagliata: si ricalcola a ogni ridimensionamento finche' l'utente non muove la mappa.
let _vistaIniziale = true;
['pointerdown','wheel','keydown'].forEach(t =>
  map.getContainer().addEventListener(t, () => { _vistaIniziale = false; }, {capture:true, passive:true}));
new ResizeObserver(() => {
  const el = map.getContainer();
  if (!el.offsetWidth || !el.offsetHeight) return;
  map.invalidateSize({animate:false});
  if (_vistaIniziale) vistaItalia();
}).observe(map.getContainer());
// Basemap Esri Canvas: CARTO da settembre 2026 serve tile con filigrana
// "API KEY REQUIRED". Esri non richiede chiave, ma i suoi tile si fermano a
// z=16 (oltre restituisce un segnaposto di 2.521 byte), quindi maxNativeZoom.
const TILE_URL = 'https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}';
let tileLayer = L.tileLayer(TILE_URL, {
  attribution:'Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ',
  maxZoom:19, maxNativeZoom:16
}).addTo(map);

function normalizeReg(r) {
  return (r||'').replace(/^Regione\s+/i,'')
    .replace('Emilia Romagna','Emilia-Romagna')
    .replace("Valle d'Aosta/Vallée d'Aoste","Valle d'Aosta")
    .replace('Friuli Venezia Giulia','Friuli-Venezia Giulia')
    .trim();
}

// Confini regionali. Lo stile dipende dal tema: regionStyle() e' la sola
// fonte, cosi' il ripristino dopo il mouseout e il cambio tema non possono
// divergere dal valore iniziale.
let regionLayer = null;
function regionStyle() {
  return { color:C('--map-region'), weight:1.8, fillColor:C('--map-region'), fillOpacity:0.04, className:'sfondo' };
}

fetch('https://raw.githubusercontent.com/openpolis/geojson-italy/master/geojson/limits_IT_regions.geojson')
  .then(r=>r.json())
  .then(geo=>{
    regionLayer = L.geoJSON(geo,{
      style: regionStyle,
      onEachFeature(feat,layer){
        const nome=normalizeReg(feat.properties.reg_name);
        layer.on('click',e=>{
          L.DomEvent.stopPropagation(e);
          document.getElementById('filtroRegione').value=nome;
          applicaFiltri();
          map.fitBounds(layer.getBounds(),{padding:[40,40]});
        });
        layer.on('mouseover',e=>{e.target.setStyle({fillOpacity:0.16,weight:3});});
        layer.on('mouseout',e=>{e.target.setStyle(regionStyle());});
      }
    }).addTo(map);
    // La fetch puo' risolversi dopo il primo disegno delle aree SNAI: senza
    // questo il layer regioni finirebbe sopra, coprendole e intercettandone i clic.
    regionLayer.bringToBack();
    disegnaCopertura(map.getZoom());
  }).catch(()=>{});

const SNAI_GEO   = SNAI_GEOJSON_PLACEHOLDER;
const COMUNI_GEO = COMUNI_GEO_PLACEHOLDER;
const SLL_GEO    = SLL_GEOJSON_PLACEHOLDER;
const ACC_DATA   = ACC_DATA_PLACEHOLDER;
let _copertura  = false;
let snaiLayer   = null;
let comuniLayer = null;
let sllLayer    = null;
let _showSNAI   = true;
let _showSLL    = false;

// Una sola etichetta per aree e comuni: non possono comparirne due insieme.
const etichetta = L.tooltip({direction:'auto', offset:[14,0], opacity:1, className:'comune-tooltip etichetta'});
function mostraEtichetta(html, e) { etichetta.setContent(html); map.openTooltip(etichetta, e.latlng); }
function nascondiEtichetta() { map.closeTooltip(etichetta); }
map.on('zoomstart', nascondiEtichetta);

// Area fissata: finche' c'e', si scorrono solo i suoi comuni.
let _areaSel = null, _comuneSel = null;

// ── NOMI DEI COMUNI ───────────────────────────────────────────────────────────
// Prima le citta' principali, poi i comuni piu' piccoli zoomando. Con un'area fissata
// hanno la precedenza i suoi comuni. Un nome che ne coprirebbe un altro non si disegna.
const NOMI = NOMI_COMUNI_PLACEHOLDER;
const paneNomi = map.createPane('nomi');
paneNomi.style.zIndex = 620;
paneNomi.style.pointerEvents = 'none';
paneNomi.setAttribute('aria-hidden', 'true');
const _misura = document.createElement('canvas').getContext('2d');
function disegnaNomi() {
  const z = map.getZoom(), vista = map.getBounds().pad(0.15), presi = [];
  const interni = new Set((z >= 9 && COMUNI_BY_AREA[_areaSel] || []).map(c => c.pc));
  const peso = n => n[0] === _comuneSel ? 0 : interni.has(n[0]) ? 1 : 2;
  const scelti = NOMI.filter(n => (z >= n[4] || interni.has(n[0])) && vista.contains([n[2], n[3]]));
  if (_areaSel) scelti.sort((a, b) => peso(a) - peso(b));
  let html = '';
  for (const [pc, nome, lat, lng, zmin] of scelti) {
    const citta = zmin <= 9, p = map.latLngToLayerPoint([lat, lng]);
    _misura.font = `${citta ? '700 13px' : '600 12px'} 'Titillium Web','Segoe UI',sans-serif`;
    const w = _misura.measureText(nome).width, x = Math.round(p.x - w / 2), y = Math.round(p.y - 7);
    const b = [x - 5, y - 3, x + w + 5, y + 17];
    if (presi.some(o => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1])) continue;
    presi.push(b);
    html += `<div class="nome${citta ? ' citta' : ''} leaflet-zoom-hide" style="transform:translate(${x}px,${y}px)">${nome}</div>`;
  }
  paneNomi.innerHTML = html;
}
map.on('moveend', disegnaNomi);
document.fonts.load("600 12px 'Titillium Web'").then(disegnaNomi, disegnaNomi);

// ── SERVIZI DEI POLI: FERROVIE, SCUOLE SUPERIORI E OSPEDALI ───────────────────
// Disegnati sopra le aree senza intercettare il mouse: le etichette si cercano per vicinanza.
const FERROVIE = FERROVIE_PLACEHOLDER, STAZIONI = STAZIONI_PLACEHOLDER, SCUOLE = SCUOLE_PLACEHOLDER, OSPEDALI = OSPEDALI_PLACEHOLDER;
const TIPI_SCUOLA = ['liceo classico o scientifico', 'altro liceo', 'istituto tecnico', 'istituto professionale'];
const LIVELLI_OSPEDALE = ['Pronto soccorso, senza DEA', 'DEA di I livello', 'DEA di II livello'];
const _servizi = {ferrovie:false, scuole:false, ospedali:false};
const COL_SCUOLE = '#B0005E', COL_FERROVIE = '#1F2430', COL_OSPEDALI = '#0057A8';
const ZOOM_STAZIONI = 9, ZOOM_FERMATE = 10.5, ZOOM_SCUOLE = 10, ZOOM_DEA = 9, ZOOM_PS = 10;
for (const [nome, z] of [['copertura', 390], ['ferrovie', 450], ['servizi', 610]]) {
  const pane = map.createPane(nome);
  pane.style.zIndex = z;
  pane.style.pointerEvents = 'none';
}
const tela = L.DomUtil.create('canvas', 'leaflet-zoom-hide', map.getPane('servizi'));
tela.style.pointerEvents = 'none';
let lineeFerrovie = null, _punti = [], _etichettaServizio = '';
const _centri = new Map(NOMI.map(n => [n[0], n]));
const elencoTipi = t => t.map(i => TIPI_SCUOLA[i]).join(', ');

// Da lontano, al posto dei punti, una heatmap: ogni indirizzo di studio (o ospedale con DEA) vale 1
// dove si trova e scende a 0 al raggio in km; i valori si sommano. Scala logaritmica, uguale a ogni zoom.
const CALORE = {
  scuole:   {raggio:15, massimo:40, zoom:ZOOM_SCUOLE, sedi:() => SCUOLE.punti.map(p => [p[0], p[1], p[4]])
    .concat(SCUOLE.comuni.filter(c => _centri.has(c[0])).map(c => [..._centri.get(c[0]).slice(2, 4), c[2]]))},
  ospedali: {raggio:30, massimo:8, zoom:ZOOM_DEA, sedi:() => OSPEDALI.punti.filter(p => p[4]).map(p => [p[0], p[1], 1])},
};
const SCALA_CALORE = [[0, [255,240,165,0]], [.1, [255,232,130,165]], [.3, [253,180,70,195]], [.5, [238,90,60,205]], [.7, [190,28,110,215]], [1, [66,12,92,225]]];
const TAVOLOZZA = Array.from({length:256}, (_, i) => {
  const x = i / 255, k = Math.max(1, SCALA_CALORE.findIndex(s => s[0] >= x)), [a, ca] = SCALA_CALORE[k - 1], [b, cb] = SCALA_CALORE[k];
  return ca.map((c, j) => Math.round(c + (cb[j] - c) * (x - a) / (b - a)));
});
const telaCopertura = L.DomUtil.create('canvas', 'leaflet-zoom-hide', map.getPane('copertura'));
telaCopertura.style.pointerEvents = 'none';
let _italia = null, _ultimoCalore = '';
// Una heatmap alla volta: quella accesa per ultima.
function caloreAttivo(z) {
  const nomi = Object.keys(CALORE).filter(n => _servizi[n] && z < CALORE[n].zoom);
  return nomi.includes(_ultimoCalore) ? _ultimoCalore : nomi[0];
}
function disegnaCopertura(z) {
  const c = CALORE[caloreAttivo(z)], attiva = !!c, t = telaCopertura;
  t.style.display = attiva ? '' : 'none';
  if (attiva !== _copertura) {
    _copertura = attiva;  // le aree restano come contorno, per non coprire i colori
    if (snaiLayer) snaiLayer.resetStyle();
  }
  if (!attiva) return;
  c.punti ??= c.sedi();
  const CELLA = z < 7 ? 2 : 4, dim = map.getSize(), w = Math.ceil(dim.x / CELLA) + 1, h = Math.ceil(dim.y / CELLA) + 1, somma = new Float32Array(w * h);
  for (const [lat, lng, n] of c.punti) {
    const p = map.latLngToContainerPoint([lat, lng]), x = p.x / CELLA, y = p.y / CELLA;
    const R = c.raggio * 1000 / (40075016.7 * Math.cos(lat * Math.PI / 180) / (256 * 2 ** z)) / CELLA;
    for (let j = Math.max(0, Math.ceil(y - R)); j <= Math.min(h - 1, y + R); j++)
      for (let i = Math.max(0, Math.ceil(x - R)); i <= Math.min(w - 1, x + R); i++) {
        const d = Math.sqrt((i - x) ** 2 + (j - y) ** 2) / R;
        if (d < 1) somma[j * w + i] += n * (1 - d) ** 2;
      }
  }
  const griglia = document.createElement('canvas'), pieno = Math.log1p(4 * c.massimo);
  griglia.width = w; griglia.height = h;
  const gg = griglia.getContext('2d'), img = gg.createImageData(w, h);
  somma.forEach((v, i) => img.data.set(TAVOLOZZA[Math.min(255, Math.round(255 * Math.log1p(4 * v) / pieno))], i * 4));
  gg.putImageData(img, 0, 0);
  L.DomUtil.setPosition(t, map.containerPointToLayerPoint([0, 0]));
  t.width = dim.x; t.height = dim.y;
  const g = t.getContext('2d');
  // Ritaglio sull'Italia, se i confini regionali sono arrivati.
  if (regionLayer) {
    _italia ??= regionLayer.getLayers().flatMap(l => l.getLatLngs().flat(l.feature.geometry.type === 'Polygon' ? 0 : 1))
      .map(a => L.LineUtil.simplify(a.map(q => map.project(q, 10)), 2));
    const k = 2 ** (z - 10), o = map.getPixelBounds().min;
    g.beginPath();
    for (const a of _italia) { a.forEach((q, i) => g[i ? 'lineTo' : 'moveTo'](q.x * k - o.x, q.y * k - o.y)); g.closePath(); }
    g.clip();
  }
  g.drawImage(griglia, -CELLA / 2, -CELLA / 2, w * CELLA, h * CELLA);
}

function disegnaServizi() {
  const z = map.getZoom(), dim = map.getSize(), dpr = window.devicePixelRatio || 1;
  _punti = [];
  L.DomUtil.setPosition(tela, map.containerPointToLayerPoint([0, 0]));
  tela.width = dim.x * dpr; tela.height = dim.y * dpr;
  tela.style.width = dim.x + 'px'; tela.style.height = dim.y + 'px';
  const g = tela.getContext('2d'), vista = map.getBounds().pad(0.05);
  g.scale(dpr, dpr);
  const punto = (lat, lng, dy, testo, segno) => {
    const html = `<div class="servizio">${testo}</div>`;
    if (!vista.contains([lat, lng])) return;
    const p = map.latLngToContainerPoint([lat, lng]);
    g.beginPath(); segno(p.x, p.y + dy); g.fill(); g.stroke();
    _punti.push([p.x, p.y + dy, html]);
  };
  if (_servizi.ferrovie && z >= ZOOM_STAZIONI) {
    g.fillStyle = '#fff'; g.strokeStyle = COL_FERROVIE; g.lineWidth = 2;
    for (const [lat, lng, nome, fermata] of STAZIONI) {
      if (fermata && z < ZOOM_FERMATE) continue;
      punto(lat, lng, 0, `<div class="ct-name">${nome}</div>${fermata ? 'Fermata ferroviaria' : 'Stazione ferroviaria'}`,
        (x, y) => g.arc(x, y, fermata ? 2.8 : 4, 0, 7));
    }
  }
  if (_servizi.scuole && z >= ZOOM_SCUOLE) {
    const quadro = (x, y) => g.rect(x - 4, y - 4, 8, 8);
    g.fillStyle = '#fff'; g.strokeStyle = COL_SCUOLE; g.lineWidth = 2;
    for (const [pc, tipi, n] of SCUOLE.comuni) {
      const c = _centri.get(pc);
      if (c) punto(c[2], c[3], 17, `<div class="ct-name">${c[1]}</div>${n === 1 ? '1 indirizzo di studio superiore' : n + ' indirizzi di studio superiori'}: ${elencoTipi(tipi)}.<br>Posizione nel comune non nota.`, quadro);
    }
    g.fillStyle = COL_SCUOLE; g.strokeStyle = '#fff'; g.lineWidth = 1.5;
    for (const [lat, lng, nome, tipi] of SCUOLE.punti)
      punto(lat, lng, 0, `<div class="ct-name">${nome}</div>Scuola superiore: ${elencoTipi(tipi)}`, quadro);
  }
  if (_servizi.ospedali && z >= ZOOM_DEA) {
    const croce = (x, y) => { const a = 2.5, b = 7;
      [[-a,-b],[a,-b],[a,-a],[b,-a],[b,a],[a,a],[a,b],[-a,b],[-a,a],[-b,a],[-b,-a],[-a,-a]].forEach(([i, j], n) => g[n ? 'lineTo' : 'moveTo'](x + i, y + j)); g.closePath(); };
    for (const [lat, lng, nome, comune, livello, pediatrico] of OSPEDALI.punti) {
      if (!livello && z < ZOOM_PS) continue;
      g.fillStyle = livello ? COL_OSPEDALI : '#fff'; g.strokeStyle = livello ? '#fff' : COL_OSPEDALI; g.lineWidth = 1.5;
      punto(lat, lng, 0, `<div class="ct-name">${nome}</div>${comune}. ${pediatrico ? 'Solo pronto soccorso pediatrico' : LIVELLI_OSPEDALE[livello]}`, croce);
    }
  }
  disegnaCopertura(z);
  if (lineeFerrovie) lineeFerrovie.setStyle({weight:z < 8 ? .8 : 1.6});
  aggiornaChiave(z);
}

const sceltaLayer = L.control({position:'topright'});
sceltaLayer.onAdd = () => {
  const d = L.DomUtil.create('div', 'scelta-layer');
  d.setAttribute('role', 'group');
  d.setAttribute('aria-label', 'Layer della mappa');
  d.innerHTML = `<button type="button" class="btn-layer active" id="btnLayerSNAI" aria-pressed="true" onclick="toggleLayerSNAI()"><svg class="ico" aria-hidden="true"><use href="#i-check"/></svg>Aree SNAI</button><button type="button" class="btn-layer" id="btnLayerSLL" aria-pressed="false" onclick="toggleLayerSLL()"><svg class="ico" aria-hidden="true"><use href="#i-check"/></svg>SLL 2021</button><button type="button" class="btn-layer" id="btnFerrovie" aria-pressed="false" onclick="toggleServizio('ferrovie')"><svg class="ico" aria-hidden="true"><use href="#i-check"/></svg>Ferrovie</button><button type="button" class="btn-layer" id="btnScuole" aria-pressed="false" onclick="toggleServizio('scuole')"><svg class="ico" aria-hidden="true"><use href="#i-check"/></svg>Scuole superiori</button><button type="button" class="btn-layer" id="btnOspedali" aria-pressed="false" onclick="toggleServizio('ospedali')"><svg class="ico" aria-hidden="true"><use href="#i-check"/></svg>Ospedali</button>`;
  L.DomEvent.disableClickPropagation(d);
  return d;
};
const chiave = L.control({position:innerWidth <= 760 ? 'bottomleft' : 'topright'});
chiave.onAdd = () => { const d = L.DomUtil.create('div', 'chiave'); d.hidden = true; return d; };
function aggiornaChiave(z) {
  const d = chiave.getContainer(), segno = s => `<svg width="18" height="14" aria-hidden="true">${s}</svg>`;
  const q = (dentro, bordo) => segno(`<rect x="5" y="3" width="8" height="8" fill="${dentro}" stroke="${bordo}" stroke-width="2"/>`);
  const vicino = [];  // cosa compare avvicinandosi
  let h = '';
  if (_servizi.ferrovie) h += `<div>${segno(`<path d="M0 7H18" stroke="${COL_FERROVIE}" stroke-width="2"/>`)}Linea ferroviaria</div>`
    + (z >= ZOOM_STAZIONI ? `<div>${segno(`<circle cx="9" cy="7" r="4" fill="#fff" stroke="${COL_FERROVIE}" stroke-width="2"/>`)}Stazione${z >= ZOOM_FERMATE ? ' (piccola: fermata)' : ''}</div>` : (vicino.push('le stazioni'), ''));
  if (_servizi.scuole && z >= ZOOM_SCUOLE) h += `<div>${q(COL_SCUOLE, COL_SCUOLE)}Scuola superiore</div><div>${q('#fff', COL_SCUOLE)}Scuole nel comune, posizione non nota</div>`;
  const croce = (dentro, bordo) => segno(`<path d="M7 2h4v3h3v4h-3v3H7V9H4V5h3z" fill="${dentro}" stroke="${bordo}" stroke-width="1.5"/>`);
  if (_servizi.ospedali && z >= ZOOM_DEA) h += `<div>${croce(COL_OSPEDALI, COL_OSPEDALI)}Ospedale con DEA di I o II livello</div>`
    + (z >= ZOOM_PS ? `<div>${croce('#fff', COL_OSPEDALI)}Solo pronto soccorso</div>` : (vicino.push('i pronto soccorso senza DEA'), ''));
  const calore = caloreAttivo(z), testi = {scuole:['Scuole superiori vicine', 'nessuna', 'molte e vicine', 'le singole scuole'], ospedali:['Ospedali con DEA vicini', 'nessuno', 'molti e vicini', 'i singoli ospedali']}[calore];
  if (calore) h += `<div>${testi[0]}</div>
       <div class="barra" style="background:linear-gradient(90deg,${SCALA_CALORE.map(([x, c]) => `rgba(${c.slice(0, 3)},${c[3] / 255}) ${x * 100}%`)})"></div>
       <div class="estremi"><span>${testi[1]} entro ${CALORE[calore].raggio} km</span><span>${testi[2]}</span></div>`;
  if (calore) vicino.push(testi[3]);
  if (vicino.length) h += `<p>Avvicinati per vedere ${vicino.join(', ').replace(/, ([^,]*)$/, ' e $1')}.</p>`;
  const nascosto = Object.keys(CALORE).find(n => _servizi[n] && z < CALORE[n].zoom && n !== calore);
  if (nascosto) h += `<p>I colori ${nascosto === 'scuole' ? 'delle scuole tornano spegnendo gli ospedali' : 'degli ospedali tornano spegnendo le scuole'}.</p>`;
  d.innerHTML = h;
  d.hidden = !h;
}

function toggleServizio(nome) {
  const on = _servizi[nome] = !_servizi[nome];
  setLayerBtn({ferrovie:'btnFerrovie', scuole:'btnScuole', ospedali:'btnOspedali'}[nome], on);
  if (on && CALORE[nome]) _ultimoCalore = nome;
  if (nome === 'ferrovie') {
    if (!lineeFerrovie) {
      const linee = FERROVIE.map(l => {
        let a = 0, b = 0;
        const r = [];
        for (let i = 0; i < l.length; i += 2) r.push([(a += l[i]) / 1e4, (b += l[i + 1]) / 1e4]);
        return r;
      });
      lineeFerrovie = L.polyline(linee, {pane:'ferrovie', renderer:L.canvas({pane:'ferrovie'}), interactive:false,
        color:COL_FERROVIE, weight:1.6, opacity:.85, smoothFactor:1.5});
    }
    if (on) lineeFerrovie.addTo(map); else lineeFerrovie.remove();
  } else map.attributionControl[on ? 'addAttribution' : 'removeAttribution'](nome === 'scuole' ? 'Min. Istruzione' : 'Min. Salute');
  map.attributionControl[on ? 'addAttribution' : 'removeAttribution']('&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>');
  disegnaServizi();
}
map.on('moveend resize', () => { if (Object.values(_servizi).some(Boolean)) disegnaServizi(); });
// Arriva dopo gli eventi di aree e comuni: vicino a un servizio la sua etichetta sostituisce la loro.
map.on('mousemove', e => {
  let vicino = null, min = 9;
  const sopraControllo = e.originalEvent.target.closest('.leaflet-control');
  if (!sopraControllo) for (const p of _punti) {
    const d = Math.hypot(p[0] - e.containerPoint.x, p[1] - e.containerPoint.y);
    if (d <= min) { min = d; vicino = p; }
  }
  map.getContainer().classList.toggle('su-servizio', !!vicino);
  if (vicino) mostraEtichetta(_etichettaServizio = vicino[2], e); else lasciaServizio();
});
function lasciaServizio() {
  if (_etichettaServizio && etichetta.getContent() === _etichettaServizio) nascondiEtichetta();
  _etichettaServizio = '';
}
map.getContainer().addEventListener('mouseleave', () => { map.getContainer().classList.remove('su-servizio'); lasciaServizio(); });

const cartellino = L.control({position:'topright'});
cartellino.onAdd = () => {
  const d = L.DomUtil.create('div', 'cartellino');
  d.hidden = true;
  d.innerHTML = `<span></span><button type="button" aria-label="Deseleziona l'area" title="Deseleziona l'area">${icon('close')}</button>`;
  d.querySelector('button').addEventListener('click', deselezionaArea);
  L.DomEvent.disableClickPropagation(d);
  return d;
};
sceltaLayer.addTo(map);
cartellino.addTo(map);
chiave.addTo(map);
function segnaArea(areaName) {
  _areaSel = areaName;
  map.getContainer().classList.toggle('area-fissata', !!areaName);
  const d = cartellino.getContainer();
  d.hidden = !areaName;
  d.firstElementChild.textContent = areaName ? adn(areaName) : '';
  if (snaiLayer) snaiLayer.resetStyle();
  disegnaNomi();
}
// Clic fuori dall'area o sulla x: si torna a scorrere le aree, senza spostare la mappa.
function deselezionaArea() {
  _navStack = _navStack.filter(c => c.level === 'region');
  mostraContesto();
}
map.on('click', () => { if (_areaSel) deselezionaArea(); });

// Il clic che apre l'area non deve toccare anche il comune che finisce sotto il
// puntatore: i comuni reagiscono dopo un movimento reale del mouse.
let _puntatore = null, _fermo = null, _apertaAlle = 0;
map.getContainer().addEventListener('mousemove', e => {
  _puntatore = {x:e.clientX, y:e.clientY};
  if (_fermo && Math.hypot(e.clientX - _fermo.x, e.clientY - _fermo.y) > 4) _fermo = null;
}, true);

function areaTooltipHTML(area, status) {
  const m = AREA_META[area] || {};
  return `<div class="ct-name">${adn(area)}</div>
    <div class="ct-row"><span>Stato</span><span>${statusBadge(status)}</span></div>
    <div class="ct-row"><span>Comuni</span><span>${m.n!=null?m.n:'&mdash;'}</span></div>
    <div class="ct-row"><span>Pop. 2020</span><span>${m.pop?m.pop.toLocaleString('it'):'&mdash;'}</span></div>`;
}

// ── SLL LAYER ─────────────────────────────────────────────────────────────────
function fmt(n, dec=0) {
  if (n==null || n===0) return '—';
  return Number(n).toLocaleString('it', {maximumFractionDigits:dec});
}

const sllVar = cod => '--sll-' + ('ABC'.includes(cod||'-') ? cod.toLowerCase() : 'd');
const SLL_CLASS_LABELS = {
  A:'Made in Italy',
  B:'Manifatturiero pesante',
  C:'Non manifatturiero',
  D:'Non specializzato'
};

function sllClassColor(cod) { return C(sllVar(cod)); }

function buildSLLLayer() {
  if (sllLayer) { map.removeLayer(sllLayer); sllLayer=null; }
  if (!_showSLL) return;
  const _sllClasse = document.getElementById('filtroSLLClasse').value;
  const features = _sllClasse
    ? SLL_GEO.features.filter(f => f.properties.cod_classe === _sllClasse)
    : SLL_GEO.features;
  sllLayer = L.geoJSON({type:'FeatureCollection', features}, {
    style: f => {
      const c = sllClassColor(f.properties.cod_classe);
      return {fillColor:c, fillOpacity:0.2, color:c, weight:1.3, dashArray:'4,4', opacity:0.9, className:'sfondo'};
    },
    onEachFeature(f, layer) {
      const p = f.properties;
      const classLabel = p.cod_classe ? `${p.cod_classe} — ${SLL_CLASS_LABELS[p.cod_classe]||''}` : '—';
      layer.bindTooltip(
        `<div class="ct-name">${p.nome_sll}</div>
         <div class="ct-row"><span>Regione</span><span>${p.regione}</span></div>
         <div class="ct-row"><span>Capoluogo</span><span>${p.capoluogo||'—'}</span></div>
         <div class="ct-row"><span>Specializ.</span><span>${classLabel}</span></div>
         <div class="ct-row"><span>Pop. 2021</span><span>${fmt(p.pop_2021)} ab.</span></div>
         <div class="ct-row"><span>Addetti</span><span>${fmt(p.addetti)}</span></div>
         <div class="ct-row"><span>VA/addetto</span><span>${fmt(p.va_per_addetto,1)} k€</span></div>`,
        {sticky:true, opacity:1, className:'comune-tooltip'}
      );
      layer.on('click', () => showSLLDetail(p));
      layer.on('mouseover', e => {
        const c = sllClassColor(e.target.feature.properties.cod_classe);
        e.target.setStyle({fillOpacity:0.35, weight:2, dashArray:null, opacity:1, color:c});
        e.target.bringToFront();
      });
      layer.on('mouseout', e => { sllLayer.resetStyle(e.target); });
    }
  }).addTo(map);
  if (_showSNAI && snaiLayer) snaiLayer.bringToFront();
  if (comuniLayer) comuniLayer.bringToFront();
  updateSLLLegendCount();
}

// Unica fonte dei filtri attivi: mappa, elenco, tema e navigazione usano questa.
function leggiFiltri() {
  const v = id => document.getElementById(id).value;
  return {reg:v('filtroRegione'), fin:v('filtroFin'), q:v('searchArea').toLowerCase().trim(), qc:v('searchComune').toLowerCase().trim()};
}
function areeFiltrate() {
  const {reg, fin, q, qc} = leggiFiltri();
  return AREE.filter(a =>
    (!reg || normalizeReg(a.regione) === normalizeReg(reg)) &&
    (!fin || a.status === fin) &&
    (!q   || a.area.toLowerCase().includes(q) || adn(a.area).toLowerCase().includes(q)) &&
    (!qc  || (COMUNI_BY_AREA[a.area]||[]).some(c => c.n.toLowerCase().includes(qc))));
}

function setLayerBtn(id, on) {
  const b = document.getElementById(id);
  b.classList.toggle('active', on); b.setAttribute('aria-pressed', on);
}

function toggleLayerSNAI() {
  _showSNAI = !_showSNAI;
  setLayerBtn('btnLayerSNAI', _showSNAI);
  if (_showSNAI) {
    buildPolygons(areeFiltrate());
    if (_navStack.some(c => c.level === 'area')) mostraContesto();
  } else {
    if (snaiLayer) { map.removeLayer(snaiLayer); snaiLayer=null; }
    clearComuniLayer();
  }
  aggiornaLegenda();
}

// Senza un'area o una regione aperta, il pannello mostra la legenda dei layer attivi.
function aggiornaLegenda() {
  const dettaglioSLL = document.querySelector('#rightPanel .sll-title');
  if (dettaglioSLL && _showSLL) return;
  if (_navStack.length) { if (dettaglioSLL) mostraContesto(); return; }
  if (_showSLL && !_showSNAI) showLegendSLL(); else showLegend();
}

function toggleLayerSLL() {
  _showSLL = !_showSLL;
  setLayerBtn('btnLayerSLL', _showSLL);
  document.getElementById('sllFilterGroup').style.display = _showSLL ? 'flex' : 'none';
  buildSLLLayer();
  aggiornaLegenda();
}

function showSLLDetail(p) {
  const invest = p.valore_aggiunto ? `${fmt(Math.round(p.valore_aggiunto/1000))} M€` : '—';
  const vaAdd  = p.va_per_addetto  ? `${fmt(p.va_per_addetto,1)} k€`  : '—';
  const retDip = p.retrib_per_dip  ? `${fmt(p.retrib_per_dip,1)} k€`  : '—';
  const specHtml = p.cod_classe ? `
    <div class="econ-title">Specializzazione produttiva, ISTAT 2021</div>
    <div class="spec"><span class="sw" style="--c:var(${sllVar(p.cod_classe)})"></span>
      <div><strong>Classe ${p.cod_classe}, ${SLL_CLASS_LABELS[p.cod_classe]||''}</strong><small>${p.cod_gruppo||''} ${p.den_gruppo||''}</small></div>
    </div>` : '';
  document.getElementById('rightPanel').innerHTML = `
    <div class="rp-header"><h3>SLL 2021</h3></div>
    <div class="sll-title">${p.nome_sll}</div>
    <div class="sll-region">${p.regione} &middot; ${p.ripartizione||''} &middot; Capoluogo: <strong>${p.capoluogo||'—'}</strong></div>
    <div class="s-kpi-row">
      <div class="s-kpi"><span class="val">${fmt(p.pop_2021)}</span><span class="lbl">Pop. 2021</span></div>
      <div class="s-kpi"><span class="val">${fmt(p.n_comuni)}</span><span class="lbl">Comuni</span></div>
    </div>
    <div class="s-kpi-row">
      <div class="s-kpi"><span class="val">${fmt(p.sup_kmq,0)} km²</span><span class="lbl">Superficie</span></div>
      <div class="s-kpi"><span class="val">${fmt(p.unita_locali)}</span><span class="lbl">Unità loc.</span></div>
    </div>
    ${specHtml}
    <div class="econ-section">
      <div class="econ-title">Risultati economici 2023, fonte ISTAT</div>
      <div class="econ-row lead"><span class="ek">Valore aggiunto per addetto</span><span class="ev">${vaAdd}</span></div>
      <div class="econ-row"><span class="ek">Addetti</span><span class="ev">${fmt(p.addetti)}</span></div>
      <div class="econ-row"><span class="ek">Dipendenti</span><span class="ev">${fmt(p.dipendenti)}</span></div>
      <div class="econ-row"><span class="ek">Valore Aggiunto</span><span class="ev">${invest}</span></div>
      <div class="econ-row"><span class="ek">Retrib./dip.</span><span class="ev">${retDip}</span></div>
    </div>
    ${accGrid(ACC_DATA.sll[p.cod_sll], sllAccNote(p))}`;
}

// Nota di copertura per il pannello SLL: i valori sono la media dei soli comuni
// SNAI dell'SLL, pesata per superficie comunale.
function sllAccNote(p) {
  const m = ACC_DATA.sll_meta && ACC_DATA.sll_meta[p.cod_sll];
  if (!m) return '';
  const q = (m.quota_superficie_sll_coperta != null)
    ? ` (${Math.round(Math.min(m.quota_superficie_sll_coperta, 1) * 100)}% della superficie)` : '';
  return `Valore calcolato sui soli ${m.n_comuni_snai_usati} comuni SNAI dell'SLL su ${m.n_comuni_sll}${q}, non sull'intero sistema locale.`;
}

function sllVisibleCount() {
  const cl = document.getElementById('filtroSLLClasse').value;
  return cl ? SLL_GEO.features.filter(f => f.properties.cod_classe === cl).length
            : SLL_GEO.features.length;
}

function showLegendSLL() {
  const n = sllVisibleCount();
  const cl = document.getElementById('filtroSLLClasse').value;
  const classRows = Object.entries(SLL_CLASS_LABELS).map(([k,v]) => {
    const cnt = SLL_GEO.features.filter(f => f.properties.cod_classe === k).length;
    const dimmed = cl && cl !== k ? ' dim' : '';
    return `<div class="legend-item${dimmed}"><span class="sw" style="--c:var(${sllVar(k)})"></span><span><strong>${k}</strong> ${v} <span class="cnt">(${cnt})</span></span></div>`;
  }).join('');
  document.getElementById('rightPanel').innerHTML = `
    <div class="rp-header"><h3>Sistemi Locali del Lavoro</h3></div>
    <div class="stats-title" id="sllLegendCount">${n} SLL${cl ? ', classe '+cl : ''}</div>
    <div class="legend">
      ${classRows}
    </div>
    <div class="note">
      Specializzazione produttiva prevalente per SLL secondo la tassonomia ISTAT 2021 (4 classi, 17 gruppi). I SLL sono aggregazioni di comuni definite sulla base dei flussi pendolari casa-lavoro (Censimento 2021).<br><br>
      Clicca su un SLL per i dettagli.<br><br>
      Fonti: ISTAT — <em>Specializzazione produttiva prevalente dei SLL</em>, feb. 2026; <em>Risultati economici delle imprese</em>, Tavola 42, anno 2023.
    </div>`;
}

function updateSLLLegendCount() {
  const el = document.getElementById('sllLegendCount');
  if (!el) return;
  const n = sllVisibleCount();
  const cl = document.getElementById('filtroSLLClasse').value;
  el.textContent = `${n} SLL${cl ? ', classe '+cl : ''}`;
  // aggiorna opacità righe
  el.parentElement.querySelectorAll('.legend-item').forEach((row, i) => {
    const k = Object.keys(SLL_CLASS_LABELS)[i];
    row.classList.toggle('dim', !!cl && cl !== k);
  });
}

function buildPolygons(aree) {
  if (snaiLayer) { map.removeLayer(snaiLayer); snaiLayer=null; }
  if (!_showSNAI) return;
  const areaSet = new Set(aree.map(a=>a.area));
  const filtered = {type:'FeatureCollection', features: SNAI_GEO.features.filter(f=>areaSet.has(f.properties.area))};
  const edge = C('--map-edge'), hov = C('--map-hover'), col = {};
  ['SI','CONF','NO','1420'].forEach(k => { col[k] = C(statusVar(k)); });
  snaiLayer = L.geoJSON(filtered, {
    style: f => {
      const st = f.properties.status, c = col[st] || col['1420'];
      const spenta = _areaSel && f.properties.area !== _areaSel;
      if (_copertura) return {fillColor:c, fillOpacity:0, color:c, weight:2.2, dashArray:st === '1420' ? '4,3' : null, opacity:spenta ? 0.5 : 1};
      return st === '1420'
        ? {fillColor:c, fillOpacity:spenta ? 0.2 : 0.45, color:c, weight:1.6, dashArray:'4,3', opacity:1}
        : {fillColor:c, fillOpacity:spenta ? 0.4 : 0.9, color:edge, weight:0.9, dashArray:null, opacity:1};
    },
    onEachFeature(f, layer) {
      const {area, status} = f.properties;
      layer.on('click', e => { L.DomEvent.stopPropagation(e); if (area !== _areaSel) showArea(area); });
      layer.on('dblclick', L.DomEvent.stopPropagation);
      layer.on('mouseover', e => {
        if (_areaSel) return;
        e.target.setStyle({fillOpacity:_copertura ? 0.25 : 1,weight:_copertura ? 3.2 : 2,color:hov}); e.target.bringToFront();
      });
      layer.on('mouseover mousemove', e => { if (!_areaSel) mostraEtichetta(areaTooltipHTML(area, status), e); });
      layer.on('mouseout', e => { nascondiEtichetta(); if (snaiLayer) snaiLayer.resetStyle(e.target); });
    }
  }).addTo(map);
}
buildPolygons(AREE);

// ── PANNELLO DESTRO ───────────────────────────────────────────────────────────
// Stato navigazione: stack di contesti {level, reg, fin, q, area}
let _navStack = [];

function clearComuniLayer() {
  if (comuniLayer) { map.removeLayer(comuniLayer); comuniLayer = null; }
  _comuneSel = null;
  nascondiEtichetta();
  segnaArea(null);
}

function showLegend() {
  _navStack = [];
  clearComuniLayer();
  document.getElementById('rightPanel').innerHTML = `
    <div class="stats-title">Italia</div>
    <p class="sub-line">Clicca su un'area per fissarla e scorrere i suoi comuni. Clicca su una regione per filtrare e zoomare.</p>
    <div class="s-section-title">Legenda</div>
    <div class="legend">
      <div class="legend-item">${statusSwatch('SI')}<span>Finanziate 21-27 <span class="cnt">(43 aree, KPI_SI_N comuni)</span></span></div>
      <div class="legend-item">${statusSwatch('CONF')}<span>Confermate 14-20 <span class="cnt">(67 aree, KPI_CONF_N comuni)</span></span></div>
      <div class="legend-item">${statusSwatch('NO')}<span>Non finanziate 21-27 <span class="cnt">(13 aree, KPI_NO_N comuni)</span></span></div>
      <div class="legend-item">${statusSwatch('1420')}<span>Solo ciclo 14-20, non confermate <span class="cnt">(5 aree, KPI_1420_N comuni)</span></span></div>
      ${_showSLL ? `<div class="s-section-title">Sistemi Locali del Lavoro 2021 (515)</div>` + Object.entries(SLL_CLASS_LABELS).map(([k,v]) => `<div class="legend-item"><span class="sw" style="--c:var(${sllVar(k)})"></span><span><strong>${k}</strong> ${v}</span></div>`).join('') : ''}
      <p class="note">Perimetri esatti da confini comunali ISTAT.<br>Fonti: DPCoe, ISTAT Mappa AI 2020, confini comunali openpolis/geojson-italy.</p>
    </div>`;
}

function showRegion(aree, reg, fin, q) {
  clearComuniLayer();
  _navStack = [{level:'region', aree, reg, fin, q}];
  const totalComuni = aree.reduce((s,a)=>(s+(a.n||0)),0);
  const totalPop    = aree.reduce((s,a)=>(s+(a.pop||0)),0);
  const title = reg ? reg : fin==='SI'?'Finanziate 21-27':fin==='CONF'?'Confermate 14-20':fin==='NO'?'Non finanziate 21-27':fin==='1420'?'Solo ciclo 14-20':`"${q}"`;
  const section = reg ? 'Regione' : fin ? 'Status' : 'Ricerca';
  const popStr = totalPop>0 ? `<div class="s-kpi"><span class="val">${(totalPop/1000).toFixed(0)}k</span><span class="lbl">Pop. 2020</span></div>` : '';
  const regStr = !reg ? `<div class="s-kpi"><span class="val">${new Set(aree.map(a=>a.regione)).size}</span><span class="lbl">Regioni</span></div>` : '';
  const extraRow = (popStr||regStr) ? `<div class="s-kpi-row">${popStr}${regStr}</div>` : '';
  const itemsHtml = aree.map(a=>`<button type="button" class="list-item" onclick="showArea('${a.area.replace(/'/g,"\\'")}')">
    <span class="i-name">${statusSwatch(a.status)}${adn(a.area)}</span>
    <span class="i-meta">${[a.n!=null?a.n+' comuni':null, a.pop?(a.pop/1000).toFixed(0)+'k ab.':null].filter(x=>x).join(' · ')}</span>
  </button>`).join('');
  document.getElementById('rightPanel').innerHTML = `
    <div class="rp-header"><h3>${section}</h3></div>
    <div class="stats-title">${title}</div>
    <div class="s-kpi-row">
      <div class="s-kpi"><span class="val">${aree.length}</span><span class="lbl">Aree</span></div>
      <div class="s-kpi"><span class="val">${totalComuni>0?totalComuni.toLocaleString('it'):'—'}</span><span class="lbl">Comuni</span></div>
    </div>
    ${extraRow}
    <div class="s-section-title">Aree</div>
    <div class="item-list">${itemsHtml || '<p class="note">Nessuna area corrisponde ai filtri. Modifica la ricerca o usa Azzera.</p>'}</div>`;
}

function comuneTooltipHTML(c, areaName) {
  const inv = AREA_INV[areaName];
  const rows = [
    c.pop != null ? ['Popolazione', c.pop.toLocaleString('it') + ' ab.'] : null,
    c.km2 != null ? ['Superficie', c.km2.toLocaleString('it') + ' km²'] : null,
    c.min != null ? ['Polo più vicino', c.min + ' min'] : null,
    inv   != null ? ['Investimento area', '€' + (inv/1000000).toLocaleString('it', {maximumFractionDigits:1}) + ' M'] : null,
  ].filter(Boolean);
  return `<div class="ct-name">${c.n}</div>` +
    rows.map(([k,v]) => `<div class="ct-row"><span>${k}</span><span>${v}</span></div>`).join('');
}

const SEV_LABELS = {critico:'Critico', limitato:'Limitato', ok:'OK', nd:'N.D.'};

function accSev(k, v) {
  if (!ACC_DATA || !ACC_DATA.soglie || !ACC_DATA.soglie[k]) return 'nd';
  if (v === null || v === undefined) return 'nd';
  const t = ACC_DATA.soglie[k];
  if (v < t.p33) return 'critico';
  if (v < t.p67) return 'limitato';
  return 'ok';
}

function accGrid(vals, extraNote) {
  if (!vals || !ACC_DATA || !ACC_DATA.indicatori) return '';
  const inds = ACC_DATA.indicatori;
  const rows = Object.keys(inds).map(k => {
    const v = vals[k];
    const sev = accSev(k, v);
    const valStr = (v !== undefined && v !== null) ? v.toFixed(1).replace('.', ',') : '—';
    return `<tr><th scope="row">${inds[k].label}</th><td class="v">${valStr}</td><td class="s ${sev}"><span><i class="acc-dot ${sev}"></i>${SEV_LABELS[sev]}</span></td></tr>`;
  }).join('');
  return `<div class="acc-section">
    <div class="econ-title">Accessibilità ai servizi, 30 min in auto</div>
    <table class="acc-table"><tbody>${rows}</tbody></table>
    <div class="note">Media strutture raggiungibili per cella H3 r8 (~0.7 km&sup2;), isocrone 30 min trasporto privato con traffico. Fonte: MCP hex-intelligence (OvertureMaps + strutture sanitarie), snapshot 2021.${extraNote ? ' ' + extraNote : ''}</div>
  </div>`;
}

function accDots(procom) {
  if (!procom || !ACC_DATA || !ACC_DATA.comuni) return '';
  const vals = ACC_DATA.comuni[procom];
  if (!vals) return '';
  const inds = ACC_DATA.indicatori;
  const dots = Object.keys(inds).map(k => {
    const v = vals[k];
    const sev = accSev(k, v);
    const tip = inds[k].label + ': ' + (v != null ? v.toFixed(1).replace('.', ',') + ', ' + SEV_LABELS[sev] : 'N.D.');
    return `<i class="acc-dot ${sev}" title="${tip}"></i>`;
  }).join('');
  return `<span class="acc-dots">${dots}</span>`;
}

function comuneStyle(f) {
  const cf = CAPOFILA_COMUNE[f.properties.area], isCf = cf && f.properties.comune === cf;
  const st = isCf
    ? { fillOpacity:0.75, fillColor:C('--cf'), color:C('--map-comune'), weight:2, opacity:1, dashArray:null }
    : { fillOpacity:0.02, fillColor:C('--map-edge'), color:C('--map-comune'), weight:0.9, dashArray:'3,4', opacity:0.75 };
  if (f.properties.procom === _comuneSel) Object.assign(st, {weight:3.5, opacity:1, dashArray:null, fillOpacity:isCf ? 0.95 : 0.6});
  return st;
}
function segnaComune(pc) {
  _comuneSel = pc;
  disegnaNomi();
  if (!comuniLayer) return;
  comuniLayer.setStyle(comuneStyle);
  comuniLayer.eachLayer(l => { if (l.feature.properties.procom === pc) l.bringToFront(); });
}

// Disegna i comuni dell'area sulla mappa e la fissa. Se e' gia' aperta non tocca la vista.
function fissaArea(areaName) {
  _vistaIniziale = false;
  if (_areaSel === areaName && comuniLayer) { segnaComune(null); comuniLayer.bringToFront(); return; }
  clearComuniLayer();
  const areaFeatures = COMUNI_GEO.features.filter(f => f.properties.area === areaName);
  const cfComune = CAPOFILA_COMUNE[areaName];
  const comuni = COMUNI_BY_AREA[areaName] || [];
  const comuniMap = {};
  comuni.forEach(c => { comuniMap[c.pc] = c; });

  if (areaFeatures.length > 0) {
    comuniLayer = L.geoJSON({type:'FeatureCollection', features: areaFeatures}, {
      style: comuneStyle,
      onEachFeature(f, layer) {
        const c = comuniMap[f.properties.procom] || {n: f.properties.comune};
        const isCf = cfComune && f.properties.comune === cfComune;
        const html = comuneTooltipHTML(c, areaName);
        let sopra = false;
        layer.on('mouseover mousemove', e => {
          if (_fermo) return;
          mostraEtichetta(html, e);
          if (sopra) return;
          sopra = true;
          e.target.setStyle({fillOpacity:isCf ? 0.95 : 0.4, weight:3, opacity:1, dashArray:null});
          e.target.bringToFront();
        });
        layer.on('mouseout', e => { sopra = false; nascondiEtichetta(); if (comuniLayer) comuniLayer.resetStyle(e.target); });
        layer.on('dblclick', L.DomEvent.stopPropagation);
        layer.on('click', e => {
          L.DomEvent.stopPropagation(e);
          // il secondo colpo di un doppio clic sull'area non sceglie un comune
          if (Date.now() - _apertaAlle < 450) return;
          nascondiEtichetta();
          if (c.pc !== _comuneSel) showComuneDetail(c.pc);
        });
      }
    }).addTo(map);
    _fermo = _puntatore;
    _apertaAlle = Date.now();
    segnaArea(areaName);
    map.fitBounds(comuniLayer.getBounds(), {padding:map.getSize().y >= 420 ? [40,46] : [15,15]});
  }
}

function showArea(areaName) {
  fissaArea(areaName);
  const cfComune = CAPOFILA_COMUNE[areaName];
  const comuni = COMUNI_BY_AREA[areaName] || [];

  const m = AREA_META[areaName] || {};
  const totalPop = comuni.reduce((s,c)=>(s+(c.pop||0)),0);
  const dist = m.snai_dist;
  const cf = CAPOFILA[areaName];
  const backBtn = `<button type="button" class="btn-back" onclick="goBack()">${icon('back')}Indietro</button>`;
  const cfHtml = cf
    ? `<div class="capofila-row">Capofila: <span class="capofila-val">${cf}</span></div>`
    : '';
  let snaiHtml = '';
  if (dist) {
    const items = ['F','E','D','C'].filter(k=>dist[k]>0)
      .map(k=>`<div class="legend-item"><span class="sw" style="--c:var(${snaiVar(k)})"></span><span>${snaiName(k)}: <strong>${dist[k]}</strong></span></div>`)
      .join('');
    snaiHtml = `<div class="s-section-title">Classificazione AI 2020</div><div class="legend">${items}</div>`;
  }
  const sortedComuni = cfComune
    ? [...comuni].sort((a,b) => a.n===cfComune ? -1 : b.n===cfComune ? 1 : 0)
    : comuni;
  const comuniHtml = sortedComuni.length > 0
    ? sortedComuni.map(c => {
        const isCf = cfComune && c.n === cfComune;
        return `<button type="button" class="comune-item" onclick="showComuneDetail('${c.pc}')">
        <span class="c-name"><span>${c.n}${c.p?` <span class="prov">(${c.p})</span>`:''}</span>${isCf?'<span class="capofila-badge">Capofila</span>':''}</span>
        <span class="c-meta">${[c.pop?c.pop.toLocaleString('it')+' ab.':null, c.s?snaiName(c.s):null].filter(x=>x).join(' · ')}</span>
        ${accDots(c.pc)}
      </button>`;
      }).join('')
    : `<div class="note">Dati comuni non disponibili per questa area.</div>`;
  _navStack = [..._navStack.filter(c => c.level === 'region'), {level:'area', areaName}];
  document.getElementById('rightPanel').innerHTML = `
    <div class="rp-header">${backBtn}<h3>Area</h3></div>
    <div class="stats-title">${adn(areaName)}</div>
    <div class="status-line">${statusBadge(m.status||'')}</div>
    <div class="sub-line">${m.regione||''}</div>
    <div class="s-kpi-row">
      <div class="s-kpi"><span class="val">${comuni.length>0?comuni.length:(m.n||'—')}</span><span class="lbl">Comuni</span></div>
      <div class="s-kpi"><span class="val">${totalPop>0?(totalPop/1000).toFixed(0)+'k':m.pop?(m.pop/1000).toFixed(0)+'k':'—'}</span><span class="lbl">Pop. 2020</span></div>
    </div>
    ${cfHtml}${snaiHtml}
    <div class="s-section-title">Comuni (${comuni.length>0?comuni.length:(m.n||'?')})</div>
    ${comuni.some(c=>ACC_DATA.comuni&&ACC_DATA.comuni[c.pc])?`<div class="acc-key"><span>Accessibilità 30 min:</span><span><i class="acc-dot critico"></i>critico</span><span><i class="acc-dot limitato"></i>limitato</span><span><i class="acc-dot"></i>ok</span></div>`:''}
    <div class="item-list">${comuniHtml}</div>`;
}

function showComuneDetail(pc) {
  let c = null, areaName = null;
  for (const [a, arr] of Object.entries(COMUNI_BY_AREA)) {
    const found = arr.find(x => x.pc === pc);
    if (found) { c = found; areaName = a; break; }
  }
  if (!c) return;
  if (_areaSel !== areaName) fissaArea(areaName);
  segnaComune(pc);
  _navStack = [..._navStack.filter(c => c.level === 'region'), {level:'area', areaName}, {level:'comune', pc, areaName}];
  const backBtn = `<button type="button" class="btn-back" onclick="goBack()">${icon('back')}Indietro</button>`;
  const snaiClass = c.s ? `${c.s}, ${snaiName(c.s)}` : '&mdash;';
  const accSection = accGrid(ACC_DATA.comuni && ACC_DATA.comuni[pc]);
  document.getElementById('rightPanel').innerHTML = `
    <div class="rp-header">${backBtn}<h3>Comune</h3></div>
    <div class="stats-title">${c.n}</div>
    <div class="sub-line">
      Area: <button type="button" class="link" onclick="goBack()">${adn(areaName)}</button>${c.p ? ` &middot; Prov.&nbsp;${c.p}` : ''}
    </div>
    <div class="s-kpi-row">
      <div class="s-kpi"><span class="val">${c.pop ? c.pop.toLocaleString('it') : '&mdash;'}</span><span class="lbl">Pop. 2020</span></div>
      <div class="s-kpi"><span class="val">${c.km2 != null ? c.km2.toLocaleString('it') + ' km&sup2;' : '&mdash;'}</span><span class="lbl">Superficie</span></div>
    </div>
    <div class="s-kpi-row">
      <div class="s-kpi"><span class="val">${c.min != null ? c.min + ' min' : '&mdash;'}</span><span class="lbl">Polo pi&ugrave; vicino</span></div>
      <div class="s-kpi"><span class="val txt">${snaiClass}</span><span class="lbl">Classe ISTAT AI</span></div>
    </div>
    ${accSection || '<div class="note">Dati accessibilit&agrave; non disponibili per questo comune.</div>'}`;
}

function goBack() {
  _navStack.pop();
  mostraContesto();
}

// Ridisegna il livello in cima alla navigazione (o la vista filtrata, o la legenda).
function mostraContesto() {
  const ctx = _navStack.pop();
  if (!ctx) {
    const {reg, fin, q, qc} = leggiFiltri();
    if (reg || fin || q || qc) showRegion(areeFiltrate(), reg, fin, q||qc); else showLegend();
  } else if (ctx.level === 'comune') showComuneDetail(ctx.pc);
  else if (ctx.level === 'area') showArea(ctx.areaName);
  else showRegion(ctx.aree, ctx.reg, ctx.fin, ctx.q);
}

showLegend();

// A ogni nuovo contenuto il pannello riparte dall'alto (su mobile torna in vista).
new MutationObserver(() => {
  const p = document.getElementById('rightPanel');
  p.scrollTop = 0;
  // Se il pulsante premuto non esiste piu', il focus resta nel pannello.
  if (document.activeElement === document.body) (p.querySelector('.btn-back') || p).focus({preventScroll:true});
  if (innerWidth <= 760 && p.getBoundingClientRect().top < 0) p.scrollIntoView();
}).observe(document.getElementById('rightPanel'), {childList:true});

// ── GRAFICI ───────────────────────────────────────────────────────────────────
const regioniConti={};
AREE.forEach(a=>{regioniConti[a.regione]=(regioniConti[a.regione]||0)+1;});
const regSorted=Object.entries(regioniConti).sort((a,b)=>b[1]-a[1]);
Chart.defaults.font.family="'Titillium Web','Segoe UI',sans-serif";
Chart.defaults.font.size=12;
Chart.defaults.animation=false;
const STATI=['SI','CONF','NO','1420'];
const chartRegioni=new Chart(document.getElementById('chartRegioni'),{type:'bar',data:{
  labels:regSorted.map(([r])=>r.replace('Friuli-Venezia Giulia','Friuli-V. G.')),
  datasets:STATI.map(k=>({label:statusLabel(k),data:regSorted.map(([r])=>AREE.filter(a=>a.regione===r&&a.status===k).length),barPercentage:.8,categoryPercentage:.9}))
},options:{indexAxis:'y',responsive:true,maintainAspectRatio:false,
  interaction:{mode:'index',axis:'y',intersect:false},
  plugins:{legend:{display:false},tooltip:{filter:i=>i.raw>0}},
  scales:{x:{stacked:true,max:12,ticks:{stepSize:3},border:{display:false}},y:{stacked:true,ticks:{autoSkip:false},grid:{display:false}}}}});

const chartCicli=new Chart(document.getElementById('chartCicli'),{type:'bar',data:{
  labels:[['Finanziate','21-27'],['Confermate','14-20'],['Non','finanziate']],
  datasets:[{label:'N. Comuni',data:[KPI_SI_INT,KPI_CONF_INT,KPI_NO_INT],borderRadius:3,barPercentage:.7}]
},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},
  scales:{x:{grid:{display:false}},y:{ticks:{maxTicksLimit:5},border:{display:false}}}}});

function temaGrafici(){
  const col=STATI.map(k=>C(statusVar(k)));
  chartRegioni.data.datasets.forEach((d,i)=>{d.backgroundColor=col[i];});
  chartCicli.data.datasets[0].backgroundColor=col.slice(0,3);
  [chartRegioni,chartCicli].forEach(c=>{
    Object.values(c.options.scales).forEach(s=>{s.ticks.color=C('--ink2');s.grid.color=C('--line');});
    c.update();
  });
}
document.fonts.load("12px 'Titillium Web'").then(temaGrafici,temaGrafici);

// ── FILTRI ────────────────────────────────────────────────────────────────────
const regioni=[...new Set(AREE.map(a=>a.regione))].sort();
const sel=document.getElementById('filtroRegione');
regioni.forEach(r=>{const o=document.createElement('option');o.value=r;o.textContent=r;sel.appendChild(o);});

function syncStati(){
  const v=document.getElementById('filtroFin').value;
  const box=document.getElementById('statusKeys');
  box.classList.toggle('has-sel',!!v);
  box.querySelectorAll('.status-key').forEach(b=>b.setAttribute('aria-pressed',b.dataset.status===v));
}
document.getElementById('statusKeys').addEventListener('click',e=>{
  const b=e.target.closest('.status-key'); if(!b) return;
  const s=document.getElementById('filtroFin');
  s.value=s.value===b.dataset.status?'':b.dataset.status;
  applicaFiltri();
});

function applicaFiltri(){
  syncStati();
  const {reg, fin, q, qc} = leggiFiltri();
  const f = areeFiltrate();
  buildPolygons(f); renderTable(f); map.invalidateSize({animate:false});
  document.getElementById('tableCount').textContent=`Elenco: ${f.length} ${f.length===1?'area':'aree'}`;
  if (!reg && !fin && !q && !qc) { showLegend(); }
  else if (f.length === 1) { showArea(f[0].area); }
  else { showRegion(f, reg, fin, q||qc); }
}
function resetFiltri(){
  ['filtroRegione','filtroFin','searchArea','searchComune','filtroSLLClasse'].forEach(id=>{document.getElementById(id).value='';});
  syncStati();
  buildPolygons(AREE); buildSLLLayer(); renderTable(AREE); map.invalidateSize({animate:false}); vistaItalia(); _vistaIniziale = true;
  document.getElementById('tableCount').textContent='Elenco: tutte le 128 aree';
  showLegend();
}
['filtroRegione','filtroFin'].forEach(id=>document.getElementById(id).addEventListener('change',applicaFiltri));
document.getElementById('filtroSLLClasse').addEventListener('change', buildSLLLayer);
document.getElementById('searchArea').addEventListener('input',applicaFiltri);
document.getElementById('searchComune').addEventListener('input',applicaFiltri);

// ── TABELLA ───────────────────────────────────────────────────────────────────
function renderTable(aree){
  document.getElementById('tableBody').innerHTML=aree.map(a=>`<tr>
    <td>${a.regione}</td><td>${adn(a.area)}</td>
    <td class="num">${a.n!=null?a.n:'&mdash;'}</td>
    <td class="num">${a.pop?a.pop.toLocaleString('it'):'&mdash;'}</td>
    <td>${snaiLabel(a.snai_dist)}</td>
    <td>${statusBadge(a.status)}</td>
  </tr>`).join('');
}
renderTable(AREE);

let tableOpen=false;
function toggleTable(){tableOpen=!tableOpen;document.getElementById('tableContent').style.display=tableOpen?'block':'none';document.getElementById('tableToggle').setAttribute('aria-expanded',tableOpen);map.invalidateSize();}

// ── TEMA ──────────────────────────────────────────────────────────────────────
// Lo sfondo della mappa e' in scala di grigi: lo colora il filtro SVG del tema (CSS).
function cambiaTema(t) {
  document.documentElement.dataset.theme = t;
  try { localStorage.setItem('snai-theme', t); } catch(e) {}
  if (regionLayer) regionLayer.setStyle(regionStyle());
  buildPolygons(areeFiltrate());
  if (_showSLL)  buildSLLLayer();
  if (comuniLayer) { comuniLayer.setStyle(comuneStyle); comuniLayer.bringToFront(); }
  temaGrafici();
}
document.getElementById('selTema').value = document.documentElement.dataset.theme;
</script>
</body>
</html>"""

# ── Filtri SVG: colorano i tile grigi di Esri con mare e terra di ogni tema ─────
def filtro_mappa(tema, ink, label, sea, land):
    # luminosita' del tile grigio -> colore (nei tile chiari Esri il mare e' ~.82, la terra ~.93)
    punti = [(0, ink), (.55, label), (.815, sea), (.85, sea), (.92, land), (1, '#FFFFFF')]
    canali = ''
    for nome, i in (('R', 1), ('G', 3), ('B', 5)):
        p = [(l, int(c[i:i+2], 16) / 255) for l, c in punti]
        v = []
        for x in (n / 50 for n in range(51)):
            (l0, c0), (l1, c1) = next((a, b) for a, b in zip(p, p[1:]) if a[0] <= x <= b[0])
            v.append(f'{c0 + (c1 - c0) * (x - l0) / (l1 - l0):.3f}')
        canali += f'<feFunc{nome} type="table" tableValues="{" ".join(v)}"/>'
    grigio = '.3 .59 .11 0 0 ' * 3
    return (f'  <filter id="mappa-{tema}" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="{grigio}0 0 0 1 0"/>'
            f'<feComponentTransfer>{canali}</feComponentTransfer></filter>')

HTML = HTML.replace('FILTRI_MAPPA_PLACEHOLDER', '\n'.join([
    filtro_mappa('mediterraneo', '#0B1B4D', '#5A6EA8', '#BCD8FF', '#F9FBFF'),
    filtro_mappa('appennino',    '#08301C', '#4F7A62', '#A9E0EE', '#F5FBEA')]))

# ── Nomi dei comuni sulla mappa: [codice, nome, lat, lng, zoom minimo] ─────────
# Il punto e' il centro del territorio comunale (non il municipio). Ordine = precedenza.
from shapely.geometry import shape
from shapely.ops import polylabel
CAPOLUOGHI_REGIONE = {'Aosta', 'Torino', 'Milano', 'Trento', 'Bolzano', 'Venezia', 'Trieste', 'Genova', 'Bologna', 'Firenze', 'Perugia',
                      'Ancona', 'Roma', "L'Aquila", 'Campobasso', 'Napoli', 'Bari', 'Potenza', 'Catanzaro', 'Palermo', 'Cagliari'}
_istat = pd.read_excel(EXCEL_MAPPA, sheet_name='DATI', header=2, dtype=str).iloc[:, [0, 6, 7, 9]].dropna()
_istat.columns = ['pc', 'nome', 'capoluogo', 'pop']
_istat['pc'] = _istat['pc'].str.zfill(6)
_istat['nome'] = _istat['nome'].str.split('/').str[0].str.strip()
_per_codice = {x.pc: x for x in _istat.itertuples()}
_per_nome = {x.nome: x for x in _istat.itertuples()}
with open(R('DATA', 'comuni_italia.geojson'), encoding='utf-8') as f:
    _confini = json.load(f)['features']
_righe = []
for f in _confini:
    pc, nome = f['properties']['com_istat_code'], f['properties']['name']
    x = _per_codice.get(pc) or _per_nome.get(nome)  # comuni passati ad altra provincia: stesso nome
    nome, pop, capo = (x.nome, int(x.pop), x.capoluogo == '1') if x else (nome, 0, False)
    regione = capo and nome in CAPOLUOGHI_REGIONE
    zmin = (0 if pop >= 500000 else 7.5 if regione else 9 if capo else 10 if pop >= 50000 else
            10.5 if pop >= 20000 else 11 if pop >= 8000 else 11.5 if pop >= 3000 else 12)
    g = shape(f['geometry'])
    g = max(getattr(g, 'geoms', [g]), key=lambda p: p.area).simplify(.002)
    c = polylabel(g, .003) if g.is_valid else g.representative_point()
    _righe.append((zmin, -pop, pc, nome, round(c.y, 3), round(c.x, 3)))
NOMI = [[pc, nome, lat, lng, zmin] for zmin, _, pc, nome, lat, lng in sorted(_righe)]
print(f'Nomi sulla mappa: {len(NOMI)}')
HTML = HTML.replace('NOMI_COMUNI_PLACEHOLDER', json.dumps(NOMI, ensure_ascii=False, separators=(',', ':')))

# ── Ferrovie, scuole superiori e ospedali (script/generate_servizi.py) ───────────────────
_conteggi = {}
for segnaposto, nome in (('FERROVIE', 'ferrovie'), ('STAZIONI', 'stazioni'), ('SCUOLE', 'scuole'), ('OSPEDALI', 'ospedali')):
    with open(R('DATA', 'servizi', f'{nome}.json'), encoding='utf-8') as f:
        testo = f.read().replace('<', '\\u003c')
    HTML = HTML.replace(f'{segnaposto}_PLACEHOLDER', testo)
    if nome in ('scuole', 'ospedali'):
        _conteggi[nome] = json.loads(testo)['conteggi']
_sc, _os = _conteggi['scuole'], _conteggi['ospedali']
for k, v in (('SCUOLE_TUTTE', _sc['tutte']), ('SCUOLE_POS', _sc['posizione']),
             ('OSP_TUTTI', _os['tutti']), ('OSP_DEA', _os['dea']), ('OSP_POS', _os['posizione'])):
    HTML = HTML.replace(k, f'{v:,}'.replace(',', '.'))

# ── Librerie incorporate (Leaflet 1.9.4, Chart.js 4.4.0 in assets/vendor) ──────
for segnaposto, nome in (('LEAFLET_CSS', 'leaflet.css'), ('LEAFLET_JS', 'leaflet.js'), ('CHART_JS', 'chart.umd.min.js')):
    with open(R('assets', 'vendor', nome), encoding='utf-8') as f:
        HTML = HTML.replace(f'{segnaposto}_PLACEHOLDER', f.read())

# ── Font incorporati (Titillium Web, licenza OFL in assets/fonts) ──────────────
import base64
FONT_CSS = ''
for w in (400, 600, 700):
    with open(R('assets', 'fonts', f'titillium-web-{w}.woff2'), 'rb') as f:
        b64 = base64.b64encode(f.read()).decode()
    FONT_CSS += f"@font-face {{ font-family:'Titillium Web'; font-weight:{w}; font-display:swap; src:url(data:font/woff2;base64,{b64}) format('woff2'); }}\n  "
HTML = HTML.replace('FONT_CSS_PLACEHOLDER', FONT_CSS)

# ── Inject computed data ───────────────────────────────────────────────────────
def fmt_n(n):
    return f"{n:,}".replace(',', '.')

HTML = HTML.replace('// AREE_JS_PLACEHOLDER', AREE_JS)
HTML = HTML.replace('// COMUNI_JS_PLACEHOLDER', COMUNI_JS)
HTML = HTML.replace('// AREA_INV_JS_PLACEHOLDER', AREA_INV_JS)
HTML = HTML.replace('SNAI_GEOJSON_PLACEHOLDER', geojson_str)
HTML = HTML.replace('COMUNI_GEO_PLACEHOLDER',   comuni_geojson_str)
HTML = HTML.replace('SLL_GEOJSON_PLACEHOLDER',  sll_geojson_str)
HTML = HTML.replace('ACC_DATA_PLACEHOLDER',     acc_json_str)
HTML = HTML.replace('KPI_TOT_N',   fmt_n(tot_n))
HTML = HTML.replace('KPI_1420_N',  fmt_n(n_1420))
HTML = HTML.replace('KPI_KNOWN_N', fmt_n(known_n))
HTML = HTML.replace('KPI_SI_INT',   str(si_n))
HTML = HTML.replace('KPI_CONF_INT', str(conf_n))
HTML = HTML.replace('KPI_NO_INT',   str(no_n))
HTML = HTML.replace('KPI_SI_N',   fmt_n(si_n))
HTML = HTML.replace('KPI_CONF_N', fmt_n(conf_n))
HTML = HTML.replace('KPI_NO_N',   fmt_n(no_n))

with open(OUT_HTML, 'w', encoding='utf-8') as f:
    f.write(HTML)

size_kb = os.path.getsize(OUT_HTML) / 1024
print(f"Dashboard generata: {OUT_HTML}")
print(f"Dimensione: {size_kb:.0f} KB")
print(f"Comuni: SI={si_n}, CONF={conf_n}, NO={no_n}, solo 14-20={n_1420}, totale={tot_n}")
print(f"Aree con stats Excel: {len(area_stats)}")
missing = [a['area'] for a in AREE_BASE if a['area'] not in area_stats and a['status'] != '1420']
if missing:
    print(f"ATTENZIONE: aree senza match Excel ({len(missing)}): {missing}")
