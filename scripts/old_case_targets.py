#!/usr/bin/env python3
"""옛 사례를 어느 지역부터 찾을지 순서 (2026-11-24 병한님 "먼저 들어가야 좋을 지역부터 복사 붙여넣기용으로").

병한님이 옛 휴대폰·자료에서 예전에 한 건을 찾아 사진 폴더나 "옛 사례:" 한 줄, "#번호 걱정: …"으로 주실 때, 어느 지역부터
보면 좋은지를 저장소 자료만으로 줄 세운다. 읽기만 한다(--write 는 docs/old-cases-targets.md 한 파일만 다시 씀).

  python3 scripts/old_case_targets.py                 # 순서 요약(찾기 묶음·사연 묶음마다 지역 이름과 점수)
  python3 scripts/old_case_targets.py --batch 2       # 찾기 묶음 2 의 복사용 상자(글도 재료도 없는 지역 10곳)
  python3 scripts/old_case_targets.py --photo-batch 1 # 사연 묶음 1 의 복사용 상자(사진만 올라가 있는 차의 #번호)
  python3 scripts/old_case_targets.py --write         # docs/old-cases-targets.md 다시 씀
  python3 scripts/old_case_targets.py find 원주 포터  # 그 지역·차종의 이미 있는 사례(같은 차를 두 번 만들지 않게)

단위: 시·군(일반구는 시 하나로, 서울·광역시는 구·군, 세종은 시 전체). 구 페이지가 있는 곳만.
2026-12-02(병한님 "블로그·사례에 집중, 어디를 먼저 만들지 우선순위를 복사용 표로"): 시·군마다 블로그 글과 글 재료가 있는지로 넷으로 나눈다.
  글     = 블로그 글이 나갔거나(120일 안) 예약·초안이 있는 곳 → 지금은 찾지 않아도 됨
  재료   = 아직 글이 안 된 사례가 있어 PC 작업이 글을 쓸 곳(걱정+사진이 있는 깊은 사례, 또는 사진 4장 이상인 사례)
  사진만 = 걱정이 적힌 깊은 사례는 있는데 사진이 없어 글이 못 되는 곳
  없음   = 글도 재료도 없는 곳 → **찾기 묶음**(먼저 찾을 곳). 기준은 scripts/blog_drafts.py 의 고르는 규칙과 같다.
사연 묶음(예전 "묶음"): 깊은 사례가 한 건도 없고 사진만 올라가 있는 차(#번호)가 있는 곳 — 걱정 / 폐차·수출 — 왜 두 칸이면 깊은 사례가 된다.
순서 = 검색 점수 + 반응 점수 (큰 순)
  검색 점수 = 그 시·군의 폐차 검색량 합(data/priority_regions.json, 겹치는 키워드는 한 번만) × 0.075
              × 지방 계수(서울·경기·인천 0.5, 광역시 0.8, 그 밖 1.0), 검색량 합이 100 미만이면 반.
              점수표(docs/region-priority-2026-10-15.md)에서 경쟁 "높음"·광고 10개인 곳의 점수와 같은 크기다.
  반응 점수 = 최근 60일 문의 × 10 + 최근 28일 폼·전화 누름 × 5 + 최근 28일 네이버 방문(구 페이지와 그 동 페이지)
다른 지역과 이름이 겹쳐 검색량을 못 믿는 곳(AMBIGUOUS, 경기 광주시)은 검색 점수를 0으로 둔다.
번호(#)는 옛 사례 기억 노트(docs/print/memory-notebook-*.json)의 번호 그대로다.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "old-cases-targets.md"
BATCH = 10               # 한 묶음에 지역 수
WRITE_BATCHES = 6        # 문서에 적는 찾기 묶음 수(그 뒤는 이름만)
PHOTO_BATCHES = 4        # 문서에 적는 사연 묶음 수
INQ_DAYS, GA_DAYS = 60, 28
W_INQ, W_CLICK, W_VISIT = 10, 5, 1
VOL_UNIT = 0.075
METRO = {"서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
         "대전광역시": "대전", "울산광역시": "울산"}
CAPITAL = ("서울특별시", "경기도", "인천광역시")
AMBIGUOUS = {("경기도", "광주시")}   # "광주폐차장" 검색은 옛 광주광역시 것과 섞여 있음(점수표 비고)
SIDO_SHORT = {"경기도": "경기", "강원특별자치도": "강원", "충청북도": "충북", "충청남도": "충남", "전북특별자치도": "전북",
              "전남광주통합특별시": "전남", "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주"}


def _load(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def old_gwangju(sido: str, sigungu: str) -> bool:
    return sido.startswith("전남광주") and sigungu.endswith("구") and " " not in sigungu


def city_key(sido: str, sigungu: str) -> tuple[str, str, str]:
    """(시·도, 시·군 또는 자치구, 짧은 이름)."""
    if not sigungu:
        return sido, "", "세종" if sido.startswith("세종") else sido
    if sido in METRO:
        return sido, sigungu, f"{METRO[sido]} {sigungu}"
    if old_gwangju(sido, sigungu):
        return sido, sigungu, f"광주 {sigungu}"
    city = sigungu.split()[0]
    short = re.sub(r"(시|군)$", "", city)
    return sido, city, short if len(short) >= 2 and city.endswith("시") and city != "제주시" else city


def local_factor(sido: str, sigungu: str) -> float:
    if sido in CAPITAL:
        return 0.5
    return 0.8 if sido in METRO or old_gwangju(sido, sigungu) else 1.0


def notebook_numbers() -> dict[str, int]:
    """사례 slug → 기억 노트 번호(가장 최근 노트)."""
    files = sorted((ROOT / "docs" / "print").glob("memory-notebook-*.json"))
    if not files:
        return {}
    return {slug: int(n) for n, slug in _load(files[-1], {}).get("numbers", {}).items()}


def pending_deep() -> set[tuple[str, str]]:
    """대기 중인 입력(cases/input) 가운데 깊은 사례가 될 것의 (시·도, 시·군)."""
    import build_cases as BC
    import case_story
    out = set()
    if not BC.INPUT_DIR.exists():
        return out
    rows = BC.load_csv_rows()
    for f in sorted(p for p in BC.INPUT_DIR.iterdir() if p.is_dir()):
        memo_path = next((f / n for n in BC.MEMO_NAMES if (f / n).exists()), None)
        if not memo_path:
            continue
        memo = BC.parse_memo(BC.read_text_any(memo_path))
        region, _ = BC.resolve_region(memo.get("지역", ""), rows)
        story, _, _ = case_story.build_story(memo, BC.banned_text)
        if not region or story is None:
            continue
        if len(case_story.depth({"story": story, "method": memo.get("처리", ""), "spoken": ""})) >= case_story.DEPTH_MIN:
            out.add(city_key(region["sido"], region["sigungu"])[:2])
    return out


def ga_pages(days: int = GA_DAYS) -> tuple[dict[str, int], dict[str, int], str, str]:
    """페이지 경로 → 네이버 방문, 페이지 경로 → 폼·전화 누름, 그리고 기간."""
    ga = _load(ROOT / "data" / "ga4_daily.json", {}).get("days", {})
    if not ga:
        return {}, {}, "", ""
    last = max(ga)
    since = (date.fromisoformat(last) - timedelta(days=days - 1)).isoformat()
    visits: dict[str, int] = {}
    clicks: dict[str, int] = {}
    for d, v in ga.items():
        if d < since:
            continue
        for x in v.get("landing", []):
            if x.get("bucket") == "네이버":
                p = unquote(x.get("page", ""))
                visits[p] = visits.get(p, 0) + x.get("sessions", 0)
        for x in v.get("pages", []):
            p = unquote(x.get("page", ""))
            clicks[p] = clicks.get(p, 0) + x.get("quote_submit", 0) + x.get("call_click", 0)
    return visits, clicks, since, last


def blog_view() -> tuple[dict, dict, object]:
    """(블로그 지역 이름 → 지금 다시 쓰지 않는 까닭, 블로그 지역 이름 → 아직 글이 안 된 재료 수, 지역 이름 만드는 함수).
    기준은 blog_drafts 의 고르는 규칙(cmd_next·cmd_next_photo)과 같다: 걱정 글 = 깊은 사례 + 걱정 + 사진,
    사진 글 = 걱정 없음 + 날짜 + 사진 PHOTO_MIN 장 이상. 이미 초안이 있거나 쓰지 않기로 한 사례, 구 페이지가 없는 사례는 세지 않는다."""
    import blog_drafts as BD
    from build_site import gu_file
    state = BD.load_state()
    cs = BD.cases()
    by_slug = {c["slug"]: c for c in cs}
    drafts = BD.all_drafts()
    _, pub, _ = BD.stock_now(state)
    busy = BD.busy_regions(drafts, by_slug, pub, state)
    used = {d["slug"] for d in drafts + BD.outside_posts(state) if d["slug"]} | set(state["skip"])
    mat: dict[str, dict] = {}
    for c in cs:
        if c["slug"] in used or not (ROOT / "gu" / gu_file(c["sido"], c["sigungu"])).exists():
            continue
        m = mat.setdefault(BD.prefix(c["sido"], c["sigungu"]), {"worry": 0, "worry_nophoto": 0, "photo": 0})
        worry = (c.get("story") or {}).get("걱정")
        n = len(c.get("photos") or [])
        if worry and BD.is_deep(c):
            m["worry" if n else "worry_nophoto"] += 1
        elif not worry and n >= BD.PHOTO_MIN and re.fullmatch(r"\d{4}-\d{2}-\d{2}", c.get("date") or ""):
            m["photo"] += 1
    return busy, mat, BD.prefix


def cities() -> tuple[list[dict], dict]:
    """구 페이지가 있는 모든 시·군의 칸을 모아 점수 큰 순으로. 둘째 값은 기간 등 머리말에 쓸 것."""
    import deep_gu as DG
    from build_site import gu_file
    busy, mat, blog_name = blog_view()
    gu = _load(ROOT / "data" / "gu.json", [])
    cases = _load(ROOT / "cases" / "index.json", [])
    pri = {(e["sido"], e["sigungu"]): e for e in _load(ROOT / "data" / "priority_regions.json", {}).get("gu", [])}
    regs = _load(ROOT / "data" / "regions.json", [])
    numbers = notebook_numbers()
    visits, clicks, ga_since, ga_last = ga_pages()
    inq, inq_since, inq_last = DG.counts(window=INQ_DAYS)
    pend = pending_deep()

    out: dict[tuple[str, str], dict] = {}
    for g in gu:
        sido, city, name = city_key(g["sido"], g["sigungu"])
        c = out.setdefault((sido, city), {"sido": sido, "city": city, "name": name, "gu": [], "deep": 0, "thin": [],
                                          "inq": 0, "clicks": 0, "visits": 0, "kws": {}, "blog_names": set(),
                                          "factor": local_factor(g["sido"], g["sigungu"])})
        c["gu"].append(g["sigungu"] or g["sido"])
        c["blog_names"].add(blog_name(g["sido"], g["sigungu"]))
        f = gu_file(g["sido"], g["sigungu"])
        c["inq"] += inq.get(f, {}).get("n", 0)
        c["visits"] += visits.get("/gu/" + f, 0)
        c["clicks"] += clicks.get("/gu/" + f, 0)
        for kw in (pri.get((g["sido"], g["sigungu"])) or {}).get("keywords", []):
            if m := re.match(r"(\S+)\s+(\d+)$", kw):
                c["kws"][m.group(1)] = int(m.group(2))
    for r in regs:
        c = out.get(city_key(r["sido"], r.get("sigungu", ""))[:2])
        if c:
            p = f"/pages/{r['slug']}.html"
            c["visits"] += visits.get(p, 0)
            c["clicks"] += clicks.get(p, 0)
    for k in cases:
        c = out.get(city_key(k["sido"], k.get("sigungu", ""))[:2])
        if not c:
            continue
        if k.get("thin"):
            c["thin"].append({"n": numbers.get(k["slug"]), "slug": k["slug"], "date": k.get("date") or "",
                              "dong": k.get("dong") or "", "car": k.get("car") or "", "photos": len(k.get("photos") or [])})
        else:
            c["deep"] += 1
    seen: dict[str, int] = {}
    for c in out.values():
        seen[c["name"]] = seen.get(c["name"], 0) + 1
    for key, c in out.items():
        if seen[c["name"]] > 1 or key in AMBIGUOUS:   # 고성군(강원·경남), 경기 광주처럼 이름이 겹치는 곳은 시·도를 붙임
            c["name"] = f"{SIDO_SHORT.get(c['sido'], c['sido'][:2])} {c['name']}"
        vol = 0 if key in AMBIGUOUS else sum(c["kws"].values())
        c["volume"] = vol
        c["top"] = max(c["kws"].items(), key=lambda x: x[1]) if c["kws"] and vol else ("", 0)
        c["search"] = round(vol * VOL_UNIT * c["factor"] * (0.5 if vol < 100 else 1.0), 1)
        c["react"] = W_INQ * c["inq"] + W_CLICK * c["clicks"] + W_VISIT * c["visits"]
        c["score"] = round(c["search"] + c["react"], 1)
        c["pending"] = key in pend
        c["thin"].sort(key=lambda t: (t["date"] or "9999", t["n"] or 0))
        names = sorted(c.pop("blog_names"))
        c["blog"] = next((busy[n] for n in names if n in busy), "")
        c["mat"] = {k: sum(mat.get(n, {}).get(k, 0) for n in names) for k in ("worry", "worry_nophoto", "photo")}
        c["kind"] = ("글" if c["blog"] else "재료" if c["mat"]["worry"] or c["mat"]["photo"]
                     else "사진만" if c["mat"]["worry_nophoto"] else "없음")
    rows = sorted(out.values(), key=lambda c: (-c["score"], c["name"]))
    return rows, {"ga": f"{ga_since}~{ga_last}", "inq": f"{inq_since}~{inq_last}"}


def find_targets(rows: list[dict]) -> list[dict]:
    """찾기 묶음: 블로그 글도 글 재료도 없는 곳(오늘 들어와 내일 깊은 사례가 될 입력이 있는 곳은 뺌)."""
    return [c for c in rows if c["kind"] == "없음" and not c["pending"]]


def targets(rows: list[dict]) -> list[dict]:
    """사연 묶음: 깊은 사례가 한 건도 없고, 사진만 올라가 있는 차(#번호)가 있는 곳."""
    return [c for c in rows if c["deep"] == 0 and not c["pending"] and c["thin"]]


def find_line(c: dict) -> str:
    """찾기 상자의 한 줄: "청주 — 청주폐차장 한 달 850번 · 문의 3"."""
    parts = []
    if c["top"][0]:
        parts.append(f"{c['top'][0]} 한 달 {c['top'][1]}번")
    if c["inq"]:
        parts.append(f"문의 {c['inq']}")
    if not c["inq"] and c["clicks"]:
        parts.append(f"폼·전화 누름 {c['clicks']}")
    return f"{c['name']} — " + (" · ".join(parts) or "네이버 방문 " + str(c["visits"]))


def find_box(tg: list[dict], b: int) -> str:
    """b번째 찾기 묶음의 복사용 글(지역마다 한 줄)."""
    part = tg[(b - 1) * BATCH:b * BATCH]
    if not part:
        return ""
    start = (b - 1) * BATCH + 1
    return "\n".join([f"[찾기 {b}] 예전에 한 차가 있는지 볼 지역 — 지역마다 한 대면 됩니다"]
                     + [f"{start + i} {find_line(c)}" for i, c in enumerate(part)])


def car_line(t: dict) -> str:
    """"2009년식 봉고3 1톤 더블캡" → "봉고3 1톤 더블캡 2009"."""
    m = re.match(r"\s*((?:19|20)\d\d)\s*년식?\s*(.+)$", t["car"])
    car = f"{m.group(2)} {m.group(1)}" if m else (t["car"] or "차종 모름")
    num = f"#{t['n']}" if t["n"] else "#-"
    return " ".join(x for x in (num, t["date"] or "날짜 모름", t["dong"], car) if x)


def batch_box(tg: list[dict], b: int) -> str:
    """b번째 사연 묶음의 복사용 글(지역 이름 한 줄 + 사진만 올라가 있는 차)."""
    part = tg[(b - 1) * BATCH:b * BATCH]
    if not part:
        return ""
    start = (b - 1) * BATCH + 1
    lines = [f"[사연 {b}] " + " · ".join(f"{start + i} {c['name']}" for i, c in enumerate(part)),
             "", "사이트에 사진만 올라가 있는 차 (기억나는 차만. 걱정 / 폐차·수출 — 왜 두 칸이면 됨)"]
    for c in part:
        lines.append(f"▼ {c['name']}")
        lines += [car_line(t) for t in c["thin"]]
    return "\n".join(lines)


def blog_short(reason: str) -> str:
    """"2026-12-13 공개(발행판 밖에서 예약), 120일 안 지남" → "12/13 예약", "안 나간 초안 있음" → "초안·예약"."""
    if not reason:
        return "아직 없음"
    if m := re.match(r"(\d{4})-(\d{2})-(\d{2}) 공개", reason):
        day = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return f"{day.month}/{day.day} " + ("예약" if day > date.today() else "나감")
    return "초안·예약"


KIND_LABEL = {"글": "글이 나갔거나 예약된 곳", "재료": "재료가 있어 글이 저절로 나갈 곳",
              "사진만": "사진만 오면 글이 되는 곳", "없음": "글도 재료도 없는 곳"}
HOW_TO = """## 주시는 방법 (차 한 대 = 폴더 하나, 지역마다 한 대면 됩니다)

**사진이 있는 차** — 구글 드라이브 `폐차_인박스` 에 폴더를 하나 만들고 사진을 넣습니다. 폴더 이름에 다섯 가지를 적습니다.

```
20230417 청주 흥덕구 아반떼 08년 시동됨
```

- 날짜: 그 차를 가져간 날 여덟 자리(`20230417`). 옛 사진이 오늘 날짜의 사례가 되지 않게 꼭 적습니다.
- 지역: 구가 있는 시(청주·창원·천안·전주 등)와 서울·광역시는 구까지. 동을 알면 동도 적습니다.
- 차종과 연식(`08년`).
- 시동: `시동됨` 또는 `시동안됨`. 기억나지 않는 차는 건너뜁니다(이 칸이 없으면 사례가 되지 못해 PC 작업이 다시 묻습니다).
- 사진은 4장 이상이면 블로그 글까지 됩니다. 번호판은 PC 작업이 가립니다. 신분증·등록증·계좌 사진은 넣지 않습니다.
- 한 차를 폴더 둘로 나누지 않습니다(같은 차가 두 번 올라갑니다).

**사진이 없는 차** — 채팅에 `옛 사례:` 한 줄(`docs/old-cases-template.md`): `날짜 / 지역 / 차종 연식 / 걱정 / 폐차·수출 — 왜 / 한마디`. 걱정이나 "어느 쪽 — 왜" 가운데 하나는 있어야 합니다.

**사연이 기억나면** — 사진을 올린 다음 날부터 채팅에 `사례 고침: 청주 흥덕구 아반떼 걱정: … / 폐차 — 왜` 한 줄. 없어도 됩니다(사진 글로 나갑니다). 있으면 더 센 글(걱정 글)이 됩니다.

올린 뒤: 그날 낮 PC 작업이 원본 폴더로 옮기고 하루 3대(밀리면 10대)씩 사례로 올립니다. 다음 날 아침 그 지역 페이지에 사례가 붙고, 차례가 오면 블로그 초안이 됩니다. 이 목록은 클로드가 다시 뽑을 때마다(병한님이 "다음"이라고 하실 때) 찾은 지역이 빠집니다.
"""


def why(c: dict) -> str:
    parts = []
    if c["inq"]:
        parts.append(f"문의 {c['inq']}")
    if c["clicks"]:
        parts.append(f"폼·전화 누름 {c['clicks']}")
    if c["visits"]:
        parts.append(f"네이버 방문 {c['visits']}")
    if c["top"][0]:
        parts.append(f"{c['top'][0]} 월 {c['top'][1]}회")
    return " · ".join(parts) or "-"


def doc(rows: list[dict], info: dict) -> str:
    ft, tg = find_targets(rows), targets(rows)
    today = date.today().isoformat()
    n = {k: sum(1 for c in rows if c["kind"] == k) for k in KIND_LABEL}
    out = [f"# 옛 사진·사례 — 어느 지역부터 ({today} 기준)", "",
           "`python3 scripts/old_case_targets.py --write` 가 씁니다(손으로 고치지 않음). 병한님이 옛 휴대폰·자료에서 예전에 한 차를 찾을 때 보는 순서입니다.", "",
           f"구 페이지가 있는 시·군 {len(rows)}곳을 블로그 글과 글 재료가 있는지로 나눴습니다.", "",
           "| 나눔 | 곳 | 병한님이 할 것 |", "|---|---:|---|",
           f"| **{KIND_LABEL['없음']}** | **{n['없음']}** | **아래 1번 순서대로 예전에 한 차 찾기** |",
           f"| {KIND_LABEL['사진만']} | {n['사진만']} | 그 차 사진이 있으면 인박스 폴더로(3번에 이름) |",
           f"| {KIND_LABEL['재료']} | {n['재료']} | 없음. 사연이 기억나는 차만 2번의 #번호로 |",
           f"| {KIND_LABEL['글']} | {n['글']} | 없음(같은 지역은 120일에 한 편) |", "",
           f"- 순서: 검색 점수(그 시·군 폐차 검색량, 수도권은 반) + 반응 점수(문의 {info['inq']} × {W_INQ} + 폼·전화 누름 × {W_CLICK} + 네이버 방문, 누름·방문은 {info['ga']})",
           "- 재료가 있다는 것: 아직 글이 안 된 사례 가운데 걱정과 사진이 있는 깊은 사례, 또는 사진이 4장 이상인 사례가 있다는 뜻입니다(`scripts/blog_drafts.py` 가 고르는 기준).",
           "- 아무도 없는 지역인지는 자동으로 볼 수 없습니다(네이버 순위 자동 수집은 약관 때문에 2026-11-13 그만둠). 위쪽 지역을 병한님이 휴대폰으로 한 번 보면 확인됩니다.", "",
           HOW_TO]
    out += ["## 1. 먼저 찾을 곳 — 글도 재료도 없는 지역", ""]
    for b in range(1, WRITE_BATCHES + 1):
        part = ft[(b - 1) * BATCH:b * BATCH]
        if not part:
            break
        start = (b - 1) * BATCH + 1
        out += [f"### 찾기 {b} ({start}~{start + len(part) - 1})", "", "```", find_box(ft, b), "```", "",
                "| 순서 | 지역 | 점수 | 왜 |", "|---:|---|---:|---|"]
        out += [f"| {start + i} | {c['name']} | {c['score']} | {why(c)} |" for i, c in enumerate(part)]
        out.append("")
    rest = ft[BATCH * WRITE_BATCHES:]
    if rest:
        out += [f"그 뒤 {len(rest)}곳: " + " · ".join(c["name"] for c in rest), ""]
    out += ["## 2. 사진은 이미 올라가 있는 곳 — 사연 한 줄이면 더 센 글이 됩니다", "",
            "번호(#)는 옛 사례 기억 노트 번호입니다. 기억나는 차만 `#번호 걱정: … / 폐차 — 이유` 로 주시면 그 사례에 붙습니다. 기억나지 않으면 그대로 두셔도 사진 글로 나갑니다.", ""]
    for b in range(1, PHOTO_BATCHES + 1):
        part = tg[(b - 1) * BATCH:b * BATCH]
        if not part:
            break
        start = (b - 1) * BATCH + 1
        out += [f"### 사연 {b} ({start}~{start + len(part) - 1})", "", "```", batch_box(tg, b), "```", "",
                "| 순서 | 지역 | 점수 | 왜 | 사진만 올라간 차 | 블로그 |", "|---:|---|---:|---|---:|---|"]
        out += [f"| {start + i} | {c['name']} | {c['score']} | {why(c)} | {len(c['thin'])} | {blog_short(c['blog'])} |"
                for i, c in enumerate(part)]
        out.append("")
    out += ["## 3. 지금은 안 찾아도 되는 곳", ""]
    photo_wait = [c for c in rows if c["kind"] == "사진만"]
    if photo_wait:
        out += ["**사진만 오면 글이 되는 곳** (걱정이 적힌 사례는 있는데 사진이 없음): " + " · ".join(c["name"] for c in photo_wait), ""]
    out += ["**재료가 있어 글이 저절로 나갈 곳**: " + (" · ".join(c["name"] for c in rows if c["kind"] == "재료") or "없음"), "",
            "**글이 나갔거나 예약된 곳** (같은 지역은 120일 뒤에 다시): "
            + (" · ".join(f"{c['name']}({blog_short(c['blog'])})" for c in rows if c["kind"] == "글") or "없음"), ""]
    return "\n".join(out)


def cmd_find(words: list[str]) -> None:
    import ledger_cases as LC
    place, car = words[0], LC.car_key(" ".join(words[1:])) if len(words) > 1 else ""
    numbers = notebook_numbers()
    hit = 0
    for k in _load(ROOT / "cases" / "index.json", []):
        where = f"{k['sido']} {k.get('sigungu', '')} {k.get('dong', '')}"
        if place not in where or (car and car not in LC.car_key(k.get("car"))):
            continue
        hit += 1
        n = numbers.get(k["slug"])
        print(f"{'#' + str(n) if n else '  -'}  {'얇음' if k.get('thin') else '깊음'}  {k.get('date') or '날짜 모름'}  "
              f"{k.get('sigungu') or k['sido']} {k.get('dong') or ''}  {k.get('car') or ''}  사진 {len(k.get('photos') or [])}  {k['slug']}")
    print(f"{hit}건" if hit else "맞는 사례 없음(새 사례로 만들어도 됨)")


def main() -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    ap = argparse.ArgumentParser(description="옛 사례를 어느 지역부터 찾을지 순서")
    ap.add_argument("cmd", nargs="?", choices=["find"])
    ap.add_argument("words", nargs="*", help="find: 지역 낱말, 차종 낱말")
    ap.add_argument("--batch", type=int, help="이 찾기 묶음의 복사용 상자(글도 재료도 없는 지역)")
    ap.add_argument("--photo-batch", type=int, help="이 사연 묶음의 복사용 상자(사진만 올라가 있는 차의 #번호)")
    ap.add_argument("--write", action="store_true", help="docs/old-cases-targets.md 다시 씀")
    args = ap.parse_args()
    if args.cmd == "find":
        if not args.words:
            ap.error("find 뒤에 지역 낱말(과 차종 낱말)을 적어 주세요")
        cmd_find(args.words)
        return
    rows, info = cities()
    ft, tg = find_targets(rows), targets(rows)
    if args.write:
        OUT.write_text(doc(rows, info) + "\n", encoding="utf-8")
        print(f"{OUT.relative_to(ROOT)} 씀 — 찾기 {len(ft)}곳(묶음 {min(WRITE_BATCHES, -(-len(ft) // BATCH))}개) · "
              f"사연 {len(tg)}곳(묶음 {min(PHOTO_BATCHES, -(-len(tg) // BATCH))}개)")
        return
    if args.batch:
        print(find_box(ft, args.batch) or "그 묶음은 없습니다")
        return
    if args.photo_batch:
        print(batch_box(tg, args.photo_batch) or "그 묶음은 없습니다")
        return
    n = {k: sum(1 for c in rows if c["kind"] == k) for k in KIND_LABEL}
    print(f"구 페이지가 있는 시·군 {len(rows)}곳 = " + " · ".join(f"{KIND_LABEL[k]} {n[k]}" for k in ("없음", "사진만", "재료", "글"))
          + f" (문의 {info['inq']}, 누름·방문 {info['ga']})")
    for i, c in enumerate(ft[:BATCH * WRITE_BATCHES], 1):
        if (i - 1) % BATCH == 0:
            print(f"-- 찾기 {(i - 1) // BATCH + 1}")
        print(f"{i:>3} {c['name']:<10} {c['score']:>6} = 검색 {c['search']} + 반응 {c['react']} | {why(c)}")
    for i, c in enumerate(tg[:BATCH * PHOTO_BATCHES], 1):
        if (i - 1) % BATCH == 0:
            print(f"-- 사연 {(i - 1) // BATCH + 1}")
        print(f"{i:>3} {c['name']:<10} {c['score']:>6} | {why(c)} | 사진만 {len(c['thin'])}대 | 블로그: {blog_short(c['blog'])}")


if __name__ == "__main__":
    main()
