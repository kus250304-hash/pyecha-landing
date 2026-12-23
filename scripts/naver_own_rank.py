#!/usr/bin/env python3
"""우리 구·시군 쪽이 네이버 웹문서 검색에 보이는지 날마다 보기 (2026-12-23 병한님 "1" — 약관 안에서 다시 켬).

왜: 12월 초 강릉시 쪽이 네이버 검색에서 안 보이게 됐는데(대신 강원 시·도 쪽이 보임) 3주 동안 몰랐다. 서치어드바이저에는
페이지별 숫자가 없고, 방문 끊김 검사(naver_page_watch.py)는 2주쯤 지나야 잡는다. "어느 지역 검색에 우리 어느 쪽이 몇 번째로
나오는지"를 날마다 자동으로 볼 수 있는 정식 길은 네이버 공식 검색 API 뿐이다(10/27 에는 이것으로 "강릉폐차장 2번째"를 봤다).
예전 것(naver_rank.py, 11/11 끔)은 다른 사이트 이름까지 저장소에 쌓아서 약관에 걸렸다. 이 스크립트는 그 선 안에서만 돈다.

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
STORE = Path(os.environ.get("NAVER_OWN_RANK_FILE") or (Path.home() / "naver_own_rank.json"))

KINDS = (("/gu/", "구·시군"), ("/si/", "시·도"), ("/pages/", "동"), ("/cases/", "사례"), ("/guide/", "안내"), ("/qna/", "질문"))


def kind(path: str) -> str:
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
    own = alt = None
    err = all(v is None for v in rows_by_q.values())
    for rows in rows_by_q.values():
        for rank, path in rows or []:
            if path == own_path:
                own = rank if own is None else min(own, rank)
            elif alt is None or rank < alt["rank"]:
                alt = {"rank": rank, "kind": kind(path)}
    out: dict = {"own": own}
    if alt:
        out["alt"] = alt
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
        return f"{r['own']}번째"
    if r.get("alt"):
        return f"구 쪽 없음, 우리 {r['alt']['kind']} 쪽이 {r['alt']['rank']}번째"
    return "안 보임"


def mmdd(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.month}/{x.day}"


def names_of(gu: list[dict]) -> dict[str, str]:
    return {g["slug"]: g["sigungu"] or g["sido"] for g in gu}


def report(store: dict, day: str, gu: list[dict], watch_lost: list[dict] | None = None) -> list[str]:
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
    if watch_lost:
        by_path = {}
        try:
            import build_site
            by_path = {"/gu/" + build_site.gu_file(g["sido"], g["sigungu"]): g["slug"] for g in gu}
        except Exception:  # noqa: BLE001
            pass
        parts = [f"{x['name']} — {spot(R.get(by_path.get(x['path'])))}" for x in watch_lost if x["path"] in by_path]
        if parts:
            lines.append("  - 방문이 끊긴 곳(naver_page_watch)의 오늘 자리: " + cap(parts))
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry", action="store_true", help="조회만 하고 PC 파일에 적지 않는다")
    ap.add_argument("--show", action="store_true", help="조회 없이 적혀 있는 마지막 날 보고만")
    a = ap.parse_args()
    try:
        gu = json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))
        store = load_store()
        watch_lost = None
        try:
            import naver_page_watch
            w = naver_page_watch.watch()
            watch_lost = w["lost"] if w else None
        except Exception:  # noqa: BLE001
            pass
        if a.show:
            last = max(store.get("days", {}), default=None)
            print("\n".join(report(store, last, gu, watch_lost)) if last else "네이버 자리: 적힌 기록 없음")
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
        print("\n".join(report(store, today, gu, watch_lost)))
        print("== 끝 ==")
        print(f"적은 곳: {'안 적음(--dry)' if a.dry else STORE} · 남긴 날 수 {len(store['days'])}")
    except Exception as e:  # noqa: BLE001
        print(f"네이버 자리: 못 함({type(e).__name__}: {e}) — 건너뜀")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
