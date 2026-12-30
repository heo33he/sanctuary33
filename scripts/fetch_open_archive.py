#!/usr/bin/env python3
"""
샘터 — 디자이너들의 샘터 : 세계 미술관 오픈 아카이브 수집 스크립트
=====================================================================
API 키 0개. 100% 무료·퍼블릭 도메인(CC0) 공개 API만 사용합니다.

  · Cleveland Museum of Art Open Access API  (CC0, 키 없음)
      https://openaccess-api.clevelandart.org/api/artworks/{id}
  · The Metropolitan Museum of Art Open Access  (CC0, 키 없음)
      https://collectionapi.metmuseum.org/public/collection/v1/objects/{id}
  · Art Institute of Chicago API  (CC0, 키 없음)
      https://api.artic.edu/api/v1/artworks/{id}
      이미지: https://www.artic.edu/iiif/2/{image_id}/full/843,/0/default.jpg
      (IIIF 서버가 요청 IP를 allowlist로 막는 경우 403 → 경고 후 건너뜀)

하는 일
  1. CURATED 목록의 작품 메타데이터를 새로 읽고 라이선스(CC0/PD)를 확인
  2. 이미지가 없거나 --refresh 이면 내려받아 assets/art/{id}.jpg 로 저장(긴 변 1600px)
  3. 대표 4색 Hex 팔레트 추출 (Pillow)
  4. feed.json 의 해당 아이템을 갱신 (기존 순서 유지, 새 작품은 끝에 추가)

실행
  python3 scripts/fetch_open_archive.py            # 매일 자동 갱신용
  python3 scripts/fetch_open_archive.py --refresh  # 이미지까지 다시 받기
  python3 scripts/fetch_open_archive.py --discover # (선택) 메트 검색에서 새 작품 1점 추가
"""
from __future__ import annotations

import argparse
import colorsys
import datetime as dt
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FEED = ROOT / "feed.json"
ART_DIR = ROOT / "assets" / "art"
UA = "SanctuaryArchiveBot/0.1 (personal design archive; python-urllib)"
AIC_UA = "SanctuaryArchiveBot/0.1 (personal design archive)"
TIMEOUT = 60

# ── 큐레이션 v0.2: 색채가 살아 있는 작품들 (모두 CC0 / Public Domain) ──────
# Cleveland Museum of Art (Open Access, CC0) — 몬드리안 · 클레 · 모네 · 세잔
CMA_CURATED = [
    ("cma-143278", 143278),  # Piet Mondrian, Composition with Red, Yellow, and Blue (1927)
    ("cma-156571", 156571),  # Paul Klee, God of War (1937)
    ("cma-125234", 125234),  # Claude Monet, Low Tide at Pourville, near Dieppe (1882)
    ("cma-135185", 135185),  # Paul Cezanne, Mount Sainte-Victoire (c. 1904)
]
# The Metropolitan Museum of Art (Open Access, CC0) — 히로시게 우키요에 2점
MET_CURATED = [
    ("met-45294", 45294),    # Utagawa Hiroshige, Twilight Moon at Ryōgoku Bridge
    ("met-56906", 56906),    # Utagawa Hiroshige, Station Thirty-Eight: Fujikawa (ca. 1833–34)
]
# Art Institute of Chicago (CC0) — 칸딘스키 · 르누아르 · 고갱 · 반 고흐 · 호쿠사이 · 세잔
# (IIIF 이미지가 allowlist 로 막혀 있으면 자동으로 건너뜁니다)
AIC_CURATED = [
    ("aic-8987", 8987),      # Vasily Kandinsky, Painting with Green Center (1913)
    ("aic-8991", 8991),      # Vasily Kandinsky, Improvisation No. 30 (Cannons) (1913)
    ("aic-8983", 8983),      # Vasily Kandinsky, Painting with Troika (1911)
    ("aic-16617", 16617),    # Pierre-Auguste Renoir, Chrysanthemums (1881–82)
    ("aic-27943", 27943),    # Paul Gauguin, Mahana no atua (Day of the God) (1894)
    ("aic-28560", 28560),    # Vincent van Gogh, The Bedroom (1889)
    ("aic-89503", 89503),    # Katsushika Hokusai, Under the Wave off Kanagawa (1830/33)
    ("aic-65811", 65811),    # Paul Cezanne, The Plate of Apples (c. 1877)
]

