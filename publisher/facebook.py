"""Posts new LOCKMAN videos as Reels to the Facebook Page "Lockman ASAP Locksmith Inc".

Free, direct (no Buffer): Meta Graph API with a Page access token that never expires
(made 2026-12-13 from a long-lived user token of the app "Lockman asap locksmith").
Reads content/videos.json; the result is saved on the video as "facebook": post id or "error: ...".
Skipped: drafts and "facebook": "hold". Videos published before START (already posted to the other networks)
are the backlog: at most ONE backlog video a day, oldest first (owner's yes 2026-12-13).
The video file must already be live on the site (Facebook downloads it from the URL), so this runs after deploy.

Needs one secret: FB_PAGE_TOKEN.

Usage:
  python3 -m publisher.facebook --check     # checks the token, posts nothing
  python3 -m publisher.facebook [--dry-run] # post videos not posted yet
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

from publisher import common

GRAPH = "https://graph.facebook.com/v21.0"
RUPLOAD = "https://rupload.facebook.com/video-upload/v21.0"
PAGE_ID = "732971216565819"
VIDEOS_FILE = common.ROOT / "content" / "videos.json"
START = "2026-12-14"
PHONE = "(415) 806-7343"
TAGS = "#SanFrancisco #Locksmith #Lockman #SFLocksmith #LockedOut #BayArea"


class FacebookError(Exception):
    pass


def token():
    t = (os.environ.get("FB_PAGE_TOKEN") or "").strip()
    if not t:
        raise FacebookError("FB_PAGE_TOKEN secret is missing")
    return t


def call(url, params=None, method="POST", headers=None):
    data = urllib.parse.urlencode(params or {}).encode() if method == "POST" else None
    if method == "GET" and params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"User-Agent": "lockman-site/1.0", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as ex:
        body = ex.read()[:400].decode(errors="replace")
        raise FacebookError(f"HTTP {ex.code}: {body}")
    except urllib.error.URLError as ex:
        raise FacebookError(f"connection failed: {ex}")


def check():
    t = token()
    page = call(f"{GRAPH}/{PAGE_ID}", {"fields": "name", "access_token": t}, method="GET")
    dbg = call(f"{GRAPH}/debug_token", {"input_token": t, "access_token": t}, method="GET").get("data", {})
    exp = dbg.get("expires_at", "?")
    print(f"Facebook token works. Page: {page.get('name')} ({PAGE_ID}); "
          f"type {dbg.get('type')}; expires_at {exp} (0 = never); scopes {', '.join(dbg.get('scopes', []))}")


def caption(video):
    return (f"{video['title']}\n\n{video.get('description', '')}\n\n"
            f"Locked out? Call Lockman: {PHONE}\nhttps://lockmanasaplocksmith.com\n\n{TAGS}")


def post_reel(video, video_url, dry_run=False):
    if dry_run:
        print("DRY RUN facebook", video["slug"], video_url)
        return "dry-run"
    t = token()
    start = call(f"{GRAPH}/{PAGE_ID}/video_reels", {"upload_phase": "start", "access_token": t})
    vid = start.get("video_id")
    if not vid:
        raise FacebookError(f"start failed: {start}")
    up = call(f"{RUPLOAD}/{vid}", method="POST",
              headers={"Authorization": f"OAuth {t}", "file_url": video_url})
    if not up.get("success"):
        raise FacebookError(f"upload failed: {up}")
    fin = call(f"{GRAPH}/{PAGE_ID}/video_reels", {
        "upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
        "description": caption(video), "access_token": t})
    if not fin.get("success"):
        raise FacebookError(f"finish failed: {fin}")
    return vid


def today():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")


def due(video):
    state = video.get("facebook")
    if video.get("draft") or state == "hold" or video.get("buffer") == "hold":
        return False
    if state is None:
        return video.get("published_at", "") >= START
    return not state or (state.startswith("error") and state.count("error") < 3)


def backlog(video):
    """Old approved video (already on the other networks) not yet on Facebook."""
    return (video.get("facebook") is None and not video.get("draft")
            and isinstance(video.get("buffer"), dict) and video.get("published_at", "") < START)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    try:
        if args.check:
            check()
            return 0
    except FacebookError as ex:
        print(f"Facebook: FAILED - {ex}")
        return 1
    if common.is_shabbat():
        print("Shabbat: Facebook videos wait until Saturday night.")
        return 0

    cfg = common.load_config()
    videos = json.loads(VIDEOS_FILE.read_text(encoding="utf-8")) if VIDEOS_FILE.exists() else []
    changed = False
    day = today()
    queue = [v for v in videos if due(v)]
    if not any(v.get("facebook_at") == day for v in videos):  # one backlog video a day
        old = sorted((v for v in videos if backlog(v)), key=lambda v: v.get("published_at", ""))
        queue += old[:1]
    for v in queue:
        url = f"{cfg['site_url']}/assets/videos/{v['slug']}.mp4"
        prev = v.get("facebook") or ""
        try:
            v["facebook"] = post_reel(v, url, args.dry_run)
            v["facebook_at"] = day
            print(f"Posted '{v['slug']}' to Facebook")
        except FacebookError as ex:
            v["facebook"] = (prev + " | " if prev else "") + f"error: {str(ex)[:200]}"
            print(f"FAILED '{v['slug']}' on Facebook: {ex}")
        changed = True
    if changed and not args.dry_run:
        VIDEOS_FILE.write_text(json.dumps(videos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
