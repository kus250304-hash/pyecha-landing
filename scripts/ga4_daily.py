"""
GA4 로 "어디서 왔나"를 매일 센다(2026-11-04 병한님). 폼 문의가 네이버·구글·유튜브·직접 중 어디서 오는지 보려는 것.
사이트 폼 칸·문구·버튼은 바꾸지 않는다(측정만).

사용법
  python scripts/ga4_daily.py                    # 최근 3일(어제 포함, 한국 시간)을 받아 data/ga4_daily.json·docs/ga4-sources.md 저장
                                                 #   (2026-11-13: 예전엔 어제 하루만. GA4 숫자가 굳는 데 24~48시간 걸려 늦게 들어온 숫자가 빠졌음.
                                                 #    같은 날짜는 덮어쓰므로 하루치를 사흘 동안 세 번 받아 마지막 값이 남는다)
  python scripts/ga4_daily.py --since 2026-10-20 # 그날부터 어제까지 받아 합침(과거치 채우기)
  python scripts/ga4_daily.py --push             # PC 예약 작업 "구글 색인 확인 (매일 낮)" 뒤에: git pull → 받기 → judgment_inputs.py --write
                                                 #   → data/ga4_daily.json·docs/ga4-sources.md·docs/judgment-inputs.md 만 커밋·푸시(dong_boost 는 아침 루틴)
  python scripts/ga4_daily.py --from-json        # API 없이 저장된 json 으로 docs/ga4-sources.md 만 다시 만듦
  python3 scripts/ga4_daily.py report [--today YYYY-MM-DD]   # 보고 한 줄(아침 보고·PC 작업 보고, 저장된 json 만 읽음)

- API: GA4 Data API v1beta properties/{속성 ID}:runReport. 속성 ID(숫자)는 data/site_config.json 의 ga4_property_id.
  비어 있으면 아무것도 하지 않고 "GA4 속성 ID 알려 주세요" 한 줄만 알린다. (ga4_id 의 G-… 은 측정 ID 라 API 에 못 씀)
- 열쇠: 서치 콘솔과 같은 서비스 계정 C:\\Users\\AOMG\\gsc-key.json(GSC_KEY), 서명은 gsc_index_check.access_token(범위 analytics.readonly).
  값은 출력·기록하지 않는다. 열쇠가 없으면 "키 없음"만 알리고 파일을 바꾸지 않는다.
  준비(병한님 1회): docs/ga4-setup.md — Google Analytics Data API 사용 + GA4 속성에 서비스 계정 뷰어 추가 + 속성 ID.
- 받는 것 (가) 날짜 × 세션 소스/매체별 세션 수와 이벤트 quote_submit·call_click·sms_click 수
               (2026-11-19부터 출구 누름 estimate_sms_click·thanks_sms_click 도 같은 칸에. 보고 줄에는 0보다 클 때만 덧붙임)
           (나) 날짜 × 페이지 경로별 quote_submit·call_click 수(날짜마다 상위 20).
           (다) 날짜 × 들어온 페이지(landingPage, 세션이 시작된 페이지. 안 되면 landingPagePlusQueryString 에서 ? 뒤를 뗌)
                × 출처 묶음별 세션 수(날짜마다 세션 많은 50개, 2026-11-13) → 날짜마다 "landing"(페이지 경로·묶음·세션 수만).
           (라) 블로그 글에서 온 방문(2026-12-06, 블로그 발행 조사 뒤 — "블로그 글이 문의를 늘렸나"를 12/17 판단에서 세려고):
                날짜마다 "blog" = {"ref": 출처가 blog.naver.com·m.blog.naver.com 인 세션과 누름,
                "link": 들어온 주소에 src=blog 가 붙은 세션과 누름(글 끝 링크, 출처가 무엇이든. 이 칸을 못 받으면 null),
                "all": 둘을 겹치지 않게 합친 것}. (가)~(다)와 따로 받고, 실패해도 (가)~(다) 저장·보고는 그대로 간다.
                옛 날짜에 이 칸이 없으면 다음 실행 때 한 번 그날부터(120일 안) 채운다. 블로그를 보고 바로 건 전화는 여기에 안 잡힌다.
- 속성 시간대(응답 metadata.timeZone)를 json 맨 위 "property_timezone" 에 남긴다(Asia/Seoul 이 아니면 알리기만, 고치지 않음).
- report 안전장치(2026-11-13): "네이버 휴대폰 검색 방문 7일 평균" = 보고 기준일(자료가 있는 마지막 날, 어제까지)까지 7일 sources 의
  "m.search.naver.com / referral" 세션 합 ÷ 7(2026-11-18: 세션 0·출처 빈 GA4 자료 구멍 날은 빼고 나눔, 구멍이 3일 넘으면 줄 안 냄). 8 미만이면 "⚠ … (8 아래 — 클로드 채팅에 알리기)". 7일치가 다 없으면 줄을 내지 않는다.
- 나누기: 소스에 naver → 네이버, google → 구글, youtube·youtu.be → 유튜브, (direct) → 직접, 그 밖 → 기타.
  원래 소스/매체는 날짜마다 세션 많은 15개까지 json 의 sources 에 남긴다(나중에 다시 나눌 수 있게).
- 개인정보 없음: 세션·이벤트 수, 소스 이름, 페이지 경로만. 같은 날짜를 다시 받으면 덮어쓴다. 손으로 고치지 않는다.
"""
import argparse
import json
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import gsc_index_check as G  # noqa: E402

