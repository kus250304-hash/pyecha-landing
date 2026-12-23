"""
고장 점검 계산(2026-12-01, 클로드 예약 작업 "폐차 고장 점검 (아침·저녁)" 2차 판이 부른다).

왜: 1차 판(11/17) 지시문은 PC 폴더를 원격 기기 도구로 직접 읽으려 했는데, 그 예약 작업은 클라우드에서 돌아 PC 폴더를
읽을 수 없었다. 그래서 11/28 무렵부터 날마다 "⚠ 고장 1건: PC 폴더 못 읽음" 가짜 경보가 떴다(PC 작업은 실제로 정상).
11/24 설계(CLAUDE.md "고장 점검·PC 상태 기록")대로, PC 쪽은 PC가 저장소에 올리는 data/pc_health.json 으로만 보고,
문의가 들어오는 길과 검색 노출을 먼저 본다. 계산은 이 스크립트가 하고, 예약 작업은 결과를 캘린더에 옮기기만 한다
(말로 된 지시문이 숫자를 세다 틀리는 일을 막으려는 것).

사용법
  python3 scripts/fault_check.py                      지금 시각(한국) 기준 고장 목록
  python3 scripts/fault_check.py --now 2026-12-01T17:12   시각을 정해서(시험용)
  python3 scripts/fault_check.py --json               결과를 json 한 덩어리로
  python3 scripts/fault_check.py --no-deploy          배포 확인(실제 사이트 견주기)을 건너뜀(시험용)

볼 것(순서 = 중요한 순서, 11/24 병한님 "본질은 문의·전환, 노출 조심")
  1. 사이트 배포   사이트 파일을 바꾼 최신 커밋의 파일을 실제 주소(pyecha119.com)에서 받아 견줘 다르면 고장
                   (반영 30분 안은 "배포 기다리는 중"으로 정상). gh 가 되면 check-runs 의 deploy 실패도 고장.
                   2026-12-11: 클라우드 예약 작업에는 저장소 GitHub 접근이 없어 gh api 만으로는 늘 "못 읽음"이었음
                   2026-12-13(병한님 "2"): 클라우드는 pyecha119.com 도 프록시에서 막혀(이 세션의 네트워크 설정) 위 둘 다 못 봄.
                   그때는 PC 낮 작업(pc_health.py, "폐차 사례 가져오기" 2-5)이 같은 방법으로 견줘 data/pc_health.json 의
                   "deploy" 칸에 적은 결과를 쓴다(오늘·어제 것만 — 아침 점검은 어제 낮 기준, 그 뒤 반영은 다음 PC 낮 작업이 봄).
                   PC 기록 자체가 오래됐으면 7번 "PC 상태 기록이 안 옴"이 알리므로 배포 줄은 따로 세지 않는다
  2. 네이버 방문   data/ga4_daily.json 의 네이버 휴대폰 검색(m.search.naver.com) 방문 7일 하루 평균이
                   8 아래거나 그 앞 7일의 60% 아래면 고장(구멍 날은 빼고 나눔 — ga4_daily.naver_mobile_avg 와 같은 규칙)
  2-1. 지역별 끊김 구·시군·시·도 쪽마다 네이버에서 들어온 방문(ga4_daily.json 의 landing)을 따로 봐서, 앞 4주 8번 이상이던 쪽이
                   최근 2주 0 이 되고 막 끊긴(사흘 안) 곳이면 고장(2026-12-23, scripts/naver_page_watch.py — 이미 알린 곳은 ACK)
  3. 구글 색인     커밋 제목 "GSC index check (날짜): … indexed A/B" 의 A 가 7일 전보다 10 넘게 줄면 고장,
                   이 커밋이 3일 넘게 없으면 고장
  4. 랜딩 생성     오늘 "Add N region pages (오늘)" 커밋이 없으면 고장("Add 0" 도 정상 — 동 0장은 11/11 결정).
                   아침 7시 전에는 어제 것을 본다(2026-12-24, 딱지가 새벽에도 이 계산을 부름)
  5. 낮 12시 PC    오후 1시가 지났으면 오늘, 아니면 어제 날짜의 "GA4 sources (날짜)" 나 "GSC index check (날짜)" 커밋이 없으면 고장
  6. 낮 1시 40분 PC 오후 2시 30분이 지났으면 오늘, 아니면 어제 날짜의 "Log landing inquiries (날짜)" 커밋이 없으면 고장
  7. PC 상태 기록  data/pc_health.json 의 written 이 오늘·어제가 아니면 고장. mode 가 "alert" 일 때만 problems 줄도 고장
                   (mode "observe" 동안은 기준이 실제 PC 와 맞는지 보는 기간이라 세지 않음 — pc_health.py 맨 위)
  7-1. 폼 문의 기록 GA4 폼 전송은 있는데(7일 5번 이상) data/form_inquiries.json 기록이 그 절반도 안 되면 고장(2026-12-24, form_inquiries.gap_check)
  7-2. 주간 검색어  data/gsc_queries.json 의 updated 가 9일 넘게 오래되면 고장(2026-12-24)
  8. 관청 소식 장부 data/region_news.json 의 "갱신" 날짜가 7일 넘게 안 바뀌면 고장(매일 루틴 8-4 가 날마다 채우고 갱신을 고침,
                   2026-12-11 병한님 상자). 파일이 아직 없으면 넘어감
  예약 작업 실패는 예약 작업 쪽(list_triggers)이 본다.

- 읽기만 한다. 파일을 쓰지 않는다. 손님 이름·전화·차번호·금액은 읽지도 쓰지도 않는다.
- 저장소 목록(git log)은 이 스크립트가 있는 저장소에서 읽는다. 예약 작업은 매번 새로 받은 저장소에서 돌린다
  (WebFetch 로 GitHub 를 읽으면 옛 사본이 돌아와 2026-11-18~23 가짜 고장이 떴음).
- 무엇을 확인하지 못하면 "확인 못 함" 줄로 고장 목록에 넣는다(조용히 넘어가지 않음).
- 종료 코드는 늘 0 이다.
"""
import argparse
import json
import os
import re
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
REPO = "kus250304-hash/pyecha-landing"
WEEK = "월화수목금토일"

