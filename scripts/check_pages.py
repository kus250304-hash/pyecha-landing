"""
렌더링된 pages/*.html 과 data/regions.json 을 검사한다. 자동 생성 루틴은 이 검사를 통과해야 PR을 올린다.

사용법
  python3 scripts/check_pages.py                  # 전체
  python3 scripts/check_pages.py --only a,b,c     # 지정 슬러그만 (경고도 오류로 취급하는 엄격 모드)

오류
  - 템플릿 자리({{...}}) 잔여, 필수 요소 누락(전화·문자 링크, 문제차 섹션, Jalnan, 전화번호 하이픈,
    하단 고정 바, 협력업체 고지, 서비스 가능 지역 문구, canonical, FAQ 구조화 데이터)
  - 결과를 약속하는 표현(보장/무조건/100%/1위/최저가)
  - title/description 중복, sitemap 누락
  - 지역 데이터: 빈 칸, 너무 짧은 문구, FAQ 4개 미만, code 없음, 다른 시도 이름 등장
경고 (--only 대상에서는 오류)
  - 다른 시도에만 있는 시군구/동 이름이 지역 문구에 등장
  - 해당 동·랜드마크 이름이 들어간 FAQ가 3개 미만
  - 다른 시도의 줄임 이름(부산, 경기 등)이 지역 문구에 등장
"""
import argparse
import csv
import html as html_lib
import json
import re
import sys
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote

import og_image  # og:image 주소 끝 ?v=VERSION 확인(2026-10-22)
from first_screen import EXIT_EVENT, EXIT_QUOTE, EXIT_REPAIR  # 전환 변경 #3 출구 두 줄(2026-11-19)

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
PAGES_DIR = ROOT / "pages"
REGIONS_PATH = ROOT / "data" / "regions.json"
CSV_PATH = ROOT / "data" / "legal_dong_list.csv"
SITE_CONFIG_PATH = ROOT / "data" / "site_config.json"
SITEMAP_PATH = ROOT / "sitemap.xml"

PROMISE_RE = re.compile(r"보장|무조건|100%|1위|최저가")
# 대표번호 1600-6011 은 문자 수신이 안 된다(2026-10-01). 문자 버튼은 site_config.json 의 sms_number(휴대폰)로만
NO_SMS_RE = re.compile(r'href="sms:1600-?6011')
PLACEHOLDER_RE = re.compile(r"\{\{\w+\}\}")
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)+$")
REQUIRED = [
    ('href="tel:', "전화 링크"),
    ('id="problem-cars"', "문제차 상담 섹션"),
    ("Jalnan", "Jalnan 글꼴"),
    ("function formatPhone", "전화번호 하이픈 스크립트"),
    ('class="bar"', "하단 고정 바"),
    ("전국 등록 폐차장과 함께 진행합니다", "등록 폐차장 고지"),  # 2026-10-28 "협력업체 네트워크" 고지에서 바꿈
    ("차 있는 자리로 갑니다", "서비스 지역·출장 문구"),  # 2026-10-28 "실제 출장 방문이 가능한 지역"에서 바꿈
    ('rel="canonical"', "canonical"),
    ('"FAQPage"', "FAQ 구조화 데이터"),
    # 2026-10-01: 상단 고정 메뉴 4개(같은 페이지 안 이동)와 그 목적지
    ('class="topnav"', "상단 고정 메뉴"),
    ('href="#process">진행 순서</a>', "메뉴 '진행 순서'"),
    ('id="process"', "진행 순서 칸"),
    ('id="cases"', "사례 칸"),
    ('id="channel"', "문의 칸"),
    # 2026-10-01: 메뉴의 '폐차 안내'(안내 페이지 첫 장)와 맨 아래 지역·안내 링크 목록, 수정 날짜
    ('<a href="../guide/', "메뉴 '폐차 안내'"),
    ('id="area-links"', "맨 아래 지역 링크 목록"),
    ('"dateModified": "', "수정 날짜(dateModified)"),
]
# 동·구 페이지 첫 화면·폼·진행 순서에 꼭 있어야 하는 문장(2026-10-01, docs/roadmap.md 1-3절). 템플릿에 고정 글자로 들어 있다
CORE_SENTENCES = [
    "폐차 전에 수출 시세와 비교해서 더 높은 쪽으로 안내합니다",
    "차량 확인하면 먼저 입금하고, 그 다음에 차를 가져갑니다",
    # 2026-11-19 전환 변경 #3: "왜 비교해 드리나" 칸 맨 위 출구 두 줄(누르면 문자 창). 문구는 first_screen.py 한 곳에서 고친다
    # (예전 2026-10-28 "다른 곳 견적 들고 오세요 — 폐차값·수출값 둘 다 보고 더 높은 쪽으로" 줄을 대신함)
    EXIT_REPAIR,
    EXIT_QUOTE,
    "차량번호와 연락처만 남기시면 바로 연락드립니다",
    "견인비 따로 없음",  # 2026-10-28(예전 "견인비 대부분 별도 청구 없음")
    "말소가 끝나면 말소증을 문자로 보내드립니다",  # 2026-10-28 진행 순서 ④
    "압류·저당·상속·대리인 서류도 상담 가능",
]
# 동·구 페이지에 쓰지 않는 단정 표현(2026-10-01부터 동 페이지도 "최고가" 금지)
PAGE_BAN_RE = re.compile(r"최고가|1등|최대(?!한)|실시간\s*접수|접수\s*\d+\s*건|당일\s*지급")


HERO_H1_RE = re.compile(r'<h1 class="display">[^<]+ 폐차, 차 번호만 주시면 <span class="nw">폐차·수출</span> 바로 비교해서 연락드립니다</h1>')
HERO_BAN_RE = re.compile(r"압류|저당|원부")


def hero_problems(h: str, need_meta: bool = True) -> list[str]:
    """첫 화면(2026-10-13, scripts/first_screen.py): 길 안내·날짜 → 한 문장 H1 → 전화 버튼 → 폼(2칸) → 문자 한 줄 순서,
    폼 칸은 차량번호·연락처 둘만, 압류·저당·원부 같은 말 없음."""
    out = []
    order = (['<div class="hero-meta">'] if need_meta else []) + [
        '<h1 class="display">', 'class="btn btn-call hero-call" href="tel:', '<form class="quote-form"', '<p class="hero-sms">']
    pos = [h.find(x) for x in order]
    if -1 in pos or pos != sorted(pos):
        out.append("첫 화면 순서가 '길 안내·날짜 → 한 문장 제목 → 전화 버튼 → 폼 → 문자 한 줄' 이 아님")
    if not HERO_H1_RE.search(h):
        out.append("첫 화면 제목이 '○○ 폐차, 차 번호만 주시면 폐차·수출 바로 비교해서 연락드립니다' 가 아님")
    form = re.search(r'<form class="quote-form".*?</form>', h, flags=re.DOTALL)
    fields = re.findall(r'<input (?![^>]*type="(?:hidden|checkbox)")[^>]*name="([^"]+)"', form.group(0)) if form else []
    if fields != ["plate", "phone"]:
        out.append(f"첫 화면 폼 칸이 차량번호·연락처 2개가 아님 (지금 {fields})")
    visible = re.sub(r"<[^>]+>", " ", re.sub(r'<input type="hidden"[^>]*>', "", h))
    m = HERO_BAN_RE.search(visible)
    if m:
        out.append(f"첫 화면에 '{m.group(0)}' 같은 어려운 말이 있음")
    if 'href="sms:' not in h:
        out.append("첫 화면에 문자 링크가 없음")
    return out


def core_problems(html: str) -> list[str]:
    """핵심 문장이 빠졌는지, 첫 화면(hero) 모양, 폼 바로 아래 "왜 비교해 드리나" 칸에 예전 첫 화면 글(핵심 문장·비교 안내)이 있는지."""
    out = [f"핵심 문장 '{s}' 없음" for s in CORE_SENTENCES if s not in html]
    hero = re.search(r'<header class="hero hero-v3">.*?</header>', html, flags=re.DOTALL)
    if not hero:
        return out + ["첫 화면(hero) 없음"]
    out += hero_problems(hero.group(0))
    # 안심 문장(2026-10-16): 전화 버튼 바로 아래 한 줄, FAQ 맨 위 "폐차장이 멀면 어떻게 하나요?", "지점이 있다"는 말 금지
    h = hero.group(0)
    call, visit = h.find('hero-call" href="tel:'), h.find('<p class="hero-visit">')
    if visit == -1 or not re.search(r'<p class="hero-visit">[^<]+ 어디든 기사가 직접 방문 — 입금 확인 후 차를 가져갑니다</p>', h):
        out.append("전화 버튼 아래 안심 한 줄('○○ 어디든 기사가 직접 방문 — 입금 확인 후 차를 가져갑니다')이 없음")
    elif not (call < visit < h.find('<form class="quote-form"')):
        out.append("안심 한 줄이 전화 버튼 바로 아래(폼 위)가 아님")
    first_q = re.search(r'<details><summary>(?:<h3 class="faq-q">)?([^<]*)(?:</h3>)?</summary>', html[hero.end():])
    if not first_q or first_q.group(1) != "폐차장이 멀면 어떻게 하나요?":
        out.append("FAQ 맨 위가 '폐차장이 멀면 어떻게 하나요?' 가 아님")
    if m := re.search(r"지점(이|을|에)?\s*(있|운영|둔|두고)", re.sub(r"<[^>]+>", " ", html)):
        out.append(f"'{m.group(0)}' — 지점이 있다는 표현은 쓰지 않음")
    why = re.search(r'<section id="why-compare".*?</section>', html, flags=re.DOTALL)
    if not why or why.start() < hero.end():
        out.append("폼 바로 아래 '왜 비교해 드리나' 칸이 없음")
    else:
        w = why.group(0)
        for needle in ('<ul class="core">', 'class="compare-note exit"', 'class="trust"', 'class="oneplus"'):
            if needle not in w:
                out.append(f"'왜 비교해 드리나' 칸에 {needle} 없음")
        nxt = html.find("<section", hero.end())
        if nxt != why.start():
            out.append("'왜 비교해 드리나' 칸이 첫 화면 바로 다음이 아님")
        # 전환 변경 #3(2026-11-19 설계, 2026-12-01 넣음): ✓ 핵심 두 줄 바로 아래(안내 줄 위)에 출구 두 줄, 문자 번호가 있으면
        # 둘 다 문자 링크 + 측정 표시(data-exit). ✓ 두 줄 앞에는 끼우지 않는다(네이버 설명글이 그 두 줄에서 나옴, first_screen.why_block_html)
        linked = 'href="sms:' in html
        pat = (rf'<p class="compare-note exit"><a href="sms:[^"]+" data-exit="{EXIT_EVENT}">([^<]+)</a></p>' if linked
               else r'<p class="compare-note exit">([^<]+)</p>')
        if re.findall(pat, w) != [EXIT_REPAIR, EXIT_QUOTE]:
            out.append("'왜 비교해 드리나' 칸에 출구 두 줄(수리 견적서 사진 · 다른 곳 견적 금액, 누르면 문자)이 없거나 순서가 다름")
        elif not (w.find("</h2>") < w.find('class="badge"') < w.find('<ul class="core">') < w.find('class="compare-note exit"') < w.find('class="hint"')):
            out.append("출구 두 줄이 '왜 비교해 드리나' 칸의 ✓ 핵심 두 줄 바로 아래(안내 줄 위)가 아님")
    return out


# 동 페이지 제목 틀 하나(2026-10-01, docs/roadmap.md 1-2절)
DONG_TITLE_RE = re.compile(r"<title>(.+?) 폐차장 · 폐차 \| 폐차 보상금 vs 수출 비교, 출장 견인 상담 · 1600-6011</title>")
UPDATED_LINE_RE = re.compile(r'<p class="updated">최종 업데이트: \d{4}년 \d{1,2}월 \d{1,2}일</p>')
SIDO_SHORT = {
    "서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
    "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종", "경기도": "경기",
    "강원특별자치도": "강원", "충청북도": "충북", "충청남도": "충남", "전북특별자치도": "전북",
    "전남광주통합특별시": "전남광주", "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주",
}  # 광주는 경기도 광주시와 겹쳐 제외
# 2026-07-01 에 없어진 시도 이름. 다른 지역 글에 나오면 여전히 잡되, regions.json 의 old_sido 로 적힌 그 지역만 예외
OLD_SIDOS = {"광주광역시", "전라남도"}


def base_name(dong: str) -> str:
    return re.sub(r"\d+가$", "", dong)


def region_text(r: dict) -> str:
    return " ".join([r.get("landmark_name", ""), r.get("landmark_desc", ""), r.get("service_intro", ""),
                     r.get("meta", "")] + [q + " " + a for q, a in r.get("faqs", [])])


# 단어 첫머리에서 시작하는 장소 이름만 잡는다 (지역으로/이면도로 같은 일반 단어 제외)
PLACE_RE = re.compile(
    r"(?<![가-힣])(?:[가-힣A-Za-z0-9]{2,4}?(?:역|공원|시장|대로|대교|사거리|오거리|백화점|대학교|대학|호수|거리|마을|지구|"
    r"캠퍼스|터미널|광장|성곽|해수욕장)|[가-힣]{2}(?:천|강|산|교|궁|항|로|길))"
)
SIDO_SHORT_TAIL = r"(?=[\s,·]|과|와|의|에|로|까지|에서|이|가|은|는|도)"  # 서울대공원·서울숲 같은 고유명사는 제외


def own_tokens(r: dict) -> set[str]:
    toks = {r["dong"], base_name(r["dong"])}
    toks.update(r["sigungu"].split())
    toks.update((r.get("old_sigungu") or "").split())  # 행정구역이 바뀐 지역의 옛 구 이름(예: 인천 중구)
    if r.get("old_dong"):  # 동 이름이 바뀐 지역의 옛 동 이름(예: 화성 오산동 → 여울동)
        toks.update({r["old_dong"], base_name(r["old_dong"])})
    # "한남대교와 유엔빌리지", "강남구청·가구거리" 처럼 묶인 랜드마크는 낱개로 나눠 센다
    for part in re.split(r"[\s·,/()]+", r.get("landmark_name", "")):
        part = re.sub(r"(와|과)$", "", part)
        if len(part) >= 2:
            toks.add(part)
    # 지역 설명에 나온 장소 이름(서리풀공원, 천호대로, 월정교 …)을 언급한 FAQ 도 지역 FAQ 로 친다
    for m in PLACE_RE.finditer(r.get("landmark_desc", "") + " " + r.get("service_intro", "")):
        toks.add(m.group(0))
    return {t for t in toks if t}


def load_name_index() -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """시군구 토큰/동 이름(3글자 이상) → 그 이름이 있는 시도 집합"""
    sigungu_sidos: dict[str, set[str]] = defaultdict(set)
    dong_sidos: dict[str, set[str]] = defaultdict(set)
    for row in csv.DictReader(CSV_PATH.open(encoding="utf-8-sig")):
        for tok in row["시군구"].split():
            if len(tok) >= 3:
                sigungu_sidos[tok].add(row["시도"])
        if len(row["읍면동"]) >= 3:
            dong_sidos[row["읍면동"]].add(row["시도"])
    return sigungu_sidos, dong_sidos


