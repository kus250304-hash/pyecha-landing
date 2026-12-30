"""
data/regions.json + data/site_config.json + templates/region-landing-v2.html 로
pages/<slug>.html 을 렌더링하고 sitemap.xml 을 갱신한다.

사용법
  python3 scripts/build_site.py                 # 전체 렌더링
  python3 scripts/build_site.py --only a,b,c    # 지정한 슬러그만 (시범 적용)

site_config.json 에서 null 인 값은 해당 요소를 숨기거나 대체 문구로 바꾼다:
  reply_hours        → 문의 시간 줄(10분 회신) 생략
  sms_number         → 문자 버튼 생략, 하단 바 두 번째 버튼은 견적 폼 이동
  kakao_channel_url  → 카카오톡 버튼 생략
  web3forms_access_key → 폼이 thanks.html 로만 이동 (전송 안 됨). 값이 있으면 Web3Forms 로 전송 후 thanks.html
  business.*         → 푸터의 사업자 줄 생략
"""
import argparse
import csv
import html
import json
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sitemap_lib import write_sitemaps
from pick_next_regions import GWANGJU_GU, SIDO_PREFIX, romanize
import variants as V
import og_image
import analytics
import shorts
import proof_blocks
import case_story

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "region-landing-v2.html"
REGIONS = ROOT / "data" / "regions.json"
CONFIG = ROOT / "data" / "site_config.json"
CASES_INDEX = ROOT / "cases" / "index.json"
GU_DATA = ROOT / "data" / "gu.json"
LEGAL_DONG_CSV = ROOT / "data" / "legal_dong_list.csv"
OUT = ROOT / "pages"

LEADING_COMMENT_RE = re.compile(r"<!DOCTYPE html>\s*<!--.*?-->", re.DOTALL)


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def load_json(p: Path, default=None):
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def local_tokens(r: dict) -> list[str]:
    toks = [r["dong"], r["landmark_name"]] + r["sigungu"].split()
    return [t for t in toks if t]


def pick_local_faqs(r: dict, n: int = 3) -> list[tuple[str, str]]:
    toks = local_tokens(r)
    local = [(q, a) for q, a in r["faqs"] if any(t in q or t in a for t in toks)]
    rest = [qa for qa in r["faqs"] if qa not in local]
    return (local + rest)[:n]


def case_page_map(regions: list[dict], cases: list[dict], extra_pages: int) -> dict[str, set[str]]:
    """사례별로 보여줄 페이지: 같은 동 페이지 전부 + 같은 시군구(세종은 시 전체)의 다른 동 페이지 최대 extra_pages 곳.
    다른 시군구·시도에는 보이지 않는다. 동 없이 시군구까지만 확인된 사례는 동 페이지에 붙이지 않는다(구 페이지에만)."""
    by_gu: dict[tuple[str, str], list[dict]] = {}
    for r in regions:
        by_gu.setdefault((r["sido"], r["sigungu"]), []).append(r)
    mapping = {}
    for c in cases:
        if not c["dong"]:
            mapping[c["slug"]] = set()
            continue
        group = by_gu.get((c["sido"], c["sigungu"]), [])
        same_dong = {r["slug"] for r in group if r["dong"] == c["dong"]}
        others = sorted(r["slug"] for r in group if r["dong"] != c["dong"])
        mapping[c["slug"]] = same_dong | set(others[:extra_pages])
    return mapping


def cases_for(r: dict, cases: list[dict], page_map: dict[str, set[str]], n: int = 4) -> tuple[str, str, list[dict]]:
    """이 페이지에 보여줄 사례(최신순). 같은 동 사례를 먼저, 그다음 같은 시군구의 다른 동 사례."""
    mine = [c for c in cases if r["slug"] in page_map.get(c["slug"], ())]
    if not mine:
        return "실제 사례 보기", "유튜브와 블로그에서 실제 진행 사례를 보실 수 있습니다", []
    same_dong = [c for c in mine if c["dong"] == r["dong"]]
    others = [c for c in mine if c["dong"] != r["dong"]]
    picked = (same_dong + others)[:n]
    if not others or not any(c in picked for c in others):
        return f"{r['dong']} 작업 사례", "이 동에서 진행한 실제 사례입니다", picked
    area = r["sigungu"] or r["sido"]
    return f"{area} 작업 사례", f"{area} 안 가까운 동에서 진행한 실제 사례입니다. 지역은 카드마다 표시됩니다", picked


def case_alt(c: dict) -> str:
    """사례 카드 사진 설명(2026-10-08, 네이버 진단 alt 누락): "구미시 송정동 쏘나타 폐차 사례 사진"."""
    region = ((c.get("sigungu") or c.get("sido") or "") + " " + (c.get("dong") or "")).strip()
    return " ".join(x for x in (region, c.get("car") or "", "폐차 사례 사진") if x)


def case_cards_html(picked: list[dict], video: bool = True) -> str:
    """사례 카드 묶음. 동 페이지와 구 페이지가 같이 쓴다. 사례가 없으면 빈 문자열.
    둘째 줄은 걱정 첫 문장 → 제목꼬리 → summary(case_story.card_line, 2026-10-23 글 틀 v2).
    video=False 는 주제 페이지(2026-10-19): 쇼츠를 "영상으로 보기" 칸에 따로 그린다(build_guide.topic_shorts)."""
    if not picked:
        return ""
    return '<div class="cases" data-nosnippet>' + "".join(
        f'<a class="case" href="../cases/{esc(c["slug"])}.html">'
        + (f'<img src="../cases/images/{esc(c["thumb"])}" alt="{esc(case_alt(c))}" loading="lazy" width="800" height="600">' if c.get("thumb") else "")
        + f'<div class="body"><span class="region">{esc(((c["sigungu"] or c["sido"]) + " " + c["dong"]).strip())} 작업 사례</span>'
        + f'<h3>{esc(c["title"])}</h3><p>{esc(case_story.card_line(c))}</p></div></a>'
        for c in picked
    ) + "</div>" + (shorts.cards_video_html(picked) if video else "")  # 짝 맞춘 쇼츠 하나(페이지당 1개, 누를 때만 불러옴, [4])


