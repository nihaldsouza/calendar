import calendar
import urllib.request
from datetime import date, datetime, timedelta, timezone

# Matches the region already configured on the community "Simple Calendar"
# plugin this replaces, so behavior stays consistent.
REGION = "CA-BC"


def _nth_sunday(year, month, n):
    d = date(year, month, 1)
    first_sunday = d + timedelta(days=(6 - d.weekday()) % 7)
    return first_sunday + timedelta(weeks=n - 1)


# BC dropped seasonal clock changes: clocks sprang forward for the last time
# on 2026-03-08 and stay on year-round "Pacific Time" (UTC-7) from then on —
# they did not fall back on 2026-11-01. Before that switch, the old US/Canada
# DST rules (second Sunday of March 2am -> first Sunday of November 2am
# local) apply. Computed directly instead of via zoneinfo, since the
# production sandbox's tzdata may predate BC's change.
BC_PERMANENT_PT_START_UTC = datetime(2026, 3, 8, 10, tzinfo=timezone.utc)


def _is_pacific_dst(dt_utc):
    if dt_utc >= BC_PERMANENT_PT_START_UTC:
        return True
    year = dt_utc.year
    dst_start_date = _nth_sunday(year, 3, 2)
    dst_end_date = _nth_sunday(year, 11, 1)
    dst_start = datetime(dst_start_date.year, dst_start_date.month, dst_start_date.day, 10, tzinfo=timezone.utc)
    dst_end = datetime(dst_end_date.year, dst_end_date.month, dst_end_date.day, 9, tzinfo=timezone.utc)
    return dst_start <= dt_utc < dst_end


def utc_to_pacific(dt_utc):
    return dt_utc + timedelta(hours=-7 if _is_pacific_dst(dt_utc) else -8)


def pacific_today():
    # The serverless runner's system clock is UTC, not the device's Pacific
    # time zone — using date.today() directly flips the calendar to
    # "tomorrow" as soon as it's midnight UTC (~5pm Pacific), hours before
    # local midnight.
    return utc_to_pacific(datetime.now(timezone.utc)).date()


# Text size in the item list is fixed (no shrink-to-fit), so instead the
# rendered line count is capped to what actually fits in the list area.
# Each date badge is one line, plus one more line per item name on that
# date — a date with two sessions (e.g. Sprint + Qualifying) costs an
# extra line just like a date with two holidays would. Despite the
# different layouts (stacked under the grid in full/half_vertical, beside
# it in half_horizontal), the available list height works out the same —
# half_horizontal's box is only half the device height, offsetting its
# side-by-side layout advantage. Tuned by rendering dense fixture data
# locally via trmnlp and counting rows before overflow.
MAX_LIST_LINES = 12


