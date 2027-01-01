#!/usr/bin/env python3
"""네이버 수집 요청판 — 네이버 검색에서 들어온 적이 없는 쪽을 하루 묶음으로 나눠, 복사 단추와 "넣음" 표시가 있는 페이지 하나로 만든다.

  python3 scripts/request_board.py pick                         # 고른 주소를 묶음별로 보기만
  python3 scripts/request_board.py pick --write docs/x.md        # 고른 주소를 문서로 남김
  python3 scripts/request_board.py page --out <폴더> --start 2026-12-23 [--per-day 50]
  python3 scripts/request_board.py page --out <폴더> --from-page <옛 판 index.html>          # 묶음은 그대로, 모양만 새로
  python3 scripts/request_board.py page --out <폴더> --start 2026-12-31 --since 2026-12-31    # 그날부터 새로 만든 쪽·본문이 바뀐 쪽
  python3 scripts/request_board.py page … --since 2026-12-31 --new-since 2026-12-24 --carry "<옛 판 index.html>:3,4"
                                            # 새로 만든 쪽·사례는 12/24부터, 옛 판의 3·4묶음에서 남은 쪽도 같이

  python3 scripts/request_board.py roll --out <폴더>            # 이어 가기: 남은 줄 + 새로 생긴 쪽으로 오늘 판을 다시 만듦
  python3 scripts/request_board.py entered [--day 1] --note "…"  # 병한님이 넣으신 묶음을 docs/index-requests.md 에 적고 줄에서 뺌
  python3 scripts/request_board.py queue                         # 지금 남은 줄 수만 보기

이어 가기(2027-01-01 병한님 "1번" — 수집 요청은 날마다): 남은 줄은 data/request_board.json 이 갖고 있다(손으로 고치지 않음).
roll 은 ① 사이트맵에서 빠진 줄을 빼고 ② 지난번 roll 뒤 새로 만든 쪽·새 사례를 맨 앞에, 본문이 바뀐 쪽을 맨 뒤에 넣고
③ 50개씩 다시 나눠 판과 docs/naver-request-board.md 를 쓴다. 병한님은 늘 맨 앞 "오늘" 묶음만 넣으면 된다.
넣은 지 REDO_DAYS(14)일이 안 된 쪽은 본문이 바뀌어도 다시 넣지 않는다 — 구 쪽은 "최근 받은 문의" 줄처럼 날마다 조금씩
바뀌어서, 바뀔 때마다 넣으면 하루 50개로는 끝이 없다. 다시 넣는 줄은 열쇠(key)를 주소+날짜로 달리해 옛 "넣음" 표시가 안 남게 한다.
시험의 짝은 둘 다 넣을 수 있을 때만 같이 넣는다.

판 모양(2026-12-30 병한님 "복사하면 색깔이 바뀌어 다른 일 하다가도 헷갈리지 않게"): 줄이 늘 펼쳐져 있고, 복사한 줄은 초록 "넣음",
다음 줄에는 테두리, 화면 아래에 큰 단추 [다음 주소 복사 · 이름 (n/50)]가 늘 붙어 있다. 수집 요청판은 앞으로 이 모양으로만 만든다.

왜(2026-12-23 병한님 "폐차119도 손으로 색인을 더 해야 하나" → 서치어드바이저 사이트 진단 캡처):
  네이버 색인이 약 440쪽에서 한 달째 그대로(사이트맵 1,224쪽). 바뀐 쪽 자동 알림만으로는 새로 만든 쪽이 안 들어가는 것으로 보여,
  문의로 이어지는 쪽만 한 번 손으로 넣는다. 매일 하는 일이 아니라 한 번 하는 일이다(평소 규칙은 docs/current-rules.md — 일요일 10개).

고르는 것(사이트맵에 있는 쪽만, 위에서부터):
  1. 질문 사전(/qna/) 전부 — 새로 만든 쪽
  2. 구·시군 쪽 가운데 네이버에서 들어온 기록이 없는 쪽 — 새로 만든 쪽(NEW_FROM 뒤) 먼저, 그다음 지역 우선순위 순
  3. 시·도 쪽 가운데 네이버에서 들어온 기록이 없는 쪽
  4. 사례 쪽(깊은 사례) 가운데 네이버에서 들어온 기록이 없는 쪽 — 새것 먼저
고르지 않는 것: 동 페이지(12/17 판단 — 한 틀에서 나온 쪽이라 밀지 않음), 안내·주제 쪽(모두 네이버 방문이 있음), 사이트맵 밖의 쪽.
"네이버에서 들어온 기록"은 data/ga4_daily.json 의 날짜별 들어온 쪽 상위 50개라서, 기록이 없다고 꼭 색인이 안 된 것은 아니다
(이미 색인된 쪽을 한 번 더 요청해도 해가 없다). 주소·쪽 이름만 다루고 손님 정보는 없다.

--since(2026-12-31 병한님 "네이버 수집 요청하자 … 굉장히 중요할 것 같아"): 그날부터 새로 만든 쪽과 본문이 바뀐 쪽을 고른다
(pick_changed — data/page_hashes.json 의 본문 날짜, 사이트맵에 있는 쪽만, 동 쪽은 빼고). 순서는 새로 만든 쪽 → 끊기거나 크게 준 곳 →
이름이 바뀐 구(옛 이름 줄) → 큰 시의 구 쪽 두 묶음 → 사례 → 따로 고친 구 → 손님이 치는 말 시험의 쪽 → 그 밖에 바뀐 쪽
(첫 화면·시·도·안내 — 네이버가 자주 다시 읽는 쪽이라 뒤로). 시험의 넣은 쪽(A)은 짝인 그대로 둔 쪽(B)과 나란히, 같은 날
묶음에 넣는다 — 한쪽만 네이버가 다시 가져가면 두 묶음을 견줄 수 없게 된다(chunks 가 짝을 날 사이에 가르지 않음). 시험 쪽을
앞쪽에 두는 까닭: 네이버가 이 사이트를 느리게 다시 읽어서(색인 수가 한 달째 그대로), 넣은 질문이 읽히지 않으면 1/28 에 견줄 것이 없다.
--new-since: 새로 만든 쪽과 사례만은 이 날짜부터 본다(지난번 판을 고른 날 — 그 뒤로 만든 쪽은 한 번도 넣지 않았으므로).
--carry "<옛 판 index.html>:3,4": 옛 판에서 아직 안 넣은 묶음의 쪽을 새 판에 합친다(판은 늘 하나만 — 병한님이 두 판을 오가지
않게). 구·시군·시·도 쪽은 시험 쪽 앞에(네이버에서 들어온 적이 없는 쪽이라 먼저), 사례 쪽은 맨 뒤에 붙는다.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

NEW_FROM = "2026-12-07"          # 네이버 색인 수가 멈춘 날 — 이 뒤로 만든 구 쪽을 먼저
CONSOLE = "https://searchadvisor.naver.com/console/board"
WEEKDAY = "월화수목금토일"
STATE = ROOT / "data/request_board.json"          # 이어 가는 판의 남은 줄(roll·entered 가 씀, 손으로 고치지 않음)
BOARD_DOC = "docs/naver-request-board.md"         # 지금 판을 사람이 읽는 꼴로
REQ_LOG = ROOT / "docs/index-requests.md"
REDO_DAYS = 14                                    # 넣은 지 이만큼 안 된 쪽은 본문이 바뀌어도 다시 넣지 않음
FRONT = ("새로 만든 쪽", "사례", "네이버 방문이 끊기거나 크게 준 곳")      # roll 에서 맨 앞에 끼우는 종류


def site_base() -> str:
    return json.loads((ROOT / "data/site_config.json").read_text(encoding="utf-8"))["site_base_url"].rstrip("/")


def sitemap_paths(name: str) -> list[str]:
    p = ROOT / name
    if not p.exists():
        return []
    base = site_base()
    return [urllib.parse.unquote(u)[len(base):] for u in re.findall(r"<loc>(.*?)</loc>", p.read_text(encoding="utf-8"))]


def naver_visits() -> dict[str, int]:
    days = json.loads((ROOT / "data/ga4_daily.json").read_text(encoding="utf-8")).get("days", {})
    out: dict[str, int] = {}
    for v in days.values():
        for r in v.get("landing", []):
            if r.get("bucket") == "네이버":
                pth = urllib.parse.unquote(r.get("page", ""))
                out[pth] = out.get(pth, 0) + int(r.get("sessions", 0))
    return out


def published(path: str) -> str:
    f = ROOT / path.lstrip("/")
    if not f.exists():
        return ""
    m = re.search(r'"datePublished":\s*"(\d{4}-\d{2}-\d{2})"', f.read_text(encoding="utf-8"))
    return m.group(1) if m else ""


def gu_rank() -> dict[str, int]:
    try:
        import build_site
        pr = json.loads((ROOT / "data/priority_regions.json").read_text(encoding="utf-8")).get("gu", [])
        return {"/gu/" + build_site.gu_file(g["sido"], g["sigungu"]): int(g.get("rank", 9999)) for g in pr}
    except Exception:           # 우선순위를 못 읽으면 이름 순
        return {}


def pick() -> list[dict]:
    seen = naver_visits()
    core = sitemap_paths("sitemap-core.xml")
    cases = sitemap_paths("sitemap-cases.xml")
    rank = gu_rank()
    rows: list[dict] = []

    qna = [p for p in core if p.startswith("/qna/")]
    qna.sort(key=lambda p: (not p.endswith("/qna/"), p))            # 목록 쪽 먼저
    rows += [{"path": p, "why": "질문 사전"} for p in qna]

    gu = [p for p in core if p.startswith("/gu/") and not seen.get(p)]
    pub = {p: published(p) for p in gu}
    new = sorted((p for p in gu if pub[p] >= NEW_FROM), key=lambda p: (pub[p], p), reverse=True)
    old = sorted((p for p in gu if pub[p] < NEW_FROM), key=lambda p: (rank.get(p, 9999), p))
    rows += [{"path": p, "why": f"새 구·시군 쪽({pub[p]})"} for p in new]
    rows += [{"path": p, "why": "구·시군 쪽 — 네이버 방문 기록 없음"} for p in old]

    rows += [{"path": p, "why": "시·도 쪽 — 네이버 방문 기록 없음"} for p in core if p.startswith("/si/") and not seen.get(p)]

    cs = [p for p in cases if not seen.get(p)]
    cs.sort(key=lambda p: (re.search(r"case-(\d{8})", p) or [None, "0"])[1], reverse=True)
    rows += [{"path": p, "why": "사례 쪽 — 네이버 방문 기록 없음"} for p in cs]

    base = site_base()
    for r in rows:
        r["url"] = base + urllib.parse.quote(r["path"], safe="/-_.~")
        r["name"] = r["path"].lstrip("/") or "첫 화면"
    return rows


def hash_key(path: str) -> str:
    rel = path.lstrip("/")
    return rel + "index.html" if (not rel or rel.endswith("/")) else rel


def pick_changed(since: str, new_since: str = "") -> list[dict]:
    """since(YYYY-MM-DD)부터 본문이 바뀐 쪽과, new_since(없으면 since)부터 새로 만든 쪽·새로 올라오거나 이야기가 붙은 사례.
    사이트맵에 있는 쪽만, 동 쪽(/pages/)은 넣지 않는다."""
    import build_site
    new_since = new_since or since
    hashes = json.loads((ROOT / "data/page_hashes.json").read_text(encoding="utf-8"))
    core, cases = sitemap_paths("sitemap-core.xml"), sitemap_paths("sitemap-cases.xml")

    def lastmod(p: str) -> str:
        return (hashes.get(hash_key(p)) or {}).get("lastmod", "")

    changed = [p for p in core + cases if lastmod(p) >= since]
    wide = [p for p in core + cases if lastmod(p) >= new_since]      # 새로 만든 쪽·사례는 지난번 판을 고른 날 뒤부터 본다
    new = {p for p in wide if published(hash_key(p)) >= new_since}
    try:      # 손님이 치는 말 시험(scripts/phrase_test.py): 넣은 쪽 A 와 그대로 둔 쪽 B 는 순서대로 짝이다
        pt = json.loads((ROOT / "data/phrase_test.json").read_text(encoding="utf-8"))
        gu = {g["slug"]: "/gu/" + build_site.gu_file(g["sido"], g["sigungu"])
              for g in json.loads((ROOT / "data/gu.json").read_text(encoding="utf-8")) if g.get("slug")}
    except Exception:  # noqa: BLE001
        pt, gu = {}, {}
    path_of = lambda slug: gu.get(slug, "")       # noqa: E731
    test_a = [path_of(x) for x in pt.get("A", [])]
    test_b = [path_of(x) for x in pt.get("B", [])]
    pilot = {path_of(x) for x in pt.get("pilot", [])}
    city_a = {path_of(x) for x in pt.get("city_A", [])}
    in_test = set(test_a) | set(test_b)
    rows, used = [], set()

    live = set(core + cases)

    def add(p: str, why: str, pair: int = 0) -> None:
        if p and p not in used and p in live:
            used.add(p)
            rows.append({"path": p, "why": why, **({"pair": pair} if pair else {})})

    order = lambda p: (not p.startswith("/si/"), not p.startswith("/qna/"), not p.startswith("/cases/"), p)   # noqa: E731
    def renamed(p: str) -> bool:      # 2026-07-01 에 이름이 바뀐 구 — 소개 칸에 옛 이름 한 줄이 든 쪽(build_gu.renamed_gu_line)
        f = ROOT / p.lstrip("/")
        return p.startswith("/gu/") and f.exists() and "2026년 7월 1일부터" in f.read_text(encoding="utf-8")

    for p in sorted(new, key=order):
        add(p, "새로 만든 쪽")
    for p in sorted(p for p in changed if p in pilot):
        add(p, "네이버 방문이 끊기거나 크게 준 곳")
    for p in sorted(p for p in changed if p not in in_test and p not in city_a and renamed(p)):
        add(p, "이름이 바뀐 구 — 옛 이름 줄 넣음")
    city_b = {path_of(x) for x in pt.get("city_B", [])}
    if any(p in changed for p in city_a):        # 큰 시 두 묶음(질문만 넣은 시 / 시 전체 쪽을 만든 시)은 같은 날 같이 넣는다
        for p in sorted(city_a):
            add(p, "큰 시의 구 쪽 — 질문 넣음")
        for p in sorted(city_b):
            add(p, "큰 시의 구 쪽 — 시 전체 쪽을 만든 시")
    for p in sorted((p for p in wide if p.startswith("/cases/")), key=lambda p: (lastmod(p), p), reverse=True):
        add(p, "사례 — 새로 올라오거나 이야기가 붙음")
    rank = gu_rank()
    recent = lambda p: tuple(-int(x) for x in lastmod(p).split("-"))      # noqa: E731 — 최근에 고친 것 먼저
    for p in sorted((p for p in changed if p.startswith("/gu/") and p not in in_test and p not in used),
                    key=lambda p: (recent(p), rank.get(p, 9999), p)):
        add(p, "구·시군 쪽 — 본문 바뀜")
    for k, (a, b) in enumerate(zip(test_a, test_b), 1):
        if a in changed or b in changed:
            add(a, "시험 — 질문 넣은 쪽", k)
            add(b, "시험 — 그 짝(그대로 둔 쪽)", k)
    hub = lambda p: (p != "/", not p.startswith("/si/"), not p.startswith("/qna/"), p)      # noqa: E731 — 첫 화면 → 시·도 → 질문 사전 → 안내
    for p in sorted((p for p in changed if p not in used), key=hub):
        add(p, "그 밖에 바뀐 쪽")
    base = site_base()
    for r in rows:
        r["url"] = base + urllib.parse.quote(r["path"], safe="/-_.~")
        r["name"] = r["path"].lstrip("/") or "첫 화면"
    return rows


def chunks(rows: list[dict], n: int) -> list[list[dict]]:
    """n개씩 나누되, 시험의 짝(같은 pair 값이 이어진 줄)은 날 사이에 가르지 않는다 — 한 묶음이 n보다 한두 개 적을 수 있다."""
    groups, i = [], 0
    while i < len(rows):
        j = i + 1
        while rows[i].get("pair") and j < len(rows) and rows[j].get("pair") == rows[i]["pair"]:
            j += 1
        groups.append(rows[i:j])
        i = j
    out: list[list[dict]] = []
    cur: list[dict] = []
    for g in groups:
        if cur and len(cur) + len(g) > n:
            out.append(cur)
            cur = []
        cur = cur + g
    if cur:
        out.append(cur)
    return out


def with_carry(rows: list[dict], specs: list[str]) -> list[dict]:
    """--carry "<옛 판 index.html>:3,4" — 옛 판의 그 묶음들에서, 새 목록에 없고 지금도 사이트맵에 있는 쪽을 합친다.
    구·시군·시·도 쪽은 시험 쪽 앞에, 사례 쪽은 맨 뒤에."""
    if not specs:
        return rows
    base = site_base()
    live = set(sitemap_paths("sitemap-core.xml") + sitemap_paths("sitemap-cases.xml"))
    have = {r["path"] for r in rows}
    extra: list[dict] = []
    for spec in specs:
        path, _, days = spec.rpartition(":")
        want = {int(x) for x in days.split(",") if x.strip()}
        for i, d in enumerate(data_from_page(path)["days"], 1):
            if i not in want:
                continue
            for r in d["rows"]:
                p = urllib.parse.unquote(r["url"])[len(base):]
                if p in have or p not in live:
                    continue
                have.add(p)
                kind = "사례 쪽" if p.startswith("/cases/") else "시·도 쪽" if p.startswith("/si/") else "구·시군 쪽"
                extra.append({"path": p, "why": f"지난 판에서 남은 것 — {kind}", "name": p.lstrip("/") or "첫 화면",
                              "url": base + urllib.parse.quote(p, safe="/-_.~")})
    first = [r for r in extra if not r["path"].startswith("/cases/")]
    last = [r for r in extra if r["path"].startswith("/cases/")]
    at = next((i for i, r in enumerate(rows) if r.get("pair")), len(rows))
    return rows[:at] + first + rows[at:] + last


def with_pins(rows: list[dict], pins: list[str], n: int) -> list[dict]:
    """--pin "2:/gu/강릉시-폐차장.html|까닭" — 그 쪽을 그날 묶음 맨 앞에 끼운다(이미 목록에 있으면 옮김). 앞 묶음은 그대로다."""
    base = site_base()
    for pin in pins:
        day, _, rest = pin.partition(":")
        path, _, why = rest.partition("|")
        path = urllib.parse.unquote(path.strip())
        if not (ROOT / path.lstrip("/")).exists():
            raise SystemExit(f"--pin: 그런 쪽이 없음 {path}")
        rows = [r for r in rows if r["path"] != path]
        at = min((int(day) - 1) * n, len(rows))
        rows.insert(at, {"path": path, "why": why.strip() or "따로 넣음", "name": path.lstrip("/"),
                         "url": base + urllib.parse.quote(path, safe="/-_.~")})
    return rows


def cmd_pick(args) -> int:
    rows = with_pins(with_carry(pick_changed(args.since, args.new_since) if args.since else pick(), args.carry), args.pin, args.per_day)
    days = chunks(rows, args.per_day)
    lines = [f"# 네이버 수집 요청판 주소 ({date.today().isoformat()} 고름, {len(rows)}개 · {len(days)}묶음)", "",
             "고른 기준은 `scripts/request_board.py` 맨 위. 넣은 날은 아래 묶음 제목 옆에 적는다.", ""]
    for i, d in enumerate(days, 1):
        lines += [f"## {i}일차 ({len(d)}개)", ""]
        lines += [f"- {r['url']} — {r['name']} ({r['why']})" for r in d]
        lines.append("")
    text = "\n".join(lines)
    if args.write:
        out = ROOT / args.write
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"{len(rows)}개 · {len(days)}묶음 → {args.write}")
    else:
        print(text)
    by = {}
    for r in rows:
        k = r["why"].split("(")[0].split(" — ")[0]
        by[k] = by.get(k, 0) + 1
    print(" · ".join(f"{k} {v}" for k, v in by.items()), file=sys.stderr)
    return 0


PAGE = r"""<title>__TITLE__</title>
<meta name="claude:viewport-fit-sides" content="cover">
<meta name="claude:search" content="폐차119 네이버 수집 요청판. 네이버 서치어드바이저 웹 페이지 수집에 넣을 주소를 하루 묶음으로 나눈 목록입니다. 단추를 누르면 다음 주소가 복사되고 그 줄이 초록색 넣음으로 바뀝니다. 색인 요청 체크리스트.">
<style>
/* 설계 한 줄: 화면 아래에 늘 붙어 있는 큰 단추 하나. 누르면 다음 주소가 복사되고, 그 줄이 초록 "넣음"으로 바뀌고, 다음 줄에 테두리가 옮겨 간다. */
:root{--bg:#f1f3f6;--surface:#fff;--ink:#16212c;--muted:#5a6775;--line:#d5dbe3;--accent:#c4202f;--accent-ink:#fff;
  --done:#17734c;--done-soft:#dff1e7;--done-line:#b9dfc9;--chip:#e3e8ee;--note:#6a4c00;--note-soft:#fff3d2;
  --font:"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",system-ui,sans-serif;--mono:ui-monospace,"D2Coding",Consolas,monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#11161c;--surface:#1a2129;--ink:#e7ecf1;--muted:#9aa7b4;--line:#2d3743;
  --accent:#ff6b78;--accent-ink:#1d0b0e;--done:#62d2a0;--done-soft:#153224;--done-line:#245a40;--chip:#27313c;--note:#f0d78a;--note-soft:#3a3013;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#11161c;--surface:#1a2129;--ink:#e7ecf1;--muted:#9aa7b4;--line:#2d3743;
  --accent:#ff6b78;--accent-ink:#1d0b0e;--done:#62d2a0;--done-soft:#153224;--done-line:#245a40;--chip:#27313c;--note:#f0d78a;--note-soft:#3a3013;color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--font);font-size:15px;line-height:1.6}
.wrap{max-width:820px;margin:0 auto;padding-block:24px 170px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:flex;flex-direction:column;gap:16px}
h1{font-size:24px;line-height:1.25;margin:0;text-wrap:balance}
.lead{margin:6px 0 0;color:var(--muted)}
.how{background:var(--note-soft);color:var(--note);border-radius:12px;padding:10px 16px}
.how summary{cursor:pointer;font-weight:700}
.how ol{margin:6px 0 4px;padding-left:20px}
.how a{color:inherit;font-weight:700}
.total{display:flex;align-items:center;gap:12px}
.count{font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}
.meter{flex:1;height:8px;border-radius:99px;background:var(--chip);overflow:hidden}
.meter i{display:block;height:100%;width:0;background:var(--done)}
.days{display:flex;flex-wrap:wrap;gap:8px}
.day{border:1px solid var(--line);background:var(--surface);color:var(--ink);border-radius:99px;padding:6px 14px;font:inherit;font-size:14px;font-variant-numeric:tabular-nums;cursor:pointer}
.day[aria-pressed="true"]{border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent);font-weight:700}
.day.full{background:var(--done-soft);border-color:var(--done-line);color:var(--done)}
.sub{margin:0;color:var(--muted);font-size:13px}
.list{display:flex;flex-direction:column;gap:8px}
.row{display:flex;align-items:center;gap:10px;background:var(--surface);border:2px solid transparent;border-radius:10px;padding:10px 12px;scroll-margin:90px 0 170px}
.row .n{flex:0 0 26px;color:var(--muted);font-size:13px;text-align:right;font-variant-numeric:tabular-nums}
.row .t{flex:1;min-width:0}
.row .t b{display:block;font-size:15px;overflow-wrap:anywhere}
.row .t code{display:block;font-family:var(--mono);font-size:12px;color:var(--muted);overflow-wrap:anywhere}
.row .act{flex:0 0 auto;display:flex;align-items:center;gap:8px;flex-wrap:wrap;justify-content:flex-end}
.row.next{border-color:var(--accent)}
.row.done{background:var(--done-soft);border-color:var(--done-soft)}
.row.done .t b,.row.done .t code{color:var(--done)}
.row.just{border-color:var(--done)}
.tag{color:var(--done);font-weight:700;font-size:13px;white-space:nowrap}
.btn{border:1px solid var(--line);background:var(--surface);color:var(--ink);border-radius:8px;padding:6px 12px;font:inherit;font-size:14px;font-weight:700;cursor:pointer;white-space:nowrap}
.row.next .btn.copy{border-color:var(--accent);color:var(--accent)}
.undo{border:0;background:none;color:var(--done);font:inherit;font-size:13px;text-decoration:underline;cursor:pointer;padding:4px 2px;white-space:nowrap}
button:focus-visible{outline:3px solid var(--ink);outline-offset:2px}
.dock{position:fixed;left:0;right:0;bottom:0;z-index:5;background:var(--bg);border-top:1px solid var(--line);
  padding:10px max(16px,env(safe-area-inset-right,0px)) calc(10px + env(safe-area-inset-bottom,0px)) max(16px,env(safe-area-inset-left,0px))}