def region_photos(cases: list[dict], sido: str, sigungu: str, dong: str = "", shown: list[dict] = (),
                  n: int = 2) -> list[tuple[dict, str]]:
    """사례 칸 옆 작은 실제 사진 1~2장(2026-10-10): 그 동 사례 → 같은 시군구(세종은 시 전체) → 같은 시·도 사례 중
    사진이 있는 첫 단계에서 최신 사례부터 고른다. 카드로 이미 보이는 사진(thumb)은 빼고, 사례마다 한 장씩 먼저.
    사진은 번호판·얼굴·서류를 가린 것만 cases/images 에 들어온다(build_cases.py·pc_cases.py, check_pages.py 가 숨은 정보 검사)."""
    used = {c.get("thumb") for c in shown}
    tiers = ([[c for c in cases if c["sido"] == sido and c["sigungu"] == sigungu and c["dong"] == dong]] if dong else []) + [
        [c for c in cases if c["sido"] == sido and c["sigungu"] == sigungu],
        [c for c in cases if c["sido"] == sido],
    ]
    for tier in tiers:
        tier = sorted((c for c in tier if c.get("photos")), key=lambda c: (c.get("date") or "", c["slug"]), reverse=True)
        pool = [[(c, ph) for ph in c["photos"] if ph not in used] for c in tier]
        picked = [x[0] for x in pool if x] + [y for x in pool for y in x[1:]]
        if picked:
            return picked[:n]
    return []


_IMG_SIZE: dict[str, tuple[int, int]] = {}


def region_photos_html(picked: list[tuple[dict, str]]) -> str:
    from PIL import Image
    out = []
    for c, ph in picked:
        if ph not in _IMG_SIZE:
            with Image.open(ROOT / "cases" / "images" / ph) as im:
                _IMG_SIZE[ph] = im.size
        w, h = _IMG_SIZE[ph]
        region = ((c["sigungu"] or c["sido"]) + " " + c["dong"]).strip()
        out.append(f'<figure class="case-photo"><a href="../cases/{esc(c["slug"])}.html">'
                   f'<img src="../cases/images/{esc(ph)}" alt="{esc(case_alt(c))}" width="{w}" height="{h}" loading="lazy"></a>'
                   f'<figcaption>{esc(region)} 작업 사례</figcaption></figure>')
    return "".join(out)


def contact_parts(cfg: dict, dong: str) -> dict:
    """문자·카카오 버튼, 하단 바 두 번째 버튼, 푸터 사업자 줄. 지역 페이지와 사례 페이지가 같이 쓴다."""
    sms = cfg.get("sms_number")
    sms_href = f'href="{esc(sms_link(cfg, dong))}"' if sms else ""
    sms_btn = f'<a class="btn btn-sms" {sms_href}><svg><use href="#i-chat"/></svg>문자로 문의</a>' if sms else ""
    kakao = cfg.get("kakao_channel_url")
    kakao_btn = f'<a class="btn btn-kakao" href="{esc(kakao)}" target="_blank" rel="noopener noreferrer">카카오톡 채널</a>' if kakao else ""
    kakao_bar = (f'<a class="btn btn-kakao" href="{esc(kakao)}" target="_blank" rel="noopener noreferrer">카톡</a>' if kakao else "")
    if sms:
        bar_second = f'<a class="btn btn-sms" {sms_href}><svg><use href="#i-chat"/></svg>문자</a>' + kakao_bar
        bar_cols = "2fr 1fr 1fr" if kakao else "2fr 1fr"
    else:
        bar_second = '<a class="btn btn-quote" href="#quote" style="background:#fff"><svg><use href="#i-chat"/></svg>견적 남기기</a>'
        bar_cols = "3fr 2fr"

    b = cfg.get("business") or {}
    parts = []
    for key, label in (("name", "상호"), ("ceo", "대표"), ("registration_number", "사업자등록번호"), ("address", "주소"), ("email", "이메일")):
        if b.get(key):
            parts.append(f"{label} {esc(b[key])}")
    footer_biz = (" · ".join(parts) + "<br>") if parts else ""
    # 첫 화면 버튼 두 개: 전화 1600-6011 · 문자 010-9926-7779 (번호를 버튼에 그대로 보인다, 2026-10-01)
    sms_disp = cfg.get("text_reply_display") or sms
    hero_btns = ('<div class="btn-row hero-btns">'
                 f'<a class="btn btn-call" href="tel:{esc(cfg["phone_tel"])}"><svg><use href="#i-phone"/></svg>전화 {esc(cfg["phone_display"])}</a>'
                 + (f'<a class="btn btn-quote" {sms_href}><svg><use href="#i-chat"/></svg>문자 {esc(sms_disp)}</a>' if sms else "")
                 + "</div>")
    return {"SMS_BUTTON": sms_btn, "KAKAO_BUTTON": kakao_btn, "BAR_SECOND": bar_second, "BAR_COLS": bar_cols, "FOOTER_BIZ": footer_biz,
            "HERO_BUTTONS": hero_btns}


def form_parts(cfg: dict, subject_region: str, region_full: str, page_url: str = "", page_title: str = "") -> dict:
    """견적 폼 자리(FORM_ACTION·FORM_METHOD·FORM_HIDDEN·REGION_FULL_NAME). 동·구·시 페이지가 같이 쓴다.
    Web3Forms 로 보내고, 받는 메일 제목에 어느 페이지에서 온 문의인지 보이게 한다.
    숨은 칸 Page·PageTitle·Source·Referrer(2026-10-12)는 템플릿 스크립트가 실제 주소(한글)·src·referrer 로 채우고,
    스크립트가 막혔을 때는 여기 넣은 기본값(canonical 한글 주소·제목·없음·직접)이 간다."""
    if cfg.get("web3forms_access_key"):
        base = cfg["site_base_url"].rstrip("/")
        hidden = (
            f'<input type="hidden" name="access_key" value="{esc(cfg["web3forms_access_key"])}">'
            f'<input type="hidden" name="subject" value="{esc("[견적문의] " + subject_region)}">'
            f'<input type="hidden" name="from_name" value="폐차 견적 폼">'
            f'<input type="hidden" name="redirect" value="{base}/thanks.html">'
            f'<input type="hidden" name="Page" value="{esc(unquote(page_url))}">'
            f'<input type="hidden" name="PageTitle" value="{esc(page_title)}">'
            '<input type="hidden" name="Source" value="없음">'
            '<input type="hidden" name="Referrer" value="직접">'
        )
        action, method = WEB3FORMS_URL, "POST"
    else:
        action, method, hidden = "../thanks.html", "GET", ""
    return {"FORM_ACTION": action, "FORM_METHOD": method, "FORM_HIDDEN": hidden, "REGION_FULL_NAME": esc(region_full)}


WEB3FORMS_URL = "https://api.web3forms.com/submit"

