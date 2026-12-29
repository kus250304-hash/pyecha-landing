"""
폐차 질문 사전(/qna/, 2026-12-15 병한님 "질문 사전 상자 1"). 규칙은 docs/qna-rules.md, 후보 표는 docs/qna-queue.md.

질문 하나에 쪽 하나. 실제로 받은 질문, 확인된 답만 올린다(편수를 채우는 일이 아님). 자료는 data/qna.json.

사용법
  python3 scripts/qna.py add <파일.json>        # 새 쪽(하나 또는 목록) 검사 → 통과하면 넣음(상태 "통과", 법·세금이거나 read_first 가 있으면 "읽기 대기")
  python3 scripts/qna.py check                  # 자료 전체 검사(check_pages.py 도 부름)
  python3 scripts/qna.py next [--apply] [--n 2] # "통과" 가운데 오늘 공개할 것(하루 2쪽까지). --apply 면 "공개"로
  python3 scripts/qna.py build [--keep-dates]   # 공개한 쪽 + 목록 쪽 만들기, 사이트맵 다시 쓰기(build_site.py 도 매번 부름)
  python3 scripts/qna.py approve <slug>         # 병한님이 읽은 법·세금 답·돈 약속 답 → "통과"
  python3 scripts/qna.py hold <slug> <까닭>     # 보류
  python3 scripts/qna.py wait [--write]         # 읽기 대기 목록(--write: docs/qna-read-wait.md, 없으면 파일을 지움)
  python3 scripts/qna.py show                   # 상태별 수와 목록

쪽 모양(위에서 아래로): 사이트 공통 첫 화면(H1 = 손님 말 그대로의 질문) → 첫 문단 = 답(variants.FAQ_ANSWER_RULE) →
자세히 3~6줄(줄마다 "공식 근거"·"폐차119가 진행하는 방식") → 이 질문을 받은 때 → 전화 전에 스스로 볼 것(있을 때만) →
관련 안내 글 1개·관련 질문 3개 → 확인한 날 → 하단 폼·지역 링크·고지·바닥글.
"""
import argparse
import html as htmllib
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
QNA_PATH = ROOT / "data" / "qna.json"
TEMPLATE = ROOT / "templates" / "qna.html"
DONG_TEMPLATE = ROOT / "templates" / "region-landing-v2.html"
OUT = ROOT / "qna"
WAIT_DOC = ROOT / "docs" / "qna-read-wait.md"
LIST_FILE = "index.html"   # 목록 쪽. 정식 주소는 https://pyecha119.com/qna/ (sitemap_lib.loc_for)
OG_STEM = "qna"            # 사전 쪽 전부 같은 대표 이미지 og/qna.png
KST = timezone(timedelta(hours=9))

GROUPS = [("before", "폐차 전"), ("during", "진행할 때"), ("after", "폐차한 뒤"), ("compare", "견주기")]
STATUSES = ("후보", "보류", "읽기 대기", "통과", "공개")
SHOWN = ("통과", "읽기 대기", "공개")   # 내용 검사를 하는 상태
VIA = ("통화", "문자", "폼", "검색어")
DEALS = {"": "", "폐차": "폐차 때 받은 질문", "상담": "상담 때 받은 질문"}
PLACE_WHY = ("끝난 거래", "14일 넘게 조용한 문의")
BASIS_LABEL = {"공식": "공식 근거", "방식": "폐차119가 진행하는 방식"}
DAILY_MAX = 2
BODY_MIN, BODY_MAX = 400, 900
DETAIL_MIN, DETAIL_MAX = 3, 6
SELF_MAX = 2
RELATED_MAX = 3
SENT_MIN = 12  # 같은 문장 검사에서 보는 문장 길이(공백·문장부호 뺀 글자 수)

# 2026-12-14 병한님 낱말 기준(이 쪽 종류에서만): 견인비 답의 한 문장, 업체 소개 줄
TOW_OK = "무료견인 — 견인비는 따로 받지 않습니다"
NOTICE = "등록 폐차장과 함께 진행합니다. 차량 상태와 조건에 따라 폐차와 수출 비교매입 중 더 적합한 쪽으로 안내합니다."
LIST_INTRO = ("상담 전화·문자로 실제로 받은 질문에 하나씩 답을 적었습니다. "
              "답마다 근거가 공식 자료인지 폐차119가 진행하는 방식인지, 그 질문을 언제 받았는지를 함께 적었습니다.")

BAN_RE = re.compile(r"보장|무조건|100%|1위|1등|최저가|최고가|최대(?!한)|실시간\s*접수|24\s*시간|전국|멀리|먼\s*거리|거리|가까운|km|킬로"
                    r"|폐차장\s*이름으로|협력\s*업체|협력\s*폐차장|출장\s*방문|방문\s*상담|1\+1|견적에\s*(?:포함|반영)|매매|중고차로\s*팔")
