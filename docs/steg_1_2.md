# Steg 1 och 2: data och simuleringsmodell

Det här dokumentet beskriver vad som har byggts hittills i projektet, varför det är byggt så och vilka förenklingar vi har gjort.

| Steg | Fil | Innehåll |
|---|---|---|
| 1 | [src/data.py](../src/data.py) | Läser in och rensar data, väljer ut en dag, tar fram en hastighetsmodell |
| 2 | [src/model.py](../src/model.py) | Mesa-modellen: taxiagenter, kundförfrågningar och simuleringsloopen |
| 2 | [src/strategies.py](../src/strategies.py) | Gemensamt gränssnitt för de tre strategierna (fylls i steg 3–5) |

---

## Steg 1: Data

### Indata

`data/raw/train.csv` från Kaggle-tävlingen *NYC Taxi Trip Duration*. Filen innehåller 1 458 644 resor mellan januari och juni 2016, i snitt cirka 8 000 resor per dag. Varje rad har upphämtningstid, upphämtnings- och avlämningsplats (lon/lat), antal passagerare och restid i sekunder (`trip_duration`).

### Rensning (`clean`)

Vi behåller en resa bara om alla villkor nedan gäller:

| Villkor | Varför |
|---|---|
| Upphämtning och avlämning ligger inom lon −74,05 till −73,75 och lat 40,60 till 40,90 | Tar bort GPS-fel och resor långt utanför staden. Rutan täcker Manhattan, Brooklyn, Queens och flygplatserna. |
| Restiden är mellan 60 s och 3 h | Mycket korta resor är oftast avbrutna. Resor på flera dygn finns i datan och är uppenbara fel. |
| Antal passagerare är större än 0 | Resor utan passagerare är inga riktiga kundresor. |
| Avståndet är minst 0,1 km | Resor som börjar och slutar på samma plats. |
| Medelhastigheten är mellan 2 och 80 km/h | Orimliga kombinationer av avstånd och tid. |

**Resultat:** 1 430 840 resor finns kvar (98,1 %).

### Koordinater och avstånd

lon/lat räknas om till ett plant x/y-system i kilometer, med origo i rutans sydvästra hörn (`to_km`). En grad latitud är 111 km och en grad longitud är 111 · cos(40,75°) ≈ 84 km. Inom en stad blir felet av en sådan platt projektion försumbart.

Avstånd mäts som **Manhattan-avstånd** (|Δx| + |Δy|). Det motsvarar körsträckan i ett rutnät av gator bättre än fågelvägen gör.

### Hastighetsmodell (`speed_by_hour`)

För att räkna ut hur lång tid en taxi tar att köra tom till en kund behöver vi en hastighet. Vi tar median-hastigheten för alla rensade resor, grupperat på timme på dygnet:

| Tid | 00 | 03 | 05 | 07 | 08–18 | 20 | 23 |
|---|---|---|---|---|---|---|---|
| km/h | 20,3 | 23,5 | 28,6 | 18,5 | 13,8–14,7 | 17,5 | 19,4 |

Mönstret är rimligt: trafiken går långsammast dagtid och snabbast tidigt på morgonen.

### Vald dag (`select_day`)

Simuleringen körs på **tisdag 2016-03-15**, en vanlig vardag utan helgdag, med **7 901 resor**. Varje resa får en kolumn `t` som anger antal sekunder efter midnatt.

### Utdata

- `data/processed/trips_2016-03-15.csv`: dagens resor med kolumnerna `id, t, px, py, dx, dy, dist_km, trip_duration, passenger_count`
- `data/processed/speed_by_hour.csv`: hastighet per timme

Kör så här: `.venv/bin/python src/data.py`. En annan dag väljs med `prepare("2016-MM-DD")`.

---

## Steg 2: Simuleringsmodellen

### Översikt

Modellen bygger på Mesa 3.5. Varje taxi är en självständig agent (`TaxiAgent`), och staden är modellen (`CityModel`). Kunderna är inga agenter. De är förfrågningar (`Request`) som kommer in vid exakt de tidpunkter och platser som datan anger.

Tiden går i steg om `dt = 10` sekunder. Ett helt dygn är alltså 8 640 steg.

### Kundförfrågan (`Request`)

En `Request` motsvarar en rad i datan och sparar dessutom vad som händer med kunden i simuleringen:

- `t_request`: när kunden ber om en taxi (tiden från datan)
- `taxi`: vilken taxi som fick kunden
- `t_pickup`, `t_dropoff`: när kunden hämtades och lämnades av
- `abandoned`: om kunden gav upp
- `wait`: väntetiden, `t_pickup − t_request`

### Taxiagenten (`TaxiAgent`)

Varje taxi har en position (x, y), ett tillstånd, en nuvarande kund och en kö av kunder som den redan har fått tilldelade.

```
            assign()              framme hos kunden          kunden avlämnad
  IDLE  ─────────────►  TO_PICKUP  ─────────────►  OCCUPIED  ─────────────►  IDLE
   ▲                                                                           │
   └──────────────── eller direkt till nästa kund i kön ◄──────────────────────┘

  BROKEN ──── reparerad ────► IDLE        (logiken för motorfel byggs i steg 6)
```