OUT = ROOT / "data" / "ga4_daily.json"
DOC = ROOT / "docs" / "ga4-sources.md"
CONFIG = ROOT / "data" / "site_config.json"
KST = timezone(timedelta(hours=9))
SCOPE = "https://www.googleapis.com/auth/analytics.readonly"
RUN_URL = "https://analyticsdata.googleapis.com/v1beta/properties/{pid}:runReport"
# 문의 행동 셋 + 출구 누름 둘(2026-11-19 전환 변경 #3, scripts/analytics.py 의 data-exit):
# estimate_sms_click = "견적서 사진만 문자로" 출구 줄(폼 아래 칸·주제 페이지), thanks_sms_click = 접수 화면의 사진 문자 버튼.
# 둘 다 sms_click 에도 들어가 있으므로 문의 행동으로 볼 문자 누름 = sms_click − thanks_sms_click. 옛 날짜에는 이 두 칸이 없다(.get 으로 읽기)
BASE_EVENTS = ["quote_submit", "call_click", "sms_click"]
EXIT_EVENTS = ["estimate_sms_click", "thanks_sms_click"]
# 견적 폼 막이에 걸린 횟수(2026-12-01, scripts/form_guard.py — site_config 의 form_guard 가 켜진 뒤에만 생긴다):
# guard_phone = 연락처가 번호 꼴이 아님, guard_fast = 열자마자 누름, guard_many = 10분 안에 되풀이. 문의 행동 합에는 넣지 않는다
GUARD_EVENTS = ["guard_phone", "guard_fast", "guard_many"]
EVENTS = BASE_EVENTS + EXIT_EVENTS + GUARD_EVENTS
BUCKETS = ["네이버", "구글", "유튜브", "직접", "기타"]
WEEK = "월화수목금토일"
PAGE_TOP = 20
LANDING_TOP = 50
FETCH_DAYS = 3  # --since 가 없을 때 받는 날 수(어제 포함, 2026-11-13)
# 폼 전송 중복 빼기(2026-12-18 병한님 "두 번 세어지는 것 해결"): GA4 에 폼 전송(quote_submit)이 한 번 보낼 때 두 번 들어온 날이 많다
# (11/19~12/16 하루·한 페이지 30칸 가운데 18칸이 2번 — 페이지 스크립트는 성공 뒤 한 번만 보내므로 받는 쪽에서 겹친 것으로 봄, 원인은 못 밝힘).
# 그래서 이벤트 수 대신 "폼 전송이 있었던 방문(세션) 수"로 센다 — 같은 방문에서 겹쳐 잡힌 것도, 같은 손님이 두 번 보낸 것도 한 번.
# 이벤트 수 원래 값은 totals 의 quote_submit_raw·pages 의 quote_submit_raw(다를 때만)에 남긴다. 날마다 "quote_dedup" 에 어떻게 셌는지 적는다:
#   "sessions" = 세션 수로 셈, "sessions+raw" = 세션 수가 0 이거나 이벤트 수보다 커서 믿을 수 없는 칸은 이벤트 수 그대로, "raw" = 세션 수 조회가 안 돼 이벤트 수 그대로.
DEDUP_FROM = "2026-11-02"   # 폼 전송을 재기 시작한 날. 이 날부터 "quote_dedup" 표시가 없는 옛 날짜는 다음 실행 때 한 번 다시 받는다
DEDUP_BACKFILL_DAYS = 120
NAVER_MOBILE = "m.search.naver.com / referral"
NAVER_MOBILE_ALERT = 8  # 7일 평균이 이 아래면 ⚠
SOURCE_TOP = 15
DOC_DAYS = 60
STALE_DAYS = 3  # report: 마지막 날이 이보다 오래되면 "자료 없음"
# (라) 블로그 글에서 온 방문(2026-12-06)
BLOG_HOST = "blog.naver.com"  # 출처 이름에 이 글자가 있으면 블로그에서 넘어온 세션(m.blog.naver.com 포함)
BLOG_TAG = "src=blog"         # 블로그 글 끝 링크에 붙이는 표시(docs/blog-draft-rules.md 2절)
BLOG_EVENTS = BASE_EVENTS + EXIT_EVENTS
BLOG_BACKFILL_DAYS = 120      # 이 칸이 없는 옛 날짜를 한 번에 채우는 가장 긴 폭


def kst_today() -> date:
    return datetime.now(KST).date()


def day_name(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.month}/{x.day}({WEEK[x.weekday()]})"


def bucket(source: str) -> str:
    s = (source or "").lower()
    if "naver" in s:
        return "네이버"
    if "google" in s:
        return "구글"
    if "youtube" in s or "youtu.be" in s:
        return "유튜브"
    if s == "(direct)":
        return "직접"
    return "기타"


# ── API ──
def run_report(token: str, pid: str, body: dict, meta: dict | None = None) -> list[list[str]]:
    """runReport 를 끝까지(쪽 나눔) 받아 [차원값…, 지표값…] 줄 목록으로. meta 를 주면 응답 metadata(timeZone 등)를 담는다."""
    rows, offset = [], 0
    while True:
        req = urllib.request.Request(RUN_URL.format(pid=pid), data=json.dumps({**body, "limit": 10000, "offset": offset}).encode(),
                                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read())
        if meta is not None:
            meta.update(res.get("metadata") or {})
        for row in res.get("rows", []):
            rows.append([v.get("value", "") for v in row.get("dimensionValues", [])] + [v.get("value", "0") for v in row.get("metricValues", [])])
        offset += 10000
        if offset >= int(res.get("rowCount", 0) or 0):
            return rows


