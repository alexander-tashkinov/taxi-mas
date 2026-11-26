# Steg 3: Närmaste lediga taxi

## Vad strategin gör

`NearestTaxiStrategy` i `src/strategies.py` är baslinjen. Varje modellsteg (10 s):

1. Ta de väntande kunderna i den ordning de ringde.
2. Ge varje kund den **lediga** taxi som har kortast Manhattan-avstånd till kunden.
3. Den taxin är nu upptagen, så nästa kund väljer bland de bilar som är kvar.
4. När det inte finns fler lediga bilar väntar resten av kunderna till nästa steg (eller ger upp efter 15 min).

Alla bilar kör med samma hastighet vid en viss timme, så kortast avstånd är samma sak som kortast tid. Strategin använder aldrig kön: upptagna bilar får inga kunder.

## Tester

`notebooks/03_steg_3_nearest.ipynb` kontrollerar att:

- den närmaste bilen väljs, mätt med Manhattan-avstånd och inte fågelvägen;
- kunderna behandlas i ankomstordning;
- en taxi får högst en kund åt gången, och upptagna bilar får inga kunder;
- en hel dag är konsistent och ger samma resultat med samma seed.

## Resultat (15 mars 2016, seed 1)

| Taxibilar | Strategi | Gav upp | Väntetid medel | Tomkörning |
|---|---|---|---|---|
| 150 | random | 34,8 % | 32,1 min | 57,9 % |
| 150 | nearest | 32,8 % | 29,2 min | 53,2 % |
| 200 | random | 16,7 % | 31,9 min | 58,1 % |
| 200 | nearest | 12,7 % | 26,9 min | 52,1 % |
| 300 | random | 0 % | 20,8 min | 57,8 % |
| 300 | nearest | 0 % | 4,6 min | 22,8 % |

- **För få bilar (under ca 250):** flottan är full nästan hela dagen. När en bil blir ledig finns det oftast bara den att välja, så närmaste-taxi blir nästan samma sak som slump.
- **Tillräckligt många bilar (250 och fler):** det finns flera lediga bilar att välja mellan, och väntetiden och tomkörningen faller kraftigt.

## Svagheter som steg 4 och 5 ska angripa

- Strategin tittar på **en kund åt gången**. Den första kunden kan ta en bil som hade passat mycket bättre för nästa kund.
- Den tittar bara på **lediga** bilar. En bil som lämnar av en passagerare 200 m från kunden om en minut räknas inte.
- När flottan är full kan en kund få en bil som står mycket långt bort, eftersom det är den enda lediga. Det syns i den höga väntetiden (95:e percentilen runt 60 min).