NAVER_MOBILE = "m.search.naver.com / referral"   # ga4_daily.NAVER_MOBILE 과 같은 글자
NAVER_ALERT = 8          # 7일 하루 평균이 이 아래면 고장(docs/current-rules.md 안전장치)
NAVER_DROP = 0.6         # 그 앞 7일의 이 비율 아래면 고장
GSC_DROP = 10            # 색인 수가 7일 전보다 이만큼 넘게 줄면 고장
GSC_STALE_DAYS = 3       # 색인 확인 커밋이 이 날 수보다 오래 없으면 고장
GA4_STALE_DAYS = 3       # GA4 자료의 마지막 날이 이보다 오래되면 네이버 방문은 "확인 못 함"(5번이 같이 뜸)
NEWS_STALE_DAYS = 7      # 관청 소식 장부 "갱신"이 이보다 오래되면 고장(2026-12-11)
QUERIES_STALE_DAYS = 9   # 주간 검색어 자료(일요일 밤 PC 작업)가 이보다 오래되면 고장(2026-12-24, 4주 가운데 2주를 건너뜀)

GSC_RE = re.compile(r"GSC index check \((\d{4}-\d{2}-\d{2})\).*?indexed (\d+)/(\d+)")


def mmdd(d: str | date) -> str:
    x = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{x.month}/{x.day}({WEEK[x.weekday()]})"


def hm(when: str) -> str:
    """'2026-11-30 12:26' → '11/30 12:26'."""
    return f"{int(when[5:7])}/{int(when[8:10])} {when[11:]}" if len(when) >= 16 else when