.dock .in{max-width:820px;margin:0 auto}
.go{display:block;width:100%;min-height:58px;border:0;border-radius:12px;background:var(--accent);color:var(--accent-ink);font:inherit;font-size:18px;font-weight:700;cursor:pointer;overflow-wrap:anywhere}
.go:disabled{background:var(--done-soft);color:var(--done);cursor:default}
.msg{min-height:22px;margin:6px 0 0;text-align:center;font-size:14px;color:var(--done);font-weight:700;overflow-wrap:anywhere}
.msg.bad{color:var(--accent)}
@media (max-width:520px){.row{flex-wrap:wrap}.row .act{flex:1 0 100%;justify-content:flex-start;padding-left:36px}}
</style>
<div class="wrap">
  <header>
    <h1>__TITLE__</h1>
    <p class="lead">__LEAD__</p>
  </header>
  <details class="how" id="how">
    <summary>하는 법 (하루 한 묶음, 5~10분)</summary>
    <ol>
      <li>크롬 새 탭에서 <a href="__CONSOLE__" target="_blank" rel="noopener">네이버 서치어드바이저</a>를 열고 pyecha119.com → 왼쪽 메뉴 요청 → 웹 페이지 수집으로 갑니다.</li>
      <li>이 화면 맨 아래의 큰 단추 [다음 주소 복사]를 누릅니다. 복사된 줄은 초록색 "넣음"으로 바뀝니다.</li>
      <li>서치어드바이저의 주소 칸에 붙여 넣고(Ctrl+V) [확인]을 누릅니다. 묶음이 끝날 때까지 2번과 3번을 되풀이합니다.</li>
    </ol>
    네이버는 하루 50개까지 받습니다. 다른 일을 하다 돌아오면 테두리가 있는 줄이 다음에 넣을 주소입니다.
  </details>
  <div class="total"><span class="count" id="count"></span><span class="meter"><i id="meter"></i></span></div>
  <nav class="days" id="days" aria-label="묶음 고르기"></nav>
  <p class="sub" id="sub"></p>
  <main class="list" id="list"></main>
