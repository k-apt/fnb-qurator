# MÉNU — F&B 큐레이션 본편 (fnb-curator)

전국 요식업 데이터를 통합해 만든 미식 큐레이션 웹앱. 배포: **https://fnb-curator.web.app** (Firebase Hosting, 프로젝트 `fnb-curator`, Spark 무료)


## 0. 화면 (2026-11-29 v3)

- 메인 = **포지셔닝맵(2번) + 비서 노트(3번)** 2단. 오른쪽 도크의 세 버튼이 **리스트(1)·비교(4)·코스(5)** 를 드로어로 연다(모바일은 하단 필 버튼 → 바텀시트).
- 톤: 딥 네이비 `#162138` 헤더 풀밴드 + 딥 버건디 `#6D1D2A`, `MaruBuri`(제목) + `Pretendard`(본문) + `Instrument Serif`(숫자·라틴). 네모 테두리·라벨 박스 최소화.
- 포지셔닝 축: 기본 `X=리뷰 모수(로그) × Y=감도·큐레이션 지수`, 프리셋 `예산 × 감도`(1인 가격 5구간), `업력 × 인기`(개업연차 × 리뷰). 사분면 분할선은 화면에 보이는 후보 풀의 중앙값.
- 지도에는 **후보 풀**만 찍는다: 큐레이션 신호(미쉐린·블루리본·큐레이션)·감도 45+·리뷰 300+ 중 하나 이상. 전체 매장은 상단 카운터에만 표기.
- 권역 칩: 성수·한남·을지로·강남·잠실·홍대·종로 → 해당 시군구 청크 로드 후 동(洞) 필터(`dongs`).
- 전국 뷰: `data/national_sample.json`(권역별 감도 상위 3 + 랜덤 20, 7,985곳)이 아니라 **`featured.json` 큐레이션 600선**을 쓴다. 표본 파일은 `build/build_national.py`로 재생성 가능하며 현재 화면에서는 쓰지 않는다.

## 1. 데이터 통합 (Entity Resolution)

`build/build_pts.py → build_clusters.py → build_years.py → score.py → build_chunks.py → sido_chunks.py`

| 소스 | 원천 행 | 통합에 쓴 행 | 비고 |
|---|---:|---:|---|
| 카카오맵 요식업 | 829,948 | 612,056 | 영업중(Y)·좌표 보유 |
| 네이버플레이스 전국 | 873,628 | 846,583 | 영업 상태 필터 |
| 다이닝코드 | 621,523 | 621,521 | 좌표 보유 |
| 캐치테이블 | 13,495 | 11,889 | 카카오 교차매칭 좌표 사용 |
| 큐레이션 10선 | 103,192 | 61,897 | 국내·좌표 보유분만 (해외 31,714·좌표없음 6,783·비라틴 상호 1,479 제외) |
| 테이블링 | 4,700 | 4,699 | |
| 미쉐린 2026 | 244 | 244 | 카카오 ID 241곳 매칭 |
| 블루리본 공개분 | 164 | 134 | 다이닝코드 v_rid 매칭 |
| 공정위 프랜차이즈 | 12,344 브랜드 | 9,779 외식 브랜드 | 브랜드명 접두 매칭 + 카카오 brand 필드 |

- 결합 키: 상호 정규화(공백·기호 제거, 소문자) + 0.002° 격자(≈220m). 클러스터 1,243,020곳.
- 2개 이상 출처에서 교차 확인된 매장 626,761곳(50.4%).
- 프랜차이즈 판정 281,089곳 → `프랜차이즈 제외` 기본 ON.
- 업력: 지방행정 인허가 개업일(영업중) 823,875건을 상호+격자로 매칭, 473,230곳에 업력 부여.
- 가격: 캐치테이블·테이블링 실측 14,036곳 + 장르별 중앙값 추정.

### 1-1. 갱신 이력

- **2026-11-27 (최신)**: `fnb_curation10_db/data/curation10_all.parquet` 103,192행(10개 원천, Just OnePick 86,976 · HOTPLE 5,929 · 먹맵 3,504 · 메뉴판닷컴 3,436 등)으로 전수 재빌드. 통합 1,242,211→**1,243,020** (+809), 교차 626,595→**626,761**, 큐레이션 태깅 58,875→**60,103**, 시군구 청크 368→**370** (세종 장군·인천 동구 추가). 미쉐린·블루리본은 원천 동일(311·97).
  - 새 원천의 31,714행은 `sido=해외`(일본) 엔트리로, 국내 bbox(33~39.5N, 124~132E)와 기존 상호 정규화(`[^0-9a-z가-힣]` 제거 시 빈 문자열)에서 자동 제외된다. 또 메뉴판닷컴·다이어리알·뽈레·보그·에스콰이어·레드리본·타임아웃 등 7개 원천 6,783행은 좌표가 없어 통합 대상이 아니다. 따라서 103,192행 중 실제 통합은 61,897행이다.
