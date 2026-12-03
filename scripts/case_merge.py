"""같은 차가 사례 두 건으로 올라간 것을 하나로 합치고, 앞으로 두 번 만들어지지 않게 막는다(2026-12-02 병한님 "1").

왜: 옛 사진 묶음에 인수한 날 사진과 다음 날 사진이 따로 폴더로 있거나, 인박스에 같은 차를 시간 차를 두고 나눠 올리면
같은 차가 사례 두 건이 됐다(12/1 사이트 점검에서 9쌍, 주행거리·사진으로 같은 차 확인).

합치기(apply): 남길 사례(to)에 지울 사례(from)의 사진을 6장까지 이어 붙이고(build_cases.MAX_PHOTOS), 남길 사례에 없는
사연 칸만 채운 뒤(남길 사례 칸이 먼저), from 을 cases/index.json 에서 뺀다. from 사진 파일은 지운다(필요한 것은 to 이름으로
복사됨). 기록은 data/case_merges.json — build_cases.render_all_cases 가 cases/<from>.html 을 to 로 넘기는 자동 이동 페이지로
만들고(사이트맵·rss 밖), apply_slug_fixes 가 from 앞으로 온 고침(#번호 사연 등)을 to 로 돌린다.

막기(build_cases.py 가 새 사례를 만들기 직전에 same_car_case 로 본다): 같은 시·도·시·군·구 + 같은 차종(car_key 가 서로 포함)
+ 연식이 둘 다 있으면 같음 + 동이 둘 다 있으면 같음 + 날짜가 둘 다 있고 SAME_DAYS 일 안이면 같은 차로 보고 새로 만들지 않는다
(사진은 그 사례에 붙이고, 비어 있는 사연 칸만 채움). 날짜를 모르는 옛 차는 인박스 쪽(inbox_cases.match_cases)이 맞춘다.
연식이 1년 다르거나 날짜가 NEAR_DAYS 일 안인 것은 만들되 "같은 차일 수도" 줄만 남긴다(다른 차를 잘못 합치지 않게).

명령:
  python3 scripts/case_merge.py find              # 지금 사례 가운데 같은 차로 보이는 쌍(합치지 않음)
  python3 scripts/case_merge.py apply FROM TO --why "같은 차(주행거리 이어짐)"   # 합친 뒤 build_site.py 를 돌릴 것
"""
import argparse
import json
import re
import shutil
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MERGES = ROOT / "data" / "case_merges.json"
INDEX_PATH = ROOT / "cases" / "index.json"
IMAGES_DIR = ROOT / "cases" / "images"
SAME_DAYS = 3    # 이 날 수 안이면(연식·동이 안 어긋날 때) 같은 차로 보고 새로 만들지 않는다
NEAR_DAYS = 14   # 이 날 수 안인데 SAME 조건이 아니면 "같은 차일 수도" 줄만
# 같은 사진(2026-12-03): 사진 모양 지문 256칸 가운데 이만큼까지 다르면 같은 사진으로 본다.
# 잰 값: 가린 자리만 다른 같은 사진 2·10, 서로 다른 사진은 가장 가까워도 90 안팎(사례 사진 1,062장, 금천 엑센트로 잼)
PHOTO_SAME = 24
_HASHES: dict[str, int | None] = {}
KST = timezone(timedelta(hours=9))
BRANDS = re.compile(r"현대|기아|르노삼성|르노코리아|르노|쉐보레|한국지엠|GM대우|대우|쌍용|KG모빌리티|KGM")
YEAR_RE = re.compile(r"((?:19|20)\d{2})\s*년식")
SPELLING = {"세라토": "쎄라토", "쏘렌또": "쏘렌토", "산타페": "싼타페", "투산": "투싼"}  # 같은 차를 달리 적은 것


def load_json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def load_merges() -> list[dict]:
    return [m for m in (load_json(MERGES, {}) or {}).get("merges", []) if m.get("from") and m.get("to")]


