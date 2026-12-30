"""
블로그 지역 글 초안 도우미 (2026-11-20, docs/blog-draft-rules.md · docs/fable-2026-11-20/blog-landing.md).

  python scripts/blog_drafts.py next [--n 3]        # 오늘 쓸 대상(깊은 사례)과 재료 — 걱정 글(A형)
  python scripts/blog_drafts.py next --photo [--n 1]  # 사진 글(B형) 대상과 재료 — 걱정 기록이 없는 사진 사례
  python scripts/blog_drafts.py next --ask [--n 2]    # 질문 글 대상과 재료 — 지역이 쉬는 중이라 글이 못 된 실제 거래(10절)
  python scripts/blog_drafts.py zoom <사진…>        # 사진을 네 조각으로 잘라 키워 봄(남의 번호판·간판 글씨 찾기)
  python scripts/blog_drafts.py check <파일…>       # 초안 검사 — "오류 0건"이어야 올린다
  python scripts/blog_drafts.py stock               # 아직 안 나간 초안 수
  python scripts/blog_drafts.py skip <slug> "<이유>"  # 이 사례는 쓰지 않음(다시 고르지 않게)

무엇을 하나
- 끝난 실제 거래 하나 = 글 하나. 대상은 cases/index.json 의 깊은 사례 가운데 걱정이 적혀 있고, 사진이 1장 이상이고,
  그 시·군 구 페이지가 있고, 아직 초안이 없는 것. 새 거래(14일 안에 붙은 사례) 먼저, 그다음 "○○폐차장" 검색량이 큰 지역 순.
- 초안은 docs/blog-drafts/YYYY-MM-DD/N_지역.md (N 은 한 자리 숫자). 업무위키 `_도구/주간꾸러미.py` 가 토요일 밤에 이 형식을 읽어
  일요일 발행판에 넣는다. 그래서 check 는 꾸러미가 글을 빼는 까닭(사진 없음·다른 글과 같은 문장 4줄 연속·소제목 뼈대 같음·금지 낱말)도 미리 본다.
- 같은 지역은 안 나간 초안이 있거나 공개한 지 REGION_GAP 일(120일, 주간꾸러미의 '같은 지역 120일' 규칙과 같게)이 안 됐으면
  고르지 않는다. 안 나간 초안이 STOCK_CAP 편이면 그날은 쓰지 않는다.
- 네이버 검색 API 는 쓰지 않는다. 공개 여부는 블로그 공개 목록(RSS)만 본다(못 읽으면 초안 날짜로 어림).

사진 글(B형, 2026-12-01 — docs/blog-draft-rules.md 8절 · docs/fable-2026-12-01/README.md)
- 걱정 글 재료(깊은 사례)가 바닥나도 글이 끊기지 않게, 사진은 있는데 걱정 기록이 없는 사례로 쓰는 둘째 글틀.
  초안 머리말의 "- 걱정 종류: 사진 글" 줄로 구분한다. 지나간 일로 쓰는 것은 그날(연·월)·지역·차·시동·운행·사진에 보이는 것뿐이고,
  가운데는 PHOTO_TOPICS 의 주제 하나, "많이 물으시는 것"은 data/faq_pool.json 의 실제 통화 질문이다.
- 지역 규칙·한도는 걱정 글과 같이 쓴다(같은 지역 120일, 모두 합쳐 STOCK_CAP). 사진 글만 따로 PHOTO_STOCK_CAP 편까지 —
  걱정 글 자리를 남겨 두고, 발행판이 사진 글을 받지 않을 때 끝없이 쌓이지 않게. 속도는 최근 7일에 PHOTO_WEEK_CAP 편까지.
- 발행판 밖에서 병한님이 직접 예약한 글(견본 6편)은 data/blog_drafts.json 의 "outside_posts" 로 초안처럼 센다(지역·사례·주제·겹침).
"""
import argparse
import functools
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_cases  # noqa: E402
import case_story  # noqa: E402
import check_pages  # noqa: E402
from build_site import gu_file  # noqa: E402

DRAFTS = ROOT / "docs" / "blog-drafts"
STATE = ROOT / "data" / "blog_drafts.json"
BLOG_ID = "abh77790"
KST = timezone(timedelta(hours=9))
STOCK_CAP = 20          # 안 나간 초안이 이만큼 쌓이면 새로 쓰지 않음(약 3주치, 2026-11-20 병한님 "많이 만들어 놓고 하루 한 편")
REGION_GAP = 120        # 같은 지역 다시 쓰기까지(일). 주간꾸러미가 "최근 120일 안에 공개된 글과 지역이 겹치면 뺌"이라 거기에 맞춤
                        # (2026-11-24, docs/blog-board-facts.md ③. 28일로 쓰면 29~120일 사이 초안은 써도 발행판에 못 들어가 쌓이기만 함).
                        # 꾸러미 규칙을 4주로 줄이면(docs/fable-2026-11-20/blog-landing.md 10절 "아직 안 한 것") 이 숫자도 같이 바꾼다
NEW_DAYS = 14           # 이 안에 붙은 사례는 "새 거래"로 먼저
CONTACT = "전화 1600-6011 / 문자 010-9926-7779"
METRO = {"서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
         "대전광역시": "대전", "울산광역시": "울산", "광주광역시": "광주"}
FOLD_WORDS = ("고를", "절차", "조기폐차", "압류")   # 주간꾸러미 TOPICS: 이 낱말이 든 소제목이 3개면 2개로 접힘
AGE_SEX_RE = re.compile(r"할머니|할아버지|어르신|아주머니|아저씨|여성분|남성분|여자분|남자분|여자\s*손님|남자\s*손님|노인|고령|연세"
                        r"|[2-9]0대|사모님|사장님")
OUR_PHONES = {"16006011", "01099267779"}
PHONE_RE = re.compile(r"0\d{1,2}[-\s.]?\d{3,4}[-\s.]?\d{4}|1[5-8]\d{2}[-\s.]?\d{4}")
# 금액: "2. 원부"·"원래" 같은 낱말은 빼고 숫자+원만. "수출 시세와 비교" 같은 방향 표현은 막지 않는다
AMOUNT_RE = re.compile(r"\d[\d,]*\s*(?:만\s*원|천\s*원|억\s*원?|원)(?![가-힣])|₩|견적가|매입가|매입 가격|보상금\s*\d")
# 고객 정보: 차량번호·번지·동호수는 오류, 도로명 주소처럼 보이는 글자는 "볼 것"
PLATE_ADDR_RE = re.compile(r"(?<!\d)\d{2,3}\s?[가-힣]\s?\d{4}(?!\d|년)|\d+\s*번지|\d+\s*동\s*\d+\s*호")
ROAD_RE = re.compile(r"[가-힣\d]{2,}(?:로|길)\s?\d+(?:-\d+)?(?:번길)?(?!\d|-\d|\s*(?:층|년|개|대|시|분|일|주|달|건|번|장|명|km|킬로|가지|단계|곳|편|통|차례|줄))")
BAN_WORDS = ["최고가", "보장", "100%", "무조건", "0원", "법인", "보험 견인", "서류 없이", "말소 뒤 수출", "말소 후 수출",
             "말소하고 수출", "보험견인", "응원 이벤트", "응원이벤트"]   # 주간꾸러미 BAN·RISK·EXTRA_BAN 과 같은 글자
# 차령초과말소 차 나이 기준을 틀리게 적는 꼴(2026-11-24, 군산 초안이 "경차는 10년"으로 나갈 뻔함).
# 자동차등록령 제31조 제2항: 승용차 11년(경차도 승용차), 승합차 10년, 경형·소형 화물·특수차 10년, 중형·대형 화물·특수차 12년.
# "경형·소형 승합·화물차 10년"은 맞는 문구라 막지 않고, 차령초과말소를 말하는 글에서만 본다.
_AGE_TAIL = r"10년(?:이|을)?\s*(?:기준|넘|이상|이에요|이고|이며|·)"
AGE_RULE_RE = re.compile(r"(?:경차|승용차)(?:(?!11년)[^\n.?!]){0,14}" + _AGE_TAIL
                         + r"|경형(?!\s*[·ㆍ]\s*소형)(?!\s*및\s*소형)(?:(?!11년)[^\n.?!]){0,10}" + _AGE_TAIL)
PC_HEALTH = ROOT / "data" / "pc_health.json"
PC_BLOG_ITEM = "블로그 공개"   # scripts/pc_health.py 가 PC 에서 공개 목록을 읽어 적는 칸

# ── 사진 글(B형, 2026-12-01) ──────────────────────────────────────────────────
PHOTO_KIND_RE = re.compile(r"^- 걱정 종류:\s*사진 글", re.M)
PHOTO_MIN = 4            # 대상: 사례 사진이 이만큼은 있어야(계기판·실내·가릴 것이 있는 사진을 빼고도 2장이 남게)
PHOTO_USE_MIN = 2        # 글에 실제로 쓰는 사진 수
PHOTO_STOCK_CAP = 10     # 안 나간 사진 글이 이만큼이면 사진 글은 쉰다
PHOTO_WEEK_CAP = 4       # 최근 7일에 쓴 사진 글이 이만큼이면 쉰다. 같은 지역 120일 규칙 때문에 쓸 수 있는 지역이 한정돼 있어
                         # (2026-12-01: 사진 사례가 있는 지역 71곳, 그날 쓸 수 있는 곳 53곳) 날마다 쓰면 7주 뒤 두 달 넘게 끊긴다.
                         # 주 4편이면 석 달은 이어지고 그사이 새 사례·풀리는 지역이 채운다(주 3편이면 새 재료 없이도 끊기지 않음)
PHOTO_RECENT = 6         # 바로 앞 사진 글 이만큼과는 주제가 달라야 한다
PHOTO_HOLD_DAYS = 45     # 이 안에 거래한 차가 있는 지역은 걱정 글 몫으로 남겨 둔다(통화표로 사연이 채워질 수 있음)
PHOTO_INQUIRY_DAYS = 60  # 문의가 온 시·군을 먼저 고를 때 보는 기간
PHOTO_LEN = (900, 1600)  # 본문 분량(공백 빼고). 재료가 적어 억지로 늘리지 않는다
OUTSIDE_KEY = "outside_posts"
# 질문 글(셋째 글틀, 2026-12-23 — docs/blog-draft-rules.md 10절): 손님이 한 질문이 제목, 첫 문장이 답.
ASK_KIND_RE = re.compile(r"^- 걱정 종류:\s*질문 글", re.M)
ASK_DIR = ROOT / "docs" / "blog-asks"   # 초안 폴더(docs/blog-drafts) 밖 — 주간꾸러미는 '같은 지역 120일'로 빼므로 발행판 대신 예약판 페이지로 나간다
ASK_WEEK_CAP = 2          # 최근 7일에 쓰는 질문 글(하루 1편 자리의 빈 날에 넣음 — 블로그 전체 편수는 늘리지 않음)
ASK_LEN = (700, 1500)     # 본문 분량(공백 빼고) — 답이 먼저라 지역 글보다 짧다. 억지로 늘리지 않는다
ASK_TITLE = (22, 50)      # 제목 글자 수(볼 것으로만 알림)
ASK_REGION_MAX = 6        # 본문에 지역 이름이 이보다 많으면 지역 글처럼 읽힘
ASK_LAW_RE = re.compile(r"과태료|범칙금|자동차세|환급|법\s*제\s*\d|시행령|시행규칙|등록령|등록규칙|조례")
ASK_OFFICIAL_RE = re.compile(r"https?://[A-Za-z0-9.-]+\.go\.kr[^\s)]*")
ASK_FLOW_HEAD_RE = re.compile(r"에서는\s*(?:늘\s*)?이렇게|에서는 이런 순서")   # 걱정 글·사진 글의 '○○에서는 이렇게' 칸 — 질문 글에는 넣지 않음
ZOOM_DIR = ROOT / ".cases_staging" / "blog_zoom"     # .gitignore 에 든 폴더
# 쓰지 않는 사진 종류(머리말 '사진N = … (설명)' 의 설명에서 본다)
PHOTO_BAD_SHOT_RE = re.compile(r"계기판|주행거리|실내|서류|등록증|휴대폰 화면|폐차장")
# 이 차 손님이 한 말·걱정처럼 쓰는 꼴(기록이 없으므로 쓰지 않는다). "많이 물으시는 것"의 일반 질문은 막지 않는다
PHOTO_QUOTE_RE = re.compile(
    r"(?:손님|차주|고객)(?:분)?(?:이|은|는|께서|도)\s[^\n.?!]{0,24}?(?:물어보셨|물으셨|걱정하셨|말씀하셨|하셨어요|하셨습니다|전화\s*주셨|연락\s*주셨)"
    r"|라고\s*(?:하셨|물으셨|물어보셨|말씀하셨)|고\s*물어보셨|처음\s*전화\s*주셨을\s*때")
