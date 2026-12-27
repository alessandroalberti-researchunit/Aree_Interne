---
type: spec
date: 2026-12-27
updated: 2026-12-27
status: closed
version: 0.1.0
---

# Redesign del front end (dashboard e landing)

Approvata il 2026-12-27. Metodo: skill `impeccable`, modalità Operate per la dashboard e Persuade per la landing.

## Obiettivo
Strumento cartografico istituzionale, con la mappa protagonista. Dati e funzioni restano invariati.

## Decisioni
- **D1 Font**: Titillium Web 400/600/700 (licenza OFL) in `assets/fonts/`; incorporato in base64 nella dashboard, collegato con path relativo nella landing.
- **D2 Temi**: chiaro predefinito, scuro opzionale. Tutti i colori sono variabili CSS; Leaflet e Chart.js li leggono con `C()`. La chiave `snai-theme` in localStorage resta valida.
- **D3 Stati delle aree**: quattro colori riservati allo stato, verificati con simulazione protan/deutan/tritan. "Solo 14-20" ha anche il contorno tratteggiato.
- **D4 Scale separate**: classi ISTAT D/E/F in scala viola; accessibilità con colore e altezza del segno; classi SLL con colori propri.
- **D5 Legenda sempre visibile**: la fascia sotto l'intestazione mostra i totali e fa da legenda e da filtro per stato (sincronizzata con il select).
- **D6 Layout**: 3 colonne oltre 1100 px; sotto, mappa e pannello con grafici in coda; sotto 760 px colonna unica con la mappa prima dei pannelli.
- **D7 Accessibilità**: testi >= 4,5:1, elementi cliccabili come `button`, focus visibile, `dialog` nativo per le note, icone SVG, `prefers-reduced-motion`.
- **D8 Grafico regioni**: barre impilate per stato al posto dei tre colori senza legenda.
- **D9 Landing**: stessa identità; l'anteprima finta (con conteggi regionali errati) è sostituita da una schermata reale.

## Test plan
1. I dati incorporati (AREE, COMUNI_BY_AREA, AREA_INV, GeoJSON, ACC_DATA) sono identici alla versione precedente.
2. Nessun errore in console a 1440, 1024 e 390 px, nei due temi.
3. Nessuno scorrimento orizzontale; mappa visibile a 390 px.
4. Percorsi: filtro stato, regione, ricerca comune, area, comune, indietro, layer SLL, dettaglio SLL, tabella, note, tema, azzera.
5. Contrasto dei testi >= 4,5:1.
