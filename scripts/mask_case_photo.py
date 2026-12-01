"""
이미 올라간 사례 사진(cases/images/)에서 남의 번호판·간판·사람·도로명판을 흐리게 가린다 (사람이 하는 세션에서 쓰는 도구).

  python3 scripts/mask_case_photo.py look <사진> x1,y1,x2,y2 [배율]     # 그 자리를 잘라 키워 본다(고치지 않음)
  python3 scripts/mask_case_photo.py mask <사진> x1,y1,x2,y2 [x1,y1,x2,y2 …]   # 그 자리들을 가린다

- 좌표는 사진 왼쪽 위가 0,0 인 픽셀. 먼저 `blog_drafts.py zoom` 이나 `look` 으로 자리를 찾고, 가린 뒤에는 사진을 다시 열어
  글자가 안 읽히는지 꼭 확인한다(가리기 전 사본은 .cases_staging/mask_check/ 에 남는다 — .gitignore 에 든 폴더).
- 가리는 법은 2026-11-30·12-01 에 쓴 것과 같다: 자리를 6픽셀 넓혀 10분의 1로 줄였다 키우고 흐리게. 숨은 정보(EXIF 등) 없는 새 파일로 저장한다.
- 파일 이름과 크기는 그대로라 페이지는 바뀌지 않는다. 올리기 전 `python3 scripts/check_pages.py` 오류 0건을 확인한다.
- PC 예약 작업은 이 도구를 쓰지 않는다(사진을 고치지 않고 빼기만 한다 — docs/blog-draft-rules.md 8-2).
"""
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
KEEP = ROOT / ".cases_staging" / "mask_check"
PAD = 6


def box(s: str) -> tuple[int, int, int, int]:
    x1, y1, x2, y2 = (int(v) for v in s.split(","))
    if not (x1 < x2 and y1 < y2):
        raise SystemExit(f"좌표가 이상함: {s} (x1,y1,x2,y2 — 왼쪽 위, 오른쪽 아래)")
    return x1, y1, x2, y2


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 4 or sys.argv[1] not in ("look", "mask"):
        raise SystemExit(__doc__)
    p = Path(sys.argv[2])
    p = (p if p.is_absolute() else ROOT / p).resolve()
    if p.parent != (ROOT / "cases" / "images").resolve() or not p.exists():
        raise SystemExit("cases/images/ 안의 있는 사진만 다룹니다")
    KEEP.mkdir(parents=True, exist_ok=True)
    im = Image.open(p).convert("RGB")
    w, h = im.size
    if sys.argv[1] == "look":
        x1, y1, x2, y2 = box(sys.argv[3])
        k = int(sys.argv[4]) if len(sys.argv) > 4 else 6
        t = im.crop((max(0, x1), max(0, y1), min(w, x2), min(h, y2)))
        t = t.resize((t.width * k, t.height * k), Image.LANCZOS)
        out = KEEP / f"{p.stem}_look_{x1}_{y1}.jpg"
        t.save(out, "JPEG", quality=92)
        print(f"{p.name} ({w}x{h}) 의 {x1},{y1},{x2},{y2} → {out.relative_to(ROOT).as_posix()} ({k}배)")
        return
    boxes = [box(a) for a in sys.argv[3:]]
    before = KEEP / f"{p.stem}_before.jpg"
    if not before.exists():
        shutil.copy(p, before)
    for x1, y1, x2, y2 in boxes:
        x1, y1, x2, y2 = max(0, x1 - PAD), max(0, y1 - PAD), min(w, x2 + PAD), min(h, y2 + PAD)
        reg = im.crop((x1, y1, x2, y2))
        rw, rh = reg.size
        small = reg.resize((max(1, rw // 10), max(1, rh // 10)), Image.BILINEAR)
        im.paste(small.resize((rw, rh), Image.NEAREST).filter(ImageFilter.GaussianBlur(4)), (x1, y1))
    clean = Image.frombytes("RGB", im.size, im.tobytes())      # 숨은 정보 없는 새 그림으로
    clean.save(p, "JPEG", quality=85, optimize=True)
    print(f"가림: {p.name} {len(boxes)}곳 ({w}x{h}) · 가리기 전 사본 {before.relative_to(ROOT).as_posix()} — 다시 열어 글자가 안 읽히는지 확인하세요")


if __name__ == "__main__":
    main()
