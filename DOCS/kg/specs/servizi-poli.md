---
type: spec
date: 2026-12-27
updated: 2026-12-27
status: active
version: 0.1.0
---

# Ferrovie, ospedali e scuole superiori sulla mappa

Approvata il 2026-12-27.

## Obiettivo
Mostrare, con tre chip spenti all'apertura, i servizi che secondo ISTAT/NUVAP definiscono un polo: secondaria superiore completa (liceo classico o scientifico, più tecnico o professionale), ospedale con DEA almeno di I livello, stazione almeno Silver.

## Fonti
- Tracciati e stazioni: OpenStreetMap via Overpass, ODbL.
- Ospedali: Ministero della Salute, rete dell'emergenza ospedaliera al 31/12/2025.
- Scuole: Ministero dell'Istruzione, anagrafi statali e paritarie (comprese le province autonome), CC BY 4.0.

## Decisioni
- **D1** I dati preparati stanno in `DATA/servizi/`; li produce `script/generate_servizi.py`, separato dalla build. La build legge solo i file già pronti e resta riproducibile senza rete.
- **D2** Nessuna posizione inventata: una scuola che non si abbina resta attribuita al solo comune (dato certo della fonte) con un segno vuoto e la dicitura "Posizione nel comune non nota". Aggiornata il 2026-12-27: con i soli punti certi (41% degli indirizzi di studio) comuni dotati di scuole sarebbero sembrati scoperti. I conteggi sono nelle note metodologiche.
- **D3** Ferrovie: binari `rail`, `narrow_gauge` e `light_rail` (le reti a scartamento ridotto servono molte aree interne) senza binari di servizio; linee dismesse escluse. Escluse stazioni dismesse o a più di 500 m da una linea. Stazioni e fermate senza classe RFI, perché la classe Silver non è più pubblicata.
- **D4** Ospedali: tutte le strutture della rete dell'emergenza, distinte nel segno. Croce piena per DEA di I e II livello, da zoom 9; croce vuota per il solo pronto soccorso, da zoom 10. Le 5 strutture senza livello hanno solo il pronto soccorso pediatrico. Il file XLSX va scaricato a mano in `DATA/servizi/grezzi/`, perché il sito del Ministero blocca gli accessi automatici. Le posizioni vengono da OpenStreetMap (nome, via o unico ospedale del comune); 54 sono state individuate a mano e stanno in `DATA/servizi/ospedali_integrazioni.json` con il riferimento all'oggetto. Restano senza posizione, e fuori dalla mappa, 2 strutture su 605: Sessa Aurunca e Sangineto (quest'ultima è indicata come DEA II dalla fonte, probabile anomalia). Quattro punti cadono fuori dal comune dichiarato: Lucera e Monserrato, dove l'etichetta riporta il comune vero, Peschiera del Garda e Frattamaggiore, ospedali sul confine. La licenza del file non è stata verificata.
- **D5** Scuole: solo secondarie superiori, con il tipo nell'etichetta (liceo classico/scientifico, altro liceo, tecnico, professionale, ricavato dal codice scuola). Esclusi corsi serali (nome, oppure ottavo carattere 5 nel codice statale: regola dedotta dai dati) e sezioni in carceri e ospedali. Le sedi con lo stesso punto diventano un solo segno.
- **D6** I punti non cambiano la selezione di aree e comuni: niente clic, solo etichetta al passaggio, la stessa usata da aree e comuni.
- **D7** I segni compaiono per soglia di zoom, per non coprire la mappa: linee da subito, stazioni da zoom 9, scuole da 10, fermate da 10,5.

- **D8** Un solo gruppo Layer dentro la mappa, in alto a destra, con Aree SNAI, SLL 2021, Ferrovie, Scuole superiori e Ospedali; sotto, la legenda dei servizi. Su telefono tre sopra e due sotto. La barra in alto contiene solo i filtri.
- **D9** Sotto lo zoom 10 le scuole diventano una heatmap a più colori: ogni indirizzo di studio pesa (1 - d/15 km)² e i pesi si sommano, quindi il colore cresce con vicinanza e numero. Scala logaritmica fissa a ogni zoom, piena da 40. Nessun colore: nessuna scuola entro 15 km (7,7% dei comuni SNAI, 3,1% di tutti, dal centro del comune). Ritagliata sull'Italia. Le aree SNAI diventano contorni finché la heatmap è visibile.
- **D10** Sotto lo zoom 9 anche gli ospedali diventano una heatmap, con i soli DEA (il requisito di un polo): raggio 30 km, piena da 8. Se scuole e ospedali sono accesi insieme si vede una heatmap alla volta, quella accesa per ultima, e la legenda lo dice.

## Test plan
1. AREE, COMUNI_BY_AREA, GeoJSON e ACC_DATA identici a prima.
2. Ogni punto cade nel comune dichiarato dalla fonte (tolleranza dichiarata).
3. Chip accesi e spenti, da soli e insieme, nei due temi, a 1440 e 390 px, senza errori.
4. La navigazione area/comune (`navtest`) passa anche con i tre chip accesi.
5. Tempo di disegno dopo uno spostamento sotto 50 ms con tutto acceso.