AMOUNT_RE = re.compile(r"\d[\d,.]*\s*(원|만원|만 원|천원|억)|₩|견적가|매입가")
LAW_RE = re.compile(r"법|조\b|제\d+조|세금|자동차세|과태료|범칙금|보험|환급|시행령|시행규칙")
OFFICIAL_HOSTS = (".go.kr", "law.go.kr")

# 핵심 낱말(겹침 검사): 뜻이 같은 말을 한 열쇠로 묶는다. 새 질문이 아무 열쇠에도 안 걸리면 check 가 알려 줌 → 여기 더함
CORE = [
    ("견인", r"견인|탁송"), ("입금", r"입금|돈[은을이]|현금"), ("계좌", r"계좌"), ("말소", r"말소|반납확인서"),
    ("서류", r"서류|신분증|면허증|인감|위임장|등록증"), ("압류", r"압류"), ("저당", r"저당"), ("상속", r"상속"), ("법인", r"법인"),
    ("시동", r"시동|키도|키가|열쇠|고장"), ("번호판", r"번호판"), ("보험", r"보험"), ("세금", r"세금|과태료|자동차세"),
    ("조기폐차", r"조기폐차|지원금|저감장치"), ("수출", r"수출"), ("중고", r"중고"), ("사진", r"사진"),
    ("견적", r"견적|더 준다|더 주"), ("금액", r"얼마|금액|시세"), ("일정", r"오늘|주말|몇 시|며칠|날짜"), ("짐", r"짐"),
    ("위치", r"주차장|위치"), ("신고", r"구청|신고"), ("대리", r"가족|대신|대리"), ("건설기계", r"건설기계|굴삭기"),
    ("처음", r"처음|뭐부터"), ("업체", r"업체|폐차장이 멀|멀리"), ("정식", r"정식|문제 안"),
    ("입회", r"사람이 없|차주가 없|안 계셔|자리에 없"), ("엔진", r"엔진"),  # 2026-12-16 병한님 답 2·6번
    ("차령", r"차령|\d+년 넘은|오래된|몇 년 된"), ("방치", r"방치|세워 ?둔"), ("수리", r"수리|고쳐"), ("절차", r"절차|순서"),
    ("운행", r"몰고|운전해서"), ("사고", r"사고"), ("등록지", r"등록은|등록된|등록지"), ("기름", r"기름|연료"), ("검사", r"검사"), ("섬", r"섬에|섬 "), ("통행료", r"통행료|하이패스"), ("정비소", r"정비소|카센터|공업사"),   # 2026-12-30 사례 걱정 칸에서 온 질문 3개
]
# 안내·주제 12장의 제목 주제 낱말(이 주제와 같은 질문은 안내 글이 정본). 안내 글을 새로 만들면 여기도 더한다(check 가 확인)
GUIDE_CORE = {
    "폐차-절차.html": {"절차"}, "폐차-필요-서류.html": {"서류"}, "조기폐차-지원-안내.html": {"조기폐차"},
    "폐차-수출-비교.html": {"수출"}, "폐차-금액-정하는-방법.html": {"금액"}, "압류-있는-차-폐차.html": {"압류"},
    "차령초과-폐차.html": {"차령"}, "저당만-있는-차.html": {"저당"}, "시동-안-걸리는-차.html": {"시동"},
    "상속차-법인차-서류.html": {"상속", "법인"}, "방치차-오래-세워둔-차.html": {"방치"}, "고쳐-탈까-폐차할까.html": {"수리"},
}


# ---------------------------------------------------------------- 자료
def today() -> str:
    return datetime.now(KST).date().isoformat()


def load() -> dict:
    return json.loads(QNA_PATH.read_text(encoding="utf-8")) if QNA_PATH.exists() else {"items": []}


def save(data: dict) -> None:
    QNA_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def items() -> list[dict]:
    return load().get("items", [])


def published(data: dict | None = None) -> list[dict]:
    return [x for x in (data or load())["items"] if x.get("status") == "공개"]


def has_published() -> bool:
    return bool(published())


def page_file(it: dict) -> str:
    return f"{it['slug']}.html"


def core_words(q: str) -> set[str]:
    return {key for key, pat in CORE if re.search(pat, q)}


def is_law(it: dict) -> bool:
    """법·세금 답: 공식 근거 줄이 법령·세금·과태료·보험·환급 이야기이거나 법령 사이트 링크. 또는 law 가 참."""
    if it.get("law"):
        return True
    for d in it.get("details", []):
        if d.get("basis") == "공식" and ("law.go.kr" in (d.get("url") or "") or LAW_RE.search(d.get("text", ""))):
            return True
    return False


def needs_read(it: dict) -> bool:
    """병한님이 읽은 뒤에만 공개하는 답: 법·세금 답, 또는 read_first(까닭)가 있는 답(2026-12-16 — 돈 약속이 든 답)."""
    return is_law(it) or bool(it.get("read_first"))


