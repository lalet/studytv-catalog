"""Rebuild the catalog: uv run --no-project --with yt-dlp python study/build_catalog.py [--config ...] [--out ...]"""
import argparse
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def video(e, channel=""):
    return {"vid": e["id"], "title": e["title"], "channel": e.get("channel") or channel,
            "duration_s": int(e["duration"]), "views": e.get("view_count")}


def channel_videos(entries, limit=100):
    """Long-form uploads only, newest first: no Shorts, live or upcoming, or videos under 3 minutes."""
    kept = [e for e in entries if e and e.get("duration") and e["duration"] >= 180
            and "/shorts/" not in (e.get("url") or "")]
    if all(e.get("timestamp") or e.get("upload_date") for e in kept):
        kept.sort(key=lambda e: e.get("timestamp") or int(time.mktime(time.strptime(e["upload_date"], "%Y%m%d"))),
                  reverse=True)
    return kept[:limit]


def build(config, extract, known=None):
    """`extract(entry)` returns yt-dlp's flat info for one playlists.json entry; entries in `known` (by slug) are reused."""
    out = []
    for p in config["playlists"]:
        assert ("id" in p) != ("channel" in p), f"give exactly one of id and channel: {p}"
        if known and (p.get("id") or p["channel"]) in known:
            out.append({**known[p.get("id") or p["channel"]], "track": p["track"], "level": p["level"]})
            continue
        d = extract(p)
        if "channel" in p:
            handle = p["channel"]
            name = d.get("channel") or d.get("uploader") or handle
            videos = [video(e, name) for e in channel_videos(d["entries"])]
            slug, title, channel = handle, name, name
        else:
            channel = d.get("channel") or ""
            videos = [video(e, channel) for e in d["entries"] if e and e.get("duration")]  # drops private/deleted videos
            slug, title = p["id"], d["title"]
        assert videos, f"no playable videos in {slug}"
        out.append({"slug": slug, "track": p["track"], "level": p["level"], "title": title,
                    "channel": channel, "videos": videos})
        print(f"{p['track']:14}{p['level']:13}{len(videos):4}  {title} | {channel}")
    return {"tracks": config["tracks"], "playlists": out}


def without_views(catalog):
    return {**{k: v for k, v in catalog.items() if k != "built"},
            "playlists": [{**p, "videos": [{k: v for k, v in e.items() if k != "views"} for e in p["videos"]]}
                          for p in catalog["playlists"]]}


def write(catalog, out):
    """Leaves `out` untouched when only view counts changed, so a daily rebuild does not commit or change the ETag."""
    if out.exists():
        try:
            if without_views(json.loads(out.read_text())) == without_views(catalog):
                return
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps({**catalog, "built": int(time.time())}, ensure_ascii=False, indent=1))
    os.replace(tmp, out)


def main(argv=None):
    args = argparse.ArgumentParser()
    args.add_argument("--config", type=Path, default=ROOT / "study/playlists.json")
    args.add_argument("--out", type=Path, default=ROOT / "app/src/main/assets/catalog.json")
    args.add_argument("--reuse", action="store_true", help="keep the playlists already in --out, extract only new ones")
    args = args.parse_args(argv)
    from yt_dlp import YoutubeDL

    config = json.loads(args.config.read_text())
    with YoutubeDL({"extract_flat": True, "quiet": True}) as ydl, \
            YoutubeDL({"extract_flat": True, "quiet": True, "playlistend": 300}) as channels:
        def extract(p):
            if "channel" in p:
                return channels.extract_info(f"https://www.youtube.com/{p['channel']}/videos", download=False)
            return ydl.extract_info(f"https://www.youtube.com/playlist?list={p['id']}", download=False)

        known = None
        if args.reuse and args.out.exists():
            known = {p["slug"]: p for p in json.loads(args.out.read_text())["playlists"]}
        catalog = build(config, extract, known)
    write(catalog, args.out)


if __name__ == "__main__":
    main()