OLD_BASES = ("kus250304-hash.github.io", "/pyecha-landing/")
CONSENT_TEXT = "문의 시 <a href=\"../privacy.html\">개인정보처리방침</a>에 동의한 것으로 봅니다"
PRIVACY_REQUIRED = ["한눈에 보기", "개인정보 보호책임자", "Web3Forms", "해외로 보내는 정보", "일을 맡기는 곳", "보관 기간"]


def footer_problems(text: str, cfg: dict) -> list[str]:
    """맨 아래(footer)에 개인정보처리방침·블로그·유튜브 링크가 있는지 본다."""
    m = re.search(r"<footer>.*?</footer>", text, flags=re.DOTALL)
    if not m:
        return ["맨 아래(footer) 없음"]
    footer = m.group(0)
    needles = [(r'href="(?:\.\./)?privacy\.html"', "개인정보처리방침 링크")]
    needles += [(re.escape(f'href="{cfg[k]}"'), label) for k, label in (("blog_url", "블로그 링크"), ("youtube_url", "유튜브 링크")) if cfg.get(k)]
    return [f"맨 아래에 {label} 없음" for pat, label in needles if not re.search(pat, footer)]


def check_site_pages(cfg: dict) -> list[str]:
    """지역 페이지 밖의 페이지(첫 화면·접수 완료·방침·사례)의 footer 와 방침 내용을 본다."""
    problems = []
    for f in [ROOT / "index.html", ROOT / "thanks.html", ROOT / "privacy.html"] + sorted((ROOT / "cases").glob("*.html")):
        if not f.exists():
            problems.append(f"{f.relative_to(ROOT)}: 파일 없음")
            continue
        text = f.read_text(encoding="utf-8")
        if 'http-equiv="refresh"' in text:  # 합쳐진 사례의 옛 주소(자동 이동 페이지, data/case_merges.json 2026-12-02)
            continue
        problems += [f"{f.relative_to(ROOT)}: {p} (build_index.py 또는 템플릿 확인)" for p in footer_problems(text, cfg)]
    # 접수 화면 출구(2026-11-19 전환 변경 #3, 2026-12-15 문구 고침): "더 하실 말·사진 문자로 보내기" 버튼이 문자 번호(sms_number)로 가고 측정 표시가 있는지
    thanks = (ROOT / "thanks.html").read_text(encoding="utf-8") if (ROOT / "thanks.html").exists() else ""
    if cfg.get("sms_number") and not re.search(
            rf'<a class="btn btn-sms" href="sms:{re.escape(cfg["sms_number"])}\?&amp;body=[^"]+" data-exit="thanks_sms_click">', thanks):
        problems.append("thanks.html: 접수 화면 문자 버튼(문자 번호·data-exit=\"thanks_sms_click\")이 없음")
    privacy = (ROOT / "privacy.html").read_text(encoding="utf-8") if (ROOT / "privacy.html").exists() else ""
    for needle in PRIVACY_REQUIRED + [cfg["phone_display"]]:
        if needle not in privacy:
            problems.append(f"privacy.html: '{needle}' 항목 없음")
    return problems
def check_business_jsonld() -> list[str]:
    """동·구·시 페이지 구조화 데이터(2026-10-10): FAQPage 와 AutoWrecker 가 각각 하나, AutoWrecker 에
    name·telephone·areaServed·url·image 가 있고 address·priceRange 는 없음. url 은 그 페이지 canonical, image 는 og:image."""
    problems = []
    files = sorted((ROOT / "pages").glob("*.html")) + [  # 자동 이동 페이지(옛 영문 구 주소·si/세종)는 뺀다
        f for d in ("si", "gu") for f in sorted((ROOT / d).glob("*.html")) if 'http-equiv="refresh"' not in f.read_text(encoding="utf-8")]
    for f in files:
        text = f.read_text(encoding="utf-8")
        rel = f.relative_to(ROOT).as_posix()
        items = []
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, flags=re.DOTALL):
            data = json.loads(block)
            items += data if isinstance(data, list) else [data]
        types = [x.get("@type") for x in items]
        if types.count("FAQPage") != 1 or types.count("AutoWrecker") != 1:
            problems.append(f"{rel}: 구조화 데이터에 FAQPage·AutoWrecker 가 하나씩 있어야 함 (지금 {types})")
            continue
        biz = items[types.index("AutoWrecker")]
        missing = [k for k in ("name", "telephone", "areaServed", "url", "image") if not biz.get(k)]
        extra = [k for k in ("address", "priceRange") if k in biz]
        canon = re.search(r'<link rel="canonical" href="([^"]+)"', text)
        og = re.search(r'<meta property="og:image" content="([^"]+)"', text)
        if missing or extra:
            problems.append(f"{rel}: AutoWrecker 에 {missing} 없음 / 넣으면 안 되는 {extra} 있음")
        if canon and biz.get("url") != canon.group(1):
            problems.append(f"{rel}: AutoWrecker url 이 canonical 과 다름")
        if og and biz.get("image") != og.group(1):
            problems.append(f"{rel}: AutoWrecker image 가 og:image 와 다름")
    return problems


def check_faq_first_sentence() -> list[str]:
    """FAQ 답 첫 문장 규칙(2026-10-10, variants.FAQ_ANSWER_RULE): 네/아니요로 답할 질문은 "네, "·"아니요, " + 이유 한 줄로 시작.
    동(regions.json)·구(gu.json)·시(si.json) FAQ, 공통·통화 FAQ 풀, 안내 페이지 FAQ 를 모두 본다."""
    import variants as V
    from build_guide import ALL_GUIDES as GUIDES
    sources = [(f"지역 {r['slug']}", r.get("faqs") or []) for r in json.loads(REGIONS_PATH.read_text(encoding="utf-8"))]
    for name in ("gu", "si"):
        f = ROOT / "data" / f"{name}.json"
        if f.exists():
            sources += [(f"{name}.json {x.get('slug') or x.get('sido')}", x.get("faqs") or []) for x in json.loads(f.read_text(encoding="utf-8"))]
    sources += [(f"variants.DONG_FAQ[{i}]", list(zip(V.COMMON_FAQ_QUESTIONS, v))) for i, v in enumerate(V.DONG_FAQ)]
    sources += [("variants.CALL_FAQ", V.CALL_FAQ)] + [(f"안내 {g['file']}", g["faqs"]) for g in GUIDES]
    import qna  # 폐차 질문 사전(2026-12-15): 첫 문단 = 답
    sources += [(f"질문 사전 {x['slug']}", [(x["q"], x["answer"])]) for x in qna.items() if x.get("answer")]
    problems = []
    for where, faqs in sources:
        for q, a in faqs:
            p = V.faq_answer_problem(q, a)
            if p:
                problems.append(f"{where}: FAQ '{q}' — {p}")
    return problems


def check_phrase_test() -> list[str]:
    """손님이 치는 말 시험(2026-12-30, scripts/phrase_test.py): 묶음 파일이 있을 때만 본다.
    - 넣는 쪽(A·따로 넣는 곳·큰 시 묶음의 넣는 시)에는 그 질문이 FAQ 소제목과 FAQPage 구조화 데이터에 있고, 둘째 질문 자리다
    - 그대로 두는 쪽(B·큰 시 묶음의 그대로 두는 시)에는 그 질문이 없다(묶음이 섞이면 견줄 수 없다)
    - 답 5벌이 FAQ 답 첫 문장 규칙·본문 금지 표현을 지킨다"""
    import html as html_lib
    import phrase_test
    from build_site import gu_file
    d = phrase_test.load()
    if not d:
        return []
    problems = []
    for i, ans in enumerate(phrase_test.ANSWERS + phrase_test.ANSWERS2, 1):
        text = ans.format(short="강릉", full="강릉시")
        if m := (BODY_BAN_RE.search(text) or TOW_BAN_RE.search(text)):
            problems.append(f"phrase_test 답 {i}번: 금지 표현 '{m.group(0)}'")
        if "상담 후 확인" in text:
            problems.append(f"phrase_test 답 {i}번: '상담 후 확인'은 쓰지 않음(페이지당 2번 제한)")
    gu = {g["slug"]: g for g in json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))}
    on, off = phrase_test.treated(d), phrase_test.untreated(d)
    if on & off:
        problems.append("data/phrase_test.json: 같은 쪽이 넣는 묶음과 그대로 두는 묶음에 함께 있음")
    for slug in sorted(on) + sorted(off):
        g = gu.get(slug)
        if not g:
            problems.append(f"data/phrase_test.json: gu.json 에 없는 쪽 {slug}")
            continue
        f = ROOT / "gu" / gu_file(g["sido"], g["sigungu"])
        if not f.exists():
            continue
        page = f.read_text(encoding="utf-8")
        heads = [html_lib.unescape(h) for h in re.findall(r'<summary><h3 class="faq-q">([^<]*)</h3></summary>', page)]
        for n, q in enumerate(phrase_test.questions(slug), 1):
            if slug in on:
                if q not in heads:
                    problems.append(f"gu/{f.name}: 시험 질문 '{q}' 이 FAQ 에 없음")
                elif heads.index(q) != n:
                    problems.append(f"gu/{f.name}: 시험 질문 '{q}' 이 FAQ {n + 1}번째 자리가 아님")
                if f'"name": "{q}"' not in page:
                    problems.append(f"gu/{f.name}: 시험 질문 '{q}' 이 FAQPage 구조화 데이터에 없음")
            elif q in heads:
                problems.append(f"gu/{f.name}: 그대로 두는 쪽인데 시험 질문 '{q}' 이 들어 있음")
    return problems


def check_region_news_and_faq_shape() -> list[str]:
    """관청 소식(2026-12-11, scripts/region_news.py)과 구·시 FAQ 모양.
    - 장부(data/region_news.json) 검사: 공식 사이트(.go.kr)·2025년 뒤 날짜·차량번호·전화·금액 없음
    - 소식이 있는 구·시 페이지에 "관청 소식" 칸이 있고, 칸 안 링크가 모두 .go.kr, 칸 글에 차량번호·금액 꼴이 없음
    - 구·시 페이지 FAQ 질문은 모두 소제목(<summary><h3 class="faq-q">)"""
    import region_news
    from build_site import gu_file
    from build_si import si_rel
    problems = [f"관청 소식 장부: {x}" for x in region_news.problems()]
    gu = json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))
    si = json.loads((ROOT / "data" / "si.json").read_text(encoding="utf-8"))
    import early_scrap
    pages = [(g["slug"], ROOT / "gu" / gu_file(g["sido"], g["sigungu"]), early_scrap.notice_for(g["sido"], g["sigungu"])) for g in gu]
    pages += [("si:" + x["sido"], ROOT / si_rel(x["sido"]), early_scrap.notice_for(x["sido"])) for x in si]
    for key, f, es in pages:
        if not f.exists():
            continue
        html = f.read_text(encoding="utf-8")
        tag = f.relative_to(ROOT).as_posix()
        faq = re.search(r'<section id="faq".*?</section>', html, re.S)
        if faq:
            plain = re.findall(r"<details><summary>(?!<h3 class=\"faq-q\">)", faq.group(0))
            if plain:
                problems.append(f"{tag}: FAQ 질문 {len(plain)}개가 소제목(h3) 모양이 아님 (build_site.py 실행 필요)")
        want = region_news.shown_items(key, {x.get("url") for x in (es or {}).get("sources", [])})  # 조기폐차 칸에 나온 공고는 뺌
        sec = re.search(r'<h3 class="news-title">.*?</ul>', html, re.S)
        if want and not sec:
            problems.append(f"{tag}: 관청 소식 칸이 없음 (build_site.py 실행 필요)")
        if sec:
            for u in re.findall(r'href="([^"]+)"', sec.group(0)):
                if not region_news.official(html_lib.unescape(u)):
                    problems.append(f"{tag}: 관청 소식 링크가 공식 사이트가 아님 {u[:60]}")
            text = re.sub(r"<[^>]+>", " ", sec.group(0))
            if region_news.PLATE_RE.search(text) or region_news.MONEY_RE.search(text) or region_news.PHONE_RE.search(text):
                problems.append(f"{tag}: 관청 소식 칸에 차량번호·전화·금액 꼴")
        # 2026-12-11 덧붙임: 거리를 드러내는 말·"사례는 아직 없어" 문장 금지, "최근 받은 문의" 줄에 날짜·번호 없음,
        # 그 구 사례가 0건이면 공공 정보(관청 소식)·FAQ 가 사례 칸보다 앞
        body = html.split("<body", 1)[-1]
        if re.search(r"가까운 지역 사례|사례는 아직 없어", body):
            problems.append(f"{tag}: '가까운 지역 사례'·'사례는 아직 없어' 문구가 남음")
        for ask in re.findall(r'<p class="note recent-asks"[^>]*>(.*?)</p>', html, re.S):
            if re.search(r"\d{4}[-./]\d{1,2}|\d{1,2}월|\d{1,2}일|\d{2,3}\s?[가-힣]\s?\d{4}|\d{2,4}-\d{3,4}-\d{4}", ask) \
                    or region_news.MONEY_RE.search(ask):
                problems.append(f"{tag}: '최근 받은 문의' 줄에 날짜·번호·금액 꼴")
        if not key.startswith("si:") and '<a class="case" href=' not in html and "<!--NEWS_FIRST-->" not in html:
            i_info, i_faq, i_cases = html.find('id="public-info"'), html.find('id="faq"'), html.find('id="cases"')
            if min(i_info, i_faq, i_cases) >= 0 and not (i_info < i_faq < i_cases):
                problems.append(f"{tag}: 사례 0건 페이지인데 칸 순서가 공공 정보·FAQ → 사례가 아님 (build_site.py 실행 필요)")
        if "<!--NEWS_FIRST-->" in html:
            problems.append(f"{tag}: 칸 순서 표시(<!--NEWS_FIRST-->)가 남음")
    return problems


def check_analytics(cfg: dict) -> list[str]:
    """방문 측정 태그(2026-10-10, scripts/analytics.py): 모든 페이지 <head> 에 GA4 태그가 정확히 하나,
    naver_analytics_id 가 비어 있으면 네이버 애널리틱스 태그 없음. 자동 이동 페이지(옛 영문 주소)는 뺀다.
    개인정보처리방침에 Google 애널리틱스 안내가 있어야 한다.
    ahrefs_site_verification 이 있으면 모든 페이지 <head> 에 Ahrefs 소유 확인 태그가 정확히 하나(2026-10-20)."""
    ga, naver = (cfg.get("ga4_id") or "").strip(), (cfg.get("naver_analytics_id") or "").strip()
    ahrefs = (cfg.get("ahrefs_site_verification") or "").strip()
    files = [ROOT / "index.html", ROOT / "thanks.html", ROOT / "privacy.html"]
    for d in ("pages", "gu", "si", "guide", "cases", "qna"):
        files += sorted((ROOT / d).glob("*.html"))
    problems = []
    for f in files:
        text = f.read_text(encoding="utf-8")
        if 'http-equiv="refresh"' in text:
            continue
        head = text.split("</head>", 1)[0]
        rel = f.relative_to(ROOT).as_posix()
        if ga and head.count(f"gtag('config',\"{ga}\")") != 1:
            problems.append(f"{rel}: <head> 에 GA4 태그({ga})가 정확히 1개 있어야 함 (빌드 다시 실행)")
        if ahrefs and (head.count(f'<meta name="ahrefs-site-verification" content="{ahrefs}">') != 1
                       or text.count("ahrefs-site-verification") != 1):
            problems.append(f"{rel}: <head> 에 Ahrefs 소유 확인 태그가 정확히 1개 있어야 함 (빌드 다시 실행)")
        if not naver and "wcslog.js" in text:
            problems.append(f"{rel}: naver_analytics_id 가 비었는데 네이버 애널리틱스 태그가 있음")
        if naver:
            tail = text.rsplit("</body>", 1)[0].rstrip()
            if text.count("wcslog.js") != 1 or text.count(f'wcs_add["wa"]="{naver}"') != 1 or not tail.endswith("<!-- naver-analytics:end -->"):
                problems.append(f"{rel}: </body> 바로 앞에 네이버 애널리틱스 태그({naver})가 정확히 1개 있어야 함")
    if ga and "Google 애널리틱스" not in (ROOT / "privacy.html").read_text(encoding="utf-8"):
        problems.append("privacy.html: Google 애널리틱스 사용 안내 없음")
    return problems