def event_filter(names: list[str]) -> dict:
    return {"filter": {"fieldName": "eventName", "inListFilter": {"values": names}}}


def iso(d: str) -> str:
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"


def landing_path(v: str) -> str:
    return unquote((v or "").split("?", 1)[0].split("#", 1)[0]) or "(not set)"


def quote_sessions(token: str, pid: str, span: list) -> tuple[Counter, Counter]:
    """폼 전송(quote_submit)이 있었던 세션 수. ({(날짜, 유입 묶음): n}, {(날짜, 페이지): n})."""
    by_src: Counter = Counter()
    by_page: Counter = Counter()
    only = event_filter(["quote_submit"])
    for dt, src, _ev, n in run_report(token, pid, {"dateRanges": span, "metrics": [{"name": "sessions"}],
                                                   "dimensions": [{"name": "date"}, {"name": "sessionSource"}, {"name": "eventName"}],
                                                   "dimensionFilter": only}):
        by_src[(iso(dt), bucket(src))] += int(n)
    for dt, path, _ev, n in run_report(token, pid, {"dateRanges": span, "metrics": [{"name": "sessions"}],
                                                    "dimensions": [{"name": "date"}, {"name": "pagePath"}, {"name": "eventName"}],
                                                    "dimensionFilter": only}):
        by_page[(iso(dt), unquote(path))] += int(n)
    return by_src, by_page


def dedup_value(raw: int, sess: int) -> tuple[int, bool]:
    """(쓸 값, 세션 수를 믿었나). 세션 수는 1 이상이고 이벤트 수를 넘지 않을 때만 믿는다."""
    if raw <= 0:
        return 0, True
    return (sess, True) if 0 < sess <= raw else (raw, False)


def apply_quote_dedup(days: dict, pages: dict, by_src: Counter | None, by_page: Counter | None) -> str:
    """days·pages 의 quote_submit 을 세션 수로 바꾸고 한 줄 설명을 돌려준다. by_src 가 None 이면(조회 실패) 이벤트 수 그대로 두고 표시만 한다."""
    raw_sum = new_sum = odd = 0
    for k, day in days.items():
        raw = day["totals"]["quote_submit"]
        raw_sum += raw
        if by_src is None:
            day["quote_dedup"] = "raw"
            new_sum += raw
            continue
        total, trusted = 0, True
        for b in BUCKETS:
            v, ok = dedup_value(day["events"][b]["quote_submit"], by_src.get((k, b), 0))
            day["events"][b]["quote_submit"] = v
            total += v
            trusted = trusted and ok
        day["totals"]["quote_submit_raw"] = raw
        day["totals"]["quote_submit"] = total
        for path, c in pages[k].items():
            if c["quote_submit"] <= 0:
                continue
            v, ok = dedup_value(c["quote_submit"], (by_page or Counter()).get((k, path), 0))
            if v != c["quote_submit"]:
                c["quote_submit_raw"] = c["quote_submit"]
                c["quote_submit"] = v
            trusted = trusted and ok
        day["quote_dedup"] = "sessions" if trusted else "sessions+raw"
        odd += 0 if trusted else 1
        new_sum += total
    if by_src is None:
        return f"폼 전송 중복 빼기: 세션 수 조회가 안 돼 이벤트 수 그대로({raw_sum}) — 다음 실행 때 다시 보지 않음(표시 raw)"
    return (f"폼 전송 중복 빼기: 이벤트 수 {raw_sum} → 폼 전송이 있었던 방문 {new_sum}"
            + (f" (믿을 수 없는 칸이 있어 이벤트 수를 그대로 쓴 날 {odd}일)" if odd else ""))


def fetch_landing(token: str, pid: str, span: list) -> list[list[str]]:
    """(다) 날짜 × 들어온 페이지 × 소스 세션. landingPage 가 안 되면 landingPagePlusQueryString."""
    for dim in ("landingPage", "landingPagePlusQueryString"):
        try:
            return run_report(token, pid, {"dateRanges": span, "metrics": [{"name": "sessions"}],
                                           "dimensions": [{"name": "date"}, {"name": dim}, {"name": "sessionSource"}]})
        except urllib.error.HTTPError as e:
            if e.code != 400 or dim == "landingPagePlusQueryString":
                raise
    return []


