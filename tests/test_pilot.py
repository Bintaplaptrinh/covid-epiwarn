import numpy as np
import pandas as pd
import pytest
from epiwarn.pilot import CALENDAR, decision_threshold, weekly_events


def test_pilot_calendar():
    assert len(CALENDAR)==22
    assert list(CALENDAR.values()).count("test")==11
    assert all(t.weekday()==6 for t in CALENDAR)
    assert min(CALENDAR)==pd.Timestamp("2022-07-03")
    assert max(CALENDAR)==pd.Timestamp("2022-12-11")
    assert pd.Timestamp("2022-09-25") not in CALENDAR


def test_binary_costs():
    assert decision_threshold(.2)==(.2,True)
    assert decision_threshold(.1999)==(.2,False)
    assert decision_threshold(.35,2,3)==(.4,False)
    with pytest.raises(ValueError):
        decision_threshold(np.nan)


def test_growth_within_draw_and_strict_boundary():
    a=np.zeros((4,14),dtype=int)
    a[:,0]=[0,0,5,5]
    a[:,7]=[0,1,6,7]
    events=weekly_events(a)
    assert events["growth"].tolist()==[False,True,True,True]
    assert events["surge_20"].tolist()==[False,True,False,True]
    with pytest.raises(ValueError):
        weekly_events(np.zeros((2,21)))


def test_pilot_removes_bridge_and_holds_extreme_country(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from epiwarn import pilot

    monkeypatch.setattr(pilot, "OUT", tmp_path)
    f = SimpleNamespace(origin=min(CALENDAR), issue_regions=["VNM", "PHL"])
    file = pilot.path_file("static", f)
    file.parent.mkdir()
    paths = np.ones((8000, 2, 21), dtype=np.int64)
    paths[:, :, :7] = 20
    paths[0, 1, 20] = 1_000_000_001
    diag = dict(finite=True, divergences=0, max_rhat=1.002,
                min_ess_bulk=800, min_ess_tail=950)
    np.savez_compressed(file, paths=paths, issue_regions=f.issue_regions,
                        sha=pilot.SHA, seed=pilot.seed(f), diag=json.dumps(diag))
    targets, info, ok = pilot.load_paths("static", f)
    assert ok.tolist() == [True, False]
    assert info["held_codes"] == "PHL"
    assert targets.shape == (8000, 2, 14)
    assert (targets[:, 0].sum(axis=1) == 14).all()


def test_weekly_paths_exclude_gap_and_preserve_events(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from epiwarn import pilot

    monkeypatch.setattr(pilot, "OUT", tmp_path)
    f = SimpleNamespace(origin=min(CALENDAR), issue_regions=["VNM", "PHL"])
    file = pilot.path_file("dynamic", f)
    file.parent.mkdir()
    paths = np.tile([100, 5, 7], (8000, 2, 1))
    diag = dict(finite=True, divergences=0, max_rhat=1.002,
                min_ess_bulk=800, min_ess_tail=950)
    np.savez_compressed(file, paths=paths, issue_regions=f.issue_regions,
                        sha=pilot.SHA, seed=pilot.seed(f), diag=json.dumps(diag))
    targets, _, ok = pilot.load_paths("dynamic", f)
    assert ok.all()
    assert (pilot.target_total(targets, 7) == 5).all()
    assert (pilot.target_total(targets, 14) == 12).all()
    assert pilot.weekly_events(targets)["surge_20"].all()
