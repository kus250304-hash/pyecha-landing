"""
옛 사진 한꺼번에 넣기(2026-12-30 병한님 "3" — "옛 사진이 내 휴대폰에 많은데 … 다 넣어버리면 안 되나?").

왜: 옛 차 사진을 사례로 만들려면 차마다 폴더를 만들고 이름("청주 흥덕구 아반떼 08년 시동됨")을 붙여 올려야 했다.
사진이 수백 장이면 그 손이 가장 크다. 이제 사진을 한 폴더에 통째로 넣으면 PC 가 찍은 시각으로 차마다 나누고,
병한님은 목록 한 장에서 차마다 지역·연식·시동만 적어 복사해 클로드 채팅에 붙이면 된다. 그 뒤는 지금 있는 길 그대로다
(옛사진 차 폴더 → inbox_cases.py → 원본 우선/ → pc_cases.py → 사례). 이 스크립트는 그 앞에 붙는 한 단계일 뿐이다.

폴더 (구글 드라이브 인박스 안)
  옛사진\\한꺼번에\\                    여기에 사진을 통째로(폴더째 넣어도 됨). 영상은 건드리지 않는다
  옛사진\\한꺼번에\\옛사진 목록.html     병한님이 여는 목록(이 스크립트가 다시 씀)
  옛사진\\한꺼번에\\_목록\\              사진 번호·찍은 때·작은 사진(스크립트만 씀). 저장소에 올리지 않는다
  옛사진\\한꺼번에\\_뺀 것\\             "빼기"로 답한 사진을 옮겨 두는 곳(지우지 않는다 — 병한님이 지우셔도 됨)
  옛사진\\한꺼번에\\_쓴 캡처\\           차 폴더가 된 차의 내용 캡처를 옮겨 두는 곳(차 폴더에는 넣지 않는다 — 사례 사진으로 뽑히지 않게)

내용 캡처(2026-12-31 병한님 — "사진 해가지고 내용까지 이렇게 올렸는데 … 내용을 따로 얘기 안 해도 되는 거야?")
  병한님은 차 한 대의 사진을 올릴 때 그 차 이야기가 든 화면 캡처를 같이 올리신다: 탁송기사 문자 대화 화면(맨 위 대화 이름 +
  맨 아래 글 쓰는 칸에 적어 둔 메모)과 차량 조회 화면(차 이름·모델연도). 화면 캡처는 차 사진이 아니므로 사진 번호는 붙이되
  묶음에 넣지 않고, 같이 올린 사진(올린 시각이 BATCH_GAP 초 안에 이어진 한 덩어리)을 "차 한 대"로 묶는다. PC 낮 작업이 캡처를
  읽어 `note` 로 지역·차종·연식·시동(과 상황·걱정·고른쪽·이유)을 적는다. PC 가 사진 모음을 보고 "한 대이고 캡처의 그 차"라고
  확인한 차(--sure)는 `settle` 이 병한님 손 없이 끝낸다(병한님 "휴대폰에서 한 번에 다 해야지"): 새 차는 옛사진 차 폴더로,
  이미 사이트에 있는 차(사진 지문이 같음 — 12/31 첫 차가 그랬다. 사진만 있고 이야기가 없는 옛 사례가 194대)는 이야기만 그 사례의
  고침 통로(data/case_text_fixes.json)에 넣고 사진은 치워 둔다. 빠진 칸은 상태 파일의 "여쭐 것"으로 올라가 클로드가 채팅에서
  여쭙고(`tell`), 확신하지 못한 차만 목록 카드로 남는다. 캡처 자체는 병한님 드라이브·PC 에만 있다.

명령
  python scripts/old_bulk.py run [--push]   PC: ① 받은 답대로 차 폴더 만들기(옛사진 폴더에 기다리는 차가 10대를 넘지 않게)
                                            ② 새 사진에 번호 붙이고 찍은 시각으로 나누기(시간 한도 안에서, 남으면 다음 실행 때)
                                            ③ 목록 다시 쓰기 ④ data/old_bulk_status.json(숫자만). --push 면 그 파일 하나만 커밋·푸시
  python scripts/old_bulk.py car <사진번호> "<차종>"    PC: 미리보기를 보고 차종만 적어 둔다(목록의 차종 칸에 미리 들어감)
  python scripts/old_bulk.py car <사진번호> --not-car   PC: 차 사진이 아닌 묶음 표시(무엇이 찍혔는지는 적지 않는다)
  python scripts/old_bulk.py note <캡처번호> --region … --car … --year … [--start …] [--drive …] [--sit …] [--worry …] [--chose …] [--why …] [--date …]
                                            PC: 내용 캡처에서 읽은 것을 적어 둔다(같이 올린 사진의 카드에 미리 채워짐)
  python scripts/old_bulk.py note <캡처번호> --none | --mixed    PC: 차 이야기가 아닌 캡처 / 같이 올린 사진이 한 대가 아님
  python scripts/old_bulk.py settle [--push] PC: 내용 캡처를 다 읽은 뒤 한 번 — 읽어 둔 차를 병한님 손 없이 끝낸다(새 차는 차 폴더,
                                            이미 사이트에 있는 차는 이야기만 그 사례에). 빠진 칸은 상태 파일의 "여쭐 것"으로
  python scripts/old_bulk.py tell <사진번호> [--region …] [--start …] [--chose …] …   어디서나(클로드 채팅): "여쭐 것"에 병한님이 답하신 것을
                                            답 파일(tells)에 적는다. PC 가 다음 실행 때 합쳐서 끝낸다
  python scripts/old_bulk.py sheet [--push] PC: 목록만 다시 쓰기(--push 면 상태 파일도 다시 올림)
  python scripts/old_bulk.py answer [파일|-]  어디서나: 병한님이 붙여 넣은 "옛사진 답" 줄을 검사해 data/old_bulk_answers.json 에 적음
  python scripts/old_bulk.py show           어디서나: 저장소에 있는 답·상태 요약

병한님이 붙여 넣는 글(목록의 "복사"가 만든다)
  옛사진 답 (목록 a3f9):
  사진 21-27 | 창원 의창구 팔용동 | 아반떼 | 08 | 시동됨
  사진 28-31 | 빼기

지키는 것
- 저장소에 올라가는 것: data/old_bulk_answers.json(사진 번호·지역·차종·연식·시동, 채팅에서 더 알려 주신 것)과
  data/old_bulk_status.json(장수·묶음 수·사진 번호 범위, "여쭐 것" 줄의 차종·연식·적힌 지역·빠진 칸 이름), 그리고 이미 있는
  사례에 넣는 이야기(data/case_text_fixes.json — 사례 글과 같은 검사를 지난 걱정·고른쪽·이유). 사진·작은 사진·캡처·찍은 곳·
  파일 이름은 올리지 않는다.
- 사진은 지우지 않는다. 옮기기만 한다(차 폴더로, 또는 "_뺀 것"으로).
- 사진 번호는 한 번 붙으면 바뀌지 않는다. "_목록" 이 없어져 번호를 새로 붙이게 되면 목록 이름(book)이 바뀌고,
  옛 목록으로 적은 답은 쓰지 않는다(다른 차 사진에 엉뚱한 지역이 붙지 않게).
- 찍은 날짜는 사진 속 촬영 정보(EXIF)가 있을 때만 차 폴더 이름에 적는다. 파일 이름·파일 날짜는 나누는 데만 쓴다
  (저장한 날일 수 있어서 — 사례 날짜는 지어내지 않는다).
- 답을 지어내지 않는다: 지역·연식·시동은 병한님이 적은 것만 쓴다. 차종 미리 적기(car)는 병한님이 고칠 수 있는 밑글이다.
  내용 캡처에서 읽은 것(note)도 병한님이 캡처에 적은 것만 옮긴 밑글이고, 병한님이 목록에서 확인해 복사한 답만 차 폴더가 된다.
- 내용 캡처는 차 폴더로 옮기지 않는다(조회 화면에는 차번호가 있다). 캡처에서 차번호·차대번호·전화·이름·금액은 읽어 옮기지 않는다.
"""
import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inbox_cases as IC  # noqa: E402
from build_cases import load_csv_rows, resolve_region, start_state  # noqa: E402
from build_site import SIDO_SHORT, load_json  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ANSWERS = ROOT / "data" / "old_bulk_answers.json"
STATUS = ROOT / "data" / "old_bulk_status.json"
FIXES = ROOT / "data" / "case_text_fixes.json"      # 이미 만든 사례의 사연 고침 통로(build_cases.py 가 다음 날 아침 적용)
STAGE = ROOT / ".cases_staging" / "old_bulk"       # 차종을 볼 미리보기(저장소에 안 올라감, pc_cases.py clean 이 지움)
TMPL = Path(__file__).resolve().parent / "old_bulk_sheet.tmpl"
WORK = "_목록"
OUT = "_뺀 것"
SHEET = "옛사진 목록.html"
GAP_MIN = 20        # 찍은 시각이 이보다 떨어지면 다른 차로 나눈다(목록에서 합치고 나눌 수 있다)
THUMB = 640         # 작은 사진 긴 변
DAILY = 10          # 옛사진 폴더에 기다리는 차 폴더가 이 수를 넘지 않게 만든다(inbox_cases 가 한 번에 볼 양)
BUDGET = 100        # run 한 번이 새 사진을 읽는 데 쓰는 시간(초). 넘으면 멈추고 다음 실행 때 이어서
LOOK = 30           # 한 번에 차종을 봐 달라고 내놓는 미리보기 수
MAX_PER_ANSWER = 200
BIG_MB = 3000       # 한꺼번에 폴더가 이보다 크면 알린다(구글 드라이브 15GB)
BIG_GROUP = 30      # 한 묶음이 이보다 크면 알린다(차 한 대의 사진이 이만큼일 리 없다 — 찍은 때를 모르는 사진이 뭉친 것)
CAP = 1600          # 내용 캡처 미리보기 긴 변(글자가 읽혀야 한다. _목록\\caps 에만 두고 저장소에 올리지 않는다)
BATCH_GAP = 120     # 올린 시각이 이 초보다 떨어지면 다른 올림 덩어리(차 한 대씩 올리신다)
CAR_MAX_PHOTOS = 20  # 캡처와 같이 올린 사진이 이보다 많으면 차 한 대로 보지 않는다(여러 대를 한 번에 올린 것)
CAR_MAX_CAPS = 4
CAR_SPAN_DAYS = 3   # 찍은 때를 아는 사진끼리 이보다 벌어져 있으면 차 한 대가 아니다(인수한 날·입고한 날 사진은 한 대)
SCREEN_W = (720, 1080, 1440)   # 휴대폰 화면 캡처의 너비
READ = 10           # 한 번에 읽어 달라고 내놓는 "캡처와 같이 올린 차" 수
STORY_WAIT_DAYS = 5  # 이야기가 반쯤 적힌 새 차를 빠진 칸의 답을 기다리며 붙잡아 두는 날 수
USED = "_쓴 캡처"
LIVE = ("open", "dup", "screen", "bad")   # 파일이 한꺼번에 폴더에 그대로 있어야 하는 상태
SCREEN_RE = re.compile(r"screenshot|스크린샷|캡처|capture", re.I)
NAME_DT_RE = re.compile(r"(?<!\d)(20[0-4]\d)[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])[-_ T.]?([01]\d|2[0-3])[-_.:]?([0-5]\d)[-_.:]?([0-5]\d)")
NAME_D_RE = re.compile(r"(?<!\d)(20[0-4]\d)[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])(?!\d)")
EPOCH_RE = re.compile(r"(?<!\d)(1[4-9]\d{11})(?!\d)")
# 답에 섞이면 안 되는 꼴(차번호 · 전화번호 · 금액) — 저장소가 공개라서 받지 않는다
BAD_TEXT_RE = re.compile(r"\d{2,3}\s?[가-힣]\s?\d{4}|01[016789][-\s]?\d{3,4}[-\s]?\d{4}|\d{3,4}-\d{4}|만\s?원|\d+\s?원")
SKIP_WORDS = ("빼기", "뺌", "빼", "skip", "x")
ABOUT = ("옛사진 한꺼번에 넣기의 답(scripts/old_bulk.py answer 가 씀, 손으로 고치지 않음). "
         "사진 번호는 병한님 PC 의 목록 번호이고 사진·날짜·찍은 곳은 여기 없다.")


# ── 폴더·기록 ───────────────────────────────────────────────────────────────────────────────
def bulk_dir(inbox: Path) -> Path:
    return inbox / IC.OLD_DIR / IC.BULK_DIR


def index_path(inbox: Path) -> Path:
    return bulk_dir(inbox) / WORK / "index.json"


def new_index() -> dict:
    return {"book": secrets.token_hex(2), "made": date.today().isoformat(), "next": 1, "photos": {}, "applied": {}}


def load_index(inbox: Path) -> dict:
    idx = load_json(index_path(inbox), default=None)
    if not idx or not isinstance(idx.get("photos"), dict) or not idx.get("book"):
        return new_index()
    idx.setdefault("applied", {})
    idx.setdefault("next", 1 + max((int(i) for i in idx["photos"]), default=0))
    return idx