# 이 차가 폐차였는지 수출이었는지(결과)를 쓰는 꼴
PHOTO_RESULT_RE = re.compile(
    r"(?:폐차|수출)\s*(?:쪽으로|쪽이|로)\s*(?:진행했|갔어요|갔습니다|보냈|정했|결정했|처리했|마무리|끝났)"
    r"|(?:폐차|수출)(?:했어요|했습니다|됐어요|됐습니다|하게 됐)|이 차는\s*(?:폐차|수출)\s*쪽")
# 사진 글의 "많이 물으시는 것"으로 쓰지 않는 질문(금액 흥정·매매·법인·조기폐차·건설기계·잘라 말하는 답)
FAQ_SKIP_RE = re.compile(r"더 준다|더 주시|중고로|매도용|법인|조기폐차|건설기계|말소가 안 되면")
# 날짜를 모르는 사례(옛사진 폴더, 2026-12-02 병한님 "날짜가 없어도 사진 4장이면")의 사진 글 첫머리에서 때를 짐작한 말.
# 연·월을 지어내거나 요즘 일처럼 쓰지 않고 "예전에"로 지나간 일임만 밝힌다(연식 "2008년식"은 걸리지 않음)
UNDATED_GUESS_RE = re.compile(r"(?:19|20)\d{2}\s*년\s*\d{1,2}\s*월|지난\s*(?:주|달|해)|이번\s*(?:주|달)|최근|얼마\s*전|며칠\s*전"
                              r"|어제|그제|올해|작년|요즘|요새")
# 주간꾸러미가 지우는 차 상태 문장(docs/blog-board-facts.md ⑨-2, 2026-12-02 PC 확인): 본문 문장에 외관·고장 낱말이 있으면
# 그 지역·차종의 거래 노트·사례 메모·통화표에서 같은 종류 낱말을 못 찾을 때 문장째 지운다 — 사진 글은 옛 차라 근거가 없고,
# 꾸러미가 파일 이름의 지역("천안동남구")을 사례 메모("천안시 동남구")와 못 맞춰 본보기 3줄이 지워졌다. 질문(?),
# "수 있어요"·"보통" 같은 일반 설명, [사진 N: …] 설명 줄은 건드리지 않으므로 이 차의 상태는 사진 설명 줄에만 쓴다.
# STATE_HARD = 꾸러미가 상태 문장으로 보는 낱말 53개 그대로(⑨-7 ①, 2026-12-03 PC 가 꾸러미 코드를 읽어 적음. "고장"만으로는 안 걸리고
# 엔진·미션 가까이에 있을 때만 걸림). BUNDLE_SAFE = 꾸러미가 지우지 않고 넘기는 조건 그대로(⑨-7 ②). 꾸러미 목록에 없는 낱말은
# 지워지지 않으므로 여기서 보지 않는다(STATE_SOFT 는 2026-12-03 없앰). 문장은 꾸러미처럼 마침표·느낌표 뒤 띄어쓰기와 줄바꿈으로 나눈다.
STATE_HARD_RE = re.compile(
    r"긁|흠집|스크래치|찌그러|찍힌|찍혀|찍힘|움푹|들어간 자국|덴트|녹이(?=\s)|녹슨|녹슬|부식|깨진|깨져|금이 간|금 간|파손|부서진|부서져"
    r"|사고 흔적|사고 자국|사고가 난 흔적|벗겨|까진|까져|변색|바랜|빛이 바|휘어|휜(?=\s)|펑크|바람이 빠|누유|기름이 새|오일이 새|물이 새|누수"
    r"|찢어|뜯어|떨어져 나|떨어져 있|외관|깨끗|멀쩡|광택|새 차 같|엔진.{0,6}?(?:고장|나갔|안 좋|이상|문제)|미션.{0,6}?(?:고장|나갔|이상|문제)"
    r"|라디에이터|냉각수|방전")
BUNDLE_SAFE_RE = re.compile(r"\?|나요|까요|경우|수도 있|수 있어요|는지는|보통|대부분|차는 |차도 |보고 판단"
                            r"|(?:이어도|여도|라도|도)\s*(?:폐차|수출|말소|가능|할 수|받을 수)")
# 꾸러미가 초안의 지역을 읽는 법(⑨-7 ③): 파일 이름(숫자_ 뒤)과 제목 괄호 안 글자를 띄어쓰기·기호로 나눠 한글만 남기고, 세 글자 이상이고
# 끝이 시·군·구면 그 글자를 뗀다. 사례 메모의 "지역:" 칸도 같은 방법으로 나눠 낱말이 하나라도 겹쳐야 그 차의 근거(메모·거래 노트·통화표)를 읽는다.
# "인천서해구"처럼 붙여 쓴 파일 이름은 "인천서해"가 되어 메모의 "서해"와 안 맞으므로, 제목 괄호 안에 동(없으면 구) 이름이 있어야 한다.
BUNDLE_STOP = frozenset("폐차 폐차장 사례 경기 전남 전북 경북 경남 충남 충북 강원".split())


def bundle_words(text: str) -> set[str]:
    out = set()
    for w in re.split(r"[\s·,()\[\]/_\-]+", text or ""):
        w = re.sub(r"[^가-힣]", "", w)
        if len(w) >= 3 and w[-1] in "시군구":
            w = w[:-1]
        if len(w) >= 2 and w not in BUNDLE_STOP:
            out.add(w)
    return out


def bundle_region_ok(d: dict, case: dict | None) -> bool:
    """주간꾸러미가 이 초안의 지역을 그 사례의 지역과 같은 곳으로 읽는가(사례를 모르면 True — 따로 오류가 남)."""
    if not case:
        return True
    mine = bundle_words(d["region"]) | bundle_words(" ".join(re.findall(r"\(([^)]*)\)", d["title"])))
    return bool(mine & bundle_words(" ".join([case.get("sido", ""), case.get("sigungu", ""), case.get("dong", "")])))


def state_sentences(d: dict) -> list[tuple[str, str]]:
    """본문에서 꾸러미가 '차 상태 문장'으로 보는 문장(낱말, 문장). 소제목·링크 줄·[사진 N: …] 설명 줄과 넘기는 조건이 든 문장은 뺌."""
    out = []
    for l in d["lines"]:      # [사진 N: …] 설명 줄은 d["lines"] 에 없음
        if l.startswith("■") or "http" in l:
            continue
        for s in re.split(r"(?<=[.!])\s+", l):
            m = STATE_HARD_RE.search(s)
            if m and not BUNDLE_SAFE_RE.search(s):
                out.append((m.group(0), s))
    return out