</div>
<div class="dock"><div class="in">
  <button class="go" id="go" type="button"></button>
  <p class="msg" id="msg" aria-live="polite"></p>
</div></div>
<script id="board-data" type="application/json">__DATA__</script>
<script>
(function () {
  var DATA = JSON.parse(document.getElementById('board-data').textContent);
  var KEY = 'naver-request-board-' + DATA.id;
  var done = {}, last = '';
  try { (JSON.parse(localStorage.getItem(KEY) || '[]') || []).forEach(function (u) { done[u] = true; }); } catch (e) {}
  try { last = localStorage.getItem(KEY + '-last') || ''; } catch (e) {}
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(Object.keys(done))); localStorage.setItem(KEY + '-last', last); } catch (e) {}
  }
  function copy(text) {
    function old() {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      var ok = false; try { ok = document.execCommand('copy'); } catch (e) {}
      document.body.removeChild(ta); return ok;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return old(); });
    }
    return Promise.resolve(old());
  }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function K(r) { return r.key || r.url; }
  function left(d) { var n = 0; d.rows.forEach(function (r) { if (!done[K(r)]) n++; }); return n; }
  function nextOf(d) { for (var i = 0; i < d.rows.length; i++) { if (!done[K(d.rows[i])]) return d.rows[i]; } return null; }

  var total = 0; DATA.days.forEach(function (d) { total += d.rows.length; });
  var active = 0;
  for (var i = 0; i < DATA.days.length; i++) { active = i; if (left(DATA.days[i]) > 0) break; }
  var daysEl = document.getElementById('days'), listEl = document.getElementById('list'), subEl = document.getElementById('sub');
  var go = document.getElementById('go'), msg = document.getElementById('msg');
  var chips = [], rowEls = [];
  function say(text, bad) { msg.textContent = text; msg.classList.toggle('bad', !!bad); }

  DATA.days.forEach(function (d, di) {
    var b = el('button', 'day'); b.type = 'button'; b.id = 'day-' + (di + 1);
    b.addEventListener('click', function () { active = di; build(); paint(); say(''); });
    daysEl.appendChild(b); chips.push(b);
  });

  function take(r, mark) {
    copy(r.url).then(function (ok) {
      if (!ok) { say('복사가 안 됐습니다. 그 줄의 [복사]를 한 번 더 눌러 보시고, 그래도 안 되면 채팅에 알려 주세요.', true); return; }
      if (mark) { done[K(r)] = true; }
      last = K(r); save(); paint();
      say('복사했습니다: ' + r.title + ' → 서치어드바이저 칸에 Ctrl+V, 확인');
      var nx = nextOf(DATA.days[active]);
      rowEls.forEach(function (x) { if (nx && x.r === nx) { x.row.scrollIntoView({ block: 'nearest' }); } });
    });
  }

  function build() {
    listEl.textContent = ''; rowEls = [];
    var d = DATA.days[active];
    d.rows.forEach(function (r, i) {
      var row = el('div', 'row');
      row.appendChild(el('span', 'n', String(i + 1)));
      var t = el('div', 't'); t.appendChild(el('b', '', r.title)); t.appendChild(el('code', '', r.show)); row.appendChild(t);
      var act = el('div', 'act'); row.appendChild(act);
      listEl.appendChild(row); rowEls.push({ row: row, act: act, r: r, state: '' });
    });
  }

  function paint() {
    var all = 0;
    DATA.days.forEach(function (d, di) {
      var n = d.rows.length - left(d); all += n;
      chips[di].textContent = (d.chip || (di + 1) + '일차') + ' ' + n + '/' + d.rows.length + (n >= d.rows.length ? ' ✓' : '');
      chips[di].classList.toggle('full', n >= d.rows.length);
      chips[di].setAttribute('aria-pressed', di === active ? 'true' : 'false');
    });
    document.getElementById('count').textContent = '넣음 ' + all + ' / ' + total;
    document.getElementById('meter').style.width = (total ? Math.round(all * 100 / total) : 0) + '%';
    var d = DATA.days[active], nx = nextOf(d), n = d.rows.length - left(d);
    subEl.textContent = d.label + ' — ' + d.sub;
    rowEls.forEach(function (x) {
      var st = done[K(x.r)] ? (K(x.r) === last ? 'just' : 'done') : (x.r === nx ? 'next' : 'todo');
      if (st === x.state) return;
      x.state = st;
      x.row.className = 'row' + (st === 'just' ? ' done just' : st === 'todo' ? '' : ' ' + st);
      x.act.textContent = '';
      if (st === 'done' || st === 'just') {
        x.act.appendChild(el('span', 'tag', st === 'just' ? '방금 넣음' : '넣음'));
        var u = el('button', 'undo', '되돌리기'); u.type = 'button';
        u.addEventListener('click', function () { delete done[K(x.r)]; if (last === K(x.r)) last = ''; save(); paint(); say('되돌렸습니다: ' + x.r.title); });
        var a = el('button', 'btn', '다시 복사'); a.type = 'button';
        a.addEventListener('click', function () { take(x.r, false); });
        x.act.appendChild(u); x.act.appendChild(a);
      } else {
        var c = el('button', 'btn copy', '복사'); c.type = 'button';
        c.addEventListener('click', function () { take(x.r, true); });
        x.act.appendChild(c);
      }
    });
    if (nx) { go.disabled = false; go.textContent = '다음 주소 복사 · ' + nx.title + ' (' + (n + 1) + '/' + d.rows.length + ')'; }
    else { go.disabled = true; go.textContent = (d.chip || (active + 1) + '일차') + ' 끝 (' + n + '/' + d.rows.length + ')'; }
  }

  go.addEventListener('click', function () { var nx = nextOf(DATA.days[active]); if (nx) take(nx, true); });
  build(); paint();
  var d0 = DATA.days[active];
  if (!nextOf(d0)) { say('이 묶음은 끝났습니다. 네이버는 하루 50개까지라 다음 묶음은 내일 하세요.'); }
  else if (left(d0) === d0.rows.length && active === 0) { document.getElementById('how').open = true; }
  else { rowEls.forEach(function (x) { if (x.state === 'next') x.row.scrollIntoView({ block: 'center' }); }); }
})();
</script>
"""


def requested() -> dict[str, date]:
    """병한님이 넣으신 쪽 → 마지막으로 넣은 날(docs/index-requests.md 의 "날짜 … 네이버 … 추가(손으로)" 칸)."""
    out: dict[str, date] = {}
    base, day = site_base(), None
    for line in REQ_LOG.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            m = re.match(r"## (\d{4}-\d{2}-\d{2}) .*네이버.*추가\(손으로\)", line)
            day = date.fromisoformat(m.group(1)) if m else None
        elif day and line.startswith("- " + base):
            p = urllib.parse.unquote(line[2:].split(" ", 1)[0])[len(base):]
            if p not in out or out[p] < day:
                out[p] = day
    return out


def load_state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(st: dict) -> None:
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def full_rows(rows: list[dict]) -> list[dict]:
    base = site_base()
    for r in rows:
        r["url"] = base + urllib.parse.quote(r["path"], safe="/-_.~")
        r["name"] = r["path"].lstrip("/") or "첫 화면"
    return rows


def rows_from_doc(doc: str, days: set[int]) -> list[dict]:
    """고른 주소 문서(pick --write 꼴)의 그 묶음들 → 줄. 시험의 넣은 쪽 바로 뒤에 그 짝이 오면 짝으로 묶는다."""
    base, rows, day, k = site_base(), [], 0, 0
    for line in (ROOT / doc).read_text(encoding="utf-8").splitlines():
        m = re.match(r"## (\d+)일차", line)
        if m:
            day = int(m.group(1))
        elif line.startswith("- " + base) and day in days:
            url, _, rest = line[2:].partition(" — ")
            why = rest[rest.index("(") + 1:-1] if "(" in rest else ""
            r = {"path": urllib.parse.unquote(url)[len(base):], "why": why}
            if why.startswith("시험 — 질문"):
                k += 1
                r["pair"] = 1000 + k
            elif why.startswith("시험 — 그 짝") and rows and rows[-1].get("pair"):
                r["pair"] = rows[-1]["pair"]
            rows.append(r)
    return rows


def roll_rows(st: dict, today: date) -> tuple[list[dict], dict]:
    """남은 줄 + 지난번 뒤에 생긴 것 → 새 줄. (줄, 센 것)"""
    live = set(sitemap_paths("sitemap-core.xml") + sitemap_paths("sitemap-cases.xml"))
    queue = [r for r in st.get("rows", []) if r["path"] in live]
    gone = len(st.get("rows", [])) - len(queue)
    have = {r["path"] for r in queue}
    req = requested()

    def ok(r: dict) -> bool:
        last = req.get(r["path"])
        return r["path"] not in have and not (last and (today - last).days < REDO_DAYS)

    picked = pick_changed(st.get("rolled") or today.isoformat())
    pairs: dict[int, list[dict]] = {}
    for r in picked:
        if r.get("pair"):
            pairs.setdefault(r["pair"], []).append(r)
    front, back = [], []
    for r in picked:
        if r.get("pair"):
            both = pairs[r["pair"]]
            if len(both) != 2 or not all(ok(x) for x in both):      # 짝은 둘 다 넣을 수 있을 때만
                continue
        elif not ok(r):
            continue
        row = {"path": r["path"], "why": r["why"], **({"pair": r["pair"]} if r.get("pair") else {})}
        if r["path"] in req:                                         # 다시 넣는 쪽 — 옛 넣음 표시가 남지 않게
            row["key"] = site_base() + urllib.parse.quote(r["path"], safe="/-_.~") + "|" + today.isoformat()
            row["why"] = r["why"] + f" · 다시 넣기(지난번 {req[r['path']].month}/{req[r['path']].day})"
        (front if r["why"].split(" — ")[0] in FRONT else back).append(row)
    return front + queue + back, {"front": len(front), "back": len(back), "gone": gone, "kept": len(queue)}


def day_chunks(rows: list[dict], start: date, n: int) -> list[dict]:
    days = []
    for i, d in enumerate(chunks(full_rows(rows), n)):
        day = start + timedelta(days=i)
        kinds: dict[str, int] = {}
        for r in d:
            k = r["why"].split("(")[0].split(" — ")[0].split(" · ")[0]
            kinds[k] = kinds.get(k, 0) + 1
        days.append({"chip": ("오늘 " if i == 0 else "") + f"{day.month}/{day.day}({WEEKDAY[day.weekday()]})",
                     "label": f"{day.month}월 {day.day}일({WEEKDAY[day.weekday()]}) · {len(d)}개",
                     "sub": " · ".join(f"{k} {v}" for k, v in kinds.items()),
                     "rows": [{"url": r["url"], "name": r["name"], "why": r["why"], **({"key": r["key"]} if r.get("key") else {})} for r in d]})
    return days


def write_page(data: dict, title: str, lead: str, out: Path) -> int:
    for d in data["days"]:
        for r in d["rows"]:
            r["title"], r["show"] = nice(r["name"])
    page = (PAGE.replace("__TITLE__", html.escape(title)).replace("__LEAD__", html.escape(lead))
            .replace("__CONSOLE__", CONSOLE)
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    return len(page)


def write_board_doc(days: list[dict], today: date, counts: dict) -> None:
    n = sum(len(d["rows"]) for d in days)
    lines = [f"# 네이버 수집 요청판 — 지금 판 ({today.isoformat()} 아침 기준, {n}개 · {len(days)}묶음)", "",
             "`python3 scripts/request_board.py roll` 이 다시 씁니다(손으로 고치지 않음). 병한님은 늘 맨 앞 묶음만 넣습니다. "
             "넣으신 묶음은 `request_board.py entered` 가 `docs/index-requests.md` 로 옮깁니다.",
             f"이번에: 새로 앞에 넣은 것 {counts['front']} · 뒤에 넣은 것 {counts['back']} · 사이트맵에서 빠져 뺀 것 {counts['gone']}.", ""]
    for i, d in enumerate(days, 1):
        lines += [f"## {i}번째 묶음 — {d['label']}", ""]
        lines += [f"- {r['url']} — {r['name']} ({r['why']})" for r in d["rows"]]
        lines.append("")
    (ROOT / BOARD_DOC).write_text("\n".join(lines), encoding="utf-8")


def cmd_roll(args) -> int:
    today = date.fromisoformat(args.today) if args.today else date.today()
    st = load_state()
    if args.init:                       # 처음 한 번: 옛 고른 문서의 안 넣은 묶음으로 줄을 세움
        doc, _, days = args.init.rpartition(":")
        st = {"id": args.id or "2026-12-31", "rolled": args.since or today.isoformat(),
              "rows": rows_from_doc(doc, {int(x) for x in days.split(",")})}
    if not st:
        raise SystemExit("줄이 없음 — 처음에는 --init <고른 문서>:3,4,5,6 --since YYYY-MM-DD 로 세웁니다")
    before = [r["path"] for r in st.get("rows", [])]
    rows, counts = roll_rows(st, today)
    same = [r["path"] for r in rows] == before and st.get("rolled") and not args.init
    st["rows"] = [{k: v for k, v in r.items() if k in ("path", "why", "pair", "key")} for r in rows]
    st["rolled"] = today.isoformat()
    st["per_day"] = args.per_day
    days = day_chunks(rows, today, args.per_day)
    print(f"이어 가기({today.isoformat()}): {len(rows)}개 · {len(days)}묶음 — 앞에 넣음 {counts['front']} · 뒤에 넣음 {counts['back']} · "
          f"빠진 쪽 {counts['gone']} · 그대로 {counts['kept']}" + (" · 줄은 어제와 같음" if same else ""))
    for d in days[:3]:
        print(" ", d["chip"], "|", d["sub"])
    if args.dry:
        return 0
    save_state(st)
    write_board_doc(days, today, counts)
    if args.out:
        lead = (f"날마다 넣는 판입니다. 늘 맨 앞 '오늘' 묶음만 넣으시면 됩니다(지금 {len(rows)}개 · {len(days)}묶음 남음). "
                "새로 만든 쪽이 생기면 아침마다 맨 앞에 채워 두고, 날짜가 바뀌면 묶음도 다시 나뉩니다. "
                "복사한 줄은 초록색 '넣음'으로 바뀌고 이 브라우저에 남습니다.")
        kb = write_page({"id": st["id"], "days": days}, args.title or "폐차119 네이버 수집 요청판", lead, Path(args.out)) // 1024
        print(f"  판: {Path(args.out) / 'index.html'} ({kb}KB)")
    return 0


def cmd_entered(args) -> int:
    today = date.fromisoformat(args.today) if args.today else date.today()
    st = load_state()
    days = chunks(full_rows(st.get("rows", [])), st.get("per_day", 50))
    if not 1 <= args.day <= len(days):
        raise SystemExit(f"그런 묶음이 없음(지금 {len(days)}묶음)")
    did = days[args.day - 1]
    text = REQ_LOG.read_text(encoding="utf-8").rstrip("\n")
    text += (f"\n\n## {today.isoformat()} 네이버 추가(손으로)\n\n요청판(`{BOARD_DOC}`, {st.get('rolled', '')} 아침 판)의 {args.day}번째 묶음 {len(did)}개 — {args.note}\n\n"
             + "\n".join(f"- {r['url']} — {r['name']} ({r['why']})" for r in did) + "\n")
    REQ_LOG.write_text(text, encoding="utf-8")
    gone = {r["path"] for r in did}
    st["rows"] = [{k: v for k, v in r.items() if k in ("path", "why", "pair", "key")} for r in st["rows"] if r["path"] not in gone]
    save_state(st)
    print(f"적음: {len(did)}개 → {REQ_LOG.relative_to(ROOT)} · 남은 줄 {len(st['rows'])}개")
    return 0


def cmd_queue(args) -> int:
    st = load_state()
    rows = st.get("rows", [])
    print(f"남은 줄 {len(rows)}개 · {len(chunks(rows, st.get('per_day', 50)))}묶음 (마지막 이어 가기 {st.get('rolled', '없음')})")
    return 0


def nice(path: str) -> tuple[str, str]:
    """줄에 굵게 보일 이름과 그 아래 보일 주소(한글 그대로). 복사되는 것은 인코딩한 주소다."""
    path = "/" + path.lstrip("/")
    show = site_base().split("//", 1)[-1] + path
    stem = path.rsplit("/", 1)[-1].replace(".html", "")
    if path.startswith("/gu/"):
        return stem.replace("-폐차장", "").replace("-", " "), show
    if path.startswith("/si/"):
        name = stem.replace("-폐차장", "")
        try:
            cities = {c["city"] for c in json.loads((ROOT / "data/city.json").read_text(encoding="utf-8"))}
        except Exception:  # noqa: BLE001
            cities = set()
        return name + (" (시 전체 쪽)" if name in cities else " (시·도)"), show
    if path.startswith("/guide/"):
        return "안내: " + (stem.replace("-", " ") or "목록"), show
    if path.startswith("/qna/"):
        return ("질문 사전 목록" if not stem else "질문: " + stem.replace("-", " ")), show
    if path.startswith("/cases/"):
        try:
            for c in json.loads((ROOT / "cases/index.json").read_text(encoding="utf-8")):
                if c.get("slug") == stem:
                    where = " ".join(x for x in (c.get("sigungu") or c.get("sido"), c.get("dong")) if x)
                    return f"사례: {where} {c.get('car', '')}".strip(), show
        except Exception:
            pass
        return "사례: " + stem, show
    return stem or "첫 화면", show


def data_from_page(path: str) -> dict:
    """이미 만든 판(index.html)에서 묶음을 그대로 읽는다 — 넣기 시작한 판의 모양만 바꿀 때 목록과 '넣음' 기록이 어긋나지 않게."""
    m = re.search(r'<script id="board-data" type="application/json">(.*?)</script>', Path(path).read_text(encoding="utf-8"), re.S)
    if not m:
        raise SystemExit(f"--from-page: 판 자료를 못 찾음 {path}")
    return json.loads(m.group(1).replace("<\\/", "</"))


def cmd_page(args) -> int:
    if args.from_page:
        data = data_from_page(args.from_page)
        days = data["days"]
        rows = [r for d in days for r in d["rows"]]
    else:
        rows = with_pins(with_carry(pick_changed(args.since, args.new_since) if args.since else pick(), args.carry), args.pin, args.per_day)
        start = date.fromisoformat(args.start)
        days = []
        for i, d in enumerate(chunks(rows, args.per_day)):
            day = start + timedelta(days=i)
            kinds: dict[str, int] = {}
            for r in d:
                k = r["why"].split("(")[0].split(" — ")[0]
                kinds[k] = kinds.get(k, 0) + 1
            days.append({"label": f"{i + 1}일차 · {day.month}월 {day.day}일({WEEKDAY[day.weekday()]}) · {len(d)}개",
                         "sub": " · ".join(f"{k} {v}" for k, v in kinds.items()),
                         "rows": [{"url": r["url"], "name": r["name"], "why": r["why"]} for r in d]})
        data = {"id": args.id or args.start, "days": days}
    for d in days:
        for r in d["rows"]:
            r["title"], r["show"] = nice(r["name"])
    title = args.title or "폐차119 네이버 수집 요청판"
    lead = args.lead or ((f"새로 만든 쪽과 고친 쪽 {len(rows)}개를 {len(days)}묶음으로 나눴습니다. " if getattr(args, "since", "") else
                          f"네이버 검색에서 들어온 적이 없는 쪽 {len(rows)}개를 {len(days)}묶음으로 나눴습니다. ")
                         + "복사한 줄은 초록색 '넣음'으로 바뀌고 이 브라우저에 남습니다.")
    page = (PAGE.replace("__TITLE__", html.escape(title)).replace("__LEAD__", html.escape(lead))
            .replace("__CONSOLE__", CONSOLE)
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    print(f"{len(rows)}개 · {len(days)}묶음 · {len(page) // 1024}KB → {out / 'index.html'}")
    for d in days:
        print(" ", d["label"], "|", d["sub"])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("--per-day", type=int, default=50)
    p.add_argument("--write", default="")
    p.add_argument("--since", default="", help="이 날짜(YYYY-MM-DD)부터 새로 만든 쪽·본문이 바뀐 쪽을 고름(없으면 네이버 방문 기록이 없는 쪽)")
    p.add_argument("--pin", action="append", default=[], help='"날번호:/쪽 경로|까닭" — 그날 묶음 맨 앞에 끼움')
    p.add_argument("--carry", action="append", default=[], help='"<옛 판 index.html>:3,4" — 옛 판의 그 묶음에서 남은 쪽을 합침')
    p.add_argument("--new-since", default="", help="새로 만든 쪽·사례만은 이 날짜부터(없으면 --since 와 같음)")
    p.set_defaults(fn=cmd_pick)
    p = sub.add_parser("page")
    p.add_argument("--out", required=True)
    p.add_argument("--start", default="", help="1일차 날짜 YYYY-MM-DD(--from-page 때는 없어도 됨)")
    p.add_argument("--per-day", type=int, default=50)
    p.add_argument("--title", default="")
    p.add_argument("--lead", default="")
    p.add_argument("--from-page", default="", help="이미 만든 판(index.html)의 묶음을 그대로 씀(다시 고르지 않음)")
    p.add_argument("--since", default="", help="이 날짜(YYYY-MM-DD)부터 새로 만든 쪽·본문이 바뀐 쪽을 고름")
    p.add_argument("--pin", action="append", default=[], help='"날번호:/쪽 경로|까닭" — 그날 묶음 맨 앞에 끼움')
    p.add_argument("--carry", action="append", default=[], help='"<옛 판 index.html>:3,4" — 옛 판의 그 묶음에서 남은 쪽을 합침')
    p.add_argument("--id", default="", help="판 이름표(넣음 표시를 브라우저에 남기는 열쇠). 없으면 --start 날짜")
    p.add_argument("--new-since", default="", help="새로 만든 쪽·사례만은 이 날짜부터(없으면 --since 와 같음)")
    p.set_defaults(fn=cmd_page)
    p = sub.add_parser("roll")
    p.add_argument("--out", default="", help="판(index.html)을 쓸 폴더. 없으면 줄과 문서만 고침")
    p.add_argument("--per-day", type=int, default=50)
    p.add_argument("--today", default="", help="시험용 날짜")
    p.add_argument("--title", default="")
    p.add_argument("--dry", action="store_true", help="쓰지 않고 보기만")
    p.add_argument("--init", default="", help='처음 한 번: "<고른 문서>:3,4,5,6" 의 묶음으로 줄을 세움')
    p.add_argument("--since", default="", help="--init 과 같이: 이 날짜부터 생긴 것을 새로 봄")
    p.add_argument("--id", default="")
    p.set_defaults(fn=cmd_roll)
    p = sub.add_parser("entered")
    p.add_argument("--day", type=int, default=1)
    p.add_argument("--note", required=True)
    p.add_argument("--today", default="")
    p.set_defaults(fn=cmd_entered)
    p = sub.add_parser("queue")
    p.set_defaults(fn=cmd_queue)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
