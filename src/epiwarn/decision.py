"""Illustrative intervention choices from posterior reported-case totals."""

from __future__ import annotations

import numpy as np
import pandas as pd


# Ordered by intervention intensity so an exact tie selects the lower action.
ACTIONS = (
    ("monitor", 0.0, 0.0),
    ("low", 0.10, 2.0),
    ("high", 0.25, 8.0),
)
DEFAULT_COST_MULTIPLIERS = (0.5, 1.0, 2.0)


def intervention_decisions(
    totals,
    population: float,
    horizon: int,
    cost_multipliers=DEFAULT_COST_MULTIPLIERS,
) -> pd.DataFrame:
    """Compute action utilities and choices for a vector of total-count draws.

    Each returned row describes one action for one cost multiplier. Utility
    and its central interval are in case-equivalents per 100,000 people. The
    efficacy and cost values are assumed scenarios, not causal estimates.
    """
    totals = np.asarray(totals, dtype=float)
    if totals.ndim != 1 or totals.size == 0:
        raise ValueError("totals must be a nonempty one-dimensional array")
    if not np.isfinite(totals).all() or (totals < 0).any():
        raise ValueError("totals must be finite and nonnegative")
    if not np.isfinite(population) or population <= 0:
        raise ValueError("population must be finite and positive")
    if not isinstance(horizon, (int, np.integer)) or horizon <= 0:
        raise ValueError("horizon must be a positive integer")
    multipliers = np.asarray(cost_multipliers, dtype=float)
    if multipliers.ndim != 1 or multipliers.size == 0:
        raise ValueError("cost_multipliers must be a nonempty sequence")
    if not np.isfinite(multipliers).all() or (multipliers < 0).any():
        raise ValueError("cost multipliers must be finite and nonnegative")
    if len(np.unique(multipliers)) != len(multipliers):
        raise ValueError("cost multipliers must be unique")

    totals_per_100k = totals * 100_000.0 / population
    rows = []
    for multiplier in multipliers:
        scenario_rows = []
        for action, effectiveness, cost in ACTIONS:
            utility = (
                effectiveness * totals_per_100k
                - multiplier * cost * horizon / 7.0
            )
            lower, upper = np.quantile(utility, [0.025, 0.975])
            scenario_rows.append(
                {
                    "horizon": int(horizon),
                    "action": action,
                    "effectiveness": effectiveness,
                    "cost_per_100k_per_7_days": cost,
                    "cost_multiplier": float(multiplier),
                    "expected_utility": float(utility.mean()),
                    "utility_lower_95": float(lower),
                    "utility_upper_95": float(upper),
                    "selected": False,
                    "utility_unit": "case-equivalents per 100,000",
                }
            )
        best = max(
            range(len(scenario_rows)),
            key=lambda i: scenario_rows[i]["expected_utility"],
        )
        scenario_rows[best]["selected"] = True
        rows.extend(scenario_rows)
    return pd.DataFrame(rows)