def check_breadcrumbs(base: str) -> list[str]:
    """탐색경로 구조화 데이터(BreadcrumbList, 2026-10-20 구글 "'item' 입력란 누락" 오류): 모든 칸에 item(주소)이 있고,
    position 이 1부터 차례대로이며, 주소가 실제 페이지(자동 이동 페이지 아님)이고, 마지막 칸은 그 페이지 canonical."""
    files = [ROOT / "index.html"]
    for d in ("si", "gu", "pages", "guide", "cases", "qna"):
        files += sorted((ROOT / d).glob("*.html"))
    problems = []
    for f in files:
        text = f.read_text(encoding="utf-8")
        if 'http-equiv="refresh"' in text:
            continue
        rel = f.relative_to(ROOT).as_posix()
        canon = re.search(r'<link rel="canonical" href="([^"]+)"', text)
        for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
            try:
                data = json.loads(blk)
            except ValueError:
                problems.append(f"{rel}: 구조화 데이터 JSON 을 읽을 수 없음")
                continue
            for obj in data if isinstance(data, list) else [data]:
                if not isinstance(obj, dict) or obj.get("@type") != "BreadcrumbList":
                    continue
                items = obj.get("itemListElement") or []
                if not items:
                    problems.append(f"{rel}: 탐색경로(BreadcrumbList)에 칸이 없음")
                for i, it in enumerate(items, 1):
                    url = it.get("item")
                    if it.get("position") != i:
                        problems.append(f"{rel}: 탐색경로 {i}번째 칸 position 이 {it.get('position')} (1부터 차례대로여야 함)")
                    if not isinstance(url, str) or not url:
                        problems.append(f"{rel}: 탐색경로 {i}번째 칸({it.get('name')})에 item(주소)이 없음")
                        continue
                    target = ROOT / (unquote(url[len(base) + 1:]) or "index.html") if url.startswith(base + "/") else None
                    if target is not None and target.is_dir():  # 폴더 주소(/qna/, 2026-12-15)는 그 폴더의 index.html
                        target = target / "index.html"
                    if target is None or not target.is_file() or 'http-equiv="refresh"' in target.read_text(encoding="utf-8"):
                        problems.append(f"{rel}: 탐색경로 {i}번째 칸 주소 {unquote(url)} 가 실제 페이지가 아님")
                if items and canon and items[-1].get("item") != canon.group(1):
                    problems.append(f"{rel}: 탐색경로 마지막 칸 주소가 이 페이지 canonical 과 다름")
    return problems


LINK_RE = re.compile(r'\b(?:href|src)="([^"#]*)(?:#[^"]*)?"')


def check_links(base: str) -> list[str]:
    """사이트 안 링크가 깨졌는지와 옛 주소가 남았는지 본다. 외부 사이트 링크는 확인하지 않는다."""
    problems = []
    files = ([p for p in ROOT.glob("*.html")] + list(PAGES_DIR.glob("*.html")) + list((ROOT / "cases").glob("*.html"))
             + list((ROOT / "gu").glob("*.html")) + list((ROOT / "guide").glob("*.html")) + list((ROOT / "si").glob("*.html"))
             + list((ROOT / "qna").glob("*.html")))
    for extra in ["robots.txt"] + sorted(p.name for p in ROOT.glob("sitemap*.xml")):
        if (ROOT / extra).exists():
            files.append(ROOT / extra)
    for f in files:
        text = f.read_text(encoding="utf-8")
        rel = f.relative_to(ROOT)
        for old in OLD_BASES:
            if old in text:
                problems.append(f"{rel}: 옛 주소 '{old}' 가 남아 있음")
        if f.suffix != ".html":
            continue
        for url in set(LINK_RE.findall(text)):
            if not url or url.startswith(("tel:", "sms:", "mailto:", "javascript:", "data:")):
                continue
            url = unquote(url)  # 한글 파일 이름(구·안내 페이지)은 %인코딩으로 적힐 수 있다
            if url.startswith(base + "/") or url == base:
                target = ROOT / url[len(base):].lstrip("/")
            elif re.match(r"^[a-z]+://", url):
                continue  # 외부 사이트(Web3Forms, 블로그, 유튜브, 글꼴)
            elif url.startswith("/"):
                target = ROOT / url.lstrip("/")
            else:
                target = (f.parent / url.split("?")[0])
            if target.is_dir():
                target = target / "index.html"
            if not target.resolve().exists():
                problems.append(f"{rel}: 깨진 링크 {url}")
    return problems


GU_REQUIRED = [
    ('href="tel:', "전화 링크"),
    ('class="bar"', "하단 고정 바"),
    ("전국 등록 폐차장과 함께 진행합니다", "등록 폐차장 고지"),
    ("차 있는 자리로 갑니다", "서비스 지역·출장 문구"),
    ('rel="canonical"', "canonical"),
    ('"FAQPage"', "FAQ 구조화 데이터"),
    ('class="crumbs"', "길 안내 줄"),
    ('id="public-info"', "공공 정보 표"),
    # 2026-10-01: 상단 고정 메뉴 4개와 그 목적지
    ('class="topnav"', "상단 고정 메뉴"),
    ('href="#process">진행 순서</a>', "메뉴 '진행 순서'"),
    ('href="#faq">자주 묻는 질문</a>', "메뉴 '자주 묻는 질문'"),
    ('href="#cases">폐차 사례</a>', "메뉴 '폐차 사례'"),
    ('href="#consult">문의하기</a>', "메뉴 '문의하기'"),
    ('id="process"', "진행 순서 칸"),
    ('id="cases"', "폐차 사례 칸"),
    ('id="consult"', "문의 칸"),
    ('<a href="../guide/', "메뉴 '폐차 안내'"),
    ('id="area-links"', "맨 아래 지역 링크 목록"),
    ('"dateModified": "', "수정 날짜(dateModified)"),
]
AMOUNT_RE = re.compile(r"\d[\d,.]*\s*(원|만원|만 원|천원|억)|₩|견적가|매입가")
# 구 페이지 제목은 고정 틀 하나(2026-10-01, docs/roadmap.md 1절)
GU_TITLE_RE = re.compile(r"<title>(.+?) 폐차장 · 폐차 \| 출장 견인 · 말소증 문자 · 수출 비교 \| 전화 1600-6011</title>")  # 2026-10-18 틀 바꿈
GU_UPDATED_RE = re.compile(r'<p class="updated">최종 업데이트: \d{4}년 \d{1,2}월 \d{1,2}일</p>')
# 단정 표현·가짜 숫자 (구 페이지 전체)
GU_BAN_RE = re.compile(r"최고가|1등|최대(?!한)|실시간\s*접수|접수\s*\d+\s*건")


