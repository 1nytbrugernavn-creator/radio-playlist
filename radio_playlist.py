
import json
import re
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

TZ = ZoneInfo("Europe/Copenhagen")

STATIONS = {
    "Radio 100": "https://onlineradiobox.com/dk/radio100/playlist/",
    "MyROCK": "https://onlineradiobox.com/dk/myrock/playlist/",
}

BLOCKED_ARTISTS = [
    "abba",
    "boney m",
    "phil collins",
]

PLAYLIST_NAME = "Radio 100 + MyROCK – Sidste 24 timer"


def is_blocked(artist, full_line):
    text = (artist + " " + full_line).casefold()
    return any(name in text for name in BLOCKED_ARTISTS)


def fetch_station(station, url, now):
    response = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    lines = soup.get_text("\n", strip=True).splitlines()

    tracks = []
    current_date = now.date()
    previous_minutes = None

    for line in lines:
        line = line.strip()

        # Eksempel: 18:03 | Sangtitel - Kunstner
        match = re.match(
            r"^(\d{1,2}):(\d{2})\s*\|\s*(.+?)\s+-\s+(.+?)$",
            line
        )

        if not match:
            continue

        hour = int(match.group(1))
        minute = int(match.group(2))
        title = match.group(3).strip()
        artist = match.group(4).strip()

        if hour > 23 or minute > 59:
            continue

        minutes = hour * 60 + minute

        # Listen går fra nyere til ældre.
        # Når klokkeslættet stiger, er vi gået en dag tilbage.
        if previous_minutes is not None and minutes > previous_minutes:
            current_date -= timedelta(days=1)

        previous_minutes = minutes

        played = datetime(
            current_date.year,
            current_date.month,
            current_date.day,
            hour,
            minute,
            tzinfo=TZ
        )

        if not (now - timedelta(hours=24) <= played <= now):
            continue

        if is_blocked(artist, line):
            print(f"Udelukket: {artist} - {title}")
            continue

        tracks.append({
            "title": title,
            "artists": [artist],
            "station": station,
            "played": played
        })

    print(f"{station}: {len(tracks)} numre hentet")
    return tracks


def main():
    now = datetime.now(TZ)
    all_tracks = []

    for station, url in STATIONS.items():
        tracks = fetch_station(station, url, now)
        all_tracks.extend(tracks)

    # Fjern dubletter
    unique = {}

    for track in all_tracks:
        key = (
            track["title"].casefold(),
            track["artists"][0].casefold()
        )

        if key not in unique:
            unique[key] = track

    # Nyeste numre først
    sorted_tracks = sorted(
        unique.values(),
        key=lambda track: track["played"],
        reverse=True
    )

    output = {
        "title": PLAYLIST_NAME,
        "description": "Radio 100 og MyROCK – seneste 24 timer",
        "tracklist": [
            {
                "title": track["title"],
                "artists": track["artists"]
            }
            for track in sorted_tracks
        ]
    }

    Path("playlist.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"Samlet antal unikke numre: {len(sorted_tracks)}")
    print("Playlisten er opdateret.")


if __name__ == "__main__":
    main()