def merge_map() -> dict[str, str]:
    """from slug → 지금 남아 있는 to slug(합친 사례를 또 합쳤으면 끝까지 따라감)."""
    direct = {m["from"]: m["to"] for m in load_merges()}
    out = {}
    for f in direct:
        t, seen = direct[f], {f}
        while t in direct and t not in seen:
            seen.add(t)
            t = direct[t]
        out[f] = t
    return out


def car_key(car: str) -> str:
    """차 이름 비교용: '2007년식 르노삼성 뉴SM5 LE BLACK' → '뉴sm5leblack'. 연식·제조사·띄어쓰기·괄호를 빼고 숫자는 남긴다
    (SM5 와 SM3, K5 와 K3 를 가르려고 — pc_cases.car_key 는 숫자를 빼서 쓰지 않음)."""
    v = YEAR_RE.sub("", car or "")
    v = BRANDS.sub("", v)
    for a, b in SPELLING.items():
        v = v.replace(a, b)
    return re.sub(r"[\s()\[\]·,./-]", "", v).lower()


def same_model(a: str, b: str) -> bool:
    ka, kb = car_key(a), car_key(b)
    if len(ka) < 2 or len(kb) < 2:
        return False
    return ka in kb or kb in ka


def year_of(car: str) -> str:
    m = YEAR_RE.search(car or "")
    return m.group(1) if m else ""


def day_of(v: str) -> date | None:
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        return None


def compare(a: dict, b: dict) -> str:
    """두 사례(또는 만들 사례)가 같은 차인지: "same" / "near" / ""."""
    if a.get("sido") != b.get("sido") or (a.get("sigungu") or "") != (b.get("sigungu") or ""):
        return ""
    if not same_model(a.get("car", ""), b.get("car", "")):
        return ""
    da, db = day_of(a.get("date")), day_of(b.get("date"))
    if not da or not db:
        return ""
    gap = abs((da - db).days)
    if gap > NEAR_DAYS:
        return ""
    ya, yb = year_of(a.get("car", "")), year_of(b.get("car", ""))
    dong_ok = not a.get("dong") or not b.get("dong") or a["dong"] == b["dong"]
    if gap <= SAME_DAYS and dong_ok and (not ya or not yb or ya == yb):
        return "same"
    if dong_ok and (not ya or not yb or abs(int(ya) - int(yb)) <= 1):
        return "near"
    return ""


def same_car_case(new: dict, index: list[dict]) -> tuple[dict | None, list[dict]]:
    """새로 만들 사례(new: sido·sigungu·dong·car·date)와 같은 차인 이미 만든 사례 하나(없거나 둘 이상이면 None)와
    '같은 차일 수도' 사례 목록."""
    same = [c for c in index if compare(new, c) == "same"]
    near = [c for c in index if compare(new, c) == "near"]
    return (same[0] if len(same) == 1 else None), near + (same if len(same) > 1 else [])


def photo_hash(path: Path, n: int = 16) -> int | None:
    """사진 한 장의 모양 지문(이웃한 칸의 밝기 차 n×n 칸). 크기·압축·가린 자리가 조금 달라도 같은 사진이면 거의 같다.
    못 여는 파일은 None. 같은 파일은 한 번만 센다."""
    key = str(path)
    if key not in _HASHES:
        try:
            from PIL import Image, ImageOps
            with Image.open(path) as im:
                im.draft("L", (n * 8, n * 8))
                # 휴대폰 원본은 "돌려서 보라"는 표시만 달고 있는 것이 많다. 사례 사진은 그 표시대로 돌려 저장하므로(save_photo) 같은 방향으로 맞춘다
                px = ImageOps.exif_transpose(im).convert("L").resize((n + 1, n), Image.LANCZOS).tobytes()
            bits = 0
            for y in range(n):
                row = y * (n + 1)
                for x in range(n):
                    bits = (bits << 1) | (px[row + x] > px[row + x + 1])
            _HASHES[key] = bits
        except Exception:
            _HASHES[key] = None
    return _HASHES[key]