def fetch(token: str, pid: str, start: str, end: str, meta: dict | None = None) -> dict:
    span = [{"startDate": start, "endDate": end}]
    days: dict[str, dict] = {}
    d = date.fromisoformat(start)
    while d <= date.fromisoformat(end):  # 0건인 날도 "받은 날"로 남긴다
        days[d.isoformat()] = {"sessions": {b: 0 for b in BUCKETS}, "events": {b: {e: 0 for e in EVENTS} for b in BUCKETS},
                               "totals": {"sessions": 0, **{e: 0 for e in EVENTS}}, "sources": [], "pages": [], "landing": []}
        d += timedelta(days=1)
    raw_src: dict[str, Counter] = defaultdict(Counter)
    # (가) 세션
    for dt, src, med, n in run_report(token, pid, {"dateRanges": span, "metrics": [{"name": "sessions"}],
                                                   "dimensions": [{"name": "date"}, {"name": "sessionSource"}, {"name": "sessionMedium"}]}, meta):
        day = days.get(iso(dt))
        if day is None:
            continue
        day["sessions"][bucket(src)] += int(n)
        day["totals"]["sessions"] += int(n)
        raw_src[iso(dt)][f"{src} / {med}"] += int(n)
    # (가) 이벤트
    for dt, src, ev, n in run_report(token, pid, {"dateRanges": span, "metrics": [{"name": "eventCount"}],
                                                  "dimensions": [{"name": "date"}, {"name": "sessionSource"}, {"name": "eventName"}],
                                                  "dimensionFilter": event_filter(EVENTS)}):
        day = days.get(iso(dt))
        if day is None or ev not in EVENTS:
            continue
        day["events"][bucket(src)][ev] += int(n)
        day["totals"][ev] += int(n)
    # (나) 페이지
    pages: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    for dt, path, ev, n in run_report(token, pid, {"dateRanges": span, "metrics": [{"name": "eventCount"}],
                                                   "dimensions": [{"name": "date"}, {"name": "pagePath"}, {"name": "eventName"}],
                                                   "dimensionFilter": event_filter(["quote_submit", "call_click"])}):
        if iso(dt) in days:
            pages[iso(dt)][unquote(path)][ev] += int(n)
    # (마) 폼 전송 중복 빼기(2026-12-18). 이 조회가 안 돼도(HTTP 400 = 이 조합을 못 받음) 위에서 받은 것은 그대로 쓴다
    try:
        by_src, by_page = quote_sessions(token, pid, span)
    except urllib.error.HTTPError as e:
        if e.code != 400:
            raise
        by_src = by_page = None
    note = apply_quote_dedup(days, pages, by_src, by_page)
    if meta is not None:
        meta["quote_dedup_note"] = note
    # (다) 들어온 페이지(2026-11-13)
    landing: dict[str, Counter] = defaultdict(Counter)
    for dt, path, src, n in fetch_landing(token, pid, span):
        if iso(dt) in days:
            landing[iso(dt)][(landing_path(path), bucket(src))] += int(n)
    for k, day in days.items():
        day["landing"] = [{"page": p, "bucket": b, "sessions": n}
                          for (p, b), n in sorted(landing[k].items(), key=lambda x: (-x[1], x[0]))[:LANDING_TOP]]
        day["sources"] = [{"source": s, "sessions": n} for s, n in raw_src[k].most_common(SOURCE_TOP)]
        ranked = sorted(pages[k].items(), key=lambda x: (-x[1]["quote_submit"], -x[1]["call_click"], x[0]))[:PAGE_TOP]
        day["pages"] = [{"page": p, "quote_submit": c["quote_submit"], "call_click": c["call_click"],
                         **({"quote_submit_raw": c["quote_submit_raw"]} if c.get("quote_submit_raw") else {})} for p, c in ranked]
    return days


# ── (라) 블로그 글에서 온 방문(2026-12-06) ──
def is_blog(source: str) -> bool:
    return BLOG_HOST in (source or "").lower()


def blog_blank() -> dict:
    return {"sessions": 0, **{e: 0 for e in BLOG_EVENTS}}


def fetch_blog(token: str, pid: str, start: str, end: str) -> dict[str, dict]:
    """날짜 → {"ref": 출처가 블로그인 세션·누름, "link": 주소에 src=blog 가 붙은 세션·누름(못 받으면 None), "all": 겹치지 않게 합친 것}."""
    span = [{"startDate": start, "endDate": end}]
    out: dict[str, dict] = {}
    d = date.fromisoformat(start)
    while d <= date.fromisoformat(end):
        out[d.isoformat()] = {"ref": blog_blank(), "link": None, "all": blog_blank()}
        d += timedelta(days=1)
    # ① 출처가 블로그인 세션과 누름
    for dt, src, n in run_report(token, pid, {"dateRanges": span, "metrics": [{"name": "sessions"}],
                                              "dimensions": [{"name": "date"}, {"name": "sessionSource"}]}):
        if iso(dt) in out and is_blog(src):
            out[iso(dt)]["ref"]["sessions"] += int(n)
    for dt, src, ev, n in run_report(token, pid, {"dateRanges": span, "metrics": [{"name": "eventCount"}],
                                                  "dimensions": [{"name": "date"}, {"name": "sessionSource"}, {"name": "eventName"}],
                                                  "dimensionFilter": event_filter(BLOG_EVENTS)}):
        if iso(dt) in out and ev in BLOG_EVENTS and is_blog(src):
            out[iso(dt)]["ref"][ev] += int(n)
    # ② 들어온 주소에 src=blog 가 붙은 세션과 누름(출처가 무엇이든). 이 차원 묶음을 GA4 가 받지 않으면(400) ①만 쓴다
    tag = {"filter": {"fieldName": "landingPagePlusQueryString", "stringFilter": {"matchType": "CONTAINS", "value": BLOG_TAG}}}
    link = {k: blog_blank() for k in out}
    other = {k: blog_blank() for k in out}  # link 가운데 출처가 블로그가 아닌 것(①과 안 겹치는 몫)
    try:
        for dt, _, src, n in run_report(token, pid, {"dateRanges": span, "metrics": [{"name": "sessions"}],
                                                     "dimensions": [{"name": "date"}, {"name": "landingPagePlusQueryString"},
                                                                    {"name": "sessionSource"}],
                                                     "dimensionFilter": tag}):
            if iso(dt) in out:
                link[iso(dt)]["sessions"] += int(n)
                if not is_blog(src):
                    other[iso(dt)]["sessions"] += int(n)
        for dt, _, src, ev, n in run_report(token, pid, {"dateRanges": span, "metrics": [{"name": "eventCount"}],
                                                         "dimensions": [{"name": "date"}, {"name": "landingPagePlusQueryString"},
                                                                        {"name": "sessionSource"}, {"name": "eventName"}],
                                                         "dimensionFilter": {"andGroup": {"expressions": [tag, event_filter(BLOG_EVENTS)]}}}):
            if iso(dt) in out and ev in BLOG_EVENTS:
                link[iso(dt)][ev] += int(n)
                if not is_blog(src):
                    other[iso(dt)][ev] += int(n)
    except urllib.error.HTTPError as e:
        if e.code != 400:
            raise
        link = None
    for k, day in out.items():
        day["link"] = link[k] if link is not None else None
        day["all"] = {f: day["ref"][f] + (other[k][f] if link is not None else 0) for f in day["ref"]}
    return out


