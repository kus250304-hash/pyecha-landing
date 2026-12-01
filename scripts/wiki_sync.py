"""
저장소의 작업 기록을 병한-업무위키(옵시디언)로 복사한다
(2026-12-02 병한님 "작업한 것, 필요한 것이 옵시디언에 다 저장돼야 하는 것 아니야?").

업무위키는 병한님 PC 에만 있어 클라우드 세션이 직접 쓸 수 없다. 그래서 사람이 하는 세션은 그날 한 일과 지금 할 일을
저장소 docs/wiki/ 에 적고, PC 예약 작업 "폐차 사례 가져오기" 2-9 단계가 이 스크립트로 위키에 옮긴다(병한님 손 0).

  python scripts/wiki_sync.py            복사(새것·바뀐 것만)하고 한 줄 보고
  python scripts/wiki_sync.py --dry-run  무엇을 복사할지만 보임(쓰지 않음)
  python scripts/wiki_sync.py --push     복사 + data/wiki_sync.json(시각·개수·파일 이름만) 커밋·푸시  ← PC 예약 작업용

지키는 것
- 한쪽 방향(저장소 → 위키)뿐이다. 놓는 곳은 <업무위키>/마케팅/클로드문서/자동/ 하나이고, 그 폴더 밖의 위키 글은
  읽지도 고치지도 않는다.
- 그 폴더 안 글은 이 스크립트 것이라 저장소 글이 바뀌면 덮어쓴다(위키에서 고친 내용은 다음 복사 때 사라짐 → 고칠 것은 저장소에서).
- 저장소에서 지운 글을 위키에서 지우지 않는다(지우는 일은 하지 않는다).
- 복사하는 것: docs/wiki/ 아래 .md 전부 + EXTRA(늘 최신으로 볼 문서 몇 장). 저장소가 공개라서 docs/wiki/ 에는
  손님 정보·거래처 이름·금액을 적지 않는다(CLAUDE.md "작업 기록 → 옵시디언").
- 업무위키 폴더가 없으면(클라우드, 다른 PC) 아무것도 하지 않는다. 실패해도 종료 코드는 0 이다(사례 가져오기를 막지 않음).
- --push 는 복사한 글이 있을 때와, 기록이 없거나 7일 넘게 묵었을 때만 커밋한다(날마다 빈 커밋을 만들지 않게).
  커밋·푸시에 실패하면 고친 파일을 되돌려 작업 폴더를 깨끗하게 둔다.
- data/wiki_sync.json 은 손으로 고치지 않는다.
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
SRC = ROOT / "docs" / "wiki"
OUT = ROOT / "data" / "wiki_sync.json"
KST = timezone(timedelta(hours=9))
SUB = ("마케팅", "클로드문서", "자동")      # 업무위키 안에서 이 스크립트가 쓰는 폴더(이 밖은 건드리지 않는다)
EXTRA = {                                    # 저장소 문서 → 위키 파일 이름(늘 최신으로 볼 것)
    "docs/current-rules.md": "지금-규칙.md",
    "docs/changelog.md": "변경-기록.md",
    "docs/old-cases-targets.md": "옛-사진-찾을-지역.md",   # 2026-12-02: 병한님이 옛 사진을 찾을 때 PC 에서 바로 보게
}
HEARTBEAT_DAYS = 7                           # 복사한 글이 없어도 이만큼 지나면 한 번 적는다(돌고 있는지 클라우드가 보려고)
NOTE = ("> 이 글은 저장소(pyecha-landing)의 `{src}` 를 PC 작업이 자동으로 복사한 것입니다. "
        "여기서 고치면 다음 복사 때 덮어써지니, 고칠 것은 클로드에게 말해 주세요.\n\n")


def wiki_dir() -> Path:
    """업무위키 자리. scripts/pc_health.py 와 같은 값을 쓴다(PC_DOCS 환경변수로 바꿀 수 있음)."""
    import pc_health
    return pc_health.WIKI


def plan() -> list[tuple[Path, Path]]:
    """(저장소 글, 위키 폴더 안 상대 경로) 목록."""
    items = [(p, p.relative_to(SRC)) for p in sorted(SRC.rglob("*.md"))] if SRC.is_dir() else []
    items += [(ROOT / rel, Path(name)) for rel, name in EXTRA.items() if (ROOT / rel).exists()]
    return items


def body(src: Path) -> str:
    """위키에 놓을 글: 맨 위 제목 줄 바로 아래(제목이 없으면 맨 위)에 "자동으로 복사한 글" 안내 한 줄을 넣는다."""
    text = src.read_text(encoding="utf-8").replace("\r\n", "\n")
    note = NOTE.format(src=src.relative_to(ROOT).as_posix())
    head, _, rest = text.partition("\n")
    if head.startswith("# "):
        return head + "\n\n" + note + rest.lstrip("\n")
    return note + text


def sync(dry: bool = False) -> dict:
    now = datetime.now(KST).isoformat(timespec="minutes")
    wiki = wiki_dir()
    if not wiki.is_dir():
        return {"written": now, "ok": False, "why": "업무위키 폴더 없음", "total": 0, "copied": 0, "files": []}
    target = wiki.joinpath(*SUB)
    items = plan()
    copied = []
    for src, rel in items:
        dst = target / rel
        new = body(src)
        try:
            old = dst.read_text(encoding="utf-8").replace("\r\n", "\n")
        except (OSError, UnicodeDecodeError):
            old = None
        if old == new:
            continue
        copied.append(rel.as_posix())
        if not dry:
            dst.parent.mkdir(parents=True, exist_ok=True)
            with open(dst, "w", encoding="utf-8", newline="\n") as f:  # 줄바꿈을 그대로(다음 비교가 흔들리지 않게)
                f.write(new)
    return {"written": now, "ok": True, "total": len(items), "copied": len(copied), "files": copied}


def first_line(data: dict, how: str) -> str:
    if not data["ok"]:
        return f"위키 복사: 하지 않음({data['why']})"
    names = (" — " + ", ".join(data["files"][:6]) + (" …" if len(data["files"]) > 6 else "")) if data["files"] else ""
    return f"위키 복사: 대상 {data['total']}장 · 복사 {data['copied']}장{names} · {how}"


def stale() -> bool:
    """기록이 없거나 HEARTBEAT_DAYS 보다 오래됐으면 True."""
    try:
        t = datetime.fromisoformat(json.loads(OUT.read_text(encoding="utf-8"))["written"])
    except (OSError, ValueError, KeyError, TypeError):
        return True
    return datetime.now(KST) - t > timedelta(days=HEARTBEAT_DAYS)


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def push(data: dict) -> str:
    rel = OUT.relative_to(ROOT).as_posix()
    existed = bool(git("ls-files", "--", rel).stdout.strip())
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    git("add", "--", rel)
    r = git("commit", "-m", f"Wiki sync ({data['written'][:10]}): 복사 {data['copied']}장", "--", rel)
    if r.returncode:
        git("reset", "-q", "--", rel)
        if existed:
            git("checkout", "--", rel)
        else:
            OUT.unlink(missing_ok=True)
        return "커밋 실패(파일 되돌림): " + (r.stderr or r.stdout).strip()[:160]
    for _ in range(2):
        if git("push", "origin", "main").returncode == 0:
            return "푸시 " + git("rev-parse", "--short", "HEAD").stdout.strip()
        git("pull", "--rebase", "--autostash", "origin", "main")
    return "푸시 실패(커밋은 남음, 다음 푸시 때 같이 올라감)"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--push", action="store_true")
    args = ap.parse_args()
    try:
        data = sync(dry=args.dry_run)
        if args.dry_run:
            print(first_line(data, "쓰지 않음(미리 보기)"))
        elif args.push and data["ok"] and (data["copied"] or stale()):
            print(first_line(data, push(data)))
        else:
            print(first_line(data, "기록 파일은 그대로"))
    except Exception as e:  # 이 복사 때문에 사례 가져오기가 멈추면 안 된다
        print(f"위키 복사: 실패({type(e).__name__}) — 다음 실행 때 다시")
    sys.exit(0)


if __name__ == "__main__":
    main()
