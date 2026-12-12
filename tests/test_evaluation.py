"""Regression cases for posterior totals, scores, and scenario decisions."""

import numpy as np
import pandas as pd
import pytest

from epiwarn.decision import intervention_decisions
from epiwarn.finalize import evaluate_evidence
from epiwarn.evaluate import (
    horizon_totals,
    score_summary,
    summarize_scores,
    summarize_totals,
)


def test_horizon_totals_sum_paths_after_reporting_gap():
    paths = np.zeros((2, 21))
    paths[0, 0] = 999  # The embargo bridge does not enter either target.
    paths[0, 7] = 10
    paths[1, 8] = 10
    paths[0, 15] = 2
    paths[1, 15] = 4
    assert np.array_equal(horizon_totals(paths, 7), [10, 10])
    assert np.array_equal(horizon_totals(paths, 14), [12, 14])
    assert summarize_totals(horizon_totals(paths, 7))["median"] == 10


def test_wis_uses_all_three_interval_scores_and_population():
    forecast = summarize_totals([10, 10])
    score = score_summary(forecast, [2, 3, 3, 3, 3, 3, 3], 200_000, 7)
    assert score["truth_status"] == "scored"
    assert score["observed_total"] == 20
    assert score["absolute_error"] == 10
    assert score["signed_error"] == -10
    assert score["wis"] == pytest.approx(10)
    assert score["wis_per_100k"] == pytest.approx(5)
    assert score["coverage_95"] == 0


def test_zero_target_is_scorable_but_missing_and_invalid_are_distinct():
    forecast = summarize_totals([0, 0, 0])
    zero = score_summary(forecast, [0] * 7, 100_000, 7)
    assert zero["truth_status"] == "scored"
    assert zero["observed_total"] == 0
    assert zero["coverage_50"] == 1
    assert zero["wis"] == 0
    assert score_summary(forecast, [0] * 6, 100_000, 7)["truth_status"] == "pending"
    assert score_summary(forecast, [0] * 6 + [np.nan], 100_000, 7)["truth_status"] == "pending"
    assert score_summary(forecast, [0] * 6 + [-1], 100_000, 7)["truth_status"] == "invalid"
    assert score_summary(forecast, [0] * 6 + [0.5], 100_000, 7)["truth_status"] == "invalid"
    assert score_summary(forecast, [0] * 6 + [np.inf], 100_000, 7)["truth_status"] == "invalid"


def test_decision_uses_cost_horizon_population_and_lower_action_tie_break():
    result = intervention_decisions([30, 30], 100_000, 7, [1.0]).set_index("action")
    assert result.loc["monitor", "expected_utility"] == 0
    assert result.loc["low", "expected_utility"] == pytest.approx(1)
    assert result.loc["high", "expected_utility"] == pytest.approx(-0.5)
    assert result.loc["low", "selected"]
    doubled_horizon = intervention_decisions([30], 100_000, 14, [1.0]).set_index("action")
    assert doubled_horizon.loc["low", "expected_utility"] == pytest.approx(-1)
    tied = intervention_decisions([20], 100_000, 7, [1.0])
    assert tied.loc[tied["selected"], "action"].item() == "monitor"


def test_country_and_horizon_scores_are_macro_averaged():
    rows = []
    for code, horizon, values in [
        ("A", 7, [1, 3]), ("B", 7, [8]), ("A", 14, [10]), ("B", 14, [14])
    ]:
        for value in values:
            rows.append({
                "country_code": code,
                "horizon": horizon,
                "status": "issued",
                "truth_status": "scored",
                "wis_per_100k": value,
            })
    rows.append({
        "country_code": "A", "horizon": 7, "status": "abstained",
        "truth_status": "not_issued", "wis_per_100k": np.nan,
    })
    grouped, totals = summarize_scores(pd.DataFrame(rows))
    assert totals["wis_per_100k_horizon_7"] == 5
    assert totals["wis_per_100k_horizon_14"] == 12
    assert totals["wis_per_100k_primary"] == 8.5
    a7 = grouped.loc[(grouped.country_code == "A") & (grouped.horizon == 7)].iloc[0]
    assert a7["planned"] == 3
    assert a7["issued"] == 2
    assert a7["scored"] == 2


def test_research_release_checks_per_horizon_calibration(tmp_path):
    scores = [
        {
            "split": "test", "country_code": country, "horizon": horizon,
            "status": "issued", "truth_status": "scored",
            "coverage_80": 0.0 if horizon == 14 else 0.8,
        }
        for country in ["A", "B", "C"]
        for horizon in (7, 14)
        for _ in range(5)
    ]
    scores.append({
        "split": "development", "country_code": "A", "horizon": 7,
        "status": "issued", "truth_status": "scored", "coverage_80": 0.0,
    })
    pd.DataFrame(scores).to_csv(tmp_path / "scores.csv", index=False)
    decisions = intervention_decisions([30], 100_000, 7, [1.0])
    decisions["country_code"] = "A"
    decisions["origin"] = "2022-07-03"
    decisions.to_csv(tmp_path / "decisions.csv", index=False)
    pd.DataFrame({
        "overflow_fraction": [0.002],
        "total_21d_above_1e9_fraction": [0.04],
    }).to_csv(tmp_path / "prior_checks.csv", index=False)
    for filename in (
        "regional_forecasts.ipynb", "regional_forecasts.html",
        "calibration.png", "forecasts.png", "sensitivity.png",
        "posterior_checks.csv",
    ):
        (tmp_path / filename).write_text("evidence", encoding="utf-8")
    metadata = {"numerical_gate": "pass", "diagnostics_by_origin": {"date": {"healthy": True}}}
    failures, facts = evaluate_evidence(tmp_path, metadata)
    test_summary = pd.read_csv(tmp_path / "test_summary.csv")
    a7 = test_summary.loc[
        test_summary["country_code"].eq("A") & test_summary["horizon"].eq(7)
    ].iloc[0]
    assert a7["planned"] == 5
    assert a7["coverage_80"] == pytest.approx(0.8)
    assert facts["coverage_80_macro_by_horizon"] == pytest.approx({"7": 0.8, "14": 0.0})
    assert any("14-day" in item and "50%" in item for item in failures)
    assert not any("7-day" in item for item in failures)

    for row in scores:
        row["coverage_80"] = 0.8
    pd.DataFrame(scores).to_csv(tmp_path / "scores.csv", index=False)
    failures, _ = evaluate_evidence(tmp_path, metadata)
    assert failures == []
