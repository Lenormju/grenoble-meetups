#!/usr/bin/env python3
"""
Generate a LinkedIn carousel for one month (or one ISO week) of Grenoble meetups.

First-time setup (installs Chromium — once):
    uv run --with playwright python3 -m playwright install chromium

Usage:
    uv run --with playwright --with pyyaml --with img2pdf python3 gen_carousel.py --month 2026-10
    uv run --with playwright --with pyyaml --with img2pdf python3 gen_carousel.py --week 2026-W50

Weekly output goes to 2026-W50/, named carousel_semaine_2026_W50_NN.png / .pdf.

Output (next to this script):
    carousel_octobre_2026_01.png  … overview
    carousel_octobre_2026_02.png  … one card per event day
    carousel_octobre_2026.pdf     → upload this to LinkedIn
"""

import argparse
import base64
import calendar as cal_module
from datetime import date, timedelta
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

from meetup_data import (
    DAYS_LONG, DAYS_SHORT, Event, FR_MONTHS,
    format_time, holidays_in, load_events, load_events_between,
    month_label, parse_month, parse_week, week_label,
)

SLIDE_W, SLIDE_H = 1080, 1080

# Shown on a day card when the event has no venue yet. Safe as a blanket rule:
# the carousel is only ever generated for a month that hasn't happened.
LOCATION_TBA = "Lieu annoncé prochainement"

# ── CSS (plain strings — not f-strings, so { } are literal CSS braces) ────────

OVERVIEW_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { width: 1080px; height: 1080px; overflow: hidden; background: #f8fafc;
       display: flex; flex-direction: column; }
.header { background: #2563eb; min-height: 96px; padding: 14px 24px 10px; display: flex; flex-direction: column;
          align-items: center; justify-content: center; flex-shrink: 0; }
.header h1 { color: #fff; font-size: 32px; font-weight: 800; letter-spacing: -.5px;
             text-align: center; white-space: normal; line-height: 1.2; }
.header .url { color: rgba(255,255,255,.7); font-size: 14px; margin-top: 5px; font-weight: 400; }
.dayrow { display: grid; grid-template-columns: repeat(5, 1fr); background: #1d4ed8;
          flex-shrink: 0; height: 40px; }
.dn { color: rgba(255,255,255,.85); font-size: 13px; font-weight: 700;
      display: flex; align-items: center; justify-content: center;
      letter-spacing: .5px; text-transform: uppercase; }