def add_blog(data: dict, token: str, pid: str, start: str, end: str) -> str:
    """이번에 받은 날과, 이 칸이 아직 없는 옛 날짜(120일 안, 한 번)에 "blog" 칸을 채운다. 돌려주는 말은 화면에 보일 한 줄."""
    floor = (date.fromisoformat(end) - timedelta(days=BLOG_BACKFILL_DAYS - 1)).isoformat()
    lacking = [k for k, day in data["days"].items() if floor <= k <= end and "blog" not in day]
    first = min(lacking + [start])
    got = fetch_blog(token, pid, first, end)
    filled = 0
    for k, v in got.items():
        if k in data["days"]:
            data["days"][k]["blog"] = v
            filled += 1
    t = Counter()
    for v in got.values():
        t.update(v["all"])
    how = "" if any(v["link"] is not None for v in got.values()) else " · src=blog 칸은 못 받아 출처만으로 셈"
    return (f"블로그 글에서 온 방문: {day_name(first)}~{day_name(end)} {filled}일 채움 · 세션 {t['sessions']} · 폼 전송 {t['quote_submit']}"
            f" · 전화 클릭 {t['call_click']} · 문자 클릭 {t['sms_click']}{how}")


def blog_sum(data: dict, last: date, n: int) -> dict | None:
    """last 까지 n 일의 블로그 칸("all") 합. 그 기간에 칸이 있는 날이 하나도 없으면 None."""
    tot, seen = Counter(), 0
    for i in range(n):
        b = (data["days"].get((last - timedelta(days=i)).isoformat()) or {}).get("blog")
        if b:
            seen += 1
            tot.update({f: int(v or 0) for f, v in (b.get("all") or {}).items()})
    return dict(tot) if seen else None


def blog_cells(t: dict) -> str:
    return f"세션 {t.get('sessions', 0)} · 폼 {t.get('quote_submit', 0)} · 전화 {t.get('call_click', 0)} · 문자 {t.get('sms_click', 0)}"


def blog_line(data: dict, last: date) -> str:
    """보고 한 줄: 블로그 글에서 온 방문 최근 7일·28일. 칸이 아직 없으면 빈 글."""
    week, month = blog_sum(data, last, 7), blog_sum(data, last, 28)
    if week is None or month is None:
        return ""
    return f"  - 블로그 글에서 온 방문: 최근 7일 {blog_cells(week)} / 최근 28일 {blog_cells(month)}"


def blog_doc(data: dict) -> list[str]:
    """docs/ga4-sources.md 맨 아래 칸. 블로그 칸이 든 날이 없으면 아무것도 안 그린다."""
    days = [(k, d["blog"]) for k, d in sorted(data["days"].items(), reverse=True) if d.get("blog")]
    if not days:
        return []
    last, first = date.fromisoformat(days[0][0]), date.fromisoformat(days[-1][0])
    lines = ["", "## 블로그 글에서 온 방문", "",
             "출처가 네이버 블로그인 방문과, 글 끝 링크(주소에 `src=blog`)로 들어온 방문을 겹치지 않게 합친 수입니다. "
             "블로그를 보고 바로 건 전화는 여기에 잡히지 않습니다.", "",
             "| 기간 | 방문 세션 | 폼 전송 | 전화 클릭 | 문자 클릭 |", "|---|---|---|---|---|"]
    for label, n in (("최근 7일", 7), ("최근 28일", 28), (f"{day_name(first.isoformat())}부터 전부", (last - first).days + 1)):
        t = blog_sum(data, last, n) or {}
        lines.append(f"| {label} | {t.get('sessions', 0)} | {t.get('quote_submit', 0)} | {t.get('call_click', 0)} | {t.get('sms_click', 0)} |")
    hit = [(k, b.get("all") or {}) for k, b in days[:DOC_DAYS]]
    hit = [(k, a) for k, a in hit if any(a.get(f) for f in ("sessions", *BASE_EVENTS))]
    if hit:
        lines += ["", "방문이나 누름이 있던 날: " + ", ".join(f"{day_name(k)} {blog_cells(a)}" for k, a in hit)]
    return lines


# ── 저장·문서 ──
def load() -> dict:
    return json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"updated": "", "days": {}}


