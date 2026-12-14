
import json
import re
import requests

from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


# Dansk tidszone
TZ = ZoneInfo("Europe/Copenhagen")

# Radiostationer
STATIONS = {
    "Radio 100": "https://onlineradiobox.com/dk/radio100/playlist/",
    "MyROCK": "https://onlineradiobox.com/dk/myrock/playlist/",
}

# Kunstnere, der skal udelukkes
BLOCKED_ARTISTS = [
    "abba",
    "boney m",
    "phil collins",
]

PLAYLIST_NAME = "Radio 100 + MyROCK – Sidste 24 timer"

OUTPUT_FILE = Path("playlist.json")


def fetch_station(station, url, now):
    print(f"\nHenter {station}...")

    response = requests.get(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
        },
        timeout=30
    )

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    # Bevar linjeskift mellem elementerne på hjemmesiden
    lines = soup.get_text("\n", strip=True).splitlines()

    tracks = []
    current_date = now.date()
    previous_minutes = None

    for line in lines:
        line = line.strip()

        # Find linjer med klokkeslæt og sangtitel
        match = re.match(
            r"^(\d{1,2}):(\d{2})\s*\|\s*(.+)$",
            line
        )

        if not match:
            continue

        hour = int(match.group(1))
        minute = int(match.group(2))
        song_text = match.group(3).strip()

        if hour > 23 or minute > 59:
            continue

        if " - " not in song_text:
            continue

        # Del titel og kunstner
        title, artist = song_text.rsplit(" - ", 1)

        title = title.strip()
        artist = artist.strip()

        if not title or not artist:
            continue

        # Håndter skift over midnat
        minutes = hour * 60 + minute

        if previous_minutes is not None:
            if minutes > previous_minutes:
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

        # Kun de seneste 24 timer
        if not (now - timedelta(hours=24) <= played <= now):
            continue

        # Udeluk bestemte kunstnere
        artist_lower = artist.casefold()

        if any(blocked in artist_lower for blocked in BLOCKED_ARTISTS):
            print(f"Udelukket: {artist} - {title}")
            continue

        tracks.append({
            "title": title,
            "artist": artist,
            "played": played,
            "station": station
        })

    print(f"{station}: {len(tracks)} numre fundet")

    return tracks


def main():
    now = datetime.now(TZ)
    all_tracks = []

    for station, url in STATIONS.items():
        tracks = fetch_station(station, url, now)
        all_tracks.extend(tracks)

    # Stop hvis der ikke er fundet numre.
    # Den eksisterende playlist.json bevares.
    if not all_tracks:
        raise RuntimeError(
            "Ingen numre fundet fra Radio 100 eller MyROCK. "
            "Den eksisterende playliste er ikke blevet ændret."
        )

    # Fjern dubletter
    unique_tracks = {}

    for track in all_tracks:
        key = (
            track["title"].casefold(),
            track["artist"].casefold()
        )

        if key not in unique_tracks:
            unique_tracks[key] = track
        elif track["played"] > unique_tracks[key]["played"]:
            unique_tracks[key] = track

    # Nyeste numre først
    sorted_tracks = sorted(
        unique_tracks.values(),
        key=lambda track: track["played"],
        reverse=True
    )

    # Soundiiz JSON-format
    output = {
        "title": PLAYLIST_NAME,
        "description": "Radio 100 og MyROCK – seneste 24 timer",
        "tracklist": [
            {
                "title": track["title"],
                "artists": [track["artist"]]
            }
            for track in sorted_tracks
        ]
    }

    OUTPUT_FILE.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("\n------------------------------")
    print(f"Radio 100 + MyROCK")
    print(f"Samlet antal unikke numre: {len(sorted_tracks)}")
    print("------------------------------")

    for track in sorted_tracks:
        print(
            f'{track["played"].strftime("%H:%M")} '
            f'- {track["artist"]} - {track["title"]}'
        )

    print("\nPlaylisten er opdateret.")


if __name__ == "__main__":
    main()
