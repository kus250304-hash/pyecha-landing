"""
순서·개수 기대기 시험(2026-12-24, 미소폐차 넘김 3번 "뒤집어 시험").

페이지 글을 "페이지 순번·전체 개수"에 기대어 고르는 코드가 남아 있으면, 새 페이지가 하나 생길 때 남의 페이지 글이 바뀐다
(12/18~12/23 구 페이지 137~199장이 아침마다 바뀐 일). 이 시험은 저장소를 임시 폴더에 통째로 복사해 거기서만 자료를
바꿔 다시 만들고, 바꾸기 전과 한 쪽씩 견준다. 저장소 자체는 읽기만 한다(복사본은 끝나면 지움).

사용법
  python3 scripts/order_test.py            # 아래 시험을 모두 돌리고 표로 보여 줌(4~5분, 임시 폴더 약 0.5GB)
  python3 scripts/order_test.py --keep     # 복사본을 지우지 않음(자세히 들여다볼 때)

시험과 기대
  뒤집기(동 목록 / 구 목록 / 시·도 목록)   → 바뀌는 쪽 0  ··· 순서에 기대는 곳이 없어야 한다
  동 하나 빼기 · 동 하나 더하기            → 같은 구의 다른 동 쪽은 맨 아래 지역 링크 한 줄만 바뀌고 본문(날짜)은 그대로.
                                            본문이 바뀌어도 되는 쪽: 그 구 쪽·그 시·도 쪽(동 목록·개수), 이름이 같은 다른 동(제목의 구 이름),
                                            사례 카드 몫이 옮겨 간 같은 구의 동 한두 쪽
  구 하나 빼기                             → 다른 구 쪽은 링크 한 줄만, 본문이 바뀌는 것은 그 시·도 쪽과 그 구의 동 쪽(길 안내)
  통화 FAQ 하나 더하기                     → 전체의 10% 아래(2026-12-24 기준 32쪽). 전부 바뀌면 풀 크기에 기대는 것
"통과"는 [본문이 바뀐 '상관없는' 쪽 0]으로 본다: 뒤집기에서는 바뀐 쪽 전부, 빼기·더하기에서는 다른 시·도의 쪽(이름 같은 동 빼고).

알아 둘 것
- 사례 목록(cases/index.json)을 뒤집으면 같은 날짜 사례끼리 자리가 바뀌어 동 쪽 140장쯤이 달라진다. 목록은 늘 뒤에 붙이기만
  해서 실제로는 일어나지 않는 일이라 고치지 않았다(고치면 그날 140쪽이 한 번 바뀜). 그래서 이 시험에는 넣지 않는다.
"""
import argparse
import collections
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GLOBS = ["pages/*.html", "gu/*.html", "si/*.html", "guide/*.html", "cases/*.html", "qna/*.html", "index.html"]
TAG = re.compile(r"<[^>]+>")
DATE_LINE = "최종 업데이트"


def snap(t: Path) -> dict[str, str]:
    return {f.relative_to(t).as_posix(): f.read_text(encoding="utf-8") for g in GLOBS for f in t.glob(g)}


def build(t: Path) -> str:
    r = subprocess.run([sys.executable, "scripts/build_site.py"], cwd=t, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("빌드 실패:\n" + (r.stderr or r.stdout)[-800:])
    return (r.stdout.strip().splitlines() or [""])[-1]


def lines(html: str) -> list[str]:
    body = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html.split("<body", 1)[-1], flags=re.S)
    return [x.strip() for x in TAG.sub("\n", body).split("\n") if x.strip()]