def save(data: dict) -> None:
    data["days"] = dict(sorted(data["days"].items()))
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    write_doc(data)


def cell(day: dict, b: str) -> str:
    return f"{day['sessions'][b]} ({day['events'][b]['quote_submit']})"


def write_doc(data: dict) -> None:
    days = sorted(data["days"].items(), reverse=True)
    lines = ["# 어디서 왔나 (GA4, 매일 자동)", "",
             "`scripts/ga4_daily.py` 가 PC 예약 작업 \"구글 색인 확인 (매일 낮)\" 뒤에 만듭니다. 손으로 고치지 않습니다.",
             "칸의 숫자는 **방문 세션 수**이고 괄호 안은 그 세션의 **폼 전송(quote_submit) 수**입니다. "
             "네이버·구글·유튜브·직접(주소 직접 입력·앱·즐겨찾기 등) 밖은 기타(다음·카카오·인스타그램·다른 사이트 등).",
             "GA4 는 광고 차단·추적 거부 손님을 못 세므로 실제보다 적게 나옵니다(추세용). 폼 문의 실제 건수는 아침 보고 \"폼 문의\" 칸.",
             "폼 전송은 2026-12-18부터 **폼 전송이 있었던 방문 수**로 셉니다 — GA4 에 한 번 보낸 폼이 두 번 들어온 날이 많아서입니다"
             "(이벤트 수 원래 값은 `data/ga4_daily.json` 의 `quote_submit_raw`, 날마다 `quote_dedup` 표시가 없으면 아직 옛 방식 숫자).",
             f"마지막 갱신: {data.get('updated') or '-'}", ""]
    if not days:
        lines += ["(아직 자료 없음 — docs/ga4-setup.md 의 1회 작업 뒤 생깁니다)", ""]
    else:
        lines += ["| 날짜 | 네이버 | 구글 | 유튜브 | 직접 | 기타 | 합계 세션 (폼 · 전화 클릭 · 문자 클릭) |", "|---|---|---|---|---|---|---|"]
        for k, day in days[:DOC_DAYS]:
            t = day["totals"]
            lines.append(f"| {day_name(k)} | " + " | ".join(cell(day, b) for b in BUCKETS)
                         + f" | {t['sessions']} (폼 {t['quote_submit']} · 전화 {t['call_click']} · 문자 {t['sms_click']}) |")
        recent = [d for _, d in days[:7]]
        agg: dict[str, Counter] = defaultdict(Counter)
        for d in recent:
            for p in d["pages"]:
                agg[p["page"]].update({"quote_submit": p["quote_submit"], "call_click": p["call_click"]})
        top = sorted(agg.items(), key=lambda x: (-x[1]["quote_submit"], -x[1]["call_click"], x[0]))[:10]
        first, last = days[min(6, len(days) - 1)][0], days[0][0]
        lines += ["", f"## 폼 전송 많은 페이지 10개 ({day_name(first)}~{day_name(last)})", ""]
        if top:
            lines += ["| 페이지 | 폼 전송 | 전화 클릭 |", "|---|---|---|"]
            lines += [f"| {p} | {c['quote_submit']} | {c['call_click']} |" for p, c in top]
        else:
            lines.append("(이 기간 폼 전송·전화 클릭 없음)")
        try:  # (라) 블로그 칸(2026-12-06). 이 칸 때문에 문서 전체가 안 써지는 일은 없게
            lines += blog_doc(data)
        except Exception:  # noqa: BLE001
            pass
    DOC.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ── 보고 ──
def report(today: date) -> None:
    data = load()
    keys = sorted(k for k in data["days"] if k < today.isoformat())
    if not keys or (today - date.fromisoformat(keys[-1])).days > STALE_DAYS:
        print("어디서 왔나: GA4 자료 없음(권한 확인 — docs/ga4-setup.md, PC 예약 작업 '구글 색인 확인 (매일 낮)')")
        return
    k = keys[-1]
    day = data["days"][k]
    when = f"어제 {day_name(k)}" if k == (today - timedelta(days=1)).isoformat() else f"{day_name(k)}, 어제 자료 아직 없음"
    s, t = day["sessions"], day["totals"]
    parts = " · ".join(f"{b} {s[b]}" for b in BUCKETS[:4]) + (f" · 기타 {s['기타']}" if s["기타"] else "")
    exits = "".join(f" · {label} {t[e]}" for e, label in (("estimate_sms_click", "견적서 문자 출구"), ("thanks_sms_click", "접수 화면 사진 문자"))
                    if t.get(e))  # 전환 변경 #3 출구 누름(2026-11-19), 문자 클릭 안에 이미 들어 있는 수
    exits += "".join(f" · {label} {t[e]}" for e, label in (("guard_phone", "폼 막힘(번호 꼴)"), ("guard_fast", "폼 막힘(너무 빠름)"),
                                                          ("guard_many", "폼 막힘(되풀이)")) if t.get(e))  # 견적 폼 막이(2026-12-01)
    print(f"어디서 왔나({when}, 방문 세션): {parts} "
          f"(폼 전송 {t['quote_submit']} · 전화 클릭 {t['call_click']} · 문자 클릭 {t['sms_click']}{exits})")
    base = lambda b: sum(day["events"][b].get(e, 0) for e in BASE_EVENTS)  # noqa: E731  출구 누름은 문자 클릭과 겹치므로 합에 넣지 않는다
    by = [f"{b} {base(b)}" for b in BUCKETS if base(b)]
    if by:
        print("  - 누른 곳(폼·전화·문자 합): " + " · ".join(by))
    top = [p for p in day["pages"] if p["quote_submit"] or p["call_click"]][:5]
    if top:
        print("  - 많이 누른 페이지: " + ", ".join(f"{p['page']} 폼 {p['quote_submit']}·전화 {p['call_click']}" for p in top))
    try:  # (라) 블로그 글에서 온 방문(2026-12-06, 칸이 아직 없으면 줄을 내지 않는다)
        bl = blog_line(data, date.fromisoformat(k))
    except Exception:  # noqa: BLE001
        bl = ""
    if bl:
        print(bl)
    tz = data.get("property_timezone")
    if tz and tz != "Asia/Seoul":
        print(f"  - 참고: GA4 속성 시간대가 {tz} (Asia/Seoul 아님 — 날짜 경계가 한국 날짜와 다를 수 있음)")
    line = naver_mobile_line(data, date.fromisoformat(k))
    if line:
        print(line)
    try:  # 지역별 끊김(2026-12-23): 전체 방문은 그대로인데 한 지역만 빠지는 일(12월 강릉시)을 잡는다
        import naver_page_watch as npw
        for ln in npw.report_lines(npw.watch(data["days"], date.fromisoformat(k))):
            print(ln)
    except Exception:  # noqa: BLE001
        pass


