
import json
import re
import requests

from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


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
OUTPUT_FILE = Path("playlist.json")


def fetch_station(station, url, now):
    print(f"\nHenter {station}...")

    response = requests.get(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
            ),
            "Accept-Language": "da-DK,da;q=0.9,en;q=0.8",
        },
        timeout=30
    )

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    # Saml hele sidens tekst uden at være afhængig
    # af hvordan hjemmesiden opdeler HTML-elementerne.
    page_text = soup.get_text(" ", strip=True)

    # Find alle klokkeslæt på siden.
    time_matches = list(
        re.finditer(
            r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)",
            page_text
        )
    )

    tracks = []
    current_date = now.date()
    previous_minutes = None

    for index, match in enumerate(time_matches):

        hour = int(match.group(1))
        minute = int(match.group(2))

        # Teksten mellem dette klokkeslæt og det næste
        start = match.end()

        if index + 1 < len(time_matches):
            end = time_matches[index + 1].start()
        else:
            end = len(page_text)

        song_text = page_text[start:end].strip()

        # Fjern separatorer
        song_text = re.sub(r"^[\s|:]+", "", song_text)
        song_text = song_text.strip()

        # Sanglinjen skal indeholde titel og kunstner
        if " - " not in song_text:
            continue

        title, artist = song_text.rsplit(" - ", 1)

        title = title.strip()
        artist = artist.strip()

        if not title or not artist:
            continue

        # Håndter skift over midnat.
        # Spillelisten vises med nyeste nummer først.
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
        if played < now - timedelta(hours=24):
            continue

        if played > now:
            continue

        # Udeluk kunstnere
        artist_lower = artist.casefold()

        if any(
            blocked in artist_lower
            for blocked in BLOCKED_ARTISTS
        ):
            print(f"Udelukket: {artist} - {title}")
            continue

        tracks.append({
            "title": title,
            "artist": artist,
            "played": played,
            "station": station
        })

    print(f"{station}: {len(tracks)} numre fundet")

    # Vis et par eksempler, så vi kan kontrollere resultatet
    for track in tracks[:3]:
        print(
            f'  {track["played"].strftime("%H:%M")} '
            f'- {track["artist"]} - {track["title"]}'
        )

    return tracks


def main():
    now = datetime.now(TZ)
    all_tracks = []

    for station, url in STATIONS.items():
        try:
            tracks = fetch_station(station, url, now)
            all_tracks.extend(tracks)

        except Exception as error:
            raise RuntimeError(
                f"Fejl ved hentning af {station}: {error}"
            ) from error

    # Beskyt den eksisterende playliste mod tom overskrivning
    if not all_tracks:
        raise RuntimeError(
            "Ingen numre fundet fra Radio 100 eller MyROCK. "
            "Den eksisterende playlist.json er bevaret."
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

    # Sorter nyeste først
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

    # Skriv først når vi har fundet numre
    OUTPUT_FILE.write_text(
        json.dumps(
            output,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("\n------------------------------")
    print("Radio 100 + MyROCK")
    print(f"Radio 100/MyROCK samlet: {len(all_tracks)}")
    print(f"Unikke numre: {len(sorted_tracks)}")
    print("------------------------------")

    print("\nPlaylisten er opdateret.")


if __name__ == "__main__":
    main()