# 주제 표. key 는 초안 머리말 "- 주제:" 에 글자 그대로 쓴다. say 는 그 주제에서 쓸 수 있는 사실(고정 문구·실제 통화 질문·
# 우리 안내 페이지에 이미 있는 것)이고, 문장은 블로그 말투로 다시 쓴다. 주제를 더할 때는 사실의 출처를 같이 적는다.
PHOTO_TOPICS = [
    {"key": "오래된 화물차", "when": "포터·봉고·마이티 같은 화물차(트럭·탑차)",
     "say": ["짐칸의 짐과 공구는 미리 빼 두기 — 차가 폐차장으로 들어가면 다시 꺼내기 어려움(통화 질문 '차 안에 짐이 있는데 다 비워야 해요?')",
             "차 크기별 차령초과말소 기준(5절): 포터·봉고 1톤 같은 경형·소형 화물차 10년, 1톤 넘게 싣는 중형·대형 화물차 12년. "
             "크기가 확실하지 않으면 '차 크기에 따라 10년 또는 12년'으로. 이 차에 압류가 있었다고 쓰지 않는다(일반 안내로만)",
             "시동이 걸리는지, 바퀴가 굴러가는지 알려 주면 옮기는 방법을 바로 정함"],
     "guide": ("차령초과-폐차.html", "차령초과 폐차")},
    {"key": "첫 연락 세 가지", "when": "아무 차(겉이 낡았어도 시동이 걸리는 차에 잘 맞음)",
     "say": ["차 번호: 번호로 등록원부를 보면 연식과 압류·저당이 한 번에 나옴",
             "차 있는 곳: 지하주차장이면 몇 층 어느 칸인지까지(통화 질문 '공영주차장에 세워 뒀는데…')",
             "시동과 바퀴: 시동이 걸리는지, 바퀴가 굴러가는지에 따라 옮기는 방법이 달라짐"],
     "guide": ("폐차-절차.html", "폐차 절차")},
    {"key": "수입차", "when": "수입차",
     "say": ["말소 순서는 국산차와 같고, 폐차값과 수출값을 같이 알아보는 것도 같음",
             "수리 견적을 받았다면 견적서 사진을 같이 — 지금 넘기면 받는 돈과 나란히 놓고 볼 수 있게 말씀드림(안내 '고쳐 탈까, 폐차할까')",
             "사진은 양쪽 옆을 다 — 반대쪽에 상처가 있을 수 있음"],
     "guide": ("고쳐-탈까-폐차할까.html", "고쳐 탈까 폐차할까")},
    {"key": "맡기는 날 챙길 것", "when": "운행되는 차(사례 칸 운행이 '가능')",
     "say": ["책임보험(의무보험)은 말소 전까지 유지해야 과태료가 안 붙음(5절). 말소증을 받은 뒤에 정리",
             "하이패스 카드·블랙박스 메모리·트렁크와 의자 밑 짐은 미리 빼 두기 — 차가 들어가면 다시 꺼내기 어려움",
             "등록증은 차에 두면 됨. 개인 명의 차는 등록증이 없어도 진행할 수 있고 통화 때 같이 확인(5절)"],
     "guide": ("폐차-필요-서류.html", "폐차 필요 서류")},
    {"key": "찌그러진 차", "when": "찌그러지거나 깨진 곳이 사진에 보이는 차('사고차'라 쓰지 않고 '찌그러진 곳이 있는 차')",
     "say": ["펴거나 고치지 않고 그대로 — 상한 곳은 사진으로 보여 주면 됨",
             "사진은 차가 다 나오게 멀리서 한 장, 상한 자리는 가까이서 한 장",
             "바퀴가 안 굴러가도 견인차가 가서 옮김(통화 질문 '번호판이 없고 안 움직이는 차도 가져가요?')"],
     "guide": ("폐차-수출-비교.html", "폐차 수출 비교")},
    {"key": "원부에서 볼 두 가지", "when": "오래된 승용차(녹·바랜 칠이 보이는 차)",
     "say": ["원부는 명의자 본인이 정부24에서 볼 수 있고, 차 번호만 주면 같이 확인(안내 '압류 있는 차')",
             "최초 등록일: 승용차는 경차도 11년이 차령초과말소 기준(5절). 압류가 1건 이상 있고 기준을 넘었으면 압류가 남은 채 말소할 수 있음",
             "압류 없이 저당만 있으면 저당을 먼저 풀어야 함. 말소가 돼도 밀린 세금·과태료는 명의자에게 남음(5절). "
             "이 차에 압류·저당이 있었다고 쓰지 않는다"],
     "guide": ("차령초과-폐차.html", "차령초과 폐차")},
    {"key": "경차", "when": "모닝·스파크·마티즈·레이 같은 경차",
     "say": ["경차도 승용차라 차령초과말소 기준은 11년(5절 — '경차는 10년'은 틀린 말)",
             "작은 차도 순서는 같음. 견인비는 '견인비는 따로 없어요' 꼴 그대로",
             "연식·차종·상태에 따라 폐차보다 수출이 더 받는 차가 있어 두 쪽을 같이 알아봄('있어요'까지만)"],
     "guide": ("폐차-절차.html", "폐차 절차")},
    {"key": "시동 안 걸리는 차", "when": "사례 칸 시동이 '안 걸림'인 차만(고장 까닭을 사진으로 짐작해 쓰지 않는다)",
     "say": ["시동이 안 걸려도, 키가 없어도 견인차가 차 있는 곳으로 감. 견인비는 따로 없어요(안내 '시동 안 걸리는 차')",
             "언제부터 안 걸렸는지, 점프는 해 봤는지 알려 주기 — 점프로 걸리면 기사가 운전해 가져가고, 아니면 견인차가 실어 감",
             "차 있는 곳: 지하주차장 층수와 천장 높이, 골목 폭, 차 앞뒤가 비어 있는지",
             "시동이 안 걸린다고 바로 폐차로 정해지지 않음 — 수출 쪽도 같이 알아봄('있어요'까지만)"],
     "guide": ("시동-안-걸리는-차.html", "시동 안 걸리는 차")},
    {"key": "세워 둔 차", "when": "사례 칸(상황 한 줄)에 '세워 둔·방치·오래'가 적힌 차만(사진만 보고 오래 세워 뒀다고 짐작해 쓰지 않는다)",
     "say": ["세워 둔 동안에도 자동차세는 해마다 나오고, 정기검사를 넘기면 검사 과태료가 붙음 — 금액 숫자는 쓰지 않는다(안내 '오래 세워둔 차')",
             "책임보험(의무보험)은 말소 전까지 유지해야 과태료가 안 붙음(5절)",
             "키가 없어도, 시동이 안 걸려도 견인차가 감. 견인비는 따로 없어요"],
     "guide": ("방치차-오래-세워둔-차.html", "오래 세워둔 차")},
    {"key": "사진 보내는 법", "when": "아무 차(겉이 깨끗하거나 먼지·눈·비를 맞은 차에 잘 맞음)",
     "say": ["앞·옆·뒤로 번호판이 나오게 세 장이면 됨(통화 질문 '사진만 보고 견적 돼요?'). 상한 곳이 있으면 가까이서 한 장 더",
             "세차하지 않고 그대로, 흐린 날이나 바닥이 젖은 날 사진이어도 됨",
             "수출 쪽은 사진으로 겉모습과 사고 흔적을 보고 판단(5절). 주행거리 기준 얘기는 쓰지 않는다"],
     "guide": ("폐차-수출-비교.html", "폐차 수출 비교")},
    {"key": "말소증 받기까지", "when": "아무 차",
     "say": ["압류·저당이 없는 차는 오전에 가져가면 그날 오후 6시 안에, 오후 늦게 가져가면 다음 날 말소증이 나옴. 차령초과말소는 45일에서 60일 정도(5절)",
             "말소증은 우편이 아니라 문자로 감(통화 질문 '말소증(반납확인서)은 집으로 보내 주는 거예요?')",
             "말소증이 나오면 보험을 해지하고 환급을 신청할 수 있음. 말소가 되면 차에 붙는 세금·검사 과태료는 더 안 나오고, 말소 전에 밀린 것은 명의자에게 남음"],
     "guide": ("폐차-절차.html", "폐차 절차")},
    {"key": "서류", "when": "아무 차",
     "say": ["명의자 신분증 앞면과 입금받을 계좌번호면 시작. 차마다 다를 수 있어 필요한 서류는 문자로 정리(통화 질문 '폐차하려면 서류 뭐가 필요해요?')",
             "등록증은 차에 두면 됨. 개인 명의 차는 등록증이 없어도 진행할 수 있고 통화 때 같이 확인(5절)",
             "명의자 신분증 앞면 사진이 있으면 가족이 대신 연락해도 됨(통화 질문 '가족이 대신 해도 돼요?')"],
     "guide": ("폐차-필요-서류.html", "폐차 필요 서류")},
    {"key": "폐차와 수출 같이 보기", "when": "겉이 멀쩡하고 시동이 걸리는 차",
     "say": ["폐차보다 수출이 더 받는 차가 있음 — '있어요'까지만. 이 차가 어느 쪽이었는지는 쓰지 않는다",
             "수출 쪽은 사진으로 겉모습과 사고 흔적을 보고 판단(5절). 주행거리 기준 얘기는 쓰지 않는다",
             "수출로 가면 수출 말소로 끝나 나중에 확인도 됨(통화 질문 '수출로 하면 더 받을 수 있어요?'). 압류가 있는 차는 수출 쪽으로 가지 않음(5절)"],
     "guide": ("폐차-수출-비교.html", "폐차 수출 비교")},
    {"key": "입금이 먼저", "when": "아무 차",
     "say": ["기사가 차를 확인하면 먼저 입금하고, 그다음에 차를 가져감(5절 순서)",
             "계좌번호는 문자로. 계좌를 바꿀 때는 예금주가 명의자와 같은지 한 번 더 여쭤봄(통화 질문 '입금 계좌를 다른 걸로 바꿔도 돼요?')",
             "말소가 끝나면 말소증을 문자로 — 그걸 받으면 마무리된 것(통화 질문 '정식으로 처리되는 거 맞죠?')"],
     "guide": ("폐차-절차.html", "폐차 절차")},
    {"key": "날짜와 시간 잡기", "when": "아무 차",
     "say": ["기사 일정이 맞으면 오늘도 가져갈 수 있고, 어려운 날은 가장 빠른 시간으로(통화 질문 '오늘 바로 가져갈 수 있어요?')",
             "요일과 시간은 상담 때 맞춤. 배차하고 나서 시간 전화, 출발 전에도 전화 — 모르는 번호도 받아 달라고(통화 질문 '주말에도 와요?')",
             "답 오는 때: 오전 7시~밤 10시(주말 포함)에는 10분 안에 전화(5절)"],
     "guide": ("폐차-절차.html", "폐차 절차")},
]
PHOTO_TOPIC_KEYS = [t["key"] for t in PHOTO_TOPICS]


def today() -> date:
    return datetime.now(KST).date()


