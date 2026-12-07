"""Makes the 16:9 (1920x1080) version of approved videos, for regular YouTube.

For every entry in content/videos.json with "wide": true that is not a draft and has no
assets/videos/<slug>-wide.mp4 yet, renders it with video.formats.wide (the vertical video in the
middle over a blurred copy of itself). Runs after the voice-over, so the wide copy has the voice too.

Usage: python3 -m publisher.widen
"""
import json
import sys

from publisher import common
from video import formats

VIDEOS_FILE = common.ROOT / "content" / "videos.json"
VIDEO_DIR = common.ROOT / "assets" / "videos"


def wide_path(slug):
    return VIDEO_DIR / f"{slug}-wide.mp4"


def main():
    videos = json.loads(VIDEOS_FILE.read_text(encoding="utf-8")) if VIDEOS_FILE.exists() else []
    for v in videos:
        if not v.get("wide") or v.get("draft"):
            continue
        if v.get("narration") and not v.get("narrated"):
            continue  # wait for the voice-over first
        src, out = VIDEO_DIR / f"{v['slug']}.mp4", wide_path(v["slug"])
        if out.exists() or not src.exists():
            continue
        formats.wide(src, out)
        print(f"Wide version made: {out.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
