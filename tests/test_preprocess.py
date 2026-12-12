import numpy as np
import pandas as pd
import pytest

from epiwarn.backtest import get_truth
from epiwarn.preprocess import prepare_fold
from epiwarn.snapshot import COUNTRIES, read_panel


def make_panel():
    dates = pd.date_range("2021-01-01", "2022-07-17", freq="D")
    return pd.concat([
        pd.DataFrame({
            "code": code, "country": name, "date": dates,
            "new_cases": np.full(len(dates), index + 1, dtype=float),
            "population": np.full(len(dates), 1_000_000.0),
            "valid_count": np.ones(len(dates), dtype=bool),
        })
        for index, (code, name) in enumerate(COUNTRIES.items())
    ], ignore_index=True)


def test_fold_uses_only_observations_at_or_before_cutoff():
    panel = make_panel()
    changed = panel.copy()
    changed.loc[changed["date"] > "2022-06-26", "new_cases"] = 99999
    original = prepare_fold(panel, "2022-07-03")
    revised = prepare_fold(changed, "2022-07-03")
    assert original.cutoff == pd.Timestamp("2022-06-26")
    pd.testing.assert_frame_equal(original.training, revised.training)
    for code in original.issue_regions:
        np.testing.assert_array_equal(original.recent_counts[code], revised.recent_counts[code])


def test_weekly_reporting_is_abstained_without_redistributing_counts():
    panel = make_panel()
    mask = (panel["code"] == "VNM") & panel["date"].between("2022-05-02", "2022-06-26")
    panel.loc[mask, "new_cases"] = np.where(panel.loc[mask, "date"].dt.weekday == 6, 7, 0)
    fold = prepare_fold(panel, "2022-07-03")
    assert "VNM" not in fold.issue_regions
    assert fold.ledger.set_index("code").loc["VNM", "status"] == "non_daily_reporting"
    assert "IDN" in fold.issue_regions


def test_truth_requires_each_calendar_day_and_rejects_duplicates():
    panel = make_panel()
    assert get_truth(panel, "VNM", "2022-07-03", 7)["observed"] == 7
    missing = panel.loc[~((panel["code"] == "VNM") & (panel["date"] == "2022-07-12"))]
    assert get_truth(missing, "VNM", "2022-07-03", 7)["status"] == "scored"
    assert get_truth(missing, "VNM", "2022-07-03", 14)["status"] == "missing_dates"
    duplicate = pd.concat([panel, panel.loc[(panel["code"] == "VNM") & (panel["date"] == "2022-07-04")]])
    assert get_truth(duplicate, "VNM", "2022-07-03", 7)["status"] == "invalid_duplicate"


def test_absent_country_abstains_and_conflicting_label_is_rejected(tmp_path):
    panel = make_panel()
    source = tmp_path / "snapshot.csv"
    panel.loc[panel["code"] != "VNM"].to_csv(source, index=False)
    loaded = read_panel(source, countries=COUNTRIES)
    fold = prepare_fold(loaded, "2022-07-03")
    assert "VNM" not in fold.issue_regions
    assert fold.ledger.set_index("code").loc["VNM", "status"] == "no_source_rows"
    assert "IDN" in fold.issue_regions

    outside_cohort = panel.assign(code="FRA", country="France")
    outside_cohort.to_csv(source, index=False)
    empty = read_panel(source, countries=COUNTRIES)
    assert empty.empty
    empty_fold = prepare_fold(empty, "2022-07-03")
    assert empty_fold.issue_regions == []
    assert len(empty_fold.ledger) == len(COUNTRIES)
    assert empty_fold.ledger["status"].eq("no_source_rows").all()

    panel.loc[panel["code"] == "VNM", "country"] = "Wrong label"
    panel.to_csv(source, index=False)
    with pytest.raises(ValueError, match="Unexpected source label for VNM"):
        read_panel(source)
