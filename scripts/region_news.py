"""
관청 소식 장부(2026-12-11 병한님 상자 "사례 없는 지역 채우기"): data/region_news.json 에 적힌 시·군·구청·시·도의
자동차 관련 공고를 구 페이지(gu/)·시·도 페이지(si/)의 "공공 정보" 칸 아래 "관청 소식"으로 싣는다.
사진·거래가 없는 지역도 그 지역 관청이 실제로 낸 날짜 있는 글로 채우려는 것이다. 사례·후기가 아니라 "지역 소식"이다.

장부 모양(손으로 고칠 때도 이 모양, 키 이름은 한글 그대로)
  {
    "갱신": "YYYY-MM-DD",                       # 마지막으로 줄을 더하거나 다시 확인한 날(고장 점검이 7일 넘으면 ⚠)
    "지역": {"<지역 키>": [{"종류": "A", "날짜": "2025-11-20", "제목": "...", "기간또는대수": "...",
                         "낸부서": "포항시 남구청 건설교통과", "글주소": "https://….go.kr/…",
                         "게시판목록주소": "https://….go.kr/…", "확인일": "2026-12-11"}]},
    "게시판": {"<지역 키>": [{"이름": "포항시 고시공고", "주소": "https://…", "검색주소": "https://…{검색어}…", "본날": "2026-12-11"}]},
    "못 찾음": {"<지역 키>": {"확인일": "2026-12-11", "내용": "B: '영치' 검색 0건 / …"}}
  }
  지역 키 = 구 페이지는 data/gu.json 의 slug, 시·도 페이지는 "si:" + 시·도 정식 이름(예 "si:경상북도").
  종류: A 무단 방치 자동차 처리 공고 / B 체납 차량 번호판 영치 단속 / C 5등급 운행제한·조기폐차 공고 / D 그 밖의 자동차 관련 공고

규칙(검사가 막음)
- 출처는 시·군·구청과 시·도 공식 사이트(.go.kr, 그 밖에는 OFFICIAL_HOSTS 에 적은 구·군청 누리집)만. 날짜는 2025-01-01 이후. 글을 실제로 열어 본 것만 적는다(지어내지 않음).
- 차량번호·전화번호·금액·"최대"·"보장" 같은 말은 어느 칸에도 없다. 사람 이름·번지 주소는 옮기지 않는다(검사가 다 잡지는 못하므로 적는 쪽이 지킴).
- 페이지 문장은 이 스크립트의 틀만 쓴다(종류별 한 줄 + 원문 링크 + 확인일). 사례·후기처럼 읽히는 문장은 쓰지 않는다.

사용법
  python3 scripts/region_news.py            장부 검사(문제 없으면 "문제 없음")
  python3 scripts/region_news.py show       지역별 건수·못 찾음·채운 비율
  python3 scripts/region_news.py todo [--n 10]   장부가 빈 지역(소식도 못 찾음도 없는 곳)을 좋은 밭 → 사례 0건 → 나머지 순으로
  python3 scripts/region_news.py boards [--n 20] 게시판 주소를 마지막으로 본 날이 오래된 순으로(주 1회 새 글 확인용)
  python3 scripts/region_news.py stale      확인일이 90일 지난 줄(월 1회 다시 확인용)
  python3 scripts/region_news.py touch      "갱신" 날짜만 오늘로(줄을 더하거나 다시 확인한 날 마지막에)
"""
import argparse
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "region_news.json"
KST = timezone(timedelta(hours=9))
SINCE = "2025-01-01"
SHOW = 3                 # 페이지에 싣는 최근 건수
STALE_DAYS = 90          # 확인일이 이보다 오래되면 다시 확인할 줄
GOOD_DAYS = 60           # "좋은 밭" = 최근 이 날 수 안에 폼·전화·문자 반응이 온 지역
KINDS = {"A": "무단 방치 자동차 처리 공고", "B": "체납 차량 번호판 영치 단속",
         "C": "5등급 운행제한·조기폐차 공고", "D": "그 밖의 자동차 관련 공고"}
FIELDS = ("종류", "날짜", "제목", "기간또는대수", "낸부서", "글주소", "게시판목록주소", "확인일")

