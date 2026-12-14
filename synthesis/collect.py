"""Cache public historical data and user-authorized audio for the specified laps."""

import json
import re
import time
from datetime import datetime, timedelta

import requests


def save_json(path, url, params=None):
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    for attempt in range(4):
        r = None
        time.sleep(1.15)
        try:
            r = requests.get(url, params=params, timeout=35)
            r.raise_for_status()
            data = r.json()
            if not data:
                raise ValueError(f"Empty data from {url}")
            path.write_text(json.dumps(data), encoding="utf-8")
            return data
        except (requests.RequestException, ValueError):
            if attempt == 3 or getattr(r, "status_code", None) in (401, 403):
                raise
            time.sleep(4 * (attempt + 1))


def timing(row, raw):
    base = "https://api.openf1.org/v1/"
    params = {"session_key": row["session"], "driver_number": row["number"]}
    dest = raw / "timing" / row["id"]
    dest.mkdir(parents=True, exist_ok=True)
    laps = save_json(dest / "laps.json", base + "laps", params)
    lap = next((item for item in laps if item["lap_number"] == row["lap"]), None)
    if not lap or not lap["lap_duration"] or lap["is_pit_out_lap"]:
        raise ValueError(f"Missing or incomplete flying lap for {row['id']}")
    cached = dest / "lap.json"
    if cached.exists() and json.loads(cached.read_text()) != lap:
        raise ValueError("Recording changed. Choose a new source ID or --raw directory.")
    start = datetime.fromisoformat(lap["date_start"])
    end = start + timedelta(seconds=lap["lap_duration"])
    params.update(
        {
            "date>": (start - timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%S"),
            "date<": (end + timedelta(seconds=3)).strftime("%Y-%m-%dT%H:%M:%S"),
        }
    )
    for name in ["car_data", "location"]:
        data = save_json(dest / f"{name}.json", base + name, params)
        assert len(data) > 100
    (dest / "lap.json").write_text(json.dumps(lap, indent=2))
    print(row["id"], row["driver"], lap["lap_number"], lap["lap_duration"], len(data))


def audio(row, raw):
    import yt_dlp

    root = raw / "audio"
    root.mkdir(exist_ok=True)
    if any(
        p.suffix in (".wav", ".m4a", ".webm", ".flac", ".opus", ".mp4")
        for p in root.glob(row["id"] + ".*")
    ):
        return
    opts = {
        "format": row.get("format", "bestaudio"),
        "outtmpl": str(root / (row["id"] + ".%(ext)s")),
        "socket_timeout": 20,
        "retries": 2,
        "noplaylist": True,
        "quiet": True,
        "noprogress": True,
    }
    with yt_dlp.YoutubeDL(opts) as dl:
        meta = dl.extract_info(row["video"], download=True)
        print(row["id"], meta["channel"], meta["duration"], meta["ext"])


def maps(row, raw):
    key, year = row["id"].split("-")[:2]
    (raw / "maps").mkdir(parents=True, exist_ok=True)
    save_json(
        raw / "maps" / (row["id"] + ".json"),
        f"https://api.multiviewer.app/api/v1/circuits/{key}/{year}",
    )


def catalog(path, selected=None):
    sources = json.loads(path.read_text(encoding="utf-8"))
    ids = set()
    tracks = {}
    for r in sources:
        ident = r["id"]
        if not re.fullmatch(r"[0-9]+-[0-9]{4}(-[a-zA-Z0-9_]+)*", ident) or ident in ids:
            raise ValueError(f"Invalid or duplicate source: {ident}")
        ids.add(ident)
        key, year = ident.split("-")[:2]
        if (
            int(year) != r["year"]
            or tracks.setdefault(key, r["track"]) != r["track"]
            or len(set(tracks.values())) != len(tracks)
        ):
            raise ValueError(f"Check circuit key, name and year for {ident}")
        if any(type(r[f]) is not int or r[f] <= 0 for f in ("number", "session", "lap")):
            raise ValueError(f"Check car number, session and lap for {ident}")
    if not sources or (selected and set(selected) - ids):
        raise ValueError("Empty catalog or unknown recording ID")
    return [r for r in sources if not selected or r["id"] in selected]


def collect(kind, sources, raw):
    getter = {"maps": maps, "timing": timing, "audio": audio}[kind]
    failed = []
    for row in sources:
        try:
            getter(row, raw)
        except (ValueError, requests.RequestException, OSError) as exc:
            print(row["id"], str(exc)[:180])
            failed.append(row["id"])
    if failed:
        raise ValueError(f"Incomplete {kind}: {failed}")
