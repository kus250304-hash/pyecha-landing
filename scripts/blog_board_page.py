"""
블로그 예약판(복사 단추 페이지) 만들기 — 병한님이 발행판 밖에서 네이버에 직접 예약할 때 쓰는 한 장짜리 페이지.

  python3 scripts/blog_board_page.py --out <결과 폴더> --start 2026-12-17 <초안 파일…>
      [--per-day 1|2] [--am "오전 7시 30분"] [--pm "오후 6시 30분"] [--title "블로그 예약판"] [--lead "맨 위 한두 문장"]

왜 있나
- 일요일 발행판(PC 의 주간꾸러미)은 주 1회라, 쌓인 초안을 한꺼번에 걸어 두고 싶을 때나 발행판이 초안을 빼먹었을 때
  클라우드 세션이 이 페이지를 만들어 Artifact 로 올린다. 2026-11-30 초안 20편, 12-01 사진 글 6편을 이 페이지로 예약했다.
- 카드 하나가 글 한 편: 제목 복사 · 본문 복사(사진 포함) · 태그 복사 → 카드에 적힌 날짜·시각으로 예약 → "예약함" 체크.

무엇을 하나
- 초안 글은 고치지 않고 그대로 옮긴다(태그 줄만 본문에서 떼어 따로 복사하게 한다). 초안은 먼저 `blog_drafts.py check` 가 오류 0건이어야 한다.
- 결과: <결과 폴더>/page.html 과 files.json(페이지가 부르는 "img/파일" → 저장소 사진 경로). Artifact 도구에 page.html 을 올릴 때
  files.json 의 사진을 같이 올린다. 본문을 복사하면 사진은 우리 사이트 주소(…/cases/images/…)로 따라간다.
- 병한님이 예약한 뒤: 초안 폴더(docs/blog-drafts) 밖의 글이면 data/blog_drafts.json 의 outside_posts 에 파일·공개 날짜를 적는다.
  초안 폴더 안의 글이면 그대로 둔다(PC 가 공개 날짜를 적는다) — 다만 다음 일요일 발행판에 그 글이 또 나오므로 달력 메모에 "건너뛰기"를 적는다.
- 네이버에 로그인하거나 발행하지 않는다. 페이지를 만들 뿐이다.
"""
import argparse
import json
import re
import sys
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import blog_drafts as bd  # noqa: E402

TEMPLATE = Path(__file__).with_suffix(".tmpl")
WEEKDAY = "월화수목금토일"
PHOTO_NOTE = ("      <li><b>예전 거래 사진으로 쓴 글</b>은 글 첫머리에 그때 연·월(예: 2024년 3월)이 적혀 있습니다. 그대로 두시면 됩니다.</li>\n")


def enc(url: str) -> str:
    """한글 주소를 눌러지는 주소로(이미 인코딩된 부분은 그대로)."""
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(urllib.parse.unquote(parts.path), safe="/")
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, parts.query, parts.fragment))


