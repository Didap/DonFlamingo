# DonFlamingo - Poker Analysis Tool

Analizzatore in tempo reale per PokerStars Italy. Cattura lo schermo, riconosce carte/pot/giocatori e fornisce raccomandazioni sulla giocata.

## Come funziona

### Pipeline (ogni 500ms)

```
Screenshot finestra PokerStars
  |
  +-- OCR full-image (Apple Vision via ocrmac)
  |     -> nomi giocatori, stack, pot, contributo, bottoni azione
  |
  +-- Template matching (OpenCV) sulle carte
  |     -> Board: trova rettangoli bianchi nella board region, croppa angolo rank
  |     -> Hero: 2 regioni fisse sopra il nome hero
  |     -> Rank: match multi-scala contro template PokerStars (da /Applications/PokerStars.app)
  |     -> Seme: analisi colore HSV (rosso=cuori, blu=quadri, verde=fiori, nero=picche)
  |
  +-- Advisor
        -> Equity via Monte Carlo (10k iterazioni)
        -> Pot odds, EV call/raise
        -> Raccomandazione: fold/check/call/raise con motivazione
```

### Riconoscimento carte

- **Board cards**: regione orizzontale al centro del tavolo. Trova rettangoli bianchi (carte), per ognuno croppa l'angolo top-left (60% larghezza x 55% altezza) dove c'e il rank+seme. Template match per il rank, colore HSV per il seme.
- **Hero cards**: 2 regioni fisse ancorate alla posizione del nome hero (trovato via OCR). Le carte hero sono troncate in basso dal div del nome, quindi si usa il crop diretto senza cercare rettangoli.
- **Template rank**: immagini PNG estratte da `/Applications/PokerStars.app/Contents/Resources/Gx/table-view/cards/`. Caricate con alpha compositing su sfondo bianco, binarizzate.
- **Seme per colore**: 4-color deck PokerStars Italy. Rosso (H:0-10,165-180) = cuori, Blu (H:100-130) = quadri, Verde (H:50-95) = fiori, Nero (fallback) = picche.
- **No duplicati**: una carta non puo apparire due volte. Se il board ha gia una carta, l'hero non puo averla -> prende il secondo miglior match.

### Regioni chiave (coordinate normalizzate 0-1)

| Regione | Posizione | Note |
|---------|-----------|------|
| Board | x=0.28, y=0.35, w=0.46, h=0.09 | Fascia orizzontale rank delle carte |
| Hero card 1 | hx - offset, hy - 0.11 | Fisso relativo al nome hero |
| Hero card 2 | hx + offset, hy - 0.11 | Fisso relativo al nome hero |

## Avvio

### Prerequisiti

```bash
cd /Users/w/DonFlamingo
python3 -m venv .venv
.venv/bin/pip install -e .
```

Richiede: Python 3.9+, macOS (per screen capture e ocrmac), PokerStars aperto.

### Template cards (una tantum)

I template dei rank sono estratti dall'app PokerStars. Se mancano:

```bash
# Copia template da PokerStars (default + large deck, risoluzione 1440)
for style in default large; do
    SRC="/Applications/PokerStars.app/Contents/Resources/Gx/table-view/cards/$style/1440/images"
    for f in rank_a rank_k rank_q rank_j rank_t rank_10 rank_9 rank_8 rank_7 rank_6 rank_5 rank_4 rank_3 rank_2; do
        [ -f "$SRC/$f.png" ] && cp "$SRC/$f.png" "donflamingo/capture/templates/${style}_${f}.png"
    done
done
# Suit templates
SRC="/Applications/PokerStars.app/Contents/Resources/Gx/table-view/cards/default/1440/images"
for f in suit_club suit_diamond suit_heart suit_spade; do
    cp "$SRC/$f.png" "donflamingo/capture/templates/$f.png"
done
```

In alternativa, calibrazione manuale da screenshot:

```bash
.venv/bin/python3 create_templates.py riccioverde11
```

### Avviare il tool

```bash
cd /Users/w/DonFlamingo && .venv/bin/python3 run.py
```