def month_text(months: list[str]) -> str:
    """["2026-10","2026-11"] → "2026년 10월·11월"(해가 바뀌면 해를 다시 씀)."""
    out, year = [], None
    for m in sorted(months):
        y, mo = m.split("-")
        out.append(f"{y}년 {int(mo)}월" if y != year else f"{int(mo)}월")
        year = y
    return "·".join(out)


def asked_text(it: dict) -> str:
    a = it.get("asked") or {}
    parts = [month_text(a.get("months", []))]
    if a.get("via"):
        parts.append("·".join(a["via"]))
    if a.get("place"):
        parts.append(a["place"])
    line = "이 질문을 받은 때: " + ", ".join(p for p in parts if p)
    return line + (f" — {DEALS[a.get('deal', '')]}" if a.get("deal") else "")


def date_text(iso: str) -> str:
    d = datetime.fromisoformat(iso)
    return f"{d.year}년 {d.month}월 {d.day}일"


def body_text(it: dict) -> str:
    """분량을 세는 본문: 첫 문단 + 자세히 + 받은 때 + 스스로 볼 것."""
    return " ".join([it.get("answer", "")] + [d.get("text", "") for d in it.get("details", [])]
                    + [asked_text(it)] + list(it.get("self_check", [])))


def written_text(it: dict) -> str:
    """우리가 쓴 글(금지 낱말을 보는 곳): 첫 문단 + 자세히 + 스스로 볼 것. 질문(손님 말)은 개인정보만 본다."""
    return " ".join([it.get("answer", "")] + [d.get("text", "") for d in it.get("details", [])] + list(it.get("self_check", [])))


# ---------------------------------------------------------------- 같은 문장 검사
def _norm(s: str) -> str:
    return re.sub(r"[\s.,!?·~—–\-'\"“”‘’()\[\]:;…/]", "", s)


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n|(?<=다\.)|(?<=요\.)", text) if s.strip()]


def _visible(page_html: str) -> str:
    t = re.sub(r"<(script|style|svg)\b.*?</\1>", " ", page_html, flags=re.S | re.I)
    t = re.sub(r"<(p|li|h[1-6]|div|summary|details|section|br|td|th|span)\b[^>]*>", "\n", t)
    return htmllib.unescape(re.sub(r"<[^>]+>", " ", t))


_CORPUS: set[str] | None = None


def corpus() -> set[str]:
    """지역 쪽·안내 글·주제 쪽·통화 FAQ 풀·블로그 초안의 문장(정규화). 사전 쪽 글은 이 문장을 그대로 쓰지 않는다."""
    global _CORPUS
    if _CORPUS is not None:
        return _CORPUS
    import variants as V
    from build_guide import GUIDES, TOPICS, guide_text, topic_text
    texts = [a for _, a in V.CALL_FAQ] + [a for v in V.DONG_FAQ for a in v] + list(V.TOW_NOTE) + [V.far_faq("○○")[1]]
    texts += [guide_text(g) for g in GUIDES] + [topic_text(t) for t in TOPICS]
    for name in ("region-landing-v2.html", "gu-landing.html", "si-landing.html", "case.html"):
        f = ROOT / "templates" / name
        if f.exists():
            texts.append(_visible(f.read_text(encoding="utf-8")))
    for d in ("gu", "si", "guide"):
        texts += [_visible(f.read_text(encoding="utf-8")) for f in sorted((ROOT / d).glob("*.html"))]
    texts += [f.read_text(encoding="utf-8") for f in sorted((ROOT / "docs" / "blog-drafts").rglob("*.md"))]
    out = set()
    for t in texts:
        for s in _sentences(t):
            k = _norm(s)
            if len(k) >= SENT_MIN:
                out.add(k)
    _CORPUS = out
    return out


