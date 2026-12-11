"""Checks for tv-pr.yml: `check BASE HEAD ENTRY` saves the one entry a TV pull request appends; `apply ENTRY` appends it to ./playlists.json."""
import json
import re
import sys
from pathlib import Path

PLAYLIST = r"(PL|UU|OL)[A-Za-z0-9_-]{10,62}"
HANDLE = r"@[A-Za-z0-9._-]{3,30}"


def slug(p):
    return p.get("id") or p["channel"]


def same(a, b):
    """Playlist ids are case-sensitive, channel handles are not, as at the gateway."""
    if "id" in b:
        return a.get("id") == b["id"]
    return isinstance(a.get("channel"), str) and a["channel"].lower() == b["channel"].lower()


def added_entry(base, head):
    """The one entry `head` appends to `base`; anything else raises ValueError."""
    if head["tracks"] != base["tracks"] or head["playlists"][:-1] != base["playlists"] \
            or len(head["playlists"]) != len(base["playlists"]) + 1:
        raise ValueError("a TV pull request must append exactly one entry to playlists.json")
    e = head["playlists"][-1]
    playlist = set(e) == {"track", "level", "id"} and isinstance(e["id"], str) and re.fullmatch(PLAYLIST, e["id"])
    channel = set(e) == {"track", "level", "channel"} and isinstance(e["channel"], str) and re.fullmatch(HANDLE, e["channel"])
    if not (playlist or channel) or e["track"] not in {t["id"] for t in head["tracks"]} \
            or e["level"] not in ("beginner", "intermediate", "advanced"):
        raise ValueError(f"not a valid entry: {json.dumps(e)}")
    return e


def append(text, entry):
    """`text` (playlists.json) with `entry` as a new last line, in the file's own style."""
    config = json.loads(text)
    if any(same(p, entry) for p in config["playlists"]):
        raise ValueError(f"{slug(entry)} is already in the catalog")
    body = text.rstrip()
    if not body.endswith("]}"):
        raise ValueError("playlists.json must end with its playlists list")
    out = body[:-2].rstrip() + ",\n" + json.dumps(entry, ensure_ascii=False) + "\n]}\n"
    if json.loads(out)["playlists"] != config["playlists"] + [entry]:
        raise ValueError("playlists.json has an unexpected layout")
    return out


def main(argv):
    try:
        if argv[0] == "check":
            base, head = (json.loads(Path(f).read_text()) for f in argv[1:3])
            Path(argv[3]).write_text(json.dumps(added_entry(base, head)))
        elif argv[0] == "apply":
            Path("playlists.json").write_text(append(Path("playlists.json").read_text(), json.loads(Path(argv[1]).read_text())))
        else:
            raise ValueError(f"unknown command {argv[0]}")
    except (ValueError, KeyError, TypeError) as e:
        print(e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
