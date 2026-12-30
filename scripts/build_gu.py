"""
data/gu.json + data/regions.json 으로 시·군·구 페이지(gu/<slug>.html)를 만든다.

사용법
  python3 scripts/build_gu.py          # gu.json 의 구 페이지 전부 (build_site.py 도 끝에 이 함수를 부른다)

gu.json 항목 (확인된 구만 넣는다. 못 채운 구는 넣지 않고 보고에 이유를 적는다)
  {
    "slug": "seoul-jongno", "sido": "서울특별시", "sigungu": "종로구",
    "intro": "구 소개 2~3문장",
    "intro_landmarks": [{"name": "인왕산", "dong_slug": "seoul-jongno-nusang"}, ...],  # 2~3개, 그 구 동 페이지에서 이미 확인된 랜드마크
    "faqs": [["질문", "답"], ...],                                                    # 3개, 구마다 다르게
    "public_info": [{"label": "...", "value": "...", "source": "...", "url": "https://..."}],  # 웹으로 확인된 줄만(말소등록 관청·조기폐차 공고)
    "dropped_info": ["확인 못 해 뺀 항목과 이유"],                                   # 보고용, 페이지에는 안 나옴
    "checked_on": "YYYY-MM-DD"
  }

빌더가 막는 것: 동 페이지 3개 미만, 소개에 쓴 랜드마크가 그 구 동 페이지의 확인된 랜드마크가 아님,
소개에 랜드마크 이름이 없음, FAQ 가 3개가 아님, 공공 정보가 비었거나 출처 주소가 없음, 금액·결과 약속 표현,
"최고가"·"1등"·"최대"·"실시간 접수" 같은 단정 표현.

자동차 등록대수 줄(2026-10-03): public_info 에 쓰지 않는다. 빌더가 data/vehicle_stats_old10_est.json·vehicle_stats_total.json
(국토교통부 자동차등록현황, vehicle_stats.registration_row)의 실제 숫자를 기준 연월·출처와 함께 표 끝에 붙인다.
일반구에 구 숫자가 없으면 "○○시 전체 기준"으로 밝히고, 통계에 없으면 줄을 넣지 않는다.
"공공 정보가 한 줄도 없음"은 이 자동 줄을 빼고 센다(웹으로 확인된 줄이 하나는 있어야 함).

제목·설명 틀은 하나로 고정한다(2026-10-01, docs/roadmap.md 1절). 문장 틀 여러 벌(variants.py)은 본문에만 쓴다.
맨 위 "최종 업데이트" 날짜와 구조화 데이터의 dateModified 는 그 페이지 내용이 실제로 바뀐 날(한국 시간)이다.
내용이 그대로면 예전 날짜를 그대로 둔다(build_site.with_updated_date).

파일 이름은 한글(2026-10-01): gu/종로구-폐차장.html (build_site.gu_file). gu.json 의 영문 slug 는 데이터 열쇠로만 쓴다.
예전 영문 주소(gu/<slug>.html)가 저장소에 있는 구는 그 파일을 새 주소로 넘겨주는 자동 이동 페이지로 바꿔 둔다.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import variants as V
import og_image
import analytics
import proof_blocks
import early_scrap
import region_news
import phrase_test
from first_screen import hero_top_html, why_block_html
from build_guide import guide_links_html
from vehicle_stats import registration_row, with_registration

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "gu-landing.html"
DONG_TEMPLATE = ROOT / "templates" / "region-landing-v2.html"
OUT = ROOT / "gu"
VARIANT_PINS = ROOT / "data" / "gu_variant_pins.json"   # 구 페이지 문장 묶음 번호 못 박음(2026-12-23, 아래 variant_no)
MIN_DONG_PAGES = 3
CAPITAL_SIDOS = {"서울특별시", "경기도", "인천광역시"}
METRO_SIDOS = {"부산광역시", "대구광역시", "대전광역시", "울산광역시"}


# 동 3장을 채울 수 없는 곳(2026-12-18 병한님 "1" = 빠진 구 메우기): 있는 동 페이지만으로 구 페이지를 만든다.
#   부산 연제구 = 법정동이 2개뿐(연산동·거제동). 화성 효행구·연천·양평·가평 = 남은 곳이 면(面, 동 페이지를 만들지 않음)이거나
#   사람이 거의 살지 않는 동. 강화·옹진 = 광역시의 군인데 인천이 수도권이라 3장에 걸려 있던 곳(다른 광역시의 군처럼 0장).
#   값은 그 곳에 필요한 동 페이지 수. 0 이 아닌 값은 "지방 시·군" 판단(min_dong_pages == 0)을 바꾸지 않는다.
MIN_DONG_EXCEPTIONS = {
    ("부산광역시", "연제구"): 2, ("경기도", "화성시 효행구"): 2, ("경기도", "연천군"): 2,
    ("경기도", "양평군"): 1, ("경기도", "가평군"): 1,
    ("인천광역시", "강화군"): 0, ("인천광역시", "옹진군"): 0,
}


def min_dong_pages(sido: str, sigungu: str) -> int:
    """구·시군 페이지에 필요한 동 페이지 수(2026-10-15 병한님 결정): 수도권(서울·경기·인천)과 광역시 자치구는 3개,
    그 밖의 지방 시·군(광역시의 군, 지방 시의 일반구, 세종·제주 포함)은 0개. 동 목록 칸은 있는 만큼만 보여 주고
    없으면 "동별 안내 준비 중" 한 줄(render_all). 3장을 채울 수 없는 곳은 MIN_DONG_EXCEPTIONS(2026-12-18)."""
    from pick_next_regions import GWANGJU_GU
    if (sido, sigungu) in MIN_DONG_EXCEPTIONS:
        return MIN_DONG_EXCEPTIONS[(sido, sigungu)]
    if sido in CAPITAL_SIDOS:
        return MIN_DONG_PAGES
    is_metro = sido in METRO_SIDOS or (sido == "전남광주통합특별시" and sigungu in GWANGJU_GU)
    if is_metro and sigungu and " " not in sigungu and sigungu.endswith("구"):
        return MIN_DONG_PAGES
    return 0


def unverified_places(text: str, allowed: set[str]) -> list[str]:
    """소개 글에서 장소 이름으로 보이는 낱말 중 allowed(확인된 랜드마크·지역 이름)에 없는 것(fact_check 와 같은 규칙)."""
    from fact_check import CAND_RE, ROAD_RE, STOP
    out = []
    for m in list(CAND_RE.finditer(text)) + list(ROAD_RE.finditer(text)):
        name = m.group(1)
        if name in STOP or len(name) < 3 or name.endswith(("으로", "권역")) or any(name in a or a in name for a in allowed if a):
            continue
        if name not in out:
            out.append(name)
    return out
MAX_CASES = 6
# 공공 정보 줄의 근거 등급(2026-10-08): opened = 실제로 연 공식 페이지, summary = 검색 결과 요약만으로 확인.
# summary 줄은 페이지에 '(확인 중)' 을 붙여 보여 주고, 실제로 열어 확인되면 grade 를 opened 로 바꿔 표시를 뗀다.
INFO_GRADES = ("opened", "summary")
RECHECK_MARK = "(확인 중)"


def info_value(row: dict) -> str:
    v = str(row.get("value", "")).strip()
    return f"{v} {RECHECK_MARK}" if row.get("grade") == "summary" else v


BAN_RE = re.compile(r"보장|무조건|100%|1위|1등|최저가|최고가|최대(?!한)|실시간\s*접수|\d[\d,.]*\s*(원|만원|만 원|천원|억)|₩")


def redirect_html(gu: str, new_file: str, new_abs: str) -> str:
    """예전 영문 주소에 남기는 자동 이동 페이지(meta refresh). canonical 은 새 주소."""
    rel = quote(new_file)
    return (
        "<!DOCTYPE html>\n<html lang=\"ko\">\n<head>\n<meta charset=\"utf-8\">\n"
        f"<title>{gu} 폐차 상담 페이지 주소가 바뀌었습니다</title>\n"
        f"<link rel=\"canonical\" href=\"{new_abs}\">\n"
        "<link rel=\"icon\" href=\"../favicon.ico\" sizes=\"any\">\n"
        f"<meta http-equiv=\"refresh\" content=\"0; url={rel}\">\n"
        f"<script>location.replace(\"{rel}\");</script>\n"
        "</head>\n<body>\n"
        f"<p><a href=\"{rel}\">{gu} 폐차 상담 페이지로 이동</a></p>\n"
        "</body>\n</html>\n"
    )


# 이름이 바뀐 구의 옛 이름 한 줄(2026-12-30 병한님 "알아서 좋은 쪽으로" — 프로젝트 문서 claude/이름-바뀐-지역-12-30.md 의 1번).
# 2026-07-01 에 새로 생기거나 이름이 바뀐 구는 손님이 아직 옛 이름·부르는 이름("인천 서구 폐차장", "영종도 폐차장", "광주 북구 폐차장")으로
# 찾는데, 구 쪽 본문에는 그 글자가 한 번도 없었다(동 쪽은 "(옛 중구 신포동)"과 회색 안내 줄로 이미 적고 있음). 소개 칸 둘째 문단에 사실
# 한 줄만 더한다 — 근거는 CLAUDE.md "행정구역이 바뀐 지역" 줄(동 쪽 안내 줄과 같은 사실)뿐이고, 새 사실을 지어 넣지 않는다.
# 제목·큰 제목·첫 화면·버튼은 그대로(전환 변경이 아님). 옛 시·도 이름 "광주광역시"는 이 줄에서만 한 번 쓴다(check_pages 가 그 수를 봄).
GU_RENAMED_ON = "2026년 7월 1일"
GU_OLD_NAMES = {
    ("인천광역시", "영종구"): ("인천 중구의 영종도·용유·무의 지역은 영종구가 되었습니다.", ["영종도", "인천 중구"]),
    ("인천광역시", "제물포구"): ("인천 중구(영종도·용유·무의 지역 제외)와 인천 동구는 제물포구가 되었습니다.", ["인천 중구", "인천 동구"]),
    ("인천광역시", "서해구"): ("인천 서구는 서해구가 되었습니다(아라뱃길 북쪽 검단 지역은 검단구).", ["인천 서구"]),
    ("인천광역시", "검단구"): ("인천 서구의 아라뱃길 북쪽 지역은 검단구가 되었습니다.", ["인천 서구", "검단"]),
}
GU_OLD_SIDO = {"전남광주통합특별시": ("광주광역시", "광주")}   # 구 이름은 그대로이고 시·도 이름만 바뀐 곳(구 쪽만 — 시·군은 이름이 그대로라 안 넣음)


def renamed_gu_line(sido: str, sigungu: str) -> str:
    """이름이 바뀐 구 쪽 소개 칸에 붙는 한 줄(해당 없으면 빈 글). 문장 틀은 이것 하나뿐이다."""
    if (sido, sigungu) in GU_OLD_NAMES:
        fact, names = GU_OLD_NAMES[(sido, sigungu)]
    elif sido in GU_OLD_SIDO and sigungu.endswith("구") and " " not in sigungu:
        old_sido, city = GU_OLD_SIDO[sido]
        fact, names = f"{old_sido} {sigungu}는 {sido} {sigungu}가 되었습니다.", [f"{city} {sigungu}"]
    else:
        return ""
    find = ", ".join(f"{n} 폐차장" for n in names)
    return f"{GU_RENAMED_ON}부터 {fact} {find}으로 찾으시던 분도 이 페이지에서 그대로 문의하시면 됩니다."


def gu_old_sidos(sido: str, sigungu: str) -> set[str]:
    """그 구 쪽 본문에 한 번 나와도 되는 옛 시·도 이름(renamed_gu_line 이 쓰는 것) — check_pages 가 부른다."""
    return {GU_OLD_SIDO[sido][0]} if sido in GU_OLD_SIDO and renamed_gu_line(sido, sigungu) else set()


def validate(g: dict, dongs: list[dict]) -> list[str]:
    errs = []
    need_dongs = min_dong_pages(g["sido"], g["sigungu"])
    if len(dongs) < need_dongs:
        errs.append(f"동 페이지 {len(dongs)}개 ({need_dongs}개 이상이어야 함, 수도권·광역시 자치구)")
    by_slug = {r["slug"]: r for r in dongs}
    lms = g.get("intro_landmarks") or []
    # 2~3개. 다만 그 구 동 페이지 중 랜드마크가 확인된 곳이 2곳 미만이면 있는 만큼(2026-10-08 수지구).
    # 동 페이지가 없는 지방 시·군(2026-10-15)은 0개 — 대신 소개에 확인 안 된 장소 이름을 쓰지 못한다(아래)
    need = min(2, sum(1 for r in dongs if r.get("landmark_name")))
    if not need <= len(lms) <= 3:
        errs.append(f"소개 랜드마크는 {need}~3개")
    for lm in lms:
        r = by_slug.get(lm.get("dong_slug"))
        if not r or r["landmark_name"] != lm.get("name"):
            errs.append(f"소개 랜드마크 '{lm.get('name')}' 가 이 구 동 페이지({lm.get('dong_slug')})의 랜드마크가 아님")
        if lm.get("name") and lm["name"] not in g.get("intro", ""):
            errs.append(f"소개 글에 '{lm.get('name')}' 이 없음")
    if len(dongs) < MIN_DONG_PAGES:
        allowed = {lm.get("name", "") for lm in lms} | {g["sido"], g["sigungu"], *g["sigungu"].split()}
        allowed |= {r["dong"] for r in dongs}
        for name in unverified_places(g.get("intro", ""), allowed):
            errs.append(f"소개에 확인 안 된 장소 이름 '{name}' (동 페이지가 3개 미만인 곳은 그 동 페이지 랜드마크만 쓸 수 있음)")
    if len(re.findall(r"[다요]\.", g.get("intro", ""))) not in (2, 3):
        errs.append("소개는 2~3문장")
    faqs = g.get("faqs") or []
    if len(faqs) != 3 or any(len(qa) != 2 or not all(x.strip() for x in qa) for qa in faqs):
        errs.append("FAQ 는 질문·답 3쌍")
    info = g.get("public_info") or []
    if not info:
        errs.append("공공 정보가 한 줄도 없음 (검색 요약으로라도 확인된 줄이 없으면 이 구는 보류)")
    for row in info:
        if not all(str(row.get(k, "")).strip() for k in ("label", "value", "source")) or not re.match(r"^https?://\S+\.\S+", row.get("url", "")):
            errs.append(f"공공 정보 '{row.get('label')}' 에 내용·출처·주소 중 빠진 것 있음")
        if row.get("grade") not in INFO_GRADES:
            errs.append(f"공공 정보 '{row.get('label')}' 의 근거 등급(grade)은 {INFO_GRADES} 중 하나여야 함")
    text = " ".join([g.get("intro", "")] + [x for qa in faqs for x in qa] + [r.get("value", "") for r in info])
    m = BAN_RE.search(text)
    if m:
        errs.append(f"금액·결과 약속 표현 '{m.group(0)}'")
    # 깊은 구 틀(2026-11-18): 표시 모양과 재료 검사
    if "deep" in g and not (isinstance(g["deep"], dict) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(g["deep"].get("since", "")))):
        errs.append("deep 표시는 {\"since\": \"YYYY-MM-DD\", …} 모양(scripts/deep_gu.py mark --write 가 적음)")
    errs += area_note_problems(g, dongs) + local_faq_problems(g)
    return errs


def landmark_line(r: dict) -> str:
    """동 목록 한 줄(2026-10-20): 그 동 페이지 landmark_desc 의 첫 문장 그대로(사실 확인을 거친 글). 비면 랜드마크 이름.
    동 페이지에서만 허용되는 장소 설명("국내 최대 규모의 ○○" 등)이나 금액·약속 표현이 든 문장은 구 페이지 검사
    (check_pages.GU_BAN_RE 등)를 그대로 지키도록 쓰지 않고 랜드마크 이름만 쓴다. 문장을 고쳐 쓰지 않는다."""
    desc = (r.get("landmark_desc") or "").strip()
    first = re.split(r"(?<=다\.)\s+", desc, maxsplit=1)[0] if desc else ""
    if first and (LINE_BAN_RE.search(first) or BAN_RE.search(first)):
        first = ""
    return first or r.get("landmark_name", "")


LINE_BAN_RE = re.compile(r"최고가|1등|최대(?!한)|실시간\s*접수|보장|무조건|100%|1위|최저가")


_LEGAL: dict[tuple[str, str], list[dict]] = {}


def legal_rows(sido: str, sigungu: str) -> list[dict]:
    """그 시군구의 법정 읍·면·동 줄(data/legal_dong_list.csv)."""
    import csv
    if not _LEGAL:
        for row in csv.DictReader((ROOT / "data" / "legal_dong_list.csv").open(encoding="utf-8-sig")):
            _LEGAL.setdefault((row["시도"], row["시군구"]), []).append(row)
    return _LEGAL.get((sido, sigungu), [])


def other_dongs(sido: str, sigungu: str, dongs: list[dict]) -> list[str]:
    """그 시군구의 법정 읍·면·동(data/legal_dong_list.csv) 중 동 페이지가 없는 것의 이름(2026-10-20).
    "종로1가~6가"처럼 숫자+가 만 다른 동은 한 이름("종로1~6가")으로 묶는다. 이름 말고는 아무것도 쓰지 않는다."""
    covered_codes = {r.get("code") for r in dongs}
    covered_names = {r["dong"] for r in dongs} | {p for r in dongs for p in r.get("dong_parts", [])}
    plain: set[str] = set()
    ga: dict[str, list[int]] = {}
    for row in legal_rows(sido, sigungu):
        name = row["읍면동"]
        if row["법정동코드"] in covered_codes or name in covered_names:
            continue
        m = re.fullmatch(r"(.+?)(\d+)가", name)
        if m and m.group(1) not in covered_names:
            ga.setdefault(m.group(1), []).append(int(m.group(2)))
        elif not m:
            plain.add(name)
    for base, nums in ga.items():
        nums.sort()
        plain.add(f"{base}{nums[0]}가" if len(nums) == 1 else f"{base}{nums[0]}~{nums[-1]}가")
    return sorted(plain)


# ── 깊은 구 틀(2026-11-18, scripts/deep_gu.py, docs/fable-2026-11-18/deep-gu.md) ──────────────────────────────
# 문의가 되풀이해 온 구 페이지("deep" 표시)에만 쓰는 칸. 재료가 없으면 그 칸은 그리지 않는다(지어내지 않음).
AREA_NOTE_MAX = 5     # 읍·면·동 한 줄: 동 페이지가 없는 읍·면·동 중 주민 많은 순 5곳까지
AREA_LINE_MAX = 90    # 한 문장, 90자 이내
LOCAL_FAQ_MAX = 2     # 그 시·군 손님이 실제로 물은 질문(PC 가 통화표·기록부에서 채움)
LOCAL_FAQ_SOURCES = ("통화표", "거래 기록부", "폼·문자")


def area_note_problems(g: dict, dongs: list[dict]) -> list[str]:
    """읍·면·동 한 줄(gu.json "area_notes")의 문제. 빈 목록이면 통과.
    줄마다: 그 시·군·구의 법정 읍·면·동이면서 동 페이지가 없는 곳 / 한 문장(90자 이내) / 글에 나오는 장소 이름마다
    사실 확인 기록(name·evidence·url·grade)이 있고 근거 글에 그 읍·면·동 이름이 보여야 한다(CLAUDE.md "사실 확인"과 같은 등급:
    opened = 실제로 연 페이지, summary_with_address = 검색 요약에 그 읍·면·동 주소가 보임). 이름만 확인된 장소는 쓸 수 없다."""
    from fact_check import GRADES, address_grade
    notes = g.get("area_notes")
    if notes is None:
        return []
    if not isinstance(notes, list) or len(notes) > AREA_NOTE_MAX:
        return [f"읍·면·동 한 줄(area_notes)은 목록이고 {AREA_NOTE_MAX}개까지"]
    errs = []
    legal = {row["읍면동"] for row in legal_rows(g["sido"], g["sigungu"])}
    covered = {r["dong"] for r in dongs} | {p for r in dongs for p in r.get("dong_parts", [])}
    seen = set()
    for n in notes:
        dong, line = str(n.get("dong", "")).strip(), str(n.get("line", "")).strip()
        tag = f"읍·면·동 한 줄 '{dong}'"
        if dong not in legal:
            errs.append(f"{tag}: {g['sigungu'] or g['sido']}의 법정 읍·면·동이 아님")
        if dong in covered:
            errs.append(f"{tag}: 동 페이지가 이미 있는 곳(동 목록에 나옴)")
        if dong in seen:
            errs.append(f"{tag}: 두 번 적힘")
        seen.add(dong)
        if len(re.findall(r"[다요]\.", line)) != 1 or not line.endswith(("다.", "요.")) or len(line) > AREA_LINE_MAX:
            errs.append(f"{tag}: 한 문장({AREA_LINE_MAX}자 이내)이어야 함")
        if m := (BAN_RE.search(line) or LINE_BAN_RE.search(line)):
            errs.append(f"{tag}: 금액·결과 약속 표현 '{m.group(0)}'")
        items = (n.get("fact_check") or {}).get("items") or []
        if not items:
            errs.append(f"{tag}: 사실 확인 기록(fact_check.items) 없음")
        for it in items:
            name, ev = str(it.get("name", "")).strip(), str(it.get("evidence", "")).strip()
            if not name or name not in line:
                errs.append(f"{tag}: 확인 기록의 이름 '{name}' 이 글에 없음")
            if not ev or dong not in ev:
                errs.append(f"{tag}: '{name}' 근거에 '{dong}' 이름이 없음(그 읍·면·동에 있다는 근거가 있어야 함)")
            if not re.match(r"^https?://\S+\.\S+", str(it.get("url", ""))):
                errs.append(f"{tag}: '{name}' 출처 주소 없음")
            if it.get("grade") not in GRADES:
                errs.append(f"{tag}: '{name}' 근거 등급은 {GRADES} 중 하나")
            elif it["grade"] == "summary_with_address" and address_grade(ev, dong) != "summary_with_address":
                errs.append(f"{tag}: '{name}' 요약 근거에 그 읍·면·동 주소(지번·도로명)가 안 보임")
        allowed = {str(it.get("name", "")) for it in items} | {g["sido"], g["sigungu"], *g["sigungu"].split(), dong} | legal
        for name in unverified_places(line, allowed):
            errs.append(f"{tag}: 확인 기록이 없는 장소 이름 '{name}'")
    return errs


def area_notes_html(g: dict, gu: str, esc) -> str:
    """동 목록 아래 "다른 읍·면·동" 칸. 링크 없는 카드(동 페이지를 새로 만들지 않고 구 페이지 안에서 깊게, 2026-11-18)."""
    notes = g.get("area_notes") or []
    if not notes:
        return ""
    # 모양은 이 칸 안에만 적는다(공통 템플릿 CSS 를 건드리면 구 페이지 전부가 바뀜 — proof_blocks 와 같은 방식)
    card = 'style="background:#fff;border:1px solid var(--line);border-radius:14px;padding:12px 14px"'
    return (f'<h3 class="area-title" style="margin:22px 0 0;font-size:17px">{esc(gu)}의 다른 읍·면·동 — 여기도 차 있는 자리로 갑니다</h3>'
            '<div class="gu-list area-notes">'
            + "".join(f'<div {card}><b style="display:block;font-size:16px">{esc(n["dong"])} 폐차</b>'
                      f'<span style="display:block;font-size:13px;color:#5E6E70;margin-top:2px">{esc(n["line"])}</span></div>' for n in notes)
            + "</div>")


def local_faq_problems(g: dict) -> list[str]:
    """지역에서 받은 질문(gu.json "local_faqs")의 문제. 줄마다 q·a·asked(YYYY-MM)·source(통화표|거래 기록부|폼·문자).
    금액·결과 약속·고객 정보·개인 상담 사정은 사례 글과 같은 검사(build_cases.banned_text)로 막고,
    네/아니요로 답할 질문은 답이 "네, …"·"아니요, …" + 이유로 시작해야 한다(variants.faq_answer_problem)."""
    from build_cases import banned_text
    faqs = g.get("local_faqs")
    if faqs is None:
        return []
    if not isinstance(faqs, list):
        return ["지역에서 받은 질문(local_faqs)은 목록"]
    errs = []
    for f in faqs:
        q, a = str(f.get("q", "")).strip(), str(f.get("a", "")).strip()
        tag = f"지역 질문 '{q[:20]}'"
        if not q or not a:
            errs.append(f"{tag}: 질문·답이 비었음")
        if not re.fullmatch(r"\d{4}-\d{2}", str(f.get("asked", ""))):
            errs.append(f"{tag}: asked 는 물은 달(YYYY-MM)")
        if f.get("source") not in LOCAL_FAQ_SOURCES:
            errs.append(f"{tag}: source 는 {LOCAL_FAQ_SOURCES} 중 하나(어디서 나온 질문인지)")
        text = f"{q} {a}"
        if m := (BAN_RE.search(text) or LINE_BAN_RE.search(text)):
            errs.append(f"{tag}: 금액·결과 약속 표현 '{m.group(0)}'")
        elif why := banned_text(text):
            errs.append(f"{tag}: {why}")
        if q and a and (why := V.faq_answer_problem(q, a)):  # FAQ 답 첫 문장 규칙(2026-10-10)은 지역 질문에도 같다
            errs.append(f"{tag}: {why}")
    return errs


def local_faqs(g: dict) -> list[tuple[str, str]]:
    """페이지에 보일 지역 질문(최근에 물은 것부터 LOCAL_FAQ_MAX 개)."""
    faqs = sorted(g.get("local_faqs") or [], key=lambda f: str(f.get("asked", "")), reverse=True)
    return [(f["q"].strip(), f["a"].strip()) for f in faqs[:LOCAL_FAQ_MAX]]


def faq_item_html(q: str, a_html: str, esc) -> str:
    """구·시 페이지 FAQ 한 칸(2026-12-11 "AI 답 모양"): 질문은 소제목(h3), 바로 아래 문단 첫 문장이 답.
    접는 모양(details)은 그대로라 화면은 같고, 질문이 문서 구조에서 소제목으로 읽힌다."""
    return f'<details><summary><h3 class="faq-q">{esc(q)}</h3></summary><p>{a_html}</p></details>'


def worry_line(c: dict) -> str:
    """가까운 지역 사례 목록에 붙이는 걱정 한 줄(깊은 사례만, 사례 카드 둘째 줄과 같은 글). 금지 표현이 섞이면 비운다."""
    import case_story
    worry = (c.get("story") or {}).get("걱정") if not c.get("thin") else ""
    line = case_story.first_sentence(case_story.shown(worry)) if worry else ""
    return "" if (BAN_RE.search(line) or LINE_BAN_RE.search(line)) else line


# 깊은 사례를 먼저 보일 구 페이지(2026-11-13): data/rival_targets.json 의 empty 를 약관(네이버 검색 API 특약 2.3·2.4) 때문에
# 지우면서, 그 순서를 쓰던 구 페이지가 11/18 전에 바뀌지 않게 우리 구 페이지 이름(slug)만 남김. 검색 순위·도메인은 없음.
# 11/18 뒤 문구 묶음에서 이 목록을 없앨지(모든 구 페이지를 같은 규칙으로) 정한다.
DEEP_FIRST_GU = {
    "busan-gijang", "busan-sasang", "chungbuk-chungju", "chungbuk-danyang", "chungbuk-goesan", "chungbuk-okcheon",
    "chungnam-yesan", "daegu-dalseong", "daegu-donggu", "gangwon-goseong", "gangwon-hongcheon", "gangwon-jeongseon",
    "gangwon-taebaek", "gangwon-yanggu", "gangwon-yangyang", "gyeongbuk-chilgok", "gyeongbuk-goryeong", "gyeongbuk-gumi",
    "gyeongbuk-gyeongju", "gyeongbuk-mungyeong", "gyeongbuk-pohang-bukgu", "gyeongbuk-pohang-namgu", "gyeongbuk-seongju",
    "gyeongbuk-yeongdeok", "gyeonggi-gwacheon", "gyeonggi-namyangju", "gyeonggi-uiwang", "gyeongnam-changnyeong",
    "gyeongnam-geochang", "gyeongnam-goseong", "gyeongnam-hadong", "gyeongnam-haman", "gyeongnam-hapcheon", "gyeongnam-jinju",
    "gyeongnam-milyang", "gyeongnam-sacheon", "gyeongnam-sancheong", "gyeongnam-tongyeong", "gyeongnam-uiryeong",
    "gyeongnam-yangsan", "incheon-jemulpo", "incheon-seohae", "incheon-yeongjong", "jeju-seogwipo", "jeonbuk-jangsu",
    "jeonbuk-muju", "jeonnam-damyang", "jeonnam-goheung", "jeonnam-gwangyang", "jeonnam-jangseong", "jeonnam-mokpo", "sejong",
    "ulsan-namgu",
}


def nearby_cases(slug: str, sido: str, cases: list[dict], n: int = 3, deep: bool = False) -> list[dict]:
    """같은 시·도의 다른 시군구 사례 최신 n건(그 구 사례가 모자랄 때 "가까운 지역 사례", 2026-10-20).
    DEEP_FIRST_GU 의 구 페이지(옛 '빈 땅', 2026-10-25 → 2026-11-13 고정 목록)는 깊은 사례(thin 아님)를 먼저 보이고 그다음 최신순.
    다른 시·도 사례는 지금처럼 붙이지 않는다."""
    from build_site import gu_slug, load_json
    others = [c for c in cases if c["sido"] == sido and gu_slug(c["sido"], c["sigungu"]) != slug
              and (ROOT / "cases" / f"{c['slug']}.html").exists()]
    others = sorted(others, key=lambda c: (c.get("date") or "", c["slug"]), reverse=True)
    if slug in DEEP_FIRST_GU or deep:  # deep = 깊은 구 표시(2026-11-18, deep_gu.py)
        others = sorted(others, key=lambda c: bool(c.get("thin")))  # 정렬이 안정적이라 같은 깊이 안에서는 최신순 그대로
    return others[:n]


def gu_cases(slug: str, cases: list[dict]) -> list[dict]:
    """이 구(세종은 시 전체)에서 진행한 사례, 최신순."""
    from build_site import gu_slug
    mine = [c for c in cases if gu_slug(c["sido"], c["sigungu"]) == slug]
    return sorted(mine, key=lambda c: c.get("date") or "", reverse=True)


def render_all(regions: list[dict], cfg: dict, gu_data: list[dict], groups: dict[str, list[dict]],
               cases: list[dict] | None = None, keep_dates: bool = False) -> tuple[list[str], list[str]]:
    """gu.json 의 구 페이지를 모두 렌더링한다. 잘못된 항목이 있으면 멈춘다.
    돌려주는 값: (내용이 바뀐 구 페이지 경로, sitemap 에서 뺄 예전 영문 주소 경로) — 둘 다 "gu/…" 형식."""
    # build_site 가 이 모듈을 부르므로 여기서 가져온다
    from build_site import (SIDO_SHORT, UPDATED_MARK, area_links_html, case_cards_html, contact_parts, esc, form_parts, gu_file, page_script,
                            business_jsonld, gu_rel, gu_title_names, page_jsonld, region_photos, region_photos_html, sido_link,
                            tel_text, with_updated_date)

    if not gu_data:
        return [], []
    cases = cases or []
    template = TEMPLATE.read_text(encoding="utf-8")
    dong_tpl = DONG_TEMPLATE.read_text(encoding="utf-8")
    style = re.search(r"<style>.*?</style>", dong_tpl, flags=re.DOTALL).group(0)
    sprite = re.search(r'<svg width="0" height="0"[^>]*>.*?</svg>', dong_tpl, flags=re.DOTALL).group(0)  # 아이콘 묶음
    # 견적 폼 전화번호 하이픈·Web3Forms 전송 스크립트도 동 페이지 것을 그대로 쓴다
    script = re.search(r"<script>\s*\(function \(\).*?</script>", dong_tpl, flags=re.DOTALL).group(0)
    base = cfg["site_base_url"].rstrip("/")
    phone_tel, phone_disp = cfg["phone_tel"], cfg["phone_display"]
    text_disp = cfg.get("text_reply_display") or ""

    # 같은 이름의 구(중구·동구 …)가 여러 시도에 있으면 제목에 시도 줄임 이름을 붙인다
    title_names = gu_title_names(groups)
    # 문장 묶음 번호(2026-12-23): 예전에는 "구 이름을 줄 세운 순번"으로 골라서, 새 구 페이지가 하나 생기면 그 뒤 순번이 모두 밀려
    # 기존 구 페이지 180~200장의 소개·상담·마무리 문장이 아침마다 통째로 바뀌었다(12/18 빠진 구 메우기부터 엿새).
    # 이제는 12/23 의 번호를 data/gu_variant_pins.json 에 못 박아 그대로 쓰고, 거기 없는 새 구는 이름으로 정해지는 번호를 쓴다.
    variant_pins = json.loads(VARIANT_PINS.read_text(encoding="utf-8")).get("pins", {}) if VARIANT_PINS.exists() else {}

    def variant_no(slug: str) -> int:
        return variant_pins[slug] if slug in variant_pins else V.stable_no("gu-variant:" + slug)

    problems = []
    changed = []
    dropped = []
    OUT.mkdir(exist_ok=True)
    for g in gu_data:
        dongs = sorted(groups.get(g["slug"], []), key=lambda r: r["dong"])
        errs = validate(g, dongs)
        if errs:
            problems.append(f"{g['slug']}: " + "; ".join(errs))
            continue
        sido, sigungu = g["sido"], g["sigungu"]
        # 조기폐차 줄("early_scrap": true)은 공고 파일에서 글을 만든다(2026-11-13, 칸과 날짜를 맞춤)
        info = with_registration(early_scrap.info_rows(g["public_info"], early_scrap.notice_for(sido, sigungu)), registration_row(sido, sigungu))
        gu = sigungu or SIDO_SHORT[sido]
        gu_full = " ".join(x for x in (sido, sigungu) if x)
        title_name = title_names.get(g["slug"], gu)
        i = variant_no(g["slug"])
        v_intro, v_consult, v_close = V.GU_INTRO[i % V.N], V.GU_CONSULT[(i + 2) % V.N], V.GU_CLOSING[(i + 4) % V.N]

        # 제목·설명은 고정 틀 하나 (2026-10-01). 단정 표현·가짜 숫자를 넣지 않는다
        meta_title = f"{title_name} 폐차장 · 폐차 | 출장 견인 · 말소증 문자 · 수출 비교 | 전화 {phone_disp}"
        # 설명 글에는 010 번호를 넣지 않는다(네이버가 "010-****-****"로 가림, 2026-10-16). 본문·버튼의 번호는 그대로
        text_part = " · 문자 상담 가능" if text_disp else ""
        # 설명글(2026-10-25 병한님 결정): 폐차값·수출값 둘 다 · 견인비 따로 없음 · 말소증 문자. 010 번호는 쓰지 않는다
        meta_desc = (f"{title_name} 전 지역 폐차 상담. 폐차값·수출값 둘 다 알려드리고 더 높은 쪽으로. "
                     f"견인비 따로 없음 · 말소증 문자로. 전화 {phone_disp}{text_part}.")
        canonical = f"{base}/{gu_rel(sido, sigungu)}"

        my_cases = gu_cases(g["slug"], cases)
        if my_cases:
            cases_sub = f"{gu}에서 진행한 실제 사례입니다. 지역은 카드마다 표시됩니다"
        else:
            cases_sub = f"{gu} 사례는 준비 중입니다. 유튜브와 블로그에서 실제 진행 사례를 보실 수 있습니다"

        intro_html = f"<p>{esc(g['intro'].strip())}</p>"
        if old_line := renamed_gu_line(sido, sigungu):      # 이름이 바뀐 구: 옛 이름 한 줄(2026-12-30)
            intro_html += f'\n        <p class="renamed-gu">{esc(old_line)}</p>'
        # 동 목록(2026-10-20 보강): 동 이름 + 그 동 페이지에서 이미 사실 확인을 거친 랜드마크 문장 첫 줄(regions.json 그대로)
        dong_list = "".join(
            f'<a href="../pages/{esc(r["slug"])}.html"><b>{esc(r["dong"])} 폐차</b><span>{esc(landmark_line(r))}</span></a>'
            for r in dongs
        ) or '<p class="note">동별 안내 준비 중</p>'  # 동 페이지가 없는 지방 시·군(2026-10-15)
        deep = isinstance(g.get("deep"), dict)  # 깊은 구 표시(2026-11-18, scripts/deep_gu.py)
        noted = {n["dong"] for n in g.get("area_notes") or []}
        others = [o for o in other_dongs(sido, sigungu, dongs) if o not in noted]
        other_html = (f'<p class="note other-dongs">{esc(gu)}의 그 밖의 읍·면·동: {esc(" · ".join(others))}</p>'
                      if others else "")
        # 그 구 사례가 3건보다 적으면 같은 시·도의 다른 시군구 사례 최신 3건을 뒤에 붙인다(2026-10-20).
        # 2026-12-11 병한님 덧붙임: 거리를 드러내는 말("가까운 지역 사례", 2026-10-09 규칙)과 "사례는 아직 없어" 문장을 빼고,
        # 그 구 사례가 0건이면 칸 제목을 "{시·도} 지역 최근 폐차 사례"로(사례마다 실제 지역 이름은 그대로)
        nearby = nearby_cases(g["slug"], sido, cases, deep=deep) if len(my_cases) < 3 else []
        sido_area = f"{SIDO_SHORT[sido]} 지역 최근 폐차 사례"
        cases_title = f"{gu} 폐차 사례"
        if not my_cases and nearby:
            cases_title = sido_area
            cases_sub = f"{SIDO_SHORT[sido]}에서 진행한 실제 사례입니다. 사례마다 실제 지역을 적었습니다"
        nearby_head = "" if not my_cases else f'<h3 class="nearby-title">{esc(sido_area)}</h3>'
        nearby_html = (nearby_head + '<ul class="nearby-cases">' + "".join(
            f'<li><a href="../cases/{esc(c["slug"])}.html">{esc(c["title"])}</a>'
            + (f'<em style="display:block;font-style:normal;font-size:14px;margin-top:2px">“{esc(worry_line(c))}”</em>'
               if deep and worry_line(c) else "")  # 깊은 구: 깊은 사례의 걱정 한 줄
            + f'<span>{esc(" ".join(x for x in (c["sigungu"] or SIDO_SHORT[sido], c["dong"]) if x))} 작업 사례'
            + (f' · {esc(c["date"])}' if c.get("date") else "") + "</span></li>" for c in nearby) + "</ul>") if nearby else ""
        # 카드(MAX_CASES 건)에 못 든 그 구 사례는 "지난 사례" 목록으로 잇는다(2026-12-01, 12월 사이트 점검의 고아 페이지 1장:
        # 경기 광주시 사례 9건 가운데 가장 오래된 것이 어디에도 안 걸려 있었음). 가까운 지역 사례와 같은 모양(제목 링크 + 지역·날짜)
        older = my_cases[MAX_CASES:]
        older_html = (f'<h3 class="nearby-title">{esc(gu)} 지난 사례</h3><ul class="nearby-cases">' + "".join(
            f'<li><a href="../cases/{esc(c["slug"])}.html">{esc(c["title"])}</a>'
            f'<span>{esc(" ".join(x for x in (c["sigungu"] or SIDO_SHORT[sido], c["dong"]) if x))} 작업 사례'
            + (f' · {esc(c["date"])}' if c.get("date") else "") + "</span></li>" for c in older) + "</ul>") if older else ""
        # 구마다 다른 질문 3개 + 실제 통화 FAQ 풀에서 4개(2026-10-03)
        # 조기폐차 공고가 확인된 시·도(2026-11-12, data/early_scrap_notices.json)는 안심 FAQ 바로 뒤에 조기폐차 FAQ 3개.
        # 지역 FAQ 답에 공고 마감일이 있으면 마감 다음 날부터 "마감했습니다" 답으로(2026-11-13, early_scrap.closed_faqs)
        es_notice = early_scrap.notice_for(sido, sigungu)  # 시·군 공고가 먼저(2026-11-24)
        # 깊은 구(2026-11-18): 그 시·군 손님이 실제로 물은 질문(local_faqs)을 안심 FAQ 바로 뒤에. 통화 FAQ 풀과 같은 질문은 한 번만
        mine_q = local_faqs(g)
        asked = {q for q, _ in mine_q}
        faqs = ([V.far_faq(gu)] + mine_q + early_scrap.closed_faqs([tuple(qa) for qa in g["faqs"]], es_notice)
                + [qa for qa in V.call_faqs("gu:" + g["slug"], 4) if qa[0] not in asked])  # 맨 위 안심 FAQ(2026-10-16)
        if es_notice:
            faqs = faqs[:1] + early_scrap.faqs(es_notice) + faqs[1:]
        # 관청 소식(2026-12-11, scripts/region_news.py): 조기폐차 칸에 이미 나온 공고는 빼고, 최근 방치·영치 소식으로 FAQ 하나
        es_urls = {x.get("url") for x in (es_notice or {}).get("sources", [])}
        if (nf := region_news.news_faq(g["slug"], gu, es_urls)) and nf[0] not in {q for q, _ in faqs}:
            n_own = 1 + len(mine_q) + len(g["faqs"]) + (len(early_scrap.faqs(es_notice)) if es_notice else 0)
            faqs = faqs[:n_own] + [nf] + faqs[n_own:]  # 구 질문 뒤, 통화 FAQ 앞
        # 손님이 치는 말 시험(2026-12-30, scripts/phrase_test.py): 넣는 묶음에만, 안심 FAQ 바로 뒤에 질문 둘(절차·서류)
        have_q = {q for q, _ in faqs}
        pf = [qa for qa in phrase_test.faqs(g["slug"], gu) if qa[0] not in have_q]
        if len(pf) > 1:      # 서류 질문을 넣는 쪽은, 같은 것을 묻는 통화 질문("폐차하려면 서류 뭐가 필요해요?")을 겹쳐 싣지 않는다
            faqs = [qa for qa in faqs if not phrase_test.same_as_documents_question(qa[0])]
        faqs = faqs[:1] + pf + faqs[1:]
        faq_html = "\n      ".join(faq_item_html(q, tel_text(esc(a)), esc) for q, a in faqs)
        info_rows = "\n        ".join(
            f'<tr><th>{esc(row["label"])}</th><td>{esc(info_value(row))}'
            f'<small>출처: <a href="{esc(row["url"])}" target="_blank" rel="noopener noreferrer">{esc(row["source"])}</a></small></td></tr>'
            for row in info
        )
        crumbs = [{"@type": "ListItem", "position": 1, "name": "전체 지역", "item": f"{base}/"}]
        si_href = sido_link(sido) if sigungu else None  # 시·도 페이지(/si/, 2026-10-02)가 있으면 링크
        if si_href:
            # 탐색경로 구조화 데이터에는 실제로 있는 페이지 칸만 넣는다(2026-10-20, 구글 "'item' 입력란 누락" 오류).
            # 시·도 페이지가 아직 없으면 그 칸을 빼고 번호를 다시 매기며, 생기면 다음 빌드 때 저절로 들어간다.
            # 화면의 길 안내 글자(crumb_html)는 시·도 이름을 그대로 보여 준다
            from build_si import si_rel
            crumbs.append({"@type": "ListItem", "position": 2, "name": SIDO_SHORT[sido], "item": f"{base}/{si_rel(sido)}"})
        crumbs.append({"@type": "ListItem", "position": len(crumbs) + 1, "name": gu, "item": canonical})
        jsonld = [
            {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]},
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": crumbs},
            business_jsonld(gu_full, canonical, og_image.url(gu_file(sido, sigungu)[:-5], base), phone_disp),
        ]
        # 길 안내: 서울 › 종로구 (구 이름은 이 페이지라 링크 없음, 시·도 페이지가 있으면 시·도 이름에 링크)
        si_html = f'<a href="{esc(si_href)}">{esc(SIDO_SHORT[sido])}</a>' if si_href else esc(SIDO_SHORT[sido])
        crumb_html = '<nav class="crumbs" aria-label="지역 경로">' + " › ".join(
            ([si_html] if sigungu else []) + [esc(gu)]) + "</nav>"

        values = {
            "ANALYTICS_BODY": analytics.body_end_html(cfg),
            "ANALYTICS": analytics.head_html(cfg, "gu", analytics.region_name(SIDO_SHORT[sido], sigungu)),
            "META_TITLE": esc(meta_title), "SITE_NAME": esc(cfg["site_name"]), "META_DESC": esc(meta_desc), "CANONICAL": canonical,
            "JSONLD": json.dumps(jsonld, ensure_ascii=False),
            "PAGE_JSONLD": page_jsonld(meta_title, canonical),
            "AREA_LINKS": area_links_html(regions, gu_data, here_gu=g),
            "STYLE": style, "SPRITE": sprite, "BREADCRUMB": crumb_html,
            # 첫 화면(2026-10-13, scripts/first_screen.py)과 폼 바로 아래 "왜 비교해 드리나"
            "TYPE_LINKS": guide_links_html(),
            "HERO_TOP": hero_top_html(cfg, gu, form_parts(cfg, " ".join(x for x in (SIDO_SHORT[sido], sigungu) if x), gu_full, canonical, meta_title),
                                      crumb=crumb_html, updated=UPDATED_MARK),
            "WHY_BLOCK": why_block_html(f"{gu_full} 폐차 상담 · 당일 접수", V.fill(v_intro["hero"], gu=gu), cfg, gu),
            "GU": esc(gu), "GU_FULL": esc(gu_full), "GU_TOPIC": esc(V.fill("{gu}{은는}", gu=gu)),
            "HERO_SUB": esc(V.fill(v_intro["hero"], gu=gu)),
            "INTRO_HTML": intro_html,
            "LIST_SUB": esc(V.fill(v_intro["list"], gu=gu) if dongs else
                            f"{gu} 동별 안내 페이지는 차례로 늘어납니다. 동과 상관없이 {gu} 어디든 전화 한 통이면 기사가 차 있는 자리로 갑니다."),
            "DONG_LIST_HTML": dong_list,
            "OTHER_DONGS_HTML": other_html,
            "AREA_NOTES_HTML": area_notes_html(g, gu, esc),  # 깊은 구: 주민 많은 읍·면·동 한 줄(2026-11-18)
            "NEARBY_CASES_HTML": nearby_html + older_html,
            # 최근 진행한 차·손님 후기(2026-11-05, scripts/proof_blocks.py, 기록 0건이면 빈칸)
            "PROOF_HTML": proof_blocks.gu_html(sido, sigungu),
            "FAQ_HTML": faq_html,
            "EARLY_SCRAP_HTML": early_scrap.section_html(es_notice, gu, cfg, esc, tel_text),
            "INFO_ROWS": info_rows,
            "REGION_NEWS_HTML": region_news.section_html(g["slug"], gu, esc, es_urls),
            "CHECKED_ON": esc(g.get("checked_on", "")),
            "UPDATED_ON": UPDATED_MARK,
            "CASES_SUB": esc(cases_sub),
            "CASES_TITLE": esc(cases_title),
            # "○○에서 최근 받은 문의"(2026-12-11, 최근 90일 문의의 차 종류·상황 묶음만, 0건이면 빈칸)
            "RECENT_ASKS_HTML": proof_blocks.asks_html({gu_file(sido, sigungu)}, gu),
            "CASES_HTML": case_cards_html(my_cases[:MAX_CASES]),
            "CASE_PHOTOS_HTML": region_photos_html(region_photos(cases, sido, sigungu, shown=my_cases[:MAX_CASES])),
            "CONSULT_TEXT": tel_text(esc(V.fill(v_consult, phone=phone_disp))),
            "CLOSING_H2": esc(V.fill(v_close, gu=gu)).replace("&lt;br&gt;", "<br>"),
            "PHONE_TEL": phone_tel, "PHONE_DISPLAY": phone_disp,
            "YOUTUBE_URL": esc(cfg["youtube_url"]), "BLOG_URL": esc(cfg["blog_url"]),
            **contact_parts(cfg, gu),
            **form_parts(cfg, " ".join(x for x in (SIDO_SHORT[sido], sigungu) if x), gu_full, canonical, meta_title),
            "SCRIPT": page_script(script, cfg),
            # 대표 이미지(og:image, 2026-10-10): og/{구 파일 이름}.png, "{시군구} 폐차장" + 대표번호
            **og_image.parts(gu_file(sido, sigungu)[:-5], title_name, base, phone_disp, suffix="폐차장"),
            "OG_IMG_HTML": "",  # 사례 칸 옆에는 실제 사례 사진만, 없으면 비움(2026-10-22 눈가리개 감사 5번)
        }
        cleaned = re.sub(r"<!DOCTYPE html>\s*<!--.*?-->", "<!DOCTYPE html>", template, count=1, flags=re.DOTALL)

        def sub(m: re.Match) -> str:
            if m.group(1) not in values:
                raise KeyError(f"구 템플릿 자리 {m.group(1)} 에 대응하는 값이 없습니다")
            return values[m.group(1)]

        html_text = re.sub(r"\{\{(\w+)\}\}", sub, cleaned)
        # 그 구 사례가 0건이면 순서를 "관청 소식(공공 정보)·자주 묻는 질문 → 지역 사례"로(2026-12-11 덧붙임 4번)
        if not my_cases:
            info_sec = re.search(r'  <section id="public-info">.*?</section>\n', html_text, flags=re.DOTALL)
            if info_sec:
                html_text = html_text.replace(info_sec.group(0), "", 1).replace("<!--NEWS_FIRST-->", info_sec.group(0) + "\n", 1)
        html_text = html_text.replace("<!--NEWS_FIRST-->", "")
        # 하단 바 칸 비율은 동 페이지 스타일의 {{BAR_COLS}} 자리를 그대로 채운다
        html_text = html_text.replace("{{BAR_COLS}}", contact_parts(cfg, gu)["BAR_COLS"])
        out = OUT / gu_file(sido, sigungu)
        old_text = out.read_text(encoding="utf-8") if out.exists() else None
        html_text = with_updated_date(html_text, old_text, keep_dates=keep_dates, path=out,
                                      alt_paths=(f"gu/{g['slug']}.html",))  # 예전 영문 주소로 처음 만든 날
        if old_text != html_text:
            out.write_text(html_text, encoding="utf-8")
            changed.append(gu_rel(sido, sigungu))
            print(f"렌더링: gu/{out.name}")

        # 예전 영문 주소가 있으면 새 한글 주소로 넘겨주는 페이지로 둔다(sitemap 에서는 뺀다)
        legacy = OUT / f"{g['slug']}.html"
        if legacy.exists():
            stub = redirect_html(esc(gu), out.name, canonical)
            if legacy.read_text(encoding="utf-8") != stub:
                legacy.write_text(stub, encoding="utf-8")
                print(f"자동 이동: gu/{legacy.name} → gu/{out.name}")
            dropped.append(f"gu/{legacy.name}")
    if problems:
        raise SystemExit("구 페이지를 만들 수 없음:\n  " + "\n  ".join(problems))
    return changed, dropped


def main() -> None:
    from build_site import CASES_INDEX, CONFIG, GU_DATA, REGIONS, gu_groups, load_json
    from sitemap_lib import update_sitemap

    regions = load_json(REGIONS)
    changed, dropped = render_all(regions, load_json(CONFIG), load_json(GU_DATA, default=[]), gu_groups(regions),
                                  load_json(CASES_INDEX, default=[]))
    update_sitemap(ROOT, [], paths=changed, drop=dropped)
    print(f"완료: 구 페이지 {len(changed)}개 변경")


if __name__ == "__main__":
    main()