def same_photo(a: int | None, b: int | None) -> bool:
    return a is not None and b is not None and bin(a ^ b).count("1") <= PHOTO_SAME


def dup_photos(case: dict, photos: list[Path]) -> set[int]:
    """photos 가운데 그 사례에 이미 붙어 있는 사진과 같은 사진의 번호(0부터)."""
    have = [photo_hash(IMAGES_DIR / n) for n in case.get("photos") or []]
    return {i for i, p in enumerate(photos) if any(same_photo(photo_hash(p), h) for h in have)}


def photo_hits(photos: list[Path], index: list[dict]) -> dict[str, set[int]]:
    """photos 가운데 이미 사례에 붙어 있는 사진과 같은 사진: {사례 slug: 겹치는 사진 번호들(0부터)}. 없으면 {}."""
    new = [photo_hash(p) for p in photos]
    hits: dict[str, set[int]] = {}
    if not any(h is not None for h in new):
        return hits
    for c in index:
        for name in c.get("photos") or []:
            h = photo_hash(IMAGES_DIR / name)
            for i, hn in enumerate(new):
                if same_photo(hn, h):
                    hits.setdefault(c["slug"], set()).add(i)
    return hits


def same_photo_case(photos: list[Path], index: list[dict]) -> tuple[dict | None, set[int], list[str]]:
    """새로 들어온 사진과 같은 사진이 이미 붙어 있는 사례를 찾는다(같은 사진 = 같은 차, 날짜·지역이 달라도).
    (사례 하나 | None, 겹치는 새 사진 번호들, 둘 이상의 사례와 겹치면 그 slug 목록)."""
    hits = photo_hits(photos, index)
    if len(hits) == 1:
        slug, idx = next(iter(hits.items()))
        return next(c for c in index if c["slug"] == slug), idx, []
    return None, set(), sorted(hits)


def fill_story(keep: dict, extra_story: dict) -> list[str]:
    """keep 의 story 에 없는 칸만 extra_story 에서 채운다(keep 칸이 먼저). 채운 칸 이름 목록. 금지 표현이면 채우지 않음."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import case_story
    from build_cases import banned_text
    have = dict(keep.get("story") or {})
    add = {k: v for k, v in (extra_story or {}).items() if v not in ("", None, []) and k not in have}
    if not add:
        return []
    story, why, _ = case_story.build_story({**add, **have}, banned_text)
    if story is None:
        print(f"  사연 칸은 채우지 않음({keep['slug']}): {why}")
        return []
    keep["story"] = story
    return sorted(k for k in add if k in story)


def add_photos(keep: dict, sources: list[Path], room_note: str = "") -> list[str]:
    """keep 사례 사진 뒤에 sources(이미 가린·줄인 사례 사진 파일)를 6장까지 이어 붙인다. 새 파일 이름 목록."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from build_cases import MAX_PHOTOS
    have = list(keep.get("photos") or [])
    room = MAX_PHOTOS - len(have)
    if room <= 0 or not sources:
        return []
    slug = keep["slug"]
    used = [int(m.group(1)) for n in have if (m := re.match(rf"{re.escape(slug)}-(\d+)\.jpg$", n))]
    start = max(used, default=0) + 1
    names = []
    for i, src in enumerate(sources[:room]):
        name = f"{slug}-{start + i}.jpg"
        shutil.copyfile(src, IMAGES_DIR / name)
        names.append(name)
    keep["photos"] = have + names
    keep["thumb"] = keep.get("thumb") or names[0]
    keep["photos_added"] = datetime.now(KST).strftime("%Y-%m-%d")
    return names


