"""Read and identify an immutable source snapshot."""

from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

COUNTRIES = {
    "VNM": "Vietnam",
    "IDN": "Indonesia",
    "MYS": "Malaysia",
    "PHL": "Philippines",
    "THA": "Thailand",
}
REQUIRED_COLUMNS = ["country", "date", "code", "new_cases", "population"]


def country_series_mask(rows):
    """Select country and territory series, excluding aggregates."""
    if "continent" in rows:
        return rows["code"].notna() & rows["continent"].notna()
    return rows["code"].str.fullmatch(r"[A-Z]{3}", na=False)


def snapshot_digest(path):
    """Return the hash of the source bytes, without modifying them."""
    digest = sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_panel(path, expected_sha256=None, countries=None):
    """Load selected rows, preserving invalid and duplicate target observations.

    The returned rows are not a filled calendar. Use prepare_fold to build one.
    An optional digest is checked before the source is opened as a CSV.
    """
    path = Path(path)
    if expected_sha256 and snapshot_digest(path) != expected_sha256.lower():
        raise ValueError(f"Snapshot digest mismatch: {path}")
    chunks = pd.read_csv(
        path,
        usecols=lambda column: column in REQUIRED_COLUMNS or column == "continent",
        dtype={"country": "string", "date": "string", "code": "string", "continent": "string"},
        chunksize=100_000,
        low_memory=False,
    )
    selected = [
        chunk.loc[country_series_mask(chunk) if countries is None else chunk["code"].isin(countries)]
        for chunk in chunks
    ]
    panel = pd.concat(selected, ignore_index=True)
    if missing := set(REQUIRED_COLUMNS).difference(panel.columns):
        raise ValueError(f"Snapshot is missing required columns: {sorted(missing)}")
    panel["date"] = pd.to_datetime(panel["date"], errors="coerce")
    if panel["date"].isna().any():
        raise ValueError("A selected country has an invalid date")
    for code, rows in panel.groupby("code", sort=False):
        labels = rows["country"].dropna().unique()
        expected = (COUNTRIES if countries is None else countries).get(code)
        if len(labels) != 1 or (expected is not None and labels[0] != expected):
            raise ValueError(f"Unexpected source label for {code}: {labels}")
    panel["new_cases"] = pd.to_numeric(panel["new_cases"], errors="coerce")
    panel["population"] = pd.to_numeric(panel["population"], errors="coerce")
    panel["duplicate"] = panel.duplicated(["code", "date"], keep=False)
    counts = panel["new_cases"]
    panel["valid_count"] = (
        counts.notna() & np.isfinite(counts) & (counts >= 0)
        & (counts == np.floor(counts)) & ~panel["duplicate"]
    )
    panel = panel.sort_values(["code", "date"], kind="stable").reset_index(drop=True)
    panel.attrs["countries"] = (
        dict(countries) if countries is not None
        else panel.drop_duplicates("code").set_index("code")["country"].to_dict()
    )
    return panel