def body_changed(a: str, b: str) -> bool:
    """본문(해시에 들어가는 글)이 바뀌었는지 = '최종 업데이트' 줄이 달라졌는지로 본다(빌드가 해시가 바뀐 쪽만 날짜를 고침)."""
    da = [x for x in lines(a) if DATE_LINE in x]
    db = [x for x in lines(b) if DATE_LINE in x]
    return da != db or (not da and a != b and lines(a) != lines(b))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    tmp = Path(tempfile.mkdtemp(prefix="order-test-"))
    t = tmp / "site"
    print(f"복사본 만드는 중 … {t}")
    shutil.copytree(ROOT, t, ignore=shutil.ignore_patterns(".git", ".cases_staging", "__pycache__"))
    print("기준 만들기:", build(t)[:90])
    base_files = {f: (t / f).read_bytes() for f in ("data/regions.json", "data/gu.json", "data/si.json", "data/faq_pool.json",
                                                     "data/page_hashes.json")}
    a = snap(t)
    regions = json.loads(base_files["data/regions.json"])
    slug_sido = {r["slug"]: r["sido"] for r in regions}
    gu_data = json.loads(base_files["data/gu.json"])
    sys.path.insert(0, str(ROOT / "scripts"))
    from build_site import SIDO_SHORT, gu_file  # noqa: E402
    gu_sido = {"gu/" + gu_file(g["sido"], g.get("sigungu", "")): g["sido"] for g in gu_data}

    def sido_of(path: str) -> str:
        if path.startswith("pages/"):
            return slug_sido.get(path[6:-5], "?")
        if path.startswith("gu/"):
            return gu_sido.get(path, "?")
        if path.startswith("si/"):
            return next((k for k, v in SIDO_SHORT.items() if path == f"si/{v}-폐차장.html"), "?")
        return ""

    def load(f):
        return json.loads((t / f).read_text(encoding="utf-8"))

    def save(f, d):
        (t / f).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    def restore():
        # 자료 파일뿐 아니라 쪽 파일도 기준으로 되돌린다 — 구·시·도 쪽의 "최종 업데이트" 날짜는 디스크에 있던 옛 쪽과 견줘 정해져서,
        # 자료만 되돌리고 다시 만들면 시험 중에 바뀐 날짜가 그대로 남는다(2026-12-24 처음 돌렸을 때 걸림).
        for f, raw in base_files.items():
            (t / f).write_bytes(raw)
        for rel, text in a.items():
            (t / rel).write_text(text, encoding="utf-8")
        for extra in t.glob("pages/*-zzztest.html"):
            extra.unlink()
        build(t)
        back = snap(t)
        bad = [p for p in a if back.get(p) != a[p]]
        if bad:
            raise SystemExit(f"되돌렸는데 기준과 다른 쪽이 있음(시험을 믿을 수 없음): {bad[:5]}")

    mid = len(regions) // 2
    mid_gu = len(gu_data) // 2
    results = []

    def run(name: str, change, home_sido: str | None, same_name: str | None = None, limit: int | None = 0):
        change()
        build(t)
        b = snap(t)
        ch = [p for p in a if p in b and a[p] != b[p]]
        body = [p for p in ch if body_changed(a[p], b[p])]
        if home_sido is None:        # 뒤집기·FAQ: 본문이 바뀐 쪽 전부가 '상관없는 쪽'
            stray = body
        else:                        # 빼기·더하기: 다른 시·도의 쪽(이름 같은 동 빼고)
            stray = [p for p in body if sido_of(p) not in ("", home_sido)
                     and not (same_name and p.startswith("pages/") and p[:-5].endswith(same_name))]
        ok = len(stray) <= (limit if limit is not None else 0)
        results.append((name, len(ch), len(body), len(stray), "통과" if ok else "걸림", stray[:4]))
        print(f"  {name}: 바뀐 쪽 {len(ch)} · 본문까지 바뀐 쪽 {len(body)} · 상관없는 쪽 {len(stray)} → {'통과' if ok else '걸림'}")
        restore()

    def reverse(f):
        def go():
            d = load(f)
            d.reverse()
            save(f, d)
        return go

    run("동 목록 뒤집기", reverse("data/regions.json"), None)
    run("구 목록 뒤집기", reverse("data/gu.json"), None)
    run("시·도 목록 뒤집기", reverse("data/si.json"), None)

    x = regions[mid]

    def drop_dong():
        d = load("data/regions.json")
        d.pop(mid)
        save("data/regions.json", d)
    run(f"동 하나 빼기({x['sigungu']} {x['dong']})", drop_dong, x["sido"], same_name="-" + x["slug"].rsplit("-", 1)[-1])

    def add_dong():
        d = load("data/regions.json")
        y = dict(x)
        y["slug"] = x["slug"].rsplit("-", 1)[0] + "-zzztest"
        y["code"] = "9" + str(x["code"])[1:]
        y["dong"] = "가나동"
        d.append(y)
        save("data/regions.json", d)
    run(f"동 하나 더하기({x['sigungu']})", add_dong, x["sido"])

    g = gu_data[mid_gu]

    def drop_gu():
        d = load("data/gu.json")
        d.pop(mid_gu)
        save("data/gu.json", d)
    run(f"구 하나 빼기({g.get('sigungu') or g['sido']})", drop_gu, g["sido"])

    def add_faq():
        d = load("data/faq_pool.json")
        it = dict(d["items"][-1])
        it["q"] = "시험 질문입니다, 이 차도 되나요?"
        it.pop("pinned", None)
        d["items"].append(it)
        save("data/faq_pool.json", d)
    total = sum(1 for p in a if p.startswith(("pages/", "gu/", "si/")))
    run("통화 FAQ 하나 더하기", add_faq, None, limit=total // 10)

    print("\n| 시험 | 바뀐 쪽 | 본문까지 바뀐 쪽 | 상관없는 쪽 | 결과 |\n|---|---|---|---|---|")
    for name, n, nb, ns, ok, ex in results:
        print(f"| {name} | {n} | {nb} | {ns} | {ok} |" + (f"  ← {ex}" if ok == "걸림" else ""))
    if args.keep:
        print(f"복사본: {t}")
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(0 if all(r[4] == "통과" for r in results) else 1)


if __name__ == "__main__":
    main()
