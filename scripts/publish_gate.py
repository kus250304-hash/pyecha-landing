"""
자동생성 루틴이 main 에 바로 push 하기 직전에 돌리는 최종 관문.

사용법 (오늘 작업을 로컬에서 커밋한 뒤, push 전에)
  python3 scripts/publish_gate.py
  python3 scripts/publish_gate.py --base <커밋>   # 시험용: origin/main 대신 다른 기준과 비교(fetch 안 함)

확인하는 것 — 하나라도 실패하면 "통과 못 함"과 이유를 출력하고 종료 코드 1 (그러면 main 에 push 하지 않는다)
  1. 커밋하지 않은 변경이 없는지
  2. 최신 origin/main 위에 쌓은 커밋인지 (git fetch 후 확인)
  3. 바뀐 파일이 페이지 데이터 쪽으로만 한정되는지 (scripts/·templates/·CLAUDE.md·설정은 안 됨)
  4. 기존 regions.json 항목이 그대로인지(지워지거나 바뀐 것 없음), code·slug 중복 없는지
  5. 새로 들어간 지역마다 사실 확인 기록(data/fact_checks/)이 있는지
  6. 다시 렌더링해도 바뀌는 파일이 없는지 (build_site.py, build_index.py)
  7. check_pages.py 전체 검사 오류 0
  8. 기존 쪽이 한꺼번에 너무 많이 바뀌지 않았는지(2026-12-24, 아래 BIG_CHANGE) — 본문 해시(data/page_hashes.json)가 바뀐
     기존 쪽을 종류별로 세어 기준을 넘으면 멈춘다. 12/18~12/23 엿새 동안 새 구 페이지 한두 장 때문에 기존 구 페이지
     137~199장의 문장이 아침마다 바뀌었는데 그대로 올라갔다. 이 기준이면 첫날 멈췄다(지난 한 달 기록에 대 봄:
     평소 가장 많던 날 구 91·동 177 은 통과, 문장이 밀리던 닷새 가운데 나흘은 멈춤). 시·도 쪽은 기준 없이 숫자만 적는다.
     - 등록대수 통계 파일(data/vehicle_stats*.json)이 같이 바뀐 날은 구·시군 쪽을 세지 않는다(통계 줄이 구·시군 쪽 전부에 들어감).
     - 일부러 한 큰 변경이면 사람 세션이 data/big_change_ok.json 에 {"date": "오늘(한국 날짜)", "why": "까닭"} 을 적어 main 에
       올려 둔다(그날 하루만 통과). 루틴은 이 파일을 만들거나 고치지 않는다(허용 경로 밖).
       "max": {"gu": 150} 처럼 적으면 그 수까지만 통과한다(2026-12-24 저녁 — 미리 세어 본 큰 변경을 전날 허락해 둘 때).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOWED_PREFIXES = (
    "data/regions.json", "data/batches/held/", "data/fact_checks/",
    "pages/", "cases/", "index.html", "sitemap.xml",
    "sitemap-", "data/page_hashes.json",
    "rss.xml",  # 네이버 RSS 제출용(2026-10-22, scripts/sitemap_lib.write_rss)  # 나눈 사이트맵·본문 해시 기록(2026-10-20, scripts/sitemap_lib.py)
    "gu/", "data/gu.json",  # 구 페이지(2026-09-29 추가)
    "guide/",  # 공통 안내 페이지(2026-10-01 추가). 맨 아래 지역 링크가 바뀌면 다시 렌더링된다
    "qna/", "data/qna.json",  # 폐차 질문 사전(2026-12-15, scripts/qna.py — 2026-12-18부터 매일 루틴 3-0c 가 통과 쪽을 하루 2쪽까지 내놓음)
    "data/gu_held.json",  # 보류한 구 (2026-10-01 추가, 매일 같은 구를 다시 뽑지 않게)
    "si/", "data/si.json", "data/si_held.json",  # 시·도 페이지(2026-10-02 추가)
    "data/shorts_matches.json",  # 쇼츠↔사례 짝 목록(2026-10-16 추가, scripts/shorts.py match)
    "data/region_news.json",  # 관청 소식 장부(2026-12-11, 루틴 8-4~8-6 이 채움, scripts/region_news.py)
    "data/dong_boost.json",  # 반응 온 동 페이지(2026-11-19부터 루틴 3-0b 가 빌드 전에 씀, scripts/proof_blocks.py boost)
    "docs/index-requests.md",  # 구글·네이버 색인 요청 기록(2026-10-18, 2026-10-29 둘로 나눔, scripts/pick_index_requests.py --write 만 덧붙임)
    "docs/audit/",  # 매달 1일 사이트 점검 표(2026-10-20, scripts/site_audit.py)
    "og/",  # 동·구·시 페이지 대표 이미지(2026-10-10 추가, build_site.py 가 새 페이지마다 만든다)
    "data/vehicle_stats.json", "data/vehicle_stats_old10_est.json", "data/vehicle_stats_total.json",  # 우선순위용 등록대수 통계
)


# 기존 쪽이 한 번에 이만큼 넘게 바뀌면 멈춘다(본문 해시 기준, 쪽 종류별). 새로 만든 쪽은 세지 않는다.
# 시·도 쪽(15장)은 기준을 두지 않는다 — 문의가 몰린 날 "최근 받은 문의" 줄이 여러 시·도 쪽에서 같이 바뀌는 것은 정상이고,
# 문장이 밀리던 날에도 시·도 쪽은 2~5장뿐이라 가르는 힘이 없다(시·도 쪽 문장 번호는 2026-12-24 못 박음). 숫자만 알림 줄에 적는다.
BIG_CHANGE = {"gu": 120, "pages": 400}
BIG_NAMES = {"gu": "구·시군 쪽", "pages": "동 쪽", "si": "시·도 쪽"}
BIG_OK = ROOT / "data" / "big_change_ok.json"
STATS_PREFIX = "data/vehicle_stats"


def body_changes(old: dict, new: dict) -> dict[str, int]:
    """본문 해시가 바뀐 기존 쪽 수(종류별). old·new 는 data/page_hashes.json 의 내용."""
    out: dict[str, int] = {}
    for path, rec in new.items():
        before = old.get(path)
        if before is not None and before.get("hash") != rec.get("hash"):
            kind = path.split("/")[0] if "/" in path else "home"
            out[kind] = out.get(kind, 0) + 1
    return out


def big_change_fail(counts: dict[str, int], changed_files: list[str], today: str) -> tuple[str, str]:
    """(멈출 까닭, 알림 한 줄). 멈출 까닭이 빈 글이면 통과."""
    over = {k: n for k, n in counts.items() if n > BIG_CHANGE.get(k, 10 ** 9)}
    note = "기존 쪽 본문 바뀜 " + " · ".join(f"{BIG_NAMES[k]} {counts.get(k, 0)}" for k in BIG_NAMES)
    if not over:
        return "", note
    if any(f.startswith(STATS_PREFIX) for f in changed_files):
        over = {k: n for k, n in over.items() if k != "gu"}
        if not over:
            return "", note + " (등록대수 통계가 바뀐 날이라 구·시군 쪽은 세지 않음)"
    try:
        ok = json.loads(BIG_OK.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ok = {}
    limits = dict(BIG_CHANGE)
    if ok.get("date") == today and str(ok.get("why") or "").strip():
        caps = ok.get("max") if isinstance(ok.get("max"), dict) else {}
        # "max" 가 있으면 그 수까지만 허락한다(미리 세어 본 큰 변경에 여유를 조금 둔 수 — 그보다 훨씬 많으면 다른 일이 난 것)
        over = {k: n for k, n in over.items() if isinstance(caps.get(k), int) and n > caps[k]}
        if not over:
            return "", note + f" (사람이 허락한 큰 변경: {str(ok['why'])[:60]})"
        limits.update({k: caps[k] for k in over})
    what = ", ".join(f"{BIG_NAMES[k]} {n}장(기준 {limits[k]})" for k, n in over.items())
    return (f"기존 쪽이 한꺼번에 많이 바뀜(본문 기준): {what}. 새로 만든 쪽 수에 견줘 지나치면 글을 고르는 코드가 페이지 순번·개수에 "
            "기대는지부터 의심한다. 밀어 올리지 말고 그대로 보고한다 — 일부러 한 큰 변경이면 사람 세션이 "
            "data/big_change_ok.json 에 오늘 날짜와 까닭을 적은 뒤 다시 돈다."), note


def git(*args: str) -> str:
    # core.quotepath=false: 한글 파일 이름(gu/종로구-폐차장.html)을 "gu/\352..." 처럼 따옴표로 감싸지 않게 한다.
    # 감싸면 허용 폴더(gu/)로 시작하지 않는 것으로 잘못 판정된다(2026-10-01 루틴이 이것 때문에 막힘).
    return subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=ROOT, check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", help="비교 기준 (기본: 최신 origin/main)")
    base = ap.parse_args().base or "origin/main"
    fails: list[str] = []

    if git("status", "--porcelain").strip():
        print("통과 못 함: 커밋하지 않은 변경이 있습니다\n" + git("status", "--short"))
        sys.exit(1)

    if base == "origin/main":
        git("fetch", "-q", "origin", "main")
    if subprocess.run(["git", "merge-base", "--is-ancestor", base, "HEAD"], cwd=ROOT).returncode != 0:
        print("통과 못 함: 최신 main 위에 쌓은 커밋이 아닙니다 (그사이 main 이 바뀜)")
        sys.exit(1)

    changed = [f for f in git("diff", "--name-only", base, "HEAD").splitlines() if f]
    if not changed:
        print("통과 못 함: main 과 달라진 파일이 없습니다 (반영할 것 없음)")
        sys.exit(1)
    outside = [f for f in changed if not f.startswith(ALLOWED_PREFIXES)]
    if outside:
        fails.append(f"페이지 데이터 밖의 파일이 바뀜: {outside[:10]}")

    old = json.loads(git("show", f"{base}:data/regions.json"))
    new = json.loads((ROOT / "data" / "regions.json").read_text(encoding="utf-8"))
    new_by_code = {r.get("code"): r for r in new}
    touched = [r["slug"] for r in old if new_by_code.get(r.get("code")) != r]
    if touched:
        fails.append(f"기존 지역 항목이 지워지거나 바뀜: {touched[:10]}")
    for key in ("code", "slug"):
        values = [r.get(key) for r in new]
        dups = sorted({v for v in values if values.count(v) > 1})
        if dups:
            fails.append(f"{key} 중복: {dups[:10]}")

    old_codes = {r.get("code") for r in old}
    added = [r for r in new if r.get("code") not in old_codes]
    logged: set[str] = set()
    for f in (ROOT / "data" / "fact_checks").glob("*.json"):
        logged |= {x["code"] for x in json.loads(f.read_text(encoding="utf-8")) if x.get("items")}
    unlogged = [r["slug"] for r in added if r["code"] not in logged]
    if unlogged:
        fails.append(f"사실 확인 기록 없이 들어간 지역: {unlogged}")

    for script in ("build_site.py", "build_index.py"):
        if subprocess.run([sys.executable, str(ROOT / "scripts" / script)], cwd=ROOT, capture_output=True).returncode != 0:
            fails.append(f"{script} 실행 실패")
    rerender = git("status", "--porcelain").strip()
    if rerender:
        fails.append("다시 렌더링하면 바뀌는 파일이 있음:\n" + rerender[:1000])
        subprocess.run(["git", "checkout", "--", "."], cwd=ROOT)

    check = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_pages.py")], cwd=ROOT, capture_output=True, text=True)
    summary = check.stdout.strip().splitlines()[-1] if check.stdout.strip() else "(출력 없음)"
    if check.returncode != 0:
        errs = [l for l in check.stdout.splitlines() if l.startswith("오류:")]
        fails.append(f"check_pages.py 실패 — {summary}\n" + "\n".join(errs[:20]))

    # 8. 기존 쪽이 한꺼번에 너무 많이 바뀌지 않았는지(2026-12-24)
    big_note = ""
    try:
        from datetime import datetime, timedelta, timezone
        old_hashes = json.loads(git("show", f"{base}:data/page_hashes.json"))
        new_hashes = json.loads((ROOT / "data" / "page_hashes.json").read_text(encoding="utf-8"))
        today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()
        why, big_note = big_change_fail(body_changes(old_hashes, new_hashes), changed, today)
        if why:
            fails.append(why)
    except Exception as e:  # noqa: BLE001 — 기록을 못 읽으면 이 검사만 건너뛰고 알린다(다른 검사는 그대로)
        big_note = f"기존 쪽 본문 바뀜: 못 셈({type(e).__name__})"

    if fails:
        print("통과 못 함:")
        for f in fails:
            print("  -", f)
        if big_note:
            print("  (" + big_note + ")")
        sys.exit(1)
    print(f"통과: 새 지역 {len(added)}개, 바뀐 파일 {len(changed)}개, {summary}" + (f", {big_note}" if big_note else ""))


if __name__ == "__main__":
    main()