def naver_mobile(day: dict) -> int:
    return sum(s["sessions"] for s in day.get("sources", []) if s["source"] == NAVER_MOBILE)


def is_hole(day: dict) -> bool:
    """GA4 자료 구멍(2026-11-18): 세션 0 + 출처 목록이 빈 날(예: 11/12). 실제 0 방문이 아니라 자료가 없는 날로 본다."""
    return not day.get("sources") and not (day.get("totals") or {}).get("sessions")


def naver_mobile_avg(data: dict, last: date, n: int = 7) -> tuple[float, int, list[str]] | None:
    """last 까지 n 일 네이버 휴대폰 검색(m.search.naver.com / referral) 세션 (하루 평균, 합, 뺀 구멍 날짜).
    하루라도 자료 칸이 없거나, 구멍을 빼고 n-2 일보다 적으면 None. 구멍 날은 평균에서 뺀다(2026-11-18)."""
    ks = [(last - timedelta(days=i)).isoformat() for i in range(n)]
    if any(k not in data["days"] for k in ks):
        return None
    holes = sorted(k for k in ks if is_hole(data["days"][k]))
    good = [k for k in ks if k not in holes]
    if len(good) < n - 2:
        return None
    total = sum(naver_mobile(data["days"][k]) for k in good)
    return total / len(good), total, holes


def naver_mobile_line(data: dict, last: date) -> str:
    """안전장치(2026-11-13): 최근 7일(보고 기준일까지) 네이버 휴대폰 검색 방문 하루 평균, 8 아래면 ⚠."""
    got = naver_mobile_avg(data, last)
    if got is None:
        return ""
    avg, _, holes = got
    span = f"{day_name((last - timedelta(days=6)).isoformat())}~{day_name(last.isoformat())}"
    if holes:
        span += ", GA4 자료 구멍 " + "·".join(day_name(h) for h in holes) + " 뺌"
    if avg < NAVER_MOBILE_ALERT:
        return f"⚠ 네이버 휴대폰 검색 방문 7일 평균 {avg:.1f} ({span}) (8 아래 — 클로드 채팅에 알리기)"
    return f"네이버 휴대폰 검색 방문 7일 평균 {avg:.1f} ({span})"


