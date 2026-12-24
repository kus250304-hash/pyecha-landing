"""
거래 기록부에는 "입고"로 적혔지만 달력으로 보면 아직 차를 가져오지 않은 거래를 잠깐 빼 두는 목록(2026-12-24).

왜: 12/24 낮 PC 가 올린 data/recent_cars.json 에 확정만 되고 아직 입고 전인 거래 두 건이 "입고 끝"으로 들어와,
그대로 두면 다음 날 아침 빌드가 구 페이지에 "최근 ○○에서 진행한 차"로 내보낼 뻔했다(달력에는 "☐탁송·입고").
뿌리는 PC 거래 기록부 쪽(입고일 칸)이라 거기서 고쳐야 하고, 고쳐질 때까지 사이트 쪽 세 곳이 이 목록을 본다:
  - proof_blocks.recent_map()  구·동 페이지 "최근 진행한 차" 칸(그릴 때 뺌 — 자료 파일에 남아 있어도 안 나감)
  - recent_cars.build()        PC 가 자료를 다시 쓸 때 뺌
  - ledger_cases.deals()       사진 없는 사례(거래 기록부 → 사례) 대상에서 뺌

data/ledger_hold.json
  {"hold": [{"sido": "충청남도", "city": "서산시", "car": "포터", "year": "2020",
             "why": "달력 기준 아직 입고 전", "added": "2026-12-24", "until": "2027-01-07"}]}
- 맞는 기준: 시·도 + 시·군 같고, 연식이 적혀 있으면 같고, 차 이름이 서로 들어 있음(띄어쓰기·대소문자 무시).
- until(그날까지만 뺌)이 지나면 저절로 풀린다 — 실제로 입고된 뒤에도 계속 가리지 않게. 없으면 added 뒤 14일.
- 사람 세션만 고친다(루틴·PC 작업은 읽기만). 손님 이름·전화·차번호·금액은 적지 않는다.

사용법
  python3 scripts/ledger_hold.py        # 지금 걸려 있는 줄 보기
"""
import json
import re
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOLD = ROOT / "data" / "ledger_hold.json"
DEFAULT_DAYS = 14


def _norm(v) -> str:
    return re.sub(r"\s+", "", str(v or "")).lower()


def _day(v) -> date | None:
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        return None


def active(today: date | None = None) -> list[dict]:
    """아직 살아 있는(until 이 안 지난) 줄."""
    today = today or date.today()
    try:
        rows = json.loads(HOLD.read_text(encoding="utf-8")).get("hold", [])
    except (OSError, ValueError, AttributeError):
        return []
    out = []
    for h in rows:
        if not (isinstance(h, dict) and h.get("sido") and h.get("city") and _norm(h.get("car"))):
            continue
        until = _day(h.get("until")) or ((_day(h.get("added")) or today) + timedelta(days=DEFAULT_DAYS))
        if today <= until:
            out.append(h)
    return out


def held(sido: str, city: str, car: str, year: str = "", today: date | None = None) -> bool:
    """이 거래(시·도, 시·군, 차 이름, 연식)가 지금 빼 두는 목록에 있나."""
    c = _norm(car)
    if not c:
        return False
    for h in active(today):
        if h["sido"] != sido or h["city"] != city:
            continue
        if _norm(h.get("year")) and _norm(year) and _norm(h.get("year")) != _norm(year):
            continue
        hc = _norm(h["car"])
        if hc in c or c in hc:
            return True
    return False


if __name__ == "__main__":
    rows = active()
    print(f"빼 두는 거래 {len(rows)}줄")
    for h in rows:
        print(f"  - {h['sido']} {h['city']} · {h.get('year', '')} {h['car']} · {h.get('why', '')} "
              f"(넣은 날 {h.get('added', '?')}, {h.get('until', '넣은 날 + 14일')}까지)")
