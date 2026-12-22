"""
"○○ 차량등록사업소" 검색 가운데 폐차·말소와 닿는 검색이 얼마나 되는지 본다(2026-12-22). 사이트 페이지는 건드리지 않는다.

사용법: python scripts/naver_office_kw.py --date 2026-12-22
  → data/keywords/office_kw_<날짜>.csv, docs/office-keywords-<날짜>.md

네이버 검색광고 API 키워드도구를 scripts/naver_region_kw.py 의 load_env()·call() 로 부른다(키는 저장소 밖, 출력하지 않음, 1초에 1번 이하).
"""
import argparse
import csv
import json

from naver_region_kw import FIELDS, PRIORITY, ROOT, call, cnt, load_env

COMMON = ["차량등록사업소", "차량등록사업소폐차", "차량등록사업소말소", "자동차말소", "폐차말소", "말소증명서", "자동차등록원부", "차량말소확인"]
KEEP = ("사업소", "말소", "원부", "폐차")
CAR = ("차량", "자동차", "등록사업소")  # 상수도사업소 같은 다른 사업소는 비율에서 뺀다
TOP_REGIONS = 40


def regions() -> list[tuple[str, list[str]]]:
    """순위 위 40줄 → (시·군 이름, 조회 낱말). 일반구는 시 이름으로, 겹치면 한 번만."""
    out = {}
    for g in json.loads(PRIORITY.read_text(encoding="utf-8"))["gu"][:TOP_REGIONS]:
        name = (g["sigungu"] or "세종시").split()[0]
        out.setdefault(name, [f"{name[:-1]}차량등록사업소", f"{name}차량등록사업소"])
    return list(out.items())


def fetch(words: list[str]) -> tuple[dict, list[str]]:
    env, got, failed = load_env(), {}, []
    for i in range(0, len(words), 5):
        chunk = words[i:i + 5]
        rows = call(env, chunk)
        if rows is None:  # 낱말 하나 때문에 묶음이 통째로 실패할 수 있어 하나씩 다시
            rows = []
            for w in chunk:
                one = call(env, [w])
                if one is None:
                    failed.append(w)
                rows += one or []
        got.update({x["relKeyword"]: x for x in rows})
        print(f"{min(i + 5, len(words))}/{len(words)}", flush=True)
    return got, failed


def vol(x: dict | None) -> int:
    return sum(cnt(x[f]) for f in FIELDS) if x else 0


def table(rows: list[tuple[str, dict | None]]) -> list[str]:
    out = ["| 키워드 | PC | 모바일 | 합 | 경쟁정도 | 월평균 광고수 |", "|---|---:|---:|---:|---|---:|"]
    for k, x in rows:
        out.append(f"| {k} | {x[FIELDS[0]]} | {x[FIELDS[1]]} | {vol(x):,} | {x.get('compIdx', '')} | {x.get('plAvgDepth', '')} |"
                   if x else f"| {k} | 결과 없음 | | | | |")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    date = ap.parse_args().date
    regs = regions()
    words = COMMON + [w for _, ws in regs for w in ws]
    got, failed = fetch(words)
    kept = sorted(((k, x) for k, x in got.items() if any(w in k for w in KEEP)), key=lambda kx: (-vol(kx[1]), kx[0]))

    with (ROOT / "data" / "keywords" / f"office_kw_{date}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["키워드", "PC", "모바일", "합", "경쟁정도", "월평균 광고수"])
        w.writerows([k, x[FIELDS[0]], x[FIELDS[1]], vol(x), x.get("compIdx", ""), x.get("plAvgDepth", "")] for k, x in kept)

    best = [max(((k, got.get(k)) for k in ws), key=lambda kx: vol(kx[1])) for _, ws in regs]
    none_ = [n for (n, _), (_, x) in zip(regs, best) if not x]
    best = sorted((b for b in best if b[1]), key=lambda kx: -vol(kx[1]))
    office = [(k, x) for k, x in kept if "사업소" in k and any(c in k for c in CAR)]
    both = [(k, x) for k, x in kept if "사업소" in k and ("폐차" in k or "말소" in k)]
    total, hit = sum(vol(x) for _, x in office), sum(vol(x) for _, x in both)
    summary = (f"차량등록사업소 검색 월 {total:,}회(키워드 {len(office)}개) 가운데 폐차·말소가 붙은 검색은 {hit:,}회"
               f"(키워드 {len(both)}개), {hit / total * 100 if total else 0:.2f}%입니다.")
    lines = [f"# 차량등록사업소 검색량 ({date})", "",
             "네이버 검색광고 API 키워드도구의 최근 한 달 검색량입니다. \"< 10\"은 5로 셌습니다. "
             f"원본은 `data/keywords/office_kw_{date}.csv`({len(kept)}개), 만드는 스크립트는 `scripts/naver_office_kw.py`.", "",
             "## ① 공통 낱말", "", *table([(k, got.get(k)) for k in COMMON]), "",
             "## ② 지역 사업소 검색량 상위 20", "",
             f"`data/priority_regions.json` 위 {TOP_REGIONS}줄을 시·군으로 묶은 {len(regs)}곳을 조회했습니다. 곳마다 \"시\"를 붙인 것과 뺀 것 중 검색량이 많은 쪽입니다. "
             "\"광주\"는 경기 광주시와 광주광역시 검색이 섞여 있습니다.", "",
             *table(best[:20]), "", "결과가 없는 곳: " + (", ".join(none_) or "없음"), "",
             "## ③ \"사업소\"와 \"폐차/말소\"가 함께 든 키워드 전부", "", *(table(both) if both else ["없음"]), "",
             "## ④ 한 줄 요약", "", summary, "",
             '둘 다 "< 10"인 키워드는 10회로 센 어림값입니다. 조회한 지역의 사업소 키워드와 공통 낱말만 더했고(전국 합이 아님), 차량등록과 상관없는 사업소(맑은물사업소 등)는 뺐습니다.', "",
             "조회 실패한 낱말: " + (", ".join(failed) or "없음")]
    (ROOT / "docs" / f"office-keywords-{date}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(summary, "실패:", failed or "없음")


if __name__ == "__main__":
    main()
