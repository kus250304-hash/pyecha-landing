#!/usr/bin/env python3
"""손님이 치는 말 시험 (2026-12-30 설계 — 끊긴 곳 진단에서 나옴, 프로젝트 문서 claude/끊긴-곳-진단-12-30.md).

왜: 지역 검색량의 76%가 "강릉폐차장"처럼 시·군을 뗀 짧은 이름 + 폐차장인데(data/priority_regions.json 의 검색어·검색량),
우리 구·시군 쪽에는 그 말이 제목·큰 제목·본문 어디에도 그대로는 없다(제목은 "강릉시 폐차장", 본문은 "강릉시 폐차").
11/2 에 정했다가 못 넣은 "관련질문 FAQ"의 첫 질문 — 네이버가 그 검색에 보여 주던 관련질문 문장
"{지역} 폐차장은 어떤 절차로 진행되나요?" — 하나를 시·군 쪽 절반(A)에만 넣고 나머지 절반(B)과 견준다.
효과가 있는지 모르는 것을 전부에 넣지 않으려는 것이다. 4주 뒤 숫자를 보고 전부에 넣을지·뺄지 정한다.

  python3 scripts/phrase_test.py assign            묶음을 나눠 보여 주기만(파일은 안 고침)
  python3 scripts/phrase_test.py assign --write    data/phrase_test.json 에 적기(이미 있으면 거절 — 한 번 나눈 묶음은 바꾸지 않는다)
  python3 scripts/phrase_test.py report            A·B 의 네이버 방문(GA4, 들어온 날 수)을 넣기 전·뒤로 견줌
  python3 scripts/phrase_test.py show 강릉시        그 쪽에 들어가는 질문·답

- 묶는 법: 시·군 쪽 가운데 ① 12월에 새로 만든 쪽 ② 같은 이름이 둘인 곳(고성군) ③ 짧은 이름이 다른 곳과 겹치는 곳(경기 광주시)
  ④ 긴 이름으로 더 많이 찾는 곳(달성군·신안군·영동군)을 빼고, 지난 8주 네이버에서 들어온 날 수(우리 GA4)가 비슷한 쪽끼리
  둘씩 짝지어 짝마다 한 장은 A, 한 장은 B. 짝 안에서 어느 쪽이 A 인지는 쪽 이름으로만 정한다(사람이 고르지 않는다).
  검색량 순으로만 짝지으면 묶음끼리 방문이 크게 달랐다(12월 60 대 99) — 방문은 검색량으로 잘 안 맞춰진다. 네이버 자리 자료는 쓰지 않는다.
- 따로 넣는 곳(PILOT): 화면으로 빠진 것이 확인된 강릉시, 방문이 크게 준 포천시. 넣기는 하되 A·B 견줌에서는 뺀다.
- (2026-12-30 낮 덧붙임) 큰 시 묶음의 "그대로 둔 시" 7곳에는 같은 날 시 전체 쪽(si/<시>-폐차장.html, scripts/build_city.py)을 새로 만들었다.
  그래서 큰 시 묶음은 "구 쪽 한 장에 질문만 넣은 6곳"과 "시 전체 쪽을 만든 7곳"을 견주는 것이 됐다(시·군 쪽 A·B 132장 견줌은 그대로).
- 큰 시 묶음(city_A·city_B): 구가 있는 시 13곳(수원·천안·청주 …)은 "수원폐차장"에 맞는 쪽이 따로 없고 구 쪽뿐이다. 지역 검색량의 4분의 1이
  여기 있는데 방문은 가장 적다. 시마다 지난 8주에 가장 많이 들어온 구 쪽 한 장을 "그 시의 얼굴"로 보고, 검색량이 비슷한 시끼리 짝지어
  절반(city_A)의 얼굴 쪽에만 "수원 폐차장은 …" 질문을 넣는다. 수가 적어 A·B 처럼 셈하지는 못하고, 달력의 "검색 많은 곳" 줄에서 시마다 본다.
- 넣는 것: 자주 묻는 질문 둘째·셋째 자리에 질문 둘("… 어떤 절차로 진행되나요?", "… 폐차할 때 필요한 서류는 무엇인가요?") + 답(질문마다
  5벌 가운데 쪽 이름으로 정해지는 하나). 제목·큰 제목·첫 화면·버튼은 그대로.
- 묶음 파일에는 쪽 이름과 짧은 이름만 든다(방문 수·네이버 자리 없음). 네이버 자리로 본 결과는 달력에만 나간다(naver_own_rank.py).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "data" / "phrase_test.json"
QUESTION = "{short} 폐차장은 어떤 절차로 진행되나요?"
# 둘째 질문(2026-12-30 낮 더함): 병한님이 보낸 그날 네이버 "강릉 폐차장" 화면의 관련질문 문장 그대로. 답은 안내 글 "폐차 필요 서류"
# (2026-11-24 국가법령정보센터에서 조문 확인)에 이미 있는 사실만 — 본인 명의는 등록증·신분증, 원부는 차 번호로 우리가 먼저 봄,
# 대신 맡길 때만 인감증명서·위임장, 공동명의는 명의자 모두의 신분증.
QUESTION2 = "{short} 폐차장에서 폐차할 때 필요한 서류는 무엇인가요?"
ANSWERS2 = [
    "본인 명의 차는 자동차등록증과 신분증이면 됩니다. 등록증을 잃어버리셨어도 진행할 방법이 있고, 등록원부는 차 번호만 주시면 저희가 먼저 봅니다. "
    "다른 분이 대신 맡기거나 상속·압류가 걸린 차는 서류가 더 필요해서, 통화 때 상황에 맞춰 문자로 정리해 드립니다.",
    "차 주인이 직접 맡기시면 자동차등록증과 신분증 두 가지입니다. 인감증명서는 다른 분이 대신 맡길 때 필요하고, 그때는 위임장도 함께 냅니다. "
    "등록증이 없거나 압류·상속처럼 사정이 있는 차는 필요한 서류를 문자로 하나씩 알려 드립니다.",
    "자동차등록증과 신분증이 기본입니다. 등록원부는 따로 떼지 않으셔도 차 번호로 저희가 먼저 확인하고, 저당이나 압류가 있으면 그에 맞는 서류를 "
    "말씀드립니다. 공동명의 차는 명의자 모두의 신분증이 필요합니다.",
    "본인 차라면 신분증과 자동차등록증만 준비하시면 됩니다. 등록증을 잃어버리신 경우에도 방법이 있으니 먼저 말씀해 주세요. "
    "다른 분이 대신 맡기거나 상속받은 차는 서류가 달라지니, 차 번호와 사정을 알려 주시면 필요한 것만 문자로 보내드립니다.",
    "신분증과 자동차등록증, 이 두 가지로 시작합니다. 차 주인이 직접 맡기면 인감증명서는 필요 없고, 등록원부는 저희가 차 번호로 먼저 봅니다. "
    "압류나 저당이 걸려 있거나 상속 차라면 더 필요한 서류를 통화 때 바로 말씀드립니다.",
]
# 답 5벌: 첫 문장이 답(variants.FAQ_ANSWER_RULE 2번). 금액·결과 약속 없음, 견인비는 정해진 문구만, 차가 등록 폐차장으로 들어간다는 사실을 밝힌다.
ANSWERS = [
    "차 번호를 보내 주시면 폐차값과 수출값을 같이 알아보고, 금액과 날짜가 정해지면 차를 확인한 뒤 먼저 입금하고 차를 가져갑니다. "
    "{full} 어디든 기사가 차 있는 자리로 가고, 차는 등록 폐차장으로 들어갑니다. 말소가 끝나면 말소증을 문자로 보내드립니다.",
    "네 단계입니다 — 차 번호 보내기, 금액·날짜 정하기, 입금하고 차 출발, 말소증 문자. {short} 폐차장을 직접 찾아가실 필요 없이 "
    "기사가 차 있는 자리로 가고, 차량 확인하면 먼저 입금하고 그다음에 차를 가져갑니다. 차는 등록 폐차장에서 말소합니다.",
    "전화나 문자로 차 번호만 주시면 시작됩니다. 폐차 전에 수출 시세와 비교해서 더 높은 쪽으로 안내하고, 날짜를 정해 기사가 "
    "{full} 차 있는 자리로 갑니다. 차량 확인 후 먼저 입금하고, 차가 등록 폐차장에 들어가 말소되면 말소증을 문자로 보내드립니다.",
    "순서는 차 번호, 금액·날짜, 입금, 말소증입니다. 먼저 차 번호로 폐차값·수출값 둘 다 알려드리고, 정하신 날에 기사가 가서 차를 "
    "확인하면 먼저 입금합니다. 그 뒤 차를 가져가 등록 폐차장에서 말소하고, 말소증은 문자로 보내드립니다. 견인비는 따로 없어요.",
    "차 번호를 남기시면 폐차값과 수출값을 같이 알려드리는 것부터 시작합니다. 금액과 날짜가 맞으면 기사가 {full} 차 있는 자리로 가서 "
    "차를 확인하고 먼저 입금한 뒤 차를 가져갑니다. 차는 등록 폐차장으로 들어가고, 말소가 끝나면 말소증을 문자로 보내드립니다.",
]
PILOT = [("강원특별자치도", "강릉시"), ("경기도", "포천시")]
SKIP = {("경기도", "광주시"): "짧은 이름 '광주'가 다른 지역과 겹침",
        ("대구광역시", "달성군"): "긴 이름으로 더 많이 찾음", ("전남광주통합특별시", "신안군"): "긴 이름으로 더 많이 찾음",
        ("충청북도", "영동군"): "긴 이름으로 더 많이 찾음"}
NEW_FROM = "2026-12-01"      # 이 날부터 만든 구·시군 쪽은 아직 네이버가 읽어 가는 중이라 뺀다
BEFORE_DAYS = 28
_cache: dict | None = None


def load() -> dict:
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(FILE.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 — 파일이 없으면 시험을 안 하는 것
            _cache = {}
    return _cache


def treated(d: dict) -> set[str]:
    return set(d.get("A", [])) | set(d.get("pilot", [])) | set(d.get("city_A", []))


def untreated(d: dict) -> set[str]:
    return set(d.get("B", [])) | set(d.get("city_B", []))


def faqs(slug: str, full: str) -> list[tuple[str, str]]:
    """그 구·시군 쪽에 넣을 [(질문, 답), …] — 지금은 둘(절차·서류). A 묶음·따로 넣는 곳·큰 시 묶음의 넣는 쪽만, 아니면 빈 목록.
    build_gu 가 부른다."""
    d = load()
    if not d or slug not in treated(d):
        return []
    short = (d.get("short") or {}).get(slug)
    if not short:
        return []
    full = (d.get("full") or {}).get(slug) or full          # 큰 시 묶음은 구 이름이 아니라 시 이름으로("수원시 어디든")
    h = int(hashlib.sha1(("phrase-test:" + slug).encode("utf-8")).hexdigest(), 16)
    return [(QUESTION.format(short=short), ANSWERS[h % len(ANSWERS)].format(short=short, full=full)),
            (QUESTION2.format(short=short), ANSWERS2[(h // 7) % len(ANSWERS2)].format(short=short, full=full))]


def same_as_documents_question(q: str) -> bool:
    """통화 질문 풀의 서류 질문("폐차하려면 서류 뭐가 필요해요?")인가 — 둘째 질문(QUESTION2)과 같은 것을 물어, 같이 싣지 않는다.
    지역 질문(gu.json 의 faqs)은 건드리지 않는다."""
    import variants as V
    return "서류" in q and "필요" in q and any(q == cq for cq, _ in V.CALL_FAQ)


def questions(slug: str) -> list[str]:
    """그 쪽에 들어가(거나 들어가면 안 되)는 질문 글자들 — check_pages 가 쓴다."""
    short = (load().get("short") or {}).get(slug, "")
    return [QUESTION.format(short=short), QUESTION2.format(short=short)] if short else []


PAIR_DAYS = 56               # 짝을 지을 때 보는 지난 날 수(네이버에서 들어온 날 수)


def eligible() -> tuple[list[dict], list[str]]:
    """(나눌 수 있는 시·군 쪽 — 지난 8주 네이버에서 들어온 날 수 큰 순, 뺀 곳과 까닭)."""
    gu = json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))
    vol = {(e["sido"], e["sigungu"]): e.get("volume") or 0
           for e in json.loads((ROOT / "data" / "priority_regions.json").read_text(encoding="utf-8")).get("gu", [])}
    names = [g["sigungu"] for g in gu]
    out, skipped = [], []
    for g in gu:
        sg = g["sigungu"]
        if not sg or " " in sg or not sg.endswith(("시", "군")):
            continue
        key = (g["sido"], sg)
        if key in PILOT:
            continue
        why = (SKIP.get(key) or ("같은 이름이 둘" if names.count(sg) > 1 else "")
               or ("12월에 새로 만든 쪽" if str(g.get("checked_on", "")) >= NEW_FROM else ""))
        if why:
            skipped.append(f"{sg}({why})")
            continue
        out.append({"slug": g["slug"], "name": sg, "short": sg[:-1], "volume": vol.get(key, 0), "sido": g["sido"]})
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_site
    days = json.loads((ROOT / "data" / "ga4_daily.json").read_text(encoding="utf-8"))["days"]
    keys = sorted(k for k in days if "landing" in (days[k] or {}))[-PAIR_DAYS:]
    seen = visit_days(days, {x["slug"]: "/gu/" + build_site.gu_file(x["sido"], x["name"]) for x in out}, keys[0], keys[-1])
    for x in out:
        x["visits"] = seen[x["slug"]]
    out.sort(key=lambda x: (-x["visits"], -x["volume"], x["slug"]))
    return out, skipped


def cities() -> list[dict]:
    """구가 있는 시마다: 시 이름 검색량(겹치는 검색어는 한 번만), 지난 8주에 가장 많이 들어온 구 쪽(그 시의 얼굴). 검색량 큰 순."""
    import re
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_site
    gu = json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))
    pr = {(e["sido"], e["sigungu"]): e for e in json.loads((ROOT / "data" / "priority_regions.json").read_text(encoding="utf-8")).get("gu", [])}
    days = json.loads((ROOT / "data" / "ga4_daily.json").read_text(encoding="utf-8"))["days"]
    keys = sorted(k for k in days if "landing" in (days[k] or {}))[-PAIR_DAYS:]
    by: dict[tuple[str, str], list[dict]] = {}
    for g in gu:
        if " " in g["sigungu"]:
            by.setdefault((g["sido"], g["sigungu"].split()[0]), []).append(g)
    out = []
    for (sido, city), gs in by.items():
        old = [g for g in gs if str(g.get("checked_on", "")) < NEW_FROM]
        if len(gs) < 2 or not old:
            continue
        kw: dict[str, int] = {}
        for g in gs:
            for k in pr.get((sido, g["sigungu"]), {}).get("keywords", []):
                if m := re.match(r"(.+?) (\d+)$", k):
                    kw[m.group(1)] = int(m.group(2))
        seen = visit_days(days, {g["slug"]: "/gu/" + build_site.gu_file(sido, g["sigungu"]) for g in old}, keys[0], keys[-1])
        face = sorted(old, key=lambda g: (-seen[g["slug"]], g["slug"]))[0]
        out.append({"city": city, "short": city[:-1], "slug": face["slug"], "face": face["sigungu"], "volume": sum(kw.values()),
                    "visits": seen[face["slug"]]})
    out.sort(key=lambda x: (-x["volume"], x["city"]))
    return out


def split() -> dict:
    rows, skipped = eligible()
    gu = {(g["sido"], g["sigungu"]): g for g in json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))}
    a, b, short = [], [], {}
    for i in range(0, len(rows) - 1, 2):
        pair = sorted(rows[i:i + 2], key=lambda x: hashlib.sha1(("phrase-test:" + x["slug"]).encode("utf-8")).hexdigest())
        a.append(pair[0]["slug"])
        b.append(pair[1]["slug"])
    if len(rows) % 2:
        b.append(rows[-1]["slug"])                      # 짝이 없는 마지막 한 장은 그대로 두는 쪽
    for r in rows:
        short[r["slug"]] = r["short"]
    pilot = []
    for key in PILOT:
        if key in gu:
            pilot.append(gu[key]["slug"])
            short[gu[key]["slug"]] = key[1][:-1]
    ca, cb, full = [], [], {}
    cs = cities()
    for i in range(0, len(cs) - 1, 2):                     # 큰 시: 검색량이 비슷한 시끼리 짝, 짝 안에서는 시 이름으로
        pair = sorted(cs[i:i + 2], key=lambda x: hashlib.sha1(("phrase-test-city:" + x["city"]).encode("utf-8")).hexdigest())
        ca.append(pair[0]["slug"])
        cb.append(pair[1]["slug"])
    if len(cs) % 2:
        cb.append(cs[-1]["slug"])
    for c in cs:
        short[c["slug"]] = c["short"]
        full[c["slug"]] = c["city"]
    return {"설명": "손님이 치는 말 시험(scripts/phrase_test.py). A = 질문 하나를 넣은 쪽, B = 그대로 둔 쪽, pilot = 넣되 견줌에서는 빼는 곳, "
                  "city_A·city_B = 구가 있는 큰 시의 얼굴 쪽(넣는 시·그대로 두는 시). 한 번 나눈 묶음은 바꾸지 않는다. 손으로 고치지 않는다.",
            "started": "", "A": a, "B": b, "pilot": pilot, "city_A": ca, "city_B": cb, "short": short, "full": full, "skipped": skipped,
            "volume_sum": {"A": sum(r["volume"] for r in rows if r["slug"] in set(a)),
                           "B": sum(r["volume"] for r in rows if r["slug"] in set(b))},
            "visit_days_8w": {"A": sum(r["visits"] for r in rows if r["slug"] in set(a)),
                              "B": sum(r["visits"] for r in rows if r["slug"] in set(b))}}


def visit_days(days: dict, paths: dict[str, str], lo: str, hi: str) -> dict[str, int]:
    """쪽 이름 → 네이버에서 들어온 날 수(lo~hi). 같은 사람이 하루에 여러 번 온 것은 한 번."""
    c = {s: 0 for s in paths}
    back = {p: s for s, p in paths.items()}
    for k, v in days.items():
        if not (lo <= k <= hi):
            continue
        seen = {urllib.parse.unquote(r.get("page", "")) for r in (v or {}).get("landing", [])
                if r.get("bucket") == "네이버" and r.get("sessions")}
        for p in seen:
            if p in back:
                c[back[p]] += 1
    return c


def report() -> list[str]:
    d = load()
    if not d:
        return ["손님이 치는 말 시험: 묶음 파일이 없음(시험 안 함)"]
    if not d.get("started"):
        return [f"손님이 치는 말 시험: 묶음은 나눴고(A {len(d['A'])} · B {len(d['B'])} · 따로 {len(d.get('pilot', []))}) 아직 시작 전"]
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_site
    gu = {g["slug"]: g for g in json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))}
    everyone = d["A"] + d["B"] + d.get("pilot", []) + d.get("city_A", []) + d.get("city_B", [])
    paths = {s: "/gu/" + build_site.gu_file(gu[s]["sido"], gu[s]["sigungu"]) for s in everyone if s in gu}
    days = json.loads((ROOT / "data" / "ga4_daily.json").read_text(encoding="utf-8"))["days"]
    keys = sorted(k for k in days if "landing" in (days[k] or {}))
    start = date.fromisoformat(d["started"])
    last = date.fromisoformat(keys[-1])
    n_after = (last - start).days + 1
    b_lo, b_hi = (start - timedelta(days=BEFORE_DAYS)).isoformat(), (start - timedelta(days=1)).isoformat()
    before = visit_days(days, paths, b_lo, b_hi)
    after = visit_days(days, paths, d["started"], keys[-1]) if n_after > 0 else {s: 0 for s in paths}
    lines = [f"손님이 치는 말 시험({d['started']} 시작, 오늘까지 {max(n_after, 0)}일 치): 네이버에서 들어온 날 수"]
    for name in ("A", "B"):
        sl = [s for s in d[name] if s in paths]
        bb, aa = sum(before[s] for s in sl), sum(after[s] for s in sl)
        per_b, per_a = bb / BEFORE_DAYS * 7, (aa / n_after * 7 if n_after > 0 else 0)
        lines.append(f"  - {'넣은 쪽 A' if name == 'A' else '그대로 둔 쪽 B'} {len(sl)}장: 넣기 전 4주 {bb}(한 주 {per_b:.1f}) → "
                     f"넣은 뒤 {aa}(한 주 {per_a:.1f})")
    if n_after >= 14:
        k = n_after / BEFORE_DAYS
        diffs = []
        for sa, sb in zip(d["A"], d["B"]):                # 짝끼리: (A 가 는 만큼) − (B 가 는 만큼)
            if sa in paths and sb in paths:
                diffs.append((after[sa] - before[sa] * k) - (after[sb] - before[sb] * k))
        obs = sum(diffs)
        rnd = random.Random(1230)
        hits = sum(1 for _ in range(5000) if abs(sum(x if rnd.random() < 0.5 else -x for x in diffs)) >= abs(obs))
        lines.append(f"  - 짝끼리 견준 차이 합 {obs:+.1f}(＋면 넣은 쪽이 더 늘어남) · 우연으로 이만큼 벌어질 확률 {hits / 5000:.0%}"
                     + (" — 4주가 되기 전에는 판단하지 않음" if n_after < 28 else ""))
    else:
        lines.append("  - 2주가 되기 전에는 견주지 않음(한 장에 한 주 한 번꼴이라 숫자가 너무 작음)")
    for s in d.get("pilot", []):
        if s in paths:
            lines.append(f"  - 따로 보는 곳 {gu[s]['sigungu']}: 넣기 전 4주 {before[s]} → 넣은 뒤 {after[s]}")
    # 큰 시 묶음: 2026-12-30 낮부터 "그대로 둔 시"에는 시 전체 쪽(scripts/build_city.py)을 새로 만들었다 — 두 길(구 쪽 한 장에 질문 / 시 전체 쪽)을 견준다
    import build_city
    hubs = {c["city"]: "/si/" + build_city.city_file(c["city"]) for c in build_city.load()}
    hub_after = visit_days(days, hubs, d["started"], keys[-1]) if hubs and n_after > 0 else {}
    full = d.get("full") or {}
    for name, label in (("city_A", "큰 시 — 구 쪽 한 장에 질문을 넣은 시"), ("city_B", "큰 시 — 그대로 둔 시")):
        sl = [s for s in d.get(name, []) if s in paths]
        if not sl:
            continue
        made = [s for s in sl if full.get(s) in hubs]
        if made and name == "city_B":
            label = "큰 시 — 시 전체 쪽을 새로 만든 시"
        lines.append(f"  - {label} {len(sl)}곳(구 쪽 한 장): 넣기 전 4주 {sum(before[s] for s in sl)} → 넣은 뒤 {sum(after[s] for s in sl)} — "
                     + " · ".join(f"{full.get(s, s)} {before[s]}→{after[s]}" for s in sl))
        if made:
            lines.append("    · 새 시 전체 쪽으로 들어온 날: " + " · ".join(f"{full[s]} {hub_after.get(full[s], 0)}" for s in made)
                         + f" (합 {sum(hub_after.get(full[s], 0) for s in made)})")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["assign", "report", "show"])
    ap.add_argument("name", nargs="?")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    if a.cmd == "report":
        print("\n".join(report()))
        return 0
    if a.cmd == "show":
        gu = json.loads((ROOT / "data" / "gu.json").read_text(encoding="utf-8"))
        for g in gu:
            if g["sigungu"] == a.name:
                qas = faqs(g["slug"], g["sigungu"] or g["sido"])
                print(f"{g['sido']} {g['sigungu']}: " + ("".join(f"\n  질문: {q}\n  답: {a}" for q, a in qas) if qas else "넣지 않는 쪽"))
        return 0
    d = split()
    full = d.get("full") or {}
    print("큰 시 — 넣는 시: " + " · ".join(full[s] for s in d["city_A"]) + " / 그대로 두는 시: " + " · ".join(full[s] for s in d["city_B"]))
    print(f"A(넣는 쪽) {len(d['A'])}장 · 월 검색량 합 {d['volume_sum']['A']} · 지난 8주 들어온 날 {d['visit_days_8w']['A']} / "
          f"B(그대로) {len(d['B'])}장 · {d['volume_sum']['B']} · {d['visit_days_8w']['B']} / "
          f"따로 넣는 곳 {len(d['pilot'])}장 / 뺀 곳 {len(d['skipped'])}: " + " · ".join(d["skipped"]))
    if a.write:
        if FILE.exists():
            print("이미 묶음 파일이 있음 — 한 번 나눈 묶음은 바꾸지 않는다(안 고침)")
            return 1
        FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"적음: {FILE.relative_to(ROOT)} (started 는 쪽이 실제로 나간 날에 적는다)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
