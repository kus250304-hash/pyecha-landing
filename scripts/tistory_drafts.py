"""
티스토리 "폐차119 폐차 질문 사전"(https://pyecha119.tistory.com) 글 초안 검사 (2026-12-23, docs/tistory-rules.md).

  python3 scripts/tistory_drafts.py check <파일…>   # 초안 검사 — "오류 0건"이어야 예약판에 올린다
  python3 scripts/tistory_drafts.py list            # 써 둔 초안과 질문

무엇을 하나
- 한 글 = 손님이 실제로 한 질문 하나. 초안은 docs/tistory-drafts/YYYY-MM-DD/N_이름.md, 꼴은 네이버 초안과 같다
  ("제목 후보 1:" · 머리말 · "==========" · 본문 · 링크 줄 · 전화 줄 · 태그 줄) — 예약판 페이지(blog_board_page.py --tistory)가 그대로 읽는다.
- 검사는 네이버 초안(blog_drafts.py)의 금지 표현을 그대로 쓰고, 티스토리만의 것(제목이 질문, 첫 문장이 답, 받은 때 한 줄,
  공식 근거, 이름표 줄, 태그 5개, ?src=ts, 사진 없음, "전국"·거리 낱말 없음)을 더한다.
- 클로드는 티스토리에 로그인하거나 발행하지 않는다. 붙여 넣고 예약하는 것은 병한님이다.
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import blog_drafts as bd  # noqa: E402
import build_cases  # noqa: E402
import case_story  # noqa: E402
import check_pages  # noqa: E402

TS_DIR = ROOT / "docs" / "tistory-drafts"
TS_LEN = (600, 1000)          # 본문(공백 포함, 링크·전화 줄과 태그는 빼고 — 사이트 질문 사전과 같은 세는 법)
TS_TITLE_MAX = 40
TS_TAGS = 5
CATS = ("폐차 전 질문", "폐차 뒤 질문", "폐차·수출 비교")
NAME_TAG = "폐차119 · pyecha119.com"
CHECKED_RE = re.compile(r"20\d\d년 \d{1,2}월 \d{1,2}일에 확인한 내용이에요")
ASKED_RE = re.compile(r"받은 질문이에요")
# 업체 소개 줄의 "전국", 거리·다른 지역 얘기, 24시간(2026-12-14 낱말 기준 · 12-22 병한님 "차가 다른 지역으로 간다는 얘기는 절대 쓰지 않음")
TS_BAN_RE = re.compile(r"전국|멀리|먼 거리|가까운|다른 지역|타 지역|타지역|육지|24시간|폐차장 이름으로|폐차장과 함께 진행")   # 끝 낱말: 옛 소개 줄(2026-12-23부터 "등록 폐차장에서 말소해요.")
# 미소폐차 사이트 몫인 주제(쓰지 않음)
TS_OTHER_RE = re.compile(r"공동명의|영치|폐업한|상속")
TOW_OK = ("무료견인 — 견인비는 따로 받지 않아요", "무료견인 — 견인비는 따로 받지 않습니다", "견인비는 따로 없어요")


def head_value(d: dict, key: str) -> str:
    m = re.search(rf"^- {re.escape(key)}:[ \t]*(.+)$", d["head"], re.M)
    return m.group(1).strip() if m else ""


def ts_len(d: dict) -> int:
    return len(d["text"].replace("\n", ""))


def ts_drafts() -> list[dict]:
    out = []
    for p in sorted(TS_DIR.glob("*/[0-9]_*.md")):
        try:
            out.append(bd.parse_draft(p))
        except Exception as e:
            print(f"(못 읽음: {p.name} — {e})", file=sys.stderr)
    return out


def check_one(d: dict, ts_others: list[dict], naver: list[dict], by_slug: dict) -> tuple[list[str], list[str]]:
    err, warn = [], []
    if not d["has_sep"]:
        err.append("'==========' 구분선이 없음")
    if not re.fullmatch(r"\d_[^_\s]+\.md", d["path"].name):
        err.append("파일 이름은 '한 자리 숫자_이름.md'")
    title = d["title"]
    if not title:
        err.append("'제목 후보 1:' 줄이 없음")
    else:
        if not title.endswith("?"):
            err.append("제목은 손님이 한 질문 그대로 — 물음표로 끝나야 함(괄호·지역 이름을 붙이지 않음)")
        if len(title) > TS_TITLE_MAX:
            err.append(f"제목 {len(title)}자 — {TS_TITLE_MAX}자 안으로")
        if "폐차" not in title and "말소" not in title:
            warn.append("제목에 '폐차'나 '말소'가 없음 — 손님 말에 없으면 앞에 '폐차할 때'처럼 한 마디만 붙임")
    cat = head_value(d, "카테고리")
    if cat not in CATS:
        err.append(f"'- 카테고리:' 는 {' / '.join(CATS)} 가운데 하나")
    q = head_value(d, "질문")
    if not q:
        err.append("'- 질문: (손님이 한 질문 그대로)' 줄이 없음")
    asked = head_value(d, "받은 때")
    if not re.search(r"20\d\d-\d\d", asked):
        err.append("'- 받은 때: YYYY-MM 통화(또는 문자·폼)' 줄이 없음 — 실제로 받은 질문만 씀")
    basis = head_value(d, "답의 근거")
    official = bd.ASK_OFFICIAL_RE.findall(basis)
    if not basis.startswith(("공식", "실무")):
        err.append("'- 답의 근거: 공식 <.go.kr 주소> (연 날짜)' 또는 '- 답의 근거: 실무(…)' 줄이 없음")
    elif basis.startswith("공식"):
        if not official:
            err.append("'- 답의 근거: 공식' 줄에 직접 연 공식 주소(.go.kr)가 없음")
        elif not any(u in d["body"] for u in official):
            err.append("공식 근거 주소가 본문에 없음 — '이름: 주소' 한 줄로 넣을 것")
        if not re.search(r"20\d\d-\d\d-\d\d", basis):
            err.append("'- 답의 근거: 공식' 줄에 원문을 연 날짜(YYYY-MM-DD)가 없음")
        if "읽은 뒤" not in head_value(d, "읽기"):
            err.append("법·세금이 든 답은 머리말에 '- 읽기: 병한님이 읽은 뒤 예약' 줄을 둘 것")
    elif (m := bd.ASK_LAW_RE.search(d["text"])):
        warn.append(f"법·세금 얘기가 있음(\"{m.group(0)}\") — 답 자체가 법·세금이면 공식 원문을 열고 '공식'으로")
    slug = head_value(d, "거래").split()[0] if head_value(d, "거래") else ""
    if slug:
        c = by_slug.get(slug)
        if not c:
            err.append(f"거래 {slug} 가 cases/index.json 에 없음")
        elif (c.get("story") or {}).get("고른쪽") not in ("폐차", "수출"):
            err.append("끝난 거래(고른 쪽이 폐차·수출로 적힌 사례)만 '받은 때' 줄에 지역·차종을 씀")
        for o in naver:
            if o["slug"] == slug and o["date"] and d["date"] and abs((d["date"] - o["date"]).days) < 7:
                err.append(f"{o['rel']} 가 같은 주에 같은 거래를 쓴 네이버 글")
    if not ASKED_RE.search(d["text"]):
        err.append("'… 받은 질문이에요.' 한 줄이 없음(받은 달과 경로, 끝난 거래면 시·군과 차종)")
    if d["photos"] or re.search(r"^\[사진 ", d["body"], re.M):
        err.append("티스토리 글에는 사진을 넣지 않음")
    first = next((l for l in d["lines"] if len(l) >= 8), "")
    if first.endswith("?"):
        err.append("첫 문장은 답이어야 함")
    hs = d["headings"]
    if not 2 <= len(hs) <= 4:
        err.append(f"소제목(■) {len(hs)}개 — 2~4개(소제목도 손님이 물을 만한 작은 질문으로)")
    n = ts_len(d)
    if not TS_LEN[0] <= n <= TS_LEN[1] + 200:
        err.append(f"본문 {n}자 — 공백 포함 {TS_LEN[0]}~{TS_LEN[1]:,}자(늘리려고 말을 보태지 않음 — 못 채우는 질문은 쓰지 않음)")
    elif n > TS_LEN[1]:
        warn.append(f"본문 {n}자(공백 포함 {TS_LEN[0]}~{TS_LEN[1]:,}자 권함)")
    # 링크·이름표·확인 날짜
    links = [re.match(r"^(.+?): (https?://\S+)$", l) for l in d["lines"]]
    links = [(m.group(1), m.group(2)) for m in links if m]
    ours = [u for _, u in links if "pyecha119.com/" in u]
    if not ours:
        err.append("우리 사이트 링크 줄('이름: https://pyecha119.com/…?src=ts')이 없음")
    for _, u in links:
        if "pyecha119.com/" not in u:
            if not bd.ASK_OFFICIAL_RE.fullmatch(u):
                err.append(f"공식(.go.kr)도 우리 사이트도 아닌 링크: {u}")
            continue
        if "src=ts" not in u:
            err.append(f"링크에 ?src=ts 가 없음: {u}")
        rel = unquote(u.split("pyecha119.com/", 1)[1].split("?")[0])
        if rel and not (ROOT / rel).exists():
            err.append(f"없는 페이지로 가는 링크: {rel}")
    if bd.CONTACT not in d["lines"]:
        err.append(f"연락 줄이 없음: \"{bd.CONTACT}\" (한 줄 그대로)")
    if not any(l.startswith(NAME_TAG) for l in d["lines"]):
        err.append(f"이름표 줄이 없음: \"{NAME_TAG} · 차 번호와 지역만 보내 주세요.\"")
    if not CHECKED_RE.search(d["text"]):
        err.append("끝줄 '○○○○년 ○월 ○일에 확인한 내용이에요.' 가 없음")
    tags = d["tags"].split()
    if len(tags) != TS_TAGS or "#폐차119" not in tags or "#폐차" not in tags:
        err.append(f"태그는 {TS_TAGS}개(질문 낱말 3 + #폐차119 + #폐차) — 지금 {len(tags)}개")
    # 금지 표현(네이버 초안과 같은 것 + 티스토리 낱말 기준)
    txt = title + "\n" + d["text"] + "\n" + d["tags"]
    tow_txt = txt
    for ok in TOW_OK:
        tow_txt = tow_txt.replace(ok, " ")
    for name, rx, src in (("금액", bd.AMOUNT_RE, txt), ("결과 약속", build_cases.PROMISE_RE, txt), ("최고가·1등 류", check_pages.PAGE_BAN_RE, txt),
                          ("견인비 문장은 정해진 꼴만", check_pages.TOW_BAN_RE, tow_txt), ("협력업체·출장 방문 류", check_pages.BODY_BAN_RE, txt),
                          ("매매", case_story.SALE_RE, txt), ("보험 견인", case_story.INSURANCE_TOW_RE, txt),
                          ("개인 상담 사정(법인·서류 없이 등)", case_story.PRIVATE_RE, txt), ("차량번호·번지·동호수", bd.PLATE_ADDR_RE, txt),
                          ("나이·성별", bd.AGE_SEX_RE, txt), ("전국·거리·다른 지역·24시간·옛 소개 줄", TS_BAN_RE, txt)):
        m = rx.search(src)
        if m:
            err.append(f"금지 표현({name}): \"{m.group(0)}\"")
    for w in bd.BAN_WORDS:
        if w in txt:
            err.append(f"금지 낱말: \"{w}\"")
    if (m := TS_OTHER_RE.search(txt)):
        warn.append(f"다른 사이트 몫인 주제 낱말: \"{m.group(0)}\" — 한 줄로만 건드리고 깊이 쓰지 않음")
    if "차령초과" in txt and (m := bd.AGE_RULE_RE.search(txt)):
        err.append(f"차령초과말소 기준을 틀리게 적음: \"{m.group(0)}\"")
    for m in bd.PHONE_RE.finditer(txt):
        if re.sub(r"\D", "", m.group(0)) not in bd.OUR_PHONES:
            err.append(f"우리 번호가 아닌 전화번호: {m.group(0)}")
    if (m := build_cases.EXPORT_CLAIM_RE.search(txt)):
        warn.append(f"수출 단정처럼 읽힐 수 있음: \"{m.group(0)}\"")
    if (m := case_story.OVERCLAIM_RE.search(txt)):
        warn.append(f"넓게 단정하는 말: \"{m.group(0)}\"")
    # 겹침: 다른 티스토리 글(같은 질문·같은 소제목 뼈대) / 네이버 글(문장)
    la = d["cmp_lines"]
    tail = {bd.CONTACT, *(l for l in la if l.startswith(NAME_TAG) or CHECKED_RE.search(l))}
    la = [l for l in la if l not in tail]
    for o in ts_others:
        if o["path"] == d["path"]:
            continue
        if q and bd.norm(head_value(o, "질문")) == bd.norm(q):
            err.append(f"{o['rel']} 와 같은 질문 — 한 질문 = 한 글")
        if hs and tuple(hs) == tuple(o["headings"]):
            err.append(f"{o['rel']} 와 소제목이 모두 같음")
    for o in ts_others + naver:
        if o["path"] == d["path"]:
            continue
        lb = [l for l in o["cmp_lines"] if l not in tail]
        sb = {tuple(lb[i:i + 4]) for i in range(len(lb) - 3)}
        run = next((la[i:i + 4] for i in range(len(la) - 3) if tuple(la[i:i + 4]) in sb), None)
        if run:
            err.append(f"{o['rel']} 와 같은 문장이 4줄 연속: \"{run[0][:24]}…\"")
        ofirst = next((l for l in o["lines"] if len(l) >= 8), "")
        if first and first == ofirst:
            err.append(f"{o['rel']} 와 첫 문장이 같음")
    flat = re.sub(r"\s+", " ", d["text"])
    for item in bd.qna_public():
        for t in item["texts"]:
            for sent in re.split(r"(?<=[.?!])\s+", (t or "").strip()):
                sent = sent.strip()
                if len(sent) >= 20 and sent in flat:
                    err.append(f"사이트 질문 사전 쪽 문장을 그대로 옮김: \"{sent[:30]}…\" (새 문장으로)")
    return err, warn


def cmd_check(files: list[str]) -> int:
    by_slug = {c["slug"]: c for c in bd.cases()}
    state = bd.load_state()
    naver = bd.with_asks(bd.all_drafts() + bd.outside_posts(state))
    ts = ts_drafts()
    total = 0
    for f in files:
        p = Path(f)
        p = p if p.is_absolute() else (ROOT / f)
        if not p.exists():
            print(f"{f}: 파일이 없음")
            total += 1
            continue
        d = bd.parse_draft(p.resolve())
        err, warn = check_one(d, ts, naver, by_slug)
        total += len(err)
        print(f"{d['rel']}: 오류 {len(err)}건 · 볼 것 {len(warn)}건 · 본문 {ts_len(d)}자 · 소제목 {len(d['headings'])}")
        for e in err:
            print(f"  오류: {e}")
        for w in warn:
            print(f"  볼 것: {w}")
    print(f"오류 {total}건")
    return 1 if total else 0


def cmd_list() -> None:
    rows = ts_drafts()
    print(f"티스토리 초안 {len(rows)}편")
    for d in rows:
        print(f"- {d['rel']} · [{head_value(d, '카테고리')}] {d['title']} · 받은 때 {head_value(d, '받은 때')}"
              + (" · 읽은 뒤 예약" if "읽은 뒤" in head_value(d, "읽기") else ""))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("check"); a.add_argument("files", nargs="+")
    sub.add_parser("list")
    args = ap.parse_args()
    if args.cmd == "check":
        sys.exit(cmd_check(args.files))
    cmd_list()


if __name__ == "__main__":
    main()