def load(p: Path, default=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def load_state() -> dict:
    s = load(STATE, {}) or {}
    s.setdefault("skip", {})
    s.setdefault("dead_drafts", [])
    s.setdefault(OUTSIDE_KEY, [])
    return s


def cases() -> list[dict]:
    c = load(ROOT / "cases" / "index.json", [])
    return c if isinstance(c, list) else c.get("cases", [])


def priority() -> dict:
    return {(e["sido"], e["sigungu"]): e for e in (load(ROOT / "data" / "priority_regions.json", {}) or {}).get("gu", [])}


def top_keyword(sido: str, sigungu: str) -> tuple[str, int]:
    """그 시·군·구에서 검색량이 가장 큰 '○○폐차장' 꼴과 그 검색량. 없으면 이름에서 시·군을 뗀 꼴, 0."""
    best = ("", 0)
    for kw in (priority().get((sido, sigungu)) or {}).get("keywords", []):
        m = re.match(r"(\S+?)폐차장\s+(\d+)$", kw)
        if m and "자동차" not in m.group(1) and int(m.group(2)) > best[1]:
            best = (m.group(1), int(m.group(2)))
    if best[0]:
        return best
    name = (sigungu.split()[0] if sigungu else sido)
    short = re.sub(r"(특별자치시|특별자치도|시|군)$", "", name)
    return (short if len(short) >= 2 else name, 0)


def prefix(sido: str, sigungu: str) -> str:
    """제목 맨 앞에 쓸 지역 이름(뒤에 ' 폐차장'을 붙여 씀). 서울·광역시의 구·군은 '서울 금천구'처럼."""
    name, _ = top_keyword(sido, sigungu)
    city = METRO.get(sido) or ("광주" if sido.startswith("전남광주") and sigungu.endswith("구") else "")
    if city and sigungu and " " not in sigungu:
        gu = sigungu if name in (city, "") or not sigungu.startswith(name) else (name if name.endswith(("구", "군")) else sigungu)
        return f"{city} {gu}"
    return name


# 부르는 이름(2026-12-30 — 끊긴 곳 진단): 2026-07-01 에 생긴 구는 손님이 아직 옛 이름·부르는 이름으로 찾는다. 네이버 키워드 도구
# (data/keywords, 2026-10-02) 한 달 검색: "영종도폐차장" 90 · "영종구폐차장" 자료 없음 / "인천서구폐차장" 70 · "서해구폐차장" 15.
# 이 지역의 걱정 글·사진 글 제목은 "{부르는 이름} 폐차장"으로 시작한다(지금 이름으로 시작해도 통과). 본문에는 지금 이름을 그대로 쓰고
# 첫 태그도 지금 이름 — 부르는 이름은 제목과 첫 문장("영종도(인천 영종구) …")·태그 하나에만.
REGION_AKA = {"인천 영종구": ["영종도"], "인천 서해구": ["인천 서구"]}


def title_heads(reg: str) -> list[str]:
    """그 지역 글 제목이 시작해도 되는 말들 — 부르는 이름이 있으면 그것이 맨 앞(권하는 것)."""
    return [f"{a} 폐차장" for a in REGION_AKA.get(reg, [])] + [f"{reg} 폐차장"]


def is_deep(c: dict) -> bool:
    return not c.get("thin")


def parse_draft(p: Path) -> dict:
    s = p.read_text(encoding="utf-8")
    head, sep, body = s.partition("==========")
    d = {"path": p, "rel": p.relative_to(ROOT).as_posix(), "head": head, "body": body, "has_sep": bool(sep)}
    m = re.search(r"^제목 후보 1:\s*(.+)$", head, re.M)
    d["title"] = m.group(1).strip() if m else ""
    d["titles"] = [t.strip() for t in re.findall(r"^제목 후보 \d:\s*(.+)$", head, re.M)]   # 공개된 글과 맞출 때는 후보 전부(예약 뒤 제목을 바꾼 글)
    m = re.search(r"^- 사례:\s*(\S+)", head, re.M) or re.search(r"사례:\s*(\S+)", head)
    d["slug"] = m.group(1).strip() if m else ""
    d["photos"] = dict(re.findall(r"사진(\d) = (cases/images/[^\s(]+\.jpg)", head))
    d["photo_notes"] = dict(re.findall(r"사진(\d) = cases/images/[^\s(]+\.jpg[ \t]*\(([^\n]*)\)", head))
    d["kind"] = "ask" if ASK_KIND_RE.search(head) else ("photo" if PHOTO_KIND_RE.search(head) else "worry")   # 질문 글 / 사진 글(B형) / 걱정 글(A형)
    m = re.search(r"^- 질문:[ \t]*(.+)$", head, re.M)
    d["ask_q"] = m.group(1).strip() if m else ""
    m = re.search(r"^- 답의 근거:[ \t]*(.+)$", head, re.M)
    d["basis"] = m.group(1).strip() if m else ""
    m = re.search(r"^- 주제:[ \t]*(.+)$", head, re.M)
    d["topic"] = m.group(1).strip() if m else ""
    m = re.search(r"^- 물음:[ \t]*(.+)$", head, re.M)
    d["asks"] = [x.strip() for x in m.group(1).split(" / ") if x.strip()] if m else []
    d["region"] = re.sub(r"^\d_", "", p.stem)
    try:
        d["date"] = date.fromisoformat(p.parent.name)
    except ValueError:
        d["date"] = None
    paras = [x.strip("\n") for x in re.split(r"\n\s*\n", body.strip())]
    d["paras"] = [[l.rstrip() for l in para.splitlines() if l.strip()] for para in paras if para.strip()]
    d["headings"] = [ls[0][2:].strip() for ls in d["paras"] if ls and ls[0].startswith("■ ")]
    d["tags"] = next((" ".join(ls) for ls in d["paras"] if ls and all(l.startswith("#") for l in ls)), "")
    lines = []
    for ls in d["paras"]:
        if ls and all(l.startswith("#") for l in ls):
            continue
        for l in ls:
            if re.fullmatch(r"\[사진 \d: .*\]", l):
                continue
            l = re.sub(r"^- ", "• ", l)
            l = re.sub(r"^\[인용구\]\s*", "", l)
            lines.append(l.strip())
    d["lines"] = lines
    d["cmp_lines"] = [l for l in lines if len(l) >= 8]          # 주간꾸러미 lines_of 와 같은 기준
    text = [l for l in lines if not re.match(r"^.+?: https?://\S+$", l) and not l.startswith("전화 1600-6011")]
    d["text"] = "\n".join(text)
    return d


def all_drafts() -> list[dict]:
    out = []
    for p in sorted(DRAFTS.glob("*/[0-9]_*.md")):
        try:
            out.append(parse_draft(p))
        except Exception as e:  # 못 읽는 파일 하나 때문에 멈추지 않는다
            print(f"(못 읽음: {p.name} — {e})", file=sys.stderr)
    return out


def norm(s: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s or "")


def public_posts() -> dict | None:
    """블로그 공개 목록 {제목(글자만): 올린 날}. 못 읽으면 None."""
    try:
        x = urllib.request.urlopen(f"https://rss.blog.naver.com/{BLOG_ID}.xml", timeout=20).read()
        out = {}
        for i in ET.fromstring(x).findall("./channel/item"):
            out[norm(i.findtext("title"))] = parsedate_to_datetime(i.findtext("pubDate")).astimezone(KST).date()
        return out
    except Exception:
        return None


def rss_date(d: dict, pub: dict | None) -> date | None:
    """공개 목록(RSS)에서 본 이 초안의 공개 날짜. 목록을 못 읽었거나 목록에 없으면 None."""
    if pub is None:
        return None
    for t in dict.fromkeys(norm(x) for x in [d["title"]] + list(d.get("titles") or [])):
        for k, v in pub.items():
            if t and (k == t or k.startswith(t[:24]) or t.startswith(k[:24])):
                return v
    return None


@functools.lru_cache(maxsize=1)
def pc_published() -> dict:
    """PC 가 적어 쌓아 둔 초안별 공개 날짜 {'2026-11-05/1_구미': date}(data/pc_health.json).
    공개 목록(RSS)은 최근 50편쯤만 보여서, 석 달쯤 지난 글은 이 기록으로만 '나간 글'인 줄 안다(2026-11-24)."""
    try:
        m = json.loads(PC_HEALTH.read_text(encoding="utf-8"))["items"][PC_BLOG_ITEM].get("published") or {}
        return {k: date.fromisoformat(v) for k, v in m.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def published_on(d: dict, pub: dict | None) -> date | None:
    """이 초안이 공개된 날짜: 공개 목록에서 먼저 찾고, 없으면 PC 가 쌓아 둔 기록."""
    return rss_date(d, pub) or pc_published().get(draft_key(d))


def stock_rows(pub: dict | None, state: dict) -> list[dict]:
    """아직 안 나간 초안. 공개 목록을 못 읽으면 최근 21일 초안만 안 나간 것으로 어림."""
    rows = []
    for d in all_drafts():
        if d["rel"] in state["dead_drafts"]:
            continue
        if pub is None:
            if d["date"] and (today() - d["date"]).days <= 21:
                rows.append(d)
        elif not published_on(d, pub):
            rows.append(d)
    return rows


def draft_key(d: dict) -> str:
    """'2026-11-20/1_포천' — pc_health.json 의 waiting 목록과 같은 꼴."""
    return f"{d['path'].parent.name}/{d['path'].stem}"


def pc_record(max_age_days: int = 3) -> dict | None:
    """PC 가 낮에 공개 목록을 읽어 적어 둔 블로그 칸(data/pc_health.json). 없거나 오래됐거나 PC 도 못 읽었으면 None."""
    try:
        data = json.loads(PC_HEALTH.read_text(encoding="utf-8"))
        it = data["items"][PC_BLOG_ITEM]
        written = datetime.fromisoformat(data["written"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if it.get("ok") is None or not isinstance(it.get("waiting"), list):
        return None
    if (datetime.now(KST) - written).days > max_age_days:
        return None
    return {**it, "written": written}


def stock_from_pc(rec: dict, state: dict) -> list[dict]:
    """PC 기록 기준으로 안 나간 초안: 그때 안 나가 있던 것 + 그 뒤에 새로 쓴 것.
    PC 는 낮 작업에서 상태 기록(2-5)을 먼저 쓰고 초안(18)을 나중에 쓰므로, 기록과 같은 날짜의 초안 가운데
    기록에 없는 것(안 나감에도 공개됨에도 없음)은 기록 뒤에 쓴 것으로 센다(2026-11-24: 9편으로 보였는데 실제 12편)."""
    waiting, day = set(rec["waiting"]), rec["written"].date()
    done = set(rec.get("published") or {})
    return [d for d in all_drafts() if d["rel"] not in state["dead_drafts"]
            and (draft_key(d) in waiting or (d["date"] and d["date"] >= day and draft_key(d) not in done))]


def stock_now(state: dict) -> tuple[list[dict], dict | None, str]:
    """(안 나간 초안, 공개 목록, 첫 줄에 덧붙일 말). 공개 목록(RSS)을 못 읽는 곳(클라우드)에서는 PC 가 낮에 적어 둔 기록으로 세고,
    그것도 없으면 최근 21일 초안으로 어림한다."""
    pub = public_posts()
    if pub is not None:
        return stock_rows(pub, state), pub, ""
    rec = pc_record()
    if rec:
        w = rec["written"]
        return stock_from_pc(rec, state), pub, f" — PC 기록({w.month}/{w.day} {w:%H:%M}) 기준(예약만 걸린 글은 '안 나감'에 들어 있음)"
    return stock_rows(pub, state), pub, " — 공개 목록을 못 읽어 최근 21일 초안으로 어림"


def region_of_draft(d: dict, by_slug: dict) -> str:
    c = by_slug.get(d["slug"])
    return prefix(c["sido"], c["sigungu"]) if c else d["region"]


def outside_posts(state: dict) -> list[dict]:
    """발행판 밖에서 병한님이 직접 예약한 글(초안 폴더 밖의 파일, data/blog_drafts.json 의 outside_posts).
    발행판에는 넣지 않되 지역·사례·주제·문장 겹침을 볼 때는 초안처럼 센다. on = 공개(예약) 날짜, written = 쓴 날."""
    out = []
    for e in state.get(OUTSIDE_KEY, []):
        p = ROOT / e.get("file", "")
        try:
            d = parse_draft(p)
            d["on"] = date.fromisoformat(e["on"])
            d["date"] = date.fromisoformat(e["written"]) if e.get("written") else d["on"]
        except (OSError, ValueError, KeyError):
            continue
        d["outside"] = True
        out.append(d)
    return out


def ask_drafts() -> list[dict]:
    """질문 글 파일 전부(docs/blog-asks/YYYY-MM-DD/N_지역.md). 예약 전이라 outside_posts 에 아직 안 적힌 것도 든다."""
    out = []
    for p in sorted(ASK_DIR.glob("*/[0-9]_*.md")):
        try:
            out.append(parse_draft(p))
        except Exception as e:
            print(f"(못 읽음: {p.name} — {e})", file=sys.stderr)
    return out


def with_asks(rows: list[dict]) -> list[dict]:
    """rows 에 질문 글을 더한다(같은 파일은 한 번만 — outside_posts 에 적힌 질문 글은 그쪽 것을 씀)."""
    have = {d["path"] for d in rows}
    return rows + [d for d in ask_drafts() if d["path"] not in have]


def busy_regions(drafts: list[dict], by_slug: dict, pub: dict | None, state: dict) -> dict:
    """지금 다시 쓰지 않는 지역 → 까닭. 안 나간 초안이 있거나 공개한 지 REGION_GAP 일이 안 된 곳(걱정 글·사진 글 같이 씀)."""
    busy = {}
    for d in drafts:
        if d["rel"] in state["dead_drafts"] or d["kind"] == "ask":     # 질문 글은 지역 글이 아니라 지역을 쉬게 하지 않는다
            continue
        reg = region_of_draft(d, by_slug)
        on = published_on(d, pub)
        if on is None and (pub is not None or (d["date"] and (today() - d["date"]).days <= 42)):
            busy[reg] = "안 나간 초안 있음"
        elif on and (today() - on).days < REGION_GAP:
            busy[reg] = f"{on} 공개, {REGION_GAP}일 안 지남"
    for d in outside_posts(state):
        if d["kind"] != "ask" and (today() - d["on"]).days < REGION_GAP:      # 앞날(예약만 걸린 글)도 여기에 든다
            busy[region_of_draft(d, by_slug)] = f"{d['on']} 공개(발행판 밖에서 예약), {REGION_GAP}일 안 지남"
    return busy


def packet(c: dict) -> dict:
    st = c.get("story") or {}
    days = {k: st.get(k) for k in ("문의일", "인수일", "말소일") if st.get(k)}
    gus = load(ROOT / "data" / "gu.json", [])
    g = next((x for x in gus if (x["sido"], x["sigungu"]) == (c["sido"], c["sigungu"])), None)
    info = [{"label": r.get("label"), "value": r.get("value"), "source": r.get("source")}
            for r in (g or {}).get("public_info", []) if r.get("grade") == "opened"]
    topic_file, topic_label = case_story.similar_topic(c)
    base = load(ROOT / "data" / "site_config.json")["site_base_url"].rstrip("/")
    return {
        "사례": c["slug"], "거래일": c.get("date"), "지역": " ".join(x for x in (c["sido"], c["sigungu"], c.get("dong")) if x),
        "차": c.get("car"), "걱정": st.get("걱정"), "확인": st.get("확인"), "고른쪽": st.get("고른쪽"), "이유": st.get("이유"),
        "날짜": days, "끝한줄": st.get("끝한줄"), "상황": c.get("situation"), "처리": c.get("method"),
        "영상에서 한 말": (c.get("spoken") or "")[:300],
        "사진": [f"cases/images/{p}" for p in c.get("photos", [])][:5],
        "구 페이지 링크": f"{base}/gu/{gu_file(c['sido'], c['sigungu'])}?src=blog",
        "안내 페이지 링크": [topic_label, f"{base}/guide/{topic_file}?src=blog"],
        "그 구의 공공 정보(직접 연 것만)": info,
    }


def cmd_next(n: int) -> None:
    state = load_state()
    cs = cases()
    by_slug = {c["slug"]: c for c in cs}
    drafts = all_drafts()
    stock, pub, note = stock_now(state)
    print(f"쌓인 초안(안 나감) {len(stock)}편 / 한도 {STOCK_CAP}편" + note)
    if len(stock) >= STOCK_CAP:
        print("대상 0건: 한도가 차서 오늘은 쓰지 않습니다.")
        return
    drafted = {d["slug"] for d in with_asks(drafts + outside_posts(state)) if d["slug"]}
    busy = busy_regions(drafts, by_slug, pub, state)   # 지역 → 까닭
    gu_dir = ROOT / "gu"
    cands, why_not = [], {"깊지 않음": 0, "걱정 없음": 0, "사진 없음": 0, "구 페이지 없음": 0, "이미 초안·건너뜀": 0, "지역 쉬는 중": 0}
    no_photo = []
    for c in cs:
        st = c.get("story") or {}
        if not is_deep(c):
            why_not["깊지 않음"] += 1
        elif c["slug"] in drafted or c["slug"] in state["skip"]:
            why_not["이미 초안·건너뜀"] += 1
        elif not st.get("걱정"):
            why_not["걱정 없음"] += 1
        elif not c.get("photos"):
            why_not["사진 없음"] += 1
            no_photo.append(f"{c['sigungu'] or c['sido']} {c.get('car') or ''}".strip())
        elif not (gu_dir / gu_file(c["sido"], c["sigungu"])).exists():
            why_not["구 페이지 없음"] += 1
        elif prefix(c["sido"], c["sigungu"]) in busy:
            why_not["지역 쉬는 중"] += 1
        else:
            added = c.get("added") or c.get("date") or ""
            fresh = bool(added) and (today() - date.fromisoformat(added[:10])).days <= NEW_DAYS
            cands.append((0 if fresh else 1, "" if not fresh else "".join(chr(255 - ord(ch)) for ch in added),
                          -top_keyword(c["sido"], c["sigungu"])[1], c["slug"], c, fresh))
    cands.sort(key=lambda x: x[:4])
    room = STOCK_CAP - len(stock)
    folder = DRAFTS / today().isoformat()
    used_n = sorted(int(p.name[0]) for p in folder.glob("[0-9]_*.md")) if folder.exists() else []
    start = (used_n[-1] + 1) if used_n else 1
    picks, seen = [], set()
    for _, _, _, _, c, fresh in cands:
        reg = prefix(c["sido"], c["sigungu"])
        if reg in seen:
            continue
        seen.add(reg)
        picks.append((c, fresh, reg))
        if len(picks) >= min(n, room, 10 - start):
            break
    print(f"대상 {len(picks)}건 (쓸 수 있는 사례 {len(cands)}건 · 못 쓰는 까닭: " + ", ".join(f"{k} {v}" for k, v in why_not.items()) + ")")
    if no_photo:
        print("사진 부탁(사연은 깊은데 사진이 없어 글을 못 쓰는 사례): " + " · ".join(no_photo))
    recent = [d for d in sorted(drafts, key=lambda d: (d["date"] or date.min, d["rel"]))[-6:]]
    if recent:
        print("\n[최근 초안 6편 — 제목 꼴·첫 문장·소제목이 이것들과 달라야 함]")
        for d in recent:
            first = next((l for l in d["lines"] if len(l) >= 8), "")
            print(f"- {d['title']}\n  첫 문장: {first[:60]}\n  소제목: {' / '.join(d['headings'])}")
    for i, (c, fresh, reg) in enumerate(picks):
        fn = f"docs/blog-drafts/{today().isoformat()}/{start + i}_{reg.replace(' ', '')}.md"
        vol = top_keyword(c["sido"], c["sigungu"])[1]
        print(f"\n===== 대상 {i + 1}: {'새 거래' if fresh else '깊은 사례'} · 제목 맨 앞 \"{title_heads(reg)[0]}\" (한 달 검색 {vol or '적음'}) =====")
        print(f"쓸 파일: {fn}")
        print(json.dumps(packet(c), ensure_ascii=False, indent=1))
    if picks:
        print("\n쓴 뒤: python scripts/blog_drafts.py check <파일> → 오류 0건이어야 올립니다. 규칙: docs/blog-draft-rules.md")

# ── 질문 글(2026-12-23, docs/blog-draft-rules.md 10절) ─────────────────────────────────
def qna_public() -> list[dict]:
    """사이트 질문 사전(/qna/)에 공개된 쪽: 질문·주소·답과 자세히 줄(문장을 가져오지 않았는지 볼 때 씀)."""
    base = load(ROOT / "data" / "site_config.json")["site_base_url"].rstrip("/")
    out = []
    for it in (load(ROOT / "data" / "qna.json", {}) or {}).get("items", []):
        if it.get("status") != "공개":
            continue
        out.append({"q": it.get("q", ""), "url": f"{base}/qna/{it['slug']}.html?src=blog",
                    "texts": [it.get("answer", "")] + [x.get("text", "") for x in it.get("details", [])]})
    return out


def cmd_next_ask(n: int) -> None:
    """질문 글 대상: 걱정(= 손님이 한 질문)과 사진이 있는 깊은 사례인데, 그 지역이 쉬는 중이라 걱정 글이 못 되고 있는 실제 거래."""
    state = load_state()
    cs = cases()
    by_slug = {c["slug"]: c for c in cs}
    drafts = all_drafts()
    asks = sorted(with_asks([d for d in outside_posts(state) if d["kind"] == "ask"]), key=post_key)
    asks = [d for d in asks if d["kind"] == "ask"]
    _, pub, _ = stock_now(state)
    week = [d for d in asks if d["date"] and 0 <= (today() - d["date"]).days < 7]
    print(f"최근 7일에 쓴 질문 글 {len(week)}편 / 한 주 {ASK_WEEK_CAP}편")
    drafted = {d["slug"] for d in with_asks(drafts + outside_posts(state)) if d["slug"]}
    busy = busy_regions(drafts, by_slug, pub, state)
    gu_dir = ROOT / "gu"
    cands = []
    for c in cs:
        st = c.get("story") or {}
        if not is_deep(c) or c["slug"] in drafted or c["slug"] in state["skip"]:
            continue
        if not st.get("걱정") or not c.get("photos") or not (gu_dir / gu_file(c["sido"], c["sigungu"])).exists():
            continue
        reg = prefix(c["sido"], c["sigungu"])
        if reg not in busy:
            continue                                  # 지역이 쉬지 않으면 걱정 글 몫(next)
        cands.append((c.get("date") or c.get("added") or "", c["slug"], c, reg))
    cands.sort(key=lambda x: x[:2], reverse=True)     # 최근 거래부터
    print(f"쓸 수 있는 거래 {len(cands)}건(걱정·사진이 있는데 지역이 쉬는 중): "
          + " · ".join(f"{reg} {c.get('car') or ''}".strip() for _, _, c, reg in cands))
    if len(week) >= ASK_WEEK_CAP:
        print("대상 0건: 이번 주 몫을 다 썼습니다.")
        return
    folder = ASK_DIR / today().isoformat()
    used_n = sorted(int(p.name[0]) for p in folder.glob("[0-9]_*.md")) if folder.exists() else []
    start = (used_n[-1] + 1) if used_n else 1
    picks = cands[:max(0, min(n, ASK_WEEK_CAP - len(week), 10 - start))]
    if asks:
        print("\n[지금까지 쓴 질문 글 — 같은 질문·같은 제목 꼴·같은 소제목을 쓰지 않음]")
        for d in asks[-6:]:
            print(f"- {d['title']}\n  질문: {d['ask_q']}\n  소제목: {' / '.join(d['headings'])}")
    qs = qna_public()
    if qs:
        print("\n[사이트 질문 사전에 이미 있는 질문 — 같은 질문이면 문장은 새로 쓰고 글 끝에서 그 쪽으로 링크]")
        for q in qs:
            print(f"- {q['q']} → {q['url']}")
    for i, (_, _, c, reg) in enumerate(picks):
        fn = f"docs/blog-asks/{today().isoformat()}/{start + i}_{reg.replace(' ', '')}.md"
        print(f"\n===== 대상 {i + 1}: 질문 글 · 지역 쉬는 까닭: {busy[reg]} =====")
        print(f"쓸 파일: {fn}")
        print(json.dumps(packet(c), ensure_ascii=False, indent=1))
    if picks:
        print("\n쓴 뒤: python scripts/blog_drafts.py check <파일> → 오류 0건. 규칙: docs/blog-draft-rules.md 10절."
              " 예약한 뒤에는 data/blog_drafts.json 의 outside_posts 에 파일·공개 날짜를 적습니다.")


# ── 사진 글(B형) ───────────────────────────────────────────────────────────────
def iso_day(v) -> date | None:
    """'2026-11-20' 꼴이면 날짜, 아니면 None(비었거나 '미상')."""
    try:
        return date.fromisoformat((v or "")[:10])
    except ValueError:
        return None


def faq_items() -> list[dict]:
    return (load(ROOT / "data" / "faq_pool.json", {}) or {}).get("items", [])


def post_key(d: dict) -> tuple:
    """쓴 순서. 발행판 밖에서 예약한 글은 같은 날 초안보다 앞으로 친다."""
    return (d["date"] or date.min, "" if d.get("outside") else d["rel"])


def photo_posts(drafts: list[dict], state: dict) -> list[dict]:
    """사진 글 전부(초안 + 발행판 밖에서 예약한 글), 쓴 날 순."""
    rows = [d for d in drafts if d["kind"] == "photo" and d["rel"] not in state["dead_drafts"]]
    rows += [d for d in outside_posts(state) if d["kind"] == "photo"]
    return sorted(rows, key=post_key)


def photo_questions(posts: list[dict], k: int = 6) -> list[dict]:
    """'많이 물으시는 것' 후보: 실제 통화 질문 가운데 바로 앞 글들에서 안 쓴 것, 그다음 사진 글에 덜 쓴 것부터 k개."""
    used = {}
    for d in posts:
        for a in d["asks"]:
            used[a] = used.get(a, 0) + 1
    recent = {a for d in posts[-PHOTO_RECENT:] for a in d["asks"]}
    items = [it for it in faq_items() if not FAQ_SKIP_RE.search(it["q"])]
    items.sort(key=lambda it: (it["q"] in recent, used.get(it["q"], 0)))    # 같으면 풀에 적힌 순서
    return [{"물음": it["q"], "답(사실은 그대로 두고 문장만 블로그 말투로)": it["a"], "사진 글에 쓴 횟수": used.get(it["q"], 0)}
            for it in items[:k]]


def inquiry_counts() -> dict:
    """구 페이지 파일 이름 → 최근 PHOTO_INQUIRY_DAYS 일 문의 건수(deep_gu 와 같은 자료). 못 읽으면 빈 것."""
    try:
        import deep_gu
        c, _, _ = deep_gu.counts(PHOTO_INQUIRY_DAYS)
        return {k: v["n"] for k, v in c.items()}
    except Exception:
        return {}


def photo_packet(c: dict) -> dict:
    """사진 글 재료. 걱정·확인·고른 쪽·처리 같은 사연 칸은 일부러 넣지 않는다(기록이 없거나, 결과를 쓰지 않으므로).
    날짜를 모르는 사례(2026-12-02)는 "그날" 대신 "예전에"로 쓰라고 알린다(연·월을 짐작해 쓰지 않음)."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", c.get("date") or ""):
        when_car = {"그날(첫 문장에 이대로)": f"{int(c['date'][:4])}년 {int(c['date'][5:7])}월"}
    else:
        when_car = {"그날": "모름 — 연·월이나 '최근·얼마 전'을 쓰지 말고, 첫 문장에 '예전에'로 지나간 일임만 밝힘"
                           "(예: \"예전에 ○○ ○○동에서 2008년식 아반떼를 정리했어요.\")"}
    gus = load(ROOT / "data" / "gu.json", [])
    g = next((x for x in gus if (x["sido"], x["sigungu"]) == (c["sido"], c["sigungu"])), None) or {}
    facts = {k: v for k, v in c.get("facts", []) if k in ("차종", "연식", "시동", "운행", "문의 내용")}
    facts["상황 한 줄"] = c.get("situation") or ""
    chk = g.get("checked_on") or ""
    when = f"{int(chk[:4])}년 {int(chk[5:7])}월 확인" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", chk) else ""
    info = [{"label": r.get("label"), "value": r.get("value"), "source": r.get("source"), "확인한 때": when}
            for r in g.get("public_info", []) if r.get("grade") == "opened" and "말소" in (r.get("label") or "")]
    base = load(ROOT / "data" / "site_config.json")["site_base_url"].rstrip("/")
    return {
        "사례": c["slug"], **when_car,
        "지역": " ".join(x for x in (c["sido"], c["sigungu"], c.get("dong")) if x), "차": c.get("car"),
        "사례 칸(지나간 일로 쓸 수 있는 것은 이것과 사진에 보이는 것뿐)": facts,
        "사진(한 장씩 열어 보고 고름)": [f"cases/images/{p}" for p in c.get("photos", [])],
        "구 페이지 링크": f"{base}/gu/{gu_file(c['sido'], c['sigungu'])}?src=blog",
        "구 페이지 소개(동네 사정 한 줄은 여기 적힌 것만, 문장은 다시 씀)": g.get("intro") or "",
        "말소 관청(공식 페이지를 직접 연 것만 — 쓸 때 출처와 확인한 때를 같이)": info,
    }


def cmd_next_photo(n: int) -> None:
    state = load_state()
    cs = cases()
    by_slug = {c["slug"]: c for c in cs}
    drafts = all_drafts()
    stock, pub, note = stock_now(state)
    pstock = [d for d in stock if d["kind"] == "photo"]
    print(f"쌓인 초안(안 나감) {len(stock)}편 / 한도 {STOCK_CAP}편 · 그중 사진 글 {len(pstock)}편 / 한도 {PHOTO_STOCK_CAP}편" + note)
    if len(stock) >= STOCK_CAP or len(pstock) >= PHOTO_STOCK_CAP:
        print("대상 0건: 한도가 차서 오늘은 사진 글을 쓰지 않습니다.")
        return
    week = [d for d in drafts if d["kind"] == "photo" and d["date"] and 0 <= (today() - d["date"]).days < 7]
    if len(week) >= PHOTO_WEEK_CAP:
        print(f"대상 0건: 최근 7일에 사진 글을 {len(week)}편 썼습니다(주 {PHOTO_WEEK_CAP}편까지 — 쓸 수 있는 지역이 바닥나지 않게).")
        return
    drafted = {d["slug"] for d in with_asks(drafts + outside_posts(state)) if d["slug"]}
    busy = busy_regions(drafts, by_slug, pub, state)
    hold = set()     # 걱정 글 몫으로 남겨 두는 지역
    for c in cs:
        if c["slug"] in drafted or c["slug"] in state["skip"]:
            continue
        st = c.get("story") or {}
        day = iso_day(c.get("date"))
        recent_deal = bool(day) and (today() - day).days <= PHOTO_HOLD_DAYS
        if recent_deal or (st.get("걱정") and c.get("photos")):
            hold.add(prefix(c["sido"], c["sigungu"]))
    asked = inquiry_counts()
    gu_dir = ROOT / "gu"
    why_not = {"걱정이 적힌 사례(걱정 글 몫)": 0, f"사진 {PHOTO_MIN}장 미만": 0, "구 페이지 없음": 0,
               "이미 초안·건너뜀": 0, "지역 쉬는 중": 0, "걱정 글 몫으로 남긴 지역": 0}
    cands = []
    for c in cs:
        st = c.get("story") or {}
        reg = prefix(c["sido"], c["sigungu"])
        gf = gu_file(c["sido"], c["sigungu"])
        if c["slug"] in drafted or c["slug"] in state["skip"]:
            why_not["이미 초안·건너뜀"] += 1
        elif st.get("걱정"):
            why_not["걱정이 적힌 사례(걱정 글 몫)"] += 1
        elif len(c.get("photos", [])) < PHOTO_MIN:
            why_not[f"사진 {PHOTO_MIN}장 미만"] += 1
        elif not (gu_dir / gf).exists():
            why_not["구 페이지 없음"] += 1
        elif reg in busy:
            why_not["지역 쉬는 중"] += 1
        elif reg in hold:
            why_not["걱정 글 몫으로 남긴 지역"] += 1
        else:
            # 같은 지역 안에서는 최근 날짜 먼저, 날짜를 모르는 사례(2026-12-02 옛사진)는 맨 뒤
            dkey = "".join(chr(255 - ord(ch)) for ch in c["date"]) if c.get("date") else "￿"
            cands.append((-asked.get(gf, 0), -top_keyword(c["sido"], c["sigungu"])[1],
                          dkey, c["slug"], c, asked.get(gf, 0)))
    cands.sort(key=lambda x: x[:4])
    room = min(STOCK_CAP - len(stock), PHOTO_STOCK_CAP - len(pstock), PHOTO_WEEK_CAP - len(week))
    folder = DRAFTS / today().isoformat()
    used_n = sorted(int(p.name[0]) for p in folder.glob("[0-9]_*.md")) if folder.exists() else []
    start = (used_n[-1] + 1) if used_n else 1
    if start > 9:
        print("대상 0건: 오늘 폴더의 파일 번호(1~9)를 다 썼습니다.")
        return
    picks, seen = [], set()
    for *_, c, n_asked in cands:
        reg = prefix(c["sido"], c["sigungu"])
        if reg in seen:
            continue
        seen.add(reg)
        picks.append((c, reg, n_asked))
        if len(picks) >= min(n, room, 10 - start):
            break
    regions = len({prefix(c["sido"], c["sigungu"]) for *_, c, _ in cands})
    print(f"대상 {len(picks)}건 (쓸 수 있는 사진 사례 {len(cands)}건 · {regions}개 지역 · 못 쓰는 까닭: "
          + ", ".join(f"{k} {v}" for k, v in why_not.items()) + ")")
    if not picks:
        return
    posts = photo_posts(drafts, state)
    recent = posts[-PHOTO_RECENT:]
    if recent:
        print(f"\n[바로 앞 사진 글 {len(recent)}편 — 주제·제목 꼴·첫 문장·소제목이 이것들과 달라야 함]")
        for d in recent:
            first = next((l for l in d["lines"] if len(l) >= 8), "")
            print(f"- ({d['topic'] or '주제 없음'}) {d['title']}\n  첫 문장: {first[:60]}\n  소제목: {' / '.join(d['headings'])}")
    base = load(ROOT / "data" / "site_config.json")["site_base_url"].rstrip("/")
    used_topics = {d["topic"] for d in recent}
    print("\n[주제 표 — 사진을 보고 그 차와 맞는 것 하나. 머리말 \"- 주제:\" 에 이름 그대로. 사실은 여기 적힌 것만, 문장은 블로그 말투로 다시]")
    for t in PHOTO_TOPICS:
        if t["key"] in used_topics:
            continue
        print(f"- {t['key']} | 어떤 차: {t['when']}\n  안내 링크 줄: {t['guide'][1]} 안내: {base}/guide/{t['guide'][0]}?src=blog")
        for line in t["say"]:
            print(f"  · {line}")
    if used_topics:
        print("(바로 앞 글들에서 써서 이번에는 못 쓰는 주제: " + ", ".join(k for k in PHOTO_TOPIC_KEYS if k in used_topics) + ")")
    print("\n[많이 물으시는 것 후보 — 실제 통화 질문. 주제와 이어지는 것 1~2개. 머리말 \"- 물음:\" 에 질문 글자 그대로]")
    print(json.dumps(photo_questions(posts), ensure_ascii=False, indent=1))
    for i, (c, reg, n_asked) in enumerate(picks):
        fn = f"docs/blog-drafts/{today().isoformat()}/{start + i}_{reg.replace(' ', '')}.md"
        vol = top_keyword(c["sido"], c["sigungu"])[1]
        tag = f"최근 {PHOTO_INQUIRY_DAYS}일 문의 {n_asked}건 · " if n_asked else ""
        print(f"\n===== 대상 {i + 1}: 사진 글 · {tag}제목 맨 앞 \"{title_heads(reg)[0]}\" (한 달 검색 {vol or '적음'}) =====")
        print(f"쓸 파일: {fn}")
        print(json.dumps(photo_packet(c), ensure_ascii=False, indent=1))
    print("\n쓴 뒤: python scripts/blog_drafts.py check <파일> → 오류 0건이어야 올립니다. 규칙: docs/blog-draft-rules.md 8절")


def check_photo(d: dict, c: dict | None, posts: list[dict]) -> tuple[list[str], list[str]]:
    """사진 글(B형)에만 보는 것."""
    err, warn = [], []
    if c:
        if (c.get("story") or {}).get("걱정"):
            warn.append("이 사례에는 걱정이 적혀 있음 — 걱정 글(A형)로 쓸 수 있는 사례")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", c.get("date") or ""):
            ym = f"{int(c['date'][:4])}년 {int(c['date'][5:7])}월"
            if not any(ym in l for l in d["lines"][:3]):
                err.append(f"첫 두 문장에 그날(\"{ym}\")이 없음 — 옛 날짜를 숨기지 않고 밝힘")
        else:  # 날짜를 모르는 사례(2026-12-02 옛사진 폴더): 지나간 일임을 "예전에"로 밝히고, 때를 짐작해 쓰지 않는다
            head = "\n".join(d["lines"][:3])
            if "예전" not in head:
                err.append("날짜를 모르는 사례 — 첫 두 문장에 \"예전에\"로 지나간 일임을 밝힘(연·월은 쓰지 않음)")
            if (m := UNDATED_GUESS_RE.search(head)):
                err.append(f"날짜를 모르는 사례인데 첫머리에 때를 짐작한 말: \"{m.group(0)}\" — 날짜를 지어내지 않음")
    if len(d["photos"]) < PHOTO_USE_MIN:
        err.append(f"사진 {len(d['photos'])}장 — 사진 글은 {PHOTO_USE_MIN}장 이상")
    for k in sorted(d["photos"]):
        note = d["photo_notes"].get(k, "").strip()
        if not note:
            err.append(f"머리말 사진{k} 줄 끝에 (무엇이 보이는지) 설명이 없음")
        elif (m := PHOTO_BAD_SHOT_RE.search(note)):
            err.append(f"사진{k} 설명에 \"{m.group(0)}\" — 계기판·실내·서류·폐차장 사진은 쓰지 않음")
    earlier = [o for o in posts if o["path"] != d["path"] and post_key(o) < post_key(d)][-PHOTO_RECENT:]
    if not d["topic"]:
        err.append("머리말에 \"- 주제: <이름>\" 줄이 없음 (이름: " + " · ".join(PHOTO_TOPIC_KEYS) + ")")
    elif d["topic"] not in PHOTO_TOPIC_KEYS:
        err.append(f"주제 \"{d['topic']}\" 는 주제 표에 없음 (이름: " + " · ".join(PHOTO_TOPIC_KEYS) + ")")
    elif (hit := next((o for o in reversed(earlier) if o["topic"] == d["topic"]), None)):
        err.append(f"바로 앞 사진 글 {PHOTO_RECENT}편 안에 같은 주제(\"{d['topic']}\")가 있음: {hit['rel']}")
    pool = {it["q"] for it in faq_items()}
    if not d["asks"]:
        err.append("머리말에 \"- 물음: <통화 질문 글자 그대로>\" 줄이 없음(한두 개, 둘이면 ' / ' 로 나눔)")
    for a in d["asks"]:
        if a not in pool:
            err.append(f"물음이 data/faq_pool.json 에 없음: \"{a}\" (질문 글자 그대로 적기)")
        elif FAQ_SKIP_RE.search(a):
            err.append(f"사진 글에 쓰지 않는 물음: \"{a}\"")
        elif any(a in o["asks"] for o in earlier):
            warn.append(f"바로 앞 사진 글 {PHOTO_RECENT}편에서 쓴 물음: \"{a}\" (다른 질문이 있으면 그쪽으로)")
    if len(d["asks"]) > 2:
        warn.append(f"물음 {len(d['asks'])}개(한두 개 권함)")
    txt = d["title"] + "\n" + d["text"]
    if (m := PHOTO_QUOTE_RE.search(txt)):
        err.append(f"이 차 손님의 말·걱정처럼 쓴 문장: \"{m.group(0)}\" — 기록이 없어 쓰지 않음('많이 물으시는 것'으로 일반 질문만)")
    if (m := PHOTO_RESULT_RE.search(txt)):
        err.append(f"이 차가 폐차였는지 수출이었는지 쓴 문장: \"{m.group(0)}\" — 결과는 쓰지 않음('정리했어요'·'두 쪽을 같이 알아봐요'로)")
    if d["lines"] and d["lines"][0][:1] in "\"'“‘「":
        err.append("첫 문장이 따옴표로 시작 — 사진 글은 그날의 차로 시작")
    for w, s in state_sentences(d):
        err.append(f"차 상태 낱말 \"{w}\" 이 본문 문장에 있음: \"{s[:40]}\" — 주간꾸러미가 근거를 못 찾아 문장째 "
                   "지움(blog-board-facts ⑨-2·⑨-7). 이 차의 상태는 [사진 N: …] 설명 줄에만 쓰고, 본문은 상태 낱말 없이"
                   "(일반 안내면 '…수 있어요'·'보통 …'·'…차도 ' 꼴로)")
    return err, warn


ASK_ASOF_RE = re.compile(r"20\d\d년 \d{1,2}월(?: \d{1,2}일)?에 확인한 내용이에요")
# 업체 소개 줄(2026-12-23 병한님 "앞으로는 다 '등록 폐차장에서 말소해요'로") — 그날부터 쓰는 글에만 검사
INTRO_FROM = date(2026, 12, 23)
INTRO_OLD_RE = re.compile(r"등록 폐차장과 함께 진행")
INTRO_NEW = "등록 폐차장에서 말소"


def check_intro(d: dict, c: dict | None) -> list[str]:
    if not d.get("date") or d["date"] < INTRO_FROM:
        return []
    err = []
    if INTRO_OLD_RE.search(d["body"]):
        err.append('업체 소개 줄은 "등록 폐차장에서 말소해요."로 씀(5절) — "…등록 폐차장과 함께 진행해요"는 옛 문구')
    if ((c or {}).get("story") or {}).get("고른쪽") == "수출" and INTRO_NEW in d["body"]:
        err.append('수출로 끝난 거래의 글에는 "등록 폐차장에서 말소해요." 줄을 넣지 않음(5절)')
    return err


def check_ask(d: dict, others: list[dict]) -> tuple[list[str], list[str]]:
    """질문 글만의 검사(10절). 제목·링크·분량은 check_one 이 본다."""
    err, warn = [], []
    if not d["ask_q"]:
        err.append("머리말에 '- 질문: (손님이 한 질문)' 줄이 없음")
    basis = d["basis"]
    if not basis.startswith(("공식", "실무")):
        err.append("머리말에 '- 답의 근거: 공식 <.go.kr 주소> (연 날짜)' 또는 '- 답의 근거: 실무(폐차119가 진행하는 방식)' 줄이 없음")
    elif basis.startswith("공식"):
        urls = ASK_OFFICIAL_RE.findall(basis)
        if not urls:
            err.append("'- 답의 근거: 공식' 줄에 직접 연 공식 주소(.go.kr)가 없음")
        elif not any(u in d["body"] for u in urls):
            err.append("공식 근거 주소가 본문에 없음 — 읽는 사람이 눌러 볼 수 있게 '이름: 주소' 한 줄로")
        if not re.search(r"20\d\d-\d\d-\d\d", basis):
            err.append("'- 답의 근거: 공식' 줄에 원문을 연 날짜(YYYY-MM-DD)가 없음")
    elif (m := ASK_LAW_RE.search(d["text"])):
        warn.append(f"법·세금 얘기가 있음(\"{m.group(0)}\") — 답 자체가 법·세금·보험이면 공식 원문을 열고 '공식'으로 적을 것"
                    "(5절 고정 문구를 한 줄 곁들인 것이면 그대로 둠)")
    first = next((l for l in d["lines"] if len(l) >= 8), "")
    if first.endswith("?"):
        err.append("첫 문장은 답이어야 함(질문으로 시작하지 않음 — 질문은 제목에 있음)")
    for h in d["headings"]:
        if ASK_FLOW_HEAD_RE.search(h):
            err.append(f"'○○에서는 이렇게' 칸은 질문 글에 넣지 않음: \"{h}\" (걱정 글·사진 글과 뼈대가 달라야 함)")
    if not 3 <= len(d["headings"]) <= 5:
        err.append(f"질문 글 소제목(■)은 3~5개 — 지금 {len(d['headings'])}개")
    if not ASK_ASOF_RE.search(d["body"]):
        err.append("링크 줄 앞에 '○○○○년 ○월에 확인한 내용이에요.' 줄이 없음(10-3 — 언제 확인한 글인지 보이게)")
    if sum(1 for h in d["headings"] if h.rstrip().endswith("?")) < 2:
        warn.append("질문 꼴 소제목(■ …?)이 2개보다 적음 — 이야기 칸·정리 칸을 뺀 소제목은 손님이 물을 법한 질문으로(10-3)")
    for o in others:
        if o["path"] == d["path"]:
            continue
        if d["slug"] and o["slug"] == d["slug"]:
            err.append(f"{o['rel']} 가 같은 거래로 쓴 글 — 한 거래 = 글 한 편")
        if o.get("kind") == "ask" and d["ask_q"] and norm(o.get("ask_q", "")) == norm(d["ask_q"]):
            err.append(f"{o['rel']} 와 같은 질문 — 한 질문 = 글 한 편")
    flat = re.sub(r"\s+", " ", d["text"])
    for q in qna_public():
        for t in q["texts"]:
            for sent in re.split(r"(?<=[.?!])\s+", (t or "").strip()):
                sent = sent.strip()
                if len(sent) >= 20 and sent in flat:
                    err.append(f"사이트 질문 사전 쪽 문장을 그대로 옮김: \"{sent[:30]}…\" (새 문장으로)")
    return err, warn


def cmd_zoom(files: list[str]) -> int:
    """사진을 네 조각(겹치게)으로 잘라 두 배로 키워 .cases_staging/blog_zoom/ 에 둔다 — 뒤에 선 차 번호판·간판·사람을 찾을 때."""
    try:
        from PIL import Image
    except ImportError:
        print("pillow 가 없음: python -m pip install -q pillow")
        return 1
    ZOOM_DIR.mkdir(parents=True, exist_ok=True)
    bad = 0
    for f in files:
        p = Path(f)
        p = p if p.is_absolute() else (ROOT / f)
        if not p.exists():
            print(f"{f}: 파일이 없음")
            bad += 1
            continue
        im = Image.open(p).convert("RGB")
        w, h = im.size
        cw, ch = int(w * 0.56), int(h * 0.56)      # 가운데가 두 조각에 다 들어가게 조금 겹침
        boxes = [(0, 0, cw, ch), (w - cw, 0, w, ch), (0, h - ch, cw, h), (w - cw, h - ch, w, h)]
        outs = []
        for i, b in enumerate(boxes, 1):
            t = im.crop(b)
            t = t.resize((t.width * 2, t.height * 2), Image.LANCZOS)
            o = ZOOM_DIR / f"{p.stem}_z{i}.jpg"
            t.save(o, "JPEG", quality=88)
            outs.append(o.relative_to(ROOT).as_posix())
        print(f"{p.relative_to(ROOT).as_posix()} ({w}x{h}) → " + " ".join(outs) + "  (왼쪽 위·오른쪽 위·왼쪽 아래·오른쪽 아래)")
    return 1 if bad else 0


def body_len(d: dict) -> int:
    return len(re.sub(r"\s", "", d["text"]))


def check_one(d: dict, others: list[dict], by_slug: dict, posts: list[dict] | None = None) -> tuple[list[str], list[str]]:
    err, warn = [], []
    c = by_slug.get(d["slug"])
    photo = d.get("kind") == "photo"       # 사진 글(B형): 얇은 사례로 쓰고, 분량·검사가 조금 다르다
    ask = d.get("kind") == "ask"           # 질문 글: 제목이 손님 질문, 첫 문장이 답(10절)
    if not d["has_sep"]:
        err.append("'==========' 구분선이 없음")
    err += check_intro(d, c)
    if not d["title"]:
        err.append("'제목 후보 1:' 줄이 없음")
    if not d["slug"]:
        err.append("'- 사례: <slug>' 줄이 없음")
    elif not c:
        err.append(f"사례 {d['slug']} 가 cases/index.json 에 없음")
    elif not is_deep(c) and not photo:
        err.append("깊은 사례가 아님(얇은 사례로는 쓰지 않음)")
    if not re.fullmatch(r"\d_[^_\s]+\.md", d["path"].name):
        err.append("파일 이름은 '한 자리 숫자_지역.md' (주간꾸러미가 이 꼴만 읽음)")
    if c:
        reg = prefix(c["sido"], c["sigungu"])
        head = f"{reg} 폐차장"
        short = reg.split()[-1]
        short = re.sub(r"(시|군|구)$", "", short) if len(short) > 2 else short
        cnt = d["text"].count(short)
        tags = d["tags"].split()
        if ask:
            m = re.fullmatch(r"(.+\?)\s*\(([^()]+)\)", d["title"])
            if not m:
                err.append("질문 글 제목은 \"손님 질문? (지역 ○○년식 차종)\" 꼴 — 물음표로 끝나는 질문 + 끝 괄호")
            elif short not in m.group(2) or "년식" not in m.group(2):
                err.append(f"제목 끝 괄호에 지역(\"{short}\")과 \"○○년식 차종\"을 넣을 것")
            if d["title"].startswith(head):
                err.append(f"질문 글 제목은 \"{head}\"로 시작하지 않음(지역 글과 꼴이 달라야 함)")
            if not ASK_TITLE[0] <= len(d["title"]) <= ASK_TITLE[1]:
                warn.append(f"제목 {len(d['title'])}자({ASK_TITLE[0]}~{ASK_TITLE[1]}자 권함)")
            if not tags:
                err.append("맨 아래 태그 줄이 없음")
            elif not 6 <= len(tags) <= 10:
                warn.append(f"태그 {len(tags)}개(6~10개 권함)")
            if cnt < 1:
                warn.append(f"본문에 지역 이름 '{short}'이 없음(이 질문이 나온 차를 말할 때 한 번은)")
            elif cnt > ASK_REGION_MAX:
                warn.append(f"본문에 지역 이름 '{short}'이 {cnt}번 — 질문 글은 지역을 되풀이하지 않음({ASK_REGION_MAX}번 안쪽)")
        else:
            heads = title_heads(reg)
            if not d["title"].startswith(tuple(heads)):
                err.append("제목이 " + " 또는 ".join(f'"{h}"' for h in heads) + "로 시작해야 함")
            elif len(heads) > 1 and not d["title"].startswith(heads[0]):
                warn.append(f"이 지역은 손님이 \"{heads[0]}\"으로 더 많이 찾음 — 제목을 그 말로 시작하기를 권함")
            tag0 = "#" + reg.replace(" ", "") + "폐차장"
            if not tags:
                err.append("맨 아래 태그 줄이 없음")
            else:
                if tags[0] != tag0:
                    err.append(f"첫 태그는 {tag0}")
                if not 8 <= len(tags) <= 10:
                    warn.append(f"태그 {len(tags)}개(8~10개 권함)")
            if cnt < 3:
                warn.append(f"본문에 지역 이름 '{short}'이 {cnt}번(3번은 넘게)")
            elif cnt > 12:
                warn.append(f"본문에 지역 이름 '{short}'이 {cnt}번 — 되풀이가 많음(12번 안쪽)")
        # 사례 페이지 문장을 그대로 옮기지 않기
        st = c.get("story") or {}
        src = [st.get("걱정"), st.get("이유"), st.get("끝한줄"), c.get("situation"), c.get("method"), c.get("summary")] + list(st.get("확인") or [])
        flat = re.sub(r"\s+", " ", d["text"])
        for s in src:
            for sent in re.split(r"(?<=[.?!])\s+", (s or "").strip()):
                sent = sent.strip()
                if len(sent) >= 20 and sent in flat:
                    err.append(f"사례 페이지 문장을 그대로 옮김: \"{sent[:30]}…\" (블로그 말투로 다시 쓰기)")
    if len(d["title"]) > 50:
        warn.append(f"제목 {len(d['title'])}자(50자 안쪽 권함)")
    # 사진
    if not d["photos"]:
        err.append("사진이 없음(주간꾸러미가 '사진 없음'으로 뺌)")
    marks = re.findall(r"^\[사진 (\d): .+\]$", d["body"], re.M)
    for k, rel in d["photos"].items():
        if not (ROOT / rel).exists():
            err.append(f"사진{k} 파일이 없음: {rel}")
        if c and Path(rel).name not in c.get("photos", []):
            err.append(f"사진{k} 는 이 사례의 사진이 아님: {rel}")
        if k not in marks:
            err.append(f"본문에 [사진 {k}: 설명] 줄이 없음")
    for k in marks:
        if k not in d["photos"]:
            err.append(f"[사진 {k}] 에 맞는 '사진{k} = cases/images/…' 줄이 머리말에 없음")
    for ls in d["paras"]:
        if ls and ls[0].startswith("[인용구]") and len(ls) > 1:
            err.append("[인용구] 는 한 줄짜리 문단으로(뒤 줄은 꾸러미가 버림)")
    # 소제목
    hs = d["headings"]
    if not 2 <= len(hs) <= 5:
        err.append(f"소제목(■) {len(hs)}개 — 2~5개")
    if sum(any(w in h for w in FOLD_WORDS) for h in hs) >= 3:
        err.append("'고를·절차·조기폐차·압류'가 든 소제목이 3개 이상 — 꾸러미가 2개로 접어 버림(2개까지)")
    # 링크·연락
    links = [re.match(r"^(.+?): (https?://\S+)$", l) for l in d["lines"]]
    links = [(m.group(1), m.group(2)) for m in links if m]
    gu_links = [u for _, u in links if "/gu/" in u]
    if ask:
        if not any("/qna/" in u or "/guide/" in u for _, u in links):
            err.append("사이트 질문 사전 쪽이나 안내 글 링크 줄('○○: https://pyecha119.com/qna/…?src=blog' 또는 /guide/)이 없음")
    elif not gu_links:
        err.append("그 지역 구 페이지 링크 줄('○○ 폐차 안내: https://pyecha119.com/gu/…?src=blog')이 없음")
    for _, u in links:
        if "pyecha119.com/" not in u:
            if ask and ASK_OFFICIAL_RE.fullmatch(u):
                continue                    # 질문 글의 공식 근거 링크(.go.kr)
            err.append(f"우리 사이트 밖 링크: {u}")
            continue
        if "src=blog" not in u:
            err.append(f"링크에 ?src=blog 가 없음: {u}")
        rel = unquote(u.split("pyecha119.com/", 1)[1].split("?")[0])
        if rel and not (ROOT / rel).exists():
            err.append(f"없는 페이지로 가는 링크: {rel}")
    if CONTACT not in d["lines"]:
        err.append(f"연락 줄이 없음: \"{CONTACT}\" (한 줄 그대로)")
    # 금지 표현
    txt = d["title"] + "\n" + d["text"] + "\n" + d["tags"]
    for name, rx in (("금액", AMOUNT_RE), ("결과 약속", build_cases.PROMISE_RE), ("최고가·1등 류", check_pages.PAGE_BAN_RE),
                     ("견인비는 '견인비는 따로 없어요'·'견인비 따로 없음' 두 꼴만", check_pages.TOW_BAN_RE),
                     ("협력업체·출장 방문 류", check_pages.BODY_BAN_RE),
                     ("매매", case_story.SALE_RE), ("보험 견인", case_story.INSURANCE_TOW_RE), ("개인 상담 사정(법인·서류 없이 등)", case_story.PRIVATE_RE),
                     ("차량번호·번지·동호수", PLATE_ADDR_RE), ("나이·성별", AGE_SEX_RE)):
        m = rx.search(txt)
        if m:
            err.append(f"금지 표현({name}): \"{m.group(0)}\"")
    m = ROAD_RE.search(txt)
    if m:
        warn.append(f"주소처럼 보이는 글자: \"{m.group(0)}\" (도로명·번지는 쓰지 않음)")
    for w in BAN_WORDS:
        if w in txt:
            err.append(f"금지 낱말: \"{w}\" (주간꾸러미가 뺌)")
    if "차령초과" in txt and (m := AGE_RULE_RE.search(txt)):
        err.append(f"차령초과말소 기준을 틀리게 적음: \"{m.group(0)}\" — 승용차는 경차도 11년, 10년은 승합차와 경형·소형 화물차"
                   "(docs/blog-draft-rules.md 5절)")
    for m in PHONE_RE.finditer(txt):
        if re.sub(r"\D", "", m.group(0)) not in OUR_PHONES:
            err.append(f"우리 번호가 아닌 전화번호: {m.group(0)}")
    m = build_cases.EXPORT_CLAIM_RE.search(txt)
    if m:
        warn.append(f"수출 단정처럼 읽힐 수 있음: \"{m.group(0)}\" — 이 차 얘기면 '수출 쪽도 알아봤지만'처럼, 일반 규칙(압류 있는 차)이면 그대로")
    m = case_story.OVERCLAIM_RE.search(txt)
    if m:
        warn.append(f"넓게 단정하는 말: \"{m.group(0)}\"")
    n = body_len(d)
    lo, hi = PHOTO_LEN if photo else (ASK_LEN if ask else (1100, 2400))
    if n < (600 if ask else 900):
        err.append(f"본문 {n}자 — 너무 짧음(공백 빼고 {lo:,}~{hi:,}자)")
    elif not lo <= n <= hi:
        warn.append(f"본문 {n}자(공백 빼고 {lo:,}~{hi:,}자 권함)")
    if photo:
        e2, w2 = check_photo(d, c, posts or [])
        err += e2
        warn += w2
    if ask:
        e2, w2 = check_ask(d, others)
        err += e2
        warn += w2
    # 주간꾸러미가 지역을 못 맞추면 이 차의 근거(사례 메모·거래 노트·통화표)를 못 읽어 차 상태 문장을 문장째 지운다(⑨-7 ③, 2026-12-03)
    if c and not ask and not bundle_region_ok(d, c):     # 질문 글은 꾸러미(발행판)를 거치지 않는다
        gu_words = (c.get("sigungu") or "").split()
        hint = c.get("dong") or (gu_words[-1] if gu_words else "")
        how = f"제목 괄호 안 맨 앞에 \"{hint}\"처럼 동(없으면 구·읍·면) 이름을 띄어 써서 넣을 것" if hint else "제목 괄호 안에 동·구 이름을 넣을 것"
        gone = [] if photo else state_sentences(d)      # 사진 글의 상태 문장은 check_photo 가 이미 오류로 냄
        if gone:
            err.append(f"주간꾸러미가 이 글의 지역(파일 이름 \"{d['region']}\")을 사례의 지역과 못 맞춰, 차 상태 문장 {len(gone)}개가 "
                       f"발행판에서 문장째 지워짐: \"{gone[0][1][:30]}\" — {how} (blog-board-facts ⑨-7 ③)")
        else:
            warn.append(f"주간꾸러미가 이 글의 지역(파일 이름 \"{d['region']}\")을 사례의 지역과 못 맞춤 — {how}"
                        "(지금은 지워질 문장이 없어 그대로 둬도 됨)")
    # 꾸러미는 차종을 제목의 "○○년식 차종"(또는 "— 차종")에서 읽고, 못 읽으면 근거가 없는 것으로 본다(⑨-7 ③)
    if c and not photo and not ask and not re.search(r"년식\s*\S|—\s*\S", d["title"]):
        gone = state_sentences(d)
        if gone:
            err.append(f"제목에 \"○○년식 차종\"이 없어 주간꾸러미가 차를 못 읽음 — 차 상태 문장 {len(gone)}개가 발행판에서 문장째 지워짐: "
                       f"\"{gone[0][1][:30]}\". 제목 괄호에 연식을 넣을 것 (blog-board-facts ⑨-7 ③)")
    # 다른 초안과 겹침 (주간꾸러미 shared_run·skeleton 과 같은 기준)
    la = d["cmp_lines"]
    skel = tuple(re.sub(r"[가-힣]+(시|군|구)?\s*폐차장", "○○폐차장", h) for h in hs)
    first = next((l for l in d["lines"] if len(l) >= 8), "")
    for o in others:
        if o["path"] == d["path"]:
            continue
        lb = o["cmp_lines"]
        sb = {tuple(lb[i:i + 4]) for i in range(len(lb) - 3)}
        run = next((la[i:i + 4] for i in range(len(la) - 3) if tuple(la[i:i + 4]) in sb), None)
        if run:
            err.append(f"{o['rel']} 와 같은 문장이 4줄 연속: \"{run[0][:24]}…\" (꾸러미가 한쪽을 뺌)")
        oskel = tuple(re.sub(r"[가-힣]+(시|군|구)?\s*폐차장", "○○폐차장", h) for h in o["headings"])
        if skel and skel == oskel:
            err.append(f"{o['rel']} 와 소제목 뼈대가 같음")
        ofirst = next((l for l in o["lines"] if len(l) >= 8), "")
        if first and first == ofirst:
            err.append(f"{o['rel']} 와 첫 문장이 같음")
    return err, warn


def cmd_check(files: list[str]) -> int:
    by_slug = {c["slug"]: c for c in cases()}
    state = load_state()
    drafts = all_drafts()
    others = with_asks(drafts + outside_posts(state))      # 발행판 밖에서 예약한 글·질문 글과도 문장·소제목이 겹치면 안 됨
    posts = photo_posts(drafts, state)
    total = 0
    for f in files:
        p = Path(f)
        p = p if p.is_absolute() else (ROOT / f)
        if not p.exists():
            print(f"{f}: 파일이 없음")
            total += 1
            continue
        d = parse_draft(p.resolve())
        out = next((o for o in others if o["path"] == d["path"] and o.get("outside")), None)
        if out:
            d["date"] = out["date"]             # 초안 폴더 밖의 글은 적어 둔 쓴 날로 앞뒤를 가린다
        err, warn = check_one(d, others, by_slug, posts)
        total += len(err)
        kind = " · 사진 글" if d["kind"] == "photo" else (" · 질문 글" if d["kind"] == "ask" else "")
        print(f"{d['rel']}: 오류 {len(err)}건 · 볼 것 {len(warn)}건 · 본문 {body_len(d)}자 · 소제목 {len(d['headings'])} · 사진 {len(d['photos'])}{kind}")
        for e in err:
            print(f"  오류: {e}")
        for w in warn:
            print(f"  볼 것: {w}")
    print(f"오류 {total}건")
    return 1 if total else 0


def cmd_stock() -> None:
    state = load_state()
    pub = public_posts()
    rec = pc_record() if pub is None else None
    if rec:   # 이 컴퓨터는 공개 목록을 못 읽지만 PC 가 낮에 읽어 둔 기록이 있음(클라우드 세션·아침 루틴)
        rows = stock_from_pc(rec, state)
        w = rec["written"]
        note = (f" — PC 기록({w.month}/{w.day} {w:%H:%M}) 기준 · 최근 7일 공개 {rec.get('count_7d', '?')}편"
                f" · 마지막 공개 {rec.get('last') or '없음'} (예약만 걸린 글은 '안 나감'에 들어 있음)")
    else:
        rows = stock_rows(pub, state)
        note = "" if pub is not None else " — 공개 목록을 못 읽어 최근 21일 초안으로 어림(이미 나간 글이 섞여 있을 수 있음)"
    n_photo = sum(d["kind"] == "photo" for d in rows)
    print(f"쌓인 초안(안 나감) {len(rows)}편 / 한도 {STOCK_CAP}편" + (f" · 그중 사진 글 {n_photo}편" if n_photo else "") + note)
    for d in rows:
        print(f"- {d['rel']} · {d['title']}" + (" · 사진 글" if d["kind"] == "photo" else ""))
    outs = outside_posts(state)
    if outs:
        print(f"발행판 밖에서 예약한 글 {len(outs)}편(한도에 세지 않음): "
              + " · ".join(f"{region_of_draft(d, {})} {d['on'].month}/{d['on'].day}" for d in outs))


def cmd_skip(slug: str, reason: str) -> None:
    state = load_state()
    state["skip"][slug] = f"{today().isoformat()} {reason}"
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"건너뜀으로 적음: {slug} — {reason}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("next"); a.add_argument("--n", type=int, default=None)
    a.add_argument("--photo", action="store_true", help="사진 글(B형) 대상")
    a.add_argument("--ask", action="store_true", help="질문 글 대상(지역이 쉬는 중인 실제 거래)")
    a = sub.add_parser("check"); a.add_argument("files", nargs="+")
    a = sub.add_parser("zoom"); a.add_argument("files", nargs="+")
    sub.add_parser("stock")
    a = sub.add_parser("skip"); a.add_argument("slug"); a.add_argument("reason")
    args = ap.parse_args()
    if args.cmd == "next":
        if args.ask:
            cmd_next_ask(args.n or 2)
        elif args.photo:
            cmd_next_photo(args.n or 1)
        else:
            cmd_next(args.n or 3)
    elif args.cmd == "check":
        sys.exit(cmd_check(args.files))
    elif args.cmd == "zoom":
        sys.exit(cmd_zoom(args.files))
    elif args.cmd == "stock":
        cmd_stock()
    else:
        cmd_skip(args.slug, args.reason)


if __name__ == "__main__":
    main()