# ---------------------------------------------------------------- 검사
def item_problems(it: dict, all_items: list[dict]) -> list[str]:
    """쪽 하나의 문제(쉬운 말). all_items 는 겹침을 볼 다른 쪽들(자기 자신 포함해도 됨)."""
    import variants as V
    from build_guide import ALL_GUIDES
    import build_cases
    import case_story
    from check_pages import TOW_BAN_RE
    out = []
    slug, q = it.get("slug", ""), it.get("q", "")
    if not slug or "/" in slug or slug.endswith(".html") or slug == LIST_FILE[:-5]:
        out.append(f"slug '{slug}' 가 알맞지 않음")
    if not q.endswith("?"):
        out.append("질문(q)이 물음표로 끝나지 않음")
    st = it.get("status")
    if st not in STATUSES:
        out.append(f"상태 '{st}' 가 {STATUSES} 가운데 하나가 아님")
    if st == "보류" and not it.get("hold_reason"):
        out.append("보류인데 까닭(hold_reason)이 없음")
    if it.get("group") not in dict(GROUPS):
        out.append(f"묶음(group) '{it.get('group')}' 가 {[k for k, _ in GROUPS]} 가운데 하나가 아님")
    if build_cases.CUSTOMER_RE.search(q):
        out.append("질문에 손님 정보(전화·차번호·주소) 꼴이 있음")
    if st not in SHOWN:
        return out
    law = needs_read(it)
    if st == "읽기 대기" and not law:
        out.append("읽기 대기인데 법·세금 답도 아니고 read_first(까닭)도 없음(통과로)")
    if st in ("통과", "공개") and law and not it.get("read_ok"):
        out.append("법·세금 답·돈 약속 답(read_first)은 병한님이 읽은 뒤에만 통과·공개(qna.py approve)")
    if st == "공개" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", it.get("published") or ""):
        out.append("공개인데 공개한 날(published)이 없음")
    # 첫 문단
    ans = it.get("answer", "")
    if not ans:
        out.append("첫 문단(answer)이 없음")
    elif p := V.faq_answer_problem(q, ans):
        out.append(f"첫 문단: {p}")
    # 자세히
    det = it.get("details", [])
    if not DETAIL_MIN <= len(det) <= DETAIL_MAX:
        out.append(f"자세히 줄이 {len(det)}개({DETAIL_MIN}~{DETAIL_MAX}개여야 함)")
    for i, d in enumerate(det, 1):
        b = d.get("basis")
        if b not in BASIS_LABEL:
            out.append(f"자세히 {i}번째 줄 근거 종류 '{b}' 가 공식·방식 가운데 하나가 아님")
        if not d.get("text"):
            out.append(f"자세히 {i}번째 줄 글이 없음")
        if b == "공식":
            u = d.get("url") or ""
            host = urlparse(u).netloc
            if not u.startswith("https://") or not host.endswith(OFFICIAL_HOSTS):
                out.append(f"자세히 {i}번째 줄: 공식 근거인데 링크가 관청·법령 사이트(https, .go.kr)가 아님")
            if not d.get("label"):
                out.append(f"자세히 {i}번째 줄: 공식 근거 링크 이름(label)이 없음")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d.get("opened") or ""):
                out.append(f"자세히 {i}번째 줄: 공식 근거를 직접 연 날(opened)이 없음")
        if b == "방식" and not d.get("ref"):
            out.append(f"자세히 {i}번째 줄: 방식 근거가 어디서 왔는지(ref)가 없음")
    if len(it.get("self_check", [])) > SELF_MAX:
        out.append(f"전화 전에 스스로 볼 것이 {len(it['self_check'])}줄({SELF_MAX}줄까지)")
    # 받은 때
    a = it.get("asked") or {}
    months = a.get("months") or []
    if not months or any(not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", m) for m in months):
        out.append("받은 때(asked.months)가 없거나 YYYY-MM 꼴이 아님")
    if any(v not in VIA for v in a.get("via", [])):
        out.append(f"받은 경로(asked.via)는 {VIA} 가운데서만")
    if a.get("deal", "") not in DEALS:
        out.append("asked.deal 은 '폐차'·'상담'·'' 가운데 하나")
    if a.get("place") and a.get("place_why") not in PLACE_WHY:
        out.append(f"받은 때에 시·군·차종을 쓰려면 place_why 가 {PLACE_WHY} 가운데 하나여야 함")
    # 링크
    guide_files = {g["file"] for g in ALL_GUIDES}
    if it.get("guide") not in guide_files:
        out.append(f"관련 안내 글 '{it.get('guide')}' 가 안내·주제 12장에 없음")
    slugs = {x.get("slug") for x in all_items}
    rel = it.get("related", [])
    if len(rel) > RELATED_MAX or slug in rel or any(r not in slugs for r in rel):
        out.append(f"관련 질문(related)은 다른 사전 쪽 slug {RELATED_MAX}개까지")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", it.get("checked") or ""):
        out.append("확인한 날(checked)이 없음")
    # 분량
    n = len(body_text(it))
    if not BODY_MIN <= n <= BODY_MAX:
        out.append(f"본문 {n}자({BODY_MIN}~{BODY_MAX}자여야 함 — 늘리려고 말을 보태지 않음, 못 채우면 쪽을 만들지 않음)")
    # 낱말
    w = written_text(it)
    w_tow = w.replace(TOW_OK, " ")
    for m in BAN_RE.finditer(w):
        out.append(f"쓰지 않는 말 '{m.group(0)}' → …{w[max(0, m.start() - 15):m.end() + 15]}…")
    for m in AMOUNT_RE.finditer(w):
        out.append(f"금액 표현 '{m.group(0)}'")
    for m in TOW_BAN_RE.finditer(w_tow):
        out.append(f"견인비 표현 '{m.group(0)}' (사전 쪽에서 쓸 수 있는 것은 '{TOW_OK}' 한 문장)")
    if m := case_story.INSURANCE_TOW_RE.search(w_tow):
        out.append(f"보험 견인 이야기 '{m.group(0)}'")
    if m := build_cases.EXPORT_CLAIM_RE.search(w):
        out.append(f"수출이 된다/안 된다는 단정 '{m.group(0)}'")
    if m := build_cases.CUSTOMER_RE.search(w + " " + asked_text(it)):
        out.append(f"손님 정보(전화·차번호·주소) 꼴 '{m.group(0)}'")
    if "무료견인" in w and TOW_OK not in w:
        out.append(f"'무료견인'은 '{TOW_OK}' 한 문장으로만")
    # 같은 문장(지역 쪽·안내 글·주제 쪽·통화 FAQ 풀·블로그 초안)
    seen = corpus()
    for s in _sentences(w):
        k = _norm(s)
        if len(k) >= SENT_MIN and k in seen:
            out.append(f"다른 쪽에 이미 있는 문장 → {s.strip()[:60]} (같은 사실을 새 문장으로)")
    # 겹침(다른 사전 쪽, 안내 글 제목 주제)
    mine = core_words(q)
    if not mine:
        out.append("질문의 핵심 낱말을 못 찾음 — qna.CORE 에 낱말을 더해 겹침 검사가 되게 함")
    ok = {x.get("slug") for x in it.get("not_same", []) if x.get("why")}
    for other in all_items:
        if other.get("slug") == slug or other.get("status") in ("보류", "후보") or other.get("slug") in ok:
            continue
        both = mine & core_words(other.get("q", ""))
        if both:
            out.append(f"'{other['q']}' 와 핵심 낱말 {sorted(both)} 이 겹침 — 합치거나 not_same 에 까닭")
    if not it.get("guide_ok"):
        for f, words in GUIDE_CORE.items():
            if mine & words:
                out.append(f"안내 글 {f} 의 주제({sorted(mine & words)})와 같은 질문 — 안내 글이 정본(따로 둘 까닭이 있으면 guide_ok)")
    return out


def problems(data: dict | None = None) -> list[str]:
    """자료 전체 검사(check_pages.py 가 부름)."""
    from build_guide import ALL_GUIDES
    data = data or load()
    its = data.get("items", [])
    out = []
    missing = {g["file"] for g in ALL_GUIDES} - set(GUIDE_CORE)
    if missing:
        out.append(f"qna.GUIDE_CORE 에 안내 글 주제 낱말이 없음: {sorted(missing)}")
    slugs = [x.get("slug") for x in its]
    for s in {s for s in slugs if slugs.count(s) > 1}:
        out.append(f"slug '{s}' 가 두 번 있음")
    qs = [x.get("q") for x in its]
    for q in {q for q in qs if qs.count(q) > 1}:
        out.append(f"질문 '{q}' 가 두 번 있음")
    by_day: dict[str, int] = {}
    for x in its:
        if x.get("status") == "공개" and x.get("published"):
            by_day[x["published"]] = by_day.get(x["published"], 0) + 1
    for day, n in by_day.items():
        if n > DAILY_MAX and day not in data.get("sample_days", []):
            out.append(f"{day} 하루에 {n}쪽 공개(하루 {DAILY_MAX}쪽까지)")
    for x in its:
        out += [f"사전 '{x.get('slug')}': {p}" for p in item_problems(x, its)]
    return out


# ---------------------------------------------------------------- 쪽 만들기
def detail_html(d: dict, esc) -> str:
    label = BASIS_LABEL[d["basis"]]
    cls = "basis official" if d["basis"] == "공식" else "basis"
    src = ""
    if d["basis"] == "공식":
        src = (f' <a href="{esc(d["url"])}" target="_blank" rel="noopener noreferrer">출처: {esc(d["label"])}</a>'
               f' ({esc(date_text(d["opened"]))} 확인)')
    return f'<li><span class="{cls}">{label}</span>{esc(d["text"])}{src}</li>'


def answer_html(ans: str, esc) -> str:
    """첫 문단: 첫 문장은 굵게, 나머지는 이어서(한 문단)."""
    import variants as V
    first = V.first_sentence(ans)
    rest = ans[len(first):].strip()
    return f"<p><b>{esc(first)}</b>" + (f" {esc(rest)}" if rest else "") + "</p>"


def qna_sections(it: dict, pub: dict[str, dict], esc) -> str:
    from build_guide import ALL_GUIDES
    nav = {g["file"]: g["nav"] for g in ALL_GUIDES}
    rel = [pub[s] for s in it.get("related", []) if s in pub][:RELATED_MAX]
    self_html = ""
    if it.get("self_check"):
        self_html = ('      <div class="qna-self"><h3>전화 전에 스스로 볼 것</h3><ul>'
                     + "".join(f"<li>{esc(x)}</li>" for x in it["self_check"]) + "</ul></div>\n")
    links = ('      <nav class="qna-links" aria-label="관련 안내·질문">'
             f'<h2>관련 안내</h2><ul><li><a href="../guide/{esc(it["guide"])}">{esc(nav[it["guide"]])}</a></li></ul>'
             + ("<h2>관련 질문</h2><ul>" + "".join(f'<li><a href="{esc(page_file(r))}">{esc(r["q"])}</a></li>' for r in rel) + "</ul>"
                if rel else "")
             + f'<p><a href="{LIST_FILE}">폐차 질문 사전 전체 보기</a></p></nav>\n')
    return ('  <section id="answer" style="background:#fff">\n    <div class="wrap">\n'
            f'      <div class="local qna-answer">{answer_html(it["answer"], esc)}</div>\n'
            '      <h2 class="sec-title display">자세히</h2>\n'
            '      <ul class="qna-detail">' + "".join(detail_html(d, esc) for d in it["details"]) + "</ul>\n"
            f'      <p class="qna-asked">{esc(asked_text(it))}</p>\n'
            + self_html + links
            + f'      <p class="qna-checked">이 답을 확인한 날: {esc(date_text(it["checked"]))}</p>\n'
            '    </div>\n  </section>\n')


def list_sections(pub: list[dict], esc) -> str:
    groups = []
    for key, name in GROUPS:
        rows = [x for x in pub if x["group"] == key]
        if rows:
            groups.append(f'      <div class="qna-group" id="group-{key}"><h2 class="sec-title display">{esc(name)}</h2><ul>'
                          + "".join(f'<li><a href="{esc(page_file(x))}">{esc(x["q"])}</a></li>' for x in rows) + "</ul></div>\n")
    return ('  <section id="qna-list" style="background:#fff">\n    <div class="wrap">\n'
            f'      <div class="local"><p>{esc(LIST_INTRO)}</p></div>\n' + "".join(groups)
            + '    </div>\n  </section>\n')


def render_all(regions: list[dict], cfg: dict, gu_data: list[dict], keep_dates: bool = False) -> list[str]:
    """공개한 사전 쪽과 목록 쪽을 만들고, 공개하지 않은 쪽의 옛 파일은 지운다. 돌려주는 값: 바뀐 경로("qna/…", %인코딩)."""
    import analytics
    import og_image
    from build_guide import ALL_GUIDES, BOTTOM_FORM
    from build_site import area_links_html, esc, form_parts, page_jsonld, page_script, with_updated_date, UPDATED_MARK
    from first_screen import hero_top_html, sms_link
    from topics import LEAD_COMMON

    data = load()
    pub_list = published(data)
    pub = {x["slug"]: x for x in pub_list}
    OUT.mkdir(exist_ok=True)
    want = {page_file(x) for x in pub_list} | ({LIST_FILE} if pub_list else set())
    changed = []
    for f in sorted(OUT.glob("*.html")):
        if f.name not in want:
            f.unlink()
            changed.append(f"qna/{quote(f.name)}")
            print(f"지움(공개 아님): qna/{f.name}")
    if not pub_list:
        return changed

    template = re.sub(r"<!DOCTYPE html>\s*<!--.*?-->", "<!DOCTYPE html>", TEMPLATE.read_text(encoding="utf-8"), count=1, flags=re.S)
    dong_tpl = DONG_TEMPLATE.read_text(encoding="utf-8")
    style = re.search(r"<style>.*?</style>", dong_tpl, flags=re.S).group(0)
    sprite = re.search(r'<svg width="0" height="0"[^>]*>.*?</svg>', dong_tpl, flags=re.S).group(0)
    script = re.search(r"<script>\s*\(function \(\).*?</script>", dong_tpl, flags=re.S).group(0)
    base = cfg["site_base_url"].rstrip("/")
    phone_tel, phone_disp = cfg["phone_tel"], cfg["phone_display"]
    text_disp = cfg.get("text_reply_display") or ""
    text_tel = re.sub(r"\D", "", text_disp)
    kakao = cfg.get("kakao_channel_url")
    kakao_bar = (f'<a class="btn btn-kakao" href="{esc(kakao)}" target="_blank" rel="noopener noreferrer">카톡</a>' if kakao else "")
    if text_tel:
        href = f'href="{esc(sms_link({"sms_number": text_tel}, "", "폐차 문의"))}"'
        bar_second = f'<a class="btn btn-sms" {href}><svg><use href="#i-chat"/></svg>문자</a>' + kakao_bar
        bar_cols = "2fr 1fr 1fr" if kakao else "2fr 1fr"
    else:
        bar_second = '<a class="btn btn-quote" href="#quote" style="background:#fff"><svg><use href="#i-chat"/></svg>견적 남기기</a>'
        bar_cols = "3fr 2fr"
    area = area_links_html(regions, gu_data, qna_link=True)
    og_meta = og_image.parts(OG_STEM, "질문 사전", base, phone_disp, suffix="폐차")["OG_META"]
    list_url = f"{base}/qna/"
    guide_nav = "".join(f'<a href="../guide/{esc(g["file"])}">{esc(g["nav"])}</a>' for g in ALL_GUIDES)

    pages = [(None, LIST_FILE)] + [(x, page_file(x)) for x in pub_list]
    for it, fname in pages:
        if it is None:
            canonical = list_url
            title, h1 = "폐차 질문 사전", "폐차 질문 사전"
            meta_title = f"폐차 질문 사전 | 실제로 받은 질문과 답 · 전화 {phone_disp}"
            meta_desc = ("폐차 상담 전화·문자로 실제로 받은 질문에 하나씩 답했습니다. 답마다 근거와 받은 때를 적었습니다. "
                         f"전화 {phone_disp}" + (" · 문자 상담 가능." if text_disp else "."))
            crumbs = '<nav class="crumbs" aria-label="경로"><a href="../index.html">전체 지역</a> › 폐차 질문 사전</nav>'
            crumb_items = [("전체 지역", f"{base}/"), ("폐차 질문 사전", list_url)]
            jsonld = []
            sections = list_sections(pub_list, esc)
            form_region = "질문 사전 목록"
        else:
            import variants as V
            canonical = f"{base}/qna/{quote(fname)}"
            title = h1 = it["q"]
            meta_title = f"{it['q']} | 폐차 질문 사전 · 전화 {phone_disp}"
            meta_desc = f"{V.first_sentence(it['answer'])} 전화 {phone_disp}" + (" · 문자 상담 가능." if text_disp else ".")
            crumbs = ('<nav class="crumbs" aria-label="경로"><a href="../index.html">전체 지역</a> › '
                      f'<a href="{LIST_FILE}">폐차 질문 사전</a> › {esc(it["q"])}</nav>')
            crumb_items = [("전체 지역", f"{base}/"), ("폐차 질문 사전", list_url), (it["q"], canonical)]
            answer_text = " ".join([it["answer"]] + [d["text"] for d in it["details"]])
            jsonld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": it["q"], "acceptedAnswer": {"@type": "Answer", "text": answer_text}}]}]
            sections = qna_sections(it, pub, esc)
            form_region = "질문 사전 " + it["q"]
        jsonld.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(crumb_items, 1)]})
        form = form_parts(cfg, "질문 사전", form_region, canonical, meta_title)
        hero = hero_top_html(cfg, "", form, crumb=crumbs, updated=UPDATED_MARK, h1=h1, lead=LEAD_COMMON)
        top_nav = (f'<a href="{LIST_FILE}"' + (' aria-current="page"' if it is None else "") + ">질문 사전</a>" + guide_nav)
        values = {
            "ANALYTICS": analytics.head_html(cfg, "qna", "전국"), "ANALYTICS_BODY": analytics.body_end_html(cfg),
            "META_TITLE": esc(meta_title), "META_DESC": esc(meta_desc), "CANONICAL": canonical, "SITE_NAME": esc(cfg["site_name"]),
            "OG_META": og_meta, "JSONLD": json.dumps(jsonld, ensure_ascii=False), "PAGE_JSONLD": page_jsonld(meta_title, canonical),
            "STYLE": style, "SPRITE": sprite, "TOP_NAV": top_nav, "HERO_TOP": hero, "SECTIONS_HTML": sections,
            "BOTTOM_FORM": BOTTOM_FORM.format(**form), "AREA_LINKS": area, "NOTICE": esc(NOTICE),
            "PHONE_TEL": phone_tel, "PHONE_DISPLAY": phone_disp, "BAR_SECOND": bar_second,
            "YOUTUBE_URL": esc(cfg["youtube_url"]), "BLOG_URL": esc(cfg["blog_url"]), "SCRIPT": page_script(script, cfg),
        }

        def sub(m: re.Match) -> str:
            if m.group(1) not in values:
                raise KeyError(f"사전 템플릿 자리 {m.group(1)} 에 대응하는 값이 없습니다")
            return values[m.group(1)]

        html_text = re.sub(r"\{\{(\w+)\}\}", sub, template).replace("{{BAR_COLS}}", bar_cols)
        out = OUT / fname
        old = out.read_text(encoding="utf-8") if out.exists() else None
        html_text = with_updated_date(html_text, old, keep_dates=keep_dates, path=out)
        if old != html_text:
            out.write_text(html_text, encoding="utf-8")
            changed.append(f"qna/{quote(fname)}")
            print(f"렌더링: qna/{fname}")
    return changed