def hook_url(cfg: dict, name: str) -> str:
    """Apps Script 웹 앱 주소(site_config 의 lead_hook_url·form_log_url). 없으면 빈 값(스크립트가 건너뜀)."""
    url = (cfg.get(name) or "").strip()
    if url and not re.fullmatch(r"https://[\w.\-/~%?=&]+", url):
        raise ValueError(f"{name} 이 https 주소가 아닙니다: {url}")
    return url


def lead_hook_url(cfg: dict) -> str:
    """폼 → 캘린더 알림 주소(2026-10-28)."""
    return hook_url(cfg, "lead_hook_url")


def form_log_url(cfg: dict) -> str:
    """폼 문의 기록 시트 주소(2026-11-04, 페이지·src·지역만 받음)."""
    return hook_url(cfg, "form_log_url")


def page_script(script: str, cfg: dict) -> str:
    """템플릿 폼 스크립트를 구·시·안내·첫 화면에 옮겨 쓸 때 자리 채우기(전화번호·캘린더 알림·문의 기록 주소)."""
    return (script.replace("{{PHONE_DISPLAY}}", cfg["phone_display"]).replace("{{LEAD_HOOK_URL}}", lead_hook_url(cfg))
            .replace("{{FORM_LOG_URL}}", form_log_url(cfg)))


from first_screen import sms_link, hero_top_html, why_block_html  # 첫 화면(2026-10-13)
from build_guide import guide_links_html  # "폐차 유형별 안내" 칸 링크(2026-10-14)


SIDO_SHORT = {
    "서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
    "전남광주통합특별시": "전남광주", "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종",
    "경기도": "경기", "강원특별자치도": "강원", "충청북도": "충북", "충청남도": "충남", "전북특별자치도": "전북",
    "경상북도": "경북", "경상남도": "경남", "제주특별자치도": "제주",
}


RENAMED_ON_TEXT = "2026년 7월 1일"  # renamed_on 이 없는 옛 기록용


def is_renamed(r: dict) -> bool:
    return bool(r.get("old_sido") or r.get("old_sigungu") or r.get("old_dong"))


def is_gu_split(r: dict) -> bool:
    """시 안에 구가 새로 생긴 경우(화성시 → 화성시 병점구). 이름이 바뀐 게 아니라 앞에 붙은 것이라 "(옛 …)"을 넣지 않는다."""
    old = r.get("old_sigungu")
    return bool(old and r["sigungu"].startswith(old + " "))


def date_text(iso: str) -> str:
    """'2026-02-01' → '2026년 2월 1일'."""
    y, m, d = iso.split("-")
    return f"{int(y)}년 {int(m)}월 {int(d)}일"


def old_region_name(r: dict) -> str:
    """"(옛 …)" 안에 넣을 옛 이름: 구가 바뀌면 '중구 신포동', 시도만 바뀌면 '광주광역시 동구 계림동'."""
    if r.get("old_sigungu"):
        return f"{r['old_sigungu']} {r['dong']}"
    return " ".join(x for x in (r["old_sido"], r["sigungu"], r["dong"]) if x)


def old_mark(r: dict) -> str:
    """첫 문장·설명문에 한 번 붙는 "(옛 …)". 동 이름이 바뀌면 "(옛 오산동)", 구가 새로 생긴 것뿐이면 붙이지 않는다."""
    if r.get("old_dong"):
        return f"(옛 {r['old_dong']})"
    if is_renamed(r) and not is_gu_split(r):
        return f"(옛 {old_region_name(r)})"
    return ""


def josa(word: str, with_final: str, without_final: str) -> str:
    """앞 낱말 끝 글자의 받침에 맞춰 은/는, 이/가 를 고른다."""
    ch = word[-1]
    if "가" <= ch <= "힣":
        return with_final if (ord(ch) - 0xAC00) % 28 else without_final
    return with_final if ch in "013678" else without_final


def renamed_note(r: dict) -> str:
    """첫 화면 아래 회색 작은 글씨 한 줄. 이름이 바뀌지 않은 지역은 빈 문자열이라 페이지가 그대로다."""
    if not is_renamed(r):
        return ""
    sents = []
    if r.get("old_sido") or r.get("old_sigungu"):
        when = date_text(r["renamed_on"]) if r.get("renamed_on") else RENAMED_ON_TEXT
        if is_gu_split(r):
            new_gu = r["sigungu"][len(r["old_sigungu"]) + 1:]
            sents.append(f"{when}부터 {r['old_sigungu']}에 {new_gu}{josa(new_gu, '이', '가')} 생겨 "
                         f"{r['dong']}{josa(r['dong'], '은', '는')} {r['sigungu']}에 속합니다.")
        else:
            old = " ".join(x for x in (r.get("old_sido") or r["sido"], r.get("old_sigungu") or r["sigungu"], r["dong"]) if x)
            new = " ".join(x for x in (r["sido"], r["sigungu"], r["dong"]) if x)
            sents.append(f"{when}부터 {old}{josa(old, '은', '는')} {new}{josa(new, '이', '가')} 되었습니다.")
    if r.get("old_dong"):
        when = date_text(r["dong_renamed_on"]) if r.get("dong_renamed_on") else RENAMED_ON_TEXT
        sents.append(f"{when}부터 {r['old_dong']}{josa(r['old_dong'], '은', '는')} {r['dong']}{josa(r['dong'], '이', '가')} 되었습니다.")
    text = " ".join(sents) + " 옛 주소로 문의하셔도 됩니다."
    return f'\n<p class="renamed-note" style="margin:10px auto 0;padding:0 18px;max-width:960px;color:#5E6E70;font-size:12px;line-height:1.6">{esc(text)}</p>'


def title_labels(regions: list[dict]) -> dict[str, str]:
    """페이지 제목에 쓸 지역 이름. 겹치지 않을 만큼만 길게 붙인다:
    역삼동 → (동 이름이 겹치면) 강남구 중동 → (구+동도 겹치면) 부산 중구 중앙동1가
    행정구역이 바뀐 지역은 새 이름이 보이도록 늘 시도 줄임 이름부터 붙인다(인천 제물포구 신포동)."""
    dong_counts = Counter(r["dong"] for r in regions)
    pair_counts = Counter((r["sigungu"], r["dong"]) for r in regions)
    labels = {}
    for r in regions:
        if is_renamed(r):
            labels[r["slug"]] = " ".join(x for x in (SIDO_SHORT[r["sido"]], r["sigungu"], r["dong"]) if x)
        elif dong_counts[r["dong"]] == 1:
            labels[r["slug"]] = r["dong"]
        elif pair_counts[(r["sigungu"], r["dong"])] == 1:
            labels[r["slug"]] = f"{r['sigungu'] or r['sido']} {r['dong']}"
        else:
            labels[r["slug"]] = " ".join(x for x in (SIDO_SHORT[r["sido"]], r["sigungu"], r["dong"]) if x)
    return labels


