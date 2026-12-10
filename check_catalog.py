"""Validate a catalog against its playlists config; by default the bundled one against study/playlists.json."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
args = argparse.ArgumentParser()
args.add_argument("--config", type=Path, default=ROOT / "study/playlists.json")
args.add_argument("--catalog", type=Path, default=ROOT / "app/src/main/assets/catalog.json")
args = args.parse_args()
config = json.loads(args.config.read_text())
catalog = json.loads(args.catalog.read_text())
tracks = {t["id"] for t in config["tracks"]}

assert catalog["tracks"] == config["tracks"], "catalog is stale: rerun build_catalog.py"
assert {t["id"] for t in config["tracks"] if t["core"]} == {"dsa", "system-design", "ai"}
for p in config["playlists"]:
    assert ("id" in p) != ("channel" in p), f"give exactly one of id and channel: {p}"
assert [p["slug"] for p in catalog["playlists"]] == [p.get("id") or p["channel"] for p in config["playlists"]], "catalog is stale"
assert {p["track"] for p in catalog["playlists"]} == tracks, "a path is empty or unknown"

# the app's Catalog.parse rejects all of these, so a catalog that fails them would never reach a TV
def integer(x, bits):
    return type(x) is int and -2 ** (bits - 1) <= x < 2 ** (bits - 1)


def optional(p, key, check):
    return key not in p or check(p[key])


assert isinstance(catalog["tracks"], list) and catalog["tracks"], "no tracks"
for t in catalog["tracks"]:
    assert isinstance(t["id"], str) and isinstance(t["name"], str) and type(t["core"]) is bool, t
track_ids = [t["id"] for t in catalog["tracks"]]
assert len(set(track_ids)) == len(track_ids), "duplicate track"
slugs = [p["slug"] for p in catalog["playlists"]]
assert len(set(slugs)) == len(slugs), "duplicate playlist"
assert optional(catalog, "built", lambda b: integer(b, 64)), "built must be unix seconds"
for p in catalog["playlists"]:
    assert all(isinstance(p[k], str) for k in ("slug", "track", "title")), p.get("slug")
    assert optional(p, "channel", lambda c: isinstance(c, str)), p["slug"]
    assert p["level"] in ("beginner", "intermediate", "advanced") and isinstance(p["videos"], list) and p["videos"], p["slug"]
    for v in p["videos"]:
        assert isinstance(v["vid"], str) and re.fullmatch(r"[\w-]{11}", v["vid"]), v
        assert isinstance(v["title"], str) and v["title"] and optional(v, "channel", lambda c: isinstance(c, str)), v
        assert integer(v["duration_s"], 32) and v["duration_s"] > 0, v
        assert optional(v, "views", lambda n: n is None or integer(n, 64)), v
print("catalog ok")