Mostra la TUI con:
- **MANO CORRENTE**: street, carte hero, board, pot, contributo, equity
- **RACCOMANDAZIONE**: azione suggerita con motivazione
- **STATISTICHE AVVERSARI**: VPIP, PFR, AF per ogni giocatore al tavolo

Comandi nella TUI:
- `q` = esci
- `r` = aggiorna/ricaibra

### Debug visuale (tempo reale)

```bash
cd /Users/w/DonFlamingo && .venv/bin/python3 debug_visual.py riccioverde11
```

Apre una finestra OpenCV con:
- **Rettangoli verdi** = board region + carte trovate con rank/suit
- **Rettangoli rossi** = hero card regions con rank/suit
- **Linea tratteggiata rosa** = hero wide region
- **Info overlay** = hero pos, board, hero cards, pot, contributo

Tasti:
- `q` = esci
- `s` = salva screenshot in `/tmp/df_debug_live.png`

### Debug testuale (singolo snapshot)

```bash
cd /Users/w/DonFlamingo && .venv/bin/python3 debug_cards.py riccioverde11
```

### Calibrazione template da screenshot

```bash
cd /Users/w/DonFlamingo && .venv/bin/python3 create_templates.py riccioverde11
```

Cattura screenshot, trova carte, mostra ogni carta e chiede il rank. Salva in `donflamingo/capture/templates/rank_X.png`. Rieseguire su piu mani per raccogliere tutti i 13 rank.

### Verifica template

```bash
cd /Users/w/DonFlamingo && .venv/bin/python3 verify_templates.py
```

Mostra ogni template e chiede conferma/correzione.

## Struttura progetto

```
DonFlamingo/
  run.py                          # Entry point
  donflamingo/
    app.py                        # Textual TUI app + capture loop
    config.py                     # Costanti (hero name, intervallo, colori)
    capture/
      window.py                   # Cattura finestra PokerStars (macOS Quartz)
      ocr.py                      # OCR via Apple Vision (ocrmac)
      table_reader.py             # Orchestratore: OCR + card detection -> TableState
      card_reader.py              # Template matching rank + HSV suit
      models.py                   # TableState, Card, PlayerState, etc.
      regions.py                  # Region helper (coordinate normalizzate)
      templates/                  # PNG rank/suit templates
    advisor/
      advisor.py                  # Raccomandazione giocata
      preflop.py                  # Range charts preflop
      postflop.py                 # Draws, outs, made hands
    engine/
      equity.py                   # Monte Carlo equity calculator
      evaluator.py                # Hand evaluation (treys)
      odds.py                     # Pot odds
      ev.py                       # Expected value
    tracker/
      tracker.py                  # Session tracker (nuova mano, street)
      stats.py                    # Statistiche avversari (VPIP, PFR, AF, etc.)
    ui/
      widgets/                    # Pannelli TUI (hand_display, advice, stats, session)
      theme.tcss                  # Stile Textual
  debug_visual.py                 # Debug visuale real-time (OpenCV)
  debug_cards.py                  # Debug testuale singolo snapshot
  create_templates.py             # Calibrazione template da screenshot
  verify_templates.py             # Verifica template esistenti
```

## Note tecniche

- **Hero name**: configurato in `donflamingo/config.py` come `HERO_NAME`. Cambialo con il tuo username PokerStars.
- **Intervallo cattura**: 500ms (`CAPTURE_INTERVAL_MS` in config.py)
- **Posizione hero**: trovata via OCR fuzzy match del nome. Cached per quando il nome e coperto da overlay (Fold/Chiama).
- **Carte hero troncate**: le carte hero sono clipped in basso dal div del nome giocatore. Per questo si usano regioni fisse invece di rectangle detection.
- **Deck style**: i template provengono da `default` e `large` deck di PokerStars. Se usi un altro stile (quasar, western, simple), ricopiali dalla cartella corrispondente in `/Applications/PokerStars.app/Contents/Resources/Gx/table-view/cards/`.