def check_gu_pages(cfg: dict, sitemap: str, all_sidos: set[str]) -> list[str]:
    """구 페이지(gu/): gu.json 과 파일이 맞는지, 필수 문구·footer·금액·결과 약속 표현·다른 시도 이름·sitemap.
    파일 이름은 한글(gu/종로구-폐차장.html, build_site.gu_file). 예전 영문 주소(gu/<slug>.html)는 새 주소로 넘기는 자동 이동 페이지만 허용."""
    from build_site import gu_file
    problems = []
    gu_path = ROOT / "data" / "gu.json"
    gu_data = json.loads(gu_path.read_text(encoding="utf-8")) if gu_path.exists() else []
    want = {g["slug"]: g for g in gu_data}
    files = {slug: gu_file(g["sido"], g["sigungu"]) for slug, g in want.items()}
    have = {p.name for p in (ROOT / "gu").glob("*.html")} if (ROOT / "gu").exists() else set()
    base = cfg["site_base_url"].rstrip("/")
    for name in sorted(have - set(files.values())):
        slug = name[:-5]
        if slug in want:  # 예전 영문 주소: 자동 이동 페이지여야 한다
            text = (ROOT / "gu" / name).read_text(encoding="utf-8")
            new = quote(files[slug])
            if f'http-equiv="refresh" content="0; url={new}"' not in text or f'rel="canonical" href="{base}/gu/{new}"' not in text:
                problems.append(f"gu/{name}: 새 주소 gu/{files[slug]} 로 넘기는 자동 이동 페이지가 아님")
            if f"/gu/{name}<" in sitemap:
                problems.append(f"gu/{name}: 자동 이동 페이지가 sitemap.xml 에 남아 있음")
        else:
            problems.append(f"gu/{name}: data/gu.json 에 없는 구 페이지")
    # 깊은 구 틀(2026-11-18, scripts/deep_gu.py): 읍·면·동 한 줄·지역 질문의 사실 확인 기록과, 페이지에 그려졌는지
    from build_gu import area_note_problems, local_faq_problems, local_faqs
    from build_site import gu_groups
    dong_groups = gu_groups(json.loads(REGIONS_PATH.read_text(encoding="utf-8")))
    for slug, g in want.items():
        tag = f"구 {slug}"
        f = ROOT / "gu" / files[slug]
        if not f.exists():
            problems.append(f"{tag}: gu/{files[slug]} 없음 (build_site.py 실행 필요)")
            continue
        html = f.read_text(encoding="utf-8")
        problems += [f"{tag}: {x}" for x in area_note_problems(g, dong_groups.get(slug, [])) + local_faq_problems(g)]
        for n in g.get("area_notes") or []:
            if (f'{html_lib.escape(str(n.get("dong", "")))} 폐차</b>' not in html
                    or html_lib.escape(str(n.get("line", ""))) not in html):
                problems.append(f"{tag}: 읍·면·동 한 줄 '{n.get('dong')}' 이 페이지에 없음 (build_site.py 실행 필요)")
        for q, _ in local_faqs(g):
            if (f"<summary>{html_lib.escape(q)}</summary>" not in html
                    and f'<summary><h3 class="faq-q">{html_lib.escape(q)}</h3></summary>' not in html):
                problems.append(f"{tag}: 지역에서 받은 질문 '{q[:20]}' 이 페이지에 없음 (build_site.py 실행 필요)")
        if PLACEHOLDER_RE.search(html):
            problems.append(f"{tag}: 템플릿 자리 잔여 {PLACEHOLDER_RE.findall(html)[:3]}")
        for needle, label in GU_REQUIRED:
            if needle not in html:
                problems.append(f"{tag}: {label} 없음")
        problems += [f"{tag}: {x}" for x in footer_problems(html, cfg)]
        body = re.sub(r"<style>.*?</style>|<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        for m in PROMISE_RE.finditer(body):
            problems.append(f"{tag}: 결과 약속 표현 '{m.group(0)}'")
        for m in GU_BAN_RE.finditer(body):
            problems.append(f"{tag}: 단정 표현·가짜 숫자 '{m.group(0)}'")
        problems += [f"{tag}: {x}" for x in core_problems(html)]
        base_url = cfg["site_base_url"].rstrip("/")
        for i, form in enumerate(re.findall(r"<form\b[^>]*>.*?</form>", html, flags=re.DOTALL), 1):
            if CONSENT_TEXT not in form:
                problems.append(f"{tag}: 견적 폼 {i}번 버튼 아래에 개인정보처리방침 동의 안내 없음")
            if cfg.get("web3forms_access_key"):
                missing = [label for needle, label in (
                    ('action="https://api.web3forms.com/submit"', "Web3Forms 주소"), ('method="POST"', "POST"),
                    (f'name="access_key" value="{cfg["web3forms_access_key"]}"', "access_key"),
                    ('name="subject" value="[견적문의] ', "메일 제목"), (f'name="redirect" value="{base_url}/thanks.html"', "thanks.html 이동"),
                    ('name="Page"', "Page 칸"), ('name="PageTitle"', "PageTitle 칸"), ('name="Source"', "Source 칸"), ('name="Referrer"', "Referrer 칸"),
                ) if needle not in form]
                if missing:
                    problems.append(f"{tag}: 견적 폼 {i}번에 {', '.join(missing)} 없음 (문의가 전송되지 않음)")
        if "function formatPhone" not in html:
            problems.append(f"{tag}: 전화번호 하이픈·폼 전송 스크립트 없음")
        if NO_SMS_RE.search(html):
            problems.append(f"{tag}: 문자 버튼이 대표번호(1600-6011)로 감 — 문자 수신이 안 되는 번호")
        if not GU_TITLE_RE.search(html):
            problems.append(f"{tag}: 제목이 고정 틀 '○○ 폐차장 · 폐차 | 출장 견인 · 말소증 문자 · 수출 비교 | 전화 1600-6011' 과 다름")
        if not GU_UPDATED_RE.search(html):
            problems.append(f"{tag}: '최종 업데이트: YYYY년 M월 D일' 줄 없음")
        for m in AMOUNT_RE.finditer(body):
            problems.append(f"{tag}: 금액 표현 '{m.group(0)}' → …{body[max(0, m.start()-15):m.end()+15]}…")
        # 이름이 바뀐 구의 옛 이름 한 줄(2026-12-30, build_gu.renamed_gu_line): 그 줄이 있어야 할 쪽에만 꼭 한 번 있고,
        # 옛 시·도 이름("광주광역시")은 그 줄에서 한 번만 나온다. 다른 쪽에 옛 시·도 이름이 나오면 지금처럼 오류.
        from build_gu import gu_old_sidos, renamed_gu_line
        old_line = renamed_gu_line(g["sido"], g["sigungu"])
        n_line = html.count('<p class="renamed-gu">')
        if old_line and (n_line != 1 or body.count(html_lib.escape(old_line)) != 1):
            problems.append(f"{tag}: 이름이 바뀐 구의 옛 이름 한 줄이 소개 칸에 꼭 한 번 있어야 함")
        if not old_line and n_line:
            problems.append(f"{tag}: 이름이 바뀐 구가 아닌데 옛 이름 줄(renamed-gu)이 있음")
        allowed_old = gu_old_sidos(g["sido"], g["sigungu"])
        for sido in all_sidos - {g["sido"]}:
            if sido in allowed_old:
                if body.count(sido) != 1:
                    problems.append(f"{tag}: 옛 시도 이름 '{sido}' 는 옛 이름 한 줄에서 한 번만 ({body.count(sido)}번 나옴)")
                continue
            if sido in body:
                problems.append(f"{tag}: 다른 시도 이름 '{sido}' 가 있음")
        from build_gu import min_dong_pages  # 수도권·광역시 자치구 3개, 그 밖의 지방 시·군 0개(2026-10-15)
        need = min_dong_pages(g["sido"], g["sigungu"])
        if html.count('href="../pages/') < need:
            problems.append(f"{tag}: 동 페이지 링크가 {need}개 미만")
        if 'href="../pages/' not in html.split('id="dongs"', 1)[-1].split("</section>", 1)[0] and "동별 안내 준비 중" not in html:
            problems.append(f"{tag}: 동 페이지가 없는데 '동별 안내 준비 중' 줄이 없음")
        if f"/gu/{quote(files[slug])}<" not in sitemap:
            problems.append(f"{tag}: sitemap.xml 에 없음")
    return problems


SI_REQUIRED = [r for r in GU_REQUIRED if r[0] != 'class="crumbs"'] + [
    ('class="crumbs"', "길 안내 줄"),
    ('id="gu"', "시·군·구 목록 칸"),
    ('href="#gu">지역별 상담</a>', "메뉴 '지역별 상담'"),
]
SI_TITLE_RE = re.compile(r"<title>(.+?) 폐차장 · 폐차 \| 시·군·구별 출장 폐차 · 수출 비교 · 조기폐차 안내 \| 전화 1600-6011</title>")


def check_si_pages(cfg: dict, sitemap: str, all_sidos: set[str]) -> list[str]:
    """시·도 페이지(si/, 2026-10-02): si.json 과 파일이 맞는지, 구 페이지 3개 이상·링크, 필수 문구, 금액·단정 표현,
    다른 시도 이름, sitemap, 소속 구 페이지와 첫 화면에서 이 페이지로 오는 링크."""
    from build_si import gu_of, load_si, min_gu, si_file
    problems = []
    si_data = load_si()
    gu_path = ROOT / "data" / "gu.json"
    gu_data = json.loads(gu_path.read_text(encoding="utf-8")) if gu_path.exists() else []
    want = {si_file(s["sido"]): s for s in si_data}
    have = {p.name for p in (ROOT / "si").glob("*.html")} if (ROOT / "si").exists() else set()
    from build_si import SI_REDIRECTS
    import build_city
    city_files = {build_city.city_file(c["city"]) for c in build_city.load()}   # 시 전체 쪽(2026-12-30) — check_city_pages 가 본다
    for name in sorted(have - set(want) - city_files):
        text = (ROOT / "si" / name).read_text(encoding="utf-8")
        if name in SI_REDIRECTS and 'http-equiv="refresh"' in text:
            continue  # 시·도 페이지 대신 둔 자동 이동 페이지(2026-10-20 세종 → gu/세종-폐차장.html)
        problems.append(f"si/{name}: data/si.json 에 없는 시·도 페이지")
    index_html = (ROOT / "index.html").read_text(encoding="utf-8") if (ROOT / "index.html").exists() else ""
    from build_site import gu_file
    for name, s in want.items():
        tag = f"시·도 {s['sido']}"
        f = ROOT / "si" / name
        if not f.exists():
            problems.append(f"{tag}: si/{name} 없음 (build_site.py 실행 필요)")
            continue
        html = f.read_text(encoding="utf-8")
        if PLACEHOLDER_RE.search(html):
            problems.append(f"{tag}: 템플릿 자리 잔여 {PLACEHOLDER_RE.findall(html)[:3]}")
        for needle, label in SI_REQUIRED:
            if needle not in html:
                problems.append(f"{tag}: {label} 없음")
        problems += [f"{tag}: {x}" for x in footer_problems(html, cfg)]
        body = re.sub(r"<style>.*?</style>|<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        for m in PROMISE_RE.finditer(body):
            problems.append(f"{tag}: 결과 약속 표현 '{m.group(0)}'")
        for m in GU_BAN_RE.finditer(body):
            problems.append(f"{tag}: 단정 표현·가짜 숫자 '{m.group(0)}'")
        for m in AMOUNT_RE.finditer(body):
            problems.append(f"{tag}: 금액 표현 '{m.group(0)}'")
        problems += [f"{tag}: {x}" for x in core_problems(html)]
        for i, form in enumerate(re.findall(r"<form[^>]*>.*?</form>", html, flags=re.DOTALL), 1):
            if CONSENT_TEXT not in form:
                problems.append(f"{tag}: 견적 폼 {i}번 버튼 아래에 개인정보처리방침 동의 안내 없음")
        if NO_SMS_RE.search(html):
            problems.append(f"{tag}: 문자 버튼이 대표번호(1600-6011)로 감")
        if not SI_TITLE_RE.search(html):
            problems.append(f"{tag}: 제목이 고정 틀 '○○ 폐차장 · 폐차 | 시·군·구별 출장 폐차 · 수출 비교 · 조기폐차 안내 | 전화 1600-6011' 과 다름")
        if not GU_UPDATED_RE.search(html):
            problems.append(f"{tag}: '최종 업데이트: YYYY년 M월 D일' 줄 없음")
        from build_si import SI_OLD_SIDOS  # 전남광주 페이지의 옛 이름 병기(2026-10-22)
        for sido in all_sidos - {s["sido"]} - SI_OLD_SIDOS.get(s["sido"], set()):
            if sido in body:
                problems.append(f"{tag}: 다른 시도 이름 '{sido}' 가 있음")
        gus = gu_of(s["sido"], gu_data)
        if len(gus) < min_gu(s["sido"]):
            problems.append(f"{tag}: 구 페이지 {len(gus)}개 ({min_gu(s['sido'])}개 이상일 때만 만든다, 제주·세종은 1개)")
        # 구 → 동 목록(2026-10-20): 그 시·도의 동 페이지 전부가 시·도 페이지에 링크돼 첫 화면 → 시·도 → 동이 2클릭
        for slug in sorted(r["slug"] for r in json.loads(REGIONS_PATH.read_text(encoding="utf-8"))
                           if r["sido"] == s["sido"] and (PAGES_DIR / f'{r["slug"]}.html').exists()):
            if f'href="../pages/{slug}.html"' not in html:
                problems.append(f"{tag}: 동 페이지 pages/{slug}.html 링크 없음(구 → 동 목록)")
        for g in gus:
            gf = gu_file(g["sido"], g["sigungu"])
            if f'href="../gu/{gf}"' not in html:
                problems.append(f"{tag}: 구 페이지 gu/{gf} 링크 없음")
            gtext = (ROOT / "gu" / gf).read_text(encoding="utf-8") if (ROOT / "gu" / gf).exists() else ""
            if f'href="../si/{name}"' not in gtext:
                problems.append(f"{tag}: 구 페이지 gu/{gf} 에 이 시·도 페이지 링크 없음")
        if f'href="si/{name}"' not in index_html:
            problems.append(f"{tag}: 첫 화면(index.html)에 이 시·도 페이지 링크 없음 (build_index.py 실행 필요)")
        if f"/si/{quote(name)}<" not in sitemap:
            problems.append(f"{tag}: sitemap.xml 에 없음")
    return problems



def check_city_pages(cfg: dict, sitemap: str, all_sidos: set[str]) -> list[str]:
    """시 전체 쪽(si/<시>-폐차장.html, 2026-12-30, scripts/build_city.py): data/city.json 과 파일이 맞는지, 그 시 구 쪽 2장 이상과
    구·동 링크, 필수 문구, 금액·단정 표현, 다른 시도 이름, sitemap, 그 시의 구 쪽·시·도 쪽에서 이 쪽으로 오는 링크.
    제목은 시·군·구 쪽과 같은 틀이다."""
    import build_city
    from build_si import si_file
    from build_site import gu_file
    problems = []
    gu_path = ROOT / "data" / "gu.json"
    gu_data = json.loads(gu_path.read_text(encoding="utf-8")) if gu_path.exists() else []
    regions = json.loads(REGIONS_PATH.read_text(encoding="utf-8"))
    seen = set()
    for c in build_city.load():
        sido, city = c["sido"], c["city"]
        name = build_city.city_file(city)
        tag = f"시 전체 {city}"
        if (sido, city) in seen:
            problems.append(f"{tag}: data/city.json 에 두 번 있음")
        seen.add((sido, city))
        if (ROOT / "gu" / name).exists():
            problems.append(f"{tag}: gu/{name} 가 이미 있는 곳(시 전체가 구 쪽 한 장)에는 만들지 않음")
        f = ROOT / "si" / name
        if not f.exists():
            problems.append(f"{tag}: si/{name} 없음 (build_site.py 실행 필요)")
            continue
        html = f.read_text(encoding="utf-8")
        if PLACEHOLDER_RE.search(html):
            problems.append(f"{tag}: 템플릿 자리 잔여 {PLACEHOLDER_RE.findall(html)[:3]}")
        for needle, label in SI_REQUIRED:
            if needle not in html:
                problems.append(f"{tag}: {label} 없음")
        problems += [f"{tag}: {x}" for x in footer_problems(html, cfg)]
        body = re.sub(r"<style>.*?</style>|<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        for m in PROMISE_RE.finditer(body):
            problems.append(f"{tag}: 결과 약속 표현 '{m.group(0)}'")
        for m in GU_BAN_RE.finditer(body):
            problems.append(f"{tag}: 단정 표현·가짜 숫자 '{m.group(0)}'")
        for m in AMOUNT_RE.finditer(body):
            problems.append(f"{tag}: 금액 표현 '{m.group(0)}'")
        problems += [f"{tag}: {x}" for x in core_problems(html)]
        for i, form in enumerate(re.findall(r"<form[^>]*>.*?</form>", html, flags=re.DOTALL), 1):
            if CONSENT_TEXT not in form:
                problems.append(f"{tag}: 견적 폼 {i}번 버튼 아래에 개인정보처리방침 동의 안내 없음")
        if NO_SMS_RE.search(html):
            problems.append(f"{tag}: 문자 버튼이 대표번호(1600-6011)로 감")
        m = GU_TITLE_RE.search(html)
        if not m or m.group(1) != city:
            problems.append(f"{tag}: 제목이 고정 틀 '{city} 폐차장 · 폐차 | 출장 견인 · 말소증 문자 · 수출 비교 | 전화 1600-6011' 과 다름")
        if not GU_UPDATED_RE.search(html):
            problems.append(f"{tag}: '최종 업데이트: YYYY년 M월 D일' 줄 없음")
        if html.count("<h1") != 1:
            problems.append(f"{tag}: H1 이 {html.count('<h1')}개 (1개여야 함)")
        for other in all_sidos - {sido}:
            if other in body:
                problems.append(f"{tag}: 다른 시도 이름 '{other}' 가 있음")
        gus = build_city.gus_of(sido, city, gu_data)
        if len(gus) < build_city.MIN_GU:
            problems.append(f"{tag}: 구 쪽 {len(gus)}장 ({build_city.MIN_GU}장 이상일 때만 만든다)")
        for slug in sorted(r["slug"] for r in regions if r["sido"] == sido and r["sigungu"].startswith(city + " ")
                           and (PAGES_DIR / f'{r["slug"]}.html').exists()):
            if f'href="../pages/{slug}.html"' not in html:
                problems.append(f"{tag}: 동 페이지 pages/{slug}.html 링크 없음(구 → 동 목록)")
        for g in gus:
            gf = gu_file(g["sido"], g["sigungu"])
            if f'href="../gu/{gf}"' not in html:
                problems.append(f"{tag}: 구 페이지 gu/{gf} 링크 없음")
            gtext = (ROOT / "gu" / gf).read_text(encoding="utf-8") if (ROOT / "gu" / gf).exists() else ""
            if f'href="../si/{name}"' not in gtext:
                problems.append(f"{tag}: 구 페이지 gu/{gf} 에 이 시 전체 쪽 링크 없음 (build_site.py 실행 필요)")
        sido_page = ROOT / "si" / si_file(sido)
        if sido_page.exists() and f'href="{name}"' not in sido_page.read_text(encoding="utf-8"):
            problems.append(f"{tag}: 시·도 쪽 si/{si_file(sido)} 에 이 시 전체 쪽 링크 없음 (build_site.py 실행 필요)")
        if f"/si/{quote(name)}<" not in sitemap:
            problems.append(f"{tag}: sitemap.xml 에 없음")
        import phrase_test
        short = city[:-1]
        for q in (phrase_test.QUESTION.format(short=short), phrase_test.QUESTION2.format(short=short)):
            if f'<summary><h3 class="faq-q">{html_lib.escape(q)}</h3></summary>' not in html or f'"name": "{q}"' not in html:
                problems.append(f"{tag}: 자주 묻는 질문 '{q}' 이 쪽과 구조화 데이터에 다 있어야 함")
    return problems


# 단정 표현·금액 (안내 페이지 전체)
GUIDE_BAN_RE = re.compile(r"보장|무조건|100%|1위|1등|최저가|최고가|최대(?!한)|실시간\s*접수")


def check_guide_pages(cfg: dict, sitemap: str) -> list[str]:
    """공통 안내 페이지(guide/, 2026-10-01): 5장이 다 있는지, 필수 요소·footer·금액·단정 표현·연락처·sitemap."""
    from build_guide import ALL_GUIDES as GUIDES
    problems = []
    names = {g["file"] for g in GUIDES}
    for p in sorted((ROOT / "guide").glob("*.html")) if (ROOT / "guide").exists() else []:
        if p.name not in names:
            problems.append(f"guide/{p.name}: build_guide.py 의 GUIDES 에 없는 안내 페이지")
    contact = f"전화 {cfg['phone_display']}" + (f" / 문자 {cfg['text_reply_display']}" if cfg.get("text_reply_display") else "")
    for g in GUIDES:
        tag = f"안내 {g['file']}"
        f = ROOT / "guide" / g["file"]
        if not f.exists():
            problems.append(f"{tag}: 파일 없음 (build_site.py 실행 필요)")
            continue
        html = f.read_text(encoding="utf-8")
        if PLACEHOLDER_RE.search(html):
            problems.append(f"{tag}: 템플릿 자리 잔여 {PLACEHOLDER_RE.findall(html)[:3]}")
        for needle, label in (('href="tel:', "전화 링크"), ('class="bar"', "하단 고정 바"), ("전국 등록 폐차장과 함께 진행합니다", "등록 폐차장 고지"),
                              ('rel="canonical"', "canonical"), ('"FAQPage"', "FAQ 구조화 데이터"), ('class="topnav"', "상단 고정 메뉴"),
                              ('id="area-links"', "맨 아래 지역 링크 목록"), ('"dateModified": "', "수정 날짜(dateModified)"),
                              (contact, f"연락처 줄 '{contact}'"), ("상담 후 확인", "'상담 후 확인' 문구")):
            # 본문 대표번호는 tel: 링크(2026-10-22)라 연락처 줄은 링크 태그를 벗기고 본다
            if needle not in (re.sub(r"<a [^>]*>|</a>", "", html) if needle == contact else html):
                problems.append(f"{tag}: {label} 없음")
        if not UPDATED_LINE_RE.search(html):
            problems.append(f"{tag}: '최종 업데이트: YYYY년 M월 D일' 줄 없음")
        if re.search(r'href="sms:1600-?6011', html):
            problems.append(f"{tag}: 문자 버튼이 대표번호(1600-6011)로 감 — 문자 수신이 안 되는 번호")
        problems += [f"{tag}: {x}" for x in footer_problems(html, cfg)]
        body = re.sub(r"<style>.*?</style>|<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        for m in GUIDE_BAN_RE.finditer(body):
            problems.append(f"{tag}: 단정 표현 '{m.group(0)}'")
        from build_guide import fine_amount  # 법령 과태료·범칙금 금액은 안내 페이지에서만 통과(2026-10-18)
        for m in AMOUNT_RE.finditer(body):
            if m.group(1) and fine_amount(body, m.start(), m.end()):
                continue
            problems.append(f"{tag}: 금액 표현 '{m.group(0)}' → …{body[max(0, m.start()-15):m.end()+15]}…")
        if f"/guide/{quote(g['file'])}<" not in sitemap:
            problems.append(f"{tag}: sitemap.xml 에 없음")
        problems += [f"{tag}: {x}" for x in howto_problems(g, html)]
        if "answer" in g:
            problems += [f"{tag}: {x}" for x in topic_problems(g, html, cfg)]
    return problems


def check_qna_pages(cfg: dict, sitemap: str) -> list[str]:
    """폐차 질문 사전(qna/, 2026-12-15, docs/qna-rules.md): 자료 검사(qna.problems) + 공개한 쪽·목록 쪽마다
    파일·첫 화면 순서·H1 = 질문·첫 문단 = 답·폼 2개(숨은 칸·동의 안내)·FAQPage(질문 1개, 목록 쪽은 없음)·BreadcrumbList·
    대표 이미지·고지 줄("등록 폐차장과 함께 진행합니다", 전국 없이)·바닥글·사이트맵·금지 낱말·금액.
    공개하지 않은 쪽의 파일이 남아 있거나, 공개한 쪽이 있는데 안내 글 맨 아래에 목록 링크가 없으면 오류."""
    import qna
    problems = [f"질문 사전 자료: {p}" for p in qna.problems()]
    pub = qna.published()
    by_file = {qna.page_file(x): x for x in pub}
    want = set(by_file) | ({qna.LIST_FILE} if pub else set())
    d = ROOT / "qna"
    have = {p.name for p in d.glob("*.html")} if d.exists() else set()
    problems += [f"qna/{n}: 공개하지 않은 사전 쪽 파일이 남아 있음 (python3 scripts/qna.py build)" for n in sorted(have - want)]
    problems += [f"qna/{n}: 파일 없음 (python3 scripts/qna.py build)" for n in sorted(want - have)]
    link = '<a href="../qna/index.html">폐차 질문 사전</a>'
    for g in sorted((ROOT / "guide").glob("*.html")):
        has = link in g.read_text(encoding="utf-8")
        if pub and not has:
            problems.append(f"guide/{g.name}: 맨 아래 '폐차 안내' 줄에 질문 사전 목록 링크가 없음 (build_site.py)")
        elif not pub and has:
            problems.append(f"guide/{g.name}: 공개한 사전 쪽이 없는데 질문 사전 링크가 있음 (build_site.py)")
    base = cfg["site_base_url"].rstrip("/")
    contact_bits = ('name="Page"', "Page 칸"), ('name="PageTitle"', "PageTitle 칸"), ('name="Source"', "Source 칸"), \
        ('name="Referrer"', "Referrer 칸"), (f'name="redirect" value="{base}/thanks.html"', "thanks.html 이동"), (CONSENT_TEXT, "개인정보처리방침 동의 안내")
    for name in sorted(want & have):
        tag = f"qna/{name}"
        html = (d / name).read_text(encoding="utf-8")
        it = by_file.get(name)
        if PLACEHOLDER_RE.search(html):
            problems.append(f"{tag}: 템플릿 자리 잔여 {PLACEHOLDER_RE.findall(html)[:3]}")
        for needle, label in (('href="tel:', "전화 링크"), ('class="bar"', "하단 고정 바"), ('rel="canonical"', "canonical"),
                              (f'<p class="fine-print">{html_lib.escape(qna.NOTICE)}</p>', "고지 줄(등록 폐차장과 함께 진행합니다)"),
                              ('"BreadcrumbList"', "탐색경로 구조화 데이터"), ('class="topnav"', "상단 메뉴"), ('id="area-links"', "맨 아래 지역 링크 목록"),
                              ('"dateModified": "', "수정 날짜(dateModified)"), ("function formatPhone", "견적 폼 전송 스크립트"), (link, "질문 사전 목록 링크")):
            if needle not in html:
                problems.append(f"{tag}: {label} 없음")
        if "전국 등록 폐차장" in html:
            problems.append(f"{tag}: 업체 소개에 '전국'이 붙음(사전 쪽은 '등록 폐차장과 함께 진행합니다')")
        if not UPDATED_LINE_RE.search(html):
            problems.append(f"{tag}: '최종 업데이트: YYYY년 M월 D일' 줄 없음")
        if NO_SMS_RE.search(html):
            problems.append(f"{tag}: 문자 버튼이 대표번호(1600-6011)로 감 — 문자 수신이 안 되는 번호")
        problems += [f"{tag}: {x}" for x in footer_problems(html, cfg)]
        canon = re.search(r'<link rel="canonical" href="([^"]+)"', html)
        want_canon = f"{base}/qna/" if it is None else f"{base}/qna/{quote(name)}"
        if not canon or canon.group(1) != want_canon:
            problems.append(f"{tag}: canonical 이 {want_canon} 가 아님")
        if f"<loc>{want_canon}</loc>" not in sitemap:
            problems.append(f"{tag}: 사이트맵에 없음")
        hero = re.search(r'<header class="hero hero-v3">.*?</header>', html, flags=re.DOTALL)
        if not hero:
            problems.append(f"{tag}: 첫 화면(hero-v3) 없음")
            continue
        h = hero.group(0)
        order = ['<div class="hero-meta">', '<h1 class="display">', '<p class="hero-lead">', 'class="btn btn-call hero-call" href="tel:',
                 '<form class="quote-form"', '<p class="hero-sms">']
        pos = [h.find(x) for x in order]
        if -1 in pos or pos != sorted(pos):
            problems.append(f"{tag}: 첫 화면 순서가 '길 안내·날짜 → 제목 → 한 문장 → 전화 버튼 → 폼 → 문자 한 줄' 이 아님")
        h1 = "폐차 질문 사전" if it is None else it["q"]
        from first_screen import nowrap
        if f'<h1 class="display">{nowrap(html_lib.escape(h1))}</h1>' not in h or html.count("<h1") != 1:
            problems.append(f"{tag}: 제목(H1)이 '{h1}' 하나가 아님")
        visible = re.sub(r"<[^>]+>", " ", re.sub(r'<input type="hidden"[^>]*>', "", h)).replace(h1, "")
        if m := HERO_BAN_RE.search(visible):
            problems.append(f"{tag}: 첫 화면에 '{m.group(0)}' 같은 어려운 말이 있음")
        forms = re.findall(r"<form\b[^>]*>.*?</form>", html, flags=re.DOTALL)
        if len(forms) != 2:
            problems.append(f"{tag}: 견적 폼이 {len(forms)}개 (첫 화면 + 하단, 2개여야 함)")
        for i, fm in enumerate(forms, 1):
            missing = [label for needle, label in contact_bits if needle not in fm]
            if missing:
                problems.append(f"{tag}: 견적 폼 {i}번에 {', '.join(missing)} 없음")
        if f'<meta property="og:image" content="{base}/og/{qna.OG_STEM}.png?v={og_image.VERSION}">' not in html:
            problems.append(f"{tag}: 대표 이미지(og:image) 태그 없음")
        if not (ROOT / "og" / f"{qna.OG_STEM}.png").exists():
            problems.append(f"{tag}: og/{qna.OG_STEM}.png 파일 없음")
        ld = []
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.DOTALL):
            data = json.loads(block)
            ld += data if isinstance(data, list) else [data]
        faqs = [x for x in ld if x.get("@type") == "FAQPage"]
        if [x.get("@type") for x in ld if x.get("@type") == "QAPage"]:
            problems.append(f"{tag}: QAPage 는 쓰지 않음")
        if it is None:
            if faqs:
                problems.append(f"{tag}: 목록 쪽에는 FAQPage 를 넣지 않음(같은 질문이 두 쪽에 표시됨)")
        else:
            qs = [e.get("name") for x in faqs for e in x.get("mainEntity", [])]
            if len(faqs) != 1 or qs != [it["q"]]:
                problems.append(f"{tag}: FAQPage 가 하나이고 질문이 이 쪽 질문 하나여야 함 (지금 {qs})")
            ans = re.search(r'<div class="local qna-answer">(.*?)</div>', html, re.S)
            plain = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", "", ans.group(1)))).strip() if ans else ""
            if plain != it["answer"]:
                problems.append(f"{tag}: 첫 문단이 자료의 답(answer)과 다름")
            if not ans or html.find('<div class="local qna-answer">') < hero.end():
                problems.append(f"{tag}: 첫 문단(답)이 첫 화면 바로 아래에 없음")
            sec = re.search(r'<section id="answer".*?</section>', html, re.S)
            text = html_lib.unescape(re.sub(r"<[^>]+>", " ", sec.group(0))) if sec else ""
            for m in qna.BAN_RE.finditer(text):
                problems.append(f"{tag}: 쓰지 않는 말 '{m.group(0)}' → …{text[max(0, m.start() - 15):m.end() + 15]}…")
        body = re.sub(r"<style>.*?</style>|<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        for m in GUIDE_BAN_RE.finditer(body):
            problems.append(f"{tag}: 단정 표현 '{m.group(0)}'")
        for m in AMOUNT_RE.finditer(body):
            problems.append(f"{tag}: 금액 표현 '{m.group(0)}' → …{body[max(0, m.start()-15):m.end()+15]}…")
    return problems


HOWTO_PAGES =("폐차-절차.html", "폐차-수출-비교.html")  # HowTo 구조화 데이터가 있어야 하는 안내 페이지(2026-10-22)


def howto_problems(g: dict, html: str) -> list[str]:
    """HowTo(2026-10-22): 단계 표(data-howto)가 있으면 HowTo 가 하나, 단계마다 name·text, 단계 수 = 표 줄 수."""
    tables = re.findall(r'<table class="guide-table" data-howto>.*?<tbody>(.*?)</tbody>', html, flags=re.DOTALL)
    howtos = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.DOTALL):
        data = json.loads(block)
        howtos += [x for x in (data if isinstance(data, list) else [data]) if x.get("@type") == "HowTo"]
    if g["file"] in HOWTO_PAGES and not tables:
        return ["단계 표(data-howto)와 HowTo 구조화 데이터가 없음"]
    if not tables and not howtos:
        return []
    if len(tables) != 1 or len(howtos) != 1:
        return [f"단계 표 {len(tables)}개·HowTo {len(howtos)}개(각 1개여야 함)"]
    steps, rows = howtos[0].get("step", []), tables[0].count("<tr>")
    out = []
    if not howtos[0].get("name") or any(not (s.get("name") and s.get("text")) for s in steps):
        out.append("HowTo 의 name 또는 단계 name·text 가 비어 있음")
    if len(steps) != rows:
        out.append(f"HowTo 단계 {len(steps)}개 ≠ 단계 표 {rows}줄")
    return out


def topic_problems(t: dict, html: str, cfg: dict) -> list[str]:
    """주제 페이지(2026-10-14, scripts/topics.py): 첫 화면이 동 페이지와 같은 순서(길 안내·날짜 → 제목 → 제목 아래 한 문장 →
    전화 버튼 → 폼 2칸 → 문자 한 줄)인지, 대표 이미지·하단 폼·폼 스크립트·숨은 칸이 있는지.
    원부·압류·저당 같은 말은 1~3번(압류·차령초과·저당) 페이지 첫 화면에만 쓸 수 있다."""
    out = []
    hero = re.search(r'<header class="hero hero-v3">.*?</header>', html, flags=re.DOTALL)
    if not hero:
        return ["첫 화면(hero-v3) 없음"]
    h = hero.group(0)
    order = ['<div class="hero-meta">', '<h1 class="display">', '<p class="hero-lead">', 'class="btn btn-call hero-call" href="tel:',
             '<form class="quote-form"', '<p class="hero-sms">']
    pos = [h.find(x) for x in order]
    if -1 in pos or pos != sorted(pos):
        out.append("첫 화면 순서가 '길 안내·날짜 → 제목 → 한 문장 → 전화 버튼 → 폼 → 문자 한 줄' 이 아님")
    from first_screen import nowrap  # 빌더가 "폐차·수출"을 한 덩어리로 묶으므로 같은 모양으로 비교(2026-10-18)
    if f'<h1 class="display">{nowrap(html_lib.escape(t["h1"]))}</h1>' not in h:
        out.append(f"제목(H1)이 '{t['h1']}' 가 아님")
    form = re.search(r'<form class="quote-form".*?</form>', h, flags=re.DOTALL)
    fields = re.findall(r'<input (?![^>]*type="(?:hidden|checkbox)")[^>]*name="([^"]+)"', form.group(0)) if form else []
    if fields != ["plate", "phone"]:
        out.append(f"첫 화면 폼 칸이 차량번호·연락처 2개가 아님 (지금 {fields})")
    if "원부" not in t["lead"]:
        visible = re.sub(r"<[^>]+>", " ", re.sub(r'<input type="hidden"[^>]*>', "", h))
        m = HERO_BAN_RE.search(visible.replace(t["h1"], ""))
        if m:
            out.append(f"첫 화면에 '{m.group(0)}' 같은 어려운 말이 있음")
    forms = re.findall(r"<form\b[^>]*>.*?</form>", html, flags=re.DOTALL)
    if len(forms) != 2:
        out.append(f"견적 폼이 {len(forms)}개 (첫 화면 + 하단, 2개여야 함)")
    base = cfg["site_base_url"].rstrip("/")
    for i, f in enumerate(forms, 1):
        missing = [label for needle, label in (
            ('name="Page"', "Page 칸"), ('name="PageTitle"', "PageTitle 칸"), ('name="Source"', "Source 칸"), ('name="Referrer"', "Referrer 칸"),
            (f'name="redirect" value="{base}/thanks.html"', "thanks.html 이동"), (CONSENT_TEXT, "개인정보처리방침 동의 안내"),
        ) if needle not in f]
        if missing:
            out.append(f"견적 폼 {i}번에 {', '.join(missing)} 없음")
    if "function formatPhone" not in html:
        out.append("견적 폼 전송 스크립트 없음")
    if f'<meta property="og:image" content="{base}/og/{quote(t["file"][:-5])}.png?v={og_image.VERSION}">' not in html:
        out.append("대표 이미지(og:image) 태그 없음")
    if not (ROOT / "og" / f"{t['file'][:-5]}.png").exists():
        out.append(f"og/{t['file'][:-5]}.png 파일 없음")
    if "폐차 사전 " not in html or 'id="answer"' not in html:
        out.append("한 줄 답 칸이나 '폐차 사전 n/30' 조각이 없음")
    return out


# 견인비 표현(2026-10-25 병한님 확인, 2026-10-28 넓힘): 손님이 견인비를 따로 내는 일이 없어 "견인비 따로 없음"과
# "견인비는 따로 없어요" 두 정확한 문구만 허용한다. "무료 견인", "견인비 없음", "견인비 없이", 다른 꼴의 "따로 없…",
# "견적에 포함·반영", "최고가", "1등"(1등급은 뺌)은 막는다
TOW_BAN_RE = re.compile(r"(?:무료\s*(?:견인|탁송)|(?:견인|탁송)\s*무료)|견인비\s*없[음이습다]|견인비\s*(?:는|가)\s*없"
                        r"|견인비\s*(?:는|가|를)?\s*(?:받지\s*않|안\s*받)"
                        r"|견인비(?!\s따로\s없음(?![가-힣]))(?!는\s따로\s없어요)\s*(?:는|가)?\s*따로\s*(?:없|안)"
                        r"|견적에\s*(?:포함|반영)|최고가|1등(?!급)")


# 두 금액 줄(2026-10-04 "1+1" 줄 → 2026-10-28 "1+1" 뺌): 동·구·시·안내·사례 페이지 한 줄, 아래쪽 견적 폼 제목.
# "1+1" 은 본문 어디에도 쓰지 않는다(check_body_wording)
ONEPLUS_LINE = "폐차값과 수출값, 둘 다 알려드려요"
ONEPLUS_FORM = "<h3>폐차값·수출값 둘 다 받기</h3>"


def check_oneplus() -> list[str]:
    problems = []
    for d in ("pages", "gu", "si", "guide", "cases"):
        for f in sorted((ROOT / d).glob("*.html")) if (ROOT / d).exists() else []:
            text = f.read_text(encoding="utf-8")
            if 'http-equiv="refresh"' in text:
                continue  # 예전 주소의 자동 이동 페이지
            # 두 금액 줄: 안내·사례 페이지는 제목 바로 아래, 동·구·시 페이지는 폼 바로 아래 "왜 비교해 드리나" 칸(2026-10-13)
            h1 = re.search(r"<p class=\"oneplus\"[^>]*>([^<]*)</p>", text)
            if not h1 or h1.group(1) != ONEPLUS_LINE:
                problems.append(f"{d}/{f.name}: '{ONEPLUS_LINE}' 줄이 없음")
            hero = re.search(r'<header class="hero hero-v3">.*?</header>', text, flags=re.DOTALL)
            forms = len(re.findall(r'<form class="quote-form"', text)) - (hero.group(0).count('<form class="quote-form"') if hero else 0)
            if forms and text.count(ONEPLUS_FORM) != forms:
                problems.append(f"{d}/{f.name}: 아래쪽 견적 폼 제목이 '폐차값·수출값 둘 다 받기' 가 아님")
    return problems


# 본문 금지 낱말(2026-10-28 전환 변경 #2): 협력업체·출장 방문 문구를 빼고, 1+1 도 쓰지 않는다. 검색 결과 제목(title)·설명 등 <head> 는 보지 않는다
BODY_BAN_RE = re.compile(r"협력업체|협력 폐차장|출장 방문|방문 상담|24시간 상담|1\+1")
CONSULT_MAX = 2  # "상담 후 확인" 은 페이지 본문에 2번까지(금액 FAQ·안내 페이지 "금액은 상담 후 확인")


def page_files() -> list[Path]:
    out = [ROOT / n for n in ("index.html", "thanks.html", "privacy.html") if (ROOT / n).exists()]
    for d in ("pages", "gu", "si", "guide", "cases", "qna"):
        out += sorted((ROOT / d).glob("*.html")) if (ROOT / d).exists() else []
    return out


def body_text(html: str) -> str:
    b = html[html.find("<body"):] if "<body" in html else html
    return re.sub(r"<script.*?</script>|<style.*?</style>", "", b, flags=re.DOTALL)


def check_body_wording() -> list[str]:
    """본문 금지 낱말, "상담 후 확인" 페이지당 횟수, 폼마다 로봇 막기 칸(botcheck) 1개(2026-10-28)."""
    problems = []
    for f in page_files():
        html = f.read_text(encoding="utf-8")
        if 'http-equiv="refresh"' in html:
            continue
        rel = f.relative_to(ROOT).as_posix()
        body = body_text(html)
        for m in BODY_BAN_RE.finditer(body):
            problems.append(f"{rel}: 본문에 '{m.group(0)}' → …{re.sub(r'<[^>]+>', ' ', body[max(0, m.start()-30):m.end()+30])}…")
        if f.name not in ("privacy.html",):
            n = re.sub(r"<[^>]+>", "", body).count("상담 후 확인")
            if n > CONSULT_MAX:
                problems.append(f"{rel}: '상담 후 확인' {n}번(페이지당 {CONSULT_MAX}번까지)")
        for form in re.findall(r"<form\b.*?</form>", html, flags=re.DOTALL):
            if "web3forms" not in form and 'class="quote-form"' not in form:
                continue
            k = len(re.findall(r'<input type="checkbox" name="botcheck" class="hidden" style="display:none"[^>]*>', form))
            total = form.count('name="botcheck"')
            if k != 1 or total != 1:
                problems.append(f"{rel}: 견적 폼에 로봇 막기 칸(botcheck)이 1개가 아님({total}개)")
    return problems


# 네이버 서치어드바이저 진단(2026-10-08): favicon.ico 가 없어 400 오류, 사진 alt 누락
IMG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
ALT_OK_RE = re.compile(r'\balt="[^"]*\S[^"]*"')


def check_icon_and_alt() -> list[str]:
    """맨 위 폴더 favicon.ico 가 있는지, 모든 페이지 head 에 아이콘 링크가 있는지, alt 가 없거나 빈 img 가 없는지."""
    problems = [] if (ROOT / "favicon.ico").exists() else ["favicon.ico 가 맨 위 폴더에 없음"]
    # 검색엔진 소유확인 파일(google….html, naver….html)은 한 줄짜리 확인용이라 뺀다
    files = [p for p in ROOT.glob("*.html") if not p.name.startswith(("google", "naver"))]
    for d in ("pages", "gu", "si", "guide", "cases", "qna"):
        files += sorted((ROOT / d).glob("*.html")) if (ROOT / d).exists() else []
    for f in files:
        text = f.read_text(encoding="utf-8")
        rel = f.relative_to(ROOT).as_posix()
        head = re.search(r"<head>.*?</head>", text, flags=re.DOTALL)
        if not head or not re.search(r'<link rel="icon" href="(?:\.\./)?favicon\.ico"', head.group(0)):
            problems.append(f"{rel}: head 에 favicon 링크 없음")
        bad = [m for m in IMG_RE.findall(text) if not ALT_OK_RE.search(m)]
        if bad:
            problems.append(f"{rel}: alt 가 없거나 빈 사진 {len(bad)}개 → {bad[0][:80]}")
    return problems


# 대표 이미지(og:image, 2026-10-10): 동·구·시 페이지마다 og/ 의 생성 이미지 한 장(scripts/og_image.py)
OG_META_RE = re.compile(r'<meta property="og:image" content="([^"]+)">')


def check_og_images(base: str) -> list[str]:
    problems = []
    for d in ("pages", "gu", "si"):
        for f in sorted((ROOT / d).glob("*.html")) if (ROOT / d).exists() else []:
            text = f.read_text(encoding="utf-8")
            if 'http-equiv="refresh"' in text:  # 예전 영문 주소의 자동 이동 페이지
                continue
            rel = f"{d}/{f.name}"
            urls = OG_META_RE.findall(text)
            # 주소 끝 ?v=VERSION(2026-10-22, 캐시 깨기): 파일 검사는 ? 앞까지
            path = urls[0].split("?", 1)[0] if len(urls) == 1 else ""
            if len(urls) != 1 or not path.startswith(f"{base}/og/") or not path.endswith(".png"):
                problems.append(f"{rel}: og:image(og/ 폴더 PNG 절대 주소)가 정확히 1개 있어야 함")
                continue
            if not urls[0].endswith(f".png?v={og_image.VERSION}"):
                problems.append(f"{rel}: og:image 주소 끝에 ?v={og_image.VERSION}(og_image.VERSION)가 없음")
            img = unquote(path[len(base) + 1:])
            if not (ROOT / img).exists():
                problems.append(f"{rel}: 대표 이미지 {img} 파일 없음")
            for tag in ('<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
                        '<meta name="twitter:card" content="summary_large_image">'):
                if tag not in text:
                    problems.append(f"{rel}: {tag} 없음")
            card = f'<img src="../{path[len(base) + 1:]}"' in text
            if d == "si" and not card:
                problems.append(f"{rel}: 폐차 사례 칸에 대표 이미지 카드 <img> 없음")
            elif d != "si" and card:  # 동·구 페이지 사례 칸 옆에는 실제 사례 사진만(2026-10-22 눈가리개 감사 5번)
                problems.append(f"{rel}: 폐차 사례 칸 옆에 OG 배너 그림이 들어 있음(실제 사례 사진만 넣음)")
    return problems


# 처음 만든 날(datePublished, 2026-10-10): 동·구·시·안내 페이지 WebPage 구조화 데이터에 dateModified 와 함께
PUB_RE = re.compile(r'"datePublished": "(\d{4}-\d{2}-\d{2})", "dateModified": "(\d{4}-\d{2}-\d{2})"')


def check_published() -> list[str]:
    problems = []
    for d in ("pages", "gu", "si", "guide", "qna"):
        for f in sorted((ROOT / d).glob("*.html")) if (ROOT / d).exists() else []:
            text = f.read_text(encoding="utf-8")
            if 'http-equiv="refresh"' in text:
                continue
            m = PUB_RE.search(text)
            if not m:
                problems.append(f"{d}/{f.name}: 구조화 데이터에 datePublished·dateModified 가 함께 없음")
            elif m.group(1) > m.group(2):
                problems.append(f"{d}/{f.name}: datePublished({m.group(1)})가 dateModified({m.group(2)})보다 늦음")
    return problems


def check_video_embeds() -> list[str]:
    """영상 칸(2026-10-16 [4]): 유튜브는 썸네일을 누를 때만 불러온다(페이지에 iframe 을 미리 넣지 않음), 자동재생 금지,
    동·구·시·안내 페이지는 사례 칸 영상 1개까지, 영상이 있으면 VideoObject 는 uploadDate·thumbnailUrl 을 갖춘다."""
    from build_guide import TOPICS, TOPIC_SHORTS_MAX  # 주제 페이지는 "영상으로 보기" 칸에 2개까지(2026-10-19)
    topic_files = {t["file"] for t in TOPICS}
    problems = []
    for d in ("pages", "gu", "si", "guide", "cases", "qna"):
        for f in sorted((ROOT / d).glob("*.html")) if (ROOT / d).exists() else []:
            text = f.read_text(encoding="utf-8")
            if "<iframe" in text:
                problems.append(f"{d}/{f.name}: iframe 이 미리 들어 있음(영상은 scripts/shorts.py lite_html 로 누를 때만 불러오기)")
            if re.search(r"autoplay=1|[?&]autoplay", text):
                problems.append(f"{d}/{f.name}: 영상 자동재생 설정이 있음")
            n = text.count('class="yt-lite')
            limit = TOPIC_SHORTS_MAX if d == "guide" and f.name in topic_files else 1
            if d != "cases" and n > limit:
                problems.append(f"{d}/{f.name}: 영상 칸이 {n}개(페이지당 {limit}개)")
            for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, flags=re.DOTALL):
                data = json.loads(block)
                for x in data if isinstance(data, list) else [data]:
                    if x.get("@type") == "VideoObject" and not (x.get("uploadDate") and x.get("thumbnailUrl") and x.get("name")):
                        problems.append(f"{d}/{f.name}: VideoObject 에 name·thumbnailUrl·uploadDate 가 다 있어야 함")
    return problems


def check_site_name(cfg: dict) -> list[str]:
    """사이트 이름(2026-10-22): 모든 페이지 <head> 에 og:site_name 이 site_config 의 site_name 으로 정확히 1개,
    og:title 이 있으면 그 바로 위. 첫 화면 <title> 은 사이트 이름으로 시작."""
    tag = f'<meta property="og:site_name" content="{html_lib.escape(cfg["site_name"], quote=True)}">'
    files = [ROOT / n for n in ("index.html", "thanks.html", "privacy.html")]
    for d in ("pages", "gu", "si", "guide", "cases", "qna"):
        files += sorted((ROOT / d).glob("*.html")) if (ROOT / d).exists() else []
    problems = []
    for f in files:
        text = f.read_text(encoding="utf-8")
        if 'http-equiv="refresh"' in text:
            continue
        rel = f.relative_to(ROOT).as_posix()
        head = text.split("</head>", 1)[0]
        if head.count('property="og:site_name"') != 1 or tag not in head:
            problems.append(f"{rel}: og:site_name({cfg['site_name']})이 <head> 에 정확히 1개 있어야 함")
        elif 'property="og:title"' in head and tag + '\n<meta property="og:title"' not in head:
            problems.append(f"{rel}: og:site_name 이 og:title 바로 위에 있지 않음")
    title = re.search(r"<title>(.*?)</title>", (ROOT / "index.html").read_text(encoding="utf-8"), re.S)
    if not title or not title.group(1).startswith(cfg["site_name"]):
        problems.append(f"index.html: <title> 이 사이트 이름 {cfg['site_name']} 으로 시작하지 않음 (build_index.py)")
    return problems


def html_files() -> list[Path]:
    """검사할 모든 사이트 페이지(자동 이동 페이지 빼고)."""
    files = [ROOT / n for n in ("index.html", "thanks.html", "privacy.html")]
    for d in ("pages", "gu", "si", "guide", "cases", "qna"):
        files += sorted((ROOT / d).glob("*.html")) if (ROOT / d).exists() else []
    return [f for f in files if f.exists() and 'http-equiv="refresh"' not in f.read_text(encoding="utf-8")]


AREA_SIDO_RE = re.compile(r'<h2>시·도별 폐차 상담</h2><div class="neighbors">(.*?)</div>', re.S)


def check_sido_links() -> list[str]:
    """시·도 링크 통일(2026-10-22 눈가리개 감사 3번, build_site.sido_href): 첫 화면 #sido 앵커로 가는 링크가 없고,
    맨 아래 "시·도별 폐차 상담" 링크는 모두 si/ 페이지(세종만 gu/세종-폐차장.html)."""
    problems = []
    for f in html_files():
        text = f.read_text(encoding="utf-8")
        rel = f.relative_to(ROOT).as_posix()
        if re.search(r'href="[^"]*#sido', text):
            problems.append(f"{rel}: 첫 화면 #sido 앵커로 가는 시·도 링크가 남아 있음(build_site.sido_href 로)")
        for block in AREA_SIDO_RE.findall(text):
            for href in re.findall(r'href="([^"]+)"', block):
                if not re.search(r"(^|/)si/[^/]+\.html$|(^|/)gu/세종-폐차장\.html$", href):
                    problems.append(f"{rel}: 시·도 링크 {href} 가 시·도 페이지(si/)가 아님")
    return problems


class _PhoneText(HTMLParser):
    """본문 글 속 링크 아닌 대표번호 찾기(메타 태그·스크립트·제목·버튼 안은 뺌)."""
    SKIP = {"a", "script", "style", "title", "head", "svg", "template", "noscript", "textarea", "option", "button"}
    VOID = {"br", "img", "meta", "link", "input", "source", "use", "path", "hr", "wbr"}

    def __init__(self, phone: str):
        super().__init__()
        self.phone, self.stack, self.hits = phone, [], []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass

    def handle_data(self, data):
        if self.phone in data and not self.SKIP.intersection(self.stack):
            self.hits.append(data.strip()[:60])


def check_phone_links(cfg: dict) -> list[str]:
    """본문 속 대표번호 글자는 모두 tel: 링크(2026-10-22 눈가리개 감사 10번, build_site.tel_text). GA4 call_click 에 잡힌다."""
    problems = []
    for f in html_files():
        p = _PhoneText(cfg["phone_display"])
        p.feed(f.read_text(encoding="utf-8"))
        for hit in p.hits[:2]:
            problems.append(f"{f.relative_to(ROOT).as_posix()}: 링크가 아닌 대표번호 글자 → {hit}")
    return problems

def check_lead_hook(cfg: dict) -> list[str]:
    """폼 → 캘린더 알림(2026-10-28)·문의 기록 시트(2026-11-04): 폼 스크립트가 있는 페이지는 모두
    site_config 의 lead_hook_url·form_log_url 을 그대로 품는다."""
    wants = [(f"var LEAD_HOOK = '{(cfg.get('lead_hook_url') or '').strip()}';", "폼 → 캘린더 알림 주소(lead_hook_url)"),
             (f"var FORM_LOG = '{(cfg.get('form_log_url') or '').strip()}';", "폼 문의 기록 주소(form_log_url)")]
    problems = []
    for f in html_files():
        text = f.read_text(encoding="utf-8")
        if "function formatPhone" in text:
            problems += [f"{f.relative_to(ROOT).as_posix()}: {what}가 설정값과 다름" for want, what in wants if want not in text]
    return problems


def check_form_guard(cfg: dict) -> list[str]:
    """견적 폼 막이(scripts/form_guard.py, 2026-12-01): site_config 의 form_guard 가 true 면 폼 스크립트가 있는 모든 페이지와
    접수 화면에 정확히 1개, false 면 어느 페이지에도 없어야 한다(켜고 끈 뒤 빌드를 빼먹지 않게)."""
    import form_guard
    on = form_guard.enabled(cfg)
    problems = []
    for f in html_files():
        text = f.read_text(encoding="utf-8")
        n = text.count(form_guard.MARK)
        rel = f.relative_to(ROOT).as_posix()
        if not on and n:
            problems.append(f"{rel}: form_guard 가 꺼져 있는데 폼 막이 스크립트가 있음 (빌드 다시 실행)")
        elif on and ("function formatPhone" in text or rel == "thanks.html") and n != 1:
            problems.append(f"{rel}: 폼 막이 스크립트가 정확히 1개 있어야 함(지금 {n}개, 빌드 다시 실행)")
    return problems


# 손님이 묻지 않는 지역 FAQ(2026-10-22 눈가리개 감사 11번). 새 페이지는 이런 질문을 쓰지 않는다(docs/daily-routine-prompt.md)
FAQ_BAD_RE = re.compile(r"(방문|서비스|출장)\s*가능한\s*지역인가요|가능 지역인가요|실제\s*(방문|서비스)\s*가능한")


def check_dong_wording(regions: list[dict]) -> list[str]:
    """동 페이지 경고 두 가지: ① 한 문장에 같은 동이 주어로 두 번("교동은 …, 교동은 …", 2번)
    ② 손님이 묻지 않는 지역 FAQ("실제 방문 가능한 지역인가요?" 류, 11번)."""
    out = []
    for r in regions:
        f = PAGES_DIR / f"{r['slug']}.html"
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8")
        body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text.split("<body", 1)[-1], flags=re.S)
        body = re.sub(r"<(p|h[1-6]|li|div|summary|details|section|br|td|th)\b[^>]*>", "\n", body)  # 칸이 바뀌면 문장도 끊는다
        body = html_lib.unescape(re.sub(r"<[^>]+>", "", body))
        subj = re.compile(rf"{re.escape(r['dong'])}(은|는|에는) ")
        for sent in re.split(r"(?<=[.!?])\s+|\n", body):
            if len(subj.findall(sent)) >= 2:
                out.append(f"{r['slug']}: 한 문장에 '{r['dong']}' 가 주어로 두 번 → {sent.strip()[:70]}")
                break
        for q, _ in r.get("faqs", []):
            if FAQ_BAD_RE.search(q):
                out.append(f"{r['slug']}: 손님이 묻지 않는 지역 FAQ → {q}")
    return out


CASE_REPEAT_MIN = 5  # 사례 페이지 본문에서 같은 문장이 이 장수 이상 나오면 경고(공통 틀 문장은 뺌)


def check_case_story() -> tuple[list[str], list[str]]:
    """사례 글 틀 v2(2026-10-23, scripts/case_story.py) 검사. (오류, 경고)
    - index.json 의 depth·thin·card_line 이 지금 글로 다시 계산한 값과 같은지(아니면 build_cases.py 를 다시 돌릴 것)
    - 얇은 사례 = <meta name="robots" content="noindex,follow"> + 사이트맵·rss.xml 밖, 깊은 사례 = noindex 없음 + 사이트맵 안
    - 새 칸(걱정·확인·고른쪽·이유·날짜·끝한줄·제목꼬리)이 금지 표현 검사(build_cases.banned_text·과장 낱말)를 통과하는지
    - 사례 본문(.story, 맺음 문장 빼고)에서 같은 문장이 5장 이상 반복되면 경고
    - 사례 페이지에 출처 표시 '(통화 요약)' 이 보이면 오류"""
    import sitemap_lib
    import case_story
    from build_cases import banned_text
    errors, warns = [], []
    index_path = ROOT / "cases" / "index.json"
    if not index_path.exists():
        return errors, warns
    locs = set(sitemap_lib.all_locs(ROOT))
    rss = (ROOT / sitemap_lib.RSS_NAME).read_text(encoding="utf-8") if (ROOT / sitemap_lib.RSS_NAME).exists() else ""
    base = sitemap_lib.SITE_BASE_URL
    seen: dict[str, set[str]] = defaultdict(set)
    fixed = {case_story.CHOICE_SENTENCE.format(x) for x in ("폐차", "수출")} | {case_story.OVER_AGE_NOTE}
    for c in json.loads(index_path.read_text(encoding="utf-8")):
        slug = c["slug"]
        page = ROOT / "cases" / f"{slug}.html"
        if not page.exists():
            continue
        want = case_story.finalize(json.loads(json.dumps(c)))
        for k in ("depth", "thin", "card_line"):
            if c.get(k) != want[k]:
                errors.append(f"사례 {slug}: index.json 의 {k} 가 글과 맞지 않음 (python3 scripts/build_cases.py)")
        story = c.get("story") or {}
        if story:
            got, why, _ = case_story.build_story(story, banned_text)
            if got is None:
                errors.append(f"사례 {slug}: 새 칸 {why}")
            elif got != story:
                errors.append(f"사례 {slug}: 새 칸이 규칙대로 정리되지 않음(제목꼬리 길이·날짜 순서·확인 개수) (python3 scripts/build_cases.py)")
        text = page.read_text(encoding="utf-8")
        if "(통화 요약)" in text:  # 출처 표시는 고침 파일·index.json 에만(case_story.shown, 2026-10-25)
            errors.append(f"사례 {slug}: 페이지에 '(통화 요약)' 문구가 있음 (case_story.shown 으로 빼고 그릴 것)")
        noindex = '<meta name="robots" content="noindex,follow">' in text
        loc = f"{base}/cases/{slug}.html"
        thin = want["thin"]
        if thin and not noindex:
            errors.append(f"사례 {slug}: 얇은 사례인데 noindex 가 없음")
        if not thin and noindex:
            errors.append(f"사례 {slug}: 깊은 사례인데 noindex 가 있음")
        if thin and loc in locs:
            errors.append(f"사례 {slug}: 얇은 사례(noindex)가 사이트맵에 있음")
        if thin and f"<link>{loc}</link>" in rss:
            errors.append(f"사례 {slug}: 얇은 사례(noindex)가 rss.xml 에 있음")
        if not thin and loc not in locs:
            errors.append(f"사례 {slug}: 깊은 사례인데 사이트맵에 없음")
        m = re.search(r'<div class="story">(.*?)<p class="closing">', text, re.S)
        if m:
            body = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", m.group(1), flags=re.S)
            body = re.sub(r"<(p|h[1-6]|li|div|td|th|tr|blockquote|figcaption|br)\b[^>]*>", "\n", body)
            body = html_lib.unescape(re.sub(r"<[^>]+>", "", body))
            for sent in re.split(r"(?<=[.!?])\s+|\n", body):
                sent = sent.strip()
                if len(sent) >= 20 and sent not in fixed:
                    seen[sent].add(slug)
    for sent, slugs in sorted(seen.items(), key=lambda x: -len(x[1])):
        if len(slugs) >= CASE_REPEAT_MIN:
            warns.append(f"사례 페이지 {len(slugs)}장에 같은 문장 → {sent[:70]}")
    return errors, warns


# 폐차 질문 사전(/qna/, 2026-12-15 병한님 12/14 낱말 기준): 이 쪽 종류에서만 견인비 답의 이 한 문장을 허용한다(다른 쪽 종류는 그대로)
QNA_TOW_OK = "무료견인 — 견인비는 따로 받지 않습니다"


def check_tow_wording() -> list[str]:
    """동·구·시·안내·사례·질문 사전 페이지(제목·설명·본문·구조화 데이터 전부)에서 견인비 단정 표현을 찾는다.
    질문 사전(qna/)만 QNA_TOW_OK 한 문장을 빼고 본다."""
    problems = []
    for d in ("pages", "gu", "si", "guide", "cases", "qna"):
        for f in sorted((ROOT / d).glob("*.html")) if (ROOT / d).exists() else []:
            text = re.sub(r"<style>.*?</style>", "", f.read_text(encoding="utf-8"), flags=re.DOTALL)
            if d == "qna":
                text = text.replace(QNA_TOW_OK, " ")
            for m in TOW_BAN_RE.finditer(text):
                problems.append(f"{d}/{f.name}: 견인비 단정 표현 '{m.group(0)}' → …{text[max(0, m.start()-20):m.end()+20]}…")
    return problems


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="쉼표로 구분한 슬러그 목록 (엄격 모드)")
    args = ap.parse_args()

    regions = json.loads(REGIONS_PATH.read_text(encoding="utf-8"))
    site_cfg = json.loads(SITE_CONFIG_PATH.read_text(encoding="utf-8"))
    import sitemap_lib
    sitemap = sitemap_lib.all_text(ROOT)  # 사이트맵 인덱스 + 나눈 파일 전부(2026-10-20)
    sigungu_sidos, dong_sidos = load_name_index()
    all_sidos = set(SIDO_SHORT) | OLD_SIDOS

    strict = bool(args.only)
    only = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else None
    targets = [r for r in regions if only is None or r["slug"] in only]
    if only:
        missing = only - {r["slug"] for r in targets}
        if missing:
            print(f"regions.json 에 없는 슬러그: {sorted(missing)}")
            sys.exit(1)

    errors: list[str] = []
    warnings: list[str] = []

    def warn(msg: str) -> None:
        (errors if strict else warnings).append(msg)

    # 전체 페이지 기준 title/description 중복 (대상 밖 페이지와 겹쳐도 잡는다)
    titles: dict[str, list[str]] = defaultdict(list)
    descs: dict[str, list[str]] = defaultdict(list)
    for r in regions:
        p = PAGES_DIR / f"{r['slug']}.html"
        if not p.exists():
            continue
        t = p.read_text(encoding="utf-8")
        m = re.search(r"<title>(.*?)</title>", t)
        d = re.search(r'<meta name="description" content="(.*?)">', t)
        titles[m.group(1) if m else ""].append(r["slug"])
        descs[d.group(1) if d else ""].append(r["slug"])
    target_slugs = {r["slug"] for r in targets}
    for label, table in (("title", titles), ("description", descs)):
        for text, slugs in table.items():
            if len(slugs) > 1 and target_slugs & set(slugs):
                errors.append(f"{label} 중복: {slugs} ← {text[:60]}")

    seen_codes: dict[str, str] = {}
    for r in regions:
        if r.get("code"):
            if r["code"] in seen_codes:
                errors.append(f"{r['slug']}: code {r['code']} 가 {seen_codes[r['code']]} 와 중복")
            seen_codes[r["code"]] = r["slug"]

    for r in targets:
        slug = r["slug"]
        tag = f"{slug} ({r['sido']} {r['sigungu']} {r['dong']})"

        # --- 지역 데이터 ---
        if not SLUG_RE.match(slug):
            errors.append(f"{tag}: slug 형식 오류")
        if not r.get("code"):
            errors.append(f"{tag}: 법정동코드(code) 없음")
        # landmark_name 은 동 안에서 확인된 장소가 없으면 비워 둘 수 있다(data/fact_checks/road-fix-2026-10-02.json 보류 목록)
        if r.get("landmark_name") and len(r["landmark_name"].strip()) < 2:
            errors.append(f"{tag}: landmark_name 이 2자 미만")
        for key, min_len in (("landmark_desc", 40), ("service_intro", 80), ("meta", 20)):
            if len((r.get(key) or "").strip()) < min_len:
                errors.append(f"{tag}: {key} 가 비었거나 {min_len}자 미만")
        # 템플릿이 "○○ 인근 출장 방문"처럼 뒤에 말을 붙이므로 랜드마크 이름엔 위치 표현이 들어가면 겹친다
        m = re.search(r"인근|주변|일대|근처", r.get("landmark_name", ""))
        if m:
            warn(f"{tag}: landmark_name 에 위치 표현 '{m.group(0)}' 이 있음 → 장소 이름만 쓰세요 ({r['landmark_name']})")
        faqs = r.get("faqs") or []
        if len(faqs) < 4 or any(len(qa) != 2 or not qa[0].strip() or not qa[1].strip() for qa in faqs):
            errors.append(f"{tag}: FAQ 는 질문·답 쌍으로 4개 이상 필요 (현재 {len(faqs)}개)")

        text = region_text(r)
        mine = own_tokens(r)
        for sido in all_sidos - {r["sido"], r.get("old_sido")}:
            if sido in text:
                errors.append(f"{tag}: 다른 시도 이름 '{sido}' 가 지역 문구에 있음")
        for sido, short in SIDO_SHORT.items():
            if sido != r["sido"] and re.search(short + SIDO_SHORT_TAIL, text):
                # 인접 시도 언급("서울 도봉구와 맞닿은")은 흔해서 엄격 모드에서도 경고로만 둔다
                warnings.append(f"{tag}: 다른 시도 줄임 이름 '{short}' 가 지역 문구에 있음")
        def mentions(name: str) -> bool:  # 압구정동 안의 '구정동'처럼 단어 중간에서 시작하는 건 제외
            return name in text and re.search(r"(?<![가-힣])" + re.escape(name), text) is not None

        for name, sidos in sigungu_sidos.items():
            if name not in mine and r["sido"] not in sidos and mentions(name):
                warn(f"{tag}: 다른 시도의 시군구 '{name}' 가 지역 문구에 있음 ({'/'.join(sorted(sidos))})")
        for name, sidos in dong_sidos.items():
            if name not in mine and r["sido"] not in sidos and mentions(name):
                warn(f"{tag}: 다른 시도의 동 '{name}' 가 지역 문구에 있음 ({'/'.join(sorted(sidos))})")
        local_faqs = sum(1 for q, a in faqs if any(t in q or t in a for t in mine))
        if local_faqs < 3:
            warn(f"{tag}: 동·랜드마크 이름이 들어간 FAQ 가 {local_faqs}개 (3개 이상 권장)")
        if PROMISE_RE.search(text):
            errors.append(f"{tag}: 지역 문구에 결과 약속 표현 → {PROMISE_RE.search(text).group(0)}")

        # --- 렌더링된 페이지 ---
        p = PAGES_DIR / f"{slug}.html"
        if not p.exists():
            errors.append(f"{tag}: pages/{slug}.html 없음 (build_site.py 실행 필요)")
            continue
        html = p.read_text(encoding="utf-8")
        if PLACEHOLDER_RE.search(html):
            errors.append(f"{tag}: 템플릿 자리 잔여 {PLACEHOLDER_RE.findall(html)[:3]}")
        for needle, label in REQUIRED:
            if needle not in html:
                errors.append(f"{tag}: {label} 없음")
        if site_cfg.get("sms_number") and 'href="sms:' not in html:
            errors.append(f"{tag}: 문자 링크 없음")
        if NO_SMS_RE.search(html):
            errors.append(f"{tag}: 문자 버튼이 대표번호(1600-6011)로 감 — 문자 수신이 안 되는 번호")
        if site_cfg.get("web3forms_access_key"):
            forms = re.findall(r"<form\b[^>]*>.*?</form>", html, flags=re.DOTALL)
            base = site_cfg["site_base_url"].rstrip("/")
            for i, f in enumerate(forms, 1):
                problems = [label for needle, label in (
                    ('action="https://api.web3forms.com/submit"', "Web3Forms 주소"),
                    ('method="POST"', "POST"),
                    (f'name="access_key" value="{site_cfg["web3forms_access_key"]}"', "access_key"),
                    ('name="subject" value="[견적문의] ', "메일 제목"),
                    (f'name="redirect" value="{base}/thanks.html"', "thanks.html 이동"),
                    ('name="Page"', "Page 칸"), ('name="PageTitle"', "PageTitle 칸"), ('name="Source"', "Source 칸"), ('name="Referrer"', "Referrer 칸"),
                ) if needle not in f]
                if problems:
                    errors.append(f"{tag}: 견적 폼 {i}번에 {', '.join(problems)} 없음 (문의가 전송되지 않음)")
                if CONSENT_TEXT not in f:
                    errors.append(f"{tag}: 견적 폼 {i}번 버튼 아래에 개인정보처리방침 동의 안내 없음")
            if len(forms) < 2:
                errors.append(f"{tag}: 견적 폼이 {len(forms)}개 (2개여야 함)")
        for problem in footer_problems(html, site_cfg):
            errors.append(f"{tag}: {problem}")
        errors += [f"{tag}: {x}" for x in core_problems(html)]
        body_nostyle = re.sub(r"<style>.*?</style>|<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        # 지역 칸(#local)의 랜드마크 설명("국내 최대 규모의 호수공원")은 장소 설명이라 '최대'만 봐 준다
        local_sec = re.search(r'<section id="local".*?</section>', body_nostyle, flags=re.DOTALL)
        for m in PAGE_BAN_RE.finditer(body_nostyle):
            if m.group(0).startswith("최대") and local_sec and local_sec.start() <= m.start() < local_sec.end():
                continue
            errors.append(f"{tag}: 단정 표현 '{m.group(0)}' → …{body_nostyle[max(0, m.start()-15):m.end()+15]}…")
        if not DONG_TITLE_RE.search(html):
            errors.append(f"{tag}: 제목이 고정 틀 '○○ 폐차장 · 폐차 | 폐차 보상금 vs 수출 비교, 출장 견인 상담 · 1600-6011' 과 다름")
        if not UPDATED_LINE_RE.search(html):
            errors.append(f"{tag}: '최종 업데이트: YYYY년 M월 D일' 줄 없음")
        body = re.sub(r"<style>.*?</style>|<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        for m in PROMISE_RE.finditer(body):
            errors.append(f"{tag}: 결과 약속 표현 '{m.group(0)}' → …{body[max(0, m.start()-15):m.end()+15]}…")
        for sido in all_sidos - {r["sido"], r.get("old_sido")}:
            if sido in body:
                errors.append(f"{tag}: 페이지에 다른 시도 이름 '{sido}' 가 있음")
        if f"/pages/{slug}.html" not in sitemap:
            errors.append(f"{tag}: sitemap.xml 에 없음")

    # 사례 페이지: 금액·시세, 결과 약속 표현, 빠진 파일
    cases_index = ROOT / "cases" / "index.json"
    money_re = re.compile(r"\d[\d,.]*\s*(원|만원|만 원|천원|억)|₩|시세|견적가|매입가")
    if cases_index.exists() and (only is None):
        for c in json.loads(cases_index.read_text(encoding="utf-8")):
            page = ROOT / "cases" / f"{c['slug']}.html"
            if not page.exists():
                errors.append(f"사례 {c['slug']}: cases/{c['slug']}.html 없음")
                continue
            body = re.sub(r"<style>.*?</style>|<script[^>]*>.*?</script>", "", page.read_text(encoding="utf-8"), flags=re.DOTALL)
            body = re.sub(r"<title>.*?</title>|<meta[^>]*>", "", body, flags=re.DOTALL)  # 제목·설명의 '수출 시세 비교' 문구는 서비스 설명이라 제외
            for m in money_re.finditer(body):
                errors.append(f"사례 {c['slug']}: 금액·시세 표현 '{m.group(0)}' → …{body[max(0, m.start()-15):m.end()+15]}…")
            for m in PROMISE_RE.finditer(body):
                errors.append(f"사례 {c['slug']}: 결과 약속 표현 '{m.group(0)}'")
            for name in c.get("photos", []):
                if not (ROOT / "cases" / "images" / name).exists():
                    errors.append(f"사례 {c['slug']}: 사진 cases/images/{name} 없음")
            # 사이트맵 포함 여부는 깊은/얇은 사례에 따라 다르다(check_case_story, 2026-10-23)

    # 사례 사진: 숨은 정보(EXIF·GPS·XMP)가 남아 있으면 오류
    images = sorted(p for p in (ROOT / "cases" / "images").glob("*") if p.is_file()) if (ROOT / "cases" / "images").exists() else []
    if images and only is None:
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from build_cases import hidden_info
            for p in images:
                left = hidden_info(p)
                if left:
                    errors.append(f"사진 cases/images/{p.name}: 숨은 정보 {left} 가 남아 있음 → cases/input 에 다시 넣고 build_cases.py 로 처리하세요")
        except ImportError:
            errors.append("사례 사진 검사에 Pillow 가 필요합니다: pip install pillow")

    # 링크 검사: 사이트 안 모든 HTML 의 href/src 가 실제 파일을 가리키는지, 옛 주소가 남지 않았는지
    if only is None:
        errors.extend(check_links(site_cfg["site_base_url"].rstrip("/")))
        errors.extend(check_site_pages(site_cfg))
        errors.extend(check_gu_pages(site_cfg, sitemap, all_sidos))
        errors.extend(check_guide_pages(site_cfg, sitemap))
        errors.extend(check_qna_pages(site_cfg, sitemap))  # 폐차 질문 사전(2026-12-15, scripts/qna.py)
        errors.extend(check_si_pages(site_cfg, sitemap, all_sidos))
        errors.extend(check_city_pages(site_cfg, sitemap, all_sidos))  # 시 전체 쪽(2026-12-30, scripts/build_city.py)
        errors.extend(check_tow_wording())
        errors.extend(check_video_embeds())
        errors.extend(check_oneplus())
        errors.extend(check_body_wording())
        errors.extend(check_icon_and_alt())
        errors.extend(check_published())
        errors.extend(check_og_images(site_cfg["site_base_url"].rstrip("/")))
        errors.extend(check_analytics(site_cfg))
        errors.extend(check_breadcrumbs(site_cfg["site_base_url"].rstrip("/")))
        errors.extend(check_business_jsonld())
        errors.extend(check_faq_first_sentence())
        import early_scrap  # 조기폐차 칸 금지 표현·FAQ 첫 문장·출처(2026-11-12)
        errors.extend(early_scrap.problems())
        errors.extend(check_region_news_and_faq_shape())  # 관청 소식 칸·구·시 FAQ 소제목 모양(2026-12-11)
        errors.extend(check_phrase_test())  # 손님이 치는 말 시험(2026-12-30): 넣는 쪽·그대로 두는 쪽이 안 섞였나
        # 눈가리개 감사(2026-10-22): 시·도 링크 통일(3번), 본문 대표번호 tel: 링크(10번), 동 페이지 문장·FAQ 경고(2·11번)
        errors.extend(check_sido_links())
        errors.extend(check_phone_links(site_cfg))
        errors.extend(check_lead_hook(site_cfg))
        errors.extend(check_form_guard(site_cfg))
        warnings.extend(check_dong_wording(regions))
        # 사례 글 틀 v2(2026-10-23): 깊은/얇은 사례와 noindex·사이트맵·rss, 새 칸 금지 표현, 같은 문장 5장 이상 반복(경고)
        case_errors, case_warnings = check_case_story()
        errors.extend(case_errors)
        warnings.extend(case_warnings)
        # 사이트맵(2026-10-20, sitemap_lib.check): 인덱스·나눈 파일, 주소 수 = 실제 페이지 수, 주소 = canonical,
        # 자동 이동·noindex 없음, lastmod = 본문 해시 기록 = dateModified, robots.txt Sitemap 한 줄
        # (실제 사이트의 200 응답은 python3 scripts/sitemap_lib.py check --live)
        import sitemap_lib
        errors.extend(sitemap_lib.check(ROOT))
        # rss.xml(2026-10-22, 네이버 RSS 제출용): 있고, XML 로 읽히고, 항목 50개 이하, link 가 모두 사이트맵 주소
        errors.extend(sitemap_lib.check_rss(ROOT))
        errors.extend(check_site_name(site_cfg))

    # 첫 화면 홈(2026-10-13): 지역 목록 위에 동 페이지와 같은 첫 화면(지역명 "전국", 숨은 칸 region "첫 화면 홈")
    index_text = (ROOT / "index.html").read_text(encoding="utf-8")
    home = re.search(r'<header class="hero hero-v3">.*?</header>', index_text, flags=re.DOTALL)
    if not home or home.start() > index_text.find('<main class="container">'):
        errors.append("index.html: 아래 링크 칸들 위에 첫 화면(build_index.py 의 apply_home_hero)이 없음")
    else:
        h = home.group(0)
        errors += [f"index.html: {x}" for x in hero_problems(h, need_meta=False)]
        for needle, label in (('name="region" value="첫 화면 홈"', "region 칸 '첫 화면 홈'"), ('name="Page"', "Page 칸"),
                              ('name="PageTitle"', "PageTitle 칸"), ('name="Source"', "Source 칸"), ('name="Referrer"', "Referrer 칸"),
                              (f'name="redirect" value="{site_cfg["site_base_url"].rstrip("/")}/thanks.html"', "thanks.html 이동"),
                              ('<h1 class="display">전국 폐차,', "제목 '전국 폐차, …'")):
            if needle not in h:
                errors.append(f"index.html: 첫 화면 폼에 {label} 없음")
        if index_text.count("<h1") != 1:
            errors.append(f"index.html: H1 이 {index_text.count('<h1')}개 (1개여야 함)")
    # 첫 화면 아래 네 칸(2026-10-20, build_index.render_home_links): 동 페이지 전체 목록 대신 시·도 버튼·주제 페이지 전부(2026-11-19 7장)·문의 많은 지역·최근 사례
    main_part = re.search(r'<main class="container">.*?</main>', index_text, flags=re.DOTALL)
    main_part = main_part.group(0) if main_part else ""
    for sec in ("regions", "types", "popular"):
        if f'id="{sec}"' not in main_part:
            errors.append(f"index.html: 첫 화면 아래 '{sec}' 칸이 없음 (build_index.py)")
    from build_guide import TOPICS
    for t in TOPICS:
        if f'href="guide/{t["file"]}"' not in main_part:
            errors.append(f"index.html: '이런 차도 됩니다' 칸에 주제 페이지 {t['file']} 버튼이 없음")
    if 'href="pages/' in main_part.split('id="recent-cases"')[0]:
        errors.append("index.html: 첫 화면에 동 페이지 목록이 남아 있음(시·도 페이지에서 동으로 감)")
    for short in SIDO_SHORT.values():
        if f'id="sido-{short}"' not in main_part and any(r["sido"] == k for k, v in SIDO_SHORT.items() if v == short for r in regions):
            errors.append(f"index.html: '지역별 폐차 상담' 칸에 {short}(id=sido-{short})가 없음")
        if "function formatPhone" not in index_text:
            errors.append("index.html: 견적 폼 전송 스크립트 없음")

    # 첫 화면의 네이버 서치어드바이저 소유확인 태그
    naver = site_cfg.get("naver_site_verification")
    naver = [naver] if isinstance(naver, str) else [c for c in (naver or []) if c]
    if naver:
        index_html = (ROOT / "index.html").read_text(encoding="utf-8")
        head = index_html.split("</head>", 1)[0]
        for code in naver:
            tag = f'<meta name="naver-site-verification" content="{code}" />'
            if head.count(tag) != 1:
                errors.append(f"index.html: <head> 안에 네이버 소유확인 태그({code})가 정확히 1개 있어야 함 (build_index.py 실행 필요)")
        if index_html.count("naver-site-verification") != len(naver):
            errors.append("index.html: 네이버 소유확인 태그 수가 site_config.json 과 다름 (build_index.py 실행 필요)")

    # 첫 화면 이름표(2026-12-15 링크 상자 1): <head> 안 Organization·WebSite 한 묶음, sameAs = site_config.json 의 same_as
    if site_cfg.get("same_as") and (ROOT / "index.html").exists():
        head = (ROOT / "index.html").read_text(encoding="utf-8").split("</head>", 1)[0]
        blocks = re.findall(r"<!-- org-jsonld:start -->\s*<script type=\"application/ld\+json\">(.*?)</script>", head, re.S)
        if len(blocks) != 1:
            errors.append(f"index.html: <head> 안 이름표 구조화 데이터가 {len(blocks)}개 (1개여야 함, build_index.py 실행 필요)")
        else:
            try:
                graph = {g.get("@type"): g for g in json.loads(blocks[0]).get("@graph", [])}
            except ValueError:
                graph = {}
            org = graph.get("Organization") or {}
            if org.get("sameAs") != site_cfg["same_as"] or org.get("name") != site_cfg["site_name"] or "WebSite" not in graph:
                errors.append("index.html: 이름표 구조화 데이터의 이름·sameAs 가 site_config.json 과 다름 (build_index.py 실행 필요)")

    for w in warnings:
        print("경고:", w)
    for e in errors:
        print("오류:", e)
    print(f"검사 완료: 대상 {len(targets)}개, 오류 {len(errors)}건, 경고 {len(warnings)}건"
          + (" [엄격 모드]" if strict else ""))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