PLATE_RE = re.compile(r"\d{2,3}\s?[가-힣]\s?\d{4}")
PHONE_RE = re.compile(r"\d{2,4}-\d{3,4}-\d{4}")
MONEY_RE = re.compile(r"\d[\d,.]*\s*(원|만원|만 원|천원|억)|₩|최대|최고가|보장|무조건|100%|1위|1등|최저가")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")

# 종류별 문장 틀(날짜·부서·기간만 바뀐다). "공고를 냈습니다"처럼 관청이 한 일만 말한다
LINE = {
    "A": "{when} {dept}에서 무단 방치 자동차 처리 공고를 냈습니다{extra}.",
    "B": "{when} {dept}에서 체납 차량 번호판 영치 관련 공고를 냈습니다{extra}.",
    "C": "{when} {dept}에서 5등급 차량 운행제한·조기폐차 관련 공고를 냈습니다{extra}.",
    "D": "{when} {dept}에서 자동차 관련 공고를 냈습니다{extra}.",
}
# 실린 종류가 있을 때만 붙이는 안내 한 줄(사례·후기가 아니라 상담 안내)
AFTER = {
    "A": "방치 공고에 오른 차도 공고 기간 안에는 소유자가 직접 폐차할 수 있는 경우가 많습니다. 서류부터 같이 봐 드립니다.",
    "B": "체납이나 압류가 있는 차도 폐차할 수 있는지는 등록원부로 먼저 확인해 드립니다.",
    "C": "조기폐차 대상인지, 신청 순서는 공고 조건을 같이 보고 전화로 말씀드립니다.",
}

_CACHE: dict | None = None


def today() -> date:
    return datetime.now(KST).date()


def load() -> dict:
    global _CACHE
    if _CACHE is None:
        _CACHE = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {"지역": {}, "게시판": {}, "못 찾음": {}}
        for k in ("지역", "게시판", "못 찾음"):
            _CACHE.setdefault(k, {})
    return _CACHE


def save(d: dict) -> None:
    DATA.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# .go.kr 이 아닌 시·군·구청 공식 누리집(시·도 누리집이 직접 링크하는 것을 확인한 곳만, 2026-12-11 울산 시청 첫 화면)
OFFICIAL_HOSTS = ("www.ulju.ulsan.kr", "www.junggu.ulsan.kr", "www.donggu.ulsan.kr", "www.bukgu.ulsan.kr")


def official(url: str) -> bool:
    try:
        u = urlparse(url)
    except ValueError:
        return False
    host = u.hostname or ""
    return u.scheme in ("http", "https") and (host.endswith(".go.kr") or host in OFFICIAL_HOSTS)


def item_problems(it: dict) -> list[str]:
    errs = []
    if set(it) - set(FIELDS):
        errs.append(f"모르는 칸 {sorted(set(it) - set(FIELDS))}")
    if it.get("종류") not in KINDS:
        errs.append(f"종류가 A·B·C·D 가 아님({it.get('종류')})")
    for k in ("날짜", "확인일"):
        if not DATE_RE.fullmatch(str(it.get(k, ""))):
            errs.append(f"{k} 꼴이 YYYY-MM-DD 가 아님")
    if DATE_RE.fullmatch(str(it.get("날짜", ""))) and not (SINCE <= it["날짜"] <= today().isoformat()):
        errs.append(f"날짜 {it['날짜']} 가 {SINCE}~오늘 밖")
    for k in ("글주소", "게시판목록주소"):
        if not official(str(it.get(k, ""))):
            errs.append(f"{k} 가 공식 사이트(.go.kr)가 아님")
    if not str(it.get("제목", "")).strip() or len(it["제목"]) > 80:
        errs.append("제목이 비었거나 80자 넘음")
    if not str(it.get("낸부서", "")).strip() or len(it["낸부서"]) > 40 or re.search(r"\d", it["낸부서"]):
        errs.append("낸부서가 비었거나 40자 넘거나 숫자가 있음")
    for k in ("제목", "기간또는대수", "낸부서"):
        v = str(it.get(k, ""))
        if PLATE_RE.search(v) or PHONE_RE.search(v):
            errs.append(f"{k}에 차량번호·전화번호 꼴")
        if MONEY_RE.search(v):
            errs.append(f"{k}에 금액·단정 표현")
    return errs