.grid { display: grid; grid-template-columns: repeat(5, 1fr); flex: 1; align-content: start; overflow: hidden; }
.cell { border: 1px solid #e2e8f0; padding: 8px 8px 6px; overflow: hidden; position: relative; min-height: 56px; }
.cell.out { background: #edf0f4; border-color: #e4e8ed; }
.cell.em { background: #f8fafc; }
.cell.em.hol { background: #fff7ed; }
.cell.ev { background: #fff; }
.dn-ev { font-size: 24px; font-weight: 800; color: #1d4ed8; margin-bottom: 8px; line-height: 1; }
.dn-em { font-size: 18px; font-weight: 500; color: #94a3b8; line-height: 1; }
.pill { background: #2563eb; color: #fff; border-radius: 6px; padding: 6px 10px;
        font-size: 16px; font-weight: 600; margin-bottom: 6px;
        white-space: normal; line-height: 1.4; }
.hname { font-size: 11px; color: #d97706; font-weight: 500; margin-top: 3px; }
.flag { position: absolute; top: 6px; right: 6px; font-size: 14px; }
.footer { height: 52px; background: #fff; border-top: 1px solid #e2e8f0;
          display: flex; align-items: center; justify-content: center;
          color: #64748b; font-size: 14px; font-weight: 500; flex-shrink: 0; }
"""

# Week overview: the month grid would give seven 150 px columns for long titles, so a week
# is a list instead — one row per day, busy days growing at the expense of empty ones.
WEEK_CSS = OVERVIEW_CSS + """
.rows { flex: 1; display: flex; flex-direction: column; overflow: hidden; }
.row { flex: 1; display: flex; align-items: center; gap: 24px; padding: 0 28px;
       border-bottom: 1px solid #e2e8f0; background: #fff; }
.row.em { background: #f8fafc; }
.row.em.hol { background: #fff7ed; }
.when { width: 150px; flex-shrink: 0; display: flex; align-items: baseline; gap: 12px; }
.num { font-size: 44px; font-weight: 800; color: #1d4ed8; line-height: 1; }
.dow { font-size: 18px; font-weight: 700; color: #64748b; text-transform: uppercase; letter-spacing: .5px; }
.row.em .num { font-size: 32px; font-weight: 500; color: #94a3b8; }
.row.em .dow { color: #94a3b8; font-weight: 500; }
.pills { flex: 1; display: flex; flex-direction: column; gap: 6px; padding: 8px 0; }
.row .pill { margin-bottom: 0; font-size: 20px; padding: 4px 12px; line-height: 1.3; }
"""

CARD_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { width: 1080px; height: 1080px; overflow: hidden; background: #fff;
       display: flex; flex-direction: column; }
.top { background: #2563eb; height: 58px; display: flex; align-items: center;
       padding: 0 40px; flex-shrink: 0; }
.brand { color: #fff; font-size: 15px; font-weight: 700; }
.slide-n { color: rgba(255,255,255,.6); font-size: 13px; margin-left: auto; font-weight: 500; }
.body { flex: 1; padding: 40px 64px 32px; display: flex; flex-direction: column; }
.day-header { display: flex; align-items: baseline; gap: 32px; margin-bottom: 8px; }
.big-day { font-size: 160px; font-weight: 900; color: #0f172a; line-height: 1;
           letter-spacing: -6px; white-space: nowrap; }
.day-name { font-size: 160px; font-weight: 900; color: #2563eb; line-height: 1;
            letter-spacing: -5px; white-space: nowrap; }
.month-lbl { font-size: 28px; color: #94a3b8; margin-bottom: 36px; }
hr { border: none; border-top: 2px solid #e2e8f0; margin-bottom: 36px; }
.events { flex: 1; display: flex; flex-direction: column; gap: 36px; overflow: hidden; }
.event-card { border-left: 4px solid #2563eb; padding-left: 32px; }
.evt-title { font-size: 44px; font-weight: 700; color: #0f172a; line-height: 1.2; margin-bottom: 12px; }
.evt-meta { font-size: 28px; font-weight: 600; color: #2563eb; margin-bottom: 12px; }
.evt-desc { font-size: 24px; color: #64748b; line-height: 1.5;
            display: -webkit-box; -webkit-line-clamp: 3;
            -webkit-box-orient: vertical; overflow: hidden; }
.bot { background: #f8fafc; border-top: 1px solid #e2e8f0; height: 56px;
       display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.bot span { color: #94a3b8; font-size: 18px; font-weight: 500; }

/* Crowded days: the 160 px header and fixed-size cards fit two events, not three.
   Scale everything down by event count (n3 = 3 events, n4 = 4 or more). */
.n3 .body, .n4 .body { padding-top: 24px; }
.n3 .big-day, .n3 .day-name { font-size: 130px; letter-spacing: -5px; }
.n3 .month-lbl { font-size: 26px; margin-bottom: 22px; }
.n3 hr { margin-bottom: 28px; }
.n3 .events { gap: 30px; }
.n3 .evt-title { font-size: 40px; margin-bottom: 8px; }
.n3 .evt-meta { font-size: 26px; margin-bottom: 8px; }
.n3 .evt-desc { font-size: 22px; -webkit-line-clamp: 2; }
.n4 .big-day, .n4 .day-name { font-size: 80px; letter-spacing: -3px; }
.n4 .month-lbl { font-size: 22px; margin-bottom: 10px; }
.n4 hr { margin-bottom: 14px; }
.n4 .events { gap: 14px; }
.n4 .evt-title { font-size: 30px; margin-bottom: 4px; }
.n4 .evt-meta { font-size: 21px; margin-bottom: 4px; }
.n4 .evt-desc { font-size: 18px; -webkit-line-clamp: 1; }
"""


# ── Font ──────────────────────────────────────────────────────────────────────

def load_font_css() -> str:
    """Embed Ubuntu Sans as base64 so Chromium renders it without network access."""
    font_path = Path("/usr/share/fonts/truetype/ubuntu/UbuntuSans[wdth,wght].ttf")
    if not font_path.exists():
        return "body { font-family: system-ui, sans-serif; }"
    b64 = base64.b64encode(font_path.read_bytes()).decode()
    return (
        "@font-face {"
        " font-family: 'UbuntuSans';"
        f" src: url('data:font/truetype;base64,{b64}') format('truetype');"
        " font-weight: 100 900; }"
        " body { font-family: 'UbuntuSans', system-ui, sans-serif; }"
    )


# ── HTML builders ─────────────────────────────────────────────────────────────

# Slide 1 only, filled by hand for a month when a crowded day overflows its cell
# (reset them for the next month): a title can be shortened, or an event left off
# the grid (it keeps its own day card). Keyed by file stem, e.g. "2026-11-17-temps-et-bugs".
OVERVIEW_SHORT_LABELS: dict[str, str] = {}
OVERVIEW_HIDDEN: set[str] = set()


def overview_html(year: int, month: int, events: list[Event], font_css: str) -> str:
    """Slide 1 — the whole month as a Mon-Fri grid."""
    weeks = cal_module.Calendar(firstweekday=0).monthdayscalendar(year, month)
    holidays = holidays_in(month)

    # A multi-day event shows on every weekday it spans, like the calendar image.
    by_day: dict[int, list[str]] = {}
    for e in events:
        if e.slug in OVERVIEW_HIDDEN:
            continue
        label = OVERVIEW_SHORT_LABELS.get(e.slug, e.title) + e.span_suffix
        for day in e.days_in_month(year, month):
            by_day.setdefault(day, []).append(escape(label))

    day_names_html = "".join(f'<div class="dn">{d}</div>' for d in DAYS_SHORT[:5])

    cell_parts = []
    for week in weeks:
        for col in range(5):
            day = week[col]
            holiday = holidays.get(day)

            if day == 0:
                cell_parts.append('<div class="cell out"></div>')
            elif day in by_day:
                pills = "".join(f'<div class="pill">{t}</div>' for t in by_day[day])
                flag = '<div class="flag">🇫🇷</div>' if holiday else ""
                cell_parts.append(
                    f'<div class="cell ev"><div class="dn-ev">{day}</div>{flag}{pills}</div>'
                )
            else:
                hcls = " hol" if holiday else ""
                hname = f'<div class="hname">{escape(holiday)}</div>' if holiday else ""
                cell_parts.append(
                    f'<div class="cell em{hcls}"><div class="dn-em">{day}</div>{hname}</div>'
                )
    cells_html = "".join(cell_parts)

    return (
        f'<!DOCTYPE html><html><head><meta charset="utf-8">'
        f'<style>{font_css}{OVERVIEW_CSS}</style></head><body>'
        f'<div class="header"><h1>Meetups Grenoble · {month_label(year, month)}</h1>'
        f'<div class="url">grenoble-meetups.fr</div></div>'
        f'<div class="dayrow">{day_names_html}</div>'
        f'<div class="grid">{cells_html}</div>'
        f'<div class="footer">{len(events)} meetups · #grenoble_meetups</div>'
        f'</body></html>'
    )


def week_overview_html(first: date, last: date, events: list[Event], font_css: str) -> str:
    """Slide 1 of a weekly carousel — the seven days of the window, Monday to Sunday."""
    by_day: dict[date, list[str]] = {}
    for e in events:
        for d in e.days_between(first, last):
            by_day.setdefault(d, []).append(escape(e.title + e.span_suffix))

    rows = []
    for i in range((last - first).days + 1):
        d = first + timedelta(days=i)
        holiday = holidays_in(d.month).get(d.day)
        when = (f'<div class="when"><span class="num">{d.day}</span>'
                f'<span class="dow">{DAYS_SHORT[d.weekday()]}</span></div>')
        if d in by_day:
            pills = "".join(f'<div class="pill">{t}</div>' for t in by_day[d])
            rows.append(f'<div class="row ev">{when}<div class="pills">{pills}</div></div>')
        else:
            hcls = " hol" if holiday else ""
            hname = f'<div class="hname">🇫🇷 {escape(holiday)}</div>' if holiday else ""
            rows.append(f'<div class="row em{hcls}">{when}{hname}</div>')

    return (
        f'<!DOCTYPE html><html><head><meta charset="utf-8">'
        f'<style>{font_css}{WEEK_CSS}</style></head><body>'
        f'<div class="header"><h1>Meetups Grenoble · Semaine du {week_label(first, last)}</h1>'
        f'<div class="url">grenoble-meetups.fr</div></div>'
        f'<div class="rows">{"".join(rows)}</div>'
        f'<div class="footer">{len(events)} meetups · #grenoble_meetups</div>'
        f'</body></html>'
    )


def day_card_html(day: date, events: list[Event],
                  slide_num: int, total: int, font_css: str) -> str:
    day_name = DAYS_LONG[day.weekday()]

    event_parts = []
    for e in events:
        bits = []
        if e.is_multi_day:
            bits.append(f"{e.start.day} → {e.end.day} {FR_MONTHS[e.end.month - 1].lower()}")
        bits.append(format_time(e.time))
        bits.append(e.location.get("name") or LOCATION_TBA)
        meta = " · ".join(b for b in bits if b)

        meta_html = f'<div class="evt-meta">{escape(meta)}</div>' if meta else ""
        desc_html = f'<div class="evt-desc">{escape(e.description)}</div>' if e.description else ""
        event_parts.append(
            f'<div class="event-card">'
            f'<div class="evt-title">{escape(e.title)}</div>'
            f'{meta_html}{desc_html}'
            f'</div>'
        )
    events_html = "".join(event_parts)
    density = "n4" if len(events) >= 4 else "n3" if len(events) == 3 else ""

    return (
        f'<!DOCTYPE html><html><head><meta charset="utf-8">'
        f'<style>{font_css}{CARD_CSS}</style></head><body class="{density}">'
        f'<div class="top">'
        f'<div class="brand">Meetups Grenoble · grenoble-meetups.fr</div>'
        f'<div class="slide-n">{slide_num}/{total}</div>'
        f'</div>'
        f'<div class="body">'
        f'<div class="day-header">'
        f'<span class="big-day">{day.day:02d}</span>'
        f'<span class="day-name">{day_name}</span>'
        f'</div>'
        f'<div class="month-lbl">{month_label(day.year, day.month)}</div>'
        f'<hr>'
        f'<div class="events">{events_html}</div>'
        f'</div>'
        f'<div class="bot"><span>#grenoble_meetups</span></div>'
        f'</body></html>'
    )


# ── Main ──────────────────────────────────────────────────────────────────────

def screenshot(page, html: str, path: Path, fit_selector: str | None = None) -> None:
    page.set_content(html, wait_until="load")
    if fit_selector:
        # Fail loudly rather than publish a clipped slide: content taller than the
        # page squeezes the footer, and the container silently hides what overflows it.
        overflow = page.evaluate(
            "(sel) => { const e = document.querySelector(sel);"
            " return Math.max(document.body.scrollHeight - innerHeight,"
            " e.scrollHeight - e.clientHeight); }",
            fit_selector,
        )
        if overflow > 0:
            raise SystemExit(f"{path.name}: content overflows its slide by {overflow}px")
    page.screenshot(path=str(path))


def render_carousel(out: Path, prefix: str, overview: str, overview_fit: str | None,
                    cards: list[tuple[date, list[Event]]], font_css: str) -> None:
    """Screenshot the overview + one card per day, then bundle them into a PDF."""
    out.mkdir(exist_ok=True)
    total = 1 + len(cards)
    png_paths: list[Path] = []

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": SLIDE_W, "height": SLIDE_H})

            p = out / f"{prefix}_01.png"
            screenshot(page, overview, p, fit_selector=overview_fit)
            png_paths.append(p)
            print(f"  ✓ 1/{total}: overview")

            for idx, (day, day_events) in enumerate(cards, 2):
                p = out / f"{prefix}_{idx:02d}.png"
                screenshot(page, day_card_html(day, day_events, idx, total, font_css), p,
                           fit_selector=".events")
                png_paths.append(p)
                print(f"  ✓ {idx}/{total}: {day.day} {month_label(day.year, day.month)}")

            browser.close()

    except Exception as e:
        if "executable" in str(e).lower() or "chromium" in str(e).lower():
            print("\nChromium not found. Run once:")
            print("  uv run --with playwright python3 -m playwright install chromium")
        raise

    import img2pdf
    pdf_path = out / f"{prefix}.pdf"
    pdf_path.write_bytes(img2pdf.convert([str(p) for p in png_paths]))

    print(f"\n✓ {pdf_path.name}  ({total} pages — upload this to LinkedIn)")
    for p in png_paths:
        print(f"  {p.name}")


def cards_by_start(events: list[Event], first: date) -> list[tuple[date, list[Event]]]:
    """
    One card per day that *starts* an event — a multi-day event gets a single card, with
    its span in the meta line, rather than N near-identical slides. An event begun before
    the window (`first`) gets its card on the window's first day.
    """
    by_start: dict[date, list[Event]] = {}
    for e in events:
        by_start.setdefault(max(e.start, first), []).append(e)
    return sorted(by_start.items())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--month", metavar="YYYY-MM", help="month to render, e.g. 2026-10")
    which.add_argument("--week", metavar="YYYY-Www", help="ISO week to render, e.g. 2026-W50")
    args = ap.parse_args()

    print("Reading Hugo content…")
    if args.month:
        year, month = parse_month(args.month)
        first = date(year, month, 1)
        events = load_events(year, month)
        out_name = f"{year:04d}-{month:02d}"
        prefix = f"carousel_{FR_MONTHS[month - 1].lower()}_{year}"
    else:
        first, last = parse_week(args.week)
        events = load_events_between(first, last)
        iso_year, iso_week, _ = first.isocalendar()
        out_name = f"{iso_year:04d}-W{iso_week:02d}"
        prefix = f"carousel_semaine_{iso_year}_W{iso_week:02d}"

    if not events:
        raise SystemExit(f"No events found for {args.month or args.week}")
    cards = cards_by_start(events, first)
    print(f"  → {len(events)} events · {len(cards)} event days · {1 + len(cards)} slides")

    print("Loading font…")
    font_css = load_font_css()

    if args.month:
        overview, overview_fit = overview_html(year, month, events, font_css), None
    else:
        overview, overview_fit = week_overview_html(first, last, events, font_css), ".rows"

    render_carousel(
        out=Path(__file__).parent / out_name,
        prefix=prefix,
        overview=overview,
        overview_fit=overview_fit,
        cards=cards,
        font_css=font_css,
    )


if __name__ == "__main__":
    main()
