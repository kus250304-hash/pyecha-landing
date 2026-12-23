#!/usr/bin/env python3
"""네이버 수집 요청판 — 네이버 검색에서 들어온 적이 없는 쪽을 하루 묶음으로 나눠, 복사 단추와 "넣음" 표시가 있는 페이지 하나로 만든다.

  python3 scripts/request_board.py pick                         # 고른 주소를 묶음별로 보기만
  python3 scripts/request_board.py pick --write docs/x.md        # 고른 주소를 문서로 남김
  python3 scripts/request_board.py page --out <폴더> --start 2026-12-23 [--per-day 50]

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


def chunks(rows: list[dict], n: int) -> list[list[dict]]:
    return [rows[i:i + n] for i in range(0, len(rows), n)]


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
    rows = with_pins(pick(), args.pin, args.per_day)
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


PAGE = r"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="claude:search" content="폐차119 네이버 수집 요청판 서치어드바이저 웹 페이지 수집">
<title>__TITLE__</title>
<style>
/* 설계 한 줄: 하루 묶음 하나에 큰 단추 하나. 누르면 다음 주소가 복사되고 그 줄이 "넣음"이 된다. */
:root{--bg:#eef1f5;--surface:#fff;--ink:#16212c;--muted:#586574;--line:#d3dae2;--accent:#c4202f;--accent-ink:#fff;
  --done:#1b7a52;--done-soft:#e2f2ea;--chip:#e3e8ee;--note:#6a4c00;--note-soft:#fff3d2;
  --font:"Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",system-ui,sans-serif}
@media (prefers-color-scheme:dark){:root{--bg:#11161c;--surface:#1a2129;--ink:#e7ecf1;--muted:#9aa7b4;--line:#2d3743;
  --accent:#ff6b78;--accent-ink:#1d0b0e;--done:#55c995;--done-soft:#163326;--chip:#27313c;--note:#f0d78a;--note-soft:#3a3013;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--font);font-size:15px;line-height:1.6}
.wrap{max-width:820px;margin:0 auto;padding:24px 16px 80px;display:flex;flex-direction:column;gap:18px}
h1{font-size:25px;line-height:1.25;margin:0}
.lead{margin:6px 0 0;color:var(--muted)}
.how{background:var(--note-soft);color:var(--note);border-radius:12px;padding:12px 16px}
.how ol{margin:6px 0 0;padding-left:20px}
.how a{color:inherit;font-weight:700}
.bar{position:sticky;top:0;z-index:5;background:var(--bg);padding:10px 0;display:flex;align-items:center;gap:12px;border-bottom:1px solid var(--line)}
.count{font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}
.meter{flex:1;height:8px;border-radius:99px;background:var(--chip);overflow:hidden}
.meter i{display:block;height:100%;width:0;background:var(--done);transition:width .2s}
.day{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:16px}
.day h2{margin:0;font-size:18px}
.day .sub{color:var(--muted);font-size:13px;margin:2px 0 12px}
.go{display:block;width:100%;min-height:56px;border:0;border-radius:12px;background:var(--accent);color:var(--accent-ink);font:inherit;font-size:17px;font-weight:700;cursor:pointer}
.go:disabled{background:var(--done-soft);color:var(--done);cursor:default}
.go:focus-visible,.row button:focus-visible{outline:3px solid var(--ink);outline-offset:2px}
.msg{min-height:22px;margin:8px 0 0;font-size:13px;color:var(--done);font-weight:600;overflow-wrap:anywhere}
details{margin-top:8px}
summary{cursor:pointer;color:var(--muted);font-size:13px}
.row{display:flex;align-items:center;gap:8px;padding:6px 0;border-top:1px solid var(--line);font-size:13px}
.row .n{flex:0 0 26px;color:var(--muted);font-variant-numeric:tabular-nums}
.row .t{flex:1;min-width:0;overflow-wrap:anywhere}
.row .t small{display:block;color:var(--muted)}
.row.done .t{color:var(--muted);text-decoration:line-through}
.row button{flex:0 0 auto;border:1px solid var(--line);background:var(--surface);color:var(--ink);border-radius:8px;padding:4px 8px;font:inherit;font-size:12px;cursor:pointer}
.row.done .mark{background:var(--done-soft);color:var(--done);border-color:transparent}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>__TITLE__</h1>
    <p class="lead">__LEAD__</p>
  </header>
  <div class="how">
    <strong>하실 일 (하루 한 묶음, 5~10분)</strong>
    <ol>
      <li>크롬에서 <a href="__CONSOLE__" target="_blank" rel="noopener">네이버 서치어드바이저</a>를 열고 [웹마스터 도구] → pyecha119.com → 왼쪽 메뉴 요청 → 웹 페이지 수집으로 갑니다.</li>
      <li>이 페이지에서 그날 묶음의 빨간 단추 [다음 주소 복사]를 누릅니다.</li>
      <li>서치어드바이저의 주소 칸에 붙여 넣고(Ctrl+V) [확인]을 누릅니다. 묶음이 끝날 때까지 2번과 3번을 되풀이합니다.</li>
    </ol>
  </div>
  <div class="bar"><span class="count" id="count"></span><span class="meter"><i id="meter"></i></span></div>
  <main id="days"></main>
</div>
<script id="board-data" type="application/json">__DATA__</script>
<script>
(function () {
  var DATA = JSON.parse(document.getElementById('board-data').textContent);
  var KEY = 'naver-request-board-' + DATA.id;
  var done = {};
  try { (JSON.parse(localStorage.getItem(KEY) || '[]') || []).forEach(function (u) { done[u] = true; }); } catch (e) {}
  function save() { try { localStorage.setItem(KEY, JSON.stringify(Object.keys(done))); } catch (e) {} }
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
  var total = 0; DATA.days.forEach(function (d) { total += d.rows.length; });
  var root = document.getElementById('days');
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  DATA.days.forEach(function (d, di) {
    var sec = el('section', 'day');
    sec.appendChild(el('h2', '', d.label));
    sec.appendChild(el('p', 'sub', d.sub));
    var go = el('button', 'go'); go.type = 'button';
    var msg = el('p', 'msg'); msg.setAttribute('aria-live', 'polite');
    var det = el('details'); det.appendChild(el('summary', '', '주소 ' + d.rows.length + '개 펼쳐 보기'));
    var rowEls = [];
    d.rows.forEach(function (r, i) {
      var row = el('div', 'row');
      row.appendChild(el('span', 'n', String(i + 1)));
      var t = el('span', 't', r.name); t.appendChild(el('small', '', r.why)); row.appendChild(t);
      var again = el('button', '', '다시 복사'); again.type = 'button';
      again.addEventListener('click', function () { copy(r.url).then(function (ok) { msg.textContent = ok ? '다시 복사함: ' + r.name : '복사가 안 됐습니다 — 채팅에 알려 주세요.'; }); });
      var mark = el('button', 'mark'); mark.type = 'button';
      mark.addEventListener('click', function () { if (done[r.url]) delete done[r.url]; else done[r.url] = true; save(); paint(); });
      row.appendChild(again); row.appendChild(mark);
      det.appendChild(row); rowEls.push({ row: row, mark: mark, r: r });
    });
    go.addEventListener('click', function () {
      var next = null;
      for (var i = 0; i < d.rows.length; i++) { if (!done[d.rows[i].url]) { next = d.rows[i]; break; } }
      if (!next) return;
      copy(next.url).then(function (ok) {
        if (!ok) { msg.textContent = '복사가 안 됐습니다 — 아래를 펼쳐 [다시 복사]를 눌러 보시고, 그래도 안 되면 채팅에 알려 주세요.'; return; }
        done[next.url] = true; save(); paint();
        msg.textContent = '복사함: ' + next.name + ' — 서치어드바이저 칸에 붙여 넣고 [확인]';
      });
    });
    sec.appendChild(go); sec.appendChild(msg); sec.appendChild(det); root.appendChild(sec);
    d._paint = function () {
      var n = 0;
      rowEls.forEach(function (x) { var on = !!done[x.r.url]; if (on) n++; x.row.classList.toggle('done', on); x.mark.textContent = on ? '넣음 ✓' : '넣음으로'; });
      go.disabled = n >= d.rows.length;
      go.textContent = n >= d.rows.length ? '이 묶음 끝 (' + n + '/' + d.rows.length + ')' : '다음 주소 복사 (' + (n + 1) + '/' + d.rows.length + ')';
    };
  });
  function paint() {
    var n = 0; DATA.days.forEach(function (d) { d._paint(); d.rows.forEach(function (r) { if (done[r.url]) n++; }); });
    document.getElementById('count').textContent = '넣음 ' + n + ' / ' + total;
    document.getElementById('meter').style.width = (total ? Math.round(n * 100 / total) : 0) + '%';
  }
  paint();
})();
</script>
</body>
</html>
"""


def cmd_page(args) -> int:
    rows = with_pins(pick(), args.pin, args.per_day)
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
    data = {"id": args.start, "days": days}
    title = args.title or "폐차119 네이버 수집 요청판"
    lead = args.lead or (f"네이버 검색에서 들어온 적이 없는 쪽 {len(rows)}개를 {len(days)}묶음으로 나눴습니다. "
                         "한 번만 하면 되는 일이고, 넣은 줄은 이 브라우저에 '넣음'으로 남습니다.")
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
    p.add_argument("--pin", action="append", default=[], help='"날번호:/쪽 경로|까닭" — 그날 묶음 맨 앞에 끼움')
    p.set_defaults(fn=cmd_pick)
    p = sub.add_parser("page")
    p.add_argument("--out", required=True)
    p.add_argument("--start", required=True, help="1일차 날짜 YYYY-MM-DD")
    p.add_argument("--per-day", type=int, default=50)
    p.add_argument("--title", default="")
    p.add_argument("--lead", default="")
    p.add_argument("--pin", action="append", default=[], help='"날번호:/쪽 경로|까닭" — 그날 묶음 맨 앞에 끼움')
    p.set_defaults(fn=cmd_page)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