| Tillstånd | Betydelse | Hur länge |
|---|---|---|
| `IDLE` | Ledig, står still | Tills en strategi tilldelar en kund |
| `TO_PICKUP` | Kör tom till kunden | Manhattan-avstånd / hastighet för aktuell timme |
| `OCCUPIED` | Har kund i bilen | Den verkliga `trip_duration` från datan |
| `BROKEN` | Ur drift | Bestäms i steg 6 |

I varje steg kollar agenten om den nuvarande aktiviteten är klar (`busy_until`). Om den är det går agenten vidare till nästa tillstånd och flyttar sin position till upphämtnings- eller avlämningsplatsen.

**Kön** är till för steg 5. Där ska en taxi som snart är klar med en resa kunna vinna en auktion om nästa kund. Om `assign()` anropas på en upptagen bil hamnar kunden i kön, och bilen kör direkt dit när den lämnat av sin nuvarande passagerare.

**Hjälpmetoder** som strategierna kan använda:

- `eta_to(x, y)`: körtid i sekunder från bilens position till en punkt
- `time_until_free()`: sekunder tills bilen blir ledig
- `free_position()`: var bilen blir ledig, alltså avlämningsplatsen om den har en kund

En upptagen bil kan alltså räkna ut ett bud som `time_until_free() + körtid från free_position() till kunden`.

**Statistik per taxi** (`TaxiStats`): km och sekunder utan kund (tomkörning), km och sekunder med kund, tid som ledig, tid ur drift och antal resor.

### Stadsmodellen (`CityModel`)

Parametrar:

| Parameter | Standardvärde | Betydelse |
|---|---|---|
| `n_taxis` | 150 | Flottans storlek |
| `dt` | 10 s | Längden på ett tidssteg |
| `max_wait` | 900 s | Kunden ger upp om ingen taxi har tilldelats inom 15 min |
| `t_start`, `t_end` | 0, 86 400 | Vilken del av dygnet som simuleras |
| `seed` | – | Slumpfrö, ger reproducerbara körningar |
| `strategy` | – | Koordinationsstrategin (steg 3–5) |

Varje steg i modellen gör följande, i den här ordningen:

1. **Nya förfrågningar:** alla resor i datan med `t ≤ nuvarande tid` läggs i listan `pending`.
2. **Kunder ger upp:** den som har väntat längre än `max_wait` utan att få en taxi tas bort och markeras `abandoned`.
3. **Tilldelning:** `strategy.dispatch(model)` anropas. Strategin parar ihop kunder i `pending` med taxibilar och returnerar de kunder som fick en bil.
4. **Agenterna agerar:** alla taxibilar kör sitt `step()` i slumpad ordning (`shuffle_do`).
5. Klockan flyttas fram `dt` sekunder.

**Flottan:** startpositionerna slumpas fram bland dagens upphämtningsplatser. Bilarna börjar alltså där efterfrågan finns, med samma täthet som efterfrågan.

### Gränssnitt för strategier (`strategies.py`)

Alla strategier ärver från `Strategy` och implementerar en metod:

```python
def dispatch(self, model) -> list[Request]:
    # välj kunder ur model.pending, anropa taxi.assign(req), returnera de tilldelade
```

Tack vare det är modellen densamma för alla tre strategierna. Det enda som skiljer dem åt är hur `dispatch` väljer.

### Testkörning

Modellen testades med en tillfällig strategi som ger kunden en slumpvis vald ledig taxi:

| Flotta | Klarade resor | Gav upp | Väntetid, medel | Tomkörning (andel av km) |
|---|---|---|---|---|
| 50 | 1 924 | 5 857 | 32 min | 58 % |
| 150 | 4 937 | 2 747 | 32 min | 58 % |

Ett helt dygn tar under en sekund att köra. Det långsamma resultatet är väntat: en slumpvis vald taxi står i snitt cirka 8 km bort, och i 14 km/h tar det över en halvtimme. Siffrorna visar att modellen fungerar och ger ett golv som de riktiga strategierna ska slå.

---

## Förenklingar och begränsningar

Det här bör nämnas i rapporten:

1. **Syntetisk flotta.** Datan säger inte vilken taxi som körde vilken resa. Vi använder därför datan bara som kundefterfrågan och skapar en egen flotta på N bilar.
2. **Urvalsdata.** Kaggle-datan innehåller cirka 8 000 resor per dag. I verkligheten gör New Yorks taxibilar ungefär 400 000 resor per dag. Flottan måste därför skalas ner till runt 50–300 bilar, och vi testar flera storlekar.
3. **Ingen vägnätsmodell.** Körtiden till kunden räknas som Manhattan-avstånd delat med median-hastigheten för timmen. Själva kundresan tar den verkliga tiden från datan.
4. **Lediga bilar står still.** De kör inte runt och letar efter kunder.
5. **Kunder som fortfarande väntar vid dygnets slut** räknas ännu inte som "gav upp". Det rättas i steg 7 när måtten byggs.

## Nästa steg

- **Steg 3:** närmaste lediga taxi (baslinje)
- **Steg 4:** central dispatcher som var 30:e sekund gör en optimal tilldelning med ungersk metod (`scipy.optimize.linear_sum_assignment`)
- **Steg 5:** auktion med Contract Net Protocol, där även bilar som snart blir lediga får buda
- **Steg 6:** motorfel
- **Steg 7:** mått
- **Steg 8:** experiment och grafer
