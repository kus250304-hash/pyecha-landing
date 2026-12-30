#!/usr/bin/env python3
"""우리 구·시군 쪽이 네이버 웹문서 검색에 보이는지 날마다 보기 (2026-12-23 병한님 "1" — 약관 안에서 다시 켬).

왜: 12월 초 강릉시 쪽이 네이버 검색에서 안 보이게 됐는데(대신 강원 시·도 쪽이 보임) 3주 동안 몰랐다. 서치어드바이저에는
페이지별 숫자가 없고, 방문 끊김 검사(naver_page_watch.py)는 2주쯤 지나야 잡는다. "어느 지역 검색에 우리 어느 쪽이 몇 번째로
나오는지"를 날마다 자동으로 볼 수 있는 정식 길은 네이버 공식 검색 API 뿐이다.
예전 것(naver_rank.py, 11/11 끔)은 다른 사이트 이름까지 저장소에 쌓아서 약관에 걸렸다. 이 스크립트는 그 선 안에서만 돈다.
(2026-12-30 바로잡음: 여기에 "10월에는 이것으로 2번째를 봤다"고 적었던 것은 틀렸다 — 그 숫자는 우리 쪽이 아니라 다른 사이트
 자리였다. 10월 기록에는 휴대폰 화면에서 웹사이트 칸 맨 위였던 쪽이 이 API 로는 30번째 밖이었던 일이 있다. 곧 이 API 의 순서는
 휴대폰 화면과 다르고, 같은 API 끼리 날짜를 견줄 때만 뜻이 있다.)

약관(NAVER API HUB 검색 API 특약 2.3·2.4 — docs/naver-rank.md 맨 위, 2026-11-13 읽음)에 맞춘 것
  - 받은 결과에서 **우리 사이트 줄만** 남기고 나머지는 그 자리에서 버린다. 다른 사이트 이름·순서는 어디에도 적지 않는다.
  - 기록은 **PC 안 한 파일**(저장소 밖, 기본 C:\\Users\\<사용자>\\naver_own_rank.json)에만, **KEEP_DAYS 일 치만**. 쓸 때마다 지난 날을 지운다.
  - **저장소(공개)에는 아무것도 쓰지 않는다.** 지역 이름이 든 줄은 화면에만 낸다(PC 낮 작업이 병한님 달력의 일정 하나에만 옮기고,
    그 일정도 21일 지나면 지운다 — docs/pc-case-import-prompt.md 15단계).
  - 이 기록을 AI 학습이나 남에게 주는 데 쓰지 않는다.

  python scripts/naver_own_rank.py            조회 → PC 파일에 오늘 치 적기 → 보고 출력
  python scripts/naver_own_rank.py --dry      조회만(파일에 안 적음)
  python scripts/naver_own_rank.py --show     조회 없이, 적혀 있는 마지막 날 보고만

- 열쇠: 저장소 밖 naver_search.env(naver_rank.ENV 와 같은 파일). 값은 출력·기록하지 않는다. 없으면 한 줄만 내고 끝낸다.
- 검색어: 구·시군 쪽마다 "{이름}폐차"·"{이름}폐차장"(naver_rank.web_names 규칙, 일반구는 시 이름으로 묶어 한 번만).
- 한계: 웹문서 검색 API 30번째까지만 본다. 휴대폰 통합검색 화면(광고·지도·블로그 칸)과 다르다. 우리 쪽이 여기 안 보여도
  실제 화면에는 보일 수 있고 그 반대도 있다 — "달라진 곳"을 고르는 데 쓰고, 고른 곳은 병한님 휴대폰 캡처로 확인한다.
- 종료 코드는 늘 0 이다(PC 낮 작업을 막지 않는다).
- 2026-12-30 더한 줄(모두 달력에만 나간다): ① 자리 나눔(1~5·6~10·11~20·21~30번째에 몇 곳) ② 기록 첫 이틀과 최근 이틀 견줌 —
  하루 사이로는 안 잡히는 "서서히 밀린 곳"(12월 말 강릉시: 날마다 한두 계단씩이라 "달라진 곳"에 한 번도 안 걸림)
  ③ 검색 많은 TOP_N 곳의 오늘 자리(문의가 가장 많이 걸린 곳) ④ 부르는 이름으로 물은 곳(AKA — 새 구 이름 대신 손님이 치는 이름)
  ⑤ 실제 방문(GA4)과 맞대 보기 — 이 API 에 보이는 것과 손님이 실제로 들어오는 것이 얼마나 겹치는지 ⑥ 방문이 크게 준 곳의 자리.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
KEEP_DAYS = 20        # 약관은 이력 조회용 보관을 21일까지 허용 — 하루 여유를 둔다
BIG_MOVE = 10         # 이만큼 넘게 오르내리면 "크게 움직임"
EDGE = 20             # 어제 이 순서 안에 있던 쪽이 오늘 안 보일 때만 "사라짐"(21~30번째는 30번째 밖으로 드나드는 흔들림이 잦다)
LIST_CAP = 40         # 보고 한 줄에 적는 지역 수
SLIDE = 4             # 기록 첫 이틀 평균과 최근 이틀 평균이 이만큼 넘게 벌어지면 "서서히 움직인 곳"(이틀 평균이라 하루 흔들림 1~2계단은 안 걸림)
TREND_GAP = 5         # 기록 첫날이 오늘보다 이만큼은 앞서야 견준다
TOP_N = 20            # 검색 많은 곳 몇 곳의 자리를 날마다 적나(data/priority_regions.json 의 월 검색량 순)
# 부르는 이름(2026-12-30): 2026년 7월에 새로 생긴 구는 손님이 아직 옛 이름·섬 이름으로 찾는다. web_names 는 "영종폐차"처럼
# 아무도 안 치는 말만 물으므로, 이 이름으로도 한 번 더 묻는다(지역마다 "{이름}폐차"·"{이름}폐차장"). 본 자리(own)와 섞지 않고 따로 적는다.
AKA = {("인천광역시", "영종구"): ["영종도"], ("인천광역시", "서해구"): ["인천서구"], ("인천광역시", "제물포구"): ["인천중구", "인천동구"]}
STORE = Path(os.environ.get("NAVER_OWN_RANK_FILE") or (Path.home() / "naver_own_rank.json"))

KINDS = (("/gu/", "구·시군"), ("/si/", "시·도"), ("/pages/", "동"), ("/cases/", "사례"), ("/guide/", "안내"), ("/qna/", "질문"))


def kind(path: str) -> str:
    if path.startswith("/si/") and path.endswith("시-폐차장.html"):
        return "시 전체"      # 구가 있는 큰 시의 시 전체 쪽(2026-12-30, scripts/build_city.py). 시·도 쪽 파일은 "경남-폐차장.html" 꼴
    for pre, name in KINDS:
        if path.startswith(pre):
            return name
    return "첫 화면" if path in ("", "/", "/index.html") else "그 밖"


def our_rows(items: list[dict], our_host: str) -> list[tuple[int, str]]:
    """검색 결과에서 우리 사이트 줄만 (순서, 쪽 경로). 다른 사이트 줄은 여기서 버린다."""
    out = []
    for i, it in enumerate(items, 1):
        u = urllib.parse.urlparse(it.get("link", ""))
        h = u.netloc.lower()
        h = h[4:] if h.startswith("www.") else h
        if h == our_host or h.endswith("." + our_host):
            out.append((i, urllib.parse.unquote(u.path) or "/"))
    return out


def region_state(rows_by_q: dict[str, list[tuple[int, str]] | None], own_path: str) -> dict:
    """한 지역의 오늘 자리: own = 그 지역 구 쪽의 가장 좋은 순서, alt = 구 쪽 말고 우리 다른 쪽의 가장 좋은 순서."""
    own = alt = city = None
    err = all(v is None for v in rows_by_q.values())
    for rows in rows_by_q.values():
        for rank, path in rows or []:
            if path == own_path:
                own = rank if own is None else min(own, rank)
            elif alt is None or rank < alt["rank"]:
                alt = {"rank": rank, "kind": kind(path)}
            if path != own_path and kind(path) == "시 전체":      # 시 전체 쪽의 자리는 구 쪽이 보여도 따로 적는다
                city = rank if city is None else min(city, rank)
    out: dict = {"own": own}
    if alt:
        out["alt"] = alt
    if city:
        out["city"] = city
    if err:
        out["err"] = True
    return out


def collect(client, gu: list[dict], names, gu_path, our_host: str) -> dict:
    done: dict[str, list[tuple[int, str]] | None] = {}
    regions = {}
    for g in gu:
        qs = {}
        for q in names(g["sido"], g["sigungu"]):
            if q not in done:
                items = client.search("webkr", q)
                if getattr(client, "auth_error", None):
                    return {}
                done[q] = our_rows(items, our_host) if items is not None else None
            qs[q] = done[q]
        regions[g["slug"]] = region_state(qs, gu_path(g))
        for aka in AKA.get((g["sido"], g["sigungu"]), []):      # 부르는 이름으로 한 번 더(본 자리와 따로 적음)
            aq = {}
            for q in (aka + "폐차", aka + "폐차장"):
                if q not in done:
                    items = client.search("webkr", q)
                    if getattr(client, "auth_error", None):
                        return {}
                    done[q] = our_rows(items, our_host) if items is not None else None
                aq[q] = done[q]
            regions[g["slug"]].setdefault("aka", {})[aka] = region_state(aq, gu_path(g))
    return {"calls": client.calls, "failed": client.failed, "regions": regions}


def load_store() -> dict:
    try:
        return json.loads(STORE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {"days": {}}


def save_store(store: dict, today: str) -> None:
    cut = (date.fromisoformat(today) - timedelta(days=KEEP_DAYS - 1)).isoformat()
    store["days"] = {k: v for k, v in store.get("days", {}).items() if k >= cut}      # 지난 날은 지운다(약관 2.4)
    store["설명"] = f"우리 사이트 줄만, 최근 {KEEP_DAYS}일 치만. 저장소·백업에 넣지 않는다(scripts/naver_own_rank.py)."
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(store, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(STORE)


def spot(r: dict | None) -> str:
    if not r or r.get("err"):
        return "못 봄"
    if r.get("own"):
        return f"{r['own']}번째" + (f"(시 전체 쪽 {r['city']}번째)" if r.get("city") else "")
    if r.get("alt"):
        return (f"구 쪽 없음, 우리 {r['alt']['kind']} 쪽이 {r['alt']['rank']}번째"
                + (f"(시 전체 쪽 {r['city']}번째)" if r.get("city") and r["alt"]["kind"] != "시 전체" else ""))
    return "안 보임"


def mmdd(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.month}/{x.day}"


def names_of(gu: list[dict]) -> dict[str, str]:
    return {g["slug"]: g["sigungu"] or g["sido"] for g in gu}


def spread(regions: dict) -> list[int]:
    """우리 구 쪽이 보인 곳을 자리로 나눈 수: [1~5번째, 6~10, 11~20, 21~30]."""
    b = [0, 0, 0, 0]
    for r in regions.values():
        o = r.get("own")
        if o and not r.get("err"):
            b[0 if o <= 5 else 1 if o <= 10 else 2 if o <= 20 else 3] += 1
    return b


def spread_lines(days: dict, day: str) -> list[str]:
    def txt(b: list[int]) -> str:
        return f"1~5번째 {b[0]} · 6~10번째 {b[1]} · 11~20번째 {b[2]} · 21~30번째 {b[3]}"
    first = min(days)
    line = "  - 자리 나눔(우리 구 쪽이 보인 곳): " + txt(spread(days[day]["regions"]))
    if first < day:
        f = spread(days[first]["regions"])
        line += f" ← 기록 첫날 {mmdd(first)}: {f[0]} · {f[1]} · {f[2]} · {f[3]}"
    return [line]


def two_day(days: dict, keys: list[str], slug: str) -> tuple[float | None, bool]:
    """이틀 치 자리의 평균. (평균 또는 None=이틀 다 안 보임, 견줄 수 있나). 못 본 날이 끼거나 하루만 보이면 견주지 않는다."""
    xs = []
    for k in keys:
        r = days[k]["regions"].get(slug)
        if not r or r.get("err"):
            return None, False
        xs.append(r.get("own"))
    if all(xs):
        return sum(xs) / len(xs), True
    return None, not any(xs)


def trend_lines(days: dict, day: str, nm: dict[str, str], cap) -> list[str]:
    """하루 견줌으로는 안 잡히는 느린 움직임: 기록에 남은 첫 이틀과 최근 이틀을 견준다(기록은 KEEP_DAYS 일 치라 길어야 3주 사이)."""
    keys = sorted(k for k in days if k <= day)
    if len(keys) < 4 or (date.fromisoformat(day) - date.fromisoformat(keys[0])).days < TREND_GAP:
        return []
    base, now = keys[:2], keys[-2:]
    down, up, gone, new = [], [], [], []
    for slug in days[day]["regions"]:
        b, okb = two_day(days, base, slug)
        n, okn = two_day(days, now, slug)
        if not (okb and okn):
            continue
        who = nm.get(slug, slug)
        if b is not None and n is not None:
            if n - b > SLIDE:
                down.append((b - n, f"{who}({b:g} → {n:g})"))
            elif b - n > SLIDE:
                up.append((n - b, f"{who}({b:g} → {n:g})"))
        elif b is not None:
            gone.append((b, f"{who}({b:g}번째 → 이틀째 안 보임)"))
        elif n is not None:
            new.append((n, f"{who}(→ {n:g}번째)"))
    lines = [f"기록 첫 이틀({mmdd(base[0])}·{mmdd(base[1])})과 최근 이틀을 견줌(이틀 평균): {SLIDE}계단 넘게 내려간 곳 {len(down)} · "
             f"올라간 곳 {len(up)} · 안 보이게 된 곳 {len(gone)} · 새로 보인 곳 {len(new)}"]
    for label, xs in (("서서히 내려간 곳", down), ("안 보이게 된 곳", gone), ("서서히 올라간 곳", up), ("새로 보인 곳", new)):
        if xs:
            lines.append(f"  - {label}: " + cap([t for _, t in sorted(xs, key=lambda x: x[0])]))
    return lines


def top_lines(R: dict, gu: list[dict]) -> list[str]:
    """검색이 많은 곳(문의가 가장 많이 걸린 곳)의 오늘 자리. 일반구는 시 이름으로 묶어 그 시의 구 쪽 가운데 가장 좋은 자리."""
    pr = json.loads((ROOT / "data" / "priority_regions.json").read_text(encoding="utf-8")).get("gu", [])
    by_key = {(g["sido"], g["sigungu"]): g["slug"] for g in gu}
    groups: dict[str, list[str]] = {}
    for e in sorted(pr, key=lambda e: -(e.get("volume") or 0)):
        slug = by_key.get((e["sido"], e["sigungu"]))
        if not slug or slug not in R:
            continue
        sg = e["sigungu"] or e["sido"]
        label = sg.split()[0] if " " in sg else sg
        if label not in groups:
            if len(groups) >= TOP_N:
                continue
            groups[label] = []
        groups[label].append(slug)
    parts = []
    for label, slugs in groups.items():
        rs = [R[s] for s in slugs if not R[s].get("err")]
        owns = [r["own"] for r in rs if r.get("own")]
        alts = [r["alt"]["rank"] for r in rs if r.get("alt")]
        parts.append(f"{label} " + (str(min(owns)) if owns else f"다른 쪽 {min(alts)}" if alts else "없음" if rs else "못 봄"))
    return ["  - 검색 많은 곳의 오늘 자리(월 검색량 큰 순, 숫자 = 우리 구 쪽이 몇 번째): " + " · ".join(parts)] if parts else []


def aka_lines(R: dict, nm: dict[str, str]) -> list[str]:
    parts = [f"{aka}({nm.get(s, s)} 쪽) {spot(st)}" for s, r in R.items() for aka, st in (r.get("aka") or {}).items()]
    return ["  - 부르는 이름으로 물은 곳: " + " · ".join(parts)] if parts else []


def visit_lines(R: dict, gu: list[dict]) -> list[str]:
    """이 API 에 보이는 것과 손님이 실제로 들어온 것(GA4 "네이버에서 처음 들어온 쪽")이 얼마나 겹치나 — 이 숫자를 얼마나 믿을지의 잣대."""
    import build_site
    days = json.loads((ROOT / "data" / "ga4_daily.json").read_text(encoding="utf-8"))["days"]
    keys = sorted(k for k in days if "landing" in (days[k] or {}))[-14:]
    seen = {urllib.parse.unquote(r.get("page", "")) for k in keys for r in days[k]["landing"]
            if r.get("bucket") == "네이버" and r.get("sessions")}
    path = {g["slug"]: "/gu/" + build_site.gu_file(g["sido"], g["sigungu"]) for g in gu}
    ok = {s: r for s, r in R.items() if s in path and not r.get("err")}
    came = [s for s in ok if path[s] in seen]
    rest = [s for s in ok if path[s] not in seen]
    if not keys or not ok:
        return []
    return [f"  - 실제 방문과 맞대 보기(GA4 최근 {len(keys)}일): 네이버에서 손님이 들어온 구 쪽 {len(came)}곳 가운데 여기에도 보인 곳 "
            f"{sum(1 for s in came if ok[s].get('own'))} · 손님이 없던 {len(rest)}곳 가운데 보인 곳 {sum(1 for s in rest if ok[s].get('own'))}"]


def test_lines(days: dict, day: str, nm: dict[str, str]) -> list[str]:
    """손님이 치는 말 시험(scripts/phrase_test.py)의 두 묶음 자리 — 묶음 파일이 있을 때만. 묶음은 수로만, 지역 이름은 따로 보는 곳만."""
    import phrase_test
    d = phrase_test.load()
    if not d:
        return []

    def stat(regions: dict, slugs: list[str]) -> str:
        owns = sorted(r["own"] for s in slugs if (r := regions.get(s)) and not r.get("err") and r.get("own"))
        return f"보인 곳 {len(owns)} · 가운데 자리 {owns[len(owns) // 2] if owns else '-'} · 10번째 안 {sum(1 for o in owns if o <= 10)}"

    R = days[day]["regions"]
    before = [k for k in days if k < (d.get("started") or day)]      # 견줄 날: 시작 전날(기록에 있으면), 없으면 기록 첫날
    base = max(before) if before else min(days)
    out = []
    for label, key in (("넣은 쪽 A", "A"), ("그대로 둔 쪽 B", "B")):
        txt = f"{label} {len(d.get(key, []))}장 — {stat(R, d.get(key, []))}"
        if base < day:
            B0 = days[base]["regions"]
            txt += f" ← {mmdd(base)}: {stat(B0, d.get(key, []))}"
            both = [R[s]["own"] - B0[s]["own"] for s in d.get(key, [])
                    if (R.get(s) or {}).get("own") and (B0.get(s) or {}).get("own")]
            if both:                                   # 두 날 다 보인 쪽만: 자리가 평균 몇 계단 움직였나(−면 올라감)
                txt += f" · 두 날 다 보인 {len(both)}곳의 자리 변화 평균 {sum(both) / len(both):+.1f}"
        out.append(txt)
    lines = ["  - 손님이 치는 말 시험" + (f"({mmdd(d['started'])} 시작)" if d.get("started") else "(시작 전)") + ": " + " / ".join(out)]
    pilot = [f"{nm.get(s, s)} {spot(R.get(s))}" for s in d.get("pilot", [])]
    if pilot:
        lines.append("  - 시험에서 따로 보는 곳: " + " · ".join(pilot))
    full = d.get("full") or {}
    try:                                                  # 그대로 둔 시에는 2026-12-30 부터 시 전체 쪽을 만들었다(build_city.py)
        import build_city
        hub = {c["city"] for c in build_city.load()}
    except Exception:  # noqa: BLE001
        hub = set()
    made = any(full.get(s) in hub for s in d.get("city_B", []))
    for label, key in (("큰 시 — 구 쪽 한 장에 질문을 넣은 시", "city_A"),
                       ("큰 시 — 시 전체 쪽을 새로 만든 시" if made else "큰 시 — 그대로 둔 시", "city_B")):   # 시마다 구 쪽 한 장의 자리(+ 시 전체 쪽)
        parts = [f"{full.get(s, nm.get(s, s))} {spot(R.get(s))}" + (f"(← {spot(days[base]['regions'].get(s))})" if base < day else "")
                 for s in d.get(key, [])]
        if parts:
            lines.append(f"  - {label}: " + " · ".join(parts))
    return lines


def report(store: dict, day: str, gu: list[dict], watch_lost: list[dict] | None = None,
           watch_drop: list[dict] | None = None) -> list[str]:
    days = store.get("days", {})
    cur = days.get(day)
    if not cur:
        return [f"네이버 자리: {mmdd(day)} 기록 없음"]
    nm = names_of(gu)
    R = cur["regions"]
    ok = {s: r for s, r in R.items() if not r.get("err")}
    own = {s: r for s, r in ok.items() if r.get("own")}
    alt = {s: r for s, r in ok.items() if not r.get("own") and r.get("alt")}
    none = [s for s, r in ok.items() if not r.get("own") and not r.get("alt")]
    lines = [f"네이버 자리(공식 검색 API, 웹문서 30번째까지, {mmdd(day)}): 물어본 곳 {len(R)} · 우리 구 쪽이 보인 곳 {len(own)} · "
             f"구 쪽 대신 우리 다른 쪽이 보인 곳 {len(alt)} · 안 보인 곳 {len(none)} · 못 본 곳 {len(R) - len(ok)} "
             f"(호출 {cur.get('calls', 0)}, 실패 {cur.get('failed', 0)})"]

    def cap(parts: list[str]) -> str:
        return " · ".join(parts[:LIST_CAP]) + (f" … 그 밖 {len(parts) - LIST_CAP}곳" if len(parts) > LIST_CAP else "")

    prev_day = max((k for k in days if k < day), default=None)
    if prev_day:
        P = days[prev_day]["regions"]
        lost, back, down, up = [], [], [], []
        for s, r in ok.items():
            p = P.get(s)
            if not p or p.get("err"):
                continue
            if p.get("own") and p["own"] <= EDGE and not r.get("own"):
                lost.append(f"{nm.get(s, s)}({p['own']}번째 → {spot(r)})")
            elif not p.get("own") and r.get("own"):
                back.append(f"{nm.get(s, s)}({spot(p)} → {r['own']}번째)")
            elif p.get("own") and r.get("own"):
                if r["own"] - p["own"] > BIG_MOVE:
                    down.append(f"{nm.get(s, s)}({p['own']} → {r['own']})")
                elif p["own"] - r["own"] > BIG_MOVE:
                    up.append(f"{nm.get(s, s)}({p['own']} → {r['own']})")
        head = "⚠ " if lost else ""
        lines.append(f"{head}{mmdd(prev_day)}와 달라진 곳: 사라짐 {len(lost)} · 돌아옴 {len(back)} · "
                     f"{BIG_MOVE}계단 넘게 내려감 {len(down)} · 올라감 {len(up)}")
        for label, xs in (("사라짐", lost), ("돌아옴", back), ("내려감", down), ("올라감", up)):
            if xs:
                lines.append(f"  - {label}: " + cap(xs))
    else:
        lines.append("처음 적는 날이라 견줄 어제가 없음 — 아래는 오늘 모습")
        if own:
            lines.append("  - 우리 구 쪽이 보인 곳(순서 좋은 것부터): "
                         + cap([f"{nm.get(s, s)} {r['own']}" for s, r in sorted(own.items(), key=lambda x: x[1]["own"])]))
    if alt:   # 강릉 꼴(구 쪽은 안 보이고 시·도 쪽 등이 대신 보임)은 날마다 적는다
        lines.append("  - 구 쪽 대신 우리 다른 쪽이 보인 곳: "
                     + cap([f"{nm.get(s, s)}({r['alt']['kind']} {r['alt']['rank']})"
                            for s, r in sorted(alt.items(), key=lambda x: x[1]["alt"]["rank"])]))
    if watch_lost or watch_drop:
        by_path = {}
        try:
            import build_site
            by_path = {"/gu/" + build_site.gu_file(g["sido"], g["sigungu"]): g["slug"] for g in gu}
        except Exception:  # noqa: BLE001
            pass
        for label, xs in (("방문이 끊긴 곳(naver_page_watch)의 오늘 자리", watch_lost), ("방문이 크게 준 곳의 오늘 자리", watch_drop)):
            parts = [f"{x['name']} — {spot(R.get(by_path.get(x['path'])))}" for x in xs or [] if x["path"] in by_path]
            if parts:
                lines.append(f"  - {label}: " + cap(parts))
    # 2026-12-30 더한 줄들. 하나가 틀어져도 위의 줄은 그대로 나가게 하나씩 감싼다
    for make in (lambda: spread_lines(days, day), lambda: trend_lines(days, day, nm, cap), lambda: top_lines(R, gu),
                 lambda: aka_lines(R, nm), lambda: visit_lines(R, gu), lambda: test_lines(days, day, nm)):
        try:
            lines += make()
        except Exception:  # noqa: BLE001
            pass
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry", action="store_true", help="조회만 하고 PC 파일에 적지 않는다")
    ap.add_argument("--show", action="store_true", help="조회 없이 적혀 있는 마지막 날 보고만")
    a = ap.parse_args()
    try:
        gu = json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))
        store = load_store()
        watch_lost = watch_drop = None
        try:
            import naver_page_watch
            w = naver_page_watch.watch()
            watch_lost = w["lost"] if w else None
            watch_drop = w.get("dropped") if w else None
        except Exception:  # noqa: BLE001
            pass
        if a.show:
            last = max(store.get("days", {}), default=None)
            print("\n".join(report(store, last, gu, watch_lost, watch_drop)) if last else "네이버 자리: 적힌 기록 없음")
            return 0
        import naver_rank as nr
        import build_site
        if not nr.ENV.exists():
            print("네이버 자리: 열쇠 파일 없음(naver_search.env) — 건너뜀")
            return 0
        client = nr.Client(nr.load_env())
        today = datetime.now(KST).date().isoformat()
        got = collect(client, gu, nr.web_names, lambda g: "/gu/" + build_site.gu_file(g["sido"], g["sigungu"]), nr.OUR_HOST)
        if not got:
            print(f"네이버 자리: 열쇠가 거절됨({client.auth_error}) — 건너뜀. 네이버 클라우드 콘솔에서 열쇠 상태를 봐야 함")
            return 0
        store.setdefault("days", {})[today] = got
        if not a.dry:
            save_store(store, today)
        print("== 달력에 옮길 글(이 아래 줄만. 저장소·위키·보고 파일에는 적지 않는다) ==")
        print("\n".join(report(store, today, gu, watch_lost, watch_drop)))
        print("== 끝 ==")
        print(f"적은 곳: {'안 적음(--dry)' if a.dry else STORE} · 남긴 날 수 {len(store['days'])}")
    except Exception as e:  # noqa: BLE001
        print(f"네이버 자리: 못 함({type(e).__name__}: {e}) — 건너뜀")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
