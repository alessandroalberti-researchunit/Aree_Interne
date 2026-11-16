"""Screencast della dashboard Aree Interne (SNAI): registra con Playwright, converte con ffmpeg.
Metodo ripreso da Elezioni Intelligence/Atlante_Unificato/screencast/screencast_v5.py.
Uso: python script/screencast_aree_interne.py   (output in output/screencast/)
Richiede rete (tile mappa ArcGIS). Non modifica la dashboard."""
import pathlib, re, shutil, subprocess, time
from playwright.sync_api import sync_playwright

RADICE = pathlib.Path(__file__).resolve().parent.parent
HTML = (RADICE / "dashboard-aree-interne.html").as_uri()
OUT = RADICE / "output" / "screencast"
NOME = "v2"
DURATE = [6, 12, 16, 6, 13, 6, 9]  # durata minima di ogni scena, in secondi
TITOLI = ["Panoramica nazionale", "Dalla regione all'area", "Ricerca di un comune e accessibilità",
          "Navigazione a ritroso", "Livello Sistemi Locali del Lavoro", "Tabella delle aree",
          "Tema chiaro e note metodologiche"]

CURSORE = """
(() => {
  const avvia = () => {
    const c = document.createElement('div'); c.id = 'cursore-video';
    c.style.cssText = 'position:fixed;left:0;top:0;width:30px;height:30px;z-index:100000;pointer-events:none;' +
      'opacity:0;transform:translate(-100px,-100px);filter:drop-shadow(0 2px 3px rgba(0,0,0,.45));';
    c.innerHTML = '<svg viewBox="0 0 24 24" width="30" height="30"><path d="M3 2l7.5 19 2.6-7.9L21 10.5z" ' +
      'fill="#fff" stroke="#14181c" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    document.body.appendChild(c);
    window.__ripple = (x, y) => {
      const r = document.createElement('div');
      r.style.cssText = `position:fixed;left:${x-18}px;top:${y-18}px;width:36px;height:36px;border-radius:50%;` +
        'border:3px solid #e8590c;z-index:99998;pointer-events:none;transition:all .45s ease-out;opacity:.95;';
      document.body.appendChild(r);
      requestAnimationFrame(() => { r.style.transform = 'scale(1.9)'; r.style.opacity = '0'; });
      setTimeout(() => r.remove(), 600);
    };
    document.addEventListener('mousemove', e => {
      c.style.opacity = '1'; c.style.transform = `translate(${e.clientX}px,${e.clientY}px)`;
    }, true);
    document.addEventListener('mousedown', e => window.__ripple(e.clientX, e.clientY), true);
  };
  if (document.body) avvia(); else document.addEventListener('DOMContentLoaded', avvia);
})();
"""