# ── git ──
def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def push(summary: str) -> str:
    rels = [OUT.relative_to(ROOT).as_posix(), DOC.relative_to(ROOT).as_posix(),  # dong_boost.json 은 2026-11-19부터 아침 루틴이 씀
            "docs/judgment-inputs.md"]  # 17일 판단 보고 숫자(2026-11-13, judgment_inputs.py --write)
    if not git("status", "--porcelain", "--", *rels).stdout.strip():
        return "바뀐 것 없음(커밋 안 함)"
    git("add", "--", *rels)
    r = git("commit", "-m", f"GA4 sources ({kst_today().isoformat()}): {summary}", "--", *rels)
    if r.returncode:
        return "커밋 실패: " + (r.stderr or r.stdout).strip()[:200]
    for _ in range(2):
        if git("push", "origin", "main").returncode == 0:
            return "푸시 " + git("rev-parse", "--short", "HEAD").stdout.strip()
        git("pull", "--rebase", "--autostash", "origin", "main")
    return "푸시 실패(다음 실행 때 다시)"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?", default="fetch", choices=["fetch", "report"])
    ap.add_argument("--since", help="이 날짜(YYYY-MM-DD)부터 어제까지")
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--from-json", action="store_true")
    ap.add_argument("--today", help="report 기준일(YYYY-MM-DD, 기본 오늘 한국 시간)")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if args.cmd == "report":
        report(date.fromisoformat(args.today) if args.today else kst_today())
        return
    if args.from_json:
        write_doc(load())
        print(f"저장: {DOC.relative_to(ROOT).as_posix()}")
        return
    pid = str(json.loads(CONFIG.read_text(encoding="utf-8")).get("ga4_property_id") or "").strip()
    if not pid.isdigit():
        print("GA4 속성 ID 알려 주세요(data/site_config.json 의 ga4_property_id 가 비어 있음, docs/ga4-setup.md ③) — 건너뜀")
        return
    if not G.KEY.exists():
        print(f"키 없음({G.KEY}) — 건너뜀")
        return
    if args.push:
        git("checkout", "main")
        git("pull", "--rebase", "--autostash", "origin", "main")
    end = (kst_today() - timedelta(days=1)).isoformat()
    start = args.since or (date.fromisoformat(end) - timedelta(days=FETCH_DAYS - 1)).isoformat()
    backfill_note = ""
    if not args.since:  # 폼 전송 중복 빼기(2026-12-18): 표시가 없는 옛 날짜는 한 번만 다시 받는다(받고 나면 날마다 "quote_dedup" 표시가 생김)
        floor = max(DEDUP_FROM, (date.fromisoformat(end) - timedelta(days=DEDUP_BACKFILL_DAYS - 1)).isoformat())
        lacking = sorted(k for k, d in load()["days"].items() if floor <= k < start and "quote_dedup" not in d)
        if lacking:
            start = lacking[0]
            backfill_note = f"폼 전송 중복 빼기: 표시 없는 옛 날짜 {len(lacking)}일을 {day_name(start)}부터 한 번 다시 받음"
    if start > end:
        print(f"받을 날짜 없음({start} > {end})")
        return
    try:
        token = G.access_token(json.loads(G.KEY.read_text(encoding="utf-8")), SCOPE)
        meta: dict = {}
        days = fetch(token, pid, start, end, meta)
    except urllib.error.HTTPError as e:
        why = ""
        try:
            err = json.loads(e.read()).get("error", {})
            why = err.get("status", "") + (" " + next((d.get("reason", "") for d in err.get("details", []) if d.get("reason")), "")).rstrip()
        except Exception:
            pass
        hint = " — docs/ga4-setup.md ①(API 사용)·②(뷰어 추가)·③(속성 ID) 확인" if e.code in (400, 403, 404) else ""
        print(f"실패: GA4 자료 없음(권한 확인) HTTP {e.code} {why}{hint}")
        sys.exit(1)
    except (urllib.error.URLError, KeyError, ValueError) as e:
        print(f"실패: GA4 접속 못 함({type(e).__name__}) — 인터넷·키 파일 확인")
        sys.exit(1)
    data = load()
    data["days"].update(days)
    try:  # (라) 블로그 글에서 온 방문(2026-12-06). 실패해도 위에서 받은 (가)~(다)는 그대로 저장·보고한다
        blog_note = add_blog(data, token, pid, start, end)
    except Exception as e:  # noqa: BLE001
        blog_note = f"블로그 글에서 온 방문: 이번에는 못 받음({type(e).__name__}) — 다음 실행 때 다시"
    data["updated"] = datetime.now(KST).isoformat(timespec="minutes")
    if meta.get("timeZone"):
        data.pop("property_timezone", None)
        data = {"property_timezone": meta["timeZone"], **data}  # 맨 위
    save(data)
    t = Counter()
    for d in days.values():
        t.update(d["totals"])
    raw = f" (raw {t['quote_submit_raw']})" if t.get("quote_submit_raw", t["quote_submit"]) != t["quote_submit"] else ""
    summary = f"{start}~{end} sessions {t['sessions']}, quote_submit {t['quote_submit']}{raw}"
    print(f"성공: {day_name(start)}~{day_name(end)} {len(days)}일 · 세션 {t['sessions']} · 폼 전송 {t['quote_submit']}"
          f" · 전화 클릭 {t['call_click']} · 문자 클릭 {t['sms_click']}")
    for line in (backfill_note, meta.get("quote_dedup_note", "")):
        if line:
            print(line)
    print(blog_note)
    report(kst_today())
    # 반응 온 동 페이지 목록(2026-11-05, scripts/proof_blocks.py): 그 동 페이지에 시·군의 최근 진행한 차·후기 칸을 보인다
    # 2026-11-19: data/dong_boost.json 은 여기서 쓰지 않는다. 낮에 이 파일만 바뀌면 동 페이지가 다시 만들어지지 않은 채 main 에 올라가
    # check 의 "페이지가 최신 데이터로 렌더링되어 있는지"가 다음 날 아침까지 실패했다(11/19 중산동). 매일 루틴 3-0b 가 빌드 전에 쓴다.
    import proof_blocks
    print(f"반응 온 동 페이지 {len(proof_blocks.compute_boost())}곳(내일 아침 루틴이 data/dong_boost.json 에 씀)")
    print(f"GA4 속성 시간대: {data.get('property_timezone') or '모름(응답에 없음)'}")
    if args.push:
        # 17일 판단 보고 숫자 한 장(2026-11-13). 실패해도 GA4 저장·푸시는 그대로 간다.
        try:
            r = subprocess.run([sys.executable, str(ROOT / "scripts" / "judgment_inputs.py"), "--write"], cwd=ROOT,
                               capture_output=True, text=True, encoding="utf-8", timeout=300)
            print("판단 숫자: " + ("docs/judgment-inputs.md 다시 씀" if r.returncode == 0
                                  else "실패(건너뜀) " + (r.stderr or r.stdout).strip()[-200:]))
        except Exception as e:  # noqa: BLE001
            print(f"판단 숫자: 실패(건너뜀) {type(e).__name__}")
        print(push(summary))


if __name__ == "__main__":
    main()
