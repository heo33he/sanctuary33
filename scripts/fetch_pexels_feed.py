#!/usr/bin/env python3
"""
샘터 — 디자이너들의 샘터 : Pexels 자동 수급 스크립트 (GitHub Actions 용)
=========================================================================
Pexels 공식 API 로 고감도 사진·짧은 무음 영상을 받아 feed.json 끝에 더합니다.
  · 사진  https://api.pexels.com/v1/search
  · 영상  https://api.pexels.com/videos/search

API 키
  환경변수 PEXELS_API_KEY 로만 읽습니다. 키는 화면·로그·feed.json 어디에도 쓰지 않습니다.
  (2026-12 기준 Pexels 신규 API 키 발급이 중단되어 있어, 키가 없으면 조용히 건너뜁니다.)

실행
  PEXELS_API_KEY=... python3 scripts/fetch_pexels_feed.py
  python3 scripts/fetch_pexels_feed.py --photos-per-query 2 --videos-per-query 1
"""
from __future__ import annotations

import argparse
import colorsys
import datetime as dt
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FEED = ROOT / "feed.json"
IMG_DIR = ROOT / "assets" / "img"
VID_DIR = ROOT / "assets" / "vid"
API = "https://api.pexels.com"

# v0.2 컬러 큐레이션 — 흑백·어두움 0, 쨍하고 감각적인 색감 위주 (v0.2는 영상 없이 고화질 정지 사진만)
PHOTO_QUERIES = [
    "colorful abstract gradient neon",
    "prism rainbow refraction glass",
    "dichroic glass colorful light",
    "colorful building facade pink blue",
    "turquoise swimming pool water aerial",
    "colorful geometric staircase architecture",
    "colorful ink in water orange blue",
    "neon light abstract colorful",
]
VIDEO_QUERIES = []  # v0.2: 저화질 영상 제외 — 고해상도 정지 사진·명작만

# 제목에 이런 단어가 있으면 뻔한 스톡·흑백·어두운 컷으로 보고 거릅니다.
BORING_WORDS = ("smiling", "smile", "office", "business", "team", "meeting", "laptop", "cheerful",
                "happy", "handshake", "corporate", "people", "woman", "man ", "portrait of",
                "black and white", "grayscale", "monochrome", "dark", "shadow")
GOOD_WORDS = ("colorful", "color", "vibrant", "vivid", "rainbow", "neon", "pink", "blue", "turquoise",
              "gradient", "glass", "prism", "pool", "geometric", "mural", "staircase", "ink", "paint",
              "pastel", "bright", "yellow", "orange", "red")


def log(msg: str) -> None:
    print(f"[pexels-feed] {msg}", flush=True)


def api_get(path: str, params: dict, key: str) -> dict:
    url = f"{API}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "SanctuaryFeedBot/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "SanctuaryFeedBot/0.1"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def palette3(path: Path) -> list[str]:
    """대표 4색 Hex (v0.2 컬러 칩 4개)"""
    im = Image.open(path).convert("RGB")
    im = ImageOps.fit(im, (128, 128), Image.LANCZOS)
    q = im.quantize(colors=24, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = q.getpalette()[:72]
    counts = sorted(q.getcolors(), reverse=True)
    cols = [((pal[i * 3], pal[i * 3 + 1], pal[i * 3 + 2]), cnt) for cnt, i in counts]

    def dist(a, b):
        return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5

    def sat(c):
        return colorsys.rgb_to_hls(c[0] / 255, c[1] / 255, c[2] / 255)[2]

    def lum(c):
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]

    picked = []
    for th in (120, 95, 70, 48):
        for c, _cnt in cols:
            if all(dist(c, p) > th for p in picked):
                picked.append(c)
            if len(picked) == 4:
                break
        if len(picked) == 4:
            break
    for c, _cnt in cols:
        if len(picked) >= 4:
            break
        if all(dist(c, p) > 45 for p in picked):
            picked.append(c)
    vivid = [c for c, _ in cols if sat(c) > 0.45][:6]
    if vivid and picked and max(sat(p) for p in picked) < 0.42:
        cand = vivid[0]
        if all(dist(cand, p) > 40 for p in picked):
            idx = min(range(len(picked)), key=lambda i: min(dist(picked[i], picked[j]) for j in range(len(picked)) if j != i))
            picked[idx] = cand
    while len(picked) < 4:
        picked.append(cols[0][0])
    picked = picked[:4]
    picked.sort(key=lum)
    return ["#%02x%02x%02x" % c for c in picked]


def save_resized(data: bytes, dest: Path, max_side: int = 1700) -> tuple[int, int]:
    im = Image.open(io.BytesIO(data)).convert("RGB")
    im = ImageOps.exif_transpose(im)
    im.thumbnail((max_side, max_side), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "JPEG", quality=86, optimize=True, progressive=True)
    return im.size


def load_feed() -> dict:
    if FEED.exists():
        return json.loads(FEED.read_text(encoding="utf-8"))
    return {"title": "샘터 — SANCTUARY", "version": "0.2", "order": [], "items": []}


def upsert(feed: dict, item: dict) -> None:
    items = feed.setdefault("items", [])
    for i, old in enumerate(items):
        if old.get("id") == item["id"]:
            items[i] = {**old, **item}
            break
    else:
        items.append(item)
    if item["id"] not in feed.setdefault("order", []):
        feed["order"].append(item["id"])
    by_id = {it["id"]: it for it in items}
    feed["order"] = [pid for pid in feed["order"] if pid in by_id] + [
        it["id"] for it in items if it["id"] not in feed["order"]
    ]
    feed["items"] = [by_id[pid] for pid in feed["order"]]


