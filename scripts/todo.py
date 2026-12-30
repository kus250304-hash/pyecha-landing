"""
병한님 할 일 한 목록(2026-12-24 병한님 "1" — "달력으로 보고도 잊는다, PC 화면에도 빨강·노랑·파랑으로 떠야 캡처를 보고 이어 간다").

왜: 병한님 손이 필요한 일이 달력 일정·아침 보고·docs/wiki/지금-할-일.md·인박스 확인 필요 네 곳에 흩어져 있었고,
달력 일정은 시간이 지나면 화면에서 사라져 잊혔다(11/28 "[통화 확인]" 일정이 한 달 묵은 것이 12/24 에 나옴).
이제 이 스크립트가 한 목록을 내고, 세 곳이 같은 목록을 쓴다:
  ① PC 화면 딱지(scripts/pc_todo_badge.py)  ② 달력 맨 위 "📌 할 일 N건"(고장 점검 예약 작업이 날마다 다시 세움)
  ③ 클로드가 그날 처음 답할 때 맨 위에 먼저 말하기(CLAUDE.md "병한님과 대화 규칙")

색
  빨강 red     고장 — scripts/fault_check.py 가 낸 줄(멈춘 작업·끊긴 기록). 손으로 넣지 않는다.
  노랑 yellow  병한님이 하셔야 하는 일 — data/todo.json 의 kind "do"
  파랑 blue    확인만 하면 되는 것 — data/todo.json 의 kind "check" + 저절로 세는 것(거래 기록부 확인 필요 건수,
               사진은 왔는데 칸을 몰라 멈춘 최근 차 대수, 옛사진 목록에서 답을 기다리는 차 묶음 수)

사용법
  python3 scripts/todo.py show                      지금 목록(사람이 읽는 꼴)
  python3 scripts/todo.py show --no-faults          고장 계산 없이(빠름)
  python3 scripts/todo.py json [--no-deploy]        딱지가 읽는 json 한 덩어리
  python3 scripts/todo.py calendar                  달력 "📌 할 일" 일정에 넣을 제목·메모(json)
  python3 scripts/todo.py add --kind do --title "…" --where "…" [--short 짧은이름] [--from 2026-12-27] [--repeat 7] [--id 이름]
  python3 scripts/todo.py done <id 또는 제목 일부> […]   끝난 줄 지우기(되풀이 줄은 다음 날짜로 넘김)
  python3 scripts/todo.py done --end <id>           되풀이 줄을 아주 끝냄(다음 차례 없이 목록에서 뺌)
  python3 scripts/todo.py md --write                docs/wiki/지금-할-일.md 의 표시 사이를 이 목록으로 다시 씀

규칙
- 저장소가 공개라서 손님 이름·전화·차번호·금액·거래처 이름은 적지 않는다(add 가 번호·금액 꼴을 막는다).
  손님 일은 지금처럼 달력(비서)이 맡는다. 여기에는 사이트·블로그·예약 작업처럼 공개돼도 되는 일만 적는다.
- data/todo.json 은 이 스크립트로만 고친다(손으로 고치지 않음). 끝난 줄은 done 칸에 60줄까지 남긴다.
- 고장 줄·저절로 세는 줄은 이 파일에 저장하지 않는다(그때그때 계산).
- 종료 코드: add·done 이 실패하면 1, 그 밖은 0.
"""
import argparse
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
DATA = ROOT / "data" / "todo.json"
WIKI = ROOT / "docs" / "wiki" / "지금-할-일.md"
INBOX = "cases/input/인박스-확인-필요.md"
MD_START, MD_END = "<!-- todo:start -->", "<!-- todo:end -->"

KIND_COLOR = {"do": "yellow", "check": "blue"}
COLOR_NAME = {"red": "고장", "yellow": "하실 일", "blue": "확인만"}
COLOR_DOT = {"red": "🔴", "yellow": "🟡", "blue": "🔵"}
STUCK_DAYS = 21          # 멈춘 차는 이 날 수 안의 것만 센다(오래된 것은 늘 켜져 있어 표시가 무뎌짐)
OLD_BULK_DAYS = 30       # 옛사진 목록은 PC 기록이 이 날 수 안에 바뀐 동안만 센다(더 손대지 않는 목록이 늘 켜져 있지 않게)
DONE_KEEP = 60

