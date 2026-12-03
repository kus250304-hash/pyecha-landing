"""
cases/input/ 에 올린 사례 폴더(사진 + 메모.txt)를 읽어 사례 페이지를 만들고 지역 페이지에 연결한다.

사용법
  python3 scripts/build_cases.py
  python3 scripts/build_cases.py <폴더 이름> …   ← cases/input 안의 그 폴더만

한 사례 = 폴더 하나
  cases/input/2026-09-24-역삼동-그랜저/
    메모.txt          ← 지역·차종·연식·시동 (또는 지역·차종·상황·처리). 형식은 cases/input/README.md
    1.jpg 2.jpg …     ← 번호판·얼굴·서류를 가린 사진 (6장까지)

하는 일
  1. 메모를 읽는다. 금액·시세·결과 약속·수출 단정 표현이나 고객 정보(전화번호·차량번호·상세 주소)가 있으면
     그 사례는 건너뛰고 이유를 출력한다.
  2. 사진을 cases/images/<slug>-N.jpg 로 복사한다 (긴 변 1200px, EXIF·GPS·XMP 를 전부 지운 새 파일).
  3. templates/case.html 로 cases/<slug>.html 을 만들고 cases/index.json 맨 앞에 등록한다.
  4. 처리한 폴더는 cases/done/ 으로 옮긴다.
  5. 지역 페이지를 전부 다시 렌더링해 사례 카드를 반영하고, sitemap 을 갱신하고, check_pages 를 돌린다.

사례 페이지는 build_site.py 가 돌 때마다 render_all_cases() 로 다시 만든다. 그래서 사례를 만든 뒤에
그 동 페이지가 새로 생겨도 사례 페이지의 "○○동 폐차 상담 페이지" 버튼이 자동으로 연결된다.

PC 에서 원본 폴더를 골라 가리고 올리는 단계는 scripts/pc_cases.py (docs/pc-case-import-prompt.md).
"""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_site import contact_parts, esc, load_json
import case_story
from pick_next_regions import make_slug
from sitemap_lib import update_sitemap

ROOT = Path(__file__).resolve().parent.parent
INPUT_DIR = ROOT / "cases" / "input"
DONE_DIR = ROOT / "cases" / "done"
IMAGES_DIR = ROOT / "cases" / "images"
INDEX_PATH = ROOT / "cases" / "index.json"
TEMPLATE_PATH = ROOT / "templates" / "case.html"
CSV_PATH = ROOT / "data" / "legal_dong_list.csv"
REGIONS_PATH = ROOT / "data" / "regions.json"
CONFIG_PATH = ROOT / "data" / "site_config.json"
# 사례 글 고침 통로(2026-10-23): [{"slug": "case-…" 또는 "folder": "<cases/input 폴더 이름>", "memo": {"걱정": "…"}, "confirmed": "…"}]
# memo 에는 case_story.STORY_KEYS 칸만 받는다. build_cases.py 가 돌 때마다 적용한다(slug 는 이미 만든 사례, folder 는 올라온 폴더)
TEXT_FIXES = ROOT / "data" / "case_text_fixes.json"
# 3주 실험(2026-10-27~11-17, docs/weekly-rank-log.md): 기간 중 B 지역 새 사례는 붙이지 않고 cases/input 에서 기다린다
EXPERIMENT_AB = ROOT / "data" / "experiment_ab.json"
KST = timezone(timedelta(hours=9))
SCRIPTS = ROOT / "scripts"

MEMO_NAMES = ("메모.txt", "memo.txt")
MAX_PHOTOS = 6
# 메모 칸 이름 → 표준 이름. 여기 없는 칸(고객명·연락처 등)은 읽지 않고 버린다.
KEY_ALIASES = {
    "지역": "지역", "차종": "차종", "연식": "연식", "날짜": "날짜",
    "시동": "시동", "시동여부": "시동",
    "운행": "운행", "운행여부": "운행", "운행가능여부": "운행",
    "상황": "상황", "처리": "처리",
    "진행": "진행", "실제진행": "진행", "진행방식": "진행",
    "결과": "결과", "한마디": "한마디",
    "youtube": "youtube", "유튜브": "youtube",  # 여러 줄 가능: "youtube: <주소> <짧은 설명>"
    # 사례 글 틀 v2(2026-10-23, 모두 선택): 뜻과 규칙은 scripts/case_story.py 맨 위
    "걱정": "걱정", "확인": "확인", "고른쪽": "고른쪽", "이유": "이유",
    "문의일": "문의일", "인수일": "인수일", "말소일": "말소일", "끝한줄": "끝한줄", "제목꼬리": "제목꼬리",
    # 사진 붙이기(2026-11-20): 이 칸이 있는 폴더는 새 사례가 아니라 그 사례(slug)에 사진만 이어 붙인다(attach_photos)
    "붙일사례": "붙일사례",
}
# 둘 중 한 형식이 다 있어야 한다: PC 원본 메모 형식 / 예전 직접 작성 형식
REQUIRED_SETS = (("지역", "차종", "연식", "시동"), ("지역", "차종", "상황", "처리"))
# 이 칸들의 괄호 "(등록증)", "(사진)" 은 출처 표시라서 읽을 때 지운다
SOURCE_NOTE_KEYS = ("지역", "차종", "연식")
SOURCE_NOTE_RE = re.compile(r"[(（\[][^)）\]]*[)）\]]")
# 상황 칸 → 페이지 문구. "" 은 페이지에 쓰지 않는다. 여기 없는 값은 짧으면 "문의 내용" 으로 쓴다
SITUATION_TEXT = {
    "일반폐차": "",
    "차령초과말소": "차령초과말소로 처리",
    "조기폐차": "조기폐차로 진행",
    "수출": "수출 쪽과 비교해 진행",
}
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp"}
# 유튜브 영상(2026-10-08): youtu.be/ID, youtube.com/shorts/ID, youtube.com/watch?v=ID, youtube.com/embed/ID
YOUTUBE_RE = re.compile(r"https?://(?:www\.|m\.)?(?:youtu\.be/|youtube\.com/(?:shorts/|embed/|watch\?(?:[^\s]*&)?v=))([A-Za-z0-9_-]{11})\S*")
MONEY_RE = re.compile(r"\d[\d,.]*\s*(원|만원|만 원|천원|억)|₩|시세|견적가|매입가|매입 가격|보상금\s*\d")
PROMISE_RE = re.compile(r"보장|무조건|100%|1위|최저가")
# 이 차가 수출이 된다/안 된다는 단정. 사례 글에는 방식 비교만 쓴다.
# 2026-11-24: "안 됩니다"·"안됐어요" 꼴(됩·됐)이 빠져 있어 더함 — "수출이 안 됩니다"가 그대로 통과하던 구멍
# 2026-12-03: "수출이 나가지 않는 차"·"수출이 안 나가는" 꼴을 더함 — PC 가 올린 사례 메모의 "○○는 수출이 나가지 않는 차라"가 그대로 통과함
EXPORT_CLAIM_RE = re.compile(r"수출\s*(이|은|는|로|으로)?\s*(불가|안\s*(됨|됩|돼|됐|되|된|가|간|감|나가|나간|나갑)|못|가능|됨|돼요|됩니다|된다|간다|갑니다|나감|나간"
                             r"|나가지\s*(않|못))")
