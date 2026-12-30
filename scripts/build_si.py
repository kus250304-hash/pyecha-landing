"""
data/si.json + data/gu.json 으로 시·도 페이지(si/<시도 줄임 이름>-폐차장.html)를 만든다(2026-10-02).
역할은 그 시·도의 구 페이지를 모아 잇는 허브다. 랜드마크·소개 문장은 넣지 않는다.

사용법
  python3 scripts/build_si.py              # si.json 의 시·도 페이지 전부 (build_site.py 도 끝에 이 함수를 부른다)
  python3 scripts/build_si.py candidates   # 만들 수 있는데 아직 없는 시·도와 si.json 뼈대 (파일을 바꾸지 않음)

조건: 그 시·도에 구 페이지(data/gu.json)가 3개 이상(MIN_GU_PAGES). 예외(2026-10-20 병한님 결정, SI_EXCEPTIONS):
제주(시가 제주시·서귀포시 둘뿐)는 구 페이지가 1개 이상이면 만든다. 세종은 같은 날 만들었다가 구 페이지
(gu/세종-폐차장.html)와 제목이 겹쳐 되돌렸다(병한님 3번 결정): 시·도 페이지를 만들지 않고 data/si_held.json 에 보류,
이미 알린 si/세종-폐차장.html 은 구 페이지로 넘겨주는 자동 이동 페이지로 둔다(SI_REDIRECTS, 사이트맵에는 안 들어감).
si.json·si_held.json 에 있는 시·도는 후보에서 빠진다.

si.json 항목 (확인된 것만 넣는다. 못 채우면 data/si_held.json 에 이유와 함께 보류)
  {
    "sido": "서울특별시",
    "faqs": [["질문", "답"], ...],                       # 3개, 그 시·도 이름이 들어간 주제 문구(docs/keyword-insights-2026-10-02.md 4절)
    "public_info": [{"label", "value", "source", "url"}], # 공식 출처가 있는 줄만(말소등록 관청·조기폐차 공고 등)
    "dropped_info": ["확인 못 해 뺀 항목과 이유"],       # 보고용, 페이지에는 안 나옴
    "checked_on": "YYYY-MM-DD"
  }

페이지 내용: 첫 화면 전화·문자 버튼과 폼(동·구 페이지와 같은 핵심 문장), 그 시·도 구 페이지 목록(있는 구만, "준비 중" 없음),
구 → 동 목록(그 시·도의 동 페이지 전부를 시·군·구별로 묶음, 2026-10-20 — 첫 화면 → 시·도 → 동이 2클릭),
진행 순서, FAQ 3개(+ 실제 통화 FAQ 4개, variants.call_faqs), 그 시·도 사례 카드(최신 6건), 공공 정보, 등록 폐차장 고지.
제목은 고정 틀 하나: "{시도 줄임} 폐차장 · 폐차 | 시·군·구별 출장 폐차 · 수출 비교 · 조기폐차 안내 | 전화 1600-6011".
빌더가 막는 것: 구 페이지 3개 미만, FAQ 3개가 아님, 공공 정보 없음·출처 주소 없음, 금액·결과 약속·단정 표현.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_gu import BAN_RE, INFO_GRADES, faq_item_html, info_value
import og_image
import proof_blocks
import analytics
from first_screen import hero_top_html, why_block_html
from build_guide import guide_links_html

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "si-landing.html"
DONG_TEMPLATE = ROOT / "templates" / "region-landing-v2.html"
OUT = ROOT / "si"
SI_DATA = ROOT / "data" / "si.json"
SI_HELD = ROOT / "data" / "si_held.json"
MIN_GU_PAGES = 3
SI_EXCEPTIONS = {"제주특별자치도"}  # 구 페이지 1개 이상이면 만듦(2026-10-20)
# 시·도 페이지 대신 자동 이동 페이지로 두는 주소: si/ 파일 이름 → (지역 이름, 옮겨 갈 경로). 2026-10-20 세종
SI_REDIRECTS = {"세종-폐차장.html": ("세종", "gu/세종-폐차장.html")}
MAX_CASES = 6


# 행정구역 통합으로 이름이 바뀐 시·도: 시·도 페이지 제목·H1·첫 문단에 한 번씩 옛 이름을 같이 쓴다(2026-10-22).
# check_pages 는 이 시·도 페이지에서만 SI_OLD_SIDOS 의 옛 이름을 다른 시·도 이름으로 보지 않는다
SI_OLD_NAMES = {"전남광주통합특별시": "광주·전남 (옛 광주광역시·전라남도)"}
SI_OLD_SIDOS = {"전남광주통합특별시": {"광주광역시", "전라남도"}}

def si_file(sido: str) -> str:
    from build_site import SIDO_SHORT
    return f"{SIDO_SHORT[sido]}-폐차장.html"


def redirect_html(label: str, target: str, target_abs: str) -> str:
    """si/ 안의 옛 주소를 다른 페이지로 넘겨주는 자동 이동 페이지(meta refresh, canonical 은 옮겨 갈 주소)."""
    rel = "../" + quote(target)
    return ("<!DOCTYPE html>\n<html lang=\"ko\">\n<head>\n<meta charset=\"utf-8\">\n"
            f"<title>{label} 폐차 상담 페이지로 이동합니다</title>\n"
            f"<link rel=\"canonical\" href=\"{target_abs}\">\n"
            "<link rel=\"icon\" href=\"../favicon.ico\" sizes=\"any\">\n"
            f"<meta http-equiv=\"refresh\" content=\"0; url={rel}\">\n"
            f"<script>location.replace(\"{rel}\");</script>\n"
            "</head>\n<body>\n"
            f"<p><a href=\"{rel}\">{label} 폐차 상담 페이지로 이동</a></p>\n"
            "</body>\n</html>\n")


def si_og_stem(sido: str) -> str:
    """대표 이미지 파일 이름(og/<stem>.png). 세종처럼 구 페이지(gu/세종-폐차장.html)와 파일 이름이 같으면
    서로 덮어쓰지 않게 앞에 "si-" 를 붙인다(2026-10-20)."""
    stem = si_file(sido)[:-5]
    return "si-" + stem if (ROOT / "gu" / si_file(sido)).exists() else stem


def si_rel(sido: str) -> str:
    return "si/" + quote(si_file(sido))


def gu_of(sido: str, gu_data: list[dict]) -> list[dict]:
    """그 시·도의 구 페이지. 시군구가 빈 것(세종 시 전체 페이지)은 SI_EXCEPTIONS 에 있을 때만 넣는다."""
    return sorted((g for g in gu_data if g["sido"] == sido and (g["sigungu"] or sido in SI_EXCEPTIONS)),
                  key=lambda g: g["sigungu"])


def min_gu(sido: str) -> int:
    return 1 if sido in SI_EXCEPTIONS else MIN_GU_PAGES


def dong_list_html(regions: list[dict], gu_data: list[dict], sido: str, esc, gu_file) -> str:
    """구 → 동 목록(2026-10-20): 그 시·도의 동 페이지 전부를 시·군·구별로 묶는다. 구 페이지가 있으면 구 이름에 링크."""
    from build_site import SIDO_SHORT
    gu_keys = {(g["sido"], g["sigungu"]) for g in gu_data}
    groups: dict[str, list[dict]] = {}
    for r in regions:
        if r["sido"] == sido and (ROOT / "pages" / f'{r["slug"]}.html').exists():
            groups.setdefault(r["sigungu"], []).append(r)
    if not groups:
        return ""
    out = []
    for sigungu in sorted(groups):
        name = sigungu or SIDO_SHORT[sido]
        head = (f'<a href="../gu/{esc(gu_file(sido, sigungu))}">{esc(name)}</a>' if (sido, sigungu) in gu_keys else esc(name))
        links = "".join(f'<a href="../pages/{esc(r["slug"])}.html">{esc(r["dong"])}</a>'
                        for r in sorted(groups[sigungu], key=lambda r: r["dong"]))
        out.append(f'<div class="dong-group"><h3>{head} <small>동 {len(groups[sigungu])}곳</small></h3>'
                   f'<div class="neighbors">{links}</div></div>')
    return ('<h3 class="dong-title">동별 상담 페이지</h3><div class="dong-groups">' + "".join(out) + "</div>")


def load_si() -> list[dict]:
    return json.loads(SI_DATA.read_text(encoding="utf-8")) if SI_DATA.exists() else []


def si_sidos() -> set[str]:
    """시·도 페이지가 있는(si.json 에 있는) 시·도. 길 안내·맨 아래 링크·첫 화면이 이걸 보고 링크를 단다."""
    return {s["sido"] for s in load_si()}


def candidates(gu_data: list[dict]) -> list[str]:
    done = si_sidos() | ({s["sido"] for s in json.loads(SI_HELD.read_text(encoding="utf-8"))} if SI_HELD.exists() else set())
    from build_index import SIDO_ORDER
    return [s for s in SIDO_ORDER if s not in done and len(gu_of(s, gu_data)) >= min_gu(s)]


def validate(s: dict, gus: list[dict]) -> list[str]:
    errs = []
    if len(gus) < min_gu(s["sido"]):
        errs.append(f"구 페이지 {len(gus)}개 ({min_gu(s['sido'])}개 이상이어야 함)")
    faqs = s.get("faqs") or []
    if len(faqs) != 3 or any(len(qa) != 2 or not all(x.strip() for x in qa) for qa in faqs):
        errs.append("FAQ 는 질문·답 3쌍")
    info = s.get("public_info") or []
    if not info:
        errs.append("공공 정보가 한 줄도 없음 (검색 요약으로라도 확인된 줄이 없으면 이 시·도는 보류)")
    for row in info:
        if not all(str(row.get(k, "")).strip() for k in ("label", "value", "source")) or not re.match(r"^https?://\S+\.\S+", row.get("url", "")):
            errs.append(f"공공 정보 '{row.get('label')}' 에 내용·출처·주소 중 빠진 것 있음")
        if row.get("grade") not in INFO_GRADES:
            errs.append(f"공공 정보 '{row.get('label')}' 의 근거 등급(grade)은 {INFO_GRADES} 중 하나여야 함")
    m = BAN_RE.search(" ".join([x for qa in faqs for x in qa] + [r.get("value", "") for r in info]))
    if m:
        errs.append(f"금액·결과 약속 표현 '{m.group(0)}'")
    return errs


def render_all(regions: list[dict], cfg: dict, gu_data: list[dict], cases: list[dict] | None = None,
               keep_dates: bool = False) -> list[str]:
    """si.json 의 시·도 페이지를 모두 렌더링한다. 잘못된 항목이 있으면 멈춘다. 내용이 바뀐 경로("si/…")를 돌려준다."""
    from build_site import (SIDO_SHORT, UPDATED_MARK, area_links_html, case_cards_html, contact_parts, esc, form_parts, page_script,
                            gu_file, josa, page_jsonld, tel_text, with_updated_date, business_jsonld)
    import variants as V
    from vehicle_stats import registration_row_sido, with_registration

    si_data = load_si()
    if not si_data:
        return []
    cases = cases or []
    template = TEMPLATE.read_text(encoding="utf-8")
    dong_tpl = DONG_TEMPLATE.read_text(encoding="utf-8")
    style = re.search(r"<style>.*?</style>", dong_tpl, flags=re.DOTALL).group(0)
    sprite = re.search(r'<svg width="0" height="0"[^>]*>.*?</svg>', dong_tpl, flags=re.DOTALL).group(0)
    script = re.search(r"<script>\s*\(function \(\).*?</script>", dong_tpl, flags=re.DOTALL).group(0)
    base = cfg["site_base_url"].rstrip("/")
    phone_tel, phone_disp = cfg["phone_tel"], cfg["phone_display"]
    text_disp = cfg.get("text_reply_display") or ""
    dong_count: dict[tuple[str, str], int] = {}
    for r in regions:
        dong_count[(r["sido"], r["sigungu"])] = dong_count.get((r["sido"], r["sigungu"]), 0) + 1

    problems, changed = [], []
    OUT.mkdir(exist_ok=True)
    # 문장 묶음 번호 못 박음(2026-12-24): 예전에는 si.json 에 적힌 순번(i)으로 상담·마무리 문장을 골라, 순서가 바뀌면 다른
    # 시·도 페이지 글이 바뀌었다. 이제 data/si_variant_pins.json 의 번호를 쓰고, 거기 없는 새 시·도는 이름으로 정해지는 번호.
    pin_file = ROOT / "data" / "si_variant_pins.json"
    si_pins = json.loads(pin_file.read_text(encoding="utf-8")).get("pins", {}) if pin_file.exists() else {}
    for s in si_data:
        sido = s["sido"]
        i = si_pins[sido] if sido in si_pins else V.stable_no("si-variant:" + sido)
        gus = gu_of(sido, gu_data)
        errs = validate(s, gus)
        if errs:
            problems.append(f"{sido}: " + "; ".join(errs))
            continue
        si = SIDO_SHORT[sido]
        import early_scrap  # 조기폐차 줄("early_scrap": true)은 공고 파일에서(2026-11-13)
        info = with_registration(early_scrap.info_rows(s["public_info"], early_scrap.notice_for(sido)), registration_row_sido(sido))  # 등록대수 줄은 통계 파일에서(2026-10-03)
        # 통합 전 이름 병기(2026-10-22 눈가리개 감사 9번): 제목·H1·첫 문단에 한 번씩. 다른 시·도는 그대로
        old = SI_OLD_NAMES.get(sido)
        si_label = f"{si} · {old}" if old else si
        meta_title = f"{si_label} 폐차장 · 폐차 | 시·군·구별 출장 폐차 · 수출 비교 · 조기폐차 안내 | 전화 {phone_disp}"
        # 설명 글에는 010 번호를 넣지 않는다(네이버가 "010-****-****"로 가림, 2026-10-16). 본문·버튼의 번호는 그대로
        text_part = " · 문자 상담 가능" if text_disp else ""
        # 설명글(2026-10-25 병한님 결정): 폐차값·수출값 둘 다 · 견인비 따로 없음. 010 번호는 쓰지 않는다
        meta_desc = (f"{sido} 폐차 상담. 시·군·구 어디든 차 있는 자리로 갑니다. 폐차값·수출값 둘 다 알려드리고 더 높은 쪽으로. "
                     f"견인비 따로 없음. 전화 {phone_disp}{text_part}.")
        canonical = f"{base}/{si_rel(sido)}"

        gu_list = "".join(
            f'<a href="../gu/{esc(gu_file(g["sido"], g["sigungu"]))}"><b>{esc(g["sigungu"] or si)} 폐차장</b>'
            + (f'<span>동별 상담 페이지 {dong_count[(g["sido"], g["sigungu"])]}곳</span></a>' if dong_count.get((g["sido"], g["sigungu"]))
               else '<span>동별 안내 준비 중</span></a>')
            for g in gus
        )
        # 시 전체 쪽(2026-12-30, scripts/build_city.py): 구가 있는 큰 시는 구 목록 맨 앞에 "○○시 폐차장" 한 칸(같은 si/ 폴더라 파일 이름만)
        import build_city
        gu_list = "".join(
            f'<a href="{esc(build_city.city_file(c))}"><b>{esc(c)} 폐차장</b>'
            f'<span>{esc(c)} 구 {len(build_city.gus_of(sido, c, gu_data))}곳 한눈에 보기</span></a>'
            for c in build_city.cities_of(sido) if len(build_city.gus_of(sido, c, gu_data)) >= build_city.MIN_GU) + gu_list
        dong_list = dong_list_html(regions, gu_data, sido, esc, gu_file)
        my_cases = sorted((c for c in cases if c["sido"] == sido), key=lambda c: c.get("date") or "", reverse=True)
        cases_sub = (f"{si}에서 진행한 실제 사례입니다. 지역은 카드마다 표시됩니다" if my_cases
                     else f"{si} 사례는 준비 중입니다. 유튜브와 블로그에서 실제 진행 사례를 보실 수 있습니다")
        # 시·도마다 다른 질문 3개 + 실제 통화 FAQ 풀에서 4개(2026-10-03)
        import early_scrap
        faqs = ([V.far_faq(si)] + early_scrap.closed_faqs([tuple(qa) for qa in s["faqs"]], early_scrap.notice_for(sido))
                + V.call_faqs("si:" + sido, 4))  # 맨 위 안심 FAQ(2026-10-16), 마감일 든 답은 마감 뒤 바꿈(2026-11-13)
        import early_scrap  # 조기폐차 칸(2026-11-12): 공고가 확인된 시·도만, 안심 FAQ 바로 뒤에 FAQ 3개
        es_notice = early_scrap.notice_for(sido)
        if es_notice:
            faqs = faqs[:1] + early_scrap.faqs(es_notice) + faqs[1:]
        # 관청 소식(2026-12-11, scripts/region_news.py, 시·도 페이지는 "si:시·도" 키): 최근 방치·영치 소식으로 FAQ 하나
        import region_news
        es_urls = {x.get("url") for x in (es_notice or {}).get("sources", [])}
        news_key = "si:" + sido
        if (nf := region_news.news_faq(news_key, si, es_urls)) and nf[0] not in {q for q, _ in faqs}:
            n_own = 1 + len(s["faqs"]) + (len(early_scrap.faqs(es_notice)) if es_notice else 0)
            faqs = faqs[:n_own] + [nf] + faqs[n_own:]
        faq_html = "\n      ".join(faq_item_html(q, tel_text(esc(a)), esc) for q, a in faqs)
        info_rows = "\n        ".join(
            f'<tr><th>{esc(row["label"])}</th><td>{esc(info_value(row))}'
            f'<small>출처: <a href="{esc(row["url"])}" target="_blank" rel="noopener noreferrer">{esc(row["source"])}</a></small></td></tr>'
            for row in info
        )
        jsonld = [
            {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]},
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "전체 지역", "item": f"{base}/"},
                {"@type": "ListItem", "position": 2, "name": si, "item": canonical}]},
            business_jsonld(sido, canonical, og_image.url(si_og_stem(sido), base), phone_disp),
        ]
        si_crumb = f'<nav class="crumbs" aria-label="지역 경로"><a href="../index.html">전체 지역</a> › {esc(si)}</nav>'
        values = {
            "ANALYTICS_BODY": analytics.body_end_html(cfg),
            "ANALYTICS": analytics.head_html(cfg, "si", si),
            "META_TITLE": esc(meta_title), "SITE_NAME": esc(cfg["site_name"]), "META_DESC": esc(meta_desc), "CANONICAL": canonical,
            "JSONLD": json.dumps(jsonld, ensure_ascii=False), "PAGE_JSONLD": page_jsonld(meta_title, canonical),
            "AREA_LINKS": area_links_html(regions, gu_data, here_si=sido),
            "STYLE": style, "SPRITE": sprite,
            "BREADCRUMB": si_crumb,
            # 첫 화면(2026-10-13, scripts/first_screen.py)과 폼 바로 아래 "왜 비교해 드리나"
            "TYPE_LINKS": guide_links_html(),
            "HERO_TOP": hero_top_html(cfg, si_label, form_parts(cfg, si, sido, canonical, meta_title), crumb=si_crumb, updated=UPDATED_MARK),
            "WHY_BLOCK": why_block_html(f"{sido} 폐차 상담 · 당일 접수", f"{sido} 어디든 전화 한 통이면 기사가 차 있는 곳으로 갑니다.", cfg, si),
            "SI": esc(si), "SI_FULL": esc(f"{sido} — {old}" if old else sido), "SI_JOSA": josa(sido, "은", "는"),
            "GU_LIST_HTML": gu_list, "DONG_LIST_HTML": dong_list, "FAQ_HTML": faq_html, "INFO_ROWS": info_rows,
            "REGION_NEWS_HTML": region_news.section_html(news_key, si, esc, es_urls),
            "EARLY_SCRAP_HTML": early_scrap.section_html(es_notice, si, cfg, esc, tel_text),
            "CHECKED_ON": esc(s.get("checked_on", "")), "UPDATED_ON": UPDATED_MARK,
            "CASES_SUB": esc(cases_sub), "CASES_HTML": case_cards_html(my_cases[:MAX_CASES]), "CASE_PHOTOS_HTML": "",
            # "○○에서 최근 받은 문의"(2026-12-11): 이 시·도의 구 페이지로 온 최근 90일 문의, 차 종류·상황 묶음만
            "RECENT_ASKS_HTML": proof_blocks.asks_html({gu_file(g["sido"], g["sigungu"]) for g in gu_data if g["sido"] == sido}, si),
            "CONSULT_TEXT": tel_text(esc(V.fill(V.GU_CONSULT[i % V.N], phone=phone_disp))),
            "CLOSING_H2": esc(V.fill(V.GU_CLOSING[(i + 2) % V.N], gu=si)).replace("&lt;br&gt;", "<br>"),
            "PHONE_TEL": phone_tel, "PHONE_DISPLAY": phone_disp,
            "YOUTUBE_URL": esc(cfg["youtube_url"]), "BLOG_URL": esc(cfg["blog_url"]),
            **contact_parts(cfg, si),
            **form_parts(cfg, si, sido, canonical, meta_title),
            "SCRIPT": page_script(script, cfg),
            # 대표 이미지(og:image, 2026-10-10): og/{시·도 파일 이름}.png, "{시도} 폐차" + 대표번호
            **og_image.parts(si_og_stem(sido), si, base, phone_disp),
        }
        cleaned = re.sub(r"<!DOCTYPE html>\s*<!--.*?-->", "<!DOCTYPE html>", template, count=1, flags=re.DOTALL)

        def sub(m: re.Match) -> str:
            if m.group(1) not in values:
                raise KeyError(f"시·도 템플릿 자리 {m.group(1)} 에 대응하는 값이 없습니다")
            return values[m.group(1)]

        html_text = re.sub(r"\{\{(\w+)\}\}", sub, cleaned).replace("{{BAR_COLS}}", values["BAR_COLS"])
        out = OUT / si_file(sido)
        old_text = out.read_text(encoding="utf-8") if out.exists() else None
        html_text = with_updated_date(html_text, old_text, keep_dates=keep_dates, path=out)
        if old_text != html_text:
            out.write_text(html_text, encoding="utf-8")
            changed.append(si_rel(sido))
            print(f"렌더링: si/{out.name}")
    for name, (label, target) in SI_REDIRECTS.items():  # 시·도 페이지 대신 자동 이동(2026-10-20 세종)
        out = OUT / name
        text = redirect_html(label, target, f"{base}/{quote(target)}")
        if not out.exists() or out.read_text(encoding="utf-8") != text:
            out.write_text(text, encoding="utf-8")
            print(f"자동 이동: si/{name} → {target}")
    if problems:
        raise SystemExit("시·도 페이지를 만들 수 없음:\n  " + "\n  ".join(problems))
    return changed


def main() -> None:
    from build_site import CASES_INDEX, CONFIG, GU_DATA, REGIONS, load_json
    gu_data = load_json(GU_DATA, default=[])
    if len(sys.argv) > 1 and sys.argv[1] == "candidates":
        from datetime import datetime, timedelta, timezone
        cands = candidates(gu_data)
        if not cands:
            print("만들 수 있는 시·도가 없습니다 (구 페이지 3개 이상인 시·도가 모두 끝났거나 보류됨)")
            return
        today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
        for sido in cands:
            print(f"\n=== {sido}: 구 페이지 " + ", ".join(g["sigungu"] for g in gu_of(sido, gu_data)))
            print(json.dumps({"sido": sido, "faqs": [], "public_info": [], "dropped_info": [], "checked_on": today}, ensure_ascii=False))
        return
    from sitemap_lib import update_sitemap
    changed = render_all(load_json(REGIONS), load_json(CONFIG), gu_data, load_json(CASES_INDEX, default=[]))
    update_sitemap(ROOT, [], paths=changed)
    print(f"완료: 시·도 페이지 {len(changed)}개 변경")


if __name__ == "__main__":
    main()
