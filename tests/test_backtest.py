import pandas as pd

from epiwarn.backtest import initial_eda_cutoff, study_origins
from epiwarn.preprocess import prepare_fold
from epiwarn.snapshot import read_panel


def test_origin_calendar_uses_snapshot_dates_and_mature_labels():
    start = pd.Timestamp("2019-12-31")
    end = pd.Timestamp("2026-11-10")
    origins = study_origins(start, end)
    dev, test = origins["development"], origins["test"]
    assert dev[0] == initial_eda_cutoff(start) + pd.Timedelta(days=7)
    assert len(dev) == 26
    assert test[0] - dev[-1] == pd.Timedelta(days=21)
    assert test[-1] == pd.Timestamp("2026-10-25")
    assert study_origins(start, end + pd.Timedelta(weeks=1))["test"][:-1].equals(test)


def test_full_country_panel_and_training_history(tmp_path):
    source = tmp_path / "data.csv"
    dates = pd.date_range("2020-01-01", "2024-01-07")
    pd.concat([
        pd.DataFrame({
            "code": code, "country": country, "continent": continent,
            "date": dates, "new_cases": 10, "population": 1_000_000,
        })
        for code, country, continent in [
            ("VNM", "Vietnam", "Asia"), ("OWID_KOS", "Kosovo", "Europe"),
            ("OWID_WRL", "World", None),
        ]
    ]).to_csv(source, index=False)
    panel = read_panel(source)
    fold = prepare_fold(panel, "2024-01-07")
    assert set(fold.ledger["code"]) == {"OWID_KOS", "VNM"}
    assert set(fold.issue_regions) == {"OWID_KOS", "VNM"}
    assert fold.training["date"].min() < pd.Timestamp("2021-01-01")
    assert fold.training["date"].max() == pd.Timestamp("2023-12-31")
    early = prepare_fold(panel, "2020-01-01")
    assert early.issue_regions == []
    assert early.ledger["status"].eq("no_source_rows").all()
