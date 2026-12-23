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
- 결과: <결과 폴더>/page.html(조각)·index.html(온전한 문서 — 파일로 올릴 때는 이것)과 files.json(페이지가 부르는 "img/파일" → 저장소 사진 경로). Artifact 도구에 page.html 을 올릴 때
  files.json 의 사진을 같이 올린다. 본문을 복사하면 사진은 우리 사이트 주소(…/cases/images/…)로 따라간다.
- 병한님이 예약한 뒤: 초안 폴더(docs/blog-drafts) 밖의 글이면 data/blog_drafts.json 의 outside_posts 에 파일·공개 날짜를 적는다.
  초안 폴더 안의 글이면 그대로 둔다(PC 가 공개 날짜를 적는다) — 다만 다음 일요일 발행판에 그 글이 또 나오므로 달력 메모에 "건너뛰기"를 적는다.
- 네이버에 로그인하거나 발행하지 않는다. 페이지를 만들 뿐이다.
- `--tistory`(2026-12-23): 티스토리 "폐차119 폐차 질문 사전" 예약판. docs/tistory-drafts 초안(먼저 `tistory_drafts.py check` 오류 0건)을 읽어
  카드에 카테고리를 보이고, 소제목은 제목 꼴(h3)·목록은 목록 꼴로 복사하며, 태그는 쉼표로 이어 준다. 기본 시각은 저녁 6시 30분.
  머리말에 "- 읽기: 병한님이 읽은 뒤 예약"이 있는 글은 카드에 "먼저 읽어 주세요"를 붙인다. 티스토리에도 로그인·발행하지 않는다.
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
TISTORY_HOW = """    <ol>
      <li>PC 엣지나 크롬에서 <a href="https://pyecha119.tistory.com/manage/newpost/" target="_blank" rel="noopener">티스토리 글쓰기 창</a>을 엽니다(카카오 계정으로 로그인). 왼쪽 위 <b>카테고리</b>에서 카드에 적힌 카테고리를 고릅니다.</li>
      <li>카드의 <b>1 제목 복사</b>를 눌러 제목 칸에 붙여 넣고, <b>2 본문 복사</b>를 눌러 본문 칸에 붙여 넣습니다.</li>
      <li>본문 아래 태그 칸에 <b>3 태그 복사</b>한 것을 붙여 넣고 엔터를 누릅니다. 오른쪽 아래 <b>완료</b>를 누릅니다.</li>
      <li>뜨는 창에서 <b>공개</b>를 고르고, <b>댓글 허용</b>을 <b>비허용</b>으로 바꾸고, 발행일을 <b>예약</b>으로 바꿔 카드에 적힌 날짜와 시각을 넣은 뒤 <b>공개 발행</b>을 누릅니다.</li>
      <li>카드의 <b>예약함</b>에 체크하고 다음 카드로 갑니다.</li>
    </ol>
    <ul class="notes">
      <li><b>"먼저 읽어 주세요"가 붙은 카드</b>는 법·세금이나 수출 이야기가 든 글입니다. <b>글 미리 보기</b>로 읽어 보시고, 틀린 데가 있으면 예약하지 말고 채팅에 알려 주세요.</li>
      <li><b>시각이 지난 카드</b>는 예약 대신 바로 발행합니다.</li>
      <li>첫 글을 붙여 넣은 뒤 소제목이 굵은 제목으로 들어갔는지, 맨 아래 주소가 눌리는 링크인지 한 번만 확인합니다. 안 되면 <b>본문 글자만 복사</b>로 붙여 넣으셔도 됩니다.</li>
    </ul>
"""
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
    ap.add_argument("--days", default="", help="글마다 나갈 날을 쉼표로(YYYY-MM-DD,…) — 주면 --start·--per-day 대신 이 날짜를 순서대로 씀")
    ap.add_argument("--open", action="store_true", help="카드의 '글 미리 보기'를 처음부터 펼쳐 둠(병한님이 먼저 읽어야 하는 글)")
    ap.add_argument("--tistory", action="store_true", help="티스토리 예약판(docs/tistory-drafts 초안, 카테고리·태그 쉼표·순서 안내가 다름)")
    args = ap.parse_args()
    if args.tistory:
        if args.am == "오전 7시 30분":
            args.am = "저녁 6시 30분"
        if args.title == "블로그 예약판":
            args.title = "티스토리 예약판"
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    site = bd.load(ROOT / "data" / "site_config.json")["site_base_url"].rstrip("/") + "/"
    by_slug = {c["slug"]: c for c in bd.cases()}
    day0 = date.fromisoformat(args.start)
    days = [date.fromisoformat(x.strip()) for x in args.days.split(",") if x.strip()]
    if days and len(days) != len(args.files):
        raise SystemExit(f"--days 날짜 {len(days)}개 · 글 {len(args.files)}편 — 수가 같아야 함")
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
        if days:
            day, half = days[i], "AM"
        region = bd.region_of_draft(d, by_slug)
        if args.tistory:
            m = re.search(r"^- 카테고리:[ \t]*(.+)$", d["head"], re.M)
            region = "카테고리: " + (m.group(1).strip() if m else "?")
            m = re.search(r"^- 읽기:[ \t]*(.*읽은 뒤.*)$", d["head"], re.M)
            if m:
                post["note"] = "먼저 읽어 주세요 — " + re.sub(r"^병한님이 읽은 뒤 예약", "", m.group(1)).strip("() ")
        post.update({"id": d["rel"], "no": i + 1, "region": region,
                     "day": day.isoformat(), "dayLabel": f"{day.month}월 {day.day}일 ({WEEKDAY[day.weekday()]})",
                     "half": half, "timeLabel": args.am if half == "AM" else args.pm})
        for ph in post["photos"]:
            ph["src"] = "img/" + ph["file"]
            ph["pub"] = site + ph["path"] + "?v=" + ver
            files["img/" + ph["file"]] = ph.pop("path")
        posts.append(post)
    last = date.fromisoformat(posts[-1]["day"])
    day0 = date.fromisoformat(posts[0]["day"])
    lead = args.lead or (f"써 둔 글 {len(posts)}편입니다. {day0.month}월 {day0.day}일({WEEKDAY[day0.weekday()]})부터 "
                         f"{last.month}월 {last.day}일({WEEKDAY[last.weekday()]})까지 하루 {args.per_day}편씩 예약합니다.")
    data = json.dumps({"site": site, "kind": "tistory" if args.tistory else "naver", "open": bool(args.open), "posts": posts}, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8")
    for k, v in (("__TITLE__", args.title), ("__H1__", args.title), ("__LEAD__", lead), ("__N__", str(len(posts))),
                 ("__EXTRA_NOTES__", PHOTO_NOTE if any_photo else ""),
                 ("__KEY__", f"{'tistory' if args.tistory else 'blog'}-board-{args.start}-{len(posts)}"), ("/*__DATA__*/", data)):
        if html.count(k) != 1:
            raise SystemExit(f"틀 파일에 {k} 자리가 {html.count(k)}곳")
        html = html.replace(k, v)
    if args.tistory:      # 예약 순서 안내를 티스토리 것으로 바꾼다
        html, n = re.subn(r"    <ol>\n.*?</ul>\n", lambda _: TISTORY_HOW, html, count=1, flags=re.S)
        if n != 1:
            raise SystemExit("틀 파일에서 예약 순서 칸을 못 찾음")
    (out / "page.html").write_text(html, encoding="utf-8")
    # index.html: 같은 페이지를 온전한 HTML 문서로(파일로 올리는 Artifact 도구가 <!DOCTYPE html> 로 시작하는 문서만 받음, 2026-12-23)
    head, sep, body = html.partition("</style>")
    kind = "티스토리" if args.tistory else "네이버 블로그"
    search = (f"폐차119 {kind} 글 예약판입니다. 카드마다 제목·본문·태그 복사 단추와 예약할 날짜·시각이 있고, 예약한 글에 체크합니다. "
              "글 미리 보기를 펼쳐 읽을 수 있는 복사 단추 목록(체크리스트) 페이지입니다.")
    head = head.replace("</title>", f'</title>\n<meta name="claude:search" content="{search}">', 1)
    (out / "index.html").write_text('<!DOCTYPE html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n'
                                    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
                                    + head + sep + "\n</head>\n<body>\n" + body.strip("\n") + "\n</body>\n</html>\n", encoding="utf-8")
    (out / "files.json").write_text(json.dumps(files, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"글 {len(posts)}편 · 사진 {len(files)}장 · 페이지 {len(html.encode('utf-8')) // 1024}KB → {out / 'page.html'}")
    for p in posts:
        kinds = "".join({"p": "글", "h": "■", "q": "인", "img": "사", "ul": "목", "links": "링", "contact": "전"}[b["t"]] for b in p["blocks"])
        print(f'{p["no"]:2d} {p["dayLabel"]} {p["timeLabel"]} {p["region"]} · 사진 {len(p["photos"])} · 태그 {len(p["tags"])} | {kinds}')


if __name__ == "__main__":
    main()