def problems(d: dict | None = None) -> list[str]:
    d = d if d is not None else load()
    gu_keys, si_keys = _page_keys()
    out = []
    for key, items in d["지역"].items():
        if key not in gu_keys and key not in si_keys:
            out.append(f"{key}: 그런 구·시 페이지가 없음")
        if not isinstance(items, list):
            out.append(f"{key}: 소식은 목록이어야 함")
            continue
        seen = set()
        for i, it in enumerate(items):
            out += [f"{key} {i + 1}번째: {e}" for e in item_problems(it)]
            if it.get("글주소") in seen:
                out.append(f"{key} {i + 1}번째: 같은 글이 두 번")
            seen.add(it.get("글주소"))
    for key, boards in d["게시판"].items():
        for b in boards:
            for k in ("주소", "검색주소"):
                if b.get(k) and not official(b[k].replace("{검색어}", "x")):
                    out.append(f"{key} 게시판 {b.get('이름')}: {k} 가 공식 사이트가 아님")
    for key, nf in d["못 찾음"].items():
        if not DATE_RE.fullmatch(str(nf.get("확인일", ""))):
            out.append(f"{key} 못 찾음: 확인일 꼴")
    if d.get("갱신") and not DATE_RE.fullmatch(d["갱신"]):
        out.append("갱신 날짜 꼴")
    return out


def _page_keys() -> tuple[set, set]:
    gu = json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))
    si = json.loads((ROOT / "data" / "si.json").read_text(encoding="utf-8"))
    return {g["slug"] for g in gu}, {"si:" + s["sido"] for s in si}


def key_for(sido: str, sigungu: str | None = None) -> str:
    from build_site import gu_slug
    return gu_slug(sido, sigungu) if sigungu else "si:" + sido


def shown_items(key: str, skip_urls: set | None = None) -> list[dict]:
    """페이지에 실을 SHOW 건: A·B·C 종류마다 가장 최근 것 하나씩 먼저, 남는 자리는 나머지에서 최근 순.
    보일 때는 날짜 최신순. 조기폐차 칸에 이미 나온 공고 주소는 뺀다."""
    items = [it for it in load()["지역"].get(key, []) if not item_problems(it)]
    items = [it for it in items if it["글주소"] not in (skip_urls or set())]
    items = sorted(items, key=lambda it: (it["날짜"], it["글주소"]), reverse=True)
    picked = []
    for kind in ("A", "B", "C"):
        it = next((x for x in items if x["종류"] == kind), None)
        if it and len(picked) < SHOW:
            picked.append(it)
    picked += [it for it in items if it not in picked][:SHOW - len(picked)]
    return sorted(picked, key=lambda it: (it["날짜"], it["글주소"]), reverse=True)


def kdate(iso: str) -> str:
    y, m, dd = iso.split("-")
    return f"{y}년 {int(m)}월 {int(dd)}일"


def line_text(it: dict) -> str:
    extra = f"({it['기간또는대수'].strip()})" if it.get("기간또는대수", "").strip() else ""
    return LINE[it["종류"]].format(when=kdate(it["날짜"]), dept=it["낸부서"].strip(), extra=extra)


def section_html(key: str, gu: str, esc, skip_urls: set | None = None) -> str:
    """"관청 소식" 칸(공공 정보 표 아래). 실을 소식이 없으면 빈 글자."""
    items = shown_items(key, skip_urls)
    if not items:
        return ""
    lis = "".join(
        f'<li><p>{esc(line_text(it))}</p>'
        f'<a href="{esc(it["글주소"])}" target="_blank" rel="noopener noreferrer">「{esc(it["제목"].strip())}」 원문 보기</a>'
        f'<small>{esc(it["낸부서"].strip())} 게시판 · 확인일 {esc(it["확인일"])}</small></li>' for it in items)
    kinds = []
    for it in items:
        if it["종류"] in AFTER and it["종류"] not in kinds:
            kinds.append(it["종류"])
    after = "".join(f'<p class="note">{esc(AFTER[k])}</p>' for k in kinds)
    return (f'<h3 class="news-title">{esc(gu)} 관청 소식</h3>'
            f'<p class="note">{esc(gu)} 관청 게시판에 올라온 자동차 관련 공고입니다. 대상 차량과 기간은 원문에서 확인하세요.</p>'
            f'<ul class="region-news">{lis}</ul>{after}')


