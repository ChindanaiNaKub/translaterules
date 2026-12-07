import sys
sys.path.insert(0, "src")
import importlib.util
spec = importlib.util.spec_from_file_location("temp", "src/engine/temporal.py")
temp = importlib.util.module_from_spec(spec); spec.loader.exec_module(temp)


def _ev(start, end, **kw):
    return {"start": start, "end": end, **kw}


def test_rolling_sum_uses_window():
    events = [
        _ev("2026-01-01T00:00", "2026-01-02T00:00", fdp_hours=10),
        _ev("2026-01-05T00:00", "2026-01-05T06:00", fdp_hours=5),
    ]
    # 48h windows: the first event is out of range for the second window.
    assert temp.rolling_sum(events, "fdp_hours", 48, 10)["max_sum"] == 10
    assert temp.rolling_sum(events, "fdp_hours", 48, 9)["ok"] is False
    assert temp.rolling_sum(events, "fdp_hours", 48, 10)["ok"] is True


def test_rolling_sum_empty_is_ok():
    r = temp.rolling_sum([], "fdp_hours", 168, 60)
    assert r["ok"] is True and r["max_sum"] == 0


def test_min_rest_immediate_uses_latest_block():
    blocks = [
        _ev("2026-01-01T00:00", "2026-01-02T12:00"),  # 36h
        _ev("2026-01-03T00:00", "2026-01-03T08:00"),  # 8h, latest
    ]
    r = temp.min_rest_gap(blocks, 10, 0)
    assert r["ok"] is False
    assert r["evaluated_block"]["duration_hours"] == 8


def test_min_rest_within_window_needs_one_qualifying_block():
    blocks = [
        _ev("2026-01-01T00:00", "2026-01-02T06:00"),  # 30h
        _ev("2026-01-02T20:00", "2026-01-03T04:00"),  # 8h
    ]
    assert temp.min_rest_gap(blocks, 30, 168)["ok"] is True


def test_min_rest_anchor_excludes_outside_window():
    blocks = [_ev("2026-01-01T00:00", "2026-01-02T06:00")]
    assert temp.min_rest_gap(blocks, 30, 168, anchor="2026-01-20T00:00")["ok"] is False


def test_min_rest_empty_fails():
    assert temp.min_rest_gap([], 30, 168)["ok"] is False