def run():
    TMP = OUT / ("_tmp_" + NOME)
    shutil.rmtree(TMP, ignore_errors=True); TMP.mkdir(parents=True)
    note = []
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 1920, "height": 1080}, locale="it-IT",
                             record_video_dir=str(TMP), record_video_size={"width": 1920, "height": 1080})
        pg = ctx.new_page(); t_g = [time.time()]; sc_n = [0]
        pg.add_init_script(CURSORE)
        pg.goto(HTML); pg.wait_for_timeout(4000)   # tile di mappa
        pos = [960, 540]; pg.mouse.move(*pos)

        def att(ms):
            pg.wait_for_timeout(int(ms))
            if ms >= 800:  # attende i tile della mappa, per evitare rettangoli grigi nel video
                try: pg.wait_for_function("document.querySelectorAll('.leaflet-tile-loading').length===0", timeout=5000)
                except Exception: pass
        def chiudi_popup():
            pg.evaluate("map.closePopup()")  # il pulsante di chiusura può stare sotto l'intestazione
            att(200)
        def azzera(pausa=1200):
            chiudi_popup(); clic(pg.locator(".btn-reset"), pausa)
        def nota(t): note.append((sc_n[0], time.time() - t_g[0], t))
        def vai(loc, passi=16):
            b = loc.bounding_box(); x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
            x0, y0 = pos
            for i in range(1, passi + 1):
                k = i / passi; k = k * k * (3 - 2 * k)
                pg.mouse.move(x0 + (x - x0) * k, y0 + (y - y0) * k); pg.wait_for_timeout(20)
            pos[0], pos[1] = x, y; pg.wait_for_timeout(120)
        def clic(loc, pausa=500):
            vai(loc); loc.click(); att(pausa)
        def scegli(sel_id, valore, pausa=900):
            vai(pg.locator("#" + sel_id)); pg.evaluate("window.__ripple(%d,%d)" % tuple(pos))
            pg.select_option("#" + sel_id, valore); att(pausa)
        def scrivi(sel_id, testo, pausa=900):
            clic(pg.locator("#" + sel_id), 200); pg.keyboard.type(testo, delay=70); att(pausa)
        def scena(n, f):
            sc_n[0] = n + 1
            t0 = time.time(); f(); resto = DURATE[n] - (time.time() - t0)
            if resto > 0: pg.wait_for_timeout(int(resto * 1000))
            print(f"scena {n+1}: {time.time() - t0:.2f} s (minimo {DURATE[n]})")

        def s1():
            nota("La dashboard si apre sull'Italia: i perimetri delle aree SNAI colorati per stato di finanziamento, "
                 "gli indicatori di sintesi in alto e i grafici nella colonna a sinistra.")
            vai(pg.locator(".kpi").first, 20); att(500)
            vai(pg.locator("#chartRegioni")); att(800)
            vai(pg.locator("#chartCicli")); att(800)
        def s2():
            nota("Il filtro Regione porta l'analisi sull'Emilia-Romagna: la mappa si restringe e il pannello a destra "
                 "elenca le aree della regione.")
            scegli("filtroRegione", "Emilia-Romagna", 2200)
            nota("Il filtro Status isola le aree finanziate nel ciclo 2021 2027.")
            scegli("filtroFin", "SI", 2000)
            nota("Un clic su un'area nel pannello apre i suoi comuni sulla mappa.")
            clic(pg.locator("#rightPanel .list-item.clickable").first, 2500)
        def s3():
            nota("Il comando Azzera riporta la vista all'Italia. La ricerca per comune trova l'area a cui appartiene: "
                 "qui Fanano.")
            azzera(1500)
            scrivi("searchComune", "Fanano", 2200)
            nota("Il comune si apre nel pannello di destra con popolazione, superficie, distanza dal polo più vicino, "
                 "classe ISTAT e indicatori di accessibilità ai servizi.")
            clic(pg.locator("#rightPanel .comune-item").filter(has_text=re.compile("Fanano")).first, 4000)
        def s4():
            nota("La freccia in alto a sinistra del pannello riporta all'area.")
            clic(pg.locator("#rightPanel .btn-back").first, 2500)
        def s5():
            nota("Il livello SLL 2021 aggiunge i Sistemi Locali del Lavoro, con filtro per classe di specializzazione "
                 "produttiva e legenda.")
            azzera(1500)
            clic(pg.locator("#btnLayerSLL"), 2500)
            scegli("filtroSLLClasse", "A", 2200)
            scegli("filtroSLLClasse", "B", 2000)
            clic(pg.locator("#btnLayerSLL"), 800)
        def s6():
            nota("La tabella in basso elenca tutte le aree con regione, comuni, popolazione, classificazione e stato.")
            clic(pg.locator(".table-toggle"), 3500)
            clic(pg.locator(".table-toggle"), 600)
        def s7():
            nota("Il tema chiaro, poi le note metodologiche con fonti, elaborazioni e limiti dei dati.")
            clic(pg.locator("#btnTheme"), 2500)
            clic(pg.locator("#btnTheme"), 1000)
            clic(pg.locator(".btn-info"), 3000)
            clic(pg.locator(".modal-close"), 600)

        t_ini = time.time(); t_g[0] = t_ini
        for n, f in enumerate([s1, s2, s3, s4, s5, s6, s7]): scena(n, f)
        durata = time.time() - t_ini
        pg.wait_for_timeout(300)
        vid = pg.video.path(); ctx.close(); br.close()
    tot = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                         "-of", "default=nw=1:nk=1", vid], text=True))
    ss = max(0.0, tot - durata - 0.3)
    print(f"video grezzo {tot:.2f} s, offset iniziale {ss:.2f} s, durata scene {durata:.2f} s")
    mp4, gif = OUT / f"aree_interne_{NOME}.mp4", OUT / f"aree_interne_{NOME}.gif"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ss:.2f}", "-t", f"{durata + 0.2:.2f}",
                    "-i", vid, "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-r", "30", "-movflags", "+faststart", str(mp4)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), "-vf",
                    "fps=8,scale=720:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];"
                    "[b][p]paletteuse=dither=bayer:bayer_scale=4", str(gif)], check=True)
    shutil.rmtree(TMP, ignore_errors=True)
    righe = [f"Didascalie dello screencast della dashboard Aree Interne, versione {NOME}.",
             "I tempi sono indicativi (circa un secondo di scarto) e contati dall'inizio del video.", ""]
    ultima = 0
    for sc, t, testo in note:
        if sc != ultima:
            righe += ["", f"SCENA {sc}, {TITOLI[sc - 1]}", ""]; ultima = sc
        righe.append(f"[{int(t // 60)}:{int(t % 60):02d}] {testo}")
    (OUT / f"didascalie_{NOME}.txt").write_text("\n".join(righe) + "\n", encoding="utf-8")
    print(mp4, mp4.stat().st_size // 1024, "KB;", gif, gif.stat().st_size // 1024, "KB")

if __name__ == "__main__":
    run()