def recount(feed: dict) -> None:
    items = feed.get("items", [])
    feed["counts"] = {
        "total": len(items),
        "photos": sum(1 for i in items if i.get("kind") == "photo"),
        "videos": sum(1 for i in items if i.get("kind") == "video"),
        "artworks": sum(1 for i in items if i.get("kind") == "art"),
    }


def looks_curated(text: str) -> bool:
    t = (text or "").lower()
    if any(w in t for w in BORING_WORDS):
        return False
    return any(w in t for w in GOOD_WORDS)


def add_photo(feed: dict, photo: dict) -> bool:
    pid = photo.get("id")
    src = photo.get("src") or {}
    url = src.get("large2x") or src.get("large") or src.get("original")
    alt = photo.get("alt") or ""
    if not pid or not url or not looks_curated(alt):
        return False
    iid = f"px-{pid}"
    dest = IMG_DIR / f"{iid}.jpg"
    dims = save_resized(http_get(url), dest)
    upsert(feed, {
        "id": iid, "kind": "photo", "source": "pexels",
        "title": alt or "Untitled", "author": photo.get("photographer") or "Unknown",
        "credit": f"{photo.get('photographer') or 'Unknown'} · Pexels",
        "link": photo.get("url"),
        "src": f"assets/img/{iid}.jpg",
        "palette": palette3(dest), "width": dims[0], "height": dims[1],
        "license": "Pexels License",
    })
    log(f"+ photo {iid} · {alt[:60]}")
    return True


def pick_video_file(video: dict) -> dict | None:
    files = [f for f in (video.get("video_files") or []) if f.get("file_type") == "video/mp4" and f.get("link")]
    if not files:
        return None
    def score(f):
        w = f.get("width") or 0
        # 1280~1920 사이에서 가장 작은 hd 를 선호
        return (abs(w - 1280), -(f.get("height") or 0))
    return sorted(files, key=score)[0]


def add_video(feed: dict, video: dict) -> bool:
    vid = video.get("id")
    vf = pick_video_file(video)
    if not vid or not vf:
        return False
    iid = f"px-v-{vid}"
    mp4 = VID_DIR / f"{iid}.mp4"
    poster = VID_DIR / f"{iid}.jpg"
    mp4.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        tmp_path = tmp.name
    try:
        Path(tmp_path).write_bytes(http_get(vf["link"]))
        if shutil.which("ffmpeg"):
            # 무음 · 1280px · 웹 친화 mp4 로 다듬고, 포스터 프레임을 뽑는다
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", tmp_path, "-vf", "scale=1280:-2:flags=lanczos",
                 "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-crf", "25",
                 "-preset", "slow", "-an", "-movflags", "+faststart", str(mp4)],
                check=True,
            )
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-ss", "2", "-i", str(mp4), "-frames:v", "1",
                 "-q:v", "4", str(poster)],
                check=True,
            )
        else:
            shutil.copyfile(tmp_path, mp4)
            pics = video.get("video_pictures") or []
            if pics:
                poster.write_bytes(http_get(pics[0].get("picture")))
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    if not poster.exists():
        return False
    with Image.open(poster) as im:
        w, h = im.size
    upsert(feed, {
        "id": iid, "kind": "video", "source": "pexels",
        "title": (video.get("url") or "").rstrip("/").split("/")[-1].rsplit("-", 1)[0].replace("-", " ").title() or "Film",
        "author": (video.get("user") or {}).get("name") or "Unknown",
        "credit": f"{(video.get('user') or {}).get('name') or 'Unknown'} · Pexels",
        "link": video.get("url"),
        "src": f"assets/vid/{iid}.mp4", "poster": f"assets/vid/{iid}.jpg",
        "palette": palette3(poster), "width": w, "height": h,
        "license": "Pexels License",
    })
    log(f"+ video {iid}")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Pexels → feed.json")
    ap.add_argument("--photos-per-query", type=int, default=1)
    ap.add_argument("--videos-per-query", type=int, default=0)
    args = ap.parse_args()

    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key:
        log("PEXELS_API_KEY 가 없어 건너뜁니다 (Pexels 신규 API 키 발급 중단 중 · 키가 생기면 자동으로 동작합니다).")
        return 0

    feed = load_feed()
    known = {it["id"] for it in feed.get("items", [])}
    added = 0

    for q in PHOTO_QUERIES:
        try:
            res = api_get("/v1/search", {"query": q, "per_page": 15, "orientation": "all"}, key)
        except urllib.error.HTTPError as e:
            log(f"photo query failed ({e.code}): {q}")
            continue
        taken = 0
        for photo in res.get("photos", []):
            if f"px-{photo.get('id')}" in known:
                continue
            try:
                if add_photo(feed, photo):
                    known.add(f"px-{photo.get('id')}")
                    added += 1
                    taken += 1
            except Exception as e:  # noqa: BLE001
                log(f"photo {photo.get('id')} failed: {e}")
            if taken >= args.photos_per_query:
                break
        time.sleep(0.4)

    for q in VIDEO_QUERIES:
        try:
            res = api_get("/videos/search", {"query": q, "per_page": 12}, key)
        except urllib.error.HTTPError as e:
            log(f"video query failed ({e.code}): {q}")
            continue
        taken = 0
        for video in res.get("videos", []):
            if f"px-v-{video.get('id')}" in known:
                continue
            dur = video.get("duration") or 0
            if dur > 60:  # 짧은 루프만
                continue
            try:
                if add_video(feed, video):
                    known.add(f"px-v-{video.get('id')}")
                    added += 1
                    taken += 1
            except Exception as e:  # noqa: BLE001
                log(f"video {video.get('id')} failed: {e}")
            if taken >= args.videos_per_query:
                break
        time.sleep(0.4)

    recount(feed)
    feed["updated"] = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds")
    FEED.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log(f"done: added {added} items · counts {feed['counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
