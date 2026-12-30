#!/usr/bin/env python3
"""네이버에서 들어오던 방문이 끊긴 구·시군·시·도 쪽 찾기 (2026-12-23 병한님 "우리 게 어디 있는지도 확인했어야지").

왜: 네이버 순위 자동 수집을 11/11 에 끈 뒤로 우리 자리는 "네이버 휴대폰 검색 방문 전체"(ga4_daily.naver_mobile_line,
fault_check 2번)로만 봤다. 12월 초 강릉시 쪽이 네이버에서 안 보이게 됐는데 전체 방문은 그대로(주 150 안팎)라서
3주 동안 아무도 몰랐다. 네이버 검색 화면은 자동으로 볼 수 없으므로(약관·안전 제한, docs/current-rules.md),
GA4 가 날마다 적는 "네이버에서 처음 들어온 쪽"(data/ga4_daily.json 의 landing)으로 쪽마다 따로 본다:
앞 4주에는 방문이 있었는데 최근 2주에 한 번도 없는 구·시군·시·도 쪽 = 끊긴 곳.

  python3 scripts/naver_page_watch.py                 표로 보기
  python3 scripts/naver_page_watch.py report          보고에 옮길 줄(ga4_daily.py report 가 같이 부름)
  python3 scripts/naver_page_watch.py pins --day 2    요청판(request_board.py)에 끼울 --pin 인자
  python3 scripts/naver_page_watch.py --last 2026-12-22   기준일을 정해서(시험용)

- 읽기만 한다. 주소와 방문 수만 다룬다(손님 정보 없음).
- 방문이 적은 쪽은 우연히 0 이 될 수 있다. 그래서 "뚜렷함"(앞 4주 STRONG_PREV 번 이상 — 2주 0 이 우연일 확률 2% 아래)과
  "볼 것"(MIN_PREV 번 이상)을 가른다. 고장 점검(fault_check 2-1)은 뚜렷하고, 막 끊겼고, 아직 안 알린 곳만 캘린더로 알린다.
- 방문이 끊겼다고 네이버에서 빠진 것은 아니다(검색하는 사람이 없던 주일 수 있다). 빠졌는지는 병한님 휴대폰 검색과
  서치어드바이저 "검증 → 문서 상태 확인"으로만 안다. 이 스크립트는 "어디를 볼지"를 고르는 데 쓴다.
- 2026-12-30 세어 본 것(끊긴 곳 진단): 구·시도 쪽은 한 장에 한 주 한 번꼴로 들어온다. 2주에 3번 넘게 들어온 "잘 나오던 쪽"은
  실력이 그대로여도 다음 2주에 4할쯤만 남는 것이 보통이다(10월부터 2주마다 지킨 몫 36~46%, 우연만으로 나오는 몫 38~45%).
  그래서 "볼 것"(3번 → 0)은 대부분 우연이고, 따로 손대지 않는다. 손댈 만한 것은 "뚜렷함"과 아래 "크게 준 곳"뿐이다.
- 크게 준 곳(2026-12-30): 0 은 아니지만 뚝 떨어진 쪽(12월 포천시: 11월에 11일 들어옴 → 12월에 하루). 같은 사람이 하루에 여러 번
  들어온 것을 한 번으로 세려고 방문 수가 아니라 "들어온 날 수"로, 최근 4주와 그 앞 4주를 견준다. 앞 4주 DROP_PREV 일 이상 →
  최근 4주가 그 4분의 1 아래이고, 실력이 그대로일 때 우연히 그렇게 될 확률이 DROP_P 아래일 때만 적는다.
"""
from __future__ import annotations

import argparse
import json
import math
import urllib.parse
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "ga4_daily.json"

RECENT_DAYS = 14     # 최근 창
PREV_DAYS = 28       # 그 앞 창
MIN_PREV = 3         # 앞 창에 이만큼은 와야 "끊김"으로 본다
STRONG_PREV = 8      # 이 이상이면 뚜렷함(고장 점검이 알리는 기준)
NEW_DAYS = 3         # 끊긴 것으로 처음 잡힌 뒤 이 날 수 동안만 고장 점검이 알린다(같은 곳을 몇 주씩 울리지 않게)
MIN_COVER = 35       # 두 창 42일 가운데 landing 자료가 있는 날이 이보다 적으면 판단하지 않는다
DROP_DAYS = 28       # "크게 준 곳": 최근 이 날 수와 그 앞 같은 날 수를 견준다(세는 것은 들어온 날 수)
DROP_PREV = 6        # 앞 창에 들어온 날이 이만큼은 돼야 본다
DROP_P = 0.02        # 실력이 그대로일 때 우연히 이만큼 줄 확률이 이보다 낮을 때만 적는다