# --discover : 메트 검색으로 새 작품 1점을 보태고 싶을 때 쓰는 키워드
MET_DISCOVER_QUERIES = [
    "Kandinsky", "color woodblock print", "stained glass", "Tiffany window",
    "Japanese print flowers", "poster color", "Fauvism", "Bauhaus",
]


# ── 공통 유틸 ───────────────────────────────────────────────────────────────
def log(msg: str) -> None:
    print(f"[open-archive] {msg}", flush=True)


def http_get(url: str, headers: dict | None = None) -> bytes:
    h = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read()


def http_json(url: str, headers: dict | None = None):
    raw = http_get(url, headers)
    return json.loads(raw.decode("utf-8"))


def palette3(path: Path) -> list[str]:
    """대표 4색 Hex (v0.2 컬러 칩 4개). 색이 하나로 뭉치는 이미지는 명도 단계로 보완한다."""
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

    picked: list[tuple[int, int, int]] = []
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


def save_resized(data: bytes, dest: Path, max_side: int = 1600) -> tuple[int, int]:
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
    # 깨진 순서 정리: order 에 없는 아이템은 뒤에 붙이고, 없는 id 는 뺀다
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


def clean(s: str | None) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s


# ── Cleveland Museum of Art ────────────────────────────────────────────────
def fetch_cma(item_id: str, obj_id: int, refresh: bool) -> dict | None:
    rec = http_json(f"https://openaccess-api.clevelandart.org/api/artworks/{obj_id}")["data"]
    if rec.get("share_license_status") != "CC0":
        log(f"skip {item_id}: license {rec.get('share_license_status')}")
        return None
    images = rec.get("images") or {}
    url = (images.get("print") or images.get("web") or {}).get("url")
    if not url:
        log(f"skip {item_id}: no image")
        return None
    dest = ART_DIR / f"{item_id}.jpg"
    if refresh or not dest.exists():
        dims = save_resized(http_get(url), dest)
        log(f"saved {dest.name} {dims}")
    with Image.open(dest) as im:
        w, h = im.size
    creators = rec.get("creators") or []
    author = clean(creators[0].get("description", "").split("(")[0]) if creators else "Unknown"
    date = clean(rec.get("creation_date"))
    credit = f"{author} · Cleveland Museum of Art · {date}" if date else f"{author} · Cleveland Museum of Art"
    return {
        "id": item_id,
        "kind": "art",
        "source": "cleveland",
        "title": clean(rec.get("title")),
        "author": author,
        "credit": credit,
        "link": rec.get("url") or f"https://clevelandart.org/art/{rec.get('accession_number')}",
        "src": f"assets/art/{item_id}.jpg",
        "palette": palette3(dest),
        "width": w,
        "height": h,
        "license": "CC0 · Cleveland Museum of Art Open Access",
        "medium": clean(rec.get("technique")),
        "date": date,
    }