# 공개 저장소에 적으면 안 되는 꼴(전화번호 · 차번호 · 금액)
BAN_RE = re.compile(r"01[016789][-\s]?\d{3,4}[-\s]?\d{4}|\d{2,3}\s?[가-힣]\s?\d{4}(?!\d)|\d+\s*만\s*원|\d{1,3}(,\d{3})+\s*원")


def now_kst() -> datetime:
    return datetime.now(KST)


def mmdd(d: date) -> str:
    return f"{d.month}/{d.day}"


def load() -> dict:
    if not DATA.exists():
        return {"items": [], "done": []}
    d = json.loads(DATA.read_text(encoding="utf-8"))
    d.setdefault("items", [])
    d.setdefault("done", [])
    return d


def save(d: dict) -> None:
    d["_설명"] = ("병한님 할 일 한 목록. scripts/todo.py 로만 고친다(손으로 고치지 않음). 공개 저장소라 손님·거래처·금액은 적지 않는다. "
                 "kind do=노랑(하실 일) · check=파랑(확인만). from=그날부터 보임. repeat=끝내면 그 날 수 뒤로 다시 옴.")
    d["updated"] = now_kst().strftime("%Y-%m-%dT%H:%M+09:00")
    out = {k: d[k] for k in ("_설명", "updated", "items", "done")}
    DATA.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def open_items(d: dict, today: date) -> list[dict]:
    """오늘 보여야 하는 줄(from 이 오늘이거나 지난 것). 오래 묵은 것이 위."""
    out = [it for it in d["items"] if (it.get("from") or it.get("added") or "") <= today.isoformat()]
    return sorted(out, key=lambda it: it.get("from") or it.get("added") or "")      # 같은 날이면 넣은 순서 그대로


def later_items(d: dict, today: date) -> list[dict]:
    out = [it for it in d["items"] if (it.get("from") or "") > today.isoformat()]
    return sorted(out, key=lambda it: (it["from"], it["id"]))


def _read_repo_file(rel: str) -> str | None:
    """작업 폴더에 있으면 그 파일, 없으면(딱지의 가벼운 사본은 scripts·data·docs 만 받음) git 에서 꺼낸다."""
    p = ROOT / rel
    if p.exists():
        return p.read_text(encoding="utf-8", errors="replace")
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{rel}"], capture_output=True, timeout=60)
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None