# 이미 병한님께 알리고 같이 보고 있는 곳: 쪽 경로 → 알린 날. 알린 날 뒤에 방문이 다시 생겼다가 또 끊기면 그때 다시 알린다.
ACK = {
    "/gu/영종구-폐차장.html": "2026-12-23", "/gu/강릉시-폐차장.html": "2026-12-23", "/si/전남광주-폐차장.html": "2026-12-23",
    "/gu/영양군-폐차장.html": "2026-12-23", "/gu/철원군-폐차장.html": "2026-12-23", "/gu/부평구-폐차장.html": "2026-12-23",
    "/gu/김제시-폐차장.html": "2026-12-23", "/gu/나주시-폐차장.html": "2026-12-23", "/gu/담양군-폐차장.html": "2026-12-23",
    "/gu/성주군-폐차장.html": "2026-12-23", "/gu/해남군-폐차장.html": "2026-12-23",
    "/gu/성남시-중원구-폐차장.html": "2026-12-23", "/gu/이천시-폐차장.html": "2026-12-23",
}


def name(path: str) -> str:
    stem = path.rsplit("/", 1)[-1].removesuffix(".html").removesuffix("-폐차장")
    # /si/ 에는 시·도 쪽("경남-폐차장")과 구가 있는 큰 시의 시 전체 쪽("창원시-폐차장", 2026-12-30 build_city.py)이 같이 있다
    return stem + (("(시 전체)" if stem.endswith("시") else "(시·도)") if path.startswith("/si/") else "")


def mmdd(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.month}/{x.day}"


def naver_rows(days: dict, keys: list[str]) -> tuple[Counter, dict[str, str]]:
    """(쪽 → 네이버에서 들어온 세션 합, 쪽 → 마지막으로 들어온 날). 구·시군(/gu/)·시·도(/si/) 쪽만."""
    c: Counter = Counter()
    seen: dict[str, str] = {}
    for k in keys:
        for r in (days.get(k) or {}).get("landing", []):
            if r.get("bucket") != "네이버" or not r.get("sessions"):
                continue
            p = urllib.parse.unquote(r.get("page", ""))
            if not (p.startswith(("/gu/", "/si/")) and p.endswith("-폐차장.html")):
                continue
            c[p] += r["sessions"]
            seen[p] = max(seen.get(p, ""), k)
    return c, seen


def naver_days(days: dict, keys: list[str]) -> Counter:
    """쪽 → 네이버에서 들어온 '날 수'. 같은 사람이 하루에 여러 번 들어온 것을 한 번으로 센다(구·시군·시·도 쪽만)."""
    c: Counter = Counter()
    for k in keys:
        c.update(naver_rows(days, [k])[0].keys())
    return c


def binom_tail(k: int, n: int) -> float:
    """실력이 그대로라면(두 창에 반반) 뒤 창에 k 일 이하만 들어올 확률."""
    return sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n


def live_pages() -> set[str] | None:
    """지금 있는 쪽 경로(/gu/…). 고장 점검은 scripts·data·docs 만 받은 저장소에서 돌아 gu/ 폴더가 없으므로
    쪽 파일이 아니라 data/page_hashes.json(빌드가 쪽마다 적는 목록)으로 본다. 못 읽으면 None(거르지 않음)."""
    try:
        return {"/" + k for k in json.loads((ROOT / "data" / "page_hashes.json").read_text(encoding="utf-8"))}
    except Exception:  # noqa: BLE001
        return None


def watch(days: dict | None = None, last: date | None = None) -> dict | None:
    """끊긴 곳 목록. 자료가 모자라면 None."""
    if days is None:
        days = json.loads(DATA.read_text(encoding="utf-8"))["days"]
    keys = sorted(k for k in days if "landing" in (days[k] or {}))
    if not keys:
        return None
    last = last or date.fromisoformat(keys[-1])
    rec = [(last - timedelta(days=i)).isoformat() for i in range(RECENT_DAYS)]
    prev = [(last - timedelta(days=i)).isoformat() for i in range(RECENT_DAYS, RECENT_DAYS + PREV_DAYS)]
    have = set(keys)
    if sum(k in have for k in rec + prev) < MIN_COVER or rec[0] not in have:
        return None
    cr, _ = naver_rows(days, rec)
    cp, seen = naver_rows(days, prev)
    c14, _ = naver_rows(days, prev[:RECENT_DAYS])          # 최근 창 바로 앞 2주(쪽 수 견주기)
    live = live_pages()
    lost = []
    for p, n in cp.items():
        if n < MIN_PREV or cr.get(p) or (live is not None and p not in live):
            continue
        gone = (last - date.fromisoformat(seen[p])).days
        lost.append({"path": p, "name": name(p), "prev": n, "last_seen": seen[p], "days": gone,
                     "strong": n >= STRONG_PREV, "new": gone < RECENT_DAYS + NEW_DAYS,
                     "ack": ACK.get(p, "") >= seen[p]})
    lost.sort(key=lambda x: (-x["prev"], x["path"]))
    # 크게 준 곳(2026-12-30): 0 은 아니라서 위에 안 걸리지만 뚝 떨어진 쪽. 최근 4주 대 그 앞 4주, 들어온 날 수로 견준다
    dropped = []
    now_keys = [(last - timedelta(days=i)).isoformat() for i in range(DROP_DAYS)]
    old_keys = [(last - timedelta(days=i)).isoformat() for i in range(DROP_DAYS, 2 * DROP_DAYS)]
    if sum(k in have for k in now_keys + old_keys) >= 2 * DROP_DAYS - 7:
        dn, do = naver_days(days, now_keys), naver_days(days, old_keys)
        lost_paths = {x["path"] for x in lost}
        for p, b in do.items():
            a = dn.get(p, 0)
            if b < DROP_PREV or p in lost_paths or (live is not None and p not in live):
                continue
            if a * 4 <= b and binom_tail(a, a + b) < DROP_P:
                dropped.append({"path": p, "name": name(p), "before": b, "now": a})
        dropped.sort(key=lambda x: (-x["before"], x["path"]))
    return {"last": last.isoformat(), "lost": lost, "dropped": dropped, "pages_recent": len(cr), "pages_before": len(c14),
            "sessions_recent": sum(cr.values()), "sessions_before": sum(c14.values())}