def apply_merge(index: list[dict], src_slug: str, dst_slug: str, why: str) -> str:
    """index 에서 src 를 dst 로 합친다(제자리 수정). 한 줄 요약."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import case_story
    by = {c["slug"]: c for c in index}
    if src_slug not in by:
        raise SystemExit(f"없는 사례: {src_slug}")
    if dst_slug not in by:
        raise SystemExit(f"없는 사례: {dst_slug}")
    src, dst = by[src_slug], by[dst_slug]
    if src["sido"] != dst["sido"] or src["sigungu"] != dst["sigungu"]:
        raise SystemExit(f"시·군·구가 다른 사례는 합치지 않음: {src_slug} ↔ {dst_slug}")
    files = [IMAGES_DIR / n for n in src.get("photos") or [] if (IMAGES_DIR / n).exists()]
    added = add_photos(dst, files)
    filled = fill_story(dst, src.get("story") or {})
    if not dst.get("spoken") and src.get("spoken"):
        dst["spoken"] = src["spoken"]
        filled.append("영상에서 한 말")
    vids = {v.get("id") for v in dst.get("videos") or []}
    for v in src.get("videos") or []:
        if v.get("id") not in vids:
            dst.setdefault("videos", []).append(v)
    case_story.finalize(dst)
    index.remove(src)
    for f in files:
        f.unlink(missing_ok=True)
    merges = load_json(MERGES, {}) or {}
    merges.setdefault("note", "같은 차가 사례 두 건으로 올라간 것을 하나로 합친 기록(scripts/case_merge.py). from 사례 주소는 to 로 "
                               "넘기는 자동 이동 페이지로 남는다(build_cases.render_all_cases). 손으로 고치지 않음.")
    merges.setdefault("merges", [])
    merges["merges"] = [m for m in merges["merges"] if m.get("from") != src_slug]
    merges["merges"].append({"from": src_slug, "to": dst_slug, "day": datetime.now(KST).strftime("%Y-%m-%d"), "why": why})
    MERGES.write_text(json.dumps(merges, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return (f"합침: {src_slug} → {dst_slug} (사진 {len(added)}장 붙임, 지금 {len(dst.get('photos') or [])}장"
            + (f", 채운 칸 {', '.join(filled)}" if filled else "") + ")")


def redirect_html(src_slug: str, dst_slug: str, base_url: str) -> str:
    """cases/<from>.html 자리에 두는 자동 이동 페이지(meta refresh, canonical 은 남긴 사례)."""
    rel = f"{dst_slug}.html"
    return ("<!DOCTYPE html>\n<html lang=\"ko\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<title>같은 차 사례 페이지로 이동합니다</title>\n"
            f"<link rel=\"canonical\" href=\"{base_url}/cases/{rel}\">\n"
            "<link rel=\"icon\" href=\"../favicon.ico\" sizes=\"any\">\n"
            f"<meta http-equiv=\"refresh\" content=\"0; url={rel}\">\n"
            f"<script>location.replace(\"{rel}\");</script>\n"
            "</head>\n<body>\n"
            f"<p><a href=\"{rel}\">같은 차 사례 페이지로 이동</a></p>\n"
            "</body>\n</html>\n")


def cmd_find(args) -> None:
    index = load_json(INDEX_PATH, []) or []
    seen = set()
    for a in index:
        for b in index:
            if a is b or (b["slug"], a["slug"]) in seen:
                continue
            k = compare(a, b)
            if k:
                seen.add((a["slug"], b["slug"]))
                print(f"{'같은 차' if k == 'same' else '같은 차일 수도'}: {a['slug']} ({a.get('car')}, {a.get('date')}, 사진 {len(a.get('photos') or [])}) "
                      f"↔ {b['slug']} ({b.get('car')}, {b.get('date')}, 사진 {len(b.get('photos') or [])})")
    if not seen:
        print("같은 차로 보이는 쌍 없음")


def cmd_apply(args) -> None:
    index = load_json(INDEX_PATH, []) or []
    print(apply_merge(index, args.src, args.dst, args.why))
    INDEX_PATH.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("다음: python3 scripts/build_site.py 로 페이지·사이트맵을 다시 만들고 check_pages.py")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("find").set_defaults(func=cmd_find)
    p = sub.add_parser("apply")
    p.add_argument("src", help="지울 사례 slug(from)")
    p.add_argument("dst", help="남길 사례 slug(to)")
    p.add_argument("--why", required=True)
    p.set_defaults(func=cmd_apply)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