# 고객 정보: 휴대폰·전화번호, 차량번호, 상세 주소(번지·동호수·도로명 번호)
CUSTOMER_RE = re.compile(
    r"01[016789][-.\s]?\d{3,4}[-.\s]?\d{4}|0\d{1,2}-\d{3,4}-\d{4}"
    r"|(?<!\d)\d{2,3}\s?[가-힣]\s?\d{4}(?!\d)"
    r"|\d+\s*번지|\d+\s*동\s*\d+\s*호"
    r"|[가-힣\d]+(로|길)\s?\d+(-\d+)?(?!\d|-\d|\s*(층|년|개|대|시|분|일|주|달|건|번|장|명|km|킬로))"
)
LEADING_COMMENT_RE = re.compile(r"<!DOCTYPE html>\s*<!--.*?-->", re.DOTALL)

SIDO_ALIASES = {
    "서울": "서울특별시", "서울시": "서울특별시", "부산": "부산광역시", "부산시": "부산광역시",
    "대구": "대구광역시", "대구시": "대구광역시", "인천": "인천광역시", "인천시": "인천광역시",
    "대전": "대전광역시", "대전시": "대전광역시", "울산": "울산광역시", "울산시": "울산광역시",
    "세종": "세종특별자치시", "세종시": "세종특별자치시",
    "경기": "경기도", "강원": "강원특별자치도", "강원도": "강원특별자치도",
    "충북": "충청북도", "충남": "충청남도",
    "전북": "전북특별자치도", "전라북도": "전북특별자치도",
    "경북": "경상북도", "경남": "경상남도",
    "제주": "제주특별자치도", "제주도": "제주특별자치도",
    # 2026-07-01 통합: 옛 광주광역시·전라남도
    "광주": "전남광주통합특별시", "광주시": "전남광주통합특별시", "광주광역시": "전남광주통합특별시",
    "전남": "전남광주통합특별시", "전라남도": "전남광주통합특별시", "전남광주": "전남광주통합특별시",
}
# 행정구역 개편으로 사라진 구 이름. 옛 메모에 있어도 무시하고 동 이름으로 찾는다(찾은 결과가 하나일 때만).
OLD_SIGUNGU = {"중구", "동구", "서구"}


def read_text_any(p: Path) -> str:
    """카카오톡으로 받은 메모는 UTF-8 이 아닐 수 있다(윈도우 메모장 CP949)."""
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "cp949", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def parse_memo(text: str) -> dict:
    data: dict[str, str] = {}
    key = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^([가-힣A-Za-z ]{1,12}?)\s*[:：]\s*(.*)$", line)
        if m:
            key = KEY_ALIASES.get(m.group(1).replace(" ", ""))  # 모르는 칸이면 None → 그 줄과 이어지는 줄은 버린다
            if key == "youtube":  # 영상은 여러 줄을 모은다(줄마다 하나)
                data[key] = (data.get(key, "") + "\n" + m.group(2).strip()).strip()
                key = None
            elif key:
                data[key] = m.group(2).strip()
        elif key:
            data[key] = (data[key] + " " + line).strip()  # 여러 줄로 쓴 값은 이어 붙인다
    # 지역·차종·연식 끝의 "(등록증)", "(사진)" 같은 괄호는 출처 표시일 뿐이므로 지우고 읽는다
    for k in SOURCE_NOTE_KEYS:
        if k in data:
            data[k] = re.sub(r"\s+", " ", SOURCE_NOTE_RE.sub(" ", data[k])).strip()
    return {k: v for k, v in data.items() if v}


def load_csv_rows() -> list[dict]:
    return [
        {"sido": r["시도"], "sigungu": r["시군구"], "dong": r["읍면동"]}
        for r in csv.DictReader(CSV_PATH.open(encoding="utf-8-sig"))
    ]


def _narrow(cands: list[dict], tokens: list[str], last: str) -> tuple[list[dict] | None, str]:
    """시도·시군구 낱말로 후보를 좁힌다. 시군구 이름을 먼저 본다(경기 '광주시'가 시도 줄임 '광주시'로 읽히지 않게)."""
    for t in tokens:
        f = [r for r in cands if t in r["sigungu"].split()]
        if not f and (t in SIDO_ALIASES or t in {r["sido"] for r in cands}):
            f = [r for r in cands if r["sido"] == SIDO_ALIASES.get(t, t)]
        if f:
            cands = f
        elif t not in OLD_SIGUNGU:
            return None, f"'{t}' 과 '{last}' 이 함께 있는 곳이 법정동 목록에 없습니다"
    return cands, ""


def _where(cands: list[dict]) -> str:
    return ", ".join(" ".join(x for x in (r["sido"], r["sigungu"], r["dong"]) if x) for r in cands[:5])


def resolve_region(text: str, rows: list[dict]) -> tuple[dict | None, str]:
    """'용인시 처인구 모현읍', '경기 용인시 처인구 모현읍', '서울특별시 강남구 역삼동' 같은 지역 글을
    법정동 목록의 한 줄로 바꾼다. (결과, 문제 설명) — 결과가 None 이면 설명이 이유.
    동 없이 시·군·구까지만 있으면('충주시', '대구 중구') 그 시군구가 한 곳으로 정해질 때 dong 이 "" 인 결과를 돌려준다
    (구 페이지에만 붙는 사례, 2026-10-02). 시·도까지만 있거나('서울') 여러 구와 맞으면('수원시') None."""
    tokens = re.sub(r"[,()]", " ", text).split()
    if not tokens:
        return None, "지역이 비어 있습니다"
    dong = tokens[-1]
    cands = [r for r in rows if r["dong"] == dong]
    if not cands and dong.endswith("면"):  # 면 → 읍 승격(예: 모현면 → 모현읍)
        cands = [r for r in rows if r["dong"] == dong[:-1] + "읍"]
    if cands:
        cands, why = _narrow(cands, tokens[:-1], dong)
        if cands is None:
            return None, why
        if len(cands) > 1:
            return None, f"'{text}' 이 여러 곳과 맞습니다({_where(cands)}). 시도·시군구를 더 적어 주세요"
        return cands[0], ""
    # 동이 없는 지역: 시·군·구 단위로 찾는다
    gus = list({(r["sido"], r["sigungu"]): {"sido": r["sido"], "sigungu": r["sigungu"], "dong": ""} for r in rows}.values())
    sido_only = all(t in SIDO_ALIASES or t in {g["sido"] for g in gus} for t in tokens)
    if sido_only:
        sidos = {SIDO_ALIASES.get(t, t) for t in tokens}
        if sidos == {"세종특별자치시"}:  # 세종은 시군구가 없어 시 전체가 구 페이지 하나
            return {"sido": "세종특별자치시", "sigungu": "", "dong": ""}, ""
        return None, f"지역이 시·도('{text}')까지만 있어 시·군·구를 정할 수 없습니다"
    if not any(dong in g["sigungu"].split() for g in gus):
        return None, f"법정동 목록에 '{dong}' 이 없습니다"
    cands, why = _narrow(gus, tokens, dong)
    if cands is None:
        return None, why
    if len(cands) > 1:
        return None, f"'{text}' 이 여러 시·군·구와 맞습니다({_where(cands)}). 시도·구 이름을 더 적어 주세요"
    return cands[0], ""


def year_of(v: str) -> str:
    if m := re.search(r"(19|20)\d{2}", v):
        return m.group(0)
    if m := re.search(r"(?<!\d)(\d{2})\s*년", v):
        yy = int(m.group(1))
        return str(2000 + yy if yy <= date.today().year % 100 else 1900 + yy)
    return ""


