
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

EXCLUDED = {"abba", "boney m", "phil collins"}

PLAYLIST_NAME = "Radio 100 + MyROCK – Sidste 24 timer"


def fetch_station(station, url, now):
    response = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    text = soup.get_text("\n", strip=True)

    # Find tidspunkter og sangtitler i sidens tekst
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    tracks = []
    current_date = now.date()
    previous_minutes = None

    for i, line in enumerate(lines):
        match = re.fullmatch(r"(\d{1,2}):(\d{2})", line)
        if not match:
            continue

        hour, minute = map(int, match.groups())
        minutes = hour * 60 + minute

        # Når listen går fra midnat til aftenen dagen før
        if previous_minutes is not None and minutes > previous_minutes:
            current_date -= timedelta(days=1)

        previous_minutes = minutes

        if i + 1 >= len(lines):
            continue

        song_line = lines[i + 1]

        if " - " not in song_line:
            continue

        title, artist = song_line.rsplit(" - ", 1)
        title = title.strip()
        artist = artist.strip()

        played = datetime.combine(
            current_date,
            datetime.min.time(),
            TZ
        ).replace(hour=hour, minute=minute)

        if now - timedelta(hours=24) <= played <= now:
            tracks.append({
                "title": title,
                "artists": [artist],
                "station": station,
                "played": played
            })

    return tracks


def main():
    now = datetime.now(TZ)
    all_tracks = []

    for station, url in STATIONS.items():
        try:
            tracks = fetch_station(station, url, now)
            all_tracks.extend(tracks)
            print(f"{station}: {len(tracks)} numre fundet")
        except Exception as error:
            print(f"Fejl ved {station}: {error}")
            raise

    filtered = []

    for track in all_tracks:
        artist = track["artists"][0].lower()

        if any(name in artist for name in EXCLUDED):
            continue

        filtered.append(track)

    # Fjern dubletter
    unique = {}
    for track in filtered:
        key = (
            track["title"].lower(),
            track["artists"][0].lower()
        )
        if key not in unique or track["played"] > unique[key]["played"]:
            unique[key] = track

    # Nyeste nummer først
    sorted_tracks = sorted(
        unique.values(),
        key=lambda x: x["played"],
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

    print(f"Færdig: {len(sorted_tracks)} unikke numre")


if __name__ == "__main__":
    main()