def gu_slug(sido: str, sigungu: str) -> str:
    """구 페이지 파일 이름: 동 페이지 이름의 앞부분과 같은 규칙(서울 종로구 → seoul-jongno, 세종 → sejong).
    이름이 바뀐 구는 새 이름으로 만든다(인천 제물포구 → incheon-jemulpo)."""
    parts = ["gwangju" if sido == "전남광주통합특별시" and sigungu in GWANGJU_GU else SIDO_PREFIX[sido]]
    for tok in sigungu.split():
        parts.append(romanize(tok[:-1] if tok[-1] in "시군구" and len(tok) > 2 else tok))
    return "-".join(p for p in parts if p)


_SHARED_SIGUNGU: set[str] | None = None


def shared_sigungu_names() -> set[str]:
    """전국 법정동 목록에서 두 시도 이상에 있는 시군구 이름(중구·동구·고성군 …). 우리 페이지 수와 상관없이 정해지므로
    구 페이지가 새로 생겨도 이미 있는 구 페이지 주소가 바뀌지 않는다."""
    global _SHARED_SIGUNGU
    if _SHARED_SIGUNGU is None:
        sidos: dict[str, set[str]] = {}
        for row in csv.DictReader(LEGAL_DONG_CSV.open(encoding="utf-8-sig")):
            if row["시군구"]:
                sidos.setdefault(row["시군구"], set()).add(row["시도"])
        _SHARED_SIGUNGU = {name for name, s in sidos.items() if len(s) > 1}
    return _SHARED_SIGUNGU


def gu_file(sido: str, sigungu: str) -> str:
    """구 페이지 파일 이름(한글, 2026-10-01): 종로구-폐차장.html, 용인시-처인구-폐차장.html, 세종-폐차장.html.
    같은 이름의 구가 여러 시도에 있으면 시도 줄임 이름을 앞에 붙인다(부산-중구-폐차장.html).
    gu.json 의 영문 slug 는 데이터 열쇠로 그대로 쓰고, 파일 이름만 이 함수로 정한다."""
    if not sigungu:
        name = SIDO_SHORT[sido]
    elif sigungu in shared_sigungu_names():
        name = f"{SIDO_SHORT[sido]} {sigungu}"
    else:
        name = sigungu
    return name.replace(" ", "-") + "-폐차장.html"


def gu_rel(sido: str, sigungu: str) -> str:
    """sitemap·canonical 에 쓰는 구 페이지 경로(한글은 %인코딩)."""
    return "gu/" + quote(gu_file(sido, sigungu))


# 최종 업데이트 날짜: 그 페이지 내용이 실제로 바뀐 날(한국 시간). 동·구·안내 페이지가 같이 쓴다
KST = timezone(timedelta(hours=9))
UPDATED_MARK = "@@UPDATED_ON@@"
UPDATED_ISO_MARK = "@@UPDATED_ISO@@"
UPDATED_RE = re.compile(r'(<p class="updated">최종 업데이트: )([^<]*)(</p>)')
UPDATED_ISO_RE = re.compile(r'("dateModified": ")(\d{4}-\d{2}-\d{2})(")')


PUBLISHED_MARK = "@@PUBLISHED_ISO@@"
PUBLISHED_RE = re.compile(r'"datePublished": "(\d{4}-\d{2}-\d{2})"')
_FIRST_ADDED: dict[str, str] | None = None


