"""
시 전체 쪽(si/<시 이름>-폐차장.html) — 구가 있는 큰 시의 "시 한 장"(2026-12-30 병한님 "큰 시 전체 쪽, 만들 수 있으면 바로").

왜: 수원·창원처럼 구가 있는 시는 "창원시 진해구" 같은 구 쪽만 있고 "창원시" 쪽이 없었다. 손님은 "창원폐차장"으로 찾는데
(구가 있는 13곳 합쳐 한 달 11,755번 — 지역 검색의 4분의 1쯤, data/priority_regions.json) 거기에 맞는 쪽이 없어 구 쪽 한 장이
그 노릇을 대신했다(8주 동안 네이버에서 들어온 날 91, 전체 532 의 17%). 프로젝트 문서 claude/끊긴-곳-진단-12-30.md.

무엇: 시·도 쪽(build_si.py)과 같은 "모아 잇는 쪽"이다. 새 사실을 찾아 쓰지 않고, 이미 확인돼 구 쪽에 실려 있는 것만 모은다.
  - 그 시의 구 쪽 목록(구마다 동별 상담 쪽 수 + 그 구 소개에 쓴 확인된 장소 이름) · 구 → 동 목록
  - 자주 묻는 질문: 안심 질문 + "{짧은 이름} 폐차장은 어떤 절차로 …"·"… 필요한 서류는 …"(phrase_test 의 문장 그대로) + 통화 질문 4
  - 그 시 사례 카드(최신 6건) · 최근 받은 문의 한 줄 · 공공 정보(구 쪽에 실린 말소 관청 줄을 구 이름과 함께, 등록대수는 구별 통계 합계)
  - 조기폐차 칸·관청 소식 칸은 구 쪽에 있고 여기에는 두지 않는다(마감·날짜가 든 글을 두 곳에서 따로 관리하지 않으려고).
  - 제목은 시·군·구 쪽과 같은 틀: "{시} 폐차장 · 폐차 | 출장 견인 · 말소증 문자 · 수출 비교 | 전화 1600-6011"

어디에: data/city.json 에 적힌 시만(손으로 고르지 않고 아래 "먼저 7곳" 규칙으로 정한 것).
  2026-12-30: 손님이 치는 말 시험(data/phrase_test.json)의 큰 시 묶음에서 "그대로 둔 시" 7곳(화성·창원·안산·전주·포항·용인·성남)에 먼저.
  나머지 6곳(수원·천안·청주·안양·부천·고양)은 구 쪽 한 장에 질문만 넣은 시라, 4주 뒤 두 길(질문만 / 시 전체 쪽)을 견준 뒤 정한다.
  한 시에 두 가지를 같이 넣으면 어느 쪽이 통했는지 알 수 없다.

  python3 scripts/build_city.py            data/city.json 의 시 전체 쪽 전부(build_site.py 도 이 함수를 부른다)
  python3 scripts/build_city.py show       만들 수 있는 시(구 쪽 2장 이상)와 지금 있는 시

들어오는 길: 그 시·도 쪽의 구 목록 맨 앞, 그 시의 구 쪽 맨 아래 지역 링크("{시} 전체 폐차 상담"), 사이트맵.
(동 쪽 맨 아래 링크에는 넣지 않았다 — 동 쪽 파일이 바뀌면 CI 의 "pages/ 가 최신인가" 검사에 걸린다.)
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "si-landing.html"
DONG_TEMPLATE = ROOT / "templates" / "region-landing-v2.html"
OUT = ROOT / "si"
DATA = ROOT / "data" / "city.json"
MIN_GU = 2
MAX_CASES = 6
_cache: list[dict] | None = None


def load() -> list[dict]:
    """[{"sido": "경상남도", "city": "창원시", "added": "2026-12-30"}, …] — 파일이 없으면 빈 목록(시 전체 쪽 없음)."""
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(DATA.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _cache = []
    return _cache


def city_file(city: str) -> str:
    return f"{city}-폐차장.html"


def city_rel(city: str) -> str:
    return "si/" + quote(city_file(city))


def city_of(sido: str, sigungu: str) -> str:
    """그 시·군·구가 시 전체 쪽이 있는 시의 구면 그 시 이름, 아니면 빈 글."""
    if " " not in (sigungu or ""):
        return ""
    city = sigungu.split()[0]
    return city if any(c["sido"] == sido and c["city"] == city for c in load()) else ""


def city_href(sido: str, sigungu: str, prefix: str = "../") -> str:
    """그 구(또는 그 구의 동) 쪽에서 시 전체 쪽으로 가는 주소. 시 전체 쪽이 없으면 빈 글."""
    city = city_of(sido, sigungu)
    return f"{prefix}si/{city_file(city)}" if city else ""


def cities_of(sido: str) -> list[str]:
    return [c["city"] for c in load() if c["sido"] == sido]


def gus_of(sido: str, city: str, gu_data: list[dict]) -> list[dict]:
    return sorted((g for g in gu_data if g["sido"] == sido and g["sigungu"].startswith(city + " ")), key=lambda g: g["sigungu"])


def registration_row(sido: str, city: str) -> dict | None:
    """자동차 등록대수 줄: 통계의 그 시 구별 줄을 모두 더한 값(국토교통부 월별 엑셀 숫자 그대로). 없으면 줄을 넣지 않는다."""
    import vehicle_stats as vs
    got = vs._official_rows()
    if not got:
        return None
    est, rows = got
    k = vs._key(city)
    parts = [v for (s, g), v in rows.items() if s == sido and (g == k or (g.startswith(k) and g.endswith("구")))]
    if not parts:
        return None
    total = sum(t for t, _ in parts) if all(t for t, _ in parts) else None
    return {"label": "자동차 등록대수", "value": f"{vs._fmt(total, sum(p for _, p in parts))} ({est['as_of']} 기준, 구별 통계 합계)",
            "auto": True, "grade": "opened",
            "source": f"국토교통부 자동차등록현황보고({est['as_of']} 자동차 등록자료 통계, 02.통계표_시군구)",
            "url": est.get("url") or vs.MOLIT_META_URL}


def info_rows_of(gus: list[dict]) -> list[dict]:
    """구 쪽에 이미 실려 있는(사실 확인을 거친) 공공 정보 줄을 구 이름과 함께 모은다. 조기폐차 줄은 빼고(구 쪽에서 봄),
    글과 출처가 똑같은 줄은 한 번만."""
    out, seen = [], set()
    for g in gus:
        short = g["sigungu"].split()[-1]
        for r in g.get("public_info") or []:
            if r.get("early_scrap") or "조기폐차" in r.get("label", "") or "등록대수" in r.get("label", ""):
                continue
            key = (r.get("value"), r.get("url"))
            if key in seen:
                continue
            seen.add(key)
            out.append({**r, "label": f'{short} · {r["label"]}'})
    return out


def faqs_of(sido: str, city: str) -> list[tuple[str, str]]:
    import phrase_test as PT
    import variants as V
    short = city[:-1]
    h = V._h("city-hub:" + sido + city)
    return ([V.far_faq(city),
             (PT.QUESTION.format(short=short), PT.ANSWERS[h % len(PT.ANSWERS)].format(short=short, full=city)),
             (PT.QUESTION2.format(short=short), PT.ANSWERS2[(h // 7) % len(PT.ANSWERS2)].format(short=short, full=city))]
            + [qa for qa in V.call_faqs("city:" + sido + city, 5) if not PT.same_as_documents_question(qa[0])][:4])   # 서류 질문은 위에 있음


def validate(sido: str, city: str, gus: list[dict], info: list[dict]) -> list[str]:
    from build_gu import BAN_RE, INFO_GRADES
    errs = []
    if len(gus) < MIN_GU:
        errs.append(f"구 쪽 {len(gus)}장 ({MIN_GU}장 이상이어야 함)")
    if (ROOT / "gu" / city_file(city)).exists():
        errs.append(f"gu/{city_file(city)} 가 이미 있음(시 전체가 구 쪽 한 장인 곳에는 만들지 않음)")
    if not [r for r in info if not r.get("auto")]:
        errs.append("구 쪽에서 가져올 공공 정보 줄이 없음")
    for row in info:
        if not all(str(row.get(k, "")).strip() for k in ("label", "value", "source")) or not re.match(r"^https?://\S+\.\S+", row.get("url", "")):
            errs.append(f"공공 정보 '{row.get('label')}' 에 내용·출처·주소 중 빠진 것 있음")
        if row.get("grade") not in INFO_GRADES:
            errs.append(f"공공 정보 '{row.get('label')}' 의 근거 등급(grade)이 없음")
    m = BAN_RE.search(" ".join(x for qa in faqs_of(sido, city) for x in qa) + " " + " ".join(r.get("value", "") for r in info))
    if m:
        errs.append(f"금액·결과 약속 표현 '{m.group(0)}'")
    return errs


def render_all(regions: list[dict], cfg: dict, gu_data: list[dict], cases: list[dict] | None = None,
               keep_dates: bool = False) -> list[str]:
    """data/city.json 의 시 전체 쪽을 모두 그린다. 잘못된 항목이 있으면 멈춘다. 내용이 바뀐 경로("si/…")를 돌려준다."""
    data = load()
    if not data:
        return []
    from build_gu import faq_item_html, info_value
    from build_guide import guide_links_html
    from build_si import dong_list_html, si_rel
    from build_site import (SIDO_SHORT, UPDATED_MARK, area_links_html, business_jsonld, case_cards_html, contact_parts, esc, form_parts,
                            gu_file, josa, page_jsonld, page_script, sido_href, tel_text, with_updated_date)
    from first_screen import hero_top_html, why_block_html
    import analytics
    import og_image
    import proof_blocks
    import variants as V

    cases = cases or []
    template = TEMPLATE.read_text(encoding="utf-8")
    head_old = '<h2 class="sec-title display">{{SI}} 시·군·구별 폐차 상담</h2>'
    if template.count(head_old) != 1:
        raise SystemExit("시 전체 쪽: 시·도 템플릿의 구 목록 제목 줄을 찾지 못함(templates/si-landing.html 이 바뀜)")
    template = template.replace(head_old, '<h2 class="sec-title display">{{SI}} 구별 폐차 상담</h2>')
    dong_tpl = DONG_TEMPLATE.read_text(encoding="utf-8")
    style = re.search(r"<style>.*?</style>", dong_tpl, flags=re.DOTALL).group(0)
    sprite = re.search(r'<svg width="0" height="0"[^>]*>.*?</svg>', dong_tpl, flags=re.DOTALL).group(0)
    script = re.search(r"<script>\s*\(function \(\).*?</script>", dong_tpl, flags=re.DOTALL).group(0)
    base = cfg["site_base_url"].rstrip("/")
    phone_tel, phone_disp = cfg["phone_tel"], cfg["phone_display"]
    text_part = " · 문자 상담 가능" if (cfg.get("text_reply_display") or "") else ""
    dong_count: dict[tuple[str, str], int] = {}
    for r in regions:
        dong_count[(r["sido"], r["sigungu"])] = dong_count.get((r["sido"], r["sigungu"]), 0) + 1

    problems, changed = [], []
    OUT.mkdir(exist_ok=True)
    for c in data:
        sido, city = c["sido"], c["city"]
        gus = gus_of(sido, city, gu_data)
        info = info_rows_of(gus)
        if (reg := registration_row(sido, city)):
            info.append(reg)
        errs = validate(sido, city, gus, info)
        if errs:
            problems.append(f"{sido} {city}: " + "; ".join(errs))
            continue
        si = SIDO_SHORT[sido]
        full = f"{sido} {city}"
        i = V.stable_no("city-variant:" + full)          # 이름으로만 정해지는 번호(순서·개수에 기대지 않음)
        meta_title = f"{city} 폐차장 · 폐차 | 출장 견인 · 말소증 문자 · 수출 비교 | 전화 {phone_disp}"
        meta_desc = (f"{city} 전 지역 폐차 상담. 폐차값·수출값 둘 다 알려드리고 더 높은 쪽으로. "
                     f"견인비 따로 없음 · 말소증 문자로. 전화 {phone_disp}{text_part}.")
        canonical = f"{base}/{city_rel(city)}"
        stem = city_file(city)[:-5]

        def gu_card(g: dict) -> str:
            n = dong_count.get((g["sido"], g["sigungu"]))
            bits = [f"동별 상담 페이지 {n}곳" if n else "동별 안내 준비 중"]
            bits += [lm["name"] for lm in (g.get("intro_landmarks") or []) if lm.get("name")][:3]   # 그 구 동 쪽에서 확인된 장소 이름
            return (f'<a href="../gu/{esc(gu_file(g["sido"], g["sigungu"]))}"><b>{esc(g["sigungu"])} 폐차장</b>'
                    f'<span>{esc(" · ".join(bits))}</span></a>')

        gu_list = "".join(gu_card(g) for g in gus)
        mine = [r for r in regions if r["sido"] == sido and r["sigungu"].startswith(city + " ")]
        dong_list = dong_list_html(mine, gu_data, sido, esc, gu_file)
        my_cases = sorted((x for x in cases if x["sido"] == sido and (x["sigungu"] == city or x["sigungu"].startswith(city + " "))),
                          key=lambda x: x.get("date") or "", reverse=True)
        cases_sub = (f"{city}에서 진행한 실제 사례입니다. 지역은 카드마다 표시됩니다" if my_cases
                     else f"{city} 사례는 준비 중입니다. 유튜브와 블로그에서 실제 진행 사례를 보실 수 있습니다")
        faqs = faqs_of(sido, city)
        faq_html = "\n      ".join(faq_item_html(q, tel_text(esc(a)), esc) for q, a in faqs)
        info_rows = "\n        ".join(
            f'<tr><th>{esc(row["label"])}</th><td>{esc(info_value(row))}'
            f'<small>출처: <a href="{esc(row["url"])}" target="_blank" rel="noopener noreferrer">{esc(row["source"])}</a></small></td></tr>'
            for row in info)
        og_url = og_image.url(stem, base)
        jsonld = [
            {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]},
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "전체 지역", "item": f"{base}/"},
                {"@type": "ListItem", "position": 2, "name": si, "item": f"{base}/{si_rel(sido)}"},
                {"@type": "ListItem", "position": 3, "name": city, "item": canonical}]},
            business_jsonld(full, canonical, og_url, phone_disp),
        ]
        crumb = (f'<nav class="crumbs" aria-label="지역 경로"><a href="../index.html">전체 지역</a> › '
                 f'<a href="{esc(sido_href(sido))}">{esc(si)}</a> › {esc(city)}</nav>')
        form = form_parts(cfg, city, full, canonical, meta_title)
        checked = max((str(g.get("checked_on") or "") for g in gus), default="")
        values = {
            "ANALYTICS_BODY": analytics.body_end_html(cfg),
            "ANALYTICS": analytics.head_html(cfg, "si", city),
            "META_TITLE": esc(meta_title), "SITE_NAME": esc(cfg["site_name"]), "META_DESC": esc(meta_desc), "CANONICAL": canonical,
            "JSONLD": json.dumps(jsonld, ensure_ascii=False), "PAGE_JSONLD": page_jsonld(meta_title, canonical),
            "AREA_LINKS": area_links_html(regions, gu_data, here_si=sido),
            "STYLE": style, "SPRITE": sprite, "BREADCRUMB": crumb,
            "TYPE_LINKS": guide_links_html(),
            "HERO_TOP": hero_top_html(cfg, city, form, crumb=crumb, updated=UPDATED_MARK),
            "WHY_BLOCK": why_block_html(f"{full} 폐차 상담 · 당일 접수", f"{city} 어디든 전화 한 통이면 기사가 차 있는 곳으로 갑니다.", cfg, city),
            "SI": esc(city), "SI_FULL": esc(full), "SI_JOSA": josa(city, "은", "는"),
            "GU_LIST_HTML": gu_list, "DONG_LIST_HTML": dong_list, "FAQ_HTML": faq_html, "INFO_ROWS": info_rows,
            "REGION_NEWS_HTML": "", "EARLY_SCRAP_HTML": "",
            "CHECKED_ON": esc(checked), "UPDATED_ON": UPDATED_MARK,
            "CASES_SUB": esc(cases_sub), "CASES_HTML": case_cards_html(my_cases[:MAX_CASES]), "CASE_PHOTOS_HTML": "",
            "RECENT_ASKS_HTML": proof_blocks.asks_html({gu_file(g["sido"], g["sigungu"]) for g in gus}, city),
            "CONSULT_TEXT": tel_text(esc(V.fill(V.GU_CONSULT[i % V.N], phone=phone_disp))),
            "CLOSING_H2": esc(V.fill(V.GU_CLOSING[(i + 2) % V.N], gu=city)).replace("&lt;br&gt;", "<br>"),
            "PHONE_TEL": phone_tel, "PHONE_DISPLAY": phone_disp,
            "YOUTUBE_URL": esc(cfg["youtube_url"]), "BLOG_URL": esc(cfg["blog_url"]),
            **contact_parts(cfg, city),
            **form,
            "SCRIPT": page_script(script, cfg),
            **og_image.parts(stem, city, base, phone_disp),
        }
        cleaned = re.sub(r"<!DOCTYPE html>\s*<!--.*?-->", "<!DOCTYPE html>", template, count=1, flags=re.DOTALL)

        def sub(m: re.Match) -> str:
            if m.group(1) not in values:
                raise KeyError(f"시 전체 쪽: 템플릿 자리 {m.group(1)} 에 대응하는 값이 없습니다")
            return values[m.group(1)]

        html_text = re.sub(r"\{\{(\w+)\}\}", sub, cleaned).replace("{{BAR_COLS}}", values["BAR_COLS"])
        out = OUT / city_file(city)
        old_text = out.read_text(encoding="utf-8") if out.exists() else None
        html_text = with_updated_date(html_text, old_text, keep_dates=keep_dates, path=out)
        if old_text != html_text:
            out.write_text(html_text, encoding="utf-8")
            changed.append(city_rel(city))
            print(f"렌더링: si/{out.name}")
    if problems:
        raise SystemExit("시 전체 쪽을 만들 수 없음:\n  " + "\n  ".join(problems))
    return changed


def possible(gu_data: list[dict]) -> list[tuple[str, str, int]]:
    """구 쪽이 2장 이상 있는 시 (시·도, 시, 구 쪽 수)."""
    by: dict[tuple[str, str], int] = {}
    for g in gu_data:
        if " " in g["sigungu"]:
            k = (g["sido"], g["sigungu"].split()[0])
            by[k] = by.get(k, 0) + 1
    return sorted((s, c, n) for (s, c), n in by.items() if n >= MIN_GU)


def main() -> None:
    from build_site import CASES_INDEX, CONFIG, GU_DATA, REGIONS, load_json
    gu_data = load_json(GU_DATA, default=[])
    if len(sys.argv) > 1 and sys.argv[1] == "show":
        have = {(c["sido"], c["city"]) for c in load()}
        for s, c, n in possible(gu_data):
            print(f"{'있음' if (s, c) in have else '없음'}  {s} {c} (구 쪽 {n}장)")
        return
    from sitemap_lib import update_sitemap
    changed = render_all(load_json(REGIONS), load_json(CONFIG), gu_data, load_json(CASES_INDEX, default=[]))
    update_sitemap(ROOT, [], paths=changed)
    print(f"완료: 시 전체 쪽 {len(changed)}개 변경")


if __name__ == "__main__":
    main()
