from datetime import datetime

from seekwise.pipeline import is_due, next_run

SAT_0800 = datetime(2026, 12, 5, 8, 0)   # Saturday
SAT_0700 = datetime(2026, 12, 5, 7, 0)


def test_nothing_runs_until_the_user_picks_a_schedule():
    assert not is_due({"run_time": "07:30"}, None, SAT_0800)
    assert next_run({"run_time": "07:30"}, None, SAT_0800) is None


def test_runs_on_chosen_days_after_the_time_once_a_day():
    p = {"schedule_enabled": True, "run_days": ["Sat"], "run_time": "07:30"}
    assert not is_due(p, None, SAT_0700)
    assert is_due(p, None, SAT_0800)
    assert not is_due(p, "2026-12-05T07:31:00", SAT_0800)
    assert not is_due({**p, "run_days": ["Mon"]}, None, SAT_0800)


def test_next_run_skips_days_not_chosen():
    p = {"schedule_enabled": True, "run_days": ["Mon"], "run_time": "07:30"}
    assert next_run(p, None, SAT_0800) == datetime(2026, 12, 7, 7, 30)
    p2 = {"schedule_enabled": True, "run_days": ["Sat", "Sun"], "run_time": "07:30"}
    assert next_run(p2, "2026-12-05T07:31:00", SAT_0800) == datetime(2026, 12, 6, 7, 30)


def test_mcp_mode_pauses_seekwise_schedule():
    from datetime import datetime
    from seekwise.pipeline import is_due, next_run
    prefs = {"schedule_enabled": True, "run_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "run_time": "07:30"}
    now = datetime(2026, 12, 14, 9, 0)
    assert is_due(prefs, None, now) and next_run(prefs, None, now)
    prefs["ai_mode"] = "mcp"
    assert not is_due(prefs, None, now) and next_run(prefs, None, now) is None