# ---------------------------------------------------------------- 명령
def cmd_add(path: str) -> int:
    data = load()
    new = json.loads(Path(path).read_text(encoding="utf-8"))
    new = new if isinstance(new, list) else [new]
    have = {x["slug"] for x in data["items"]}
    errs = []
    for it in new:
        it.setdefault("added", today())
        it.setdefault("checked", today())
        it["status"] = "읽기 대기" if needs_read(it) and not it.get("read_ok") else "통과"
        if it.get("slug") in have:
            errs.append(f"{it.get('slug')}: 이미 있는 slug")
        errs += [f"{it.get('slug')}: {p}" for p in item_problems(it, data["items"] + new)]
    if errs:
        print("넣지 못함:\n  " + "\n  ".join(errs))
        return 1
    data["items"] += new
    save(data)
    for it in new:
        print(f"넣음: {it['slug']} — {it['status']}")
    return 0


def cmd_next(apply: bool, n: int) -> int:
    data = load()
    day = today()
    done = sum(1 for x in data["items"] if x.get("status") == "공개" and x.get("published") == day)
    room = max(0, n - done)
    pick = [x for x in data["items"] if x.get("status") == "통과"][:room]
    print(f"오늘({day}) 이미 공개 {done}쪽, 더 공개할 수 있는 수 {room}")
    for x in pick:
        print(f"  공개 {'함' if apply else '할 것'}: {x['slug']} — {x['q']}")
        if apply:
            x["status"], x["published"] = "공개", day
    if apply and pick:
        if n > DAILY_MAX:
            data.setdefault("sample_days", [])
            if day not in data["sample_days"]:
                data["sample_days"].append(day)
        save(data)
    return 0