# ── The Metropolitan Museum of Art ─────────────────────────────────────────
def fetch_met(item_id: str, obj_id: int, refresh: bool) -> dict | None:
    rec = http_json(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{obj_id}")
    if not rec.get("isPublicDomain"):
        log(f"skip {item_id}: not public domain")
        return None
    url = rec.get("primaryImage") or rec.get("primaryImageSmall")
    if not url:
        log(f"skip {item_id}: no image")
        return None
    dest = ART_DIR / f"{item_id}.jpg"
    if refresh or not dest.exists():
        dims = save_resized(http_get(url), dest)
        log(f"saved {dest.name} {dims}")
    with Image.open(dest) as im:
        w, h = im.size
    author = clean(rec.get("artistDisplayName")) or clean(rec.get("culture")) or "Unknown"
    date = clean(rec.get("objectDate"))
    credit = f"{author} · The Metropolitan Museum of Art · {date}" if date else f"{author} · The Metropolitan Museum of Art"
    return {
        "id": item_id,
        "kind": "art",
        "source": "met",
        "title": clean(rec.get("title")),
        "author": author,
        "credit": credit,
        "link": rec.get("objectURL") or f"https://www.metmuseum.org/art/collection/search/{obj_id}",
        "src": f"assets/art/{item_id}.jpg",
        "palette": palette3(dest),
        "width": w,
        "height": h,
        "license": "CC0 · The Met Open Access",
        "medium": clean(rec.get("medium")),
        "date": date,
    }


# ── Art Institute of Chicago ───────────────────────────────────────────────
def fetch_aic(item_id: str, obj_id: int, refresh: bool) -> dict | None:
    fields = "id,title,artist_title,artist_display,date_display,medium_display,image_id,is_public_domain"
    rec = http_json(
        f"https://api.artic.edu/api/v1/artworks/{obj_id}?fields={fields}",
        {"AIC-User-Agent": AIC_UA},
    )["data"]
    if not rec.get("is_public_domain") or not rec.get("image_id"):
        log(f"skip {item_id}: not PD or no image")
        return None
    url = f"https://www.artic.edu/iiif/2/{rec['image_id']}/full/1686,/0/default.jpg"
    dest = ART_DIR / f"{item_id}.jpg"
    if refresh or not dest.exists():
        try:
            dims = save_resized(http_get(url, {"AIC-User-Agent": AIC_UA}), dest)
            log(f"saved {dest.name} {dims}")
        except urllib.error.HTTPError as e:
            log(f"skip {item_id}: IIIF HTTP {e.code} ({e.reason})")
            return None
    with Image.open(dest) as im:
        w, h = im.size
    author = clean(rec.get("artist_title")) or "Unknown"
    date = clean(rec.get("date_display"))
    credit = f"{author} · Art Institute of Chicago · {date}" if date else f"{author} · Art Institute of Chicago"
    return {
        "id": item_id,
        "kind": "art",
        "source": "aic",
        "title": clean(rec.get("title")),
        "author": author,
        "credit": credit,
        "link": f"https://www.artic.edu/artworks/{obj_id}",
        "src": f"assets/art/{item_id}.jpg",
        "palette": palette3(dest),
        "width": w,
        "height": h,
        "license": "CC0 · Art Institute of Chicago",
        "medium": clean(rec.get("medium_display")),
        "date": date,
    }


# ── 선택: 메트 검색에서 새 작품 하나 추가 ─────────────────────────────────
def discover_met(feed: dict, done: set[str]) -> int:
    q = MET_DISCOVER_QUERIES[dt.date.today().toordinal() % len(MET_DISCOVER_QUERIES)]
    log(f"discover: {q}")
    try:
        res = http_json(
            "https://collectionapi.metmuseum.org/public/collection/v1.1/search?"
            + urllib.parse.urlencode({"q": q, "limit": 12, "offset": 0})
        )
    except Exception as e:  # noqa: BLE001
        log(f"discover failed: {e}")
        return 0
    for oid in (res.get("objectIDs") or [])[:12]:
        iid = f"met-{oid}"
        if iid in done:
            continue
        try:
            item = fetch_met(iid, oid, refresh=False)
        except Exception as e:  # noqa: BLE001
            log(f"discover {oid} failed: {e}")
            continue
        time.sleep(0.3)
        if item and item.get("date"):
            upsert(feed, item)
            log(f"discovered {iid}: {item['title']}")
            return 1
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="세계 미술관 오픈 아카이브 → feed.json")
    ap.add_argument("--refresh", action="store_true", help="이미지도 다시 받기")
    ap.add_argument("--discover", action="store_true", help="메트 검색에서 새 작품 1점 추가")
    args = ap.parse_args()

    ART_DIR.mkdir(parents=True, exist_ok=True)
    feed = load_feed()
    done = {it["id"] for it in feed.get("items", [])}
    added, failed = 0, []

    for fn, curated, label in (
        (fetch_cma, CMA_CURATED, "CMA"),
        (fetch_met, MET_CURATED, "MET"),
        (fetch_aic, AIC_CURATED, "AIC"),
    ):
        for item_id, obj_id in curated:
            try:
                item = fn(item_id, obj_id, args.refresh)
                if item:
                    upsert(feed, item)
                    added += 1
            except Exception as e:  # noqa: BLE001
                failed.append(f"{item_id}: {e}")
                log(f"error {item_id}: {e}")
            time.sleep(0.25)

    if args.discover:
        added += discover_met(feed, done)

    recount(feed)
    feed["updated"] = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds")
    FEED.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    log(f"done: refreshed {added} museum items · counts {feed['counts']}")
    if failed:
        log(f"warnings: {len(failed)} skipped/failed → {'; '.join(failed[:5])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