def auto_items(today: date) -> list[dict]:
    """저절로 세는 파랑 줄. 숫자만 쓴다(손님·차 이름을 옮기지 않음). 못 읽으면 그 줄은 없다(가짜 표시를 만들지 않음)."""
    out = []
    try:
        h = json.loads((ROOT / "data" / "pc_health.json").read_text(encoding="utf-8"))
        n = int((h.get("items", {}).get("캘린더→기록부") or {}).get("need_check") or 0)
        if n > 0:
            out.append({"id": "auto-ledger", "title": f"거래 기록부 확인 필요 {n}건",
                        "where": "PC 클로드 앱 → 병한-업무위키 창에 \"확인 필요 보여 줘\""})
    except Exception:  # noqa: BLE001
        pass
    try:
        txt = _read_repo_file(INBOX) or ""
        part = txt.split("## 원본 폴더에서 멈춘 차", 1)[1] if "## 원본 폴더에서 멈춘 차" in txt else ""
        n = 0
        for m in re.finditer(r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|", part, re.M):
            if 0 <= (today - date.fromisoformat(m.group(1))).days <= STUCK_DAYS:
                n += 1
        if n > 0:
            out.append({"id": "auto-stuck", "title": f"사진은 왔는데 시동·연식·구를 몰라 멈춘 차 {n}대",
                        "where": "클로드 채팅에 \"멈춘 차 보여 줘\" → 아는 칸만 한 줄씩"})
    except Exception:  # noqa: BLE001
        pass
    try:   # 옛사진 한꺼번에(2026-12-30, scripts/old_bulk.py): PC 가 나눠 둔 차 묶음 가운데 병한님 답을 기다리는 수
        st = json.loads((ROOT / "data" / "old_bulk_status.json").read_text(encoding="utf-8"))
        n = int(st.get("groups") or 0)
        if n > 0 and 0 <= (today - date.fromisoformat(str(st.get("written", ""))[:10])).days <= OLD_BULK_DAYS:
            out.append({"id": "auto-oldbulk", "title": f"옛사진 목록 — 지역·연식·시동 적을 차 묶음 {n}개",
                        "where": "PC 탐색기 → G: 내 드라이브 → 폐차_인박스 → 옛사진 → 한꺼번에 → '옛사진 목록' 더블클릭"})
        # 캡처와 같이 올린 차에 빠진 칸(2026-12-31): 클로드가 채팅에서 여쭙고 답을 넣는다(old_bulk.py tell)
        asks = len(st.get("asks") or [])
        if asks and 0 <= (today - date.fromisoformat(str(st.get("written", ""))[:10])).days <= OLD_BULK_DAYS:
            out.append({"id": "auto-oldbulk-asks", "title": f"옛 차 사진 — 클로드가 여쭐 것 {asks}대(지역의 구 · 폐차인지 수출인지 등)",
                        "where": "클로드 채팅에 \"옛 차 여쭐 것\"이라고 하시면 한 대씩 여쭙니다"})
    except Exception:  # noqa: BLE001
        pass
    return out


def fault_items(now: datetime, deploy: bool) -> tuple[list[dict], str | None]:
    """고장 줄. 계산이 실패하면 빈 목록과 까닭(딱지는 "고장은 못 봄"으로 보임 — 0 으로 보이면 안 됨)."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import fault_check as F
        res = F.run(now, deploy=deploy)
        out = []
        for line in res["faults"]:
            parts = line.split(" — ")
            out.append({"id": "", "title": parts[0], "where": " — ".join(parts[1:])})
        return out, None
    except Exception as e:  # noqa: BLE001
        return [], f"{type(e).__name__}: {str(e)[:80]}"


def collect(now: datetime | None = None, faults: bool = True, deploy: bool = True) -> dict:
    now = now or now_kst()
    today = now.date()
    d = load()
    cur = open_items(d, today)

    def row(it: dict) -> dict:
        since = it.get("from") or it.get("added") or ""
        return {"id": it["id"], "title": it["title"], "short": it.get("short", ""), "where": it.get("where", ""), "since": since}

    red, err = fault_items(now, deploy) if faults else ([], "안 봄")
    yellow = [row(it) for it in cur if it.get("kind") == "do"]
    blue = [row(it) for it in cur if it.get("kind") == "check"] + auto_items(today)
    return {"now": now.strftime("%Y-%m-%d %H:%M"), "red": red, "yellow": yellow, "blue": blue,
            "fault_error": err if faults else None, "faults_checked": faults and err is None,
            "counts": {"red": len(red), "yellow": len(yellow), "blue": len(blue)}}


def show_text(c: dict, d: dict | None = None) -> str:
    n = c["counts"]
    head = f"병한님 할 일 ({c['now']}) · 🔴 {n['red']} · 🟡 {n['yellow']} · 🔵 {n['blue']}"
    if c.get("fault_error"):
        head += f" · 고장은 못 봄({c['fault_error']})"
    lines = [head]
    for color in ("red", "yellow", "blue"):
        if not c[color]:
            continue
        lines.append(f"{COLOR_DOT[color]} {COLOR_NAME[color]}")
        for it in c[color]:
            tag = f"[{it['id']}] " if it.get("id") and not it["id"].startswith("auto-") else ""
            since = ""
            if color != "red" and it.get("since"):
                days = (date.fromisoformat(c["now"][:10]) - date.fromisoformat(it["since"])).days
                since = f" ({days}일째)" if days >= 2 else ""
            lines.append(f"- {tag}{it['title']}{since}" + (f" — {it['where']}" if it.get("where") else ""))
    if n["red"] + n["yellow"] + n["blue"] == 0:
        lines.append("남은 것 없음")
    if d is not None:
        later = later_items(d, date.fromisoformat(c["now"][:10]))
        if later:
            lines.append("나중에 올 것: " + " · ".join(f"{mmdd(date.fromisoformat(it['from']))} {it['title']}" for it in later[:6]))
    return "\n".join(lines)


def calendar_payload(c: dict) -> dict:
    """달력 맨 위 하루 종일 일정에 넣을 글. 노랑·파랑만(빨강은 '⚠ 고장' 일정이 따로 있다)."""
    items = c["yellow"] + c["blue"]
    n = len(items)
    def short(it: dict) -> str:
        return it.get("short") or (it["title"] if len(it["title"]) <= 12 else it["title"][:11] + "…")

    head = c["yellow"][:3] or c["blue"][:2]
    names = " · ".join(short(it) for it in head)
    more = n - len(head)
    title = f"📌 할 일 {n}건" + (f": {names}" if names else "") + (f" 외 {more}" if more > 0 else "")
    lines = []
    for color in ("yellow", "blue"):
        for it in c[color]:
            lines.append(f"{COLOR_DOT[color]} {it['title']}" + (f" — {it['where']}" if it.get("where") else ""))
    lines.append("")
    lines.append("끝낸 것은 클로드 채팅에 \"○○ 했어\" 한마디 — 다음 점검 때 여기서 빠집니다. 이 일정은 날마다 다시 세워집니다.")
    return {"n": n, "title": title[:60], "description": "\n".join(lines)}


def new_id(d: dict, today: date) -> str:
    used = {it["id"] for it in d["items"]} | {x.get("id") for x in d["done"]}
    for i in range(1, 100):
        cand = f"{today:%m%d}-{i}"
        if cand not in used:
            return cand
    raise SystemExit("id 를 만들 수 없음")


def cmd_add(a) -> int:
    text = f"{a.title} {a.where or ''}"
    if BAN_RE.search(text):
        print("넣지 않음: 전화번호·차번호·금액 꼴이 들어 있습니다(공개 저장소). 손님 일은 달력에 둡니다.")
        return 1
    if a.kind not in KIND_COLOR:
        print("kind 는 do(하실 일) 또는 check(확인만)")
        return 1
    d = load()
    today = now_kst().date()
    if a.frm:
        date.fromisoformat(a.frm)
    it = {"id": a.id or new_id(d, today), "kind": a.kind, "title": a.title.strip(), "where": (a.where or "").strip(),
          "added": today.isoformat()}
    if any(x["id"] == it["id"] for x in d["items"]):
        print(f"넣지 않음: 같은 id 가 이미 있음({it['id']})")
        return 1
    if a.frm:
        it["from"] = a.frm
    if a.repeat:
        it["repeat"] = int(a.repeat)
    if a.short:
        it["short"] = a.short.strip()
    d["items"].append(it)
    save(d)
    print(f"넣음: [{it['id']}] {it['title']}")
    return 0


def find(d: dict, key: str) -> list[dict]:
    exact = [it for it in d["items"] if it["id"] == key]
    return exact or [it for it in d["items"] if key in it["title"]]


def cmd_done(a) -> int:
    d = load()
    today = now_kst().date()
    rc = 0
    for key in a.keys:
        hits = find(d, key)
        if len(hits) != 1:
            print(f"못 지움: '{key}' 와 맞는 줄이 {len(hits)}개" + ("(" + " / ".join(h["id"] for h in hits) + ")" if hits else ""))
            rc = 1
            continue
        it = hits[0]
        if it.get("repeat") and not getattr(a, "end", False):
            base = date.fromisoformat(it.get("from") or today.isoformat())
            if base > today:        # 아직 안 온 되풀이 줄은 넘기지 않는다(다음 차례를 건너뛰게 됨)
                print(f"그대로 둠: [{it['id']}] {it['title']} — {mmdd(base)}부터 보이는 줄")
                continue
            nxt = base + timedelta(days=int(it["repeat"]))
            while nxt <= today:
                nxt += timedelta(days=int(it["repeat"]))
            it["from"] = nxt.isoformat()
            print(f"끝(되풀이): [{it['id']}] {it['title']} → 다음 {mmdd(nxt)}")
        else:
            d["items"].remove(it)
            print(f"끝: [{it['id']}] {it['title']}")
        d["done"].insert(0, {"id": it["id"], "title": it["title"], "done": today.isoformat()})
        d["done"] = d["done"][:DONE_KEEP]
    save(d)
    return rc


def md_block(c: dict, d: dict) -> str:
    today = date.fromisoformat(c["now"][:10])
    out = [MD_START, f"(이 칸은 `python3 scripts/todo.py md --write` 가 다시 씁니다 — {c['now']} 기준. 손으로 고치지 않음. "
                     "PC 화면 딱지와 달력 \"📌 할 일\"이 같은 목록입니다. 고장(빨강)은 그때그때 계산이라 여기에 없습니다.)", ""]
    for color in ("yellow", "blue"):
        out.append(f"**{COLOR_DOT[color]} {COLOR_NAME[color]}**")
        out.append("")
        rows = [it for it in c[color] if not it["id"].startswith("auto-")]
        if not rows:
            out.append("- (없음)")
        for it in rows:
            out.append(f"- **{it['title']}**" + (f" — {it['where']}" if it.get("where") else ""))
        out.append("")
    later = later_items(d, today)
    if later:
        out.append("**나중에 올 것**")
        out.append("")
        for it in later:
            out.append(f"- {mmdd(date.fromisoformat(it['from']))}부터: {it['title']}" + (f" — {it['where']}" if it.get("where") else ""))
        out.append("")
    out.append(MD_END)
    return "\n".join(out)


def cmd_md(a) -> int:
    d = load()
    c = collect(faults=False)
    block = md_block(c, d)
    if not a.write:
        print(block)
        return 0
    txt = WIKI.read_text(encoding="utf-8")
    if MD_START in txt and MD_END in txt:
        pre, rest = txt.split(MD_START, 1)
        post = rest.split(MD_END, 1)[1]
        txt = pre + block + post
    else:
        print(f"표시({MD_START})가 없어 쓰지 않음")
        return 1
    WIKI.write_text(txt, encoding="utf-8")
    print("지금-할-일.md 의 목록 칸을 다시 씀")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="병한님 할 일 한 목록")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("show")
    s.add_argument("--no-faults", action="store_true")
    s.add_argument("--no-deploy", action="store_true")
    s.add_argument("--now")
    j = sub.add_parser("json")
    j.add_argument("--no-faults", action="store_true")
    j.add_argument("--no-deploy", action="store_true")
    j.add_argument("--now")
    c = sub.add_parser("calendar")
    c.add_argument("--now")
    ad = sub.add_parser("add")
    ad.add_argument("--kind", required=True)
    ad.add_argument("--title", required=True)
    ad.add_argument("--where", default="")
    ad.add_argument("--from", dest="frm")
    ad.add_argument("--repeat", type=int)
    ad.add_argument("--id")
    ad.add_argument("--short", help="달력 제목에 쓸 짧은 이름(12자 안쪽)")
    dn = sub.add_parser("done")
    dn.add_argument("keys", nargs="+")
    dn.add_argument("--end", action="store_true", help="되풀이 줄을 아주 끝냄(다음 차례를 만들지 않고 목록에서 뺌)")
    md = sub.add_parser("md")
    md.add_argument("--write", action="store_true")
    a = ap.parse_args()

    def when():
        return datetime.fromisoformat(a.now).replace(tzinfo=KST) if getattr(a, "now", None) else None

    if a.cmd in (None, "show"):
        nf = getattr(a, "no_faults", False)
        col = collect(when(), faults=not nf, deploy=not getattr(a, "no_deploy", False))
        print(show_text(col, load()))
        return 0
    if a.cmd == "json":
        col = collect(when(), faults=not a.no_faults, deploy=not a.no_deploy)
        sys.stdout.write(json.dumps(col, ensure_ascii=False) + "\n")
        return 0
    if a.cmd == "calendar":
        col = collect(when(), faults=False)
        sys.stdout.write(json.dumps(calendar_payload(col), ensure_ascii=False, indent=1) + "\n")
        return 0
    if a.cmd == "add":
        return cmd_add(a)
    if a.cmd == "done":
        return cmd_done(a)
    if a.cmd == "md":
        return cmd_md(a)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    raise SystemExit(main())