def start_state(v: str) -> str:
    """시동 칸 → '걸림' / '안 걸림' / '' (알 수 없음)"""
    s = v.replace(" ", "")
    if re.search(r"안|불|않|X|x|×|NO|no|불량|꺼짐", s):
        return "안 걸림"
    if re.search(r"됨|된다|가능|걸림|O|o|○|양호|정상|YES|yes|ok|OK", s):
        return "걸림"
    return ""


def drive_state(v: str) -> str:
    s = v.replace(" ", "")
    if not s:
        return ""
    if re.search(r"확인|모름|미정|\?", s):
        return "현장 확인 필요"
    if re.search(r"불|안|못|X|x|×", s):
        return "운행 어려움"
    if re.search(r"가능|됨|O|o|○|양호", s):
        return "운행 가능"
    return ""


def clean_car(v: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\s*[(\[][^)\]]*[)\]]", "", v)).strip()


def parse_videos(value: str) -> tuple[list[dict], str]:
    """메모의 youtube 줄들 → [{"id", "url", "label", "short"}]. 주소를 못 읽으면 ([], 이유)."""
    videos = []
    for line in (value or "").splitlines():
        line = line.strip()
        if not line:
            continue
        m = YOUTUBE_RE.search(line)
        if not m:
            return [], f"유튜브 주소를 읽을 수 없습니다: '{line[:60]}'"
        label = (line[:m.start()] + line[m.end():]).strip(" -–—:()（）")
        videos.append({"id": m.group(1), "url": m.group(0), "label": label, "short": "/shorts/" in m.group(0)})
    return videos, ""


def compose(memo: dict) -> tuple[dict | None, str]:
    """메모 → 사례 글 조각. (결과, 이유) — 결과가 None 이면 이유가 건너뛴 까닭."""
    if not any(all(memo.get(k) for k in s) for s in REQUIRED_SETS):
        need = " / ".join("·".join(s) for s in REQUIRED_SETS)
        return None, f"메모에 필수 항목이 없습니다(둘 중 하나가 다 있어야 함: {need})"
    car = clean_car(memo["차종"])
    if not car:
        return None, "차종이 비어 있습니다"
    facts: list[tuple[str, str]] = [("차종", car)]
    year = ""
    if memo.get("연식"):
        year = year_of(memo["연식"])
        if not year:
            return None, f"연식 '{memo['연식']}' 을 읽을 수 없습니다(예: 2008)"
        facts.append(("연식", f"{year}년식"))
    start = ""
    if memo.get("시동"):
        start = start_state(memo["시동"])
        if not start:
            return None, f"시동 '{memo['시동']}' 을 읽을 수 없습니다(예: 시동됨 / 시동안됨)"
        facts.append(("시동", start))
    drive = drive_state(memo.get("운행", ""))
    if drive:
        facts.append(("운행", {"운행 가능": "가능", "운행 어려움": "어려움"}.get(drive, drive)))
    kind, kind_text = memo.get("상황", ""), None
    for word, text in SITUATION_TEXT.items():
        if word in kind.replace(" ", ""):
            kind, kind_text = "", text  # 정해 둔 상황은 정해 둔 문구로만 쓴다("일반폐차"는 쓰지 않음)
            break
    if kind_text:
        facts.append(("진행 내용", kind_text))
    short_kind = kind if kind and len(kind) <= 15 else ""
    if short_kind:
        facts.append(("문의 내용", short_kind))
    # '실제 진행'·'비고' 칸은 글에 쓰지 않는다: "이 차는 수출된다/안 된다"는 단정으로 읽히기 때문

    car_full = f"{year}년식 {car}" if year else car
    parts = [f"{car_full} 차량"]
    if start:
        parts.append("시동은 걸리는 상태였습니다." if start == "걸림" else "시동이 걸리지 않는 상태였습니다.")
    situation = (parts[0] + "으로, " + parts[1]) if len(parts) > 1 else parts[0] + "입니다."
    if drive == "현장 확인 필요":
        situation += " 운행 가능 여부는 현장에서 확인이 필요했습니다."
    elif drive == "운행 어려움":
        situation += " 운행은 어려운 상태였습니다."
    elif drive == "운행 가능":
        situation += " 운행은 가능한 상태였습니다."
    if kind and not short_kind:
        situation = kind if not memo.get("연식") else situation + " " + kind

    # 처리 칸이 없으면 비워 둔다(예전의 공통 진행 문장은 더 쓰지 않음, 2026-10-23)
    method = memo.get("처리", "")

    videos, why = parse_videos(memo.get("youtube", ""))
    if why:
        return None, why
    story, why, notes = case_story.build_story(memo, banned_text)
    if story is None:
        return None, why
    out = {
        "car": car_full, "facts": facts, "situation": situation, "method": method,
        "result": memo.get("결과", ""), "quote": memo.get("한마디", ""), "videos": videos,
        "story": story, "story_notes": notes,
    }
    text = " ".join([out["situation"], out["method"], out["result"], out["quote"]] + [v for _, v in facts]
                    + [v["label"] for v in videos])
    why = banned_text(text)
    return (None, why) if why else (out, "")


def banned_text(text: str) -> str:
    """사례 글(메모·대본)에 쓰면 안 되는 표현이 있으면 그 이유, 없으면 ""."""
    if m := MONEY_RE.search(text):
        return f"금액·시세 표현 '{m.group(0)}' 이 있습니다. 메모에서 금액을 빼 주세요"
    if m := PROMISE_RE.search(text):
        return f"결과를 약속하는 표현 '{m.group(0)}' 이 있습니다"
    if m := EXPORT_CLAIM_RE.search(text):
        return f"수출이 된다/안 된다는 단정 '{m.group(0)}' 이 있습니다"
    if m := CUSTOMER_RE.search(text):
        return f"고객 정보로 보이는 글 '{m.group(0)}' 이 있습니다(전화번호·차량번호·상세 주소 금지)"
    if m := case_story.SALE_RE.search(text):
        return f"매매·중고차 판매로 읽히는 말 '{m.group(0)}' 이 있습니다(폐차업 등록만 있어 쓰지 않음, 고른쪽은 폐차·수출·비교중)"
    if m := case_story.INSURANCE_TOW_RE.search(text):
        return f"손님 보험 견인으로 읽히는 말 '{m.group(0)}' 이 있습니다(보험 견인·긴급출동·보험사 이름은 사례·쇼츠·블로그에 쓰지 않음)"
    if m := case_story.PRIVATE_RE.search(text):
        return f"개인 상담으로만 다루는 사정 '{m.group(0)}' 이 있습니다(법인 차·서류 없음·차만 폐차·명의자 연락 안 됨은 사례에 쓰지 않음)"
    return ""


# 영상 대본·녹음용 문장(2026-10-16 [3]): 사례 폴더에 있으면 사례 페이지 "영상에서 한 말" 칸에 문장 그대로 넣는다
SPOKEN_NAME = "대본.txt"
SPOKEN_MAX = 800


