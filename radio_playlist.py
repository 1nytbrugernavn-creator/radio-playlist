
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

BLOCKED_ARTISTS = ["abba", "boney m", "phil collins"]
PLAYLIST_NAME = "Radio 100 + MyROCK – Sidste 24 timer"


def fetch_station(station, url, now):
    response = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=30
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    # Saml HTML-teksten, så tid og sang ikke bliver splittet op
    page_text = soup.get_text(" ", strip=True)

    # Find alle klokkeslæt i spillelisten
    times = list(re.finditer(r'(?<!\d)(\d{1,2}):(\d{2})\s*\|', page_text))

    tracks = []
    current_date = now.date()
    previous_minutes = None

    for index, match in enumerate(times):
        hour = int(match.group(1))
        minute = int(match.group(2))

        if hour > 23 or minute > 59:
            continue

        start = match.end()
        end = times[index + 1].start() if index + 1 < len(times) else len(page_text)
        song_text = page_text[start:end].strip()

        # Fjern eventuel tekst efter sidste sang
        song_text = song_text.split("  ", 1)[0].strip()

        if " - " not in song_text:
            continue

        title, artist = song_text.rsplit(" - ", 1)
        title = title.strip()
        artist = artist.strip()

        if not title or not artist:
            continue

        minutes = hour * 60 + minute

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

        if any(blocked in artist.casefold() for blocked in BLOCKED_ARTISTS):
            print(f"Udelukket: {artist} - {title}")
            continue

        tracks.append({
            "title": title,
            "artists": [artist],
            "played": played
        })

    print(f"{station}: {len(tracks)} numre hentet")
    return tracks


def main():
    now = datetime.now(TZ)
    all_tracks = []

    for station, url in STATIONS.items():
        all_tracks.extend(fetch_station(station, url, now))

    unique = {}

    for track in all_tracks:
        key = (
            track["title"].casefold(),
            track["artists"][0].casefold()
        )
        if key not in unique:
            unique[key] = track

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


if __name__ == "__main__":
    main()
