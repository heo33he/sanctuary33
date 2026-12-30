# 샘터 — SANCTUARY v0.3

> 색과 빛, 형태와 여백을 **생각 없이 넘겨 보는 디자이너들의 샘터**.
> 메뉴·검색·설명·가격 없이, 한 화면에 한 장면. 로고 · `↻ 셔플` · `♡ 저장` · 작은 테마 점 — 끝.

- 라이브: https://sanctuary33.pages.dev
- GitHub: https://github.com/heo33he/sanctuary33 (매일 05:00 KST 자동 갱신 워크플로 `.github/workflows/update-feed.yml`)
- 구성: **31 장면** (2026-12-30 기준 · 매일 `--discover` 로 1점씩 늘어남) = Pexels 컬러 사진 12 + 미술관 오픈 아카이브 컬러 명작 16(큐레이션 14 + 자동 발견 2: `met-188691` · `met-288537`) + **1080p 컬러 무음 루프 영상 3**
  (Art Institute of Chicago 8 · Cleveland Museum of Art 4 · The Metropolitan Museum of Art 4 · 모두 CC0 / Public Domain)
- **광고 예약 슬롯(AD_SLOT) 4곳** — 장면 8장마다 1곳(8·16·24 뒤) + 컬로폰 위 1곳. 실제 광고 코드 없이 조용한 점선 프레임만.

## v0.3에서 달라진 것 — 칼선명 1080p 컬러 무음 루프 영상 3편

| # | 장면 | 작가 · Pexels | 원본 | 내보내기 | 길이 · 용량 |
|---|------|----------------|------|----------|-------------|
| 1 | Light Reflections on Turquoise Sea Water | Luigi Matta | 2560×1440 · 60fps | 1920×1080 · h264 60fps · crf 22 | 0:10 · 7.8MB |
| 2 | Colorful Ink Mixing in Water | Dan Cristian Pădureț | 3840×2160 · 50fps | 1920×1080 · h264 50fps · crf 22 | 0:13 · 10.3MB |
| 3 | Colorful Abstract Art in Water | StefWithAnF | 1920×1080 · 24fps | 1920×1080 · h264 24fps · crf 22 | 0:14 · 5.2MB |

- 전부 **무음**(`-an`) · `yuv420p` · `+faststart`, **고해상도 포스터**(1920×1080 JPEG)를 `assets/vid/`에 함께 둡니다. 파일당 25MB(CF Pages 제한) 안, 3편 합계 약 23MB.
- `<video muted loop playsinline autoplay preload="metadata" poster="…">` — 16:9 풀스크린 프레임 `object-fit: cover` · 작품별 `object-position`.
- **화면 벗어나면 자동 일시정지** — IntersectionObserver: 프레임이 45% 이상 보이면 재생, 20% 미만으로 벗어나면 `pause()`.
- 프레임 클릭 → 라이트박스에서 **컨트롤 있는 무음 루프**로 크게 보기(일시정지·음소거 재생·전체화면). 닫으면 인라인 재생이 다시 이어집니다.
- `prefers-reduced-motion: reduce` 에서는 자동재생하지 않고 포스터만 보여 줍니다.
- 장면 2번(바다)·13번(잉크)·24번(아크릴)에 배치했습니다. 캡션의 색칩 4개는 각 영상의 첫 프레임에서 뽑은 팔레트, 우상단 작은 `LOOP · 0:10` 뱃지가 영상임을 알려 줍니다.

### v0.2 (이어받은 내용)
- 기본 테마 = 밝은 갤러리 화이트 `#F6F5F1` (우상단 점 토글로 다크 `#0D0D0F`). 포인트 컬러는 Studio&more 풍 일렉트릭 블루 `#0B43ED`.
- 모니터에 꽉 차는 16:9 시네마 프레임 — PC `width: min(94vw, 1600px, 82vh*16/9)` · `aspect-ratio: 16/9` · `object-fit: cover` · 모바일은 `4/5`.
- 라이트박스 · 컬러 칩 4개(호버 Hex 툴팁 · 클릭 복사 + 토스트) · 큰 세리프 인덱스 `01 / 31` · 스크롤 진입 모션.

## 파일