def save_index(inbox: Path, idx: dict) -> None:
    p = index_path(inbox)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(idx, ensure_ascii=False, indent=0), encoding="utf-8")
    os.replace(tmp, p)


def bulk_files(bulk: Path) -> tuple[list[Path], list[Path]]:
    """한꺼번에 폴더 안의 (사진들, 영상들) — 아래 폴더까지. '_'·'.' 로 시작하는 폴더는 보지 않는다."""
    out, videos = [], []
    for dirpath, dirnames, filenames in os.walk(bulk):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(("_", ".")))
        for n in sorted(filenames):
            e = os.path.splitext(n)[1].lower()
            if e in IC.IMAGE_EXT:
                out.append(Path(dirpath) / n)
            elif e in IC.VIDEO_EXT:
                videos.append(Path(dirpath) / n)
    return out, videos


def tidy_empty(bulk: Path) -> None:
    """한꺼번에 폴더 안에서 사진을 다 옮겨 비게 된 아래 폴더를 치운다('_' 로 시작하는 폴더는 그대로)."""
    for dirpath, dirnames, filenames in os.walk(bulk, topdown=False):
        d = Path(dirpath)
        if d == bulk or any(part.startswith(("_", ".")) for part in d.relative_to(bulk).parts):
            continue
        try:
            d.rmdir()      # 비어 있을 때만 지워진다
        except OSError:
            pass


def free_name(folder: Path, name: str) -> Path:
    """folder 안에서 겹치지 않는 파일 이름."""
    dest, n = folder / name, 2
    stem, ext = os.path.splitext(name)
    while dest.exists():
        dest, n = folder / f"{stem} ({n}){ext}", n + 1
    return dest


def drop_thumbs(inbox: Path, idx: dict) -> None:
    """차 폴더로 갔거나 뺀 사진·없어진 사진의 작은 사진은 더 쓸 일이 없으므로 지운다(가리지 않은 사본을 남겨 두지 않게)."""
    thumbs = bulk_dir(inbox) / WORK / "thumbs"
    for i, r in idx["photos"].items():
        if r["state"] in ("applied", "skipped", "gone") and not r.get("nothumb"):
            (thumbs / f"{int(i):06d}.jpg").unlink(missing_ok=True)
            r["nothumb"] = 1
        if r.get("cap") and r["state"] in ("capused", "capskip", "gone"):
            (bulk_dir(inbox) / WORK / "caps" / f"{int(i):06d}.jpg").unlink(missing_ok=True)
            r.pop("cap", None)


def sweep_loose(inbox: Path) -> int:
    """옛사진 폴더 바로 아래에 그냥 놓인 사진은 어느 길로도 읽히지 않으므로 한꺼번에 폴더로 옮긴다."""
    old, bulk, n = inbox / IC.OLD_DIR, bulk_dir(inbox), 0
    for p in sorted(old.iterdir()) if old.is_dir() else []:
        if p.is_file() and p.suffix.lower() in IC.IMAGE_EXT:
            shutil.move(str(p), str(free_name(bulk, p.name)))
            n += 1
    return n


# ── 찍은 때 ─────────────────────────────────────────────────────────────────────────────────
def _sane(d: datetime) -> bool:
    return datetime(2005, 1, 1) <= d <= datetime.now() + timedelta(days=1)


def exif_time(ex) -> str:
    try:
        sub = ex.get_ifd(0x8769)
    except Exception:  # noqa: BLE001
        sub = {}
    for v in (sub.get(0x9003), sub.get(0x9004), ex.get(0x0132)):
        m = re.match(r"(\d{4})[:\-](\d{2})[:\-](\d{2})[ T](\d{2}):(\d{2}):(\d{2})", str(v or ""))
        if not m:
            continue
        try:
            d = datetime(*(int(x) for x in m.groups()))
        except ValueError:
            continue
        if _sane(d):
            return d.isoformat(timespec="seconds")
    return ""


def exif_gps(ex):
    try:
        g = ex.get_ifd(0x8825)
        if 2 in g and 4 in g:
            lat, lon = IC._dms(g[2]), IC._dms(g[4])
            lat, lon = (-lat if g.get(1) == "S" else lat), (-lon if g.get(3) == "W" else lon)
            if 32.5 < lat < 39.5 and 124 < lon < 132:   # 우리나라 밖(0,0 같은 빈 값)은 버린다
                return [round(lat, 5), round(lon, 5)]
    except Exception:  # noqa: BLE001
        pass
    return None


def name_time(name: str) -> tuple[str, str]:
    """파일 이름에 적힌 때 → (ISO, "name" 시각까지 | "day" 날짜만). 없으면 ("", "")."""
    stem = os.path.splitext(name)[0]
    if m := NAME_DT_RE.search(stem):
        try:
            d = datetime(*(int(x) for x in m.groups()))
            if _sane(d):
                return d.isoformat(timespec="seconds"), "name"
        except ValueError:
            pass
    if m := EPOCH_RE.search(stem):
        try:
            d = datetime.fromtimestamp(int(m.group(1)) / 1000)
            if _sane(d):
                return d.isoformat(timespec="seconds"), "name"
        except (ValueError, OSError, OverflowError):
            pass
    if m := NAME_D_RE.search(stem):
        try:
            d = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 12)
            if _sane(d):
                return d.isoformat(timespec="seconds"), "day"
        except ValueError:
            pass
    return "", ""


def read_photo(p: Path, thumb: Path) -> dict:
    """사진 한 장: 촬영 정보(찍은 때·찍은 곳)를 읽고, 그 정보가 없는 작은 사진을 새 파일로 만든다."""
    from PIL import Image, ImageOps
    with Image.open(p) as im:
        ex = im.getexif()
        taken, gps = exif_time(ex), exif_gps(ex)
        cam = bool(ex.get(0x010F) or ex.get(0x0110))     # 찍은 기계 이름(카메라 사진에만 있다)
        w, h = im.size
        im.draft("RGB", (THUMB * 2, THUMB * 2))
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((THUMB, THUMB))
        Image.frombytes("RGB", im.size, im.tobytes()).save(thumb, "JPEG", quality=72)
    # 이름이 Screenshot 이 아니어도 화면 캡처로 보는 것: 촬영 정보가 없고, 휴대폰 화면 너비 그대로이며, 세로로 길다
    # (문자로 받은 사진은 줄어서 오므로 이 너비가 아니다. 12/31 병한님 캡처 1080×2133, 차 사진 1280×960·933×699)
    screen = not taken and not cam and w in SCREEN_W and h >= 1.9 * w
    return {"taken": taken, "gps": gps, "screen": screen}


def read_cap(p: Path, out: Path) -> None:
    """화면 캡처 한 장의 읽을 수 있는 미리보기(긴 변 CAP). 병한님 드라이브의 _목록\\caps 에만 둔다."""
    from PIL import Image, ImageOps
    with Image.open(p) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((CAP, CAP))
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.frombytes("RGB", im.size, im.tobytes()).save(out, "JPEG", quality=85)


def same_hash(a: int, b: int) -> bool:
    import case_merge
    return (a ^ b).bit_count() <= case_merge.PHOTO_SAME


# ── 새 사진 읽기 ─────────────────────────────────────────────────────────────────────────────
def ingest(inbox: Path, idx: dict, budget: float) -> dict:
    """한꺼번에 폴더의 새 사진에 번호를 붙인다(작은 사진·찍은 때·같은 사진 지문). 시간 한도를 넘으면 남겨 둔다."""
    import case_merge
    bulk = bulk_dir(inbox)
    thumbs = bulk / WORK / "thumbs"
    thumbs.mkdir(parents=True, exist_ok=True)
    files, videos = bulk_files(bulk)
    present, size = {}, 0
    for p in files:
        try:
            present[(p.relative_to(bulk).as_posix(), p.stat().st_size)] = p
        except OSError:
            continue
    for p in videos:
        try:
            size += p.stat().st_size
        except OSError:
            pass
    photos = idx["photos"]
    for r in photos.values():      # 병한님이 지웠거나 옮긴 파일 / 다시 나타난 파일
        key = (r["rel"], r["size"])
        if r["state"] in LIVE and key not in present:
            r["was"], r["state"] = r["state"], "gone"
    known = {(r["rel"], r["size"]) for r in photos.values() if r["state"] in LIVE}
    caps = bulk / WORK / "caps"
    for i, r in photos.items():    # 미리보기가 아직 없는 화면 캡처(예전 기록 · 지난번에 못 연 것)
        if r["state"] == "screen" and not r.get("cap") and (r["rel"], r["size"]) in present:
            try:
                read_cap(present[(r["rel"], r["size"])], caps / f"{int(i):06d}.jpg")
                r["cap"] = 1
            except Exception:  # noqa: BLE001
                pass
    hashes = [(int(r["h"], 16), i) for i, r in photos.items() if r.get("h") and r["state"] in ("open", "applied", "skipped")]
    start, new, left = time.monotonic(), 0, 0
    tmp = thumbs / "_new.jpg"
    for key, p in present.items():
        size += key[1]
        if key in known:
            continue
        if new and time.monotonic() - start > budget:    # 한 번에 적어도 한 장은 읽는다(느린 날에도 조금씩은 나아가게)
            left += 1
            continue
        rec = {"rel": key[0], "size": key[1], "mt": int(p.stat().st_mtime), "t": "", "src": "", "h": "", "gps": None,
               "state": "open", "guess": "", "site": ""}
        tmp.unlink(missing_ok=True)
        got = None
        if SCREEN_RE.search(p.name) or p.suffix.lower() == ".png":
            rec["state"] = "screen"     # 화면 캡처(조회·대화 화면): 차 사진으로 쓰지 않는다. 내용 캡처로만 읽는다(cap_units)
        else:
            try:
                got = read_photo(p, tmp)
            except Exception:  # noqa: BLE001
                rec["state"] = "bad"    # 못 여는 파일(HEIC 등)
                tmp.unlink(missing_ok=True)
            else:
                if got["screen"]:
                    rec["state"] = "screen"
                    tmp.unlink(missing_ok=True)
                    got = None
            if got:
                rec["gps"] = got["gps"]
                if got["taken"]:
                    rec["t"], rec["src"] = got["taken"], "exif"
                else:
                    rec["t"], rec["src"] = name_time(p.name)
                    if not rec["t"]:
                        rec["t"], rec["src"] = datetime.fromtimestamp(rec["mt"]).isoformat(timespec="seconds"), "file"
                h = case_merge.photo_hash(tmp)
                case_merge._HASHES.pop(str(tmp), None)   # 같은 임시 이름을 다시 쓰므로 기억해 둔 지문은 지운다
                rec["h"] = f"{h:064x}" if h is not None else ""
        # 폴더 안에서 자리만 옮긴 사진은 옛 번호를 그대로 쓴다(이미 적은 답이 엉뚱한 사진에 붙지 않게)
        back = next((j for j, r in photos.items() if rec["h"] and r["state"] == "gone" and r.get("was") == "open"
                     and r["size"] == rec["size"] and r.get("h") == rec["h"]), None)
        if back is not None:     # (지웠다가 같은 자리에 다시 넣은 사진도 이 길로 옛 번호를 잇는다)
            photos[back].pop("was", None)
            photos[back].pop("nothumb", None)
            photos[back].update(rel=rec["rel"], mt=rec["mt"], state="open")
            os.replace(tmp, thumbs / f"{int(back):06d}.jpg")
            known.add(key)
            continue
        i = str(idx["next"])
        idx["next"] += 1
        if rec["state"] == "open":
            if rec["h"]:
                h = int(rec["h"], 16)
                dup = next((j for hj, j in hashes if same_hash(h, hj)), None)
                if dup is not None:
                    rec["state"], rec["dupof"] = "dup", dup      # 같은 사진을 두 번 넣은 것 — 목록에 보이지 않는다
                    tmp.unlink(missing_ok=True)
                else:
                    hashes.append((h, i))
            if tmp.exists():
                os.replace(tmp, thumbs / f"{int(i):06d}.jpg")
        elif rec["state"] == "screen":
            try:
                read_cap(p, caps / f"{int(i):06d}.jpg")
                rec["cap"] = 1
            except Exception:  # noqa: BLE001
                pass                     # 못 여는 캡처는 번호만 붙는다(다음 실행 때 한 번 더 해 본다)
        photos[i] = rec
        known.add(key)
        new += 1
        if new % 40 == 0:
            save_index(inbox, idx)
    tmp.unlink(missing_ok=True)
    return {"new": new, "left": left, "videos": len(videos), "mb": round(size / 1_000_000)}


def mark_site(idx: dict) -> None:
    """목록의 사진 가운데 이미 사이트 사례에 붙어 있는 사진(같은 사진 지문)에 그 사례 이름을 적는다."""
    import case_merge
    site = []
    for c in load_json(ROOT / "cases" / "index.json", default=[]) or []:
        for n in c.get("photos") or []:
            h = case_merge.photo_hash(case_merge.IMAGES_DIR / n)
            if h is not None:
                site.append((h, c))
    for r in idx["photos"].values():
        if r["state"] != "open" or not r.get("h"):
            continue
        h = int(r["h"], 16)
        hit = next((c for hs, c in site if same_hash(h, hs)), None)
        r["site"] = IC.case_label(hit) if hit else ""
        r["slug"] = hit["slug"] if hit else ""