def read_spoken(folder: Path) -> tuple[str, str]:
    """(대본 글, 문제 설명). 대본이 없으면 ("", "")."""
    p = folder / SPOKEN_NAME
    if not p.exists():
        return "", ""
    text = "\n".join(line.strip() for line in read_text_any(p).splitlines() if line.strip())
    if not text:
        return "", ""
    if len(text) > SPOKEN_MAX:
        return "", f"대본이 {len(text)}자입니다. {SPOKEN_MAX}자까지만 넣어 주세요"
    why = banned_text(text)
    return ("", f"대본: {why}") if why else (text, "")


def region_label(c: dict) -> str:
    """사례의 가장 작은 지역 이름: 동이 있으면 동, 동 없는 사례는 시군구(세종은 시 이름)."""
    return c["dong"] or c["sigungu"] or "세종시"


def gu_page_exists(c: dict) -> bool:
    """이 사례의 구 페이지(/gu/)가 지금 있는지. 동 없는 사례는 구 페이지가 생길 때까지 cases/input 에서 기다린다."""
    from build_site import GU_DATA, gu_slug
    return gu_slug(c["sido"], c["sigungu"]) in {g["slug"] for g in load_json(GU_DATA, default=[])}


def experiment_b_hold(c: dict) -> bool:
    """오늘(한국 시간)이 실험 기간 안이고 이 사례가 B 지역(시·도 + 시군구)이면 True. 이미 붙은 사례는 건드리지 않는다.
    2026-10-28 실험 취소("cancelled" 날짜가 있으면 늘 False, B 사례도 바로 붙는다)."""
    exp = load_json(EXPERIMENT_AB, default={}) or {}
    if exp.get("cancelled"):
        return False
    today = datetime.now(KST).strftime("%Y-%m-%d")
    if not (exp.get("start", "") <= today <= exp.get("end", "")):
        return False
    return any(c["sido"] == b["sido"] and c["sigungu"] == b["sigungu"] for b in exp.get("B", []))


def page_slugs_by_region() -> dict[tuple[str, str, str], str]:
    return {(r["sido"], r["sigungu"], r["dong"]): r["slug"] for r in load_json(REGIONS_PATH, [])}


def ensure_pillow() -> None:
    try:
        import PIL  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pillow"], capture_output=True)
        try:
            import PIL  # noqa: F401
        except ImportError:
            raise SystemExit("사진 처리에 Pillow 가 필요합니다. `pip install pillow` 후 다시 실행하세요")


def hidden_info(path: Path) -> list[str]:
    """사진에 남아 있는 숨은 정보(EXIF·GPS·XMP·코멘트) 항목 이름. 비어 있으면 깨끗한 것."""
    from PIL import Image
    with Image.open(path) as im:
        found = []
        exif = im.getexif()
        if len(exif):
            found.append("EXIF")
        if exif and exif.get_ifd(0x8825):
            found.append("GPS")
        for key in ("exif", "xmp", "XML:com.adobe.xmp", "comment", "icc_profile_description"):
            if im.info.get(key):
                found.append(key)
        return found


def save_photo(src: Path, dst_base: Path) -> str:
    """사진을 줄여서 숨은 정보가 전혀 없는 JPEG 로 저장하고 파일 이름을 돌려준다."""
    from PIL import Image, ImageOps
    dst = dst_base.with_suffix(".jpg")
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")  # 회전 정보만 픽셀에 반영
        im.thumbnail((1200, 1200))
        clean = Image.frombytes("RGB", im.size, im.tobytes())  # 픽셀만 새 이미지로 옮겨 EXIF·GPS·XMP 를 전부 버린다
    clean.save(dst, "JPEG", quality=82, optimize=True)
    left = hidden_info(dst)
    if left:
        dst.unlink()
        raise SystemExit(f"{src.name}: 숨은 정보 {left} 를 지우지 못했습니다. 처리를 중단합니다")
    return dst.name


first_sentence = case_story.first_sentence


def load_text_fixes() -> list[dict]:
    return [f for f in load_json(TEXT_FIXES, default=[]) or [] if isinstance(f, dict)]


def fix_memo(fix: dict) -> dict:
    """고침 한 줄의 memo 중 표에 있는 칸(case_story.STORY_KEYS)만."""
    return {k: v for k, v in (fix.get("memo") or {}).items() if k in case_story.STORY_KEYS and str(v).strip()}


def check_folder(folder: Path, rows: list[dict]) -> tuple[dict | None, str]:
    """사례 폴더 하나를 사진 복사 없이 검사한다. PC 쪽(pc_cases.py)도 같은 검사를 쓴다."""
    memo_path = next((folder / n for n in MEMO_NAMES if (folder / n).exists()), None)
    if not memo_path:
        return None, "메모.txt 가 없습니다"
    memo = parse_memo(read_text_any(memo_path))
    for fix in load_text_fixes():  # cases/input 폴더 이름으로 적은 고침(data/case_text_fixes.json)
        if fix.get("folder") == folder.name:
            memo.update(fix_memo(fix))
    if not memo.get("지역"):
        return None, "메모에 지역이 없습니다"
    region, why = resolve_region(memo["지역"], rows)
    if not region:
        return None, why
    body, why = compose(memo)
    if not body:
        return None, why
    photos = sorted(p for p in folder.iterdir() if p.suffix.lower() in PHOTO_EXT)
    if len(photos) > MAX_PHOTOS:
        return None, f"사진이 {len(photos)}장입니다. {MAX_PHOTOS}장까지만 올려 주세요"
    spoken, why = read_spoken(folder)
    if why:
        return None, why
    # 사진·영상이 없어도 걱정·확인·이유 등 깊이 2 이상이면 깊은 사례로 만든다(사진 칸만 없음, 2026-11-05 병한님 상자 B-1 9번)
    if not photos and not body["videos"] and len(case_story.depth({"story": body["story"], "spoken": spoken})) < case_story.DEPTH_MIN:
        return None, "사진(jpg/png/webp)이나 유튜브 영상(youtube: 줄)이 없고, 사연 칸(걱정·확인·고른쪽+이유·걸린 날·끝한줄)도 2개보다 적습니다"
    case_date = memo.get("날짜") or (m.group(0) if (m := re.match(r"\d{4}-\d{2}-\d{2}", folder.name)) else date.today().isoformat())
    if case_date in ("미상", "모름"):  # PC 원본 메모에 날짜가 없던 건: 날짜를 지어내지 않고 표시하지 않는다
        case_date = ""
    elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", case_date):
        return None, f"날짜는 2026-09-24 형식으로 적어 주세요 (현재 '{case_date}')"
    return {"memo": memo, "region": region, "body": body, "photos": photos, "date": case_date, "spoken": spoken}, ""


def attach_slug(folder: Path) -> str:
    """메모의 붙일사례. 그 사례가 다른 사례에 합쳐졌으면(data/case_merges.json, 2026-12-02) 남은 사례로."""
    memo_path = next((folder / n for n in MEMO_NAMES if (folder / n).exists()), None)
    slug = parse_memo(read_text_any(memo_path)).get("붙일사례", "") if memo_path else ""
    if slug:
        import case_merge
        slug = case_merge.merge_map().get(slug, slug)
    return slug


