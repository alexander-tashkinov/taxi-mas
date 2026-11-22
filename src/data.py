"""Steg 1: läsa in, rensa och förbereda NYC-taxidata för simuleringen."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "train.csv"
PROCESSED = ROOT / "data" / "processed"

# Ungefärlig ruta runt NYC (Manhattan + Brooklyn + Queens + flygplatser)
LON_MIN, LON_MAX = -74.05, -73.75
LAT_MIN, LAT_MAX = 40.60, 40.90

# Omräkning grader -> km vid NYC:s latitud
KM_PER_DEG_LAT = 111.0
KM_PER_DEG_LON = 111.0 * np.cos(np.radians(40.75))  # ~84 km


def load_raw(path: Path = RAW) -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=["pickup_datetime", "dropoff_datetime"])


def to_km(lon, lat):
    """Projicera lon/lat till ett plant x/y-system i km (räcker inom en stad)."""
    x = (np.asarray(lon) - LON_MIN) * KM_PER_DEG_LON
    y = (np.asarray(lat) - LAT_MIN) * KM_PER_DEG_LAT
    return x, y


def manhattan_km(x1, y1, x2, y2):
    """Manhattan-avstånd, en rimlig approximation av körsträcka i ett gatunät."""
    return np.abs(x1 - x2) + np.abs(y1 - y2)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    n0 = len(df)
    in_box = (
        df.pickup_longitude.between(LON_MIN, LON_MAX)
        & df.dropoff_longitude.between(LON_MIN, LON_MAX)
        & df.pickup_latitude.between(LAT_MIN, LAT_MAX)
        & df.dropoff_latitude.between(LAT_MIN, LAT_MAX)
    )
    df = df[in_box & df.trip_duration.between(60, 3 * 3600) & (df.passenger_count > 0)].copy()

    df["px"], df["py"] = to_km(df.pickup_longitude, df.pickup_latitude)
    df["dx"], df["dy"] = to_km(df.dropoff_longitude, df.dropoff_latitude)
    df["dist_km"] = manhattan_km(df.px, df.py, df.dx, df.dy)
    df["speed_kmh"] = df.dist_km / (df.trip_duration / 3600)
    # Ta bort orimliga hastigheter (GPS-fel, resor som börjar och slutar på samma plats)
    df = df[(df.dist_km > 0.1) & df.speed_kmh.between(2, 80)]
    print(f"clean: {n0} -> {len(df)} resor ({len(df) / n0:.1%} kvar)")
    return df


def speed_by_hour(df: pd.DataFrame) -> pd.Series:
    """Median-hastighet (km/h) per timme på dygnet. Används för tomkörning till kunden."""
    return df.groupby(df.pickup_datetime.dt.hour).speed_kmh.median()


def select_day(df: pd.DataFrame, date: str) -> pd.DataFrame:
    """Plocka ut en dag och lägg till t = sekunder sedan midnatt."""
    day = df[df.pickup_datetime.dt.date == pd.Timestamp(date).date()].copy()
    midnight = pd.Timestamp(date)
    day["t"] = (day.pickup_datetime - midnight).dt.total_seconds().astype(int)
    cols = ["id", "t", "px", "py", "dx", "dy", "dist_km", "trip_duration", "passenger_count"]
    return day.sort_values("t")[cols].reset_index(drop=True)


def prepare(date: str = "2016-03-15") -> tuple[pd.DataFrame, pd.Series]:
    """Kör hela steg 1 och spara resultatet i data/processed/."""
    df = clean(load_raw())
    speeds = speed_by_hour(df)
    day = select_day(df, date)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    day.to_csv(PROCESSED / f"trips_{date}.csv", index=False)
    speeds.rename("speed_kmh").to_csv(PROCESSED / "speed_by_hour.csv")
    print(f"{date}: {len(day)} resor sparade")
    return day, speeds


if __name__ == "__main__":
    prepare()
