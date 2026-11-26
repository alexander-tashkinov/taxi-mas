"""Steg 3–5: koordinationsstrategier.

En strategi är ett objekt med metoden `dispatch(model) -> list[Request]` som anropas
varje modellsteg. Den tilldelar kunder i `model.pending` till taxibilar via
`taxi.assign(req)` och returnerar listan med kunder som blev tilldelade.
"""
import numpy as np


class Strategy:
    name = "base"

    def dispatch(self, model) -> list:
        raise NotImplementedError


class RandomIdleStrategy(Strategy):
    """Referens/golv: varje väntande kund får en slumpvis vald ledig taxi."""
    name = "random"

    def dispatch(self, model) -> list:
        idle = model.idle_taxis()
        model.rng.shuffle(idle)
        assigned = []
        for req, taxi in zip(list(model.pending), idle):
            taxi.assign(req)
            assigned.append(req)
        return assigned


class NearestTaxiStrategy(Strategy):
    """Steg 3, baslinje: varje kund får den lediga taxi som kan vara där snabbast.

    Kunderna hanteras i den ordning de ringde (först in, först ut). En taxi som
    har fått en kund är inte längre ledig, så nästa kund får välja bland de som är kvar.
    Alla bilar kör med samma hastighet, så kortast avstånd = kortast tid.
    """
    name = "nearest"

    def dispatch(self, model) -> list:
        idle = model.idle_taxis()
        if not idle or not model.pending:
            return []
        xs = np.array([t.x for t in idle], dtype=float)
        ys = np.array([t.y for t in idle], dtype=float)
        free = np.ones(len(idle), dtype=bool)

        assigned = []
        for req in model.pending:            # pending är redan sorterad efter ankomsttid
            if not free.any():
                break
            dist = np.abs(xs - req.px) + np.abs(ys - req.py)   # Manhattan-avstånd
            dist[~free] = np.inf
            j = int(np.argmin(dist))
            idle[j].assign(req)
            free[j] = False
            assigned.append(req)
        return assigned