def merge_new_into(case: dict, info: dict) -> str:
    """새로 만들려던 폴더(check_folder 결과)를 같은 차인 이미 만든 사례에 합친다(2026-12-02, case_merge.same_car_case).
    사진은 6장까지 이어 붙이고(가리고 줄인 새 파일), 사례에 없는 사연 칸·영상에서 한 말·유튜브만 채운다. 한 줄 요약.
    2026-12-03: 그 사례에 이미 붙은 사진과 같은 사진은 다시 붙이지 않고, 고른 쪽(폐차·수출)이 서로 다르면 사연 칸은 채우지 않는다
    (같은 차의 기록이 서로 어긋난 것이라 사람이 확인해야 함 — 사진만 붙임)."""
    import case_merge
    slug = case["slug"]
    have = list(case.get("photos") or [])
    room = MAX_PHOTOS - len(have)
    names: list[str] = []
    dup = case_merge.dup_photos(case, info["photos"])
    fresh = [p for i, p in enumerate(info["photos"]) if i not in dup]
    if room > 0 and fresh:
        used = [int(m.group(1)) for n in have if (m := re.match(rf"{re.escape(slug)}-(\d+)\.jpg$", n))]
        start = max(used, default=0) + 1
        IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        names = [save_photo(p, IMAGES_DIR / f"{slug}-{start + i}") for i, p in enumerate(fresh[:room])]
        case["photos"] = have + names
        case["thumb"] = case.get("thumb") or names[0]
        case["photos_added"] = datetime.now(KST).strftime("%Y-%m-%d")
    side_old, side_new = (case.get("story") or {}).get("고른쪽"), (info["body"]["story"] or {}).get("고른쪽")
    if side_old and side_new and side_old != side_new:
        case_story.finalize(case)
        return (f"사진 {len(names)}장 붙임(지금 {len(case.get('photos') or [])}장, 같은 사진 {len(dup)}장은 뺌) — "
                f"확인 필요: 고른 쪽이 서로 다름(사례 '{side_old}' ↔ 새 메모 '{side_new}'), 사연 칸은 그대로 둠")
    filled = case_merge.fill_story(case, info["body"]["story"])
    if not case.get("spoken") and info.get("spoken"):
        case["spoken"] = info["spoken"]
        filled.append("영상에서 한 말")
    vids = {v.get("id") for v in case.get("videos") or []}
    for v in info["body"].get("videos") or []:
        if v.get("id") not in vids:
            case.setdefault("videos", []).append(v)
            filled.append("유튜브")
    case_story.finalize(case)
    return (f"사진 {len(names)}장 붙임(지금 {len(case.get('photos') or [])}장" + (f", 같은 사진 {len(dup)}장은 뺌" if dup else "") + ")"
            + (f", 채운 칸 {', '.join(filled)}" if filled else ""))


ALL_DUP = "붙일 사진이 모두 그 사례에 이미 붙어 있는 사진입니다"


def check_attach(folder: Path, index: list[dict] | None = None) -> tuple[dict | None, list[Path], str]:
    """사진 붙이기 폴더 검사: (붙일 사례, 붙일 사진, 문제). 사진만 보며 메모의 다른 칸은 쓰지 않는다.
    그 사례 사진과 합쳐 MAX_PHOTOS 장을 넘으면 넘는 사진은 붙이지 않는다(앞에서부터)."""
    slug = attach_slug(folder)
    index = index if index is not None else load_json(INDEX_PATH, default=[])
    case = next((c for c in index if c.get("slug") == slug), None)
    if not case:
        return None, [], f"붙일 사례 '{slug}' 가 cases/index.json 에 없습니다"
    photos = sorted((p for p in folder.iterdir() if p.suffix.lower() in PHOTO_EXT),
                    key=lambda p: (int(p.stem) if p.stem.isdigit() else 999, p.name))
    if not photos:
        return None, [], "붙일 사진이 없습니다"
    import case_merge
    dup = case_merge.dup_photos(case, photos)  # 같은 사진을 다시 올린 것은 붙이지 않는다(2026-12-03)
    photos = [p for i, p in enumerate(photos) if i not in dup]
    if not photos:
        return None, [], ALL_DUP
    room = MAX_PHOTOS - len(case.get("photos") or [])
    if room <= 0:
        return None, [], f"사례 {slug} 에 사진이 이미 {MAX_PHOTOS}장입니다"
    return case, photos[:room], ""


def attach_photos(folder: Path, index: list[dict]) -> dict | None:
    """사진 붙이기 폴더 하나를 그 사례에 붙인다. 고친 사례(같은 dict) 또는 None."""
    case, photos, why = check_attach(folder, index)
    if not case:
        print(f"건너뜀 {folder.name}: {why}")
        return None
    slug = case["slug"]
    used = [int(m.group(1)) for n in case.get("photos") or [] if (m := re.match(rf"{re.escape(slug)}-(\d+)\.jpg$", n))]
    start = max(used, default=0) + 1
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    names = [save_photo(p, IMAGES_DIR / f"{slug}-{start + i}") for i, p in enumerate(photos)]
    case["photos"] = (case.get("photos") or []) + names
    case["thumb"] = case.get("thumb") or names[0]
    case["photos_added"] = datetime.now(KST).strftime("%Y-%m-%d")
    case_story.finalize(case)
    return case


def process_folder(folder: Path, rows: list[dict], page_slugs: dict, used_slugs: set[str]) -> dict | None:
    info, why = check_folder(folder, rows)
    if not info:
        print(f"건너뜀 {folder.name}: {why}")
        return None
    region, body, case_date = info["region"], info["body"], info["date"]

    from build_site import gu_slug
    place = make_slug(region["sido"], region["sigungu"], region["dong"]) if region["dong"] else gu_slug(region["sido"], region["sigungu"])
    base = f"case-{(case_date or date.today().isoformat()).replace('-', '')}-{place}"
    slug, n = base, 2
    while slug in used_slugs:
        slug, n = f"{base}-{n}", n + 1
    used_slugs.add(slug)

    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    names = [save_photo(p, IMAGES_DIR / f"{slug}-{i}") for i, p in enumerate(info["photos"], 1)]

    for note in body["story_notes"]:
        print(f"주의 {folder.name}: {note}")
    return case_story.finalize({
        "slug": slug,
        "date": case_date,
        "sido": region["sido"], "sigungu": region["sigungu"], "dong": region["dong"],
        "region_slug": page_slugs.get((region["sido"], region["sigungu"], region["dong"])),
        "car": body["car"],
        "title": f"{region_label(region)} {body['car']} 폐차·수출 비교 상담 사례",
        "summary": first_sentence(body["situation"]),
        "facts": body["facts"],
        "situation": body["situation"], "method": body["method"],
        "result": body["result"], "quote": body["quote"],
        "thumb": names[0] if names else None, "photos": names,
        "videos": body["videos"],
        "spoken": info["spoken"],
        "story": body["story"],
    })


def case_meta_title(c: dict, area: str) -> str:
    """사례 페이지 제목 틀(2026-10-01): "{시군구} {차종} 폐차 사례 | {날짜}". 차종은 메모의 차종 칸(연식 빼고),
    없으면 "{시군구} 폐차 사례". 날짜가 없는 사례는 날짜를 지어내지 않고 뒷부분을 뺀다.
    제목꼬리가 있으면(2026-10-23) "{시군구} {차종} 폐차 사례 — {꼬리} | {날짜}"."""
    car = next((v for k, v in c.get("facts") or [] if k == "차종"), "").strip()
    head = f"{area} {car} 폐차 사례" if car else f"{area} 폐차 사례"
    if tail := (c.get("story") or {}).get("제목꼬리"):
        head += f" — {tail}"
    if c.get("date"):
        y, m, d = (int(x) for x in c["date"].split("-"))
        return f"{head} | {y}년 {m}월 {d}일"
    return head