def first_added() -> dict[str, str]:
    """git 기록에서 파일마다 처음 추가된 날(YYYY-MM-DD). 한 번만 읽는다. git 이 없으면 빈 목록."""
    global _FIRST_ADDED
    if _FIRST_ADDED is None:
        import subprocess
        _FIRST_ADDED = {}
        try:
            out = subprocess.run(
                ["git", "-c", "core.quotepath=false", "log", "--no-renames", "--diff-filter=A",
                 "--format=@%ad", "--date=short", "--name-only", "--", "pages", "gu", "si", "guide", "qna"],
                cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            out = ""
        day = ""
        for line in out.splitlines():
            if line.startswith("@"):
                day = line[1:]
            elif line.strip():
                _FIRST_ADDED[line.strip()] = day  # 최신 커밋부터 나오므로 마지막 값이 가장 오래된 날
    return _FIRST_ADDED


def published_date(old_html: str | None, path: Path | None, alt_paths: tuple[str, ...] = ()) -> str:
    """처음 만든 날(datePublished, 2026-10-10): 예전 파일에 적힌 날 → git 에서 처음 추가된 날
    (구 페이지는 예전 영문 주소 파일도 봄, 가장 이른 날) → 오늘(한국 시간). 한 번 적히면 바뀌지 않는다."""
    m = PUBLISHED_RE.search(old_html or "")
    if m:
        return m.group(1)
    rels = [path.relative_to(ROOT).as_posix()] if path else []
    days = [d for d in (first_added().get(x) for x in rels + list(alt_paths)) if d]
    return min(days) if days else datetime.now(KST).date().isoformat()


def with_updated_date(new_html: str, old_html: str | None, keep_dates: bool = False,
                      path: Path | None = None, alt_paths: tuple[str, ...] = ()) -> str:
    """본문(sitemap_lib.content_hash: 제목·H1·본문 글·FAQ·사례 카드·공공정보 표)이 예전 파일과 같으면 예전 날짜를,
    다르면 오늘 날짜를 넣는다(2026-10-20부터. 머리글·길 안내·맨 아래 지역 링크·바닥글·스크립트·CSS·메타 태그만 바뀐
    공통 틀 변경은 날짜를 두고 새 틀은 반영한다). 사이트맵 lastmod 도 같은 해시로 정해 둘이 늘 같다.
    keep_dates(--keep-dates, 오타 수준 수정용)면 본문이 달라도 예전 파일의 날짜를 그대로 쓴다.
    datePublished 자리는 published_date 로 먼저 채운다(path 는 이 페이지 파일)."""
    from sitemap_lib import content_hash
    if PUBLISHED_MARK in new_html:
        new_html = new_html.replace(PUBLISHED_MARK, published_date(old_html, path, alt_paths))
    if old_html and (keep_dates or content_hash(old_html) == content_hash(new_html)):
        on, iso = UPDATED_RE.search(old_html), UPDATED_ISO_RE.search(old_html)
        if on and iso:
            return new_html.replace(UPDATED_MARK, on.group(2)).replace(UPDATED_ISO_MARK, iso.group(2))
    now = datetime.now(KST)
    return (new_html.replace(UPDATED_MARK, f"{now.year}년 {now.month}월 {now.day}일")
            .replace(UPDATED_ISO_MARK, now.date().isoformat()))


def page_jsonld(name: str, url: str) -> str:
    """처음 만든 날(datePublished)과 수정 날짜(dateModified)를 담은 WebPage 구조화 데이터. 날짜 자리는 with_updated_date 가 채운다."""
    return json.dumps({"@context": "https://schema.org", "@type": "WebPage", "name": name, "url": url,
                       "inLanguage": "ko-KR", "datePublished": PUBLISHED_MARK, "dateModified": UPDATED_ISO_MARK},
                      ensure_ascii=False)


BUSINESS_NAME = "폐차119 폐차·수출 비교 상담"


def business_jsonld(area: str, url: str, image: str, phone_disp: str) -> dict:
    """동·구·시 페이지의 업체 구조화 데이터(2026-10-10): LocalBusiness 하위 AutoWrecker 하나.
    사업장 주소가 정해지지 않아 address 는 넣지 않고, 금액 정보라 priceRange 도 넣지 않는다(check_pages.py 가 확인)."""
    return {"@context": "https://schema.org", "@type": "AutoWrecker", "name": BUSINESS_NAME,
            "telephone": "+82-" + phone_disp.lstrip("0"), "areaServed": {"@type": "AdministrativeArea", "name": area},
            "url": url, "image": image}


def tel_text(fragment: str) -> str:
    """본문 글(이미 esc 한 HTML 조각) 속 대표번호 글자를 tel: 링크로(2026-10-22 눈가리개 감사 10번).
    링크 모양이 같아 GA4 call_click(analytics 의 a[href^="tel:"] 클릭 감시)에 그대로 잡힌다. 메타 태그·구조화 데이터에는 쓰지 않는다."""
    cfg = load_json(CONFIG)
    return fragment.replace(cfg["phone_display"], f'<a href="tel:{esc(cfg["phone_tel"])}">{esc(cfg["phone_display"])}</a>')


def sido_link(sido: str, prefix: str = "../") -> str | None:
    """시·도 페이지(/si/, 2026-10-02)가 있으면 그 주소, 없으면 None."""
    from build_si import si_file, si_sidos
    return f"{prefix}si/{si_file(sido)}" if sido in si_sidos() else None


def sido_href(sido: str, prefix: str = "../") -> str:
    """시·도로 가는 링크의 공통 조각(2026-10-22 눈가리개 감사 3번): 시·도 페이지(/si/)가 있으면 그 페이지,
    없고 구 페이지 하나가 곧 시 전체인 곳(세종)은 그 구 페이지, 둘 다 없으면 첫 화면. 첫 화면 #sido 앵커로는 보내지 않는다."""
    href = sido_link(sido, prefix)
    if href:
        return href
    gus = [g for g in load_json(GU_DATA, default=[]) if g["sido"] == sido and (ROOT / "gu" / gu_file(sido, g["sigungu"])).exists()]
    if len(gus) == 1:
        return f"{prefix}gu/{gu_file(sido, gus[0]['sigungu'])}"
    return f"{prefix}index.html"


def area_links_html(regions: list[dict], gu_data: list[dict], prefix: str = "../",
                    here_dong: dict | None = None, here_gu: dict | None = None, here_si: str | None = None,
                    qna_link: bool = False) -> str:
    """모든 페이지 맨 아래 지역 링크 목록(2026-10-01).
    동 페이지: 같은 구의 다른 동 + 그 구·시·도 페이지(시·도 16개 목록은 넣지 않음, 2026-10-10). 구 페이지: 그 시·도 페이지 + 같은 시·도의 다른 구 페이지.
    모든 페이지: 폐차 안내 5장, 동 페이지 빼고 시·도 16개(sido_href: 시·도 페이지, 세종은 구 페이지).
    qna_link(2026-12-15): 안내 글·질문 사전 쪽에서만 "폐차 안내" 줄 끝에 질문 사전 목록 링크 하나(scripts/qna.py)."""
    from build_guide import ALL_GUIDES as GUIDES  # 안내 5장 + 주제 5장(2026-10-14)
    from build_index import SIDO_ORDER
    import build_city
    gu_keys = {(g["sido"], g["sigungu"]) for g in gu_data}
    blocks = []

    def block(title: str, links: list[tuple[str, str]]) -> str:
        items = "".join(f'<a href="{esc(h)}">{esc(lbl)}</a>' for h, lbl in links)
        return f'<h2>{esc(title)}</h2><div class="neighbors">{items}</div>'

    if here_dong:
        r = here_dong
        label = r["sigungu"] or SIDO_SHORT[r["sido"]]
        others = sorted((x for x in regions if x["sido"] == r["sido"] and x["sigungu"] == r["sigungu"] and x["slug"] != r["slug"]),
                        key=lambda x: x["dong"])
        links = [(f'{prefix}pages/{x["slug"]}.html', f'{x["dong"]} 폐차') for x in others]
        if (r["sido"], r["sigungu"]) in gu_keys:
            links.insert(0, (f'{prefix}gu/{gu_file(r["sido"], r["sigungu"])}', f"{label} 전체 폐차 상담"))
        # (시 전체 쪽 링크는 동 쪽에는 넣지 않는다 — 동 쪽 파일이 바뀌면 사람이 올린 커밋에서 "pages/ 가 최신인가" 검사(CI)에 걸리고,
        #  동 쪽은 구 쪽을 거쳐 한 번이면 간다. 구 쪽 맨 아래와 시·도 쪽 구 목록에만 넣는다, 2026-12-30)
        si_href = sido_link(r["sido"], prefix) if r["sigungu"] else None
        if si_href:
            links.insert(0, (si_href, f"{SIDO_SHORT[r['sido']]} 전체 폐차 상담"))
        if links:
            blocks.append(block(f"{label} 다른 동 폐차 상담", links))
    if here_gu:
        g = here_gu
        others = sorted((x for x in gu_data if x["sido"] == g["sido"] and x["slug"] != g["slug"]), key=lambda x: x["sigungu"])
        links = [(f'{prefix}gu/{gu_file(x["sido"], x["sigungu"])}', f'{x["sigungu"] or SIDO_SHORT[x["sido"]]} 폐차') for x in others]
        if (ch := build_city.city_href(g["sido"], g["sigungu"], prefix)):   # 구가 있는 큰 시의 시 전체 쪽(2026-12-30)
            links.insert(0, (ch, f'{g["sigungu"].split()[0]} 전체 폐차 상담'))
        si_href = sido_link(g["sido"], prefix) if g["sigungu"] else None
        if si_href:
            links.insert(0, (si_href, f"{SIDO_SHORT[g['sido']]} 전체 폐차 상담"))
        if links:
            blocks.append(block(f"{SIDO_SHORT[g['sido']]} 다른 시·군·구 폐차 상담", links))
    blocks.append(block("폐차 안내", [(f"{prefix}guide/{x['file']}", x["nav"]) for x in GUIDES]
                        + ([(f"{prefix}qna/index.html", "폐차 질문 사전")] if qna_link else [])))
    if not here_dong:  # 동 페이지는 시·도 목록 없이 바닥글의 "전체 지역 보기" 하나로(2026-10-10)
        blocks.append(block("시·도별 폐차 상담", [(sido_href(s, prefix), SIDO_SHORT[s]) for s in SIDO_ORDER]))
    return ('<nav class="area-links" id="area-links" aria-label="지역·안내 바로가기"><div class="wrap">'
            + "".join(blocks) + "</div></nav>")


def gu_groups(regions: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for r in regions:
        groups.setdefault(gu_slug(r["sido"], r["sigungu"]), []).append(r)
    return groups


def gu_title_names(groups: dict[str, list[dict]]) -> dict[str, str]:
    """구 슬러그 → 제목에 쓸 시군구 이름. 같은 이름의 구(중구·동구 …)가 여러 시도에 있으면 시도 줄임 이름을 붙인다(부산 중구)."""
    names = {slug: rs[0]["sigungu"] or SIDO_SHORT[rs[0]["sido"]] for slug, rs in groups.items()}
    count = Counter(names.values())
    return {slug: nm if count[nm] <= 1 else f"{SIDO_SHORT[groups[slug][0]['sido']]} {nm}" for slug, nm in names.items()}


def breadcrumb(r: dict, gu_pages: set[str]) -> str:
    """첫 화면 위 길 안내: 서울 › 종로구 › 청운동. 구 페이지가 있으면 구 이름에 링크(세종은 시 이름)."""
    g = gu_slug(r["sido"], r["sigungu"])
    gu_label = r["sigungu"] or SIDO_SHORT[r["sido"]]
    gu_html = f'<a href="../gu/{esc(gu_file(r["sido"], r["sigungu"]))}">{esc(gu_label)}</a>' if g in gu_pages else esc(gu_label)
    si_href = sido_link(r["sido"]) if r["sigungu"] else None
    si_html = f'<a href="{esc(si_href)}">{esc(SIDO_SHORT[r["sido"]])}</a>' if si_href else esc(SIDO_SHORT[r["sido"]])
    items = ([si_html] if r["sigungu"] else []) + [gu_html, esc(r["dong"])]
    return '<nav class="crumbs" aria-label="지역 경로">' + " › ".join(items) + "</nav>"


def parts_range(parts: list[str]) -> str:
    """["종로1가", …, "종로6가"] → "종로1가~6가" (번호가 이어지지 않으면 쉼표로 나열)."""
    nums = [re.search(r"(\d+)가$", p) for p in parts]
    if parts and all(nums):
        base = re.sub(r"\d+가$", "", parts[0])
        ns = [int(m.group(1)) for m in nums]
        if all(re.sub(r"\d+가$", "", p) == base for p in parts) and ns == list(range(ns[0], ns[0] + len(ns))):
            return f"{base}{ns[0]}가~{ns[-1]}가"
    return ", ".join(parts)


def render(r: dict, regions: list[dict], cfg: dict, cases: list[dict], template: str, labels: dict, page_map: dict,
           combo: tuple[int, int, int] = (0, 0, 0), gu_pages: set[str] = frozenset(), gu_data: list[dict] = ()) -> str:
    full = " ".join(x for x in (r["sido"], r["sigungu"], r["dong"]) if x)
    sigungu_dong = " ".join(x for x in (r["sigungu"], r["dong"]) if x)
    title_region = labels[r["slug"]]
    base = cfg["site_base_url"].rstrip("/")
    phone_tel, phone_disp = cfg["phone_tel"], cfg["phone_display"]

    hours = (f"<p>전화·문자·폼 모두 {esc(cfg['reply_hours'])}엔 10분 안에 연락드립니다. "  # 2026-10-28 10분 회신
             "그 밖 시간에 남기신 것은 다음 날 아침 7시 넘어 바로 연락드립니다.</p>") if cfg.get("reply_hours") else "<p>지금 전화 주시면 순서대로 연결됩니다. 통화가 어려우면 견적 폼으로 남겨주세요.</p>"


    # 지역 FAQ
    local_faqs = pick_local_faqs(r)
    local_faq_html = "".join(
        f"<details><summary>{esc(q)}</summary><p>{tel_text(esc(a))}</p></details>" for q, a in local_faqs
    )
    # 공통 문장은 여러 벌 중 이 페이지에 배정된 조합(소개, FAQ, 마무리)을 쓴다 (scripts/variants.py)
    intro, closing = V.DONG_INTRO[combo[0]], V.DONG_CLOSING[combo[2]]
    # 공통 질문 4개 + 실제 통화 FAQ 풀에서 이 페이지 몫 3개(2026-10-03)
    # 맨 위는 안심 FAQ(2026-10-16) → 공통 질문 4개 → 실제 통화 FAQ 풀에서 이 페이지 몫 3개(2026-10-03)
    common_faqs = ([V.far_faq(title_region if is_renamed(r) else r["dong"])]
                   + list(zip(V.COMMON_FAQ_QUESTIONS, V.DONG_FAQ[combo[1]])) + V.call_faqs(r["slug"], 3))
    common_faq_html = "\n      ".join(f"<details><summary>{esc(q)}</summary><p>{tel_text(esc(a))}</p></details>" for q, a in common_faqs)
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in common_faqs + local_faqs
        ],
    }

    # 사례
    c_title, c_sub, picked = cases_for(r, cases, page_map)
    cases_html = case_cards_html(picked)

    # 제목 틀 하나로 고정 (2026-10-01, docs/roadmap.md 1-2절)
    meta_title = f"{title_region} 폐차장 · 폐차 | 폐차 보상금 vs 수출 비교, 출장 견인 상담 · {phone_disp}"
    canonical = f"{base}/pages/{r['slug']}.html"
    mark = old_mark(r)
    hero_sub = f"{title_region}{mark} {intro['hero']}" if mark else intro["hero"]
    lm_html = f'<span class="landmark">{esc(r["landmark_name"])}</span>'
    # 이름 뒤 조사는 글자로 고르고, 랜드마크 이름만 강조 표시로 바꿔 끼운다
    # (fill 에 lm 을 넘기면 자리표시 글자로 조사를 골라 버리므로 {lm} 은 남겨 두고 실제 이름의 받침으로 고른다)
    lead = V.fill(intro["lead"], dong=r["dong"])
    for pair, (a, b) in (("{을를}", ("을", "를")), ("{이가}", ("이", "가")), ("{은는}", ("은", "는"))):
        lead = lead.replace("{lm}" + pair, "\x00" + V.josa(r["landmark_name"], a, b))
    lead = lead.replace("{lm}", "\x00")
    lead = esc(lead).replace("\x00", lm_html)
    if not r["landmark_name"]:  # 동 안에서 확인된 장소가 없어 랜드마크를 비워 둔 동(사실 확인 보류)은 첫 문장 없이 설명만 쓴다
        lead = ""
    desc_html = esc(r["landmark_desc"])
    # "교동은 강릉역 인근 지역으로, 교동은 …"처럼 한 문장에 같은 동이 주어로 두 번 붙는 것 막기(2026-10-22 눈가리개 감사 2번).
    # landmark_desc 는 구 페이지 동 목록에도 첫 문장 그대로 쓰는 독립 문장이라 데이터는 두고, 이어 붙이는 자리에서
    # 설명이 이미 "{동}은/는 …"으로 시작하면 "{동}은 {랜드마크} 인근 지역으로, " 첫마디를 빼고 설명 안의 랜드마크를 강조한다
    first_sent = re.split(r"(?<=다\.)\s+", r["landmark_desc"], maxsplit=1)[0]
    subj = re.search(rf"{re.escape(r['dong'])}(은|는|에는) ", first_sent) if r["dong"] else None
    if lead and subj and intro["lead"].startswith("{dong}{은는} {lm} 인근 지역으로"):
        if r["landmark_name"] in r["landmark_desc"]:
            lead, desc_html = "", desc_html.replace(esc(r["landmark_name"]), lm_html, 1)
        elif subj.start() == 0:
            desc_html = esc(r["landmark_desc"][subj.end():])
    parts = r.get("dong_parts") or []
    parts_note = (f'<p style="color:#5E6E70;font-size:14px">이 페이지는 {esc(parts_range(parts))}를 함께 안내합니다.</p>'
                  if parts else "")
    meta_desc = (
        f"{full}{mark} 폐차 전에 폐차 보상금과 수출 시세를 함께 비교해 드립니다. 압류·서류 없음도 상담 가능, "
        f"당일 접수, 견인비 따로 없음. {r['landmark_name'] or r['dong']} 근처도 차 있는 자리로 갑니다. 전화 {phone_disp}"  # 2026-10-25 설명글만, 2026-10-28 '출장' 뺌
    )

    values = {
        "ANALYTICS_BODY": analytics.body_end_html(cfg),
        "ANALYTICS": analytics.head_html(cfg, "dong", analytics.region_name(SIDO_SHORT[r["sido"]], r["sigungu"], r["dong"])),
        "META_TITLE": esc(meta_title),
        "SITE_NAME": esc(cfg["site_name"]),
        "TOW_NOTE": esc(V.TOW_NOTE[combo[1]]),
        "META_DESC": esc(meta_desc),
        "CANONICAL": canonical,
        "FAQ_JSONLD": json.dumps(faq_ld, ensure_ascii=False),
        "PAGE_JSONLD": page_jsonld(meta_title, canonical),
        "BIZ_JSONLD": json.dumps(business_jsonld(full, canonical, og_image.url(r["slug"], base), phone_disp), ensure_ascii=False),
        "UPDATED_ON": UPDATED_MARK,
        "SIGUNGU_DONG": esc(sigungu_dong),
        "DONG": esc(r["dong"]),
        "H1_REGION": esc(title_region if is_renamed(r) else r["dong"]),
        "HERO_SUB": esc(hero_sub),
        "RENAMED_NOTE": renamed_note(r),
        "BREADCRUMB": breadcrumb(r, gu_pages),
        "LOCAL_SEC_SUB": esc(V.fill(intro["sec"], full=full)),
        "LANDMARK_LEAD": lead,
        "PARTS_NOTE": parts_note,
        "VISIT_TEXT": esc(intro["visit"]),
        "COMMON_FAQ_HTML": common_faq_html,
        "PARTNER_TEXT": esc(V.fill(closing["partner"], dong=r["dong"])),
        "CLOSING_H2": esc(V.fill(closing["h2"], dong=r["dong"])).replace("&lt;br&gt;", "<br>"),
        "CLOSING_LEAD": esc(closing["lead"]),
        "LANDMARK_NAME": esc(r["landmark_name"]),
        "LANDMARK_DESC": desc_html,
        "SERVICE_INTRO": esc(r["service_intro"]),
        "PHONE_TEL": phone_tel,
        "PHONE_DISPLAY": phone_disp,
        "LEAD_HOOK_URL": lead_hook_url(cfg),
        "FORM_LOG_URL": form_log_url(cfg),
        "HOURS_HTML": hours,
        **form_parts(cfg, " ".join(x for x in (SIDO_SHORT[r["sido"]], r["sigungu"], r["dong"]) if x), full, canonical, meta_title),
        **contact_parts(cfg, r["dong"]),
        "LOCAL_FAQ_HTML": local_faq_html,
        "TYPE_LINKS": guide_links_html(),  # 안내·주제 페이지 10장(2026-10-14)
        "HERO_TOP": hero_top_html(cfg, title_region if is_renamed(r) else r["dong"],
                                  form_parts(cfg, " ".join(x for x in (SIDO_SHORT[r["sido"]], r["sigungu"], r["dong"]) if x), full, canonical, meta_title),
                                  crumb=breadcrumb(r, gu_pages), updated=UPDATED_MARK),
        "WHY_BLOCK": why_block_html(f"{sigungu_dong} 폐차 상담 · 당일 접수", hero_sub, cfg,
                                    title_region if is_renamed(r) else r["dong"]),  # 출구 두 줄 문자 주소(2026-11-19)
        "AREA_LINKS": area_links_html(regions, list(gu_data), here_dong=r),
        "CASES_TITLE": esc(c_title),
        "CASES_SUB": esc(c_sub),
        "CASES_HTML": cases_html,
        # 반응 온 동 페이지(data/dong_boost.json)에만 그 시·군의 최근 진행한 차·손님 후기(2026-11-05)
        "PROOF_HTML": proof_blocks.dong_html(r),
        "CASE_PHOTOS_HTML": region_photos_html(region_photos(cases, r["sido"], r["sigungu"], r["dong"], picked)),
        "YOUTUBE_URL": esc(cfg["youtube_url"]),
        "BLOG_URL": esc(cfg["blog_url"]),
        # 대표 이미지(og:image, 2026-10-10): og/<slug>.png, 동 이름 + 대표번호
        **og_image.parts(r["slug"], r["dong"] or title_region, base, phone_disp),
        "OG_IMG_HTML": "",  # 사례 칸 옆에는 실제 사례 사진만, 없으면 비움(2026-10-22 눈가리개 감사 5번, og:image 태그는 그대로)
    }

    cleaned = LEADING_COMMENT_RE.sub("<!DOCTYPE html>", template, count=1)

    def sub(m: re.Match) -> str:
        key = m.group(1)
        if key not in values:
            raise KeyError(f"템플릿 자리 {key} 에 대응하는 값이 없습니다")
        return values[key]

    return re.sub(r"\{\{(\w+)\}\}", sub, cleaned)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="쉼표로 구분한 슬러그 목록")
    ap.add_argument("--keep-dates", action="store_true", help="동·구·시 페이지 최종 업데이트·dateModified 를 예전 날짜 그대로 둠(오타 수준 수정용)")
    args = ap.parse_args()

    regions = load_json(REGIONS)
    cfg = load_json(CONFIG)
    cases = load_json(CASES_INDEX, default=[])
    template = TEMPLATE.read_text(encoding="utf-8")
    OUT.mkdir(exist_ok=True)

    labels = title_labels(regions)
    page_map = case_page_map(regions, cases, int(cfg.get("cases_extra_pages_per_case", 5)))
    groups = gu_groups(regions)
    # 문장 묶음 번호 못 박음(2026-12-24, data/dong_variant_pins.json — 같은 구에 새 동이 생겨도 기존 동 페이지 글이 안 바뀌게)
    pin_file = ROOT / "data" / "dong_variant_pins.json"
    dong_pins = json.loads(pin_file.read_text(encoding="utf-8")).get("pins", {}) if pin_file.exists() else {}
    combos = V.assign_combos({g: [r["slug"] for r in rs] for g, rs in groups.items()}, dong_pins)
    gu_data = load_json(GU_DATA, default=[])
    gu_pages = {g["slug"] for g in gu_data}

    targets = regions
    if args.only:
        wanted = {s.strip() for s in args.only.split(",") if s.strip()}
        targets = [r for r in regions if r["slug"] in wanted]
        missing = wanted - {r["slug"] for r in targets}
        if missing:
            raise SystemExit(f"regions.json 에 없는 슬러그: {sorted(missing)}")

    changed, created = [], []
    for r in targets:
        out_path = OUT / f"{r['slug']}.html"
        old_text = out_path.read_text(encoding="utf-8") if out_path.exists() else None
        html_text = with_updated_date(
            render(r, regions, cfg, cases, template, labels, page_map, combos[r["slug"]], gu_pages, gu_data), old_text,
            keep_dates=args.keep_dates, path=out_path)
        if old_text != html_text:
            out_path.write_text(html_text, encoding="utf-8")
            changed.append(r["slug"])
            if old_text is None:
                created.append(r["slug"])
            print(f"렌더링: pages/{r['slug']}.html")

    # 구 페이지(/gu/)는 동 페이지 목록에 따라 달라지므로 늘 함께 다시 만든다
    from build_gu import render_all as render_gu
    gu_changed, gu_dropped = render_gu(regions, cfg, gu_data, groups, cases, keep_dates=args.keep_dates)

    # 시·도 페이지(/si/, 2026-10-02): 그 시·도의 구 페이지를 모아 잇는다
    from build_si import render_all as render_si
    si_changed = render_si(regions, cfg, gu_data, cases, keep_dates=args.keep_dates)

    # 시 전체 쪽(si/<시>-폐차장.html, 2026-12-30): 구가 있는 큰 시의 구 쪽을 모아 잇는다(scripts/build_city.py, data/city.json)
    from build_city import render_all as render_city
    si_changed += render_city(regions, cfg, gu_data, cases, keep_dates=args.keep_dates)

    # 공통 안내 페이지(/guide/, 2026-10-01)
    from build_guide import render_all as render_guides
    guide_changed = render_guides(regions, cfg, gu_data, keep_dates=args.keep_dates)

    # 폐차 질문 사전(/qna/, 2026-12-15): 공개한 쪽과 목록 쪽(scripts/qna.py, 규칙 docs/qna-rules.md)
    from qna import render_all as render_qna
    guide_changed += render_qna(regions, cfg, gu_data, keep_dates=args.keep_dates)

    # 사례 페이지(/cases/)도 동·구 페이지 목록에 따라 "○○동 상담 페이지"·"○○구 상담 페이지" 버튼이 달라지므로 함께 다시 만든다
    from build_cases import render_all_cases
    case_changed = render_all_cases(regions, cfg)

    # 사이트맵 인덱스와 나눈 파일을 통째로 다시 만든다(2026-10-20, sitemap_lib.py). lastmod 는 본문 해시가 바뀐 페이지만
    # 오늘로(--keep-dates 면 해시만 새로 적고 날짜는 그대로). 자동 이동 페이지(gu_dropped 의 옛 영문 주소)는 저절로 빠진다
    counts = write_sitemaps(ROOT, keep_dates=args.keep_dates)
    print(f"완료: {len(targets)}개 중 {len(changed)}개 페이지 변경, 구 페이지 {len(gu_changed)}개, 시·도 페이지 {len(si_changed)}개 변경, "
          f"안내 페이지 {len(guide_changed)}개 변경, 사이트맵 {sum(counts.values())}개 주소("
          + ", ".join(f"{k} {v}" for k, v in counts.items()) + ")")


if __name__ == "__main__":
    main()
