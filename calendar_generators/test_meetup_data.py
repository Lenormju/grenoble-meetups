from datetime import date

import pytest

import meetup_data
from meetup_data import (
    Event, load_events, load_events_between, parse_week, week_label,
)


def write_event(root, month, name, front):
    d = root / month
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(f"---\n{front}\n---\n", encoding="utf-8")


@pytest.fixture
def content(tmp_path, monkeypatch):
    monkeypatch.setattr(meetup_data, "CONTENT_DIR", tmp_path)
    return tmp_path


# ── parse_week ────────────────────────────────────────────────────────────────

def test_parse_week_inside_a_month():
    assert parse_week("2026-W50") == (date(2026, 12, 7), date(2026, 12, 13))


def test_parse_week_straddling_two_months():
    assert parse_week("2026-W49") == (date(2026, 11, 30), date(2026, 12, 6))


def test_parse_week_is_case_insensitive():
    assert parse_week("2026-w50") == parse_week("2026-W50")


@pytest.mark.parametrize("bad", ["2026-50", "2026-W54", "2026-W00", "abc", ""])
def test_parse_week_rejects_malformed_values(bad):
    with pytest.raises(SystemExit):
        parse_week(bad)


# ── week_label ────────────────────────────────────────────────────────────────

def test_week_label_same_month():
    assert week_label(date(2026, 12, 7), date(2026, 12, 13)) == "7 au 13 décembre 2026"


def test_week_label_two_months():
    assert week_label(date(2026, 11, 30), date(2026, 12, 6)) == "30 novembre au 6 décembre 2026"


def test_week_label_two_years():
    assert (week_label(date(2026, 12, 28), date(2027, 1, 3))
            == "28 décembre 2026 au 3 janvier 2027")


# ── Event.days_between ────────────────────────────────────────────────────────

def test_days_between_is_clipped_to_the_window():
    e = Event(slug="x", title="x", start=date(2026, 12, 3), end=date(2026, 12, 9))
    assert e.days_between(date(2026, 12, 7), date(2026, 12, 13)) == [
        date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9),
    ]


# ── load_events_between ───────────────────────────────────────────────────────

def test_window_keeps_only_events_that_overlap_it(content):
    write_event(content, "2026-11", "2026-11-20-before.md",
                'title: "before"\nstartDate: "2026-11-20"')
    write_event(content, "2026-11", "2026-11-30-monday.md",
                'title: "monday"\nstartDate: "2026-11-30"\nstartTime: "19:00"')
    write_event(content, "2026-12", "2026-12-02-wed.md",
                'title: "wed"\nstartDate: "2026-12-02"\nstartTime: "19:00"')
    write_event(content, "2026-12", "2026-12-07-next-week.md",
                'title: "next"\nstartDate: "2026-12-07"')

    events = load_events_between(date(2026, 11, 30), date(2026, 12, 6))

    assert [e.title for e in events] == ["monday", "wed"]


def test_multi_day_event_started_in_the_previous_month_is_included(content):
    write_event(content, "2026-11", "2026-11-29-camp.md",
                'title: "camp"\nstartDate: "2026-11-29"\nendDate: "2026-12-01"')

    events = load_events_between(date(2026, 11, 30), date(2026, 12, 6))

    assert [e.title for e in events] == ["camp"]


def test_cancelled_events_are_excluded(content):
    write_event(content, "2026-12", "2026-12-08-off.md",
                'cancelled: true\ntitle: "off"\nstartDate: "2026-12-08"')

    assert load_events_between(date(2026, 12, 7), date(2026, 12, 13)) == []


def test_events_are_sorted_by_date_then_time_of_day(content):
    write_event(content, "2026-12", "2026-12-09-b.md",
                'title: "b"\nstartDate: "2026-12-09"\nstartTime: "19:00"')
    write_event(content, "2026-12", "2026-12-09-a.md",
                'title: "a"\nstartDate: "2026-12-09"\nstartTime: "midi"')
    write_event(content, "2026-12", "2026-12-08-c.md",
                'title: "c"\nstartDate: "2026-12-08"\nstartTime: "soir"')

    events = load_events_between(date(2026, 12, 7), date(2026, 12, 13))

    assert [e.title for e in events] == ["c", "a", "b"]


def test_missing_month_directory_is_tolerated(content):
    # Week of 28 Dec 2026 → 3 Jan 2027: 2027-01/ does not exist yet.
    write_event(content, "2026-12", "2026-12-29-x.md",
                'title: "x"\nstartDate: "2026-12-29"')

    events = load_events_between(date(2026, 12, 28), date(2027, 1, 3))

    assert [e.title for e in events] == ["x"]


# ── load_events (unchanged behaviour) ─────────────────────────────────────────

def test_load_events_still_filters_by_start_month(content):
    write_event(content, "2026-12", "2026-12-08-in.md",
                'title: "in"\nstartDate: "2026-12-08"')
    write_event(content, "2026-12", "2026-11-30-misfiled.md",
                'title: "misfiled"\nstartDate: "2026-11-30"')

    assert [e.title for e in load_events(2026, 12)] == ["in"]


# ── Front matter delimiter ────────────────────────────────────────────────────

def test_triple_dash_inside_a_url_does_not_end_the_front_matter(content):
    write_event(content, "2026-12", "2026-12-08-pad.md",
                'title: "pad"\nstartDate: "2026-12-08"\n'
                'links:\n  - url: "https://pad.example/tupper-vim---grenoble"')

    assert [e.title for e in load_events(2026, 12)] == ["pad"]