def case_h1(c: dict) -> str:
    """H1: 제목꼬리가 있으면 "{동} {연식} {차종} — {꼬리}", 없으면 지금 제목 그대로."""
    tail = (c.get("story") or {}).get("제목꼬리")
    return f"{region_label(c)} {c['car']} — {tail}" if tail else c["title"]


def story_parts(c: dict) -> tuple[str, str]:
    """사례 글 틀 v2(2026-10-23): ① 한눈에 표 ② 걱정 ③ 확인 ④ 고른 쪽 ⑤ 진행과 걸린 날 ⑥ 끝나고 한 줄 (+ 영상에서 한 말),
    그리고 ⑦ 비슷한 차라면(영상 칸 뒤). 얇은 사례는 ①과 ⑦만. 틀 문장은 case_story 의 두 문장만 쓴다."""
    s = c.get("story") or {}
    rows = [(k, v) for k, v in c.get("facts") or [] if k not in ("진행 내용", "문의 내용")]
    # 사연: 진행 내용·문의 내용, 그리고 상황 칸에 길게 쓴 글(차량 문장 뒤에 붙은 것)
    story_bits = [v for k, v in c.get("facts") or [] if k in ("진행 내용", "문의 내용")]
    extra = re.split(r"(?<=[.!?])\s+", c.get("situation") or "")
    extra = [x for x in extra[1:] if x and not x.startswith("운행")]
    story_bits += extra
    if story_bits:
        rows.append(("사연", " ".join(story_bits)))
    if s.get("고른쪽") in ("폐차", "수출"):
        rows.append(("고른 쪽", s["고른쪽"]))
    if took := case_story.took_parts(s):
        rows.append(("걸린 날", " · ".join(took)))
    out = ""
    if rows:
        out += ('<h2>한눈에 보기</h2><table class="glance">'
                + "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in rows) + "</table>")
    if not c["thin"]:
        if s.get("걱정"):
            out += f"<h2>처음 전화 주셨을 때 걱정하신 것</h2><blockquote>{esc(case_story.shown(s['걱정']))}</blockquote>"
        if s.get("확인"):
            out += "<h2>원부·사진으로 확인한 것</h2><ul>" + "".join(f"<li>{esc(case_story.shown(x))}</li>" for x in s["확인"]) + "</ul>"
        choice = []
        if s.get("고른쪽") in ("폐차", "수출"):
            choice.append(case_story.CHOICE_SENTENCE.format(s["고른쪽"]))
            if s.get("이유"):
                choice.append(case_story.shown(s["이유"]))
        if m := case_story.method_text(c):
            choice.append(m)
        if choice:
            out += "<h2>폐차·수출 둘 다 알아본 뒤 고른 쪽</h2>" + "".join(f"<p>{esc(x)}</p>" for x in choice)
        flow = []
        if line := case_story.timeline(s):
            flow.append(line)
        if not s.get("말소일") and (s.get("문의일") or s.get("인수일")) and case_story.over_age(c):
            flow.append(case_story.OVER_AGE_NOTE)
        if flow:
            out += "<h2>진행과 걸린 날</h2>" + "".join(f"<p>{esc(x)}</p>" for x in flow)
        last = case_story.shown(s.get("끝한줄")) or (f"“{c['quote']}”" if c.get("quote") else "") or c.get("result") or ""
        if last:
            out += f"<h2>끝나고 한 줄</h2><p>{esc(last)}</p>"
        if c.get("spoken"):  # 문장 그대로(고치거나 꾸미지 않음)
            out += ("<h2>영상에서 한 말</h2><blockquote class=\"spoken\">"
                    + "<br>".join(esc(line) for line in c["spoken"].split("\n")) + "</blockquote>")
    gfile, gname = case_story.similar_topic(c)
    similar = f'<h2>비슷한 차라면</h2><p><a href="../guide/{esc(gfile)}">{esc(gname)}</a></p>'
    return out, similar


def render_case(c: dict, cfg: dict, template: str, region_slug: str | None,
                area: str | None = None, gu_page: str | None = None) -> str:
    c = case_story.finalize(dict(c))
    base = cfg["site_base_url"].rstrip("/")
    full = " ".join(x for x in (c["sido"], c["sigungu"], c["dong"]) if x)
    area = area or c["sigungu"] or c["sido"]
    photos_html = "".join(
        f'<figure><img src="images/{esc(name)}" alt="{esc(c["title"])} 사진 {i}" loading="{"eager" if i == 1 else "lazy"}" width="1200" height="900"></figure>'
        for i, name in enumerate(c["photos"], 1)
    )
    videos = c.get("videos") or []
    if photos_html:
        photos_section = ('  <section>\n    <div class="wrap">\n      <div class="photos">\n        ' + photos_html
                          + '\n      </div>\n      <p class="photo-note">차량 번호와 개인정보는 가린 사진입니다.</p>\n    </div>\n  </section>\n')
    else:
        photos_section = ""
    # 영상(2026-10-16 [4]): 메모의 youtube 줄 + 짝 맞춘 쇼츠. 누를 때만 불러오고(lite embed) 자동재생하지 않는다.
    # 페이지 글자에는 영상 제목 대신 우리 문구("○○동 ○○ 사례 영상")를 쓴다
    import shorts
    short = shorts.short_for(c["slug"])
    if short and all(v["id"] != short["id"] for v in videos):
        videos = videos + [{"id": short["id"], "url": f"https://www.youtube.com/shorts/{short['id']}", "label": "", "short": True}]
    video_html = ""
    if videos:
        label = shorts.case_label(c)
        video_html = ('<h2>영상으로 보기</h2><div class="videos">'
                      + "".join(shorts.lite_html(v["id"], v.get("label") or label, url=v.get("url", ""), short=v.get("short", True))
                              for v in videos) + "</div>"
                      + shorts.lite_assets())
        if short:
            video_html += shorts.video_ld(short, label, c.get("summary", ""), f"{base}/cases/{c['slug']}.html")
    story_html, similar_html = story_parts(c)
    if region_slug:
        region_btn = f'<a class="btn btn-quote" href="../pages/{esc(region_slug)}.html" style="background:#fff">{esc(c["dong"])} 폐차 상담 페이지</a>'
    elif not c["dong"] and gu_page:
        region_btn = ""  # 동 없는 사례는 아래 구 페이지 버튼 하나만
    else:
        region_btn = '<a class="btn btn-quote" href="../index.html" style="background:#fff">지역별 상담 페이지 보기</a>'
    # 이 사례의 구 페이지가 있으면 그쪽으로도 연결한다(구 페이지 "폐차 사례" 칸에도 이 사례가 보임)
    gu_btn = (f'<a class="btn btn-quote" href="../gu/{esc(gu_page)}" style="background:#fff">{esc(area)} 폐차 상담 페이지</a>'
              if gu_page else "")
    from build_site import SIDO_SHORT
    import analytics
    values = {
        "ANALYTICS_BODY": analytics.body_end_html(cfg),
        "ANALYTICS": analytics.head_html(cfg, "case", analytics.region_name(SIDO_SHORT.get(c["sido"], c["sido"]), c["sigungu"], c["dong"])),
        "META_TITLE": esc(case_meta_title(c, area)),
        "SITE_NAME": esc(cfg["site_name"]),
        "GU_BUTTON": gu_btn,
        "ROBOTS": '<meta name="robots" content="noindex,follow">' if c["thin"] else "",
        "META_DESC": esc(f"{c['card_line']} {full}에서 진행한 {c['car']} 사례. 폐차와 수출 중 유리한 쪽으로 안내. 전화 {cfg['phone_display']}"),
        "CANONICAL": f"{base}/cases/{c['slug']}.html",
        "OG_IMAGE": (f"{base}/cases/images/{c['thumb']}" if c.get("thumb")
                     else f"https://i.ytimg.com/vi/{videos[0]['id']}/hqdefault.jpg" if videos else f"{base}/favicon.ico"),
        "REGION_FULL_NAME": esc(full),
        "TITLE": esc(case_h1(c)),
        "DATE_TEXT": "{}년 {}월 {}일 진행".format(*(int(x) for x in c["date"].split("-"))) if c["date"] else "",
        "PHOTOS_SECTION": photos_section,
        "VIDEO_HTML": video_html,
        "STORY_HTML": story_html,
        "SIMILAR_HTML": similar_html,
        "REGION_BUTTON": region_btn,
        "PHONE_TEL": cfg["phone_tel"],
        "PHONE_DISPLAY": cfg["phone_display"],
        "YOUTUBE_URL": esc(cfg["youtube_url"]),
        "BLOG_URL": esc(cfg["blog_url"]),
        **contact_parts(cfg, region_label(c)),
    }
    cleaned = LEADING_COMMENT_RE.sub("<!DOCTYPE html>", template, count=1)

    def sub(m: re.Match) -> str:
        key = m.group(1)
        if key not in values:
            raise KeyError(f"템플릿 자리 {key} 에 대응하는 값이 없습니다")
        return values[key]

    return re.sub(r"\{\{(\w+)\}\}", sub, cleaned)


def write_index(index: list[dict]) -> None:
    INDEX_PATH.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def apply_slug_fixes(index: list[dict]) -> int:
    """data/case_text_fixes.json 의 slug 고침을 이미 만든 사례의 story 에 덮어쓴다. 바뀐 사례 수."""
    import case_merge
    by_slug = {c["slug"]: c for c in index}
    merged_to = case_merge.merge_map()  # 합쳐진 사례 앞으로 온 고침(#번호 사연 등)은 남은 사례로(2026-12-02)
    n = 0
    for fix in load_text_fixes():
        slug = fix.get("slug")
        if not slug:
            continue
        slug = merged_to.get(slug, slug)
        c = by_slug.get(slug)
        if not c:
            print(f"고침 건너뜀 {slug}: cases/index.json 에 없는 사례")
            continue
        merged = {**(c.get("story") or {}), **fix_memo(fix)}
        story, why, notes = case_story.build_story(merged, banned_text)
        for note in notes:
            print(f"주의 고침 {slug}: {note}")
        if story is None:
            print(f"고침 건너뜀 {slug}: {why}")
            continue
        method = str((fix.get("memo") or {}).get("처리") or "").strip()  # 처리 칸(진행 문장)도 고칠 수 있다(2026-10-28)
        if method and (why := banned_text(method)):
            print(f"고침 건너뜀 {slug}: 처리 칸 — {why}")
            continue
        if story != (c.get("story") or {}) or (method and method != c.get("method")):
            c["story"] = story
            if method:
                c["method"] = method
            n += 1
            print(f"사례 고침: {slug} ({', '.join([*fix_memo(fix), *(['처리'] if method else [])])})")
    return n


def render_all_cases(regions: list[dict], cfg: dict) -> list[str]:
    """cases/index.json 의 사례 페이지를 지금 동 페이지 목록 기준으로 다시 만든다. 바뀐 파일 경로 목록."""
    index = load_json(INDEX_PATH, default=[])
    if not index:
        return []
    from build_site import GU_DATA, gu_file, gu_groups, gu_slug, gu_title_names
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    slugs = {(r["sido"], r["sigungu"], r["dong"]): r["slug"] for r in regions}
    title_names = gu_title_names(gu_groups(regions))
    gu_pages = {g["slug"] for g in load_json(GU_DATA, default=[])}
    changed = []
    before = json.dumps(index, ensure_ascii=False)
    for c in index:  # 계산 칸(depth·thin·card_line)은 늘 지금 글 기준으로(case_story.finalize)
        case_story.finalize(c)
    if json.dumps(index, ensure_ascii=False) != before:
        write_index(index)
        changed.append("cases/index.json")
    for c in index:
        out = ROOT / "cases" / f"{c['slug']}.html"
        g = gu_slug(c["sido"], c["sigungu"])
        text = render_case(c, cfg, template, slugs.get((c["sido"], c["sigungu"], c["dong"])),
                           area=title_names.get(g), gu_page=gu_file(c["sido"], c["sigungu"]) if g in gu_pages else None)
        if not out.exists() or out.read_text(encoding="utf-8") != text:
            out.write_text(text, encoding="utf-8")
            changed.append(f"cases/{c['slug']}.html")
    # 합쳐진 사례의 옛 주소: 남은 사례로 넘기는 자동 이동 페이지(사이트맵·rss 밖, data/case_merges.json, 2026-12-02)
    import case_merge
    live = {c["slug"] for c in index}
    for src, dst in case_merge.merge_map().items():
        if src in live or dst not in live:
            continue
        out = ROOT / "cases" / f"{src}.html"
        text = case_merge.redirect_html(src, dst, cfg["site_base_url"].rstrip("/"))
        if not out.exists() or out.read_text(encoding="utf-8") != text:
            out.write_text(text, encoding="utf-8")
            changed.append(f"cases/{src}.html")
    return changed


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    # 폴더 이름을 주면 cases/input 안의 그 폴더만 처리한다(운영자가 특정 건만 먼저 올릴 때). 없으면 전부
    ap.add_argument("names", nargs="*")
    ap.add_argument("--keep-dates", action="store_true",
                    help="사이트맵 lastmod 를 그대로 둠(틀만 바뀐 사례 다시 렌더링용, 2026-10-23 글 틀 v2 때 한 번)")
    args = ap.parse_args()
    names = args.names
    build_cmd = [sys.executable, str(SCRIPTS / "build_site.py")] + (["--keep-dates"] if args.keep_dates else [])

    # 이미 만든 사례: 고침 통로(data/case_text_fixes.json)와 계산 칸을 먼저 맞춘다
    index: list[dict] = load_json(INDEX_PATH, default=[])
    before = json.dumps(index, ensure_ascii=False)
    fixed = apply_slug_fixes(index)
    for c in index:
        case_story.finalize(c)
    index_changed = json.dumps(index, ensure_ascii=False) != before
    if index_changed:
        write_index(index)
        print(f"cases/index.json 정리: 고친 사례 {fixed}건")

    folders = sorted(p for p in INPUT_DIR.glob("*") if p.is_dir()) if INPUT_DIR.exists() else []
    if names:
        missing = [n for n in names if not (INPUT_DIR / n).is_dir()]
        if missing:
            raise SystemExit(f"cases/input 에 없는 폴더: {', '.join(missing)}")
        folders = [p for p in folders if p.name in names]
    if not folders:
        print("처리할 사례 없음 (cases/input/ 에 폴더가 없습니다)")
        if index_changed or args.keep_dates:
            subprocess.run(build_cmd, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
            print("사례 페이지 다시 렌더링 완료")
        return

    ensure_pillow()
    rows = load_csv_rows()
    page_slugs = page_slugs_by_region()
    used_slugs = {c["slug"] for c in index}

    done, skipped, waiting = [], 0, []
    attached = []  # 사진만 붙인 사례(2026-11-20). 사진 붙이기 폴더는 새 사례로 만들지 않는다(실패해도 cases/input 에 남김)
    attach_folders = [f for f in folders if attach_slug(f)]
    folders = [f for f in folders if f not in attach_folders]
    for folder in attach_folders:
        target = next((c for c in index if c.get("slug") == attach_slug(folder)), None)
        if target and len(target.get("photos") or []) >= MAX_PHOTOS:
            # 이미 6장인 사례에 붙일 사진(같은 사진을 다시 올린 경우 등)은 오류가 아니다: 붙이지 않고 끝낸다(2026-12-02)
            DONE_DIR.mkdir(parents=True, exist_ok=True)
            shutil.move(str(folder), str(DONE_DIR / folder.name))
            print(f"붙일 자리 없음: {folder.name} → cases/{target['slug']}.html 은 이미 사진 {MAX_PHOTOS}장이라 붙이지 않고 끝냄")
            continue
        if target and check_attach(folder, index)[2] == ALL_DUP:
            DONE_DIR.mkdir(parents=True, exist_ok=True)
            shutil.move(str(folder), str(DONE_DIR / folder.name))
            print(f"같은 사진: {folder.name} → cases/{target['slug']}.html 에 이미 붙어 있는 사진이라 붙이지 않고 끝냄")
            continue
        c = attach_photos(folder, index)
        if not c:
            skipped += 1
            continue
        DONE_DIR.mkdir(parents=True, exist_ok=True)
        shutil.move(str(folder), str(DONE_DIR / folder.name))
        attached.append(c)
        print(f"사진 붙임: cases/{c['slug']}.html (사진 {len(c['photos'])}장)")
    for folder in folders:
        info, _ = check_folder(folder, rows)
        if info and not info["region"]["dong"] and not gu_page_exists(info["region"]):
            r = info["region"]
            waiting.append(folder.name)
            print(f"대기 {folder.name}: {r['sigungu'] or r['sido']} 사례(동 없음). 구 페이지가 아직 없어 cases/input 에 둡니다. 구 페이지가 생기면 다음 실행 때 자동으로 붙습니다")
            continue
        if info and experiment_b_hold(info["region"]):
            r = info["region"]
            waiting.append(folder.name)
            print(f"대기(실험 B) {folder.name}: {r['sigungu']} 사례. 3주 실험 B 지역이라 기간 끝(data/experiment_ab.json)까지 cases/input 에 둡니다")
            continue
        if info:  # 같은 차 막기(2026-12-02 병한님 "1"): 같은 차인 사례가 이미 있으면 새로 만들지 않고 그 사례에 합친다
            import case_merge
            r = info["region"]
            new = {"sido": r["sido"], "sigungu": r["sigungu"], "dong": r["dong"], "car": info["body"]["car"], "date": info["date"]}
            # 같은 사진 막기(2026-12-03): 이미 사례에 붙은 사진을 다시 올리면 날짜가 달라도 같은 차다(금천 엑센트 — 11/19 사례의 사진이
            # 12/3 에 다시 올라와 12/3 날짜의 새 사례가 될 뻔함). 사진 한 장이라도 같으면 그 사례에 합친다.
            by_photo, _, many = case_merge.same_photo_case(info["photos"], index) if info["photos"] else (None, set(), [])
            if many:
                waiting.append(folder.name)
                print(f"확인 필요 {folder.name}: 같은 사진이 사례 여러 곳에 붙어 있어({', '.join(many)}) 새로 만들지 않고 cases/input 에 둡니다")
                continue
            if by_photo:
                note = merge_new_into(by_photo, info)
                DONE_DIR.mkdir(parents=True, exist_ok=True)
                shutil.move(str(folder), str(DONE_DIR / folder.name))
                attached.append(by_photo)
                print(f"같은 사진이라 새로 만들지 않음: {folder.name} → cases/{by_photo['slug']}.html ({note})")
                continue
            same, near = case_merge.same_car_case(new, index)
            if same:
                note = merge_new_into(same, info)
                DONE_DIR.mkdir(parents=True, exist_ok=True)
                shutil.move(str(folder), str(DONE_DIR / folder.name))
                attached.append(same)
                print(f"같은 차라 새로 만들지 않음: {folder.name} → cases/{same['slug']}.html ({note})")
                continue
            for c in near:
                print(f"주의 {folder.name}: 같은 차일 수도 있음 — cases/{c['slug']}.html ({c.get('car')}, {c.get('date')}). "
                      f"같은 차면 python3 scripts/case_merge.py apply 로 합칠 것")
        c = process_folder(folder, rows, page_slugs, used_slugs)
        if not c:
            skipped += 1
            continue
        c["added"] = datetime.now(KST).strftime("%Y-%m-%d")  # 페이지에 붙은 날(색인 요청 맨 앞 칸, 2026-10-28)
        index.insert(0, c)
        DONE_DIR.mkdir(parents=True, exist_ok=True)
        shutil.move(str(folder), str(DONE_DIR / folder.name))
        done.append(c)
        print(f"사례 생성: cases/{c['slug']}.html ({((c['sigungu'] or c['sido']) + ' ' + c['dong']).strip()} · {c['car']}, 사진 {len(c['photos'])}장, "
              f"{'깊은 사례' if not c['thin'] else '얇은 사례(noindex)'})")
        for line in case_story.report_lines(c):
            print(f"  {line}")

    if done or attached or index_changed or args.keep_dates:
        write_index(index)
        # build_site.py 가 동 페이지와 함께 사례 페이지(render_all_cases)·사이트맵도 만든다
        subprocess.run(build_cmd, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        update_sitemap(ROOT, [], paths=[f"cases/{c['slug']}.html" for c in done + attached], keep_dates=args.keep_dates)
        print(f"지역 페이지 재렌더링 완료, 사례 {len(done)}건 추가(사이트맵에는 깊은 사례만)")
        for c in done:
            if not c["dong"]:
                from build_site import gu_file
                print(f"  {c['slug']} → 동 없는 사례: 구 페이지 gu/{gu_file(c['sido'], c['sigungu'])} 에만 표시")
                continue
            shown = [p.stem for p in (ROOT / "pages").glob("*.html") if f"/cases/{c['slug']}.html" in p.read_text(encoding="utf-8")]
            where = ", ".join(sorted(shown)) if shown else "없음(같은 시군구에 동 페이지가 아직 없음. 페이지가 생기면 자동으로 붙음)"
            print(f"  {c['slug']} → 지역 페이지 {len(shown)}곳에 표시: {where}")
        # 기존 페이지 경고는 매번 같으니 오류와 요약 줄만 보여 준다
        result = subprocess.run([sys.executable, str(SCRIPTS / "check_pages.py")], cwd=ROOT, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        for line in result.stdout.splitlines():
            if not line.startswith("경고:"):
                print(line)
        if result.returncode != 0:
            sys.exit(result.returncode)
    print(f"완료: 사례 {len(done)}건 처리, 사진 붙인 사례 {len(attached)}건, {skipped}건 건너뜀, {len(waiting)}건 대기(구 페이지·실험 B)")
    if skipped:
        sys.exit(1)


if __name__ == "__main__":
    main()