def news_faq(key: str, gu: str, skip_urls: set | None = None) -> tuple[str, str] | None:
    """가장 최근 A(방치)·B(영치) 소식으로 FAQ 하나(날짜·기관을 첫 두 문장 안에). 없으면 None."""
    for it in shown_items(key, skip_urls):
        when, dept = kdate(it["날짜"]), it["낸부서"].strip()
        if it["종류"] == "A":
            return (f"{gu}에 오래 세워 둔 차, 관청이 처리하기도 하나요?",
                    f"네, {dept}에서 {when}에 무단 방치 자동차 처리 공고를 냈듯이 오래 방치된 차는 공고 뒤 처리될 수 있습니다. "
                    f"공고 기간 안에는 소유자가 직접 폐차할 수 있는 경우가 많아, 타지 않는 차라면 그 전에 전화 주세요.")
        if it["종류"] == "B":
            return (f"{gu}에서도 체납 차 번호판 영치를 하나요?",
                    f"네, {dept}에서 {when}에 체납 차량 번호판 영치 관련 공고를 냈습니다. "
                    f"체납이나 압류가 있는 차도 폐차할 수 있는지는 등록원부로 먼저 확인해 드립니다.")
    return None


# ---------- 자동 단계가 쓰는 목록 ----------

def good_fields(days: int = GOOD_DAYS) -> list[str]:
    """최근 days 일 폼·전화·문자 반응이 온 구 페이지 slug(반응 많은 순). 동·사례 페이지 반응은 그 구로 센다."""
    from urllib.parse import unquote
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_site import gu_file, gu_slug
    L = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))  # noqa: E731
    gu = L("data/gu.json")
    by_file = {gu_file(g["sido"], g["sigungu"]): g["slug"] for g in gu}
    regions = {r["slug"]: r for r in L("data/regions.json")}
    cases = L("cases/index.json")
    cases = {c["slug"]: c for c in (cases["cases"] if isinstance(cases, dict) else cases)}
    score: Counter = Counter()
    try:
        ga = L("data/ga4_daily.json")["days"]
        since = (date.fromisoformat(max(ga)) - timedelta(days=days - 1)).isoformat()
    except Exception:
        ga, since = {}, (today() - timedelta(days=days)).isoformat()

    def slug_of(p: str):
        p = unquote(p)
        if p.startswith("/gu/"):
            return by_file.get(p[4:])
        if p.startswith("/pages/") and (r := regions.get(p[7:-5])):
            return gu_slug(r["sido"], r["sigungu"])
        if p.startswith("/cases/") and (c := cases.get(p[7:-5])):
            return gu_slug(c["sido"], c["sigungu"])
        if p.startswith("/si/"):
            return "si:" + next((s for s in _si_names() if _si_file(s) == p[4:]), "")
        return None
    for d, v in ga.items():
        if d < since:
            continue
        for pg in v.get("pages", []):
            n = sum(pg.get(k, 0) for k in ("quote_submit", "call_click", "sms_click"))
            if n and (k := slug_of(pg["page"])):
                score[k] += n
    try:
        for r in L("data/form_inquiries.json")["rows"]:
            if r["date"] >= since and (k := by_file.get(r.get("page") or "")):
                score[k] += 1
    except Exception:
        pass
    gu_keys, si_keys = _page_keys()
    return [k for k, _ in score.most_common() if k in gu_keys or k in si_keys]


def _si_names() -> list[str]:
    return [s["sido"] for s in json.loads((ROOT / "data" / "si.json").read_text(encoding="utf-8"))]


def _si_file(sido: str) -> str:
    from build_si import si_rel
    return si_rel(sido).split("/", 1)[1]


def zero_case_keys() -> list[str]:
    from build_gu import gu_cases
    gu = json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))
    cases = json.loads((ROOT / "cases" / "index.json").read_text(encoding="utf-8"))
    cases = cases["cases"] if isinstance(cases, dict) else cases
    return [g["slug"] for g in gu if not gu_cases(g["slug"], cases)]