# ── 사진 번호 글자("21-27,31") ───────────────────────────────────────────────────────────────
def spec_of(ids) -> str:
    ids = sorted({int(i) for i in ids})
    if not ids:
        return ""
    parts, a, b = [], ids[0], ids[0]
    for i in ids[1:] + [None]:
        if i is not None and i == b + 1:
            b = i
            continue
        parts.append(str(a) if a == b else f"{a}-{b}")
        a = b = i
    return ",".join(parts)


def ids_of(spec: str) -> list[int]:
    out = []
    for part in re.split(r"[,\s]+", spec.strip()):
        if not part:
            continue
        m = re.fullmatch(r"(\d{1,6})(?:\s*[-~]\s*(\d{1,6}))?", part)
        if not m:
            raise ValueError(f"사진 번호 '{part}' 을 읽지 못함")
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        if b < a or b - a >= MAX_PER_ANSWER:
            raise ValueError(f"사진 번호 '{part}' 이 이상함")
        out.extend(range(a, b + 1))
    if not out:
        raise ValueError("사진 번호가 없음")
    if len(set(out)) > MAX_PER_ANSWER:
        raise ValueError(f"한 줄에 사진이 {MAX_PER_ANSWER}장을 넘음")
    return sorted(set(out))


# ── 답 읽기·검사 ─────────────────────────────────────────────────────────────────────────────
def load_answers() -> dict:
    d = load_json(ANSWERS, default=None) or {}
    d.setdefault("about", ABOUT)
    d.setdefault("answers", [])
    d.setdefault("tells", [])      # 병한님이 채팅에서 더 알려 준 것(tell) — 캡처로 올린 차에 빠진 칸을 채운다
    return d


def save_answers(d: dict) -> None:
    ANSWERS.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def norm_region(text: str, rows: list[dict], names: set[str]) -> tuple[str, str]:
    """병한님이 적은 지역 → ("시도 시군구 동" 정식 이름, 문제). 차 폴더 이름을 읽는 것과 같은 방법으로 읽는다."""
    text = " ".join(re.sub(r"[,/|()]", " ", text).split())
    if not text:
        return "", "지역이 비어 있음"
    if BAD_TEXT_RE.search(text):
        return "", "지역 칸에 번호·금액 꼴이 있음"
    region, _ = resolve_region(text, rows)       # "서울 종로구 종로1가"처럼 숫자가 든 동은 정식 이름 그대로일 때만 읽힌다
    if not region:
        p = IC.parse_folder_name(text, rows, names)
        rest = "" if p["car"] == "도" else p["car"]   # 영종도 · 강화도
        if rest or p["year"] or p["date"] or p["start"] or p["drive"]:
            return "", f"지역 칸의 '{rest or text}' 을 지역 이름으로 읽지 못함"
        region = IC.folder_region(p, rows)
        if not region:
            _, why = resolve_region(" ".join(p["places"]), rows)
            return "", why or f"'{text}' 만으로는 시·군·구를 모름"
    if hold := IC.new_car_hold(region, "2000", rows):
        gus = re.search(r"구\(([^)]*) 중 하나\)", hold)
        return "", f"'{text}' 만으로는 구를 모름" + (f"({gus.group(1)} 중 하나)" if gus else "") + " — 구나 동을 같이 적어 주세요"
    return " ".join(x for x in (region["sido"], region["sigungu"], region["dong"]) if x), ""


def norm_year(v: str) -> tuple[str, str]:
    d = re.sub(r"\D", "", v)
    if len(d) == 2:
        y = 2000 + int(d) if int(d) <= date.today().year % 100 else 1900 + int(d)
    elif len(d) == 4:
        y = int(d)
    else:
        return "", f"연식 '{v}' 을 읽지 못함(예: 08 또는 2008)"
    if not 1980 <= y <= date.today().year:
        return "", f"연식 {y} 이 이상함"
    return str(y), ""


def norm_start(v: str) -> tuple[str, str]:
    s = {"걸림": "시동됨", "안 걸림": "시동안됨"}.get(start_state(v), "")
    return s, "" if s else f"시동 '{v}' 을 읽지 못함(시동됨 또는 시동안됨)"


def norm_car(v: str) -> tuple[str, str]:
    import case_merge
    car = " ".join(re.sub(r'[\\/:*?"<>|,]+', " ", v).split())
    if not car:
        return "", "차종이 비어 있음"
    if len(car) > 30:
        return "", "차종이 너무 김(이름만 적어 주세요)"
    if BAD_TEXT_RE.search(car):
        return "", "차종 칸에 번호·금액 꼴이 있음"
    # "현대 아반떼" → "아반떼"(사례의 차종 적는 법과 같게). "삼성 SM5" 의 "삼성"은 폴더 이름에서 '삼성동'으로 읽히므로 같이 뗀다
    bare = " ".join(re.sub(r"(?<![가-힣])삼성(?![가-힣])", " ", case_merge.BRANDS.sub(" ", car)).split())
    return bare or car, ""


