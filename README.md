# Taxi dispatch med auktionsbaserade agenter (MAS)

Vi simulerar en taxitjänst i New York med verklig resedata från en dag och jämför tre sätt att tilldela kunder till taxibilar:

1. Närmaste lediga taxi (baslinje)
2. Central dispatcher som gör en optimal tilldelning var 30:e sekund
3. Auktion enligt Contract Net Protocol, där även taxibilar som snart är klara med en resa får buda

Vi mäter väntetid och tomkörning.

## Kom igång

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Data:** ladda ner `train.csv` från [Kaggle: NYC Taxi Trip Duration](https://www.kaggle.com/c/nyc-taxi-trip-duration/data) och lägg den i `data/raw/train.csv`. Datamappen är undantagen i git.

Förbered datan (skapar `data/processed/`):

```bash
python src/data.py
```

Öppna sedan `notebooks/02_test_steg_1_2.ipynb` och kör alla celler för att testa modellen och se graferna.

## Struktur

| Sökväg | Innehåll |
|---|---|
| `src/data.py` | Rensning av data, val av dag, hastighetsmodell |
| `src/model.py` | Mesa-modellen: `TaxiAgent`, `Request`, `CityModel` |
| `src/strategies.py` | Koordinationsstrategierna |
| `notebooks/` | Utforskning, tester och grafer (`03_steg_3_nearest.ipynb` för steg 3) |
| `docs/steg_1_2.md` | Detaljerad beskrivning av steg 1 och 2 |

## Status

- [x] Steg 1: Data
- [x] Steg 2: Simuleringsmodell
- [x] Steg 3: Närmaste lediga taxi
- [ ] Steg 4: Central dispatcher (ungersk metod)
- [ ] Steg 5: Contract Net Protocol
- [ ] Steg 6: Mått
- [ ] Steg 7: Experiment