def git_log(n: int = 600) -> list[tuple[str, str]]:
    """(한국 시각 'YYYY-MM-DD HH:MM', 커밋 첫 줄) 목록, 최신부터."""
    out = subprocess.run(
        ["git", "-C", str(ROOT), "log", f"-{n}", "--date=format-local:%Y-%m-%d %H:%M", "--format=%ad\t%s"],
        capture_output=True, text=True, env={**os.environ, "TZ": "Asia/Seoul"}, timeout=60)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip()[:200])
    rows = []
    for line in out.stdout.splitlines():
        when, _, subj = line.partition("\t")
        rows.append((when, subj))
    return rows


def first(rows, pred):
    """조건에 맞는 가장 최신 커밋 (시각, 제목) 또는 None."""
    return next(((w, s) for w, s in rows if pred(s)), None)


SITE = "https://pyecha119.com"
# 실제 사이트에 그대로 올라가는 것들(바뀌면 배포가 일어나는 곳). .md 는 GitHub Pages 가 html 로 바꿔 내므로 견주지 않는다.
SERVED = ["index.html", "thanks.html", "privacy.html", "rss.xml", "robots.txt", "sitemap.xml", "sitemap-*.xml",
          "pages", "gu", "si", "guide", "cases", "og", "blog-img", ":(exclude)cases/input"]
DEPLOY_GRACE_MIN = 30    # 최신 반영 뒤 이 분 수 안에는 사이트가 옛 판이어도 "배포 기다리는 중"으로 본다
LIVE_MAX_BYTES = 3_000_000


def _git(*args: str, binary: bool = False, timeout: int = 60):
    out = subprocess.run(["git", "-C", str(ROOT), "-c", "core.quotepath=off", *args], capture_output=True, timeout=timeout)
    if out.returncode != 0:
        raise RuntimeError((out.stderr or b"").decode("utf-8", "replace").strip()[:200])
    return out.stdout if binary else out.stdout.decode("utf-8", "replace")


def latest_served(ref: str = "HEAD") -> tuple[str, datetime] | None:
    """사이트에 올라가는 파일을 바꾼 가장 최신 커밋 (sha, 한국 시각). 없으면 None."""
    line = _git("log", "-1", "--format=%H%x09%ct", ref, "--", *SERVED).strip()
    if not line:
        return None
    sha, ct = line.split("\t")
    return sha, datetime.fromtimestamp(int(ct), KST)


