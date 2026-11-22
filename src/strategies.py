"""Steg 3–5: koordinationsstrategier.

En strategi är ett objekt med metoden `dispatch(model) -> list[Request]` som anropas
varje modellsteg. Den tilldelar kunder i `model.pending` till taxibilar via
`taxi.assign(req)` och returnerar listan med kunder som blev tilldelade.
"""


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