# 2026 F1 qualifying, sprint qualifying, sprint, and race sessions (no
# practice), stored in UTC and converted to Vancouver time at render via
# utc_to_pacific — source: f1calendar.com/timezone/Etc-UTC.
F1_2026_SESSIONS_UTC = [
    ("2026-03-07T05:00", "Australian Qualifying"),
    ("2026-03-08T04:00", "Australian Grand Prix"),
    ("2026-03-13T07:30", "Chinese Sprint Qualifying"),
    ("2026-03-14T03:00", "Chinese Sprint"),
    ("2026-03-14T07:00", "Chinese Qualifying"),
    ("2026-03-15T07:00", "Chinese Grand Prix"),
    ("2026-03-28T06:00", "Japanese Qualifying"),
    ("2026-03-29T06:00", "Japanese Grand Prix"),
    ("2026-05-01T21:30", "Miami Sprint Qualifying"),
    ("2026-05-02T17:00", "Miami Sprint"),
    ("2026-05-02T21:00", "Miami Qualifying"),
    ("2026-05-03T18:00", "Miami Grand Prix"),
    ("2026-05-22T21:30", "Canadian Sprint Qualifying"),
    ("2026-05-23T17:00", "Canadian Sprint"),
    ("2026-05-23T21:00", "Canadian Qualifying"),
    ("2026-05-24T21:00", "Canadian Grand Prix"),
    ("2026-06-06T15:00", "Monaco Qualifying"),
    ("2026-06-07T14:00", "Monaco Grand Prix"),
    ("2026-06-13T15:00", "Barcelona Qualifying"),
    ("2026-06-14T14:00", "Barcelona Grand Prix"),
    ("2026-06-27T15:00", "Austrian Qualifying"),
    ("2026-06-28T14:00", "Austrian Grand Prix"),
    ("2026-07-03T16:30", "British Sprint Qualifying"),
    ("2026-07-04T12:00", "British Sprint"),
    ("2026-07-04T16:00", "British Qualifying"),
    ("2026-07-05T15:00", "British Grand Prix"),
    ("2026-07-18T15:00", "Belgian Qualifying"),
    ("2026-07-19T14:00", "Belgian Grand Prix"),
    ("2026-07-25T15:00", "Hungarian Qualifying"),
    ("2026-07-26T14:00", "Hungarian Grand Prix"),
    ("2026-08-21T15:30", "Dutch Sprint Qualifying"),
    ("2026-08-22T11:00", "Dutch Sprint"),
    ("2026-08-22T15:00", "Dutch Qualifying"),
    ("2026-08-23T14:00", "Dutch Grand Prix"),
    ("2026-09-05T15:00", "Italian Qualifying"),
    ("2026-09-06T14:00", "Italian Grand Prix"),
    ("2026-09-12T15:00", "Spanish Qualifying"),
    ("2026-09-13T14:00", "Spanish Grand Prix"),
    ("2026-09-25T13:00", "Azerbaijan Qualifying"),
    ("2026-09-26T12:00", "Azerbaijan Grand Prix"),
    ("2026-10-03T10:00", "Bahrain Qualifying"),
    ("2026-10-04T08:00", "Bahrain Grand Prix"),
    ("2026-10-09T13:30", "Singapore Sprint Qualifying"),
    ("2026-10-10T10:00", "Singapore Sprint"),
    ("2026-10-10T14:00", "Singapore Qualifying"),
    ("2026-10-11T13:00", "Singapore Grand Prix"),
    ("2026-10-24T22:00", "United States Qualifying"),
    ("2026-10-25T20:00", "United States Grand Prix"),
    ("2026-10-31T21:00", "Mexico City Qualifying"),
    ("2026-11-01T20:00", "Mexico City Grand Prix"),
    ("2026-11-07T18:00", "Brazilian Qualifying"),
    ("2026-11-08T17:00", "Brazilian Grand Prix"),
    ("2026-11-21T04:00", "Las Vegas Qualifying"),
    ("2026-11-22T04:00", "Las Vegas Grand Prix"),
    ("2026-11-28T18:00", "Qatar Qualifying"),
    ("2026-11-29T16:00", "Qatar Grand Prix"),
    ("2026-12-05T14:00", "Abu Dhabi Qualifying"),
    ("2026-12-06T13:00", "Abu Dhabi Grand Prix"),
]


def is_relevant(holiday):
    if holiday.get("global"):
        return True
    counties = holiday.get("counties") or []
    return REGION in counties


# Grid cells are ~60px wide — a full name like "National Day for Truth and
# Reconciliation" wraps across several lines and blows out that week's row
# height. Curated short forms read better than a blind word-truncation
# (e.g. "BC Day" instead of just "British").
HOLIDAY_ABBREVIATIONS = {
    "New Year's Day": "New Year's",
    "Family Day": "Family",
    "Good Friday": "Good Fri.",
    "Victoria Day": "Victoria",
    "Canada Day": "Canada",
    "British Columbia Day": "BC Day",
    "Labour Day": "Labour",
    "National Day for Truth and Reconciliation": "Reconcil.",
    "Thanksgiving": "Thanksgiv.",
    "Remembrance Day": "Remembr.",
    "Christmas Day": "Christmas",
    "Boxing Day": "Boxing",
    "Easter Monday": "Easter",
}


def short_holiday_label(name, max_len=9):
    if name in HOLIDAY_ABBREVIATIONS:
        return HOLIDAY_ABBREVIATIONS[name]
    first_word = name.split(" ", 1)[0]
    if len(first_word) <= max_len:
        return first_word
    return first_word[: max_len - 1] + "…"


# Longest line in the upcoming-items list is the half_horizontal layout's
# list column (~504px wide at text--large) — measured directly against the
# rendered container in Chrome (getBoundingClientRect), not assumed. Budget
# is a conservative character count under that width (leaves margin for
# render-engine font differences), not a pixel-accurate fit.
NAME_MAX_LEN = 38


def truncate_at_word(text, max_len=NAME_MAX_LEN):
    if len(text) <= max_len:
        return text
    return text[:max_len].rsplit(" ", 1)[0] + "…"


