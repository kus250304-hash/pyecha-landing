"""
PC(운영자 컴퓨터)에서 돌리는 "사례 가져오기" 도구. 원본 사진은 PC 밖으로 나가지 않고,
가리고·줄이고·숨은 정보를 지운 사진과 정리된 메모만 cases/input/ 에 들어간다.
지시문은 docs/pc-case-import-prompt.md 의 코드 상자.

원본 폴더 (기본값, --src 로 바꿀 수 있음)
  C:\\Users\\AOMG\\Documents\\카카오톡 받은 파일\\폐차사진원본
    우선\\<사례 폴더>\\메모.txt + 사진   ← 먼저
    일반\\<사례 폴더>\\메모.txt + 사진   ← 우선이 다 떨어지면
  "문자백업"이 들어간 폴더와 "제외" 폴더는 목록에서 빼고 절대 들어가지 않는다.
  "반영됨.txt" 가 있는 폴더는 이미 가져간 것이라 건너뛴다.
  메모.txt 가 없는 폴더는 원본 맨 위 _점수표.csv 의 같은 폴더(최종폴더 칸) 줄을 메모 대신 읽는다(2026-10-27, 읽기만).
  지역·차종·연식·시동·한줄이유(→ 상황)만 쓰고, 점수표에도 지역이 없거나 "지역 미상"이면 고르지 않는다. 메모 있는 폴더가 먼저.

순서
  python scripts/pc_cases.py scan [--n N]        대상 고르기(기본: 밀린 동안 10건, 아니면 3건) → .cases_staging/scan.json
      고르는 순서(2026-10-28, data/case_priority.json): ① 문의 온 시·군 ② 빈 땅 ③ 지인 공략 ④ 나머지
  python scripts/pc_cases.py priority             ①~③ 시·군 목록 보기(읽기만)
  python scripts/pc_cases.py prepare              고른 건마다 .cases_staging/cN/ 에 미리보기(p01.jpg…)와 모아보기(sheet1.jpg…)
      → 사람(또는 Claude)이 미리보기를 보고 .cases_staging/cN/select.json 을 쓴다 (형식은 아래)
  python scripts/pc_cases.py mask cN              가리기 적용 → .cases_staging/cN/out/1.jpg… (+ out/check.jpg)
      → out 사진을 다시 보고 번호판·얼굴·서류가 조금이라도 보이면 select.json 을 고쳐 다시 mask
  python scripts/pc_cases.py stage cN             cases/input/<폴더>/ 에 사진 + 정리된 메모.txt 를 넣고 검사
  python scripts/pc_cases.py drop cN "<이유>"     이 건은 오늘 쓰지 않음 (원본에 표시하지 않음)
  사진 붙이기(2026-11-20): 메모에 "붙일사례: case-…" 가 있는 폴더(인박스 차 폴더가 이미 만든 사례와 맞은 것)는
      새 사례가 아니라 그 사례에 사진만 붙인다. scan 이 맨 앞에 고르고(하루 건수와 따로), stage 는 지역·차종·붙일사례와
      가린 사진만 cases/input 에 넣는다. build_cases.py 가 그 사례 사진 뒤에 이어 붙인다(모두 6장까지).
  python scripts/pc_cases.py scan --more          뺀 만큼 새로 고르기 → 다시 prepare (새로 고른 건만 준비)
  python scripts/pc_cases.py scan --no-dong --n 20  동 없이 시군구까지만 적힌 사례만 고르기
  python scripts/pc_cases.py scan --only 퇴촌면,쌍령동  폴더 이름으로 특정 건만 고르기(운영자가 지정할 때만)

지역이 동 없이 시·군·구까지만 적힌 사례('충주시', '대구 중구')도 그 시군구가 한 곳으로 정해지면 가져온다.
이런 사례는 동 페이지에는 붙지 않고 구 페이지(/gu/)에만 붙으며, 구 페이지가 아직 없으면 cases/input 에서
기다렸다가 구 페이지가 생긴 뒤 build_cases.py 가 처리한다. 시·도까지만('서울') 있거나 여러 구와 맞으면('수원시') 건너뛴다.
  (git commit·push 가 끝난 뒤)
  python scripts/pc_cases.py mark                 stage 한 건마다 원본 폴더에 반영됨.txt 를 만든다
  python scripts/pc_cases.py report               오늘 가져온 건 한 줄 요약 + 사례마다 걱정/고른쪽/걸린 날/끝한줄 4줄
  python scripts/pc_cases.py ledger               거래 기록부 칸 이름과 날짜 칸 매핑(값은 안 보임, 2026-10-23)
  python scripts/pc_cases.py clean                .cases_staging 지우기 (원본 미리보기 삭제)
  python scripts/pc_cases.py restage <cases/input 폴더> … [--extra 확인.json]  올린 점수표 건 다시 정리(날짜·확인·걱정, nodate → 날짜)
  python scripts/pc_cases.py ledger-near <cases/input 폴더> … [--days 7]  같은 시·군 ±N일 거래 후보(날짜·차종·지역만)
  python scripts/pc_cases.py score 20230826_9188 …  점수표 줄 보기(읽기만, 날짜·지역·차종·연식·시동·태그·선명·등록증·한줄이유)

select.json 형식 (좌표는 미리보기 사진의 비율 0~1: 왼쪽, 위, 오른쪽, 아래)
  {"photos": [
     {"file": "p03.jpg", "boxes": [[0.38, 0.66, 0.62, 0.76]]},   ← 번호판을 가릴 네모
     {"file": "p05.jpg", "boxes": []}                             ← 가릴 것 없음
   ]}
  - 6장까지. 서류(등록증·신분증 등)가 찍힌 사진은 고르지 않는다(가리지 말고 빼기).
  - 네모는 자동으로 조금 넓혀서 모자이크 + 흐림 처리한다.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_cases import (  # noqa: E402
    MAX_PHOTOS, MEMO_NAMES, PHOTO_EXT, SPOKEN_NAME, check_folder, compose, ensure_pillow, hidden_info,
    gu_page_exists, load_csv_rows, parse_memo, read_text_any, region_label, resolve_region,
)
from build_site import load_json  # noqa: E402
import case_story  # noqa: E402
from case_story import STORY_KEYS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC_DEFAULT = r"C:\Users\AOMG\Documents\카카오톡 받은 파일\폐차사진원본"
TIERS = ("우선", "일반")
DONE_MARK = "반영됨.txt"
SCORE_NAME = "_점수표.csv"  # 원본 맨 위. 메모.txt 없는 폴더의 메모 대신(2026-10-27 병한님)
SCORE_KEYS = {"지역": "지역", "차종": "차종", "연식": "연식", "시동": "시동", "한줄이유": "상황"}  # 이 칸만 읽는다
# 점수표 날짜(사진 찍은 날)는 사례 날짜이자 인수일로 쓴다(2026-10-27 병한님). 확인 칸 후보를 볼 때만 태그·선명·등록증_폴더내도 보여 준다
SCORE_SHOW = ("날짜", "지역", "차종", "연식", "시동", "태그", "선명", "등록증_폴더내", "한줄이유")
SCORE_TAG_RE = re.compile(r"[(（\[][^)）\]]*[)）\]]|확인\s*필요")
# 메모가 틀렸거나 모자란 건을 운영자가 확인해 준 값으로 바꿔 읽는다(원본 메모는 고치지 않음).
# [{"folder": "일반\<원본 폴더>", "region": "경기도 수원시 권선구", "confirmed": "날짜 누가 확인"}]
#   "region" 대신·함께 "memo": {"날짜": "2023-01-27", ...} 를 쓰면 그 칸을 덮어쓴다(표에 있는 칸만).
#   "hold": "<이유>" 가 있으면 운영자가 답할 때까지 고르지 않는다.
REGION_FIXES = ROOT / "data" / "case_region_fixes.json"
STAGING = ROOT / ".cases_staging"
INPUT_DIR = ROOT / "cases" / "input"
PC_REQUIRED = ("지역", "차종", "연식", "시동")  # 이 넷이 다 채워진 건만 대상
CASE_PRIORITY = ROOT / "data" / "case_priority.json"  # 고르는 순서·하루 건수(2026-10-28 병한님)
_cp = load_json(CASE_PRIORITY, default={}) or {}
DAILY, BACKLOG_DAILY = _cp.get("daily", 3), _cp.get("backlog_daily", 10)  # 밀린 대상이 3건보다 많은 동안 10건(2026-10-16 5건 → 2026-10-28 10건)
PC_MEMO_KEYS = ("날짜", "지역", "차종", "연식", "시동", "운행", "상황", "처리", "결과", "한마디") + STORY_KEYS
# 거래 기록부(2026-10-23 글 틀 v2): 날짜 세 칸(문의일·인수일·말소일)이 비면 차종+시·군이 같고 날짜가 ±14일인 거래가
# 하나뿐일 때만 채운다. 칸 이름은 기록부마다 다를 수 있어 이름 꼴로 고르고(ledger 명령이 보여 줌), 전화·차번호·이름·금액 칸은 읽지 않는다.
from inquiry_log import WIKI_DIR, part_match  # noqa: E402
LEDGER_DAYS = 14
LEDGER_SKIP_RE = re.compile(r"전화|연락|번호|이름|성함|고객|금액|가격|원가|입금|계좌|견적|매입|주소|메모|비고")
LEDGER_FIELD_RES = {  # 칸 이름 꼴 → 우리 칸. 위에서부터 처음 맞는 칸 하나
    "문의일": [re.compile(r"^(문의일|문의\s*날짜|날짜)$")],
    "인수일": [re.compile(r"^(인수|입고|견인|수거)(일|\s*날짜|일자)?$"), re.compile(r"(인수|입고|견인|수거).*(일|날짜|일자)$")],
    "말소일": [re.compile(r"^말소(일|\s*날짜|일자|완료일?)?$"), re.compile(r"말소.*(일|날짜|일자)$")],
    "차종": [re.compile(r"^(차종|차량|차명|모델)$")],
    "지역": [re.compile(r"^지역$")],
}
LEDGER_NAME_RE = re.compile(r"^([^:\n|#>*-][^:\n]{0,14}?)[ \t]*:", re.M)


def load_fixes() -> dict:
    return {f["folder"].replace("/", "\\"): f for f in load_json(REGION_FIXES, default=[]) or []}


def apply_fix(memo: dict, fix: dict | None) -> dict:
    """확인된 메모 칸을 덮어쓴다. 표에 없는 칸(고객명 등)은 받지 않는다."""
    if fix:
        memo.update({k: str(v).strip() for k, v in (fix.get("memo") or {}).items() if k in PC_MEMO_KEYS and str(v).strip()})
    # 2026-11-17: 병한님 알림·통화로 사연(걱정+고른쪽)이 있는 차는 연식·시동을 몰라도 사례가 된다.
    # 빈 상황·처리 칸을 사연으로 채워 build_cases 의 두 번째 필수 묶음(지역·차종·상황·처리)을 맞춘다.
    if memo.get("걱정") and memo.get("고른쪽") and not all(memo.get(k) for k in ("연식", "시동")):
        if not memo.get("상황"):
            memo["상황"] = memo["걱정"]
        if not memo.get("처리"):
            memo["처리"] = memo.get("이유") or f"{memo['고른쪽']} 쪽으로 진행했습니다."
    return memo


def blocked(name: str) -> bool:
    return "문자백업" in name or name.startswith("제외")


def assert_allowed(path: Path, src: Path) -> None:
    rel = path.resolve().relative_to(src.resolve())
    if not rel.parts or rel.parts[0] not in TIERS or any(blocked(p) for p in rel.parts):
        raise SystemExit(f"들어가면 안 되는 폴더입니다: {path}")


def load_score(src: Path) -> dict[str, dict]:
    """_점수표.csv 의 최종폴더(예: 일반\\20230826_9188) → 그 줄. 없으면 빈 dict."""
    path = src / SCORE_NAME
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {r["최종폴더"].strip().replace("/", "\\"): r for r in csv.DictReader(f) if (r.get("최종폴더") or "").strip()}


def score_memo(row: dict) -> dict:
    """점수표 한 줄 → 메모 칸. 꼬리표("(등록증)"·"(사진)"·"확인필요")는 떼고, 금액·차번호 칸은 점수표에 없고 읽지도 않는다."""
    memo = {}
    for col, key in SCORE_KEYS.items():
        v = re.sub(r"\s+", " ", SCORE_TAG_RE.sub("", row.get(col) or "")).strip(" ,·/")
        if v:
            memo[key] = v
    if "미상" in memo.get("지역", ""):
        memo.pop("지역")
    day = case_story.parse_day(row.get("날짜") or "")
    if day:  # 인수일은 stage 가 기록부를 맞춰 본 뒤에 채운다(score_dates)
        memo["날짜"] = day.isoformat()
    return memo


def score_dates(memo: dict, origin: str) -> None:
    """점수표로 읽은 건: 기록부에서 인수일을 못 채웠으면 점수표 날짜(사진 찍은 날)를 인수일로(2026-10-27 병한님)."""
    if origin == "점수표" and not memo.get("인수일") and case_story.parse_day(memo.get("날짜", "")):
        memo["인수일"] = memo["날짜"]


def folder_memo(folder: Path, src: Path, score: dict[str, dict]) -> tuple[dict | None, str]:
    """메모.txt 가 있으면 그것, 없으면 점수표 줄. (메모, 출처 "메모"/"점수표") — 둘 다 없으면 (None, "")."""
    memo_path = next((folder / n for n in MEMO_NAMES if (folder / n).exists()), None)
    if memo_path:
        return parse_memo(read_text_any(memo_path)), "메모"
    row = score.get(str(folder.relative_to(src)))
    return (score_memo(row), "점수표") if row else (None, "")


def score_folders(src: Path, tier: str, score: dict[str, dict]):
    """점수표에 있는 이 tier 의 폴더 중 메모.txt 가 없는 것. 문자백업·제외 폴더는 들어가지 않는다."""
    for rel in sorted(score):
        parts = Path(rel).parts
        if not parts or parts[0] != tier or any(blocked(x) for x in parts):
            continue
        folder = src / rel
        if folder.is_dir() and not any((folder / n).exists() for n in MEMO_NAMES):
            yield folder


def case_folders(tier_dir: Path):
    """tier_dir 아래에서 메모.txt 가 있는 폴더. 문자백업·제외 폴더는 들어가지 않는다."""
    for dirpath, dirnames, filenames in os.walk(tier_dir):
        dirnames[:] = sorted(d for d in dirnames if not blocked(d))
        if any(n in filenames for n in MEMO_NAMES):
            yield Path(dirpath)


def photo_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in PHOTO_EXT)


VIDEO_EXT = {".mp4", ".mov", ".3gp", ".m4v"}
FRAME_SKIP_TAIL = 5      # 영상 마지막 5초(지역·차종을 말하는 부분)는 사진으로 쓰지 않는다
FRAME_CANDIDATES = 12    # 영상에서 뽑는 서로 다른 장면 후보 수(Claude 가 이 중 4장을 고름)
MEMO_LINE_RE = re.compile(r"^\s*(날짜|지역|차종|연식|시동)\s*(여부)?\s*:")


def not_spoken(p: Path) -> bool:
    """등록증 사진 목록처럼 대본이 아닌 .txt 인지 첫 줄로 본다."""
    try:
        first = p.read_text(encoding="utf-8-sig", errors="replace").lstrip().splitlines()[:1]
    except OSError:
        return False
    # 메모 꼴 .txt("날짜: …", "지역: …", 2026-10-27 점수표 폴더에서 발견)도 대본이 아니다
    return bool(first) and (any(w in first[0] for w in ("등록증", "쓰지 말")) or bool(MEMO_LINE_RE.match(first[0])))


def spoken_file(folder: Path) -> Path | None:
    """원본 폴더의 대본·녹음용 문장 .txt(2026-10-16 [3]). 메모·반영됨 표시·문자 백업이 아닌 .txt 중
    이름에 대본/문장/멘트/녹음이 들어간 것, 없으면 그런 .txt 가 하나뿐일 때 그것.
    첫 줄에 "등록증"·"쓰지 말"이 있는 .txt(등록증 사진 파일 이름 목록, 2026-10-20)는 대본이 아니다."""
    skip = set(MEMO_NAMES) | {DONE_MARK}
    txts = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".txt"
            and p.name not in skip and not blocked(p.name) and "문자" not in p.name
            and not not_spoken(p)]
    named = [p for p in txts if any(w in p.stem for w in ("대본", "문장", "멘트", "녹음"))]
    return (named or (txts if len(txts) == 1 else [None]))[0]


def video_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXT)


def video_frames(videos: list[Path], limit: int = FRAME_CANDIDATES):
    """사진이 없는 사례: 영상에서 서로 다른 장면을 골라 PIL 이미지로 돌려준다(2026-10-16 [2]).
    차를 한 바퀴 돌며 찍은 영상이 많아, 쓸 수 있는 구간(마지막 5초 제외)을 장면 수만큼 나눠 구간마다 가장 선명한 한 장을 고르고,
    바로 앞 장면과 색 분포가 거의 같으면 뺀다. 번호판이 보이는 장면은 Claude 가 미리보기에서 고르지 않는다(가리지 말고 건너뜀)."""
    import cv2
    from PIL import Image
    shots = []  # (영상, 프레임 번호 목록)
    for v in videos:
        cap = cv2.VideoCapture(str(v))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        end = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) - int(fps * FRAME_SKIP_TAIL)
        cap.release()
        if end > 0:
            shots.append((v, fps, end))
    total = sum(e for _, _, e in shots)
    picked, last = [], None
    for v, fps, end in shots:
        n = max(1, round(limit * end / total)) if total else 0
        cap = cv2.VideoCapture(str(v))
        step = max(1, int(fps / 4))
        for k in range(n):
            lo, hi = end * k // n, end * (k + 1) // n
            best = None
            for idx in range(lo, hi, step):
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ok, frame = cap.read()
                if not ok:
                    break
                sharp = cv2.Laplacian(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
                if best is None or sharp > best[0]:
                    best = (sharp, frame)
            if best is None:
                continue
            hsv = cv2.cvtColor(cv2.resize(best[1], (160, 90)), cv2.COLOR_BGR2HSV)
            h = cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256])
            cv2.normalize(h, h)
            if last is not None and cv2.compareHist(h, last, cv2.HISTCMP_BHATTACHARYYA) < 0.03:
                continue
            last = h
            picked.append(Image.fromarray(cv2.cvtColor(best[1], cv2.COLOR_BGR2RGB)))
        cap.release()
    return picked


def ledger_names(text: str) -> list[str]:
    """기록부 한 장의 칸 이름(값은 읽지 않음)."""
    return [m.group(1).strip() for m in LEDGER_NAME_RE.finditer(text)]


def ledger_map(names: list[str]) -> dict[str, str]:
    """우리 칸 → 기록부 칸 이름. 전화·차번호·이름·금액 꼴 칸은 고르지 않는다."""
    out = {}
    for ours, pats in LEDGER_FIELD_RES.items():
        for pat in pats:
            hit = next((n for n in names if pat.search(n) and not LEDGER_SKIP_RE.search(n)), None)
            if hit:
                out[ours] = hit
                break
    return out


def ledger_value(text: str, name: str) -> str:
    m = re.search(rf"^{re.escape(name)}[ \t]*:[ \t]*(.*)$", text, re.M)
    return m.group(1).strip() if m else ""


def ledger_records(folder: Path = WIKI_DIR) -> list[dict]:
    """[{문의일, 인수일, 말소일, 차종, 지역}] — 고른 칸만 읽는다."""
    out = []
    for f in sorted(folder.glob("*.md")) if folder.exists() else []:
        text = f.read_text(encoding="utf-8", errors="replace")
        fields = ledger_map(ledger_names(text))
        out.append({k: ledger_value(text, n) for k, n in fields.items()})
    return out


def car_key(v: str) -> str:
    return re.sub(r"[\s()\[\]\d년식]", "", v or "").lower()


def ledger_dates(memo: dict, region: dict, records: list[dict]) -> tuple[dict, str]:
    """날짜 세 칸이 다 비었을 때 기록부에서 채울 값과 설명. 맞는 거래가 하나뿐일 때만."""
    if any(memo.get(k) for k in case_story.DATE_KEYS):
        return {}, "메모에 날짜 칸이 있어 기록부를 보지 않음"
    day = case_story.parse_day(memo.get("날짜", ""))
    if not day:
        return {}, "사례 날짜가 없어 기록부와 맞춰 보지 않음"
    car = car_key(memo.get("차종", ""))
    city = (region.get("sigungu") or "").split()[0] if region.get("sigungu") else ""
    hits = []
    for r in records:
        rcar = car_key(r.get("차종", ""))
        d = case_story.parse_day(r.get("문의일", ""))
        if not (car and rcar and (car in rcar or rcar in car)) or not d or abs((d - day).days) > LEDGER_DAYS:
            continue
        if city and not any(part_match(city, tok) for tok in (r.get("지역") or "").split()):
            continue
        hits.append(r)
    if len(hits) != 1:
        return {}, f"기록부에서 맞는 거래 {len(hits)}건(하나일 때만 채움)"
    got = {k: hits[0][k] for k in case_story.DATE_KEYS if case_story.parse_day(hits[0].get(k, ""))}
    return got, "기록부에서 채움: " + (", ".join(f"{k} {v}" for k, v in got.items()) or "날짜 칸 없음")



def ledger_by_arrival(day: str, folder: Path = WIKI_DIR) -> list[dict]:
    """인박스 사진 ↔ 입고 날짜 맞추기(2026-11-05 병한님, 상자 B-1 8번): 거래 기록부에서 입고일이 day(YYYY-MM-DD)인 거래
    [{지역, 차종, 연식}]. 전화·차번호·이름·금액 칸은 읽지 않는다(ledger_read.FIELDS).
    inbox_cases.py scan 이 묶음의 촬영 날짜(EXIF, 없으면 올린 날)로 부르고, 하나뿐이면 그 거래로 answer.json 초안을 쓰고
    둘 이상이면 붙이지 않고 캘린더 [기록부 확인] "사진 어느 차? 1 ○○ / 2 ○○" 를 부탁한다."""
    import ledger_read as L
    return [{"지역": r["지역"], "차종": L.car_name(r["차종"]), "연식": L.model_year(r["연식"])}
            for r in L.records(folder) if r.get("입고일") == day and r.get("거래상태") not in ("종료", "견적중")]

def cmd_ledger(args) -> None:
    """거래 기록부 칸 이름과 우리 칸 매핑을 보여 준다(값은 보이지 않음). 기록부 칸 이름이 바뀌면 LEDGER_FIELD_RES 를 고친다."""
    folder = Path(args.dir) if args.dir else WIKI_DIR
    files = sorted(folder.glob("*.md")) if folder.exists() else []
    if not files:
        raise SystemExit(f"거래 기록부가 없습니다: {folder}")
    from collections import Counter
    names = Counter(n for f in files for n in set(ledger_names(f.read_text(encoding="utf-8", errors="replace"))))
    print(f"거래 기록부 {len(files)}장, 칸 이름(나온 장수): " + ", ".join(f"{n}({k})" for n, k in names.most_common()))
    mapping = ledger_map(list(names))
    for ours in LEDGER_FIELD_RES:
        print(f"  {ours} ← {mapping.get(ours, '(맞는 칸 없음)')}")
    print("  읽지 않는 칸: " + ", ".join(n for n in names if LEDGER_SKIP_RE.search(n)))


def cmd_ledger_near(args) -> None:
    """cases/input 사례마다 같은 시·군 + 사례 날짜(인수일) ±N일 거래를 보여 준다(읽기만, 날짜·차종·지역 칸만, 2026-10-27).
    차종 이름이 달라도 같은 차인지 사람이 보고 정하게 후보만 보여 준다. 채우는 건 data/case_text_fixes.json 으로."""
    records = ledger_records(Path(args.dir) if args.dir else WIKI_DIR)
    days = [d for r in records for k in ("문의일", "인수일") if (d := case_story.parse_day(r.get(k, "")))]
    print(f"거래 기록부 {len(records)}장, 날짜 범위 {min(days) if days else '-'} ~ {max(days) if days else '-'}")
    rows = load_csv_rows()
    for name in args.names:
        memo = parse_memo(read_text_any(INPUT_DIR / name / "메모.txt"))
        region, _ = resolve_region(memo.get("지역", ""), rows)
        day = case_story.parse_day(memo.get("인수일") or memo.get("날짜", ""))
        if not region or not day:
            print(f"{name}: 지역이나 날짜가 없어 건너뜀")
            continue
        city = region["sigungu"].split()[0]
        hits = []
        for r in records:
            ds = [d for k in ("문의일", "인수일") if (d := case_story.parse_day(r.get(k, "")))]
            if not ds or min(abs((d - day).days) for d in ds) > args.days:
                continue
            if not any(part_match(city, tok) for tok in (r.get("지역") or "").split()):
                continue
            hits.append(r)
        print(f"{name} ({city} {memo.get('차종')} {memo.get('연식')}, {day}): 후보 {len(hits)}건")
        for r in hits:
            area = " ".join((r.get("지역") or "").split()[:3])
            print("  " + " | ".join(f"{k} {r.get(k) or '-'}" for k in ("문의일", "인수일", "말소일", "차종")) + f" | 지역 {area}")


def city_key(sido: str, sigungu: str) -> tuple[str, str]:
    """시·군 단위 열쇠. 일반구("천안시 동남구")는 시("천안시")로 묶는다."""
    return sido, (sigungu or "").split()[0] if sigungu else ""


def priority_places() -> tuple[dict[tuple[str, str], tuple[int, int]], list[dict]]:
    """data/case_priority.json 순서대로 시·군 → (칸 번호, 칸 안 순서). 목록에 없는 곳은 "rest" 칸.
    문의 온 곳 = docs/index-requests.md "문의가 온 페이지"(적힌 순서), 빈 땅·지인 공략 = data/rival_targets.json(점수표 순위 순)."""
    from pick_index_requests import inquiry_places, inquiry_text
    from build_site import CONFIG, GU_DATA, REGIONS
    order = [o["key"] for o in (load_json(CASE_PRIORITY, default={}) or {}).get("order", [])] or ["inquiry", "empty", "rival", "rest"]
    rank = {(e["sido"], e["sigungu"]): e["rank"] for e in load_json(ROOT / "data" / "priority_regions.json", default={}).get("gu", [])}
    targets = load_json(ROOT / "data" / "rival_targets.json", default={})
    if isinstance(targets, list):
        targets = {"rival": targets}
    base = load_json(CONFIG)["site_base_url"].rstrip("/")
    lists = {
        "inquiry": inquiry_places(inquiry_text(), base, load_json(REGIONS, []), load_json(GU_DATA, default=[])),
        "empty": sorted(((t["sido"], t["sigungu"]) for t in targets.get("empty", [])), key=lambda k: rank.get(k, 9999)),
        "rival": sorted(((t["sido"], t["sigungu"]) for t in targets.get("rival", [])), key=lambda k: rank.get(k, 9999)),
    }
    places: dict[tuple[str, str], tuple[int, int]] = {}
    shown = []
    for gi, key in enumerate(order):
        for k in lists.get(key, []):
            ck = city_key(*k)
            if ck not in places:
                places[ck] = (gi, len([1 for v in places.values() if v[0] == gi]))
                shown.append({"group": key, "sido": k[0], "city": ck[1] or k[0]})
    places["_rest"] = (order.index("rest") if "rest" in order else len(order), 0)
    return places, shown


def place_of(region: dict, places: dict) -> tuple[int, int]:
    return places.get(city_key(region["sido"], region["sigungu"]), places["_rest"])


def cmd_priority(args) -> None:
    _, shown = priority_places()
    label = {o["key"]: o["label"] for o in (load_json(CASE_PRIORITY, default={}) or {}).get("order", [])}
    for g in ("inquiry", "empty", "rival"):
        names = [f"{x['city']}" for x in shown if x["group"] == g]
        print(f"{label.get(g, g)} {len(names)}곳: {', '.join(names)}")
    print(f"하루 {DAILY}건(밀린 대상이 {DAILY}건보다 많은 동안 {BACKLOG_DAILY}건)")


def staging_state() -> dict:
    return load_json(STAGING / "scan.json", default={}) or {}


def save_state(state: dict) -> None:
    STAGING.mkdir(exist_ok=True)
    (STAGING / "scan.json").write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_scan(args) -> None:
    src = Path(args.src)
    if not src.exists():
        raise SystemExit(f"원본 폴더가 없습니다: {src}")
    rows = load_csv_rows()
    regions = load_json(ROOT / "data" / "regions.json", [])
    dong_pages = {(r["sido"], r["sigungu"], r["dong"]) for r in regions}
    gu_pages = {(r["sido"], r["sigungu"]) for r in regions}

    fixes = load_fixes()
    score = load_score(src)
    places, _ = priority_places()
    cands, skipped, marked = [], [], 0
    index_slugs = {c["slug"] for c in load_json(ROOT / "cases" / "index.json", []) or []}
    attach = []  # 이미 만든 사례에 사진만 붙일 폴더(2026-11-20)
    for ti, tier in enumerate(TIERS):
        tier_dir = src / tier
        if not tier_dir.exists():
            continue
        for folder in [*case_folders(tier_dir), *score_folders(src, tier, score)]:
            rel = str(folder.relative_to(src))
            if (folder / DONE_MARK).exists():
                marked += 1
                continue
            fix = fixes.get(rel.replace("/", "\\"))
            if fix and fix.get("hold"):
                skipped.append((rel, f"보류: {fix['hold']}"))
                continue
            memo, origin = folder_memo(folder, src, score)
            memo = apply_fix(memo, fix)
            if memo and memo.get("붙일사례"):
                if memo["붙일사례"] not in index_slugs:
                    skipped.append((rel, f"붙일 사례 {memo['붙일사례']} 가 cases/index.json 에 없음"))
                    continue
                if not photo_files(folder):
                    skipped.append((rel, "사진 붙이기인데 사진 없음"))
                    continue
                region, why = resolve_region(memo.get("지역", ""), rows)
                if not region:
                    skipped.append((rel, why))
                    continue
                attach.append({"tier": tier, "tier_i": ti, "rank": 0, "place": (-1, 0), "src": str(folder), "rel": rel,
                               "memo_from": origin, "region": region, "car": memo.get("차종", ""),
                               "photos": len(photo_files(folder)), "attach": memo["붙일사례"]})
                continue
            missing = [k for k in PC_REQUIRED if not memo.get(k)]
            if missing and all(memo.get(k) for k in ("지역", "차종", "상황", "처리", "걱정", "고른쪽")):
                missing = []  # 사연 있는 차(2026-11-17)
            if missing:
                skipped.append((rel, f"{origin}에 {'·'.join(missing)} 없음"))
                continue
            # 확인된 지역이 있으면 메모의 지역 대신 쓴다. stage 가 메모.txt 의 지역 칸을 이 결과로 다시 쓴다
            region, why = resolve_region((fix or {}).get("region") or memo["지역"], rows)
            if not region:
                skipped.append((rel, why))
                continue
            body, why = compose(memo)
            if not body:
                skipped.append((rel, why))
                continue
            photos = photo_files(folder) or video_files(folder)  # 사진이 없으면 영상에서 뽑는다
            if not photos:
                skipped.append((rel, "사진·영상 없음"))
                continue
            if args.no_dong and region["dong"]:
                continue
            if args.only and not any(w in rel for w in args.only.split(",")):
                continue
            key = (region["sido"], region["sigungu"], region["dong"])
            if region["dong"]:
                rank = 0 if key in dong_pages else 1 if key[:2] in gu_pages else 2
            else:  # 동 없는 사례(시군구까지만 확인): 구 페이지에만 붙는다. 구 페이지가 없으면 cases/input 에서 기다린다
                rank = 1 if gu_page_exists(region) else 2
            cands.append({
                "tier": tier, "tier_i": ti, "rank": rank, "place": place_of(region, places), "src": str(folder), "rel": rel, "memo_from": origin,
                "region": region, "car": body["car"], "photos": len(photos),
            })

    # 2026-10-28: data/case_priority.json 칸(문의 온 시·군 → 빈 땅 → 지인 공략 → 나머지)과 칸 안 순서가 먼저.
    # 같은 시·군 안에서는 메모.txt 있는 폴더(2026-10-27) → 우선 → 일반 → 동 페이지 있는 건 → 같은 시군구 페이지 있는 건 → 나머지
    cands.sort(key=lambda c: (*c["place"], c["memo_from"] == "점수표", c["tier_i"], c["rank"], c["rel"]))
    state = {"date": date.today().isoformat(), "src": str(src), "picks": {}}
    if args.more:  # 뺀(drop) 건을 채우기: 오늘 이미 고른 건은 두고 모자란 만큼만 더 고른다
        old = staging_state()
        if old.get("date") == state["date"]:
            state["picks"] = old.get("picks", {})
    taken = {c["src"] for c in state["picks"].values()}
    n = args.n or (BACKLOG_DAILY if len(cands) > DAILY else DAILY)
    need = n - sum(1 for c in state["picks"].values() if c.get("status") != "dropped")
    picks = [c for c in attach if c["src"] not in taken] + [c for c in cands if c["src"] not in taken][: max(0, need)]
    for c in picks:
        state["picks"][f"c{len(state['picks']) + 1}"] = {**c, "status": "picked"}
    save_state(state)

    label = {0: "동 페이지 있음", 1: "같은 시군구 페이지 있음", 2: "붙을 페이지 아직 없음"}
    order = [o["label"] for o in (load_json(CASE_PRIORITY, default={}) or {}).get("order", [])] or ["문의 온 시·군", "빈 땅", "지인 공략", "나머지"]
    gu_label = {1: "동 없음 · 구 페이지 있음", 2: "동 없음 · 구 페이지 대기"}
    print((f"사진 붙이기 {len(attach)}건 · " if attach else "") + f"대상 {len(cands)}건 (이미 반영됨 {marked}건, 조건 미달 {len(skipped)}건). 새로 고른 {len(picks)}건:")
    for cid, c in state["picks"].items():
        if c.get("status") != "picked":
            continue
        r = c["region"]
        if c.get("attach"):
            print(f"  {cid}: [{c['tier']}] {r['sigungu'] or r['sido']} {r['dong']} · {c['car']} · 사진 {c['photos']}장 · 사진 붙이기 → {c['attach']}".replace("  ·", " ·"))
            continue
        lab = label[c["rank"]] if r["dong"] else gu_label[c["rank"]]
        from_score = " · 점수표" if c.get("memo_from") == "점수표" else ""
        why = order[c["place"][0]] if c.get("place") and c["place"][0] < len(order) else "나머지"
        print(f"  {cid}: [{c['tier']}] {r['sigungu'] or r['sido']} {r['dong']} · {c['car']} · 사진 {c['photos']}장 · {lab}{from_score} · {why}".replace("  ·", " ·"))
    for rel, why in skipped[:15]:
        print(f"  조건 미달: {rel} — {why}")
    if len(skipped) > 15:
        print(f"  … 조건 미달 {len(skipped) - 15}건 더")


def pick_of(cid: str) -> tuple[dict, dict]:
    state = staging_state()
    if cid not in state.get("picks", {}):
        raise SystemExit(f"{cid} 가 없습니다. 먼저 scan 을 실행하세요")
    return state, state["picks"][cid]


def cmd_prepare(args) -> None:
    ensure_pillow()
    from PIL import Image, ImageDraw, ImageOps
    state = staging_state()
    src = Path(state["src"])
    for cid, c in state.get("picks", {}).items():
        if c.get("status") != "picked":
            continue
        folder = Path(c["src"])
        assert_allowed(folder, src)
        d = STAGING / cid
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
        previews = []
        if not photo_files(folder) and video_files(folder):
            for i, im in enumerate(video_frames(video_files(folder)), 1):
                im.thumbnail((1600, 1600))
                name = f"p{i:02d}.jpg"
                Image.frombytes("RGB", im.size, im.tobytes()).save(d / name, "JPEG", quality=85)
                previews.append(name)
            c["from_video"] = True
            print(f"  {cid}: 사진이 없어 영상에서 장면 {len(previews)}장을 뽑음(앞·뒤·옆·계기판 4장을 고르고 번호판 보이는 장면은 건너뛰기)")
        for i, p in enumerate(photo_files(folder), 1):
            try:
                with Image.open(p) as im:
                    im = ImageOps.exif_transpose(im).convert("RGB")
                    im.thumbnail((1600, 1600))
                    clean = Image.frombytes("RGB", im.size, im.tobytes())
            except Exception as e:  # 열 수 없는 파일(HEIC 등)은 건너뛴다
                print(f"  {cid}: {p.name} 열 수 없음({type(e).__name__}), 건너뜀")
                continue
            name = f"p{i:02d}.jpg"
            clean.save(d / name, "JPEG", quality=85)
            previews.append(name)
        # 모아보기: 12장씩 한 장에 번호를 붙여서
        for s in range(0, len(previews), 12):
            chunk = previews[s:s + 12]
            cols, cell = 4, 360
            sheet = Image.new("RGB", (cols * cell, ((len(chunk) + cols - 1) // cols) * cell), "white")
            draw = ImageDraw.Draw(sheet)
            for j, name in enumerate(chunk):
                with Image.open(d / name) as im:
                    im.thumbnail((cell - 8, cell - 36))
                    x, y = (j % cols) * cell, (j // cols) * cell
                    sheet.paste(im, (x + 4, y + 32))
                draw.rectangle([x + 4, y + 2, x + 90, y + 28], fill="black")
                draw.text((x + 10, y + 6), name, fill="white")
            sheet.save(d / f"sheet{s // 12 + 1}.jpg", "JPEG", quality=80)
        # 걱정 후보용(2026-10-23): 원본 자료\말.txt 가 있으면 미리보기 폴더로 옮겨 둔다(Claude 는 원본을 직접 열지 않음)
        speech = folder / "자료" / "말.txt"
        if speech.exists():
            (d / "말.txt").write_text(read_text_any(speech), encoding="utf-8")
        c["previews"] = previews
        c["status"] = "prepared"
        print(f"{cid}: 미리보기 {len(previews)}장 → {d.relative_to(ROOT)} (모아보기 sheet*.jpg)")
    save_state(state)


def cmd_mask(args) -> None:
    ensure_pillow()
    from PIL import Image, ImageFilter
    state, c = pick_of(args.cid)
    d = STAGING / args.cid
    sel = load_json(d / "select.json")
    if not sel or not sel.get("photos"):
        raise SystemExit(f"{d / 'select.json'} 이 없거나 비어 있습니다")
    photos = sel["photos"]
    if len(photos) > MAX_PHOTOS:
        raise SystemExit(f"사진은 {MAX_PHOTOS}장까지입니다 (지금 {len(photos)}장)")
    out = d / "out"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    made = []
    for i, ph in enumerate(photos, 1):
        with Image.open(d / ph["file"]) as im:
            im = im.convert("RGB")
            W, H = im.size
            for box in ph.get("boxes", []):
                x1, y1, x2, y2 = (float(v) for v in box)
                if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
                    raise SystemExit(f"{ph['file']}: 좌표 {box} 가 0~1 범위의 (왼쪽, 위, 오른쪽, 아래)가 아닙니다")
                pad_x = max((x2 - x1) * 0.15, 0.02)
                pad_y = max((y2 - y1) * 0.15, 0.02)
                l, t = int(max(0, x1 - pad_x) * W), int(max(0, y1 - pad_y) * H)
                r, b = int(min(1, x2 + pad_x) * W), int(min(1, y2 + pad_y) * H)
                region = im.crop((l, t, r, b))
                small = region.resize((max(1, (r - l) // 24), max(1, (b - t) // 24)), Image.BILINEAR)
                region = small.resize(region.size, Image.NEAREST).filter(ImageFilter.GaussianBlur(6))
                im.paste(region, (l, t))
            im.thumbnail((1200, 1200))
            clean = Image.frombytes("RGB", im.size, im.tobytes())
        dst = out / f"{i}.jpg"
        clean.save(dst, "JPEG", quality=85)
        if hidden_info(dst):
            raise SystemExit(f"{dst}: 숨은 정보가 남았습니다")
        made.append(dst)
    # 확인용 모아보기
    cell = 400
    sheet = Image.new("RGB", (cell * min(3, len(made)), cell * ((len(made) + 2) // 3)), "white")
    for j, p in enumerate(made):
        with Image.open(p) as im:
            im.thumbnail((cell - 8, cell - 8))
            sheet.paste(im, ((j % 3) * cell + 4, (j // 3) * cell + 4))
    sheet.save(out / "check.jpg", "JPEG", quality=80)
    c["status"] = "masked"
    save_state(state)
    print(f"{args.cid}: 가린 사진 {len(made)}장 → {out.relative_to(ROOT)} . 한 장씩 열어 번호판·얼굴·서류가 안 보이는지 확인하세요")


def cmd_stage(args) -> None:
    state, c = pick_of(args.cid)
    if c.get("status") != "masked":
        raise SystemExit(f"{args.cid}: mask 를 먼저 하세요 (지금 상태 {c.get('status')})")
    src_folder = Path(c["src"])
    assert_allowed(src_folder, Path(state["src"]))
    # 표에 있는 칸만 읽힘(고객명·연락처 등은 버려짐). 메모.txt 가 없으면 점수표 줄. 운영자가 확인해 준 칸은 덮어쓴다
    src = Path(state["src"])
    rel = str(src_folder.relative_to(src))
    memo, origin = folder_memo(src_folder, src, load_score(src))
    if memo is None:
        raise SystemExit(f"{args.cid}: 메모.txt 도 점수표 줄도 없습니다")
    memo = apply_fix(memo, load_fixes().get(rel.replace("/", "\\")))
    r = c["region"]
    if c.get("attach"):
        stage_attach(args.cid, state, c, memo, r)
        return
    memo["지역"] = " ".join(x for x in (r["sido"], r["sigungu"], r["dong"]) if x)
    memo["차종"] = c["car"].split("년식 ", 1)[-1]
    tag = hashlib.sha1(c["src"].encode("utf-8")).hexdigest()[:6]  # 원본 폴더 이름(고객 이름이 있을 수 있음)은 쓰지 않는다
    if not memo.get("날짜"):
        memo["날짜"] = "미상"  # 날짜를 지어내지 않는다(사례 페이지에 날짜를 표시하지 않음)
    # 글 틀 v2(2026-10-23): ① 날짜 세 칸이 비면 거래 기록부에서(맞는 거래가 하나뿐일 때만)
    got, why = ledger_dates(memo, r, ledger_records())
    memo.update(got)
    score_dates(memo, origin)
    c["ledger"] = why
    # ② 걱정 후보: Claude 가 말.txt·통화 글자본을 보고 .cases_staging/cN/extra.json 에 {"걱정": "… (통화 요약)"} 을 썼으면 넣는다
    extra = load_json(STAGING / args.cid / "extra.json", default={}) or {}
    # 2026-11-17 병한님: 통화표·거래 기록부로 걱정·확인·고른쪽·이유·끝한줄·제목꼬리까지 채운다(메모에 이미 있는 칸은 그대로)
    for k in ("걱정", "확인", "고른쪽", "이유", "끝한줄", "제목꼬리"):
        if str(extra.get(k) or "").strip() and not memo.get(k):
            memo[k] = str(extra[k]).strip()
    name = f"{memo['날짜'] if memo['날짜'] != '미상' else 'nodate'}-{region_label(r).replace(' ', '-')}-{tag}"
    dest = INPUT_DIR / name
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    order = PC_MEMO_KEYS
    (dest / "메모.txt").write_text("".join(f"{k}: {memo[k]}\n" for k in order if memo.get(k)), encoding="utf-8")
    for p in sorted((STAGING / args.cid / "out").glob("[0-9]*.jpg"), key=lambda p: int(p.stem)):
        shutil.copy2(p, dest / p.name)
    if sp := spoken_file(src_folder):  # 대본은 문장 그대로 옮긴다(검사는 아래 check_folder 가 함)
        (dest / SPOKEN_NAME).write_text(read_text_any(sp).strip() + "\n", encoding="utf-8")
    info, why = check_folder(dest, load_csv_rows())
    bad = [p.name for p in photo_files(dest) if hidden_info(p)]
    if not info or bad:
        shutil.rmtree(dest)
        raise SystemExit(f"{args.cid}: 검사 실패 — {why or f'숨은 정보 남음 {bad}'}")
    c["status"], c["input"] = "staged", f"cases/input/{name}"
    c["story"] = info["body"]["story"]
    save_state(state)
    print(f"{args.cid}: {c['input']} 준비됨 ({r['sigungu'] or r['sido']} {r['dong']} · {c['car']}, 사진 {len(info['photos'])}장)".replace("  ·", " ·"))
    print(f"  {c['ledger']}")
    for line in case_story.report_lines({"story": c["story"]}):
        print(f"  {line}")


def stage_attach(cid: str, state: dict, c: dict, memo: dict, r: dict) -> None:
    """이미 만든 사례에 사진만 붙일 건: cases/input/<날짜>-<지역>-사진추가-<tag>/ 에 메모(지역·차종·붙일사례)와 가린 사진."""
    from build_cases import check_attach
    tag = hashlib.sha1(c["src"].encode("utf-8")).hexdigest()[:6]
    name = f"{date.today().isoformat()}-{region_label(r).replace(' ', '-')}-사진추가-{tag}"
    dest = INPUT_DIR / name
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    region = " ".join(x for x in (r["sido"], r["sigungu"], r["dong"]) if x)
    (dest / "메모.txt").write_text(f"지역: {region}\n차종: {memo.get('차종', '')}\n붙일사례: {c['attach']}\n", encoding="utf-8")
    for p in sorted((STAGING / cid / "out").glob("[0-9]*.jpg"), key=lambda p: int(p.stem)):
        shutil.copy2(p, dest / p.name)
    case, photos, why = check_attach(dest)
    bad = [p.name for p in photo_files(dest) if hidden_info(p)]
    if not case or bad:
        shutil.rmtree(dest)
        raise SystemExit(f"{cid}: 검사 실패 — {why or f'숨은 정보 남음 {bad}'}")
    c["status"], c["input"] = "staged", f"cases/input/{name}"
    save_state(state)
    print(f"{cid}: {c['input']} 준비됨 — 사례 {c['attach']} 에 사진 {len(photos)}장 붙일 것(지금 {len(case.get('photos') or [])}장)")


def cmd_drop(args) -> None:
    state, c = pick_of(args.cid)
    c["status"], c["drop_reason"] = "dropped", args.reason
    save_state(state)
    print(f"{args.cid}: 오늘은 쓰지 않음 — {args.reason} (원본에는 표시하지 않음)")


def cmd_mark(args) -> None:
    state = staging_state()
    src = Path(state["src"])
    for cid, c in state.get("picks", {}).items():
        if c.get("status") != "staged":
            continue
        folder = Path(c["src"])
        assert_allowed(folder, src)
        (folder / DONE_MARK).write_text(
            f"{date.today().isoformat()} 홈페이지 사례로 반영함\n저장소 위치: {c['input']}\n", encoding="utf-8")
        c["status"] = "marked"
        print(f"{cid}: {c['rel']} 에 {DONE_MARK} 만듦")
    save_state(state)


def cmd_report(args) -> None:
    state = staging_state()
    done = [c for c in state.get("picks", {}).values() if c.get("status") in ("staged", "marked")]
    items = ", ".join(f"{(c['region']['sigungu'] or c['region']['sido'])} {c['region']['dong']}".strip() + f"·{c['car']}" for c in done)
    print(f"오늘 가져온 사례 {len(done)}건: {items or '없음'}")
    for c in done:  # 글 틀 v2(2026-10-23): 사례마다 4줄
        print(f"  {region_label(c['region'])} · {c['car']}")
        for line in case_story.report_lines({"story": c.get("story") or {}}):
            print(f"    {line}")
    for cid, c in state.get("picks", {}).items():
        if c.get("status") == "dropped":
            print(f"  뺀 건 {cid}: {region_label(c['region'])} · {c['car']} — {c.get('drop_reason')}")


def cmd_score(args) -> None:
    """점수표에서 폴더 이름에 이 글자가 든 줄을 보여 준다(읽기만, SCORE_SHOW 칸만). 사례 글 보강할 때 쓴다."""
    src = Path(args.src)
    for rel, row in load_score(src).items():
        if any(w in rel for w in args.names):
            print(rel, "|", " | ".join(f"{k}: {row.get(k, '').strip()}" for k in SCORE_SHOW),
                  "| 반영됨" if (src / rel / DONE_MARK).exists() else "")


def cmd_restage(args) -> None:
    """이미 cases/input 에 올린 점수표 건을 다시 정리한다(2026-10-27): 점수표 날짜·기록부 날짜를 채우고,
    --extra JSON({"<cases/input 폴더>": {"확인": "…", "걱정": "…"}}, 표에 있는 칸만)을 넣고, 폴더 이름의 nodate 를 날짜로 바꾼다.
    원본 폴더는 폴더 이름 끝 6자(stage 의 tag)로 점수표에서 찾고 읽기만 한다."""
    src = Path(args.src)
    score = load_score(src)
    by_tag = {hashlib.sha1(str(src / rel).encode("utf-8")).hexdigest()[:6]: rel for rel in score}
    extra = load_json(Path(args.extra), default={}) if args.extra else {}
    rows, records = load_csv_rows(), ledger_records()
    for name in args.names:
        dest = INPUT_DIR / name
        rel = by_tag.get(name.rsplit("-", 1)[-1])
        if not dest.is_dir() or not rel:
            print(f"{name}: cases/input 폴더나 점수표 줄을 찾지 못함 — 건너뜀")
            continue
        assert_allowed(src / rel, src)
        memo, origin = folder_memo(src / rel, src, score)
        memo = apply_fix(memo or {}, load_fixes().get(rel))
        now = parse_memo(read_text_any(dest / "메모.txt"))
        memo.update({k: v for k, v in now.items() if v and v != "미상"})  # 지역(정식 이름)·차종 등 올린 메모가 먼저
        memo.update({k: str(v).strip() for k, v in (extra.get(name) or {}).items() if k in STORY_KEYS and str(v).strip()})
        region, why = resolve_region(memo["지역"], rows)
        if not region:
            print(f"{name}: {why} — 건너뜀")
            continue
        got, why = ledger_dates(memo, region, records)
        memo.update(got)
        score_dates(memo, origin)
        new = dest.with_name(f"{memo.get('날짜') or 'nodate'}-{region_label(region).replace(' ', '-')}-{name.rsplit('-', 1)[-1]}")
        old_text = (dest / "메모.txt").read_text(encoding="utf-8")
        (dest / "메모.txt").write_text("".join(f"{k}: {memo[k]}\n" for k in PC_MEMO_KEYS if memo.get(k)), encoding="utf-8")
        info, bad = check_folder(dest, rows)
        if not info:
            (dest / "메모.txt").write_text(old_text, encoding="utf-8")
            print(f"{name}: 검사 실패 — {bad} (되돌림)")
            continue
        if new != dest:
            dest.rename(new)
        c = {"story": info["body"]["story"], "method": info["body"]["method"], "spoken": info["spoken"]}
        d = case_story.depth(c)
        print(f"{new.name}: {'깊은' if len(d) >= case_story.DEPTH_MIN else '얇은'} 사례 (채운 칸: {'·'.join(d) or '없음'}) — {why}")
        for line in case_story.report_lines(c):
            print(f"  {line}")


BACKFILL_TRIED = ROOT / "data" / "case_backfill_tried.json"  # 얇은 사례 채우기에서 통화·기록부가 안 맞은 slug(2026-11-18)
TEXT_FIXES = ROOT / "data" / "case_text_fixes.json"


def cmd_thin(args) -> None:
    """이미 만든 얇은 사례 중 통화표·거래 기록부로 사연을 채워 볼 건(2026-11-18, 병한님 "기억 묻지 말고 통화·기록부로").
    고침 통로(data/case_text_fixes.json)에 이미 있거나 전에 안 맞은(data/case_backfill_tried.json) slug 는 뺀다.
    --since 는 통화표·기록부가 시작되는 날(그 전 사례는 맞춰 볼 자료가 없음). --tried 로 안 맞은 slug 를 적는다."""
    tried = load_json(BACKFILL_TRIED, default=[]) or []
    if args.tried:
        have = {t["slug"] for t in tried}
        today = date.today().isoformat()
        for slug in [x.strip() for x in args.tried.split(",") if x.strip()]:
            if slug not in have:
                tried.append({"slug": slug, "on": today})
        BACKFILL_TRIED.write_text(json.dumps(tried, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"안 맞음 기록 {len(tried)}건(data/case_backfill_tried.json)")
        return
    skip = {t["slug"] for t in tried} | {f.get("slug") for f in load_json(TEXT_FIXES, default=[]) or [] if isinstance(f, dict)}
    cases = load_json(ROOT / "cases" / "index.json", default=[]) or []
    todo = [c for c in cases if c.get("thin") and c.get("slug") not in skip and (c.get("date") or "") >= args.since]
    todo.sort(key=lambda c: c.get("date") or "", reverse=True)
    print(f"채워 볼 얇은 사례 {len(todo)}건(--since {args.since or '없음'}), 오늘 {min(args.n, len(todo))}건:")
    for c in todo[: args.n]:
        empty = [k for k in ("걱정", "확인", "고른쪽", "끝한줄") if not (c.get("story") or {}).get(k)]
        place = " ".join(x for x in (c.get("sigungu"), c.get("dong")) if x)
        print(f"  {c['slug']} | {c.get('date') or '날짜 없음'} | {place} | {c.get('car') or ''} | 빈 칸: {'·'.join(empty)}")


def cmd_clean(args) -> None:
    if STAGING.exists():
        shutil.rmtree(STAGING)
    print(".cases_staging 삭제함")


# ── 원본 폴더에서 멈춘 차(2026-12-02, docs/fable-2026-12-02/photo-path.md) ─────────────────────────────
# 인박스에서 원본 우선/ 폴더까지는 만들어졌는데 연식·시동이 비었거나 구를 몰라 scan 이 "조건 미달"로 건너뛰는 차는
# 어디에도 보이지 않은 채 멈춰 있었다. stuck 이 그 차를 보여 주고, deals 가 거래 기록부의 가까운 거래를(지역·차종·연식·차 상태만)
# 보여 주며, fix 가 확실한 칸만 data/case_region_fixes.json 에 적는다(원본 메모는 고치지 않는다 — 기존 고침 통로).
STUCK_DAYS = 60
STUCK_SHOW = 15  # 화면·보고 글에 보이는 줄 수(가까운 날부터). 옛 폴더가 한꺼번에 걸려도 보고가 길어지지 않게
STUCK_MARK = "## 원본 폴더에서 멈춘 차"
STUCK_MD = INPUT_DIR / "인박스-확인-필요.md"
FIX_KEYS = ("연식", "시동", "운행")  # 기록부로 채울 수 있는 칸만. 사연 칸(걱정·고른쪽 등)은 8-1·16단계 몫
FOLDER_DAY_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})_")


def folder_day(name: str, memo: dict):
    m = FOLDER_DAY_RE.match(name)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return case_story.parse_day((memo or {}).get("날짜", ""))


DEAL_DAYS = 7  # 멈춘 차와 거래 기록부의 거래를 맞출 때 날짜 창(문의일·입고일 어느 쪽이든)
DEAL_NOTES = {"open": "거래가 아직 진행 중", "ended": "거래가 안 된 차(기록부 '종료')"}


def deal_state(memo: dict, day, records: list[dict]) -> str:
    """멈춘 차의 거래가 끝났는지(2026-12-03): 차종이 맞고 지역 낱말이 하나 이상 겹치며 날짜가 DEAL_DAYS 안인 거래가 **하나뿐**일 때만
    "done"(입고·말소 끝남) / "open"(진행 중) / "ended"(거래 안 됨), 못 정하면 "". 사례는 끝난 거래만 되므로, 진행 중·안 된 차는
    병한님께 빈 칸을 묻지 않는다(끝나면 다음 날 저절로 다시 본다)."""
    import ledger_read as L
    car = car_key(memo.get("차종", ""))
    if not car or not day or not records:
        return ""
    bases = [re.sub(r"(특별자치시|특별자치도|특별시|광역시|도|시|군|구|동|읍|면)$", "", t) or t for t in (memo.get("지역") or "").split()]
    bases = [b for b in bases if len(b) >= 2]
    hits = []
    for r in records:
        have = car_key(L.car_name(r.get("차종", "")))
        if not have or not (car in have or have in car):
            continue
        ds = [date.fromisoformat(x) for x in (r.get("입고일"), r.get("날짜")) if L.is_day(x or "")]
        if not ds or min(abs((d - day).days) for d in ds) > DEAL_DAYS:
            continue
        if bases and not any(b in (r.get("지역") or "") for b in bases):
            continue
        hits.append(r)
    if len(hits) != 1:
        return ""
    r = hits[0]
    return "done" if L.arrived(r) else "ended" if r.get("거래상태") == "종료" else "open"


def stuck_rows(src: Path, days: int = STUCK_DAYS, today: date | None = None) -> list[dict]:
    """우선/ 폴더 중 scan 이 건너뛰는 최근 차. [{rel, day, seen, 지역, 차종, 연식, 시동, missing, why}]
    "최근"은 폴더 이름·메모의 날짜와 폴더가 만들어진(바뀐) 날 가운데 늦은 쪽으로 본다 — 옛 차 사진을 요즘 올려 생긴 폴더도 보이고,
    몇 해 전에 손으로 만든 폴더는 안 보이게."""
    today = today or date.today()
    rows_csv = load_csv_rows()
    fixes = load_fixes()
    score = load_score(src)
    try:
        import ledger_read as L
        records = L.records(WIKI_DIR)
    except Exception:
        records = []
    out = []
    tier_dir = src / TIERS[0]
    for folder in case_folders(tier_dir) if tier_dir.exists() else []:
        rel = str(folder.relative_to(src))
        if (folder / DONE_MARK).exists():
            continue
        fix = fixes.get(rel.replace("/", "\\"))
        if fix and fix.get("hold"):
            continue
        memo, origin = folder_memo(folder, src, score)
        memo = apply_fix(memo or {}, fix)
        if memo.get("붙일사례"):
            continue
        day = folder_day(folder.name, memo)
        try:
            made = date.fromtimestamp(folder.stat().st_mtime)
        except OSError:
            made = None
        seen = max([d for d in (day, made) if d and d <= today], default=None)
        if not seen or (today - seen).days > days:
            continue
        missing = [k for k in PC_REQUIRED if not memo.get(k)]
        if missing and all(memo.get(k) for k in ("지역", "차종", "상황", "처리", "걱정", "고른쪽")):
            missing = []
        why = ""
        if not missing:
            region, why = resolve_region((fix or {}).get("region") or memo.get("지역", ""), rows_csv)
            if region:
                body, why = compose(memo)
                if body and (photo_files(folder) or video_files(folder)):
                    continue  # 멈춘 차가 아님(scan 이 고를 수 있음)
                why = why or "사진·영상 없음"
        out.append({"rel": rel.replace("\\", "/"), "day": day.isoformat() if day else "미상", "seen": seen.isoformat(),
                    **{k: memo.get(k, "") for k in ("지역", "차종", "연식", "시동")},
                    "missing": missing, "why": ("·".join(missing) + " 없음") if missing else why,
                    "deal": deal_state(memo, day, records)})
    return sorted(out, key=lambda r: (r["seen"], r["rel"]), reverse=True)


def public_rel(rel: str) -> str:
    """저장소(공개)에 적어도 되는 폴더 이름만 돌려준다. 이름에 차번호·전화번호 꼴이 섞인 폴더(손으로 만든 옛 폴더)는 "-"."""
    tail = FOLDER_DAY_RE.sub("", rel.split("/")[-1])
    return "-" if re.search(r"\d{2,3}\s?[가-힣]\s?\d{4}|\d{3,4}-?\d{4}|\d{7,}", tail) else rel


def write_stuck(rows: list[dict]) -> None:
    """인박스-확인-필요.md 맨 아래 "원본 폴더에서 멈춘 차" 칸만 다시 쓴다(위쪽 인박스 표는 inbox_cases report 몫)."""
    before = STUCK_MD.read_text(encoding="utf-8") if STUCK_MD.exists() else ""
    waiting = [r for r in rows if r.get("deal") in DEAL_NOTES]   # 거래가 진행 중이거나 안 된 차: 묻지 않는다(2026-12-03)
    rows = [r for r in rows if r.get("deal") not in DEAL_NOTES]
    if not rows and STUCK_MARK not in before:
        return  # 적을 것도 지울 칸도 없음
    text = (before or "# 인박스 확인 필요\n").split(STUCK_MARK)[0].rstrip() + "\n"
    if rows:
        text += (f"\n{STUCK_MARK} (PC가 거래 기록부로 못 채운 것)\n\n"
                 "사진은 PC 원본 폴더까지 왔는데 아래 칸을 몰라 사례가 되지 못한 차입니다. 클로드 채팅에 그 칸만 한 줄로 알려 주시면 들어갑니다"
                 "(예: \"창동 알페온 14년 시동됨\"). 클로드는 받은 칸을 그 줄의 폴더 이름으로 `data/case_region_fixes.json` 에 적습니다.\n\n"
                 "| 날짜 | 지역 | 차종 | 모르는 것 | 폴더 |\n|---|---|---|---|---|\n"
                 + "\n".join(f"| {r['day']} | {r['지역'] or '-'} | {(r['차종'] + ' ' + r['연식']).strip() or '-'} | {r['why']} | {public_rel(r['rel'])} |"
                             for r in rows[:STUCK_SHOW]) + "\n"
                 + (f"\n그 밖에 {len(rows) - STUCK_SHOW}대 더 있음(`python scripts/pc_cases.py stuck` 으로 봄)\n" if len(rows) > STUCK_SHOW else "")
                 + (f"\n거래가 아직 진행 중이거나 안 된 차 {len(waiting)}대는 여기에 적지 않습니다(거래가 끝나면 저절로 다시 봅니다).\n" if waiting else ""))
    if text == before:
        return
    STUCK_MD.parent.mkdir(parents=True, exist_ok=True)
    STUCK_MD.write_text(text, encoding="utf-8")


def cmd_stuck(args) -> None:
    src = Path(args.src)
    if not src.exists():
        raise SystemExit(f"원본 폴더가 없습니다: {src}")
    rows = stuck_rows(src, args.days)
    print(f"멈춘 차: {len(rows)}대 (원본 우선/ 폴더, 최근 {args.days}일, scan 이 건너뛰는 것)")
    for i, r in enumerate(rows[:args.show], 1):
        print(f"  s{i}: {r['rel']} · {r['day']} · {r['지역'] or '지역 ?'} · {r['차종'] or '차종 ?'} {r['연식']} · 시동 {r['시동'] or '?'} — {r['why']}"
              + (f" · {DEAL_NOTES[r['deal']]} — 채우지 않는다" if r.get("deal") in DEAL_NOTES else ""))
    if len(rows) > args.show:
        print(f"  … 그 밖에 {len(rows) - args.show}대(가까운 날부터 {args.show}대만 보임, 더 보려면 --show N)")
    if args.write:
        write_stuck(rows)
        print(f"  ({STUCK_MD.name} 맨 아래 칸 다시 씀)")


def cmd_deals(args) -> None:
    """거래 기록부에서 그 날짜와 가까운 거래(입고일, 없으면 날짜)를 지역·차종·연식·차 상태만 보여 준다(읽기만).
    전화·차번호·이름·금액 칸은 읽지 않는다(ledger_read.FIELDS). 인박스 묶음·멈춘 차가 어느 거래인지 찾을 때 쓴다."""
    import ledger_read as L
    day = case_story.parse_day(args.day)
    if not day:
        raise SystemExit("날짜는 YYYY-MM-DD 로 적어 주세요")
    hits = []
    for r in L.records(Path(args.dir) if args.dir else WIKI_DIR):
        d = case_story.parse_day(r.get("입고일", "")) or case_story.parse_day(r.get("날짜", ""))
        if not d or abs((d - day).days) > args.days:
            continue
        car = L.car_name(r.get("차종", ""))
        if args.car and not (car and (car_key(args.car) in car_key(car) or car_key(car) in car_key(args.car))):
            continue
        hits.append((abs((d - day).days), r, car))
    print(f"가까운 거래 {len(hits)}건 ({args.day} ±{args.days}일" + (f", 차종 '{args.car}'" if args.car else "") + ")")
    for _, r, car in sorted(hits, key=lambda h: h[0]):
        state = r.get("차상태", "")
        start = {"가능": "시동됨", "불가": "시동안됨"}.get(L.start_state(state), "시동 ?")
        drive = "운행 가능" if re.search(r"운행\s*(가능|됨|O)", state) else "운행 불가" if re.search(r"운행\s*(불가|안|X)|견인", state) else "운행 ?"
        # 지역 칸에 번지·동호수·전화가 섞여 있어도 보이지 않게: 숫자가 둘 이상 이어지거나 "3-2" 꼴인 낱말은 뺀다("종로5가"는 남음)
        area = " ".join([t for t in (r.get("지역") or "").split() if not re.search(r"\d{2,}|\d-\d", t)][:4])
        print(f"  날짜 {r.get('날짜') or '-'} | 입고 {r.get('입고일') or '-'} | 지역 {area or '-'} | 차종 {car or '-'} | 연식 {L.model_year(r.get('연식', '')) or '-'}"
              f" | {start} · {drive} | {r.get('거래상태') or '-'} · " + ("끝난 거래" if L.arrived(r) else "아직 안 끝남(사례로 쓰지 않음)"))


def cmd_fix(args) -> None:
    """멈춘 차의 빈 칸을 data/case_region_fixes.json 에 적는다(원본 메모는 그대로). 확실한 값만 — 값 꼴을 검사한다."""
    src = Path(args.src)
    rel = args.rel.replace("\\", "/").strip("/")
    folder = src / rel
    if rel.split("/")[0] not in TIERS or any(blocked(p) for p in rel.split("/")) or not folder.is_dir():
        raise SystemExit(f"원본 폴더가 아닙니다: {rel}")
    memo = {}
    for kv in args.memo or []:
        k, _, v = kv.partition("=")
        k, v = k.strip(), v.strip()
        if k not in FIX_KEYS or not v:
            raise SystemExit(f"적을 수 있는 칸은 {'·'.join(FIX_KEYS)} 뿐입니다: {kv}")
        if k == "연식" and not (re.fullmatch(r"(19[89]\d|20[0-4]\d)", v) and int(v) <= date.today().year + 1):
            raise SystemExit(f"연식은 네 자리 해로 적어 주세요: {v}")
        if k == "시동":
            from build_cases import start_state
            if not start_state(v):
                raise SystemExit(f"시동은 시동됨 / 시동안됨 으로 적어 주세요: {v}")
        if k == "운행":
            from build_cases import drive_state
            if not drive_state(v):
                raise SystemExit(f"운행은 운행 가능 / 운행 불가 로 적어 주세요: {v}")
        memo[k] = v
    region = (args.region or "").strip()
    if region:
        got, why = resolve_region(region, load_csv_rows())
        if not got:
            raise SystemExit(f"지역 '{region}' — {why}")
    if not memo and not region:
        raise SystemExit("적을 것이 없습니다(--memo 칸=값 또는 --region)")
    if not args.source.strip():
        raise SystemExit("--source 에 근거(기록부 / 통화표·기록부 / 병한님)를 적어 주세요")
    fixes = load_json(REGION_FIXES, default=[]) or []
    entry = next((f for f in fixes if f["folder"].replace("\\", "/") == rel), None)
    if entry and entry.get("hold"):
        raise SystemExit(f"보류로 적혀 있는 폴더입니다(병한님 답을 기다림): {entry['hold']}")
    if not entry:
        entry = {"folder": rel}
        fixes.append(entry)
    if memo:
        entry["memo"] = {**(entry.get("memo") or {}), **memo}
    if region:
        entry["region"] = region
    stamp = f"{date.today().isoformat()} {args.source.strip()}(PC)"
    entry["confirmed"] = (entry["confirmed"] + " · " + stamp) if entry.get("confirmed") and stamp not in entry["confirmed"] else stamp
    REGION_FIXES.write_text(json.dumps(fixes, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")  # 지금 파일과 같은 들여쓰기
    print(f"적음: {rel} — " + " · ".join([f"{k} {v}" for k, v in memo.items()] + ([f"지역 {region}"] if region else [])) + f" ({stamp})")


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--src", default=SRC_DEFAULT)
    s.add_argument("--n", type=int, default=0, help="몇 건 고를지. 0(기본)이면 대상이 3건보다 많은 동안(밀림) 10건, 아니면 3건(data/case_priority.json)")
    s.add_argument("--more", action="store_true", help="오늘 고른 건은 두고, 뺀 만큼만 더 고른다")
    s.add_argument("--only", default="", help="원본 폴더 이름에 이 글자가 든 건만 고른다(쉼표로 여러 개). 운영자가 특정 건을 지정할 때만")
    s.add_argument("--no-dong", action="store_true", help="동 없이 시군구까지만 적힌 사례만 고른다(밀린 건 한꺼번에 처리할 때)")
    sub.add_parser("prepare")
    for name in ("mask", "stage"):
        sub.add_parser(name).add_argument("cid")
    d = sub.add_parser("drop")
    d.add_argument("cid")
    d.add_argument("reason")
    for name in ("mark", "report", "clean", "priority"):
        sub.add_parser(name)
    ln = sub.add_parser("ledger-near")
    ln.add_argument("names", nargs="+")
    ln.add_argument("--days", type=int, default=7)
    ln.add_argument("--dir", default="")
    rs = sub.add_parser("restage")
    rs.add_argument("names", nargs="+")
    rs.add_argument("--extra", default="")
    rs.add_argument("--src", default=SRC_DEFAULT)
    sc = sub.add_parser("score")
    sc.add_argument("names", nargs="+")
    sc.add_argument("--src", default=SRC_DEFAULT)
    th = sub.add_parser("thin")
    th.add_argument("--n", type=int, default=5)
    th.add_argument("--since", default="", help="통화표·기록부가 시작되는 날 YYYY-MM-DD(그 전 사례는 뺌)")
    th.add_argument("--tried", default="", help="통화·기록부가 안 맞은 slug(쉼표로 여러 개)를 적고 끝냄")
    sub.add_parser("ledger").add_argument("--dir", default="", help="거래 기록부 폴더(기본: 저장소 옆 병한-업무위키\\폐차\\거래기록)")
    st = sub.add_parser("stuck", help="원본 우선/ 폴더에서 연식·시동·구를 몰라 멈춘 최근 차")
    st.add_argument("--src", default=SRC_DEFAULT)
    st.add_argument("--days", type=int, default=STUCK_DAYS)
    st.add_argument("--show", type=int, default=STUCK_SHOW, help="보여 줄 줄 수(가까운 날부터)")
    st.add_argument("--write", action="store_true", help="인박스-확인-필요.md 맨 아래 칸에 남은 차를 적는다")
    dl = sub.add_parser("deals", help="거래 기록부에서 그 날짜와 가까운 거래(지역·차종·연식·차 상태만)")
    dl.add_argument("day")
    dl.add_argument("--days", type=int, default=3)
    dl.add_argument("--car", default="")
    dl.add_argument("--dir", default="")
    fx = sub.add_parser("fix", help="멈춘 차의 빈 칸(연식·시동·운행)·지역을 고침 파일에 적는다")
    fx.add_argument("rel", help="stuck 이 보여 준 폴더(예: 우선/20261128_창동_알페온_일반폐차)")
    fx.add_argument("--memo", action="append", help="칸=값 (연식=2014, 시동=시동됨, 운행=운행 가능)")
    fx.add_argument("--region", default="", help="구까지 확인된 지역(예: 서울특별시 도봉구 창동)")
    fx.add_argument("--source", required=True, help="근거: 기록부 / 통화표·기록부 / 병한님")
    fx.add_argument("--src", default=SRC_DEFAULT)
    args = ap.parse_args()
    {"scan": cmd_scan, "prepare": cmd_prepare, "mask": cmd_mask, "stage": cmd_stage, "drop": cmd_drop,
     "mark": cmd_mark, "report": cmd_report, "clean": cmd_clean, "ledger": cmd_ledger, "score": cmd_score, "restage": cmd_restage, "ledger-near": cmd_ledger_near, "priority": cmd_priority, "thin": cmd_thin,
     "stuck": cmd_stuck, "deals": cmd_deals, "fix": cmd_fix}[args.cmd](args)


if __name__ == "__main__":
    main()