```
index.html            한 화면 = 한 장면 스트림 + 라이트박스(이미지/영상) + AD_SLOT 자리
style.css             라이트(#F6F5F1) · 다크(#0D0D0F) · 16:9 시네마 프레임 · video.clip · LOOP 뱃지 · AD_SLOT
app.js                feed.json → 장면 렌더 · 영상 재생/일시정지(IntersectionObserver) · AD_SLOT(8장마다) · 라이트박스 · 셔플 · ♡ 저장 · Hex 복사
feed.json             장면 목록 (order · items · kind: photo|art|video · palette[4] · pos · credit · link · poster · duration)
favicon.svg           일렉트릭 블루 반달 점 마크
assets/img/           Pexels 컬러 사진 12 (긴 변 1800px)
assets/art/           미술관 원작 14 (긴 변 1600px)
assets/vid/           1080p 무음 루프 영상 3편(mp4) + 포스터 3장(jpg)
assets/fonts/         Cormorant Garamond · Inter · Noto Serif KR 서브셋(로고 두 글자)
scripts/fetch_open_archive.py   미술관 오픈 아카이브 자동 갱신 (키 0개 · CC0 · --discover)
scripts/fetch_pexels_feed.py    Pexels 공식 API 자동 수급 (PEXELS_API_KEY 필요 — 지금은 발급 중단 · 영상 0)
.github/workflows/update-feed.yml   매일 05:00 KST 자동 갱신(--discover) + 커밋 (+선택: Cloudflare Pages 배포)
```

## 자동 갱신 (GitHub Actions)

- 매일 **20:00 UTC = 05:00 KST** `.github/workflows/update-feed.yml` 이 돌아 `python3 scripts/fetch_open_archive.py --discover` 로
  1. 큐레이션 14점의 메타·팔레트를 다시 읽어 검증(CC0/Public Domain)하고
  2. 메트 검색에서 **새 CC0 원작 1점**을 골라 `assets/art/`에 내려받아 `feed.json` `order` 끝에 누적한 뒤
  3. 변경이 있으면 `chore(feed): daily update YYYY-MM-DD` 커밋으로 푸시합니다.
- 수동 실행: `gh workflow run update-feed.yml -R heo33he/sanctuary33` (또는 Actions 탭 → Run workflow).
- **수동 실행 2회 성공(2026-12-30)** — run `52767767446`: `met-188691` «Teapot with Japanese-style flowers» 자동 발견 → 30 장면 / run `52769462826`: `met-288537` «[Two Japanese Men and One Japanese Woman Posing with Flowering Branches]» 자동 발견 + **Cloudflare Pages 프로덕션 자동 배포(`Uploaded 2 files · Deployment complete https://7476caf3.sanctuary33.pages.dev`)** → 31 장면.
- **Cloudflare Pages 자동 배포**(연결됨): 저장소 `Settings → Secrets and variables → Actions` 의 `CLOUDFLARE_API_TOKEN`(권한: Cloudflare Pages:Edit) · `CLOUDFLARE_ACCOUNT_ID` 로 마지막 단계가 사이트 파일만 `_site/`에 모아 `wrangler pages deploy _site --project-name=sanctuary33 --branch=main` 으로 프로덕션을 갱신합니다. 시크릿이 없으면 그 단계는 조용히 건너뜁니다(워크플로는 성공).
- (선택) `PEXELS_API_KEY` 시크릿이 있으면 컬러 사진 1장을 추가로 수급합니다.

```bash
# 로컬에서 직접 실행
python3 scripts/fetch_open_archive.py             # 메타·팔레트(4색) 갱신, 없는 이미지만 내려받기
python3 scripts/fetch_open_archive.py --refresh   # 이미지까지 새로
python3 scripts/fetch_open_archive.py --discover  # 메트 검색에서 새 작품 1점 추가
```

## 출처 · 라이선스

- Photographs & motion — [Pexels](https://www.pexels.com/license/) (Pexels License · 자유 사용, 출처 표기)
  - Luigi Matta — Light Reflections on Turquoise Sea Water (pexels.com/video/light-reflections-on-turquoise-sea-water-13348513)
  - Dan Cristian Pădureț — Colorful Ink Mixing in Water (pexels.com/video/colorful-ink-mixing-in-water-15432087)
  - StefWithAnF — Colorful Abstract Art in Water (pexels.com/video/colorful-abstract-art-in-water-4194960)
- [Art Institute of Chicago API](https://api.artic.edu/docs/) — CC0
- [Cleveland Museum of Art Open Access](https://openaccess-api.clevelandart.org/) — CC0
- [The Metropolitan Museum of Art Open Access](https://collectionapi.metmuseum.org/public/collection/v1/objects/45294) — CC0
- 폰트: Cormorant Garamond · Inter (SIL OFL) · Noto Serif KR 서브셋 (SIL OFL)