def cmd_set(slug: str, status: str, reason: str = "") -> int:
    data = load()
    for x in data["items"]:
        if x["slug"] == slug:
            if status == "통과":
                if x.get("status") != "읽기 대기":
                    print(f"{slug}: 읽기 대기가 아님(지금 {x.get('status')})")
                    return 1
                x["read_ok"] = f"{today()} 병한님"
            x["status"] = status
            if reason:
                x["hold_reason"] = reason
            save(data)
            print(f"{slug}: {status}")
            return 0
    print(f"없는 slug: {slug}")
    return 1


def cmd_wait(write: bool) -> int:
    rows = [x for x in items() if x.get("status") == "읽기 대기"]
    lines = ["# 질문 사전 — 병한님 읽기 대기", "",
             "법·세금 답이나 돈 약속이 든 사전 쪽은 병한님이 읽은 뒤에만 공개합니다(docs/qna-rules.md). 읽고 괜찮으면 클로드에게 \"사전 통과: <slug>\"라고 주세요.", ""]
    for x in rows:
        lines += [f"## {x['slug']}", "", f"**{x['q']}**"] + ([f"(읽을 까닭: {x['read_first']})"] if x.get("read_first") else []) + ["", x["answer"], ""]
        lines += [f"- ({BASIS_LABEL[d['basis']]}) {d['text']}" + (f" — {d['label']} {d['url']}" if d["basis"] == "공식" else "")
                  for d in x["details"]]
        lines.append("")
    print("\n".join(lines) if rows else "읽기 대기 0쪽")
    if write:
        if rows:
            WAIT_DOC.write_text("\n".join(lines), encoding="utf-8")
        elif WAIT_DOC.exists():
            WAIT_DOC.unlink()
    return 0