- 이전: 2026-11-27 오전 99,025행(60,354행 통합) → 통합 1,242,211곳.

## 2. 지표

- 대중성(pop): 플랫폼 리뷰 모수 합산 로그 스케일 + 출처 교차 수.
- 감도(sens) v2: (a) 평점축 = `rating2` 3.85 미만 0 → 4.80 이상 58까지 선형(평점 미상은 3.9 → 3.05) + (b) 큐레이션축 = 미쉐린16·블루리본18·큐레이션목록7·다코(50↑3/65↑6)·캐치(4.5↑5/4.7↑8)·테이블링(4.3↑3/4.6↑6) 합계 최대 55 − 프랜차이즈 10, 0~100 클램프.
  - 이 공식은 라이브 배포본(`work/final2.parquet`, 1,242,211행)을 역산해 복원한 것으로, 재계산 오차 0을 확인하고 `score.py`에 반영했다. 이전 `score.py`의 공식(최대 14 수준)은 라이브와 달라 그대로 쓰면 사분면·감도 필터가 무너진다.
- 예산 모드: 1인 가격 5구간(1만 이하/1~3만/3~6만/6~10만/10만+) × 감도.
- 업력 모드: 개업연차 × 인기.

## 3. 정적 분할

- `public/data/index.json` — 시도→시군구 370개, 건수·중심좌표·큐레이션 수
- `public/data/r{NNN}.json` — 시군구 전수 (감도·리뷰 순), 레코드는 배열 14필드
- `public/data/s{NN}.json` — 시도 상위 2,500곳 (시도 전체 보기용)
- `public/data/featured.json` — 전국 큐레이션 600선(중복 정리 후 595)
- `public/data/stats.json`
- 전체 158MB, 청크 1개 평균 400KB(전송 gzip 시 100~250KB)

## 4. 배포

`firebase.json` + `.firebaserc`(fnb-curator). Cloud Shell에서 `firebase deploy --only hosting -P fnb-curator`.
검증: HTTP 200, 콘솔 에러 0, 실패 요청 0, iPhone 390×844 / 데스크톱 1440px 스크린샷 `final_*.png`.

부분 재배포(빠른 경로): 바뀐 파일만 `tar czf patchN.tar.gz public/index.html public/og-banner.png`로 묶어 Cloud Shell `~/`에 업로드 → `cd ~ && tar xzf patchN.tar.gz -C site && cd site && firebase deploy --only hosting -P fnb-curator`. Cloud Shell 홈의 `~/site`(158MB 청크 포함)가 유지되므로 전체 재업로드는 필요 없다.

전체 재배포: `tar czf fnb_site_full.tar.gz public firebase.json` (~40MB) → `split -b 8M -d -a 2 fnbdata.part` → Cloud Shell 업로드 메뉴로 part00~04를 하나씩 업로드 → `cat fnbdata.part* > fnbdata.tar.gz && md5sum` 대조 → `rm -rf ~/site/public/data && tar xzf fnbdata.tar.gz -C ~/site && cd ~/site && firebase deploy --only hosting -P fnb-curator`.


## 4-2. GitHub Pages 배포 (2026-11-29 추가)

- `main` 브랜치 루트가 곧 사이트다. Pages 설정: Source = `main` / `/` (legacy build).
- 배포 대상 파일: `index.html`, `assets/`, `data/`(index·featured·stats·sido_index·s00~s18·r000~r389·national_sample), `.nojekyll`.
- 갱신: `cp public/index.html index.html` 후 `git add index.html data && git commit && git push` → 1~2분 뒤 `https://k-apt.github.io/fnb-qurator/` 반영. 데이터가 바뀌면 `cp public/data/*.json data/`도 함께.
- `public/`은 Firebase용 원본, 루트 `index.html`·`data/`는 Pages용 사본이다(내용 동일, `.gitignore`에 `public/` 제외).
- QA 하네스: `/qa-mobile.html`(390px iframe 2개) — 모바일 레이아웃 육안 검수용.

## 4-1. OG 공유 배너

