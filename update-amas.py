import calendar
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import praw  # pip3 install praw
from googleapiclient.discovery import build  # pip3 install google-api-python-client

from config import (
    subreddit,
    ama_calendar_id,
    ama_section_start,
    ama_section_end,
    ama_table_header,
    ama_table_alignment,
    ama_empty_row,
    google_api_key,
    client_id,
    client_secret,
    user_agent,
    username,
    password,
)

EASTERN = ZoneInfo("America/New_York")
PACIFIC = ZoneInfo("America/Los_Angeles")
UTC = timezone.utc

LIVE_PHRASES = ["ama", "ask us", "ask me"]
COMPLETE_PHRASES = ["complete", "completed", "ended"]


def parse_dt(value):
    """Parse an RFC3339 Google Calendar dateTime into a tz-aware datetime."""
    # fromisoformat only accepts a trailing 'Z' on Python 3.11+; normalize it.
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


def build_ama_rows(reddit):
    """Fetch upcoming AMAs from the public calendar and return formatted rows."""
    service = build("calendar", "v3", developerKey=google_api_key)
    result = (
        service.events()
        .list(
            calendarId=ama_calendar_id,
            maxResults=2500,
            timeZone="UTC",
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )

    # The currently-live AMA, if any, is the subreddit's 2nd sticky.
    try:
        sticky = reddit.subreddit(subreddit).sticky(number=2)
    except Exception:
        sticky = None

    now = datetime.now(UTC)
    rows = []

    for item in result.get("items", []):
        start_raw = item.get("start", {}).get("dateTime")
        end_raw = item.get("end", {}).get("dateTime")
        summary = item.get("summary")
        if not start_raw or not end_raw or not summary:
            continue  # skip all-day or malformed events

        ama_start = parse_dt(start_raw)
        ama_end = parse_dt(end_raw)
        # Keep the AMA visible until the end of the day after it ends.
        ama_end = ama_end.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        if now > ama_end:
            continue

        date = f"{calendar.month_abbr[ama_start.month]} {ama_start.day}"
        game = summary
        dev = item.get("location", "-")

        eastern = ama_start.astimezone(EASTERN).strftime("%-I:%M %p")
        pacific = ama_start.astimezone(PACIFIC).strftime("%-I:%M %p")
        gmt = ama_start.astimezone(UTC).strftime("%-I:%M %p")

        # If this AMA is live and matches the sticky, link the title to the thread.
        if (
            sticky is not None
            and now > ama_start
            and game.lower() in sticky.title.lower()
            and any(phrase in sticky.title.lower() for phrase in LIVE_PHRASES)
        ):
            flair = (sticky.link_flair_text or "").lower()
            if any(phrase in flair for phrase in COMPLETE_PHRASES):
                game = f"[{game}](https://reddit.com/{sticky.id})"
            else:
                game = f"[{game}](https://reddit.com/{sticky.id}#live)"

        rows.append(f"| {date} | {dev} **{game}** *{eastern} ET / {pacific} PT / {gmt} GMT*")

    return rows


def main():
    reddit = praw.Reddit(
        client_id=client_id,
        client_secret=client_secret,
        user_agent=user_agent,
        username=username,
        password=password,
    )

    rows = build_ama_rows(reddit)
    if not rows:
        rows = [ama_empty_row]
    print(f"Notice: Built {len(rows)} AMA row(s)")

    sidebar_wiki = reddit.subreddit(subreddit).wiki["config/sidebar"]
    current_sidebar = sidebar_wiki.content_md
    lines = current_sidebar.split("\n")

    # Locate the AMA block: from the "#AMA Calendar" heading through the archive link.
    start_idx = None
    end_idx = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == ama_section_start:
            start_idx = i
        elif start_idx is not None and stripped.startswith("[Archive of past AMAs]"):
            end_idx = i
            break

    if start_idx is None or end_idx is None:
        print('Warning: Could not find the "#AMA Calendar" section on old Reddit')
        return

    new_section = (
        [ama_section_start, "", ama_table_header, ama_table_alignment]
        + rows
        + [ama_section_end]
    )
    new_sidebar = "\n".join(lines[:start_idx] + new_section + lines[end_idx + 1:])

    if new_sidebar != current_sidebar:
        sidebar_wiki.edit(content=new_sidebar, reason="Updated AMA calendar")
        print('Success: Updated "#AMA Calendar" section on old Reddit')
    else:
        print("Notice: AMA calendar is already up to date on old Reddit")


if __name__ == "__main__":
    main()