def check_live(now: datetime, ref: str = "HEAD") -> tuple[str, str]:
    """실제 사이트(pyecha119.com)가 저장소의 최신 반영과 같은지 본다. (상태, 설명). 상태: ok | wait | fault | unknown.

    2026-12-11: 고장 점검 예약 작업(클라우드)에는 이 저장소의 GitHub 접근이 붙어 있지 않아 gh api 가 늘 막혔다
    ("GitHub access to this repository is not enabled for this session", 12/1 2차 판부터). 그래서 GitHub API 없이,
    사이트에 올라가는 파일을 바꾼 가장 최신 커밋의 파일 하나를 실제 주소에서 받아(캐시를 피하려고 ?v= 꼬리) 바이트로 견준다.
    2026-12-13: 클라우드에서는 이 주소도 막혀 있어, PC 낮 작업(pc_health.py)이 같은 함수를 ref="origin/main" 으로 부른다.
    """
    import urllib.error
    import urllib.parse
    import urllib.request
    try:
        hit = latest_served(ref)
        if not hit:
            return "unknown", "사이트 파일을 바꾼 커밋을 못 찾음"
        sha, when = hit
        names = _git("diff-tree", "-z", "--no-commit-id", "-r", "-m", "--first-parent", "--name-only", "--diff-filter=AM",
                     sha, "--", *SERVED).split("\0")
    except Exception as e:
        return "unknown", f"저장소에서 최신 반영을 못 읽음({type(e).__name__})"
    names = [n.strip() for n in names if n.strip()]
    rank = lambda n: (0 if n == "rss.xml" else 1 if n.startswith("sitemap") else 2 if n.endswith((".html", ".xml")) else 3)  # noqa: E731
    names.sort(key=rank)
    age_min = (now - when).total_seconds() / 60
    stamp = f"{when.month}/{when.day} {when:%H:%M}"
    tried = 0
    for name in names[:5]:
        try:
            want = _git("show", f"{sha}:{name}", binary=True)
        except Exception:
            continue
        if len(want) > LIVE_MAX_BYTES:
            continue
        url = f"{SITE}/{urllib.parse.quote(name)}?v={sha[:10]}"
        req = urllib.request.Request(url, headers={"User-Agent": "pyecha119-fault-check", "Cache-Control": "no-cache"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                got = r.read()
        except urllib.error.HTTPError as e:
            got = None
            err = f"HTTP {e.code}"
        except Exception as e:
            return "unknown", f"실제 사이트를 못 받음({type(e).__name__}: {str(e)[:80]})"
        tried += 1
        if got == want:
            return "ok", f"실제 사이트 = 최신 반영 {stamp}"
        if age_min < DEPLOY_GRACE_MIN:
            return "wait", f"최신 반영 {stamp} 배포 기다리는 중"
        why = err if got is None else "내용 다름"
        return "fault", f"실제 사이트가 최신 반영 {stamp} 과 다름({name} {why})"
    if not tried:
        return "unknown", f"최신 반영 {stamp} 에서 견줄 파일을 못 고름"
    return "unknown", "견주기 실패"


def check_runs_gh() -> tuple[str, str]:
    """GitHub check-runs 의 deploy(gh 가 로그인돼 있고 저장소 접근이 있을 때만 됨 — 클라우드 예약 작업에서는 막힘)."""
    try:
        sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True,
                             timeout=20).stdout.strip()
        out = subprocess.run(["gh", "api", f"repos/{REPO}/commits/{sha}/check-runs",
                              "--jq", '[.check_runs[] | select(.name=="deploy") | {status, conclusion, completed_at}]'],
                             capture_output=True, text=True, timeout=60)
        if out.returncode != 0:
            return "unknown", "gh api 막힘"
        runs = json.loads(out.stdout or "[]")
    except Exception as e:  # gh 가 없거나 시간 초과
        return "unknown", f"gh 없음({type(e).__name__})"
    if not runs:
        return "ok", "최신 반영의 배포가 아직 시작 전"
    r = runs[0]
    if r.get("status") != "completed":
        return "ok", "최신 반영 배포 진행 중"
    when = ""
    if r.get("completed_at"):
        t = datetime.fromisoformat(r["completed_at"].replace("Z", "+00:00")).astimezone(KST)
        when = f"{t.month}/{t.day} {t:%H:%M}"
    if r.get("conclusion") == "success":
        return "ok", f"배포 성공 {when}"
    return "fault", f"최신 반영의 사이트 배포가 실패({r.get('conclusion')}, {when})"


PC_DEPLOY_DAYS = 1   # PC 기록의 배포 확인은 오늘·어제 것만 쓴다(7번 PC 상태 기록과 같은 기준)


def pc_deploy(rec: dict | None, latest: tuple[str, datetime] | None, now: datetime) -> tuple[str, str]:
    """PC 낮 작업이 data/pc_health.json "deploy" 칸에 적은 배포 확인으로 판단한다(2026-12-13 병한님 "2").
    (상태, 설명). 상태: ok | fault | unknown | stale(PC 기록이 오래됨 — 7번이 알림)."""
    if not rec or not rec.get("checked"):
        return "unknown", "PC 기록에 배포 확인 칸이 아직 없음(PC 낮 작업이 새 판으로 한 번 돌면 생김)"
    try:
        t = datetime.fromisoformat(rec["checked"]).astimezone(KST)
    except (TypeError, ValueError):
        return "unknown", "PC 배포 확인 시각을 못 읽음"
    stamp = f"{t.month}/{t.day} {t:%H:%M}"
    if t.date() < now.date() - timedelta(days=PC_DEPLOY_DAYS):
        return "stale", f"PC 배포 확인이 {stamp} 것뿐"
    newer = ""
    c = rec.get("commit") or ""
    if latest and c and latest[0][:len(c)] != c and latest[1] > t:
        w = latest[1]   # PC 가 본 뒤에 사이트 파일이 또 바뀜 — 그 반영은 다음 PC 낮 작업이 본다
        newer = f" · 그 뒤 반영 {w.month}/{w.day} {w:%H:%M} 은 다음 PC 낮 작업이 봄"
    st, msg = rec.get("state"), rec.get("msg") or ""
    if st in ("ok", "wait"):
        return "ok", f"PC 확인 {stamp}: {msg}{newer}"
    if st == "fault":
        return "fault", f"PC 확인 {stamp}: {msg}" + (" — 그 뒤 반영으로 풀렸을 수 있음" if newer else "")
    return "unknown", f"PC 확인 {stamp}: {msg or '못 봄'}"


def check_deploy(now: datetime) -> tuple[str, str]:
    """(상태, 설명). 상태: ok | fault | unknown | stale. 실제 사이트 견주기가 먼저, gh 는 덧붙임, 둘 다 못 보면 PC 기록."""
    st, msg = check_live(now)
    if st == "ok":
        return "ok", msg
    gst, gmsg = check_runs_gh()
    if gst == "fault":
        return "fault", gmsg
    if st == "wait":
        return "ok", msg
    if st == "fault":
        return "fault", msg
    if gst == "ok":
        return "ok", gmsg
    # 2026-12-13: 클라우드 예약 작업은 사이트 주소도 GitHub 기록도 막혀 있다 → PC 낮 작업이 본 결과
    try:
        rec = json.loads((ROOT / "data" / "pc_health.json").read_text(encoding="utf-8")).get("deploy")
    except Exception:
        rec = None
    try:
        latest = latest_served()
    except Exception:
        latest = None
    pst, pmsg = pc_deploy(rec, latest, now)
    if pst in ("ok", "fault", "stale"):
        return pst, pmsg
    return "unknown", f"배포 상태를 못 읽음 — {msg} · {gmsg} · {pmsg}"


def naver_avg(days: dict, last: date, n: int = 7):
    """ga4_daily.naver_mobile_avg 와 같은 규칙: last 까지 n 일, 구멍 날(세션 0 + 출처 없음) 빼고 하루 평균. 모자라면 None."""
    ks = [(last - timedelta(days=i)).isoformat() for i in range(n)]
    if any(k not in days for k in ks):
        return None
    hole = lambda d: not d.get("sources") and not (d.get("totals") or {}).get("sessions")  # noqa: E731
    good = [k for k in ks if not hole(days[k])]
    if len(good) < n - 2:
        return None
    return sum(s["sessions"] for k in good for s in days[k].get("sources", []) if s["source"] == NAVER_MOBILE) / len(good)


def run(now: datetime, deploy: bool = True) -> dict:
    today = now.date()
    morning = now.hour < 12

    def due_day(hh: int, mm: int) -> date:
        """그 작업이 끝났어야 할 시각(여유 포함)이 지났으면 오늘, 아니면 어제 것을 본다(낮 12~2시에 돌려도 가짜 고장이 안 나게)."""
        return today if (now.hour, now.minute) >= (hh, mm) else today - timedelta(days=1)

    noon_day = due_day(13, 0)     # 낮 12시 10분 무렵 PC 작업(커밋은 12시 20~50분에 옴)
    case_day = due_day(14, 30)    # 낮 1시 40분 PC 작업(커밋은 1시 40분~2시에 옴)
    faults, seen = [], []

    def fault(what: str, since: str, todo: str):
        faults.append(f"{what} — {since} — {todo}")

    # 1. 사이트 배포
    if deploy:
        st, msg = check_deploy(now)
        if st == "fault":
            fault("사이트 배포 실패", msg, "클로드가 볼게요")
        elif st == "unknown":
            fault("확인 못 함: 사이트 배포", msg, "클로드가 볼게요")
        elif st == "stale":   # PC 기록이 오래됨 — 7번 "PC 상태 기록이 안 옴"이 알리므로 두 번 세지 않는다
            seen.append(f"사이트 배포(클라우드에서는 못 봄, {msg} — PC 상태 기록 줄로 알림)")
        else:
            seen.append(f"사이트 배포({msg})")

    # 2. 네이버 방문
    try:
        days = json.loads((ROOT / "data" / "ga4_daily.json").read_text(encoding="utf-8"))["days"]
        keys = sorted(k for k in days if k < today.isoformat())
        last = date.fromisoformat(keys[-1]) if keys else None
        if not last or (today - last).days > GA4_STALE_DAYS:
            fault("확인 못 함: 네이버 방문", f"GA4 자료 마지막 날 {mmdd(last) if last else '없음'}", "클로드가 볼게요")
        else:
            a, b = naver_avg(days, last), naver_avg(days, last - timedelta(days=7))
            if a is None:
                fault("확인 못 함: 네이버 방문", f"{mmdd(last)}까지 7일 GA4 자료에 빈 날이 많음", "클로드가 볼게요")
            elif a < NAVER_ALERT or (b and a < NAVER_DROP * b):
                fault("네이버 휴대폰 검색 방문 급감",
                      f"{mmdd(last)}까지 7일 하루 {a:.1f}" + (f"(그 앞 7일 {b:.1f})" if b else ""),
                      "클로드가 볼게요(검색 노출이 떨어졌는지 클로드 채팅에서 같이 보기)")
            else:
                seen.append(f"네이버 휴대폰 방문 7일 하루 {a:.1f}" + (f"(그 앞 7일 {b:.1f})" if b else ""))
    except Exception as e:
        fault("확인 못 함: 네이버 방문", f"GA4 자료를 못 읽음({type(e).__name__})", "클로드가 볼게요")

    # 2-1. 지역별 네이버 방문 끊김(2026-12-23 병한님 "우리 게 어디 있는지도 봐야지"): 전체 방문은 그대로인데 한 지역만
    #      빠지는 일(12월 강릉시)을 잡는다. 뚜렷하고(앞 4주 8번 이상 → 최근 2주 0) 막 끊겼고 아직 안 알린 곳만 고장으로 센다.
    #      새 검사라 못 읽었을 때는 고장으로 세지 않고 "정상으로 본 것"에 적는다(가짜 경보를 만들지 않으려고).
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import naver_page_watch as npw
        d2 = json.loads((ROOT / "data" / "ga4_daily.json").read_text(encoding="utf-8"))["days"]
        k2 = sorted(k for k in d2 if k < today.isoformat())
        w = npw.watch(d2, date.fromisoformat(k2[-1])) if k2 else None
        if w is None:
            seen.append("지역별 네이버 방문(자료가 모자라 판단 안 함)")
        else:
            fresh = [x for x in w["lost"] if x["strong"] and x["new"] and not x["ack"]]
            if fresh:
                fault("네이버 방문이 끊긴 구·시군 쪽",
                      " · ".join(f"{x['name']}(앞 4주 {x['prev']}번 → 최근 2주 0, 마지막 {mmdd(x['last_seen'])})" for x in fresh[:5]),
                      "클로드 채팅에 이 줄을 붙여 주세요(휴대폰 검색·서치어드바이저로 같이 확인)")
            else:
                seen.append(f"지역별 네이버 방문(끊긴 곳 {len(w['lost'])}, 새로 끊긴 뚜렷한 곳 없음)")
    except Exception as e:
        seen.append(f"지역별 네이버 방문(못 봄: {type(e).__name__})")

    try:
        rows = git_log()
    except Exception as e:
        fault("확인 못 함: 저장소 목록", f"git log 실패({e})", "클로드가 볼게요")
        rows = None

    if rows is not None:
        # 3. 구글 색인
        recs = []
        for w, s in rows:
            if m := GSC_RE.search(s):
                recs.append((date.fromisoformat(m.group(1)), int(m.group(2)), int(m.group(3))))
        if not recs:
            fault("구글 색인 확인 기록 없음", "최근 커밋에 'GSC index check' 가 없음", "클로드가 볼게요")
        else:
            d0, a0, b0 = recs[0]
            if (today - d0).days > GSC_STALE_DAYS:
                fault("구글 색인 확인이 멈춤", f"마지막 {mmdd(d0)}", "클로드가 볼게요(PC 낮 12시 작업)")
            old = [r for r in recs if r[0] <= d0 - timedelta(days=7)]
            if old and a0 < old[0][1] - GSC_DROP:
                fault("구글 색인 수 급감", f"{mmdd(old[0][0])} {old[0][1]} → {mmdd(d0)} {a0}", "클로드가 볼게요")
            else:
                seen.append(f"구글 색인 {a0}/{b0}({mmdd(d0)})" + (f", 7일 전 {old[0][1]}" if old else ""))

        # 4. 랜딩 생성(매일 아침 6시 2분). 2026-12-24: 아침 7시 전에는 어제 것을 본다 — PC 화면 딱지(todo.py)가 하루 종일
        #    이 계산을 부르는데, 새벽에는 오늘 루틴이 아직 안 돌아 날마다 가짜 고장이 떴다(점검 예약은 7시 12분이라 그대로)
        t = due_day(7, 0).isoformat()
        hit = first(rows, lambda s: re.match(rf"Add \d+ region pages \({t}\)", s))
        if hit:
            seen.append(f"랜딩 생성({hit[0][11:]})")
        else:
            prev = first(rows, lambda s: re.match(r"Add \d+ region pages \(", s))
            fault("랜딩 생성 커밋 없음", f"마지막 {hm(prev[0]) if prev else '없음'}", "클로드가 볼게요(매일 아침 루틴)")

        # 5. 낮 12시 PC 작업(구글 색인 확인 + GA4)
        p = noon_day.isoformat()
        hit = first(rows, lambda s: s.startswith((f"GA4 sources ({p})", f"GSC index check ({p})")))
        if hit:
            seen.append(f"낮 12시 PC 작업({hm(hit[0])})")
        else:
            prev = first(rows, lambda s: s.startswith(("GA4 sources (", "GSC index check (")))
            fault(f"낮 12시 PC 작업 안 돎({mmdd(noon_day)})", f"마지막 {hm(prev[0]) if prev else '없음'}",
                  "병한님: PC가 켜져 있고 클로드 앱이 열려 있었는지")

        # 6. 낮 1시 40분 PC 작업(사례 가져오기)
        p = case_day.isoformat()
        hit = first(rows, lambda s: s.startswith(f"Log landing inquiries ({p})"))
        if hit:
            seen.append(f"낮 1시 40분 PC 작업({hm(hit[0])})")
        else:
            prev = first(rows, lambda s: s.startswith("Log landing inquiries ("))
            fault(f"낮 1시 40분 PC 작업 안 돎({mmdd(case_day)})", f"마지막 {hm(prev[0]) if prev else '없음'}",
                  "병한님: PC가 켜져 있고 클로드 앱이 열려 있었는지")

    # 7. PC 상태 기록
    try:
        h = json.loads((ROOT / "data" / "pc_health.json").read_text(encoding="utf-8"))
        written = datetime.fromisoformat(h["written"])
        wd = written.astimezone(KST).date()
        mode = h.get("mode", "observe")
        if wd not in (today, today - timedelta(days=1)):
            fault("PC 상태 기록이 안 옴", f"마지막 {written.astimezone(KST):%m/%d %H:%M}",
                  "병한님: PC가 켜져 있고 클로드 앱이 열려 있었는지")
        elif mode == "alert" and h.get("problems"):
            for line in h["problems"]:
                faults.append(f"PC: {line}")
        else:
            note = f"PC 상태 기록({written.astimezone(KST):%m/%d %H:%M}"
            note += ", 관찰 기간이라 PC 이상 줄은 세지 않음)" if mode != "alert" else ")"
            seen.append(note)
    except Exception as e:
        fault("확인 못 함: PC 상태 기록", f"data/pc_health.json 을 못 읽음({type(e).__name__})", "클로드가 볼게요")

    # 7-1. 폼 문의 기록이 비었는지(2026-12-24): 사이트 폼 전송(GA4)은 있는데 거래 기록부에서 나오는 기록이 그 절반도 안 되면
    # PC "캘린더→기록부"가 멈춘 것이다. 12/8~12/23 열엿새 동안 이것을 보는 눈이 없었다(PC 상태 기록은 보고 파일이 있는지만 봄).
    try:
        import form_inquiries as FI
        gap = FI.gap_check()
        if gap is None:
            seen.append("폼 문의 기록(자료가 없어 판단 안 함)")
        elif gap["empty"]:
            fault("폼 문의 기록이 비어 있음",
                  f"{mmdd(gap['start'])}~{mmdd(gap['end'])} 사이트 폼 전송 {gap['sent']}번(GA4)인데 기록 {gap['rows']}건"
                  f"(마지막 기록 {mmdd(gap['last_row']) if gap['last_row'] else '없음'})",
                  "클로드 채팅에 이 줄을 붙여 주세요(PC 거래 기록부 작업이 멈췄는지 봄)")
        else:
            seen.append(f"폼 문의 기록(7일 {gap['rows']}건 · 폼 전송 {gap['sent']}번)")
    except Exception as e:  # noqa: BLE001 — 이 칸 때문에 점검이 멈추면 안 된다
        seen.append(f"폼 문의 기록(못 봄: {type(e).__name__})")

    # 7-2. 주간 검색어 자료(2026-12-24): PC 클로드 앱 "폐차_검색어_주간"(일요일 밤 8시)이 12/6·12/20 두 번 건너뛰었는데 알림이 없었다
    try:
        up = json.loads((ROOT / "data" / "gsc_queries.json").read_text(encoding="utf-8")).get("updated") or ""
        last = date.fromisoformat(up[:10]) if up else None
        if not last or (today - last).days > QUERIES_STALE_DAYS:
            fault("주간 검색어 자료가 오래됨", f"마지막 {mmdd(last) if last else '없음'}",
                  "병한님: PC 클로드 앱 → 예약됨 → '폐차_검색어_주간' → 지금 실행")
        else:
            seen.append(f"주간 검색어 자료({mmdd(last)})")
    except Exception as e:  # noqa: BLE001
        seen.append(f"주간 검색어 자료(못 봄: {type(e).__name__})")

    # 8. 관청 소식 장부(2026-12-11): 매일 루틴 8-4 가 채우며 "갱신"을 고침
    news = ROOT / "data" / "region_news.json"
    if news.exists():
        try:
            up = json.loads(news.read_text(encoding="utf-8")).get("갱신") or ""
            last = date.fromisoformat(up) if up else None
            if not last or (today - last).days > NEWS_STALE_DAYS:
                fault("관청 소식 장부가 멈춤", f"마지막 갱신 {mmdd(last) if last else '없음'}", "클로드가 볼게요(매일 아침 루틴 8-4)")
            else:
                seen.append(f"관청 소식 장부({mmdd(last)})")
        except Exception as e:
            fault("확인 못 함: 관청 소식 장부", f"data/region_news.json 을 못 읽음({type(e).__name__})", "클로드가 볼게요")

    return {"now": now.strftime("%Y-%m-%d %H:%M"), "edition": "아침 판" if morning else "저녁 판",
            "faults": faults, "seen": seen}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--now", help="한국 시각 YYYY-MM-DDTHH:MM (시험용)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-deploy", action="store_true")
    a = ap.parse_args()
    now = datetime.fromisoformat(a.now).replace(tzinfo=KST) if a.now else datetime.now(KST)
    res = run(now, deploy=not a.no_deploy)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return
    print(f"{res['edition']} {res['now']} · 고장 {len(res['faults'])}건")
    for f in res["faults"]:
        print(f"- {f}")
    print("정상으로 본 것: " + " · ".join(res["seen"]))


if __name__ == "__main__":
    main()