- `public/og-banner.png` — 1200×630, 딥 네이비(`#162138`)·딥 버건디(`#6D1D2A`)·에디토리얼 명조. 생성 스크립트 `build/make_og_banner.py`(Pillow, 레이아웃 bbox 자동 검사).
- `public/index.html` `<head>`에 `og:type/url/title/description/image`(+width·height·type·alt), `twitter:card=summary_large_image`, `twitter:image` 메타태그.
- 숫자(1,243,020 / 626,761 / 311 / 370)를 바꿀 때는 히어로 통계와 배너를 함께 갱신한다.

## 5. 알려진 한계

- 상호가 완전히 다르면(예: "우래옥" vs "우래옥 본점") 별도 클러스터로 남는다. 미쉐린 단독 클러스터 47곳은 리뷰 0으로 남아 앱에서 목록 필터로 제외.
- 가격 미상 매장은 장르 중앙값 추정이며 화면에서 "가격 미상"으로 표시.
- 네이버 별점은 12.4만곳만 공개 → 나머지는 카카오·캐치테이블·다이닝코드 평점 사용.

## 5. 2026-11-29 v3.1 — 동·역 필터 + 매장 사진

### 5-1. 동·역 필터
- 권역 칩이나 `시도 → 시군구`를 고르면 그 청크에서 **동(洞) 칩**과 **역(驛) 칩**이 자동으로 만들어진다(`buildDongStrip`·`buildStationStrip`).
  - 동: 청크 레코드의 `dong` 값 집계(공백 포함 값·시도명·5건 미만은 제외), 24개까지 + `＋N` 확장. 다중 선택, `전체`로 해제.
  - 역: `data/stations.json`(전국 도시철도 1,002역, `gosiwon_demand_db/data/station_master.parquet`에서 역명·좌표·노선·일평균승하차 통합) 중 청크 bbox 안 역을 골라 **반경 720m 내 매장 수**로 정렬해 18개까지 노출. 단일 선택.
  - 필터는 기존 조건과 교차한다(권역→동→역→장르→가격→검색). 역·동 조합이 비면 빈 상태 문구로 안내.
  - 매장 상세에는 최근접 역과 거리(`성수역 400m`)를 함께 표시한다.
- 권역 칩을 바꾸면 역 선택은 초기화되고, 동 선택은 그 권역의 동으로 다시 잡힌다.

### 5-2. 매장 사진
- 원천: **다이닝코드** `data/diningcode_all.parquet`의 `image`(621,521곳 전수, `d12zq4w4guyljn.cloudfront.net` 300×300 webp) + **카카오맵 raw** `raw/items_food_*.jsonl`의 `img`(t1.kakaocdn.net만 사용, 네이버 blog 호스트는 리퍼러 403이라 제외).
- 매칭: 상호 정규화 + 0.002° 격자(≈220m, 실제 매칭 거리 150m 이내) — `build/img_match.py` → `build/img_map2.py`.
- 적용 범위: **지역 청크·시도 청크당 상위 200곳(51,502+3,031건)** + **전국 featured 600선 중 546곳**(이 중 291곳은 다이닝코드+카카오 2장 갤러리).
- 레코드 확장: 청크 배열 `[14]=썸네일`, `[15]=원본(다이닝코드 `300_300_` 접두 제거 시 원본 크기)`. featured 객체는 `img`/`ib`/`gal`.
- UI: 비서 노트 카드 64px 썸네일, SELECTED 상세 커버(206px)·2장 갤러리, 비교 카드 상단 이미지, 코스 단계 62px 썸네일, 리스트 34px 썸네일. 모두 `loading="lazy"` + `onerror` 시 첫 글자 모노그램으로 대체(깨진 아이콘 없음).
- 핫링크 검증: CloudFront·t1.kakaocdn은 외부 리퍼러에서 200, `public/data` 총량 167MB(이전 158MB).

### 5-3. 검수
- `qa_local.py` : 로컬 http.server + Playwright(헤드리스)로 1440/390 검수. 실행 시 `LD_LIBRARY_PATH=/workspace/chromedeps/usr/lib/x86_64-linux-gnu`.
- 검수 항목: 콘솔 에러 0·4xx 0, 노트/리스트/비교/코스 이미지 `naturalWidth>0`, 동·역 필터 전환, 권역 전환 시 역 초기화, 모바일 가로 스크롤 없음(`scrollWidth=390`).
- 스크린샷: `qa_shots/final-*.png`, `qa_shots/live-*.png`.