def build_weeks(year, month, items_by_date):
    cal = calendar.Calendar(firstweekday=0)  # Monday-first, matches the old view
    today = pacific_today()
    weeks = []
    for week in cal.monthdatescalendar(year, month):
        row = []
        for d in week:
            iso = d.strftime("%Y-%m-%d")
            names = items_by_date.get(iso, [])
            is_holiday = bool(names)
            row.append(
                {
                    "day": d.day,
                    "in_month": d.month == month,
                    "is_today": d == today,
                    "is_holiday": is_holiday,
                    "holiday_short": short_holiday_label(names[0]) if is_holiday else None,
                    # Sunday is the configured weekly rest day (matches the
                    # old plugin's "weekly holiday day" setting) — Saturday
                    # renders as a normal day, only Sunday + holidays dim.
                    "is_dim": d.weekday() == 6 or is_holiday,
                }
            )
        weeks.append(row)
    return weeks


def unfold_ics_lines(text):
    # RFC 5545: a line starting with a space or tab is a continuation of the
    # previous line and must be joined without the leading whitespace.
    lines = text.replace("\r\n", "\n").split("\n")
    unfolded = []
    for line in lines:
        if line[:1] in (" ", "\t") and unfolded:
            unfolded[-1] += line[1:]
        else:
            unfolded.append(line)
    return unfolded


def unescape_ics_text(value):
    return (
        value.replace("\\n", " ")
        .replace("\\N", " ")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
    )


def parse_ics_datetime(value):
    # Returns (date, (hour, minute) or None for all-day, is_utc). Google
    # exports timed events either as floating/TZID-local wall time (already
    # matches the calendar owner's Pacific time — no conversion needed) or
    # as UTC with a trailing "Z" (needs conversion via utc_to_pacific).
    is_utc = value.endswith("Z")
    core = value[:-1] if is_utc else value
    d = date(int(core[0:4]), int(core[4:6]), int(core[6:8]))
    if "T" not in core:
        return d, None, False
    time_part = core.split("T", 1)[1]
    return d, (int(time_part[0:2]), int(time_part[2:4])), is_utc


def pacific_datetime_parts(d, time_part, is_utc):
    # Resolves a parsed ICS (date, time, is_utc) triple to the Pacific
    # (date, hour, minute) actually shown on the device.
    if time_part is None:
        return d, None
    if not is_utc:
        return d, time_part
    dt_utc = datetime(d.year, d.month, d.day, time_part[0], time_part[1], tzinfo=timezone.utc)
    dt_pacific = utc_to_pacific(dt_utc)
    return dt_pacific.date(), (dt_pacific.hour, dt_pacific.minute)


def format_time_range(start, end):
    start_hour, start_min = start
    start_period = "am" if start_hour < 12 else "pm"
    start_h12 = start_hour % 12 or 12
    start_label = f"{start_h12}:{start_min:02d}"
    if end is None:
        return f"{start_label}{start_period}"
    end_hour, end_min = end
    end_period = "am" if end_hour < 12 else "pm"
    end_h12 = end_hour % 12 or 12
    end_label = f"{end_h12}:{end_min:02d}{end_period}"
    if start_period == end_period:
        return f"{start_label}-{end_label}"
    return f"{start_label}{start_period}-{end_label}"


def expand_rrule(start, freq, interval, window_end):
    # Handles the recurrence patterns realistic for a personal/family
    # calendar (yearly birthdays, weekly standing plans). COUNT/UNTIL/BYDAY
    # aren't parsed — recurrences just run to the window edge.
    occurrences = []
    current = start
    guard = 0
    while current <= window_end and guard < 800:
        guard += 1
        if current >= start:
            occurrences.append(current)
        if freq == "YEARLY":
            try:
                current = current.replace(year=current.year + interval)
            except ValueError:  # Feb 29 in a non-leap year
                current = current.replace(year=current.year + interval, day=28)
        elif freq == "MONTHLY":
            month_index = current.month - 1 + interval
            year = current.year + month_index // 12
            month = month_index % 12 + 1
            day = min(current.day, calendar.monthrange(year, month)[1])
            current = date(year, month, day)
        elif freq == "WEEKLY":
            current = current + timedelta(weeks=interval)
        elif freq == "DAILY":
            current = current + timedelta(days=interval)
        else:
            break
    return occurrences