def parse(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    head, _, body = text.partition("==========")
    title = re.search(r"제목 후보 1:\s*(.+)", head).group(1).strip()
    photos = {}
    for n, rel in re.findall(r"사진(\d)\s*=\s*(cases/images/[^\s(]+\.jpg)", head):
        if not (ROOT / rel).exists():
            raise SystemExit(f"{path.name}: 사진 없음 {rel}")
        photos[int(n)] = {"file": Path(rel).name, "path": rel}
    blocks, tags, para, items = [], [], [], []

    def flush():
        nonlocal para, items
        if para:
            blocks.append({"t": "p", "lines": para})
            para = []
        if items:
            blocks.append({"t": "ul", "items": items})
            items = []

    for raw in body.strip().splitlines():
        line = raw.strip()
        if not line:
            flush()
            continue
        if (m := re.fullmatch(r"\[사진 (\d+):\s*(.+)\]", line)):
            flush()
            n = int(m.group(1))
            if n not in photos:
                raise SystemExit(f"{path.name}: [사진 {n}] 자리는 있는데 머리말에 파일이 없음")
            photos[n]["cap"] = m.group(2).strip()
            blocks.append({"t": "img", "n": n})
        elif (m := re.fullmatch(r"■\s*(.+)", line)):
            flush()
            blocks.append({"t": "h", "text": m.group(1).strip()})
        elif (m := re.fullmatch(r"\[인용구\]\s*(.+)", line)):
            flush()
            blocks.append({"t": "q", "text": m.group(1).strip()})
        elif line.startswith("#"):
            flush()
            tags = line.split()
        elif (m := re.fullmatch(r"(.+?):\s*(https://pyecha119\.com/\S+)", line)):
            flush()
            item = {"label": m.group(1), "url": m.group(2), "href": enc(m.group(2))}
            if blocks and blocks[-1]["t"] == "links":
                blocks[-1]["items"].append(item)
            else:
                blocks.append({"t": "links", "items": [item]})
        elif line == bd.CONTACT:
            flush()
            blocks.append({"t": "contact"})
        elif line.startswith("- "):
            if para:
                flush()
            items.append(line[2:].strip())
        else:
            if items:
                flush()
            para.append(line)
    flush()
    used = [b["n"] for b in blocks if b["t"] == "img"]
    if sorted(used) != sorted(photos):
        raise SystemExit(f"{path.name}: 머리말 사진 {sorted(photos)} 과 본문 사진 자리 {sorted(used)} 가 다름")
    if not tags or sum(b["t"] == "links" for b in blocks) != 1 or not any(b["t"] == "contact" for b in blocks):
        raise SystemExit(f"{path.name}: 태그·링크·전화 줄 확인 필요")
    return {"title": title, "blocks": blocks, "tags": tags, "photos": [{"n": n, **photos[n]} for n in sorted(photos)]}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", required=True, help="첫 글이 나갈 날 YYYY-MM-DD")
    ap.add_argument("--per-day", type=int, default=1, choices=(1, 2))
    ap.add_argument("--am", default="오전 7시 30분")
    ap.add_argument("--pm", default="오후 6시 30분")
    ap.add_argument("--title", default="블로그 예약판")
    ap.add_argument("--lead", default="")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    site = bd.load(ROOT / "data" / "site_config.json")["site_base_url"].rstrip("/") + "/"
    by_slug = {c["slug"]: c for c in bd.cases()}
    day0 = date.fromisoformat(args.start)
    ver = bd.today().strftime("%m%d")      # 사진 주소 끝에 붙여 옛 사본이 따라오지 않게
    posts, files, any_photo = [], {}, False
    for i, f in enumerate(args.files):
        p = Path(f)
        p = (p if p.is_absolute() else ROOT / f).resolve()
        d = bd.parse_draft(p)
        any_photo = any_photo or d["kind"] == "photo"
        post = parse(p)
        day = day0 + timedelta(days=i // args.per_day)
        half = "AM" if i % args.per_day == 0 else "PM"
        post.update({"id": d["rel"], "no": i + 1, "region": bd.region_of_draft(d, by_slug),
                     "day": day.isoformat(), "dayLabel": f"{day.month}월 {day.day}일 ({WEEKDAY[day.weekday()]})",
                     "half": half, "timeLabel": args.am if half == "AM" else args.pm})
        for ph in post["photos"]:
            ph["src"] = "img/" + ph["file"]
            ph["pub"] = site + ph["path"] + "?v=" + ver
            files["img/" + ph["file"]] = ph.pop("path")
        posts.append(post)
    last = date.fromisoformat(posts[-1]["day"])
    lead = args.lead or (f"써 둔 글 {len(posts)}편입니다. {day0.month}월 {day0.day}일({WEEKDAY[day0.weekday()]})부터 "
                         f"{last.month}월 {last.day}일({WEEKDAY[last.weekday()]})까지 하루 {args.per_day}편씩 예약합니다.")
    data = json.dumps({"site": site, "posts": posts}, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8")
    for k, v in (("__TITLE__", args.title), ("__H1__", args.title), ("__LEAD__", lead), ("__N__", str(len(posts))),
                 ("__EXTRA_NOTES__", PHOTO_NOTE if any_photo else ""),
                 ("__KEY__", f"blog-board-{args.start}-{len(posts)}"), ("/*__DATA__*/", data)):
        if html.count(k) != 1:
            raise SystemExit(f"틀 파일에 {k} 자리가 {html.count(k)}곳")
        html = html.replace(k, v)
    (out / "page.html").write_text(html, encoding="utf-8")
    (out / "files.json").write_text(json.dumps(files, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"글 {len(posts)}편 · 사진 {len(files)}장 · 페이지 {len(html.encode('utf-8')) // 1024}KB → {out / 'page.html'}")
    for p in posts:
        kinds = "".join({"p": "글", "h": "■", "q": "인", "img": "사", "ul": "목", "links": "링", "contact": "전"}[b["t"]] for b in p["blocks"])
        print(f'{p["no"]:2d} {p["dayLabel"]} {p["timeLabel"]} {p["region"]} · 사진 {len(p["photos"])} · 태그 {len(p["tags"])} | {kinds}')


if __name__ == "__main__":
    main()