def _tight(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def car_folder_name(region_text: str, car: str, year: str, start: str, day: str,
                    rows: list[dict], names: set[str]) -> tuple[str, str]:
    """옛사진 차 폴더 이름("20230417 경상남도 창원시 의창구 팔용동 08년 아반떼 시동됨")과 문제.
    만든 이름을 inbox_cases 가 읽는 그 방법으로 다시 읽어 지역·연식·차종·시동·날짜가 그대로 나올 때만 쓴다.
    숫자가 든 동 이름처럼 폴더 이름으로 못 옮기는 동은 구까지만 적는다."""
    def region_of(text: str):
        r, _ = resolve_region(text, rows)
        return r or IC.whole_city(text, rows)

    want = region_of(region_text)
    if not want:
        return "", "지역을 다시 읽지 못함"
    tries = [region_text]
    if want.get("dong"):
        tries.append(" ".join(x for x in (want["sido"], want["sigungu"]) if x))
    for where in tries:
        name = " ".join(x for x in (day.replace("-", ""), where, f"{year[2:]}년", car, start) if x)
        p = IC.parse_folder_name(name, rows, names)
        got, aim = IC.folder_region(p, rows), region_of(where)
        if (got and aim and all(got.get(k) == aim.get(k) for k in ("sido", "sigungu", "dong"))
                and p["year"] == year and p["start"] == start and p["date"] == day and _tight(p["car"]) == _tight(car)
                and not IC.new_car_hold(got, year, rows) and IC.safe_label(name) == name):
            return name, ""
    return "", "차종 칸의 글자를 폴더 이름으로 옮길 수 없음(차종은 이름만 적어 주세요)"


def parse_block(text: str, rows: list[dict], names: set[str], status: dict) -> tuple[list[dict], list[tuple[str, str]], str]:
    """붙여 넣은 글 → (받은 답들, [(줄, 문제)], 목록 이름)."""
    m = re.search(r"목록\s*([0-9a-f]{4})\b", text)
    book = m.group(1) if m else (status.get("book") or "")
    cur = status.get("book") or ""
    lines = [ln.strip() for ln in text.splitlines() if "|" in ln]
    if not lines:
        return [], [("", "답 줄이 없음('사진 21-27 | 지역 | 차종 | 연식 | 시동' 꼴)")], book
    if not book:
        return [], [(lines[0], "목록 이름이 없음 — 목록의 '복사'로 만든 글을 맨 위 줄까지 붙여 넣어 주세요")], book
    if cur and book != cur:
        return [], [(lines[0], f"예전 목록({book})의 답 — 목록을 새로 열어(F5) 다시 복사해 주세요")], book
    try:
        open_ids = set(ids_of(status["open_ids"])) if cur and status.get("open_ids") else None
    except ValueError:
        open_ids = None
    got, bad, used = [], [], set()
    for ln in lines:
        m = re.match(r"(?:사진\s*)?([0-9][0-9,\-~\s]*?)\s*\|(.*)$", ln)
        if not m:
            bad.append((ln, "줄 맨 앞에서 사진 번호를 읽지 못함"))
            continue
        try:
            ids = ids_of(m.group(1))
        except ValueError as e:
            bad.append((ln, str(e)))
            continue
        parts = [x.strip() for x in m.group(2).split("|")]
        entry = {"book": book, "photos": spec_of(ids), "at": date.today().isoformat()}
        if parts[0].lower() in SKIP_WORDS:
            entry["skip"] = True
        else:
            if len(parts) < 4:
                bad.append((ln, "칸이 모자람(지역 | 차종 | 연식 | 시동)"))
                continue
            region, e1 = norm_region(parts[0], rows, names)
            car, e2 = norm_car(parts[1])
            year, e3 = norm_year(parts[2])
            start, e4 = norm_start(parts[3])
            err = e1 or e2 or e3 or e4
            if not err:
                _, err = car_folder_name(region, car, year, start, "", rows, names)
            if err:
                bad.append((ln, err))
                continue
            entry.update(region=region, car=car, year=year, start=start)
        if used & set(ids):
            bad.append((ln, "앞 줄과 사진 번호가 겹침"))
            continue
        if open_ids is not None and not set(ids) <= open_ids:
            gone = spec_of(set(ids) - open_ids)
            bad.append((ln, f"목록에 없는 사진 번호({gone}) — 이미 넣었거나 뺀 사진일 수 있음"))
            continue
        used |= set(ids)
        got.append(entry)
    return got, bad, book


def answer_sig(a: dict) -> str:
    return "|".join(str(a.get(k, "")) for k in ("photos", "region", "car", "year", "start", "skip"))


def answered_now(idx: dict, answers: list[dict]) -> tuple[list[dict], list[dict]]:
    """이 목록(book)의 답 가운데 아직 할 일이 남은 것과, 쓸 수 없는 것[{photos, why}]."""
    todo, bad = [], []
    photos = idx["photos"]
    cannot = idx.get("cannot") or {}
    for a in answers:
        key = a.get("photos", "")
        if a.get("book") != idx["book"]:
            bad.append({"photos": key, "why": "예전 목록의 답 — 목록에서 다시 적어 주세요"})
            continue
        if answer_sig(a) in cannot:      # 차 폴더로 만들지 못한 답(같은 사진을 고쳐 적은 새 답은 지문이 달라 다시 해 본다)
            bad.append({"photos": key, "why": cannot[answer_sig(a)]})
            continue
        try:
            recs = [photos.get(str(i)) for i in ids_of(key)]
        except ValueError as e:
            bad.append({"photos": key, "why": str(e)})
            continue
        if any(r is None for r in recs):
            bad.append({"photos": key, "why": "목록에 없는 사진 번호"})
            continue
        states = {r["state"] for r in recs}
        if states <= {"applied", "skipped", "gone", "dup"} and states & {"applied", "skipped"}:
            continue                       # 이미 끝낸 답
        if states & {"applied", "skipped"}:
            bad.append({"photos": key, "why": "사진 일부를 이미 다른 답으로 넣음 — 남은 사진만 다시 적어 주세요"})
            continue
        if "open" not in states:
            bad.append({"photos": key, "why": "사진이 한꺼번에 폴더에 없음(지웠거나 옮김)"})
            continue
        todo.append(a)
    return todo, bad


# ── 내용 캡처(같이 올린 화면 캡처) ──────────────────────────────────────────────────────────
NOTE_KEYS = ("region", "region_raw", "region_err", "car", "year", "start", "drive", "sit", "worry", "chose", "why", "date", "sure")


PHOTO_STATES = ("open", "applied", "skipped")
CAP_STATES = ("screen", "capused", "capskip")


def upload_batches(idx: dict) -> list[list[int]]:
    """사진·캡처를 올린 시각 순으로, BATCH_GAP 초 안에 이어진 것끼리 한 덩어리. 이미 차 폴더로 갔거나 뺀 것도 넣어서 센다 —
    여러 대를 한 번에 올린 덩어리에서 몇 대가 먼저 빠져나간 뒤 남은 사진이 '차 한 대'처럼 보이지 않게."""
    live = sorted((r["mt"], int(i)) for i, r in idx["photos"].items() if r["state"] in PHOTO_STATES + CAP_STATES)
    out, last = [], None
    for mt, i in live:
        if last is None or mt - last > BATCH_GAP:
            out.append([])
        out[-1].append(i)
        last = mt
    return out


def cap_units(idx: dict) -> list[dict]:
    """캡처와 같이 올린 차들: [{"key", "caps": [캡처 번호], "photos": [사진 번호], "note": 읽어 둔 것 | None}].
    ① note 로 읽어 둔 차(그때의 사진·캡처 번호를 그대로) ② 아직 안 읽은 올림 덩어리 가운데 캡처 1~4장 + 사진 1~40장인 것.
    사진이 한꺼번에 폴더에 남아 있는 차만."""
    photos = idx["photos"]

    def st(i: int) -> str:
        return (photos.get(str(i)) or {}).get("state", "")

    units, used = [], set()
    for key, n in sorted((idx.get("notes") or {}).items(), key=lambda kv: int(kv[0])):
        ph = [i for i in n.get("photos", []) if st(i) == "open"]
        if ph:
            units.append({"key": key, "caps": [i for i in n.get("caps", []) if st(i) == "screen"], "photos": ph, "note": n})
            used |= set(n.get("photos", [])) | set(n.get("caps", []))
    for b in upload_batches(idx):
        all_caps = [i for i in b if st(i) in CAP_STATES]
        all_ph = [i for i in b if st(i) in PHOTO_STATES]
        if not (1 <= len(all_caps) <= CAR_MAX_CAPS and 1 <= len(all_ph) <= CAR_MAX_PHOTOS):
            continue
        days = sorted(photos[str(i)]["t"][:10] for i in all_ph if photos[str(i)].get("src") in ("exif", "name", "day"))
        if days and (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days > CAR_SPAN_DAYS:
            continue      # 여러 날에 걸쳐 찍은 사진이 한 덩어리로 올라옴 = 여러 대(캡처는 목록 맨 위에 따로 보인다)
        caps = [i for i in all_caps if st(i) == "screen" and i not in used
                and photos[str(i)].get("cap") and not photos[str(i)].get("cap_no")]
        ph = [i for i in all_ph if st(i) == "open" and i not in used]
        if caps and ph:
            units.append({"key": str(min(caps)), "caps": caps, "photos": ph, "note": None})
    return units


def unit_for(idx: dict, ids: set[int]) -> dict | None:
    """이 사진들(답 한 줄)과 같은 차로 볼 '캡처와 같이 올린 차'. 하나만 겹치고, 서로 절반 넘게 겹칠 때만."""
    hits = [u for u in cap_units(idx) if set(u["photos"]) & ids]
    if len(hits) != 1:
        return None
    both = set(hits[0]["photos"]) & ids
    return hits[0] if len(both) * 2 >= len(hits[0]["photos"]) and len(both) * 2 >= len(ids) else None


def unit_memo(unit: dict | None, has_shot_day: bool) -> str:
    """차 폴더에 넣을 메모.txt 글(inbox_cases.FOLDER_MEMO_KEYS 칸만). 읽어 둔 것이 없으면 "".
    사연(걱정·고른쪽·이유)은 세 칸이 다 있을 때만 적는다 — 걱정만 든 얇은 사례는 걱정 글도 사진 글도 되지 못한다."""
    n = (unit or {}).get("note") or {}
    lines = {}
    if n.get("date") and not has_shot_day:
        lines["날짜"] = n["date"]
    if n.get("drive"):
        lines["운행"] = n["drive"]
    if n.get("sit"):
        lines["상황"] = n["sit"]
    if n.get("worry") and n.get("chose") and n.get("why"):
        lines.update({"걱정": n["worry"], "고른쪽": n["chose"], "이유": n["why"]})
    return "".join(f"{k}: {v}\n" for k, v in lines.items())


def put_caps_away(inbox: Path, idx: dict, caps: list[int], folder: str, state: str) -> None:
    """차 폴더가 된(또는 뺀) 차의 내용 캡처를 한꺼번에 폴더의 '_쓴 캡처'(또는 '_뺀 것')로 옮긴다. 차 폴더에는 넣지 않는다."""
    bulk = bulk_dir(inbox)
    for i in caps:
        r = idx["photos"].get(str(i))
        if not r or r["state"] != "screen":
            continue
        src = bulk / r["rel"]
        if src.is_file():
            (bulk / folder).mkdir(exist_ok=True)
            shutil.move(str(src), str(free_name(bulk / folder, src.name)))
        r["state"] = state


def note_fields(args, rows: list[dict], names: set[str], old: dict) -> tuple[dict, str]:
    """note 명령의 칸 → (적을 것, 문제). 준 칸만 바꾸고 안 준 칸은 예전 것을 둔다."""
    from build_cases import banned_text, drive_state
    import case_story
    n = {k: old[k] for k in NOTE_KEYS if old.get(k)}
    if getattr(args, "sure", False):
        n["sure"] = 1      # PC 가 사진 모음을 보고 "한 대이고 캡처의 그 차"라고 확인함 — 이것이 있어야 병한님 손 없이 끝낸다(settle)
    if args.region is not None:
        for k in ("region", "region_raw", "region_err"):
            n.pop(k, None)
        raw = " ".join(args.region.split())
        if BAD_TEXT_RE.search(raw):
            return {}, "지역 칸에 번호·금액 꼴이 있음"
        if raw:
            region, err = norm_region(raw, rows, names)
            if region:
                n["region"] = region
            else:      # 구가 빠졌거나 못 읽는 지역: 적힌 글자 그대로 밑글로 두고 병한님이 고치시게 한다(짐작해 채우지 않는다)
                n["region_raw"], n["region_err"] = raw[:40], err
    if args.car is not None:
        n["car"], err = norm_car(args.car)
        if err:
            return {}, err
    if args.year is not None:
        n["year"], err = norm_year(args.year)
        if err:
            return {}, err
    if args.start is not None:
        n["start"], err = norm_start(args.start)
        if err:
            return {}, err
    if args.drive is not None:
        d = drive_state(args.drive)
        if d not in ("운행 가능", "운행 어려움"):
            return {}, f"운행 '{args.drive}' 을 읽지 못함(가능 또는 불가)"
        n["drive"] = "운행 가능" if d == "운행 가능" else "운행 불가"
    for key, val, cap in (("sit", args.sit, 160), ("worry", args.worry, 120), ("why", args.why, 120)):
        if val is None:
            continue
        text = " ".join(val.split())
        if len(text) > cap:
            return {}, f"{key} 칸이 너무 김({len(text)}자, {cap}자까지)"
        if text and (why := banned_text(text) or (BAD_TEXT_RE.search(text) and "번호·금액 꼴이 있음")):
            return {}, f"{key} 칸: {why}"
        n[key] = text
    if args.chose is not None:
        n["chose"] = args.chose.replace(" ", "")
        if n["chose"] and n["chose"] not in ("폐차", "수출"):
            return {}, f"고른쪽 '{args.chose}' 은 폐차 또는 수출(어느 쪽으로 갔는지 캡처에 적혀 있을 때만)"
    if args.date is not None:
        n["date"] = args.date.strip()
        if n["date"]:
            try:
                d = date.fromisoformat(n["date"])
            except ValueError:
                return {}, f"날짜 '{args.date}' 를 읽지 못함(YYYY-MM-DD)"
            if not date(2005, 1, 1) <= d <= date.today():
                return {}, f"날짜 {n['date']} 가 이상함"
    if n.get("worry") or n.get("chose") or n.get("why"):       # 사례 글 검사와 같은 검사(나중에 사례를 만들 때 걸리지 않게)
        story, why, _ = case_story.build_story({"걱정": n.get("worry", ""), "고른쪽": n.get("chose", ""), "이유": n.get("why", "")}, banned_text)
        if story is None:
            return {}, why
    if n.get("region") and n.get("car") and n.get("year"):      # 차 폴더 이름으로 옮길 수 있는 글자인지 미리 본다
        _, err = car_folder_name(n["region"], n["car"], n["year"], n.get("start") or "시동됨", "", rows, names)
        if err:
            return {}, err
    return {k: v for k, v in n.items() if v}, ""


# ── 답대로 차 폴더 만들기 ────────────────────────────────────────────────────────────────────
def shot_day_of(recs: list[dict]) -> str:
    """묶음의 촬영 날짜(사진 속 촬영 정보가 있는 사진만, 가장 많은 날). 없으면 ""."""
    days = [r["t"][:10] for r in recs if r.get("src") == "exif" and r.get("t")]
    return max(set(days), key=days.count) if days else ""


def set_aside(inbox: Path, idx: dict, live: list[dict], unit: dict | None) -> None:
    """쓰지 않을 사진(과 그 차의 캡처)을 '_뺀 것'으로 옮긴다. 지우지 않는다."""
    bulk = bulk_dir(inbox)
    dest = bulk / OUT
    dest.mkdir(exist_ok=True)
    for r in live:
        shutil.move(str(bulk / r["rel"]), str(free_name(dest, Path(r["rel"]).name)))
        r["state"] = "skipped"
    if unit:
        put_caps_away(inbox, idx, unit["caps"], OUT, "capskip")
    save_index(inbox, idx)


def into_folder(inbox: Path, idx: dict, spec: str, live: list[dict], unit: dict | None, car: dict,
                rows: list[dict], names: set[str], auto: bool = False) -> tuple[str, str]:
    """사진들을 옛사진 차 폴더로 옮긴다 → (폴더 이름, 문제). car = {"region", "car", "year", "start"}.
    캡처에서 읽어 둔 것(unit 의 note)이 있으면 메모.txt 를 같이 넣고, 캡처는 '_쓴 캡처'로 치운다."""
    bulk, old = bulk_dir(inbox), inbox / IC.OLD_DIR
    name, why = car_folder_name(car["region"], car["car"], car["year"], car["start"], shot_day_of(live), rows, names)
    if not name:      # 날짜를 붙였을 때만 안 읽히는 드문 경우: 날짜 없이(사례 날짜는 "미상"이 됨)
        name, why = car_folder_name(car["region"], car["car"], car["year"], car["start"], "", rows, names)
    if not name:
        return "", why
    dest, n = old / name, 2
    while dest.exists():       # 같은 이름의 차 폴더가 이미 있으면 "(2)" — inbox_cases 는 이름 끝 "(2)" 를 떼고 읽는다
        dest, n = old / f"{name}({n})", n + 1
    idx["moving"] = {"photos": spec, "folder": dest.name, "caps": unit["caps"] if unit else []}
    save_index(inbox, idx)
    dest.mkdir(parents=True)
    memo = unit_memo(unit, bool(shot_day_of(live)))
    if memo:      # 캡처에서 읽어 둔 운행·상황·사연·(사진에 찍힌) 날짜 — inbox_cases 가 차 폴더의 메모.txt 로 읽는다
        (dest / IC.FOLDER_MEMO).write_text(memo, encoding="utf-8")
    for r in live:
        shutil.move(str(bulk / r["rel"]), str(free_name(dest, Path(r["rel"]).name)))
        r["state"] = "applied"
    if unit:
        put_caps_away(inbox, idx, unit["caps"], USED, "capused")
    idx["applied"][spec] = {"at": date.today().isoformat(), **({"auto": 1} if auto else {})}
    idx.pop("moving", None)
    save_index(inbox, idx)
    return name, ""


def apply_answers(inbox: Path, idx: dict, rows: list[dict], names: set[str], limit: int) -> dict:
    bulk, old = bulk_dir(inbox), inbox / IC.OLD_DIR
    if mv := idx.get("moving"):    # 지난 실행이 사진을 옮기다 끊겼으면 그 차 폴더로 마저 옮긴다(같은 차가 두 폴더로 갈리지 않게)
        dest = old / mv["folder"]
        for i in ids_of(mv["photos"]):
            r = idx["photos"].get(str(i))
            if not r or r["state"] != "open":
                continue
            src = bulk / r["rel"]
            if src.is_file():
                dest.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(free_name(dest, src.name)))
            r["state"] = "applied"
        put_caps_away(inbox, idx, mv.get("caps") or [], USED, "capused")
        idx["applied"][mv["photos"]] = {"at": date.today().isoformat()}
        idx.pop("moving", None)
        save_index(inbox, idx)
    todo, bad = answered_now(idx, load_answers()["answers"])
    pending = sum(1 for f in IC.old_car_folders(inbox) if IC.folder_files(f))
    room = max(0, limit - pending)
    made, skipped, waiting = [], 0, 0
    for a in todo:
        pairs = [(i, idx["photos"][str(i)]) for i in ids_of(a["photos"])]
        live = [r for _, r in pairs if r["state"] == "open" and (bulk / r["rel"]).is_file()]
        if not live:
            bad.append({"photos": a["photos"], "why": "사진이 한꺼번에 폴더에 없음(지웠거나 옮김)"})
            continue
        unit = unit_for(idx, {i for i, r in pairs if r["state"] == "open"})     # 이 차와 같이 올린 내용 캡처(있으면)
        if a.get("skip"):
            set_aside(inbox, idx, live, unit)
            skipped += 1
            continue
        if room <= 0:
            waiting += 1
            continue
        note = (unit or {}).get("note")
        name, why = into_folder(inbox, idx, a["photos"], live, unit, a, rows, names)
        if not name:
            idx.setdefault("cannot", {})[answer_sig(a)] = why
            save_index(inbox, idx)
            bad.append({"photos": a["photos"], "why": why})
            continue
        if note and note.get("region"):      # 읽어 둔 밑글을 병한님이 그대로 두셨나(읽기가 믿을 만한지 보는 숫자)
            same = all(a.get(k) == note.get(k) for k in ("region", "car", "year", "start"))
            tally = idx.setdefault("note_tally", {"same": 0, "changed": 0})
            tally["same" if same else "changed"] += 1
            save_index(inbox, idx)
        made.append(name)
        room -= 1
    if made or skipped:
        tidy_empty(bulk)
    return {"made": made, "skipped": skipped, "waiting": waiting, "problems": bad, "pending": pending}


# ── 읽어 둔 차를 병한님 손 없이 끝내기(2026-12-31 병한님 "휴대폰에서 한 번에 다 해야지 … 대화 내용은 PC 가 보고") ─────────
def unit_slug(idx: dict, unit: dict) -> str:
    """이 차의 사진이 이미 붙어 있는 사이트 사례(같은 사진 지문). 없으면 "", 서로 다른 사례 둘 이상과 겹치면 "?"."""
    slugs = {idx["photos"][str(i)].get("slug") for i in unit["photos"]} - {"", None}
    return "" if not slugs else slugs.pop() if len(slugs) == 1 else "?"


def told_cases() -> set[str]:
    """이야기(걱정)가 이미 있는 사이트 사례 — 지은 사례와, 고침 통로에 들어가 다음 아침에 붙을 사례."""
    out = {c["slug"] for c in load_json(ROOT / "cases" / "index.json", default=[]) or [] if (c.get("story") or {}).get("걱정")}
    return out | {f.get("slug") for f in load_json(FIXES, default=[]) or [] if (f.get("memo") or {}).get("걱정")}


def nothing_to_add(idx: dict, unit: dict, told: set[str]) -> bool:
    """이 차의 사진이 모두 한 사이트 사례에 이미 붙어 있고 그 사례에 이야기도 있다 — 캡처를 읽을 것도 여쭐 것도 없다."""
    slug = unit_slug(idx, unit)
    return bool(slug) and slug != "?" and slug in told and all(idx["photos"][str(i)].get("slug") == slug for i in unit["photos"])


def tidy_told(inbox: Path, idx: dict) -> int:
    """방금 번호를 붙인 차 가운데 더할 것이 없는 차(nothing_to_add)는 바로 치워 둔다 — PC 가 그 캡처를 읽느라 시간을 쓰지 않게."""
    told, bulk, n = told_cases(), bulk_dir(inbox), 0
    for u in cap_units(idx):
        if not nothing_to_add(idx, u, told):
            continue
        live = [idx["photos"][str(i)] for i in u["photos"] if (bulk / idx["photos"][str(i)]["rel"]).is_file()]
        if live:
            set_aside(inbox, idx, live, u)
            n += 1
    if n:
        tally = idx.setdefault("auto_tally", {"made": 0, "stories": 0, "aside": 0})
        tally["aside"] = tally.get("aside", 0) + n
    return n


def unit_label(unit: dict, n: dict, case: dict | None = None) -> dict:
    """여쭐 것 줄에 적는 그 차의 이름표: 사진 번호 · 차종 연식 · 적힌 지역(저장소에 올라가므로 번호·이름은 없다).
    이미 사이트에 있는 차는 그 사례에 이미 나와 있는 지역·차종·날짜를 쓴다(캡처에서 그 칸을 안 읽었어도 어느 차인지 알게)."""
    if case:
        return {"photos": spec_of(unit["photos"]), "car": str(case.get("car") or ""), "site": 1,
                "where": " ".join(x for x in (SIDO_SHORT.get(case.get("sido"), case.get("sido") or ""), case.get("sigungu") or "",
                                              case.get("dong") or "") if x),
                "day": str(case.get("date") or "")}
    return {"photos": spec_of(unit["photos"]), "car": " ".join(x for x in (n.get("car", ""), n.get("year", "")) if x),
            "where": n.get("region") or n.get("region_raw") or ""}


def tell_sig(t: dict) -> str:
    return t.get("photos", "") + "|" + json.dumps(t.get("more") or {}, ensure_ascii=False, sort_keys=True)


def merge_tells(idx: dict) -> int:
    """병한님이 채팅에서 더 알려 준 것(답 파일의 tells)을 그 차의 읽어 둔 것(note)에 합친다. 합친 수."""
    done, notes, n_done = idx.setdefault("tells_done", {}), idx.setdefault("notes", {}), 0
    for t in load_answers().get("tells", []):
        sig = tell_sig(t)
        if t.get("book") != idx["book"] or sig in done:
            continue
        try:
            unit = unit_for(idx, set(ids_of(t.get("photos", ""))))
        except ValueError:
            unit = None
        if not unit:
            continue                       # 이미 끝난 차이거나 사진이 없어진 차
        n = notes.get(unit["key"]) or {"caps": unit["caps"], "photos": unit["photos"], "at": date.today().isoformat()}
        more = t.get("more") or {}
        if more.get("region"):
            n["region"] = more["region"]
            n.pop("region_raw", None)
            n.pop("region_err", None)
        for k in ("car", "year", "start", "drive", "worry", "chose", "why"):
            if more.get(k):
                n[k] = more[k]
        n["sure"] = 1                      # 병한님이 그 차를 짚어 답하셨다
        notes[unit["key"]] = n
        done[sig] = date.today().isoformat()
        n_done += 1
    return n_done


def story_of(n: dict) -> dict | None:
    """사례 글에 넣을 사연. 세 칸이 다 있어야 한다(걱정만 든 얇은 사례는 걱정 글도 사진 글도 되지 못한다)."""
    if n.get("worry") and n.get("chose") and n.get("why"):
        return {"걱정": n["worry"], "고른쪽": n["chose"], "이유": n["why"]}
    return None


def file_stories(items: list[tuple[str, dict]], push: bool) -> tuple[bool, str]:
    """이미 사이트에 있는 사례에 사연을 넣는다 — 고침 통로(data/case_text_fixes.json)에 줄을 더한다(#번호 사연과 같은 길).
    push 면 그 파일 하나만 커밋·푸시. 커밋이 안 되면 파일을 되돌리고 (False, 까닭) — 그때는 사진도 치우지 않는다."""
    data = load_json(FIXES, default=[]) or []
    for slug, memo in items:
        data.append({"slug": slug, "memo": memo, "confirmed": f"{date.today().isoformat()} 병한님(대화 화면 메모 — PC 가 읽음)"})
    FIXES.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if not push:
        return True, "씀(올리지 않음)"
    rel = FIXES.relative_to(ROOT).as_posix()
    git("add", "--", rel)
    r = git("commit", "-m", f"Old photo stories ({date.today().isoformat()}): {len(items)}", "--", rel)
    if r.returncode:
        git("reset", "-q", "--", rel)
        git("checkout", "--", rel)
        return False, "커밋 실패(파일 되돌림): " + (r.stderr or r.stdout).strip()[:160]
    for _ in range(2):
        if git("push", "origin", "main").returncode == 0:
            return True, "푸시 " + git("rev-parse", "--short", "HEAD").stdout.strip()
        git("pull", "--rebase", "--autostash", "origin", "main")
    return True, "푸시 실패(커밋은 남음, 다음 푸시 때 같이 올라감)"


def settle(inbox: Path, idx: dict, rows: list[dict], names: set[str], limit: int, push: bool) -> dict:
    """캡처와 같이 올린 차 가운데 PC 가 읽고 "한 대, 그 차 맞음"(sure)이라고 한 차를 끝낸다.
    · 새 차: 지역·차종·연식·시동이 다 있으면 옛사진 차 폴더로(메모.txt 포함) — 그 뒤는 지금 길 그대로 사례가 된다
    · 이미 사이트에 있는 차(사진 지문이 같음): 사연 세 칸이 다 있으면 그 사례의 고침 통로에 넣고, 사진·캡처는 '_뺀 것'으로
    · 빠진 칸이 있으면 "여쭐 것"(asks)에 적는다 — 저장소의 상태 파일로 올라가 클로드가 채팅에서 여쭌다
    sure 가 없는 차·못 읽은 차는 건드리지 않는다(목록 카드로 남아 병한님이 보신다)."""
    import case_story
    from build_cases import banned_text
    out = {"told": merge_tells(idx), "made": [], "stories": 0, "aside": 0, "asks": [], "waiting": 0, "cards": 0, "unread": 0,
           "story_msg": ""}
    bulk = bulk_dir(inbox)
    cases = {c["slug"]: c for c in load_json(ROOT / "cases" / "index.json", default=[]) or []}
    has_story = told_cases()
    room = max(0, limit - sum(1 for f in IC.old_car_folders(inbox) if IC.folder_files(f)))
    to_file = []
    for u in cap_units(idx):
        n, slug = u["note"], unit_slug(idx, u)
        if slug == "?":
            continue
        live = [idx["photos"][str(i)] for i in u["photos"] if (bulk / idx["photos"][str(i)]["rel"]).is_file()]
        if not live:
            continue
        told = bool(slug) and slug in has_story
        if nothing_to_add(idx, u, has_story):       # 사진이 모두 그 사례에 이미 붙어 있고 이야기도 있다 — 캡처를 안 읽었어도 치워 둔다
            set_aside(inbox, idx, live, u)
            out["aside"] += 1
            continue
        if not n:
            out["unread"] += 1                     # 아직 못 읽은 차(다음 실행 때 다시 읽을 차로 나온다)
            continue
        if not n.get("sure"):
            if slug:    # 이미 사이트에 있는 차는 목록 카드로 보이지 않으므로, 확신이 없으면 병한님께 여쭌다(답하시면 그 답으로 끝낸다)
                out["asks"].append({**unit_label(u, n, cases.get(slug) or {"car": ""}),
                                    "need": ("사진 가운데 일부만 사이트의 이 차 사진과 같음 — 같이 올린 나머지 사진도 이 차인지" if told else
                                             "같이 올린 캡처가 이 차 이야기인지 PC 가 확신하지 못함 — 왜 폐차하려 하셨는지 · 폐차로 갔는지 수출로 갔는지 · 왜 그쪽으로 갔는지")})
            else:
                out["cards"] += 1
            continue
        if slug:                                   # 이미 사이트에 있는 차
            if told:
                set_aside(inbox, idx, live, u)     # 그 사례에 이야기가 이미 있다 — 더할 것이 없다
                out["aside"] += 1
                continue
            memo = story_of(n)
            if memo:
                story, why, _ = case_story.build_story({**(cases.get(slug, {}).get("story") or {}), **memo}, banned_text)
                if story is None:
                    out["asks"].append({**unit_label(u, n, cases.get(slug) or {"car": ""}), "need": f"이야기를 다시 적어야 함 — {why}"})
                else:
                    to_file.append((u, live, slug, memo))
                continue
            need = [w for w, have in (("왜 폐차하려 하셨는지", n.get("worry")), ("폐차로 갔는지 수출로 갔는지", n.get("chose")),
                                      ("왜 그쪽으로 갔는지", n.get("why"))) if not have]
            out["asks"].append({**unit_label(u, n, cases.get(slug) or {"car": ""}), "need": " · ".join(need)})
            continue
        need = [w for w, have in ((n.get("region_err") or "지역", n.get("region")), ("차종", n.get("car")), ("연식", n.get("year")),
                                  ("시동이 걸리는지", n.get("start"))) if not have]
        # 이야기가 반쯤 적힌 차(걱정이나 까닭은 있는데 세 칸이 안 참)는 빠진 칸을 여쭌 뒤에 만든다 — 폴더가 되고 나면 이야기를
        # 붙일 길이 없다. 닷새가 지나도 답이 없으면 이야기 없이 만든다(사진만 있는 사례가 된다).
        fresh = (date.today() - date.fromisoformat(n.get("at") or date.today().isoformat())).days < STORY_WAIT_DAYS
        if (n.get("worry") or n.get("why")) and not story_of(n) and fresh:
            need += [w for w, have in (("왜 폐차하려 하셨는지", n.get("worry")), ("폐차로 갔는지 수출로 갔는지", n.get("chose")),
                                       ("왜 그쪽으로 갔는지", n.get("why"))) if not have]
        if need:
            out["asks"].append({**unit_label(u, n), "need": " · ".join(need)})
            continue
        if room <= 0:
            out["waiting"] += 1
            continue
        name, why = into_folder(inbox, idx, spec_of(u["photos"]), live, u, n, rows, names, auto=True)
        if not name:
            out["asks"].append({**unit_label(u, n), "need": why})
            continue
        out["made"].append(name)
        room -= 1
    if to_file:
        ok, out["story_msg"] = file_stories([(slug, memo) for _, _, slug, memo in to_file], push)
        if ok:
            for u, live, slug, _ in to_file:
                u["note"]["filed"] = slug
                set_aside(inbox, idx, live, u)
                out["stories"] += 1
    tally = idx.setdefault("auto_tally", {"made": 0, "stories": 0, "aside": 0})
    for k in ("stories", "aside"):
        tally[k] += out[k]
    tally["made"] += len(out["made"])
    out["asks"] = [a for a in out["asks"] if not BAD_TEXT_RE.search(" ".join(str(v) for v in a.values()))][:30]
    idx["asks"], idx["cards"], idx["unread"] = out["asks"], out["cards"], out["unread"]
    if out["made"] or out["stories"] or out["aside"]:
        tidy_empty(bulk)
    save_index(inbox, idx)
    return out


def ask_line(a: dict) -> str:
    return (f"  여쭐 것: 사진 {a['photos']} {a.get('where', '')} {a.get('car', '')}".rstrip()
            + (f" (이미 사이트에 있는 차{', ' + a['day'] if a.get('day') else ''})" if a.get("site") else "") + f" — {a['need']}")


def settle_lines(st: dict) -> list[str]:
    out = [f"  차 폴더 만듦(캡처를 읽어 저절로): {IC.OLD_DIR}\\{name}" for name in st["made"]]
    if st["stories"] or st["story_msg"]:
        out.append(f"  이미 사이트에 있는 차 {st['stories']}대의 사례에 이야기를 넣음(data/case_text_fixes.json — {st['story_msg']})")
    if st["aside"]:
        out.append(f"  이미 사이트에 있고 이야기도 있는 차 {st['aside']}대 — 사진·캡처를 '{OUT}'으로 옮김")
    if st["told"]:
        out.append(f"  병한님이 채팅에서 알려 주신 것 {st['told']}건을 합침")
    if st["waiting"]:
        out.append(f"  옛사진 폴더가 차 있어 {st['waiting']}대는 다음 실행 때 만듦")
    if st["cards"]:
        out.append(f"  읽기는 했지만 한 대인지 확신하지 못한 차 {st['cards']}대 — 목록 카드로 남김(병한님이 보심)")
    for a in st["asks"]:
        out.append(ask_line(a))
    return out


# ── 묶음(찍은 시각) ──────────────────────────────────────────────────────────────────────────
def shown(idx: dict, hide: set[int]) -> list[tuple[int, dict]]:
    rows = [(int(i), r) for i, r in idx["photos"].items() if r["state"] == "open" and int(i) not in hide]
    rows.sort(key=lambda x: (x[1]["src"] == "file", x[1]["t"], x[1]["rel"]))
    return rows


def clusters(rows: list[tuple[int, dict]]) -> list[list[tuple[int, dict]]]:
    out: list[list[tuple[int, dict]]] = []
    prev = None
    for i, r in rows:
        cut = prev is None or (prev["src"] == "file") != (r["src"] == "file")
        if not cut:
            try:
                cut = (datetime.fromisoformat(r["t"]) - datetime.fromisoformat(prev["t"])).total_seconds() > GAP_MIN * 60
            except ValueError:
                cut = True
        if cut:
            out.append([])
        out[-1].append((i, r))
        prev = r
    return out


def view(idx: dict) -> dict:
    """지금 목록에 보일 것: 답을 기다리는 묶음들, 답 받은 사진, 문제 있는 답."""
    todo, bad = answered_now(idx, load_answers()["answers"])
    answered = {i for a in todo for i in ids_of(a["photos"])}
    photos = idx["photos"]
    cars, forced, attached, hidden_n = [], set(), set(), 0
    for u in cap_units(idx):          # 캡처와 같이 올린 차: 찍은 시각이 아니라 같이 올린 덩어리가 차 한 대다
        slug = unit_slug(idx, u)
        if slug == "?":
            continue                  # 사진이 사이트의 서로 다른 사례와 겹침 = 여러 대 — 묶지 않는다(캡처는 아래 loose 로)
        attached |= set(u["caps"])
        ph = sorted((i for i in u["photos"] if i not in answered), key=lambda i: (photos[str(i)]["t"], i))
        if not ph:
            continue
        forced |= set(ph)
        if slug:                      # 이미 사이트에 있는 차: 카드로 보이지 않는다 — 이야기만 그 사례에 넣는다(settle)
            hidden_n += len(ph)
            continue
        cars.append({"key": u["key"], "caps": sorted(u["caps"]), "photos": [(i, photos[str(i)]) for i in ph], "note": u["note"]})
    groups = clusters(shown(idx, answered | forced))
    hidden = [g for g in groups if all(r.get("site") for _, r in g)]      # 사진이 모두 이미 사이트에 있는 묶음
    groups = [g for g in groups if not all(r.get("site") for _, r in g)]
    loose = sorted(int(i) for i, r in photos.items()      # 어느 차와도 짝짓지 못한 캡처(목록 맨 위에 따로 보여 준다)
                   if r["state"] == "screen" and r.get("cap") and r.get("cap_no") != "none" and int(i) not in attached)
    return {"groups": groups, "cars": cars, "loose": loose, "hidden": sum(len(g) for g in hidden) + hidden_n,
            "todo": todo, "problems": bad}


def region_options(rows: list[dict]) -> str:
    seen, out = set(), []
    for r in rows:
        label = " ".join(x for x in (SIDO_SHORT.get(r["sido"], r["sido"]), r["sigungu"]) if x)
        if label not in seen:
            seen.add(label)
            out.append(f'<option value="{label}">')
    return "".join(out)


def write_sheet(inbox: Path, idx: dict, rows: list[dict], extra: dict | None = None) -> dict:
    extra = extra or {}
    v = view(idx)

    def cell(i: int, r: dict, first: bool) -> dict:
        return {"i": i, "t": r["t"], "s": {"exif": "e", "name": "n", "day": "d"}.get(r["src"], "f"),
                "g": r.get("gps") or 0, "q": r.get("guess") or "", "w": r.get("site") or "", "b": 1 if first else 0}

    photos = [cell(i, r, k == 0) for g in v["groups"] for k, (i, r) in enumerate(g)]
    cars = []
    for c in v["cars"]:      # 캡처와 같이 올린 차: 읽어 둔 것(note)이 있으면 칸에 미리 채운다 — 병한님이 고칠 수 있는 밑글
        n = c["note"] or {}
        cars.append({"k": c["key"], "caps": c["caps"], "p": [cell(i, r, False) for i, r in c["photos"]],
                     "pre": {"r": n.get("region") or n.get("region_raw") or "", "c": n.get("car") or "",
                             "y": n.get("year") or "", "s": n.get("start") or ""},
                     "read": 1 if c["note"] else 0, "why": n.get("region_err") or "", "day": n.get("date") or ""})
    counts = {"waiting": len([a for a in v["todo"] if not a.get("skip")]), "applied": len(idx["applied"]),
              "hidden": v["hidden"], "left": extra.get("left", 0)}
    data = {"book": idx["book"], "made": datetime.now().strftime("%Y-%m-%d %H:%M"), "thumbs": quote(f"{WORK}/thumbs/"),
            "capdir": quote(f"{WORK}/caps/"), "photos": photos, "cars": cars, "loose": v["loose"],
            "counts": counts, "problems": v["problems"][:20],
            "empty": ("지금 적을 차가 없습니다. 이 폴더(한꺼번에)에 옛 차 사진을 넣어 두면, 다음 PC 낮 작업(오후 1시 40분 무렵) 뒤에 "
                      "여기에 차마다 나뉘어 나옵니다. 차 한 대씩 올리면서 그 차 이야기를 적은 화면 캡처를 같이 올리면 칸이 미리 채워집니다"
                      "(영상은 쓰지 않습니다).")}
    html = (TMPL.read_text(encoding="utf-8")
            .replace("__REGIONS__", region_options(rows))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    (bulk_dir(inbox) / SHEET).write_text(html, encoding="utf-8")
    return {"groups": len(v["groups"]) + len(cars), "shown": len(photos) + sum(len(c["p"]) for c in cars), "hidden": v["hidden"],
            "waiting": counts["waiting"], "problems": v["problems"], "max_group": max((len(g) for g in v["groups"]), default=0),
            "cars": len(cars), "read": sum(c["read"] for c in cars), "loose": len(v["loose"])}


# ── 상태(저장소에 올리는 숫자) ───────────────────────────────────────────────────────────────
def status_data(idx: dict, sheet: dict, extra: dict) -> dict:
    by = {}
    for r in idx["photos"].values():
        by[r["state"]] = by.get(r["state"], 0) + 1
    open_ids = [int(i) for i, r in idx["photos"].items() if r["state"] == "open"]
    times = {"exif": 0, "name": 0, "day": 0, "file": 0}     # 열려 있는 사진의 찍은 때를 어디서 읽었나(나누기가 믿을 만한지 보는 숫자)
    for r in idx["photos"].values():
        if r["state"] == "open":
            times[r.get("src") if r.get("src") in times else "file"] += 1
    lags = []      # 화면 캡처: 파일이 폴더에 들어온 때 − 이름에 적힌 캡처한 때(초). 올린 시각으로 덩어리를 나누는 것이 맞는지 보는 숫자
    for r in idx["photos"].values():
        if r["state"] in ("screen", "capused", "capskip") and (m := NAME_DT_RE.search(Path(r["rel"]).name)):
            try:
                lags.append(int(r["mt"] - datetime(*(int(x) for x in m.groups())).timestamp()))
            except (ValueError, OverflowError):
                pass
    tally, auto = idx.get("note_tally") or {}, idx.get("auto_tally") or {}
    return {
        "about": "옛사진 한꺼번에 넣기의 PC 쪽 상태(scripts/old_bulk.py run 이 씀, 손으로 고치지 않음). 숫자와 사진 번호뿐이다.",
        "written": datetime.now().astimezone().isoformat(timespec="seconds"),
        "book": idx["book"],
        "photos": sum(by.get(k, 0) for k in ("open", "applied", "skipped")),
        "open": by.get("open", 0), "open_ids": spec_of(open_ids),
        "groups": sheet["groups"], "waiting": sheet["waiting"], "max_group": sheet.get("max_group", 0), "times": times,
        "applied": len(idx["applied"]), "applied_keys": sorted(idx["applied"], key=lambda k: ids_of(k)[0]),
        "skipped": by.get("skipped", 0), "on_site": sheet["hidden"],
        "screens": by.get("screen", 0), "bad": by.get("bad", 0), "dups": by.get("dup", 0),
        "cap_cars": sheet.get("cars", 0), "cap_read": sheet.get("read", 0), "cap_loose": sheet.get("loose", 0),
        "cap_used": by.get("capused", 0), "cap_lag": sorted(lags)[len(lags) // 2] if lags else None,
        "note_same": tally.get("same", 0), "note_changed": tally.get("changed", 0),
        # 캡처를 읽어 저절로 끝낸 것(지금까지): 차 폴더 · 이미 있는 사례에 넣은 이야기 · 더할 것이 없어 치워 둔 차
        "auto_made": auto.get("made", 0), "auto_stories": auto.get("stories", 0), "auto_aside": auto.get("aside", 0),
        "cap_cards": idx.get("cards", 0),      # 읽었지만 한 대인지 확신 못 해 목록 카드로 남긴 차
        "cap_unread": idx.get("unread", 0),    # 캡처와 같이 올렸는데 아직 못 읽은 차(마지막 settle 때)
        # 여쭐 것: 캡처로 올린 차에 빠진 칸(사진 번호 · 차종 연식 · 적힌 지역 · 빠진 것). 클로드가 채팅에서 여쭙고 tell 로 답을 넣는다
        "asks": idx.get("asks") or [],
        "videos": extra.get("videos", 0), "left": extra.get("left", 0), "mb": extra.get("mb", 0),
        "problems": sheet["problems"][:20],
    }


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def write_status(data: dict, push: bool) -> str:
    """상태 파일 쓰기. 쓴 때(written)만 다르면 다시 쓰지 않는다. push 면 그 파일 하나만 커밋·푸시(pc_health.py 와 같은 방법)."""
    old = load_json(STATUS, default=None)
    if old and {k: v for k, v in old.items() if k != "written"} == {k: v for k, v in data.items() if k != "written"}:
        return "바뀐 것 없음"
    rel = STATUS.relative_to(ROOT).as_posix()
    existed = bool(git("ls-files", "--", rel).stdout.strip())
    STATUS.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if not push:
        return "씀(올리지 않음)"
    git("add", "--", rel)
    r = git("commit", "-m", f"Old photo bulk status ({date.today().isoformat()}): 묶음 {data['groups']} · 넣은 차 {data['applied']}", "--", rel)
    if r.returncode:
        git("reset", "-q", "--", rel)
        if existed:
            git("checkout", "--", rel)
        else:
            STATUS.unlink(missing_ok=True)
        return "커밋 실패(파일 되돌림): " + (r.stderr or r.stdout).strip()[:160]
    for _ in range(2):
        if git("push", "origin", "main").returncode == 0:
            return "푸시 " + git("rev-parse", "--short", "HEAD").stdout.strip()
        git("pull", "--rebase", "--autostash", "origin", "main")
    return "푸시 실패(커밋은 남음, 다음 푸시 때 같이 올라감)"


# ── 명령 ────────────────────────────────────────────────────────────────────────────────────
def look_list(idx: dict, n: int) -> list[tuple[int, Path]]:
    """차종을 아직 안 본 묶음마다 첫 사진의 미리보기를 .cases_staging/old_bulk/ 에 꺼내 놓는다."""
    if STAGE.exists():
        shutil.rmtree(STAGE)
    out = []
    for g in view(idx)["groups"]:
        if any(r.get("guess") for _, r in g):
            continue
        i = g[0][0]
        out.append(i)
        if len(out) >= n:
            break
    return out


def stage_looks(inbox: Path, ids: list[int]) -> list[tuple[int, Path]]:
    thumbs = bulk_dir(inbox) / WORK / "thumbs"
    out = []
    for i in ids:
        src = thumbs / f"{i:06d}.jpg"
        if src.is_file():
            STAGE.mkdir(parents=True, exist_ok=True)
            dst = STAGE / f"{i}.jpg"
            shutil.copyfile(src, dst)
            out.append((i, dst))
    return out


def contact_sheet(thumbs: Path, ids: list[int], out: Path) -> None:
    """차 한 대의 사진을 한 장에 모은 그림(같은 차인지 한눈에 보게). 사진이 많으면 12장만 고르게 뽑는다."""
    from PIL import Image, ImageDraw
    pick = ids if len(ids) <= 12 else [ids[round(k * (len(ids) - 1) / 11)] for k in range(12)]
    cols = 4 if len(pick) > 6 else 3 if len(pick) > 2 else len(pick)
    cw, ch = 400, 300
    sheet = Image.new("RGB", (cols * cw, -(-len(pick) // cols) * ch), (30, 30, 30))
    d = ImageDraw.Draw(sheet)
    for k, i in enumerate(pick):
        x0, y0 = (k % cols) * cw, (k // cols) * ch
        f = thumbs / f"{i:06d}.jpg"
        if f.is_file():
            with Image.open(f) as im:
                im = im.convert("RGB")
                im.thumbnail((cw - 8, ch - 8))
                sheet.paste(im, (x0 + (cw - im.width) // 2, y0 + (ch - im.height) // 2))
        d.rectangle([x0 + 4, y0 + 4, x0 + 12 + 7 * len(str(i)), y0 + 20], fill=(255, 255, 255))
        d.text((x0 + 8, y0 + 6), str(i), fill=(0, 0, 0))
    sheet.save(out, "JPEG", quality=80)


def stage_caps(inbox: Path, idx: dict, n: int) -> list[dict]:
    """아직 안 읽은 '캡처와 같이 올린 차'마다 캡처 미리보기 · 사진 모음 한 장 · 사진 낱장 두 장을 .cases_staging/old_bulk/cap/ 에 꺼내 놓는다."""
    work = bulk_dir(inbox) / WORK
    d, out = STAGE / "cap", []
    answered = {i for a in answered_now(idx, load_answers()["answers"])[0] for i in ids_of(a["photos"])}
    told = told_cases()
    for c in cap_units(idx):          # 이미 사이트에 있는 차도 읽는다(그 사례에 넣을 이야기가 캡처에 있다)
        if c["note"] or unit_slug(idx, c) == "?" or set(c["photos"]) <= answered:
            continue
        if nothing_to_add(idx, c, told):      # 이야기까지 이미 있는 차는 읽지 않는다(settle 이 사진·캡처를 치워 둔다)
            continue
        d.mkdir(parents=True, exist_ok=True)
        caps = []
        for i in sorted(c["caps"]):
            src = work / "caps" / f"{i:06d}.jpg"
            if src.is_file():
                shutil.copyfile(src, d / f"{i}.jpg")
                caps.append((i, d / f"{i}.jpg"))
        if not caps:
            continue
        ids = sorted(c["photos"], key=lambda i: (idx["photos"][str(i)]["t"], i))
        sheet = d / f"{c['key']}_all.jpg"
        try:
            contact_sheet(work / "thumbs", ids, sheet)
        except Exception:  # noqa: BLE001
            sheet = None
        singles = []
        for tag, i in (("p1", ids[0]), ("p2", ids[-1]))[:2 if len(ids) > 1 else 1]:
            src = work / "thumbs" / f"{i:06d}.jpg"
            if src.is_file():
                shutil.copyfile(src, d / f"{c['key']}_{tag}.jpg")
                singles.append(d / f"{c['key']}_{tag}.jpg")
        out.append({"key": c["key"], "caps": caps, "ids": ids, "sheet": sheet, "singles": singles,
                    "site": next((idx["photos"][str(i)].get("site") for i in ids if idx["photos"][str(i)].get("site")), "")})
        if len(out) >= n:
            break
    return out


def times_line(st: dict) -> str:
    t = st.get("times") or {}
    return (f"찍은 때: 사진 속 촬영 정보 {t.get('exif', 0)}장 · 파일 이름의 날짜 {t.get('name', 0) + t.get('day', 0)}장 · "
            f"모름(파일 날짜로 나눔) {t.get('file', 0)}장 · 가장 큰 묶음 {st.get('max_group', 0)}장")


def cmd_run(args) -> None:
    inbox = Path(args.inbox)
    if not inbox.is_dir():
        print("옛사진 한꺼번에: 인박스 폴더가 없어 건너뜀(G: 드라이브 확인)")
        return
    bulk = bulk_dir(inbox)
    first = not bulk.is_dir()
    bulk.mkdir(parents=True, exist_ok=True)
    idx = load_index(inbox)
    if not index_path(inbox).exists():
        save_index(inbox, idx)      # 목록 이름(book)을 처음부터 적어 둔다(실행마다 바뀌지 않게)
    rows = load_csv_rows()
    names = IC.place_names(rows)
    moved = sweep_loose(inbox)
    ap = apply_answers(inbox, idx, rows, names, args.n) if idx["photos"] else {"made": [], "skipped": 0, "waiting": 0, "problems": [], "pending": 0}
    se = settle(inbox, idx, rows, names, args.n, args.push) if idx["photos"] else None     # 어제 읽어 둔 차 · 채팅에서 알려 주신 것
    ing = ingest(inbox, idx, args.budget)
    late = 0
    if idx["photos"]:
        mark_site(idx)
        late = tidy_told(inbox, idx)      # 방금 올라온 차 가운데 사이트에 사진도 이야기도 이미 있는 차
        drop_thumbs(inbox, idx)
        save_index(inbox, idx)
    sheet = write_sheet(inbox, idx, rows, ing)
    st = status_data(idx, sheet, ing)
    wrote = write_status(st, args.push)     # 사진이 없어도 처음 한 번은 적는다(이 단계가 PC 에서 도는지 저장소에서 보이게)
    if not idx["photos"] and not ing["left"]:
        print("옛사진 한꺼번에: 사진 없음" + (" — 폴더를 새로 만들었습니다" if first else "") + f" ({bulk}) — 상태 파일: {wrote}")
        return
    print(f"옛사진 한꺼번에: 사진 {st['photos']}장 · 답 기다리는 차 묶음 {st['groups']}개 · 오늘 차 폴더로 {len(ap['made'])}대"
          f"(차례 기다림 {sheet['waiting']}대) · 지금까지 넣은 차 {st['applied']}대 · 뺀 묶음 {ap['skipped']}개 — 상태 파일: {wrote}")
    for name in ap["made"]:
        print(f"  차 폴더 만듦: {IC.OLD_DIR}\\{name}")
    for line in settle_lines(se) if se else []:
        print(line)
    if late:
        print(f"  방금 올라온 차 가운데 이미 사이트에 있고 이야기도 있는 차 {late}대 — 사진·캡처를 '{OUT}'으로 옮김(읽지 않음)")
    if ap["waiting"]:
        print(f"  옛사진 폴더에 아직 처리 전인 차 폴더가 있어 {ap['waiting']}대는 다음 실행 때 만듭니다(한 번에 {args.n}대까지)")
    if ing["new"] or moved:
        print(f"  새 사진 {ing['new']}장에 번호를 붙임" + (f"(옛사진 폴더에 그냥 놓여 있던 {moved}장을 옮겨 옴)" if moved else ""))
    if ing["left"]:
        print(f"  더 남음: 새 사진 {ing['left']}장은 시간 한도로 못 읽음 — 이 명령을 한 번 더 실행하면 이어서 읽습니다")
    if st["open"]:
        print("  " + times_line(st))
    if st["max_group"] >= BIG_GROUP:
        print(f"  ⚠ 사진 {st['max_group']}장이 한 묶음으로 나옴 — 찍은 때 정보가 없는 사진으로 보입니다(목록에서 ✂ 로 차마다 나눠야 함)")
    others = [f"화면 캡처 {st['screens']}장" if st["screens"] else "", f"영상 {st['videos']}개" if st["videos"] else "",
              f"못 여는 파일 {st['bad']}개" if st["bad"] else "", f"같은 사진 {st['dups']}장" if st["dups"] else "",
              f"이미 사이트에 있는 사진 {st['on_site']}장" if st["on_site"] else ""]
    if any(others):
        print("  목록에 안 넣은 것: " + " · ".join(x for x in others if x))
    for p in sheet["problems"][:10]:
        print(f"  못 넣은 답: 사진 {p['photos']} — {p['why']}")
    if st["mb"] > BIG_MB:
        print(f"  ⚠ 한꺼번에 폴더가 {st['mb']:,}MB — 구글 드라이브 자리를 많이 씁니다(답을 받은 사진부터 PC 로 옮겨져 줄어듭니다)")
    print(f"  목록: {bulk / SHEET}")
    if st["cap_cars"] or st["cap_loose"]:
        print(f"  내용 캡처: 캡처와 같이 올린 차 {st['cap_cars']}대(읽어 둔 차 {st['cap_read']}대) · 짝을 못 지은 캡처 {st['cap_loose']}장")
    looks = stage_looks(inbox, look_list(idx, args.look))
    if looks:
        print(f"차종 볼 것 {len(looks)}장(묶음마다 첫 사진 한 장. 차종만 보고 `python scripts/old_bulk.py car <번호> \"<차종>\"`, "
              "차 사진이 아니면 `car <번호> --not-car`. 다 적은 뒤 `python scripts/old_bulk.py settle --push`):")
        for i, p in looks:
            print(f"  {i}: {p.relative_to(ROOT).as_posix()}")
    reads = stage_caps(inbox, idx, args.read)
    if reads:
        rel = lambda q: q.relative_to(ROOT).as_posix()      # noqa: E731
        print(f"내용 캡처 읽을 차 {len(reads)}대(병한님이 차 사진과 같이 올린 화면 캡처 — 대화 화면에 적은 메모 · 차량 조회 화면. "
              "읽는 법과 옮기지 않는 것은 지시문 3-2a '내용 캡처' 줄. 차마다 `python scripts/old_bulk.py note <캡처 번호> …` 한 번, "
              "다 한 뒤 `python scripts/old_bulk.py settle --push`):")
        for u in reads:
            print(f"  캡처 {u['caps'][0][0]}: " + " · ".join(rel(q) for _, q in u["caps"])
                  + f" | 같이 올린 사진 {spec_of(u['ids'])}({len(u['ids'])}장): "
                  + (f"모음 {rel(u['sheet'])} · " if u["sheet"] else "") + "낱장 " + ", ".join(rel(q) for q in u["singles"])
                  + (f" | 이미 사이트에 있는 차({u['site']}) — 이야기 칸(--worry --chose --why)만 읽으면 된다" if u["site"] else ""))


def cmd_car(args) -> None:
    inbox = Path(args.inbox)
    idx = load_index(inbox)
    r = idx["photos"].get(str(args.photo))
    if not r:
        raise SystemExit(f"사진 {args.photo} 이 목록에 없습니다")
    if args.not_car:
        r["guess"] = "차 아님"
    else:
        car, err = norm_car(args.car or "")
        if err:
            raise SystemExit(f"차종을 적지 않음: {err}")
        r["guess"] = car
    save_index(inbox, idx)
    print(f"사진 {args.photo}: {r['guess']}")


def cmd_note(args) -> int:
    inbox = Path(args.inbox)
    idx = load_index(inbox)
    unit = next((u for u in cap_units(idx) if args.cap in u["caps"] or args.cap in u["photos"]), None)
    if not unit:
        print(f"적지 않음: 번호 {args.cap} 과 같이 올린 차(캡처 + 사진)를 찾지 못함")
        return 1
    notes = idx.setdefault("notes", {})
    if args.none or args.mixed:
        # --none: 이 캡처 한 장은 차 이야기가 아님. --mixed: 같이 올린 사진이 한 대가 아님(캡처는 목록 맨 위에 따로 보인다)
        hit = [args.cap] if args.none and args.cap in unit["caps"] else unit["caps"]
        for i in hit:
            idx["photos"][str(i)]["cap_no"] = "none" if args.none else "mixed"
        if (n := notes.get(unit["key"])) is not None:
            n["caps"] = [i for i in n.get("caps", []) if i not in hit]
            if args.mixed or not n["caps"]:
                notes.pop(unit["key"])
        save_index(inbox, idx)
        print(f"캡처 {spec_of(hit)}: " + ("차 이야기가 아닌 캡처로 표시" if args.none else "같이 올린 사진이 한 대가 아님 — 묶지 않음(목록에서 직접 적으심)"))
        return 0
    rows = load_csv_rows()
    fields, err = note_fields(args, rows, IC.place_names(rows), notes.get(unit["key"]) or {})
    if err:
        print(f"적지 않음: {err}")
        return 1
    if not fields:
        print("적지 않음: 읽은 칸이 하나도 없음(차 이야기가 아닌 캡처면 --none)")
        return 1
    notes.pop(unit["key"], None)
    notes[str(min(unit["caps"])) if unit["caps"] else unit["key"]] = {
        **fields, "caps": unit["caps"], "photos": unit["photos"], "at": date.today().isoformat()}
    save_index(inbox, idx)
    got = [fields.get("region") or (f"지역 '{fields['region_raw']}' — {fields['region_err']}" if fields.get("region_raw") else "지역 모름"),
           f"{fields['year']}년식" if fields.get("year") else "연식 모름", fields.get("car") or "차종 모름",
           fields.get("start") or "시동 모름"]
    more = [name for key, name in (("drive", "운행"), ("sit", "상황"), ("worry", "걱정"), ("chose", "고른쪽"), ("why", "이유"), ("date", "사진에 찍힌 날짜"))
            if fields.get(key)]
    print(f"캡처 {spec_of(unit['caps'])} → 사진 {spec_of(unit['photos'])}: " + " · ".join(got) + (" · 더 적음: " + ", ".join(more) if more else ""))
    return 0


def cmd_sheet(args) -> None:
    inbox = Path(args.inbox)
    idx = load_index(inbox)
    sheet = write_sheet(inbox, idx, load_csv_rows())
    print(f"목록 다시 씀: 차 묶음 {sheet['groups']}개 · 사진 {sheet['shown']}장 ({bulk_dir(inbox) / SHEET})")
    if args.push:      # 미리 적어 둔 것(차종·내용 캡처)이 저장소에서도 숫자로 보이게 상태 파일을 다시 올린다
        old = load_json(STATUS, default=None) or {}
        st = status_data(idx, sheet, {k: old.get(k, 0) for k in ("videos", "left", "mb")})
        print(f"상태 파일: {write_status(st, True)} — 캡처와 같이 올린 차 {st['cap_cars']}대 가운데 읽어 둔 차 {st['cap_read']}대")


def cmd_settle(args) -> None:
    """PC: 내용 캡처를 다 읽은 뒤 한 번. 읽어 둔 차를 끝내고(새 차는 차 폴더, 이미 있는 차는 이야기만) 목록·상태를 다시 쓴다."""
    inbox = Path(args.inbox)
    idx = load_index(inbox)
    if not idx["photos"]:
        print("옛사진 한꺼번에: 사진 없음")
        return
    rows = load_csv_rows()
    se = settle(inbox, idx, rows, IC.place_names(rows), args.n, args.push)
    drop_thumbs(inbox, idx)
    save_index(inbox, idx)
    sheet = write_sheet(inbox, idx, rows)
    old = load_json(STATUS, default=None) or {}
    st = status_data(idx, sheet, {k: old.get(k, 0) for k in ("videos", "left", "mb")})
    wrote = write_status(st, args.push)
    print(f"옛사진 내용 캡처: 저절로 차 폴더 {len(se['made'])}대 · 있는 사례에 이야기 {se['stories']}대 · 치워 둔 차 {se['aside']}대 · "
          f"여쭐 것 {len(se['asks'])}대 · 목록 카드로 남긴 차 {se['cards']}대 — 상태 파일: {wrote}")
    for line in settle_lines(se):
        print(line)


def cmd_tell(args) -> int:
    """어디서나(클로드 채팅): 상태 파일의 "여쭐 것"에 병한님이 답하신 것을 답 파일(tells)에 적는다. PC 가 다음 실행 때 합친다."""
    from build_cases import banned_text
    status = load_json(STATUS, default=None) or {}
    if not status.get("book"):
        print("적지 않음: PC 상태 파일이 없음(목록 이름을 모름)")
        return 1
    try:
        ids = ids_of(args.photos)
    except ValueError as e:
        print(f"적지 않음: {e}")
        return 1
    asks = {a["photos"]: a for a in status.get("asks") or []}
    if spec_of(ids) not in asks:
        print(f"적지 않음: 사진 {spec_of(ids)} 은 지금 여쭐 것에 없음(있는 것: {', '.join(asks) or '없음'})")
        return 1
    rows = load_csv_rows()
    names = IC.place_names(rows)
    more = {}
    for key, val, norm in (("region", args.region, lambda v: norm_region(v, rows, names)), ("car", args.car, norm_car),
                           ("year", args.year, norm_year), ("start", args.start, norm_start)):
        if val is None:
            continue
        more[key], err = norm(val)
        if err:
            print(f"적지 않음: {err}")
            return 1
    if args.chose is not None:
        if args.chose not in ("폐차", "수출"):
            print("적지 않음: 고른쪽은 폐차 또는 수출")
            return 1
        more["chose"] = args.chose
    for key, val in (("worry", args.worry), ("why", args.why)):
        if val is None:
            continue
        text = " ".join(val.split())
        if why := banned_text(text):
            print(f"적지 않음: {key} 칸: {why}")
            return 1
        more[key] = text
    if not more:
        print("적지 않음: 알려 주신 칸이 없음")
        return 1
    data = load_answers()
    open_ids = set(ids_of(status["open_ids"])) if status.get("open_ids") else set()
    data["tells"] = [t for t in data["tells"] if t.get("book") == status["book"] and t.get("photos") != spec_of(ids)
                     and set(ids_of(t.get("photos", "0"))) & open_ids]          # 끝난 차·옛 목록의 것은 치운다
    data["tells"].append({"book": status["book"], "photos": spec_of(ids), "more": more, "at": date.today().isoformat()})
    save_answers(data)
    a = asks[spec_of(ids)]
    print(f"옛사진 더 알려 주신 것: 사진 {spec_of(ids)} {a.get('where', '')} {a.get('car', '')} — " + " · ".join(f"{k}={v}" for k, v in more.items()))
    print("  data/old_bulk_answers.json 을 main 에 올리면 PC 낮 작업이 합쳐서 끝낸다")
    return 0


def cmd_answer(args) -> int:
    text = sys.stdin.read() if args.file in (None, "-") else Path(args.file).read_text(encoding="utf-8")
    rows = load_csv_rows()
    names = IC.place_names(rows)
    status = load_json(STATUS, default=None) or {}
    got, bad, book = parse_block(text, rows, names, status)
    data = load_answers()
    done = set(status.get("applied_keys") or []) if status.get("book") == book else set()
    dead = {p.get("photos") for p in status.get("problems") or []}
    keep = []
    for a in data["answers"]:
        if status.get("book") and a.get("book") != status["book"]:
            continue                                   # 예전 목록의 답은 쓸 수 없으므로 치운다
        if a.get("photos") in done or a.get("photos") in dead:
            continue                                   # 이미 차 폴더가 된 답 · PC 가 못 넣는다고 알린 답(병한님께 이미 보임)
        try:
            mine = set(ids_of(a.get("photos", "")))
        except ValueError:
            continue
        if any(mine & set(ids_of(g["photos"])) for g in got):
            continue                                   # 같은 사진을 다시 적은 답이 먼저다
        keep.append(a)
    data["answers"] = keep + got
    if got or len(keep) != len(load_answers()["answers"]):
        save_answers(data)
    cars = [g for g in got if not g.get("skip")]
    print(f"옛사진 답: 받음 {len(cars)}대 · 빼기 {len(got) - len(cars)}묶음 · 다시 적어 주실 줄 {len(bad)}"
          + (f" (목록 {book})" if book else ""))
    for g in cars:
        print(f"  받음: 사진 {g['photos']} — {g['region']} · {g['year']}년식 {g['car']} · {g['start']}")
    for ln, why in bad:
        print(f"  다시: {ln[:60]} — {why}")
    waiting = len([a for a in data["answers"] if not a.get("skip")])
    if got:
        print(f"  차례를 기다리는 차 {waiting}대 — PC 낮 작업이 한 번에 {DAILY}대까지 차 폴더로 만들고, 그 뒤는 지금 길 그대로 사례가 됩니다")
    return 1 if (bad and not got) else 0


def cmd_show(args) -> None:
    st = load_json(STATUS, default=None)
    data = load_answers()
    cars = [a for a in data["answers"] if not a.get("skip")]
    if not st:
        print(f"옛사진 한꺼번에: PC 가 아직 목록을 만들지 않음(상태 파일 없음) · 저장소에 받은 답 {len(cars)}대")
        return
    done = set(st.get("applied_keys") or [])
    wait = [a for a in cars if a.get("book") == st.get("book") and a.get("photos") not in done]
    print(f"옛사진 한꺼번에({st.get('written', '')[:16].replace('T', ' ')} PC 기준, 목록 {st.get('book')}): 사진 {st.get('photos', 0)}장 · "
          f"답 기다리는 차 묶음 {st.get('groups', 0)}개 · 답 받아 차례 기다리는 차 {len(wait)}대 · 넣은 차 {st.get('applied', 0)}대 · 뺀 사진 {st.get('skipped', 0)}장")
    rest = [f"화면 캡처 {st.get('screens', 0)}", f"영상 {st.get('videos', 0)}", f"못 여는 파일 {st.get('bad', 0)}",
            f"같은 사진 {st.get('dups', 0)}", f"이미 사이트에 있는 사진 {st.get('on_site', 0)}", f"아직 못 읽은 새 사진 {st.get('left', 0)}"]
    print("  목록에 안 넣은 것: " + " · ".join(rest) + f" · 폴더 크기 {st.get('mb', 0):,}MB")
    if st.get("open"):
        print("  " + times_line(st))
    if st.get("screens") or st.get("cap_used"):
        lag = st.get("cap_lag")
        print(f"  내용 캡처: 캡처와 같이 올린 차 {st.get('cap_cars', 0)}대(PC 가 읽어 둔 차 {st.get('cap_read', 0)}대) · 짝을 못 지은 캡처 {st.get('cap_loose', 0)}장"
              f" · 차 폴더가 된 차의 캡처 {st.get('cap_used', 0)}장 · 읽은 것 그대로 확인 {st.get('note_same', 0)}대/고치심 {st.get('note_changed', 0)}대"
              + (f" · 캡처하고 폴더에 들어오기까지 {lag}초(가운데 값)" if lag is not None else ""))
        print(f"  캡처를 읽어 저절로 끝낸 것(지금까지): 차 폴더 {st.get('auto_made', 0)}대 · 있는 사례에 이야기 {st.get('auto_stories', 0)}대 · "
              f"치워 둔 차 {st.get('auto_aside', 0)}대 · 목록 카드로 남긴 차 {st.get('cap_cards', 0)}대 · 아직 못 읽은 차 {st.get('cap_unread', 0)}대")
    for a in st.get("asks") or []:
        print(ask_line(a))
    for p in st.get("problems") or []:
        print(f"  못 넣은 답: 사진 {p['photos']} — {p['why']}")


def main() -> int:
    ap = argparse.ArgumentParser(description="옛 사진 한꺼번에 넣기")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--inbox", default=IC.INBOX_DEFAULT)
    r.add_argument("--n", type=int, default=DAILY, help="옛사진 폴더에 기다리는 차 폴더를 이 수까지만")
    r.add_argument("--budget", type=float, default=BUDGET, help="새 사진을 읽는 데 쓰는 시간(초)")
    r.add_argument("--look", type=int, default=LOOK, help="차종을 볼 미리보기 수")
    r.add_argument("--push", action="store_true")
    r.add_argument("--read", type=int, default=READ, help="내용 캡처를 읽을 차 수")
    c = sub.add_parser("car")
    c.add_argument("photo", type=int)
    c.add_argument("car", nargs="?")
    c.add_argument("--not-car", action="store_true")
    c.add_argument("--inbox", default=IC.INBOX_DEFAULT)
    n = sub.add_parser("note")
    n.add_argument("cap", type=int, help="캡처 번호(같이 올린 사진 번호도 됨)")
    for flag in ("region", "car", "year", "start", "drive", "sit", "worry", "chose", "why", "date"):
        n.add_argument(f"--{flag}")
    n.add_argument("--sure", action="store_true", help="사진 모음을 보니 한 대이고 캡처가 말하는 그 차가 맞음(이것이 있어야 저절로 끝낸다)")
    n.add_argument("--none", action="store_true", help="이 캡처는 차 이야기가 아님")
    n.add_argument("--mixed", action="store_true", help="같이 올린 사진이 한 대가 아님")
    n.add_argument("--inbox", default=IC.INBOX_DEFAULT)
    s = sub.add_parser("sheet")
    s.add_argument("--inbox", default=IC.INBOX_DEFAULT)
    s.add_argument("--push", action="store_true")
    se = sub.add_parser("settle")
    se.add_argument("--inbox", default=IC.INBOX_DEFAULT)
    se.add_argument("--n", type=int, default=DAILY)
    se.add_argument("--push", action="store_true")
    t = sub.add_parser("tell")
    t.add_argument("photos", help="여쭐 것 줄의 사진 번호(예: 13-15)")
    for flag in ("region", "car", "year", "start", "chose", "worry", "why"):
        t.add_argument(f"--{flag}")
    a = sub.add_parser("answer")
    a.add_argument("file", nargs="?")
    sub.add_parser("show")
    args = ap.parse_args()
    return {"run": cmd_run, "car": cmd_car, "note": cmd_note, "sheet": cmd_sheet, "settle": cmd_settle, "tell": cmd_tell,
            "answer": cmd_answer, "show": cmd_show}[args.cmd](args) or 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:      # 출력을 받는 쪽이 먼저 닫음(| head 등) — 일은 이미 끝나 있다
        try:
            sys.stdout.close()
        except OSError:
            pass
        os._exit(0)