def parse_ics_events(ics_text, window_start, window_end):
    events = []
    lines = unfold_ics_lines(ics_text)
    in_event = False
    dtstart_raw = None
    dtend_raw = None
    summary = None
    rrule = None
    for line in lines:
        if line.startswith("BEGIN:VEVENT"):
            in_event, dtstart_raw, dtend_raw, summary, rrule = True, None, None, None, None
            continue
        if line.startswith("END:VEVENT"):
            if dtstart_raw:
                title = unescape_ics_text(summary) if summary else "(untitled)"
                start_date, start_time, start_is_utc = parse_ics_datetime(dtstart_raw)
                dtstart, dtstart_time = pacific_datetime_parts(start_date, start_time, start_is_utc)
                end_time = None
                if dtend_raw:
                    end_date, end_time_raw, end_is_utc = parse_ics_datetime(dtend_raw)
                    _, end_time = pacific_datetime_parts(end_date, end_time_raw, end_is_utc)
                label = format_time_range(dtstart_time, end_time) + " " + title if dtstart_time else title
                if rrule:
                    freq = rrule.get("FREQ", "")
                    interval = int(rrule.get("INTERVAL", "1"))
                    for occ in expand_rrule(dtstart, freq, interval, window_end):
                        if window_start <= occ <= window_end:
                            events.append({"date": occ.isoformat(), "name": label})
                elif window_start <= dtstart <= window_end:
                    events.append({"date": dtstart.isoformat(), "name": label})
            in_event = False
            continue
        if not in_event or ":" not in line:
            continue
        key, _, value = line.partition(":")
        prop = key.split(";", 1)[0]
        if prop == "DTSTART":
            dtstart_raw = value
        elif prop == "DTEND":
            dtend_raw = value
        elif prop == "SUMMARY":
            summary = value
        elif prop == "RRULE":
            rrule = dict(part.split("=", 1) for part in value.split(";") if "=" in part)
    return events


def fetch_ics_events(ics_url, window_start, window_end):
    if not ics_url:
        return []
    try:
        body = urllib.request.urlopen(ics_url, timeout=10).read().decode("utf-8", errors="replace")
        return parse_ics_events(body, window_start, window_end)
    except Exception:
        # A transient fetch/parse failure shouldn't take down the holiday
        # calendar — just show holidays until the next successful refresh.
        return []


def run(input):
    today = pacific_today()
    # trmnlp's local dev server wraps an array-root polling response as
    # {"data": [...]}; some production responses pass the raw array directly.
    raw_holidays = input["data"] if isinstance(input, dict) else input
    holidays = [h for h in raw_holidays if is_relevant(h)]
    # A date can carry more than one relevant holiday (e.g. a national and a
    # regional one falling on the same day), so each date maps to a list.
    items_by_date = {}
    for h in holidays:
        items_by_date.setdefault(h["date"], []).append(h["localName"])

    custom_fields = (
        input.get("trmnl", {}).get("plugin_settings", {}).get("custom_fields_values", {})
        if isinstance(input, dict)
        else {}
    )
    ics_url = custom_fields.get("gcal_ics_url")
    window_start = date(today.year, 1, 1)
    window_end = date(today.year + 1, 12, 31)
    for ev in fetch_ics_events(ics_url, window_start, window_end):
        items_by_date.setdefault(ev["date"], []).append(ev["name"])

    for f1_utc, f1_name in F1_2026_SESSIONS_UTC:
        f1_dt = utc_to_pacific(datetime.fromisoformat(f1_utc).replace(tzinfo=timezone.utc))
        label = format_time_range((f1_dt.hour, f1_dt.minute), None) + " " + f1_name
        items_by_date.setdefault(f1_dt.date().isoformat(), []).append(label)

    weeks = build_weeks(today.year, today.month, items_by_date)

    # Chronological, future-only (today included), spanning any month —
    # each date contributes one badge line plus one line per item name, at
    # a fixed text size, so the count that fits is capped per layout rather
    # than shrinking the font to squeeze more in.
    upcoming_items = sorted(
        (
            {"date": d, "names": [truncate_at_word(n) for n in names]}
            for d, names in items_by_date.items()
            if d >= today.isoformat()
        ),
        key=lambda h: h["date"],
    )
    for h in upcoming_items:
        h["short_date"] = date.fromisoformat(h["date"]).strftime("%b %-d (%A)")

    shown_items = []
    lines_used = 0
    for h in upcoming_items:
        lines_used += 1 + len(h["names"])
        if lines_used > MAX_LIST_LINES:
            break
        shown_items.append(h)

    return {
        "month_label": today.strftime("%B").upper(),
        "month_short": today.strftime("%b").upper(),
        "year": today.year,
        "weekday_labels": ["M", "T", "W", "T", "F", "S", "S"],
        "weeks": weeks,
        "upcoming_items": shown_items,
    }