def cmd_show() -> int:
    its = items()
    print("상태별: " + " · ".join(f"{s} {sum(1 for x in its if x.get('status') == s)}" for s in STATUSES))
    for x in its:
        print(f"  [{x.get('status')}] {x['slug']} — {x['q']}" + (f" (보류: {x.get('hold_reason')})" if x.get("status") == "보류" else ""))
    return 0


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["add", "check", "next", "build", "approve", "hold", "wait", "show"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--n", type=int, default=DAILY_MAX)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--keep-dates", action="store_true")
    a = ap.parse_args()
    if a.cmd == "add":
        sys.exit(cmd_add(a.args[0]))
    if a.cmd == "check":
        ps = problems()
        for p in ps:
            print("오류:", p)
        print(f"질문 사전 검사: 오류 {len(ps)}건")
        sys.exit(1 if ps else 0)
    if a.cmd == "next":
        sys.exit(cmd_next(a.apply, a.n))
    if a.cmd == "build":
        from build_site import CONFIG, GU_DATA, REGIONS, load_json
        from sitemap_lib import write_sitemaps
        changed = render_all(load_json(REGIONS), load_json(CONFIG), load_json(GU_DATA, default=[]), keep_dates=a.keep_dates)
        write_sitemaps(ROOT, keep_dates=a.keep_dates)
        print(f"완료: 사전 쪽 {len(changed)}개 변경")
        return
    if a.cmd == "approve":
        sys.exit(cmd_set(a.args[0], "통과"))
    if a.cmd == "hold":
        sys.exit(cmd_set(a.args[0], "보류", " ".join(a.args[1:])))
    if a.cmd == "wait":
        sys.exit(cmd_wait(a.write))
    sys.exit(cmd_show())


if __name__ == "__main__":
    main()