def todo(n: int = 10) -> list[str]:
    """장부가 빈 지역(소식·못 찾음 둘 다 없음): 좋은 밭 → 사례 0건 → 나머지(gu.json 순서, 시·도는 맨 끝)."""
    d = load()
    done = set(d["지역"]) | set(d["못 찾음"])
    gu_keys, si_keys = _page_keys()
    gu_order = [g["slug"] for g in json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))]
    order, seen = [], set()
    for k in good_fields() + zero_case_keys() + gu_order + sorted(si_keys):
        if k not in seen:
            seen.add(k)
            order.append(k)
    return [k for k in order if k not in done][:n]


def boards_due(n: int = 20) -> list[tuple[str, dict]]:
    """게시판을 마지막으로 본 날이 오래된 순(주 1회 새 글 확인)."""
    rows = [(k, b) for k, bs in load()["게시판"].items() for b in bs]
    return sorted(rows, key=lambda kb: kb[1].get("본날") or "")[:n]


def stale(days: int = STALE_DAYS) -> list[tuple[str, dict]]:
    cut = (today() - timedelta(days=days)).isoformat()
    out = [(k, it) for k, items in load()["지역"].items() for it in items if it.get("확인일", "") < cut]
    out += [(k, {"못 찾음": v}) for k, v in load()["못 찾음"].items() if v.get("확인일", "") < cut]
    return out


def name_of(key: str) -> str:
    if key.startswith("si:"):
        return key[3:]
    g = next((g for g in json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8")) if g["slug"] == key), None)
    return f"{g['sido']} {g['sigungu']}" if g else key


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    ap = argparse.ArgumentParser(description="관청 소식 장부")
    ap.add_argument("cmd", nargs="?", default="check", choices=["check", "show", "todo", "boards", "stale", "touch"])
    ap.add_argument("--n", type=int, default=None)
    a = ap.parse_args()
    d = load()
    if a.cmd == "check":
        errs = problems(d)
        print("문제 없음" if not errs else "문제 " + str(len(errs)) + "건\n  " + "\n  ".join(errs))
        sys.exit(1 if errs else 0)
    if a.cmd == "show":
        gu_keys, si_keys = _page_keys()
        filled = [k for k, v in d["지역"].items() if v]
        print(f"관청 소식 장부(갱신 {d.get('갱신', '-')}): 소식 있는 지역 {len(filled)} · 못 찾음 {len(d['못 찾음'])} · "
              f"아직 안 본 지역 {len(gu_keys | si_keys) - len(set(d['지역']) | set(d['못 찾음']))} (구·시 페이지 {len(gu_keys | si_keys)})")
        kinds = Counter(it["종류"] for v in d["지역"].values() for it in v)
        print("  종류별: " + " · ".join(f"{k} {kinds.get(k, 0)}건" for k in KINDS))
        for k, v in d["지역"].items():
            if v:
                print(f"  {name_of(k)}: " + ", ".join(f"{it['종류']} {it['날짜']}" for it in sorted(v, key=lambda x: x['날짜'], reverse=True)))
        return
    if a.cmd == "todo":
        for k in todo(a.n or 10):
            print(f"{k}\t{name_of(k)}")
        return
    if a.cmd == "boards":
        for k, b in boards_due(a.n or 20):
            print(f"{k}\t{name_of(k)}\t{b.get('이름')}\t본날 {b.get('본날') or '-'}\t{b.get('검색주소') or b.get('주소')}")
        return
    if a.cmd == "stale":
        rows = stale()
        print(f"확인일 {STALE_DAYS}일 지난 줄 {len(rows)}개")
        for k, it in rows:
            print(f"  {name_of(k)}\t" + (f"못 찾음 {it['못 찾음'].get('확인일')}" if "못 찾음" in it else f"{it['종류']} {it['날짜']} 확인일 {it['확인일']}\t{it['글주소']}"))
        return
    if a.cmd == "touch":
        d["갱신"] = today().isoformat()
        save(d)
        print(f"갱신 {d['갱신']}")


if __name__ == "__main__":
    main()
