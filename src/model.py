"""Steg 2: Mesa-modellen. Taxibilar är agenter, kunder är förfrågningar från datan.

Tid räknas i sekunder efter midnatt. Varje modellsteg flyttar klockan fram `dt` sekunder.
Avstånd i km (Manhattan-avstånd), hastighet tas från data per timme på dygnet.
"""
from dataclasses import dataclass, field
from enum import Enum

import mesa
import numpy as np
import pandas as pd

from data import manhattan_km


class TaxiState(Enum):
    IDLE = "idle"              # ledig, står still och väntar
    TO_PICKUP = "to_pickup"    # kör tom till en kund (tomkörning)
    OCCUPIED = "occupied"      # har kund i bilen
    BROKEN = "broken"          # motorfel, ur drift (används i steg 6)


@dataclass
class Request:
    """En kunds förfrågan, en rad i datan."""
    id: str
    t_request: int
    px: float
    py: float
    dx: float
    dy: float
    trip_duration: int
    trip_km: float
    taxi: "TaxiAgent | None" = None
    t_pickup: int | None = None
    t_dropoff: int | None = None
    abandoned: bool = False

    @property
    def wait(self) -> int | None:
        return None if self.t_pickup is None else self.t_pickup - self.t_request


@dataclass
class TaxiStats:
    empty_km: float = 0.0       # km utan kund (till kunden)
    loaded_km: float = 0.0      # km med kund
    empty_s: float = 0.0        # sekunder på väg till kund
    loaded_s: float = 0.0
    idle_s: float = 0.0
    broken_s: float = 0.0
    trips: int = 0


class TaxiAgent(mesa.Agent):
    def __init__(self, model: "CityModel", x: float, y: float):
        super().__init__(model)
        self.x, self.y = x, y
        self.state = TaxiState.IDLE
        self.request: Request | None = None   # nuvarande kund
        self.queue: list[Request] = []         # kunder som redan är tilldelade härnäst (steg 5)
        self.busy_until = 0                    # när nuvarande körning/reparation är klar
        self.stats = TaxiStats()

    # ---- hjälpfunktioner som strategierna använder ----
    def dist_to(self, x: float, y: float) -> float:
        return float(manhattan_km(self.x, self.y, x, y))

    def eta_to(self, x: float, y: float) -> float:
        """Sekunder att köra från bilens nuvarande position till (x, y)."""
        return self.model.travel_time(self.dist_to(x, y))

    def time_until_free(self) -> float:
        """Sekunder tills bilen är ledig (0 om den redan är ledig)."""
        if self.state == TaxiState.IDLE:
            return 0.0
        return max(0.0, self.busy_until - self.model.t)

    def free_position(self) -> tuple[float, float]:
        """Var bilen blir ledig: avlämningsplatsen om den har kund, annars där den står."""
        if self.state in (TaxiState.TO_PICKUP, TaxiState.OCCUPIED) and self.request:
            return self.request.dx, self.request.dy
        return self.x, self.y

    # ---- kommandon ----
    def assign(self, req: Request) -> None:
        """Tilldela en kund. Är bilen ledig kör den direkt, annars ställs kunden i kö."""
        req.taxi = self
        if self.state == TaxiState.IDLE:
            self._start_pickup(req)
        else:
            self.queue.append(req)

    def _start_pickup(self, req: Request) -> None:
        d = self.dist_to(req.px, req.py)
        tt = self.model.travel_time(d)
        self.request = req
        self.state = TaxiState.TO_PICKUP
        self.busy_until = self.model.t + tt
        self.stats.empty_km += d
        self.stats.empty_s += tt

    # ---- tillståndsmaskin, körs en gång per modellsteg ----
    def step(self) -> None:
        t = self.model.t
        dt = self.model.dt
        if self.state == TaxiState.IDLE:
            self.stats.idle_s += dt
            return
        if self.state == TaxiState.BROKEN:
            self.stats.broken_s += dt
        if t < self.busy_until:
            return

        if self.state == TaxiState.TO_PICKUP:      # framme hos kunden
            req = self.request
            self.x, self.y = req.px, req.py
            req.t_pickup = int(self.busy_until)
            self.state = TaxiState.OCCUPIED
            self.busy_until += req.trip_duration   # verklig restid från datan
            self.stats.loaded_km += req.trip_km
            self.stats.loaded_s += req.trip_duration
        elif self.state == TaxiState.OCCUPIED:     # kunden avlämnad
            req = self.request
            self.x, self.y = req.dx, req.dy
            req.t_dropoff = int(self.busy_until)
            self.stats.trips += 1
            self.request = None
            self._next_or_idle()
        elif self.state == TaxiState.BROKEN:       # reparerad
            self._next_or_idle()

    def _next_or_idle(self) -> None:
        self.state = TaxiState.IDLE
        if self.queue:
            self._start_pickup(self.queue.pop(0))


class CityModel(mesa.Model):
    def __init__(
        self,
        trips: pd.DataFrame,
        speeds: pd.Series,
        strategy,
        n_taxis: int = 150,
        dt: int = 10,
        max_wait: int = 900,
        t_start: int = 0,
        t_end: int = 24 * 3600,
        seed: int | None = None,
    ):
        super().__init__(rng=seed)
        self.dt = dt
        self.max_wait = max_wait   # kunden ger upp om ingen taxi tilldelats inom så här lång tid
        self.t = t_start
        self.t_end = t_end
        self.speeds = speeds.to_numpy()   # km/h per timme 0..23
        self.strategy = strategy

        trips = trips[(trips.t >= t_start) & (trips.t < t_end)]
        self.requests = [
            Request(r.id, int(r.t), r.px, r.py, r.dx, r.dy, int(r.trip_duration), r.dist_km)
            for r in trips.itertuples()
        ]
        self._next_req = 0
        self.pending: list[Request] = []   # inkomna men ej tilldelade

        # Syntetisk flotta: startpositioner dras från dagens upphämtningsplatser
        idx = self.rng.integers(0, len(trips), n_taxis)
        for i in idx:
            TaxiAgent(self, trips.px.iloc[i], trips.py.iloc[i])
        self.taxis = list(self.agents)

    def travel_time(self, km: float) -> float:
        hour = int(self.t // 3600) % 24
        return km / self.speeds[hour] * 3600

    def idle_taxis(self) -> list[TaxiAgent]:
        return [a for a in self.taxis if a.state == TaxiState.IDLE]

    def step(self) -> None:
        # 1. Nya förfrågningar som kommit in under detta tidssteg
        while self._next_req < len(self.requests) and self.requests[self._next_req].t_request <= self.t:
            self.pending.append(self.requests[self._next_req])
            self._next_req += 1

        # 2. Kunder som väntat för länge utan taxi ger upp
        still = []
        for r in self.pending:
            if self.t - r.t_request > self.max_wait:
                r.abandoned = True
            else:
                still.append(r)
        self.pending = still

        # 3. Strategin bestämmer vilka taxibilar som får vilka kunder
        assigned = self.strategy.dispatch(self)
        if assigned:
            ids = {id(r) for r in assigned}
            self.pending = [r for r in self.pending if id(r) not in ids]

        # 4. Agenterna uppdaterar sina tillstånd
        self.agents.shuffle_do("step")
        self.t += self.dt
        if self.t >= self.t_end:
            self.running = False

    def run(self) -> "CityModel":
        while self.running:
            self.step()
        return self