def report_lines(res: dict | None) -> list[str]:
    if res is None:
        return ["네이버 방문이 끊긴 구·시군 쪽: 자료가 모자라 판단 안 함(GA4 landing 칸이 6주 치가 안 됨)"]
    strong = [x for x in res["lost"] if x["strong"]]
    weak = [x for x in res["lost"] if not x["strong"]]
    tail = (f"  - 네이버 방문이 있던 구·시도 쪽: 그 앞 2주 {res['pages_before']}곳({res['sessions_before']}번) → "
            f"최근 2주 {res['pages_recent']}곳({res['sessions_recent']}번)")
    drop = res.get("dropped") or []
    mid = ([f"  - 네이버 방문이 크게 준 구·시군 쪽(들어온 날 수, 앞 4주 → 최근 4주): "
            + " · ".join(f"{x['name']} {x['before']} → {x['now']}" for x in drop[:8])] if drop else [])
    if not res["lost"]:
        return [f"네이버 방문이 끊긴 구·시군 쪽({mmdd(res['last'])} 기준): 없음", *mid, tail]
    parts = []
    if strong:
        parts.append(f"뚜렷함 {len(strong)}곳 — " + " · ".join(
            f"{x['name']} {x['prev']}번(마지막 {mmdd(x['last_seen'])})" for x in strong[:8]))
    if weak:
        parts.append(f"볼 것 {len(weak)}곳 — " + " · ".join(f"{x['name']} {x['prev']}" for x in weak[:12])
                     + ("…" if len(weak) > 12 else "") + "(방문이 적어 우연일 수 있음)")
    head = "⚠ " if strong else ""
    return [f"{head}네이버 방문이 끊긴 구·시군 쪽(앞 4주 → 최근 2주 0, {mmdd(res['last'])} 기준): " + " / ".join(parts), *mid, tail]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", default="show", choices=["show", "report", "pins"])
    ap.add_argument("--last", help="기준일 YYYY-MM-DD (시험용)")
    ap.add_argument("--day", type=int, default=2, help="pins: 요청판 몇째 날 묶음 앞에 끼울지")
    a = ap.parse_args()
    res = watch(last=date.fromisoformat(a.last) if a.last else None)
    if a.cmd == "report":
        print("\n".join(report_lines(res)))
        return 0
    if res is None:
        print("자료가 모자라 판단 안 함")
        return 0
    if a.cmd == "pins":
        for x in res["lost"]:
            print(f'--pin "{a.day}:{x["path"]}|네이버 방문 끊김(앞 4주 {x["prev"]}번 → 최근 2주 0)"')
        return 0
    print(f"기준일 {res['last']} · 끊긴 곳 {len(res['lost'])} (뚜렷함 {sum(x['strong'] for x in res['lost'])})")
    for x in res["lost"]:
        flag = ("뚜렷함" if x["strong"] else "볼 것") + (" · 새로" if x["new"] else "") + (" · 알림" if x["ack"] else "")
        print(f"  {x['name']:<14} 앞 4주 {x['prev']:>2}번 → 0 · 마지막 {x['last_seen']} ({x['days']}일 전) · {flag}")
    for x in res.get("dropped") or []:
        print(f"  {x['name']:<14} 들어온 날 앞 4주 {x['before']:>2}일 → 최근 4주 {x['now']}일 · 크게 줆")
    print("\n".join(report_lines(res)[-1:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
