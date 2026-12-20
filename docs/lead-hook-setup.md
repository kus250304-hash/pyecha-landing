# 폼·버튼 → 캘린더 [견적 전화] 알림 (Apps Script)

사이트의 견적 폼과 전화·문자 버튼이 누를 때 한 번 보내는 곳(`data/site_config.json` 의 `lead_hook_url`)입니다. 받으면 병한님 구글 캘린더(abh777900)에 빨간 [견적 전화] 일정과 알림 두 개를 만듭니다(10분 회신 지키기). 이 코드의 원본은 병한님 구글 계정에만 있어서, 지금 넣어 둔 코드를 여기 그대로 적어 둡니다.

- 자리: script.google.com → 계정 abh777900 → "내 프로젝트" → **"제목 없는 프로젝트"(2026-10-28 만듦, 공유 표시 있음)** → Code.gs. 같은 목록의 "폐차 휴지통 정리"는 다른 프로그램입니다.
- 열쇠 `pyecha119` 와 주소는 사이트 페이지 안에 보이므로 비밀이 아닙니다. 그래서 받는 쪽에서 거릅니다(아래 2026-12-20).
- 이 주소로는 일정을 만들기만 하고 "ok" 만 돌려줍니다 — 달력·메일·손님 정보를 꺼내 갈 수 없습니다.
- 코드에 손댈 수 있는 사람: 병한님(abh777900) 한 명뿐(2026-12-20 공유 화면 확인, 일반 액세스 "제한됨"). 웹 앱 실행 권한이 "모든 사용자"인 것은 사이트가 보내려면 필요한 설정이라 그대로 둡니다.

## 고칠 때 순서 (주소를 바꾸지 않기)

1. Code.gs 를 고치고 Ctrl+S.
2. 위쪽 함수 칸에서 `시험_가짜` → 실행(회색 [확인 필요], 소리 없음), `시험` → 실행(빨간 [견적 전화], 소리). 시험 일정은 지움.
3. 오른쪽 위 "배포" → **"배포 관리"** → 연필 → 버전 "새 버전" → 배포. **"새 배포"를 누르면 주소가 바뀌어 사이트 알림이 끊깁니다.**
4. 사이트에서 전화 버튼을 한 번 눌러 빨간 알림과 메모의 "남긴 곳" 줄을 봄.

## 지난 일

- 2026-10-28 만듦(폼 → 알림). 2026-11-07 전화·문자 버튼도 같은 주소로 보내게 함(제목 끝은 둘 다 [폼]).
- 10-28 ~ 12-20: 설명 글 한 줄 끝에 `+` 가 빠져 "지역·남긴 곳·받은 시각" 줄부터 아래가 일정 메모에 들어가지 않았음(그래서 12/20 가짜 알림이 어느 페이지에서 왔는지 못 봄). 12-20 판에서 "남긴 곳·받은 시각" 두 줄만 살림 — 그 아래 옛 "클로드에 보낼 말" 줄은 지금 비서 규칙과 번호가 달라 다시 넣지 않음.
- **2026-12-20 가짜 알림 막이**: 그날 오전 10시 30분~11시 4분 번호·지역이 빈 알림 3개와 "TEST" 알림 1개가 사이트를 거치지 않고 이 주소로 바로 들어옴(병한님 시험 아님, 보낸 곳 모름). 막는 것 — ① 사이트는 지역과 페이지(/로 시작)를 늘 보내고 폼이면 번호가 전화번호 꼴(010 뒤가 다 같은 숫자인 것은 아님)이므로, 아니면 소리 없이 회색 **[확인 필요]** 로만 남김(지우지 않음) ② 같은 번호 10분 안 되풀이는 하나만 ③ 한 시간에 10건이 넘으면 그 뒤는 소리 없이 + 노란 ⚠ 한 번, 30건이 넘으면 더 만들지 않음 ④ 글 안의 링크는 "(링크 지움)". 진짜 문의와 전화·문자 버튼 알림은 예전 그대로. 진짜 문의는 지메일 "견적문의"로도 따로 옴.

- 2026-12-20 밤 반영 확인: 병한님 계정에서 `시험_가짜`(회색·소리 없음, 23:11)·`시험`(빨강·알림 2개, 23:12) → "배포 관리 → 새 버전" → 사이트 첫 화면 전화 버튼 한 번에 빨간 알림 + "남긴 곳: 전화 버튼 / /"(23:15). 시험 일정 3개는 클로드가 지움.

## 지금 코드 (2026-12-20 판)

```javascript
// 폐차119 폼 → 캘린더 [견적 전화] 알림 (2026-10-28)
// 2026-12-20 가짜 알림 막이: 사이트를 거치지 않은 것(번호·지역·페이지가 비었거나 이상한 것)은 소리 없이 회색 [확인 필요]로만,
// 같은 번호 10분 안 되풀이는 하나만, 한 시간에 10건이 넘으면 소리를 끄고 ⚠ 한 번 알림, 30건이 넘으면 더 만들지 않음.
// 진짜 문의(번호가 맞는 폼)와 전화·문자 버튼 알림은 예전 그대로 빨간 알림 + 소리.
var QUIET_AFTER = 10;   // 한 시간에 이 수를 넘으면 그 뒤 알림은 소리 없이
var STOP_AFTER = 30;    // 한 시간에 이 수를 넘으면 일정을 더 만들지 않음

function doPost(e) {
  var p = (e && e.parameter) || {};
  if (p.botcheck) return ok_();                 // 로봇은 무시
  if (p.key !== 'pyecha119') return ok_();      // 우리 사이트에서 온 것만
  var lock = LockService.getScriptLock();
  var locked = false;
  try { locked = lock.tryLock(5000); } catch (err) {}
  try {
    var now = new Date();
    var region = clean_(p.region, 40);
    var car = clean_(p.car, 40);
    var plate = clean_(p.plate, 15).replace(/\s+/g, '');
    var phone = clean_(p.phone, 20);
    var form = clean_(p.form, 20);
    var page = String(p.page || '');
    try { page = decodeURIComponent(page); } catch (err) {}
    page = clean_(page, 120);
    var where = form + ' / ' + page;

    // 진짜인지: 사이트는 지역·페이지를 늘 보내고, 폼이면 번호가 전화번호 꼴
    var isTap = /버튼/.test(form + car);
    var digits = phone.replace(/\D/g, '');
    if (digits.indexOf('82') === 0) digits = '0' + digits.slice(2).replace(/^0/, '');
    var phoneOk = /^0\d{8,10}$/.test(digits) && !/^0\d{2}(\d)\1+$/.test(digits);   // 010-0000-0000 같은 것은 아님
    var real = !!region && page.charAt(0) === '/' && (isTap || phoneOk);

    // 한 시간에 몇 건 왔나
    var cache = CacheService.getScriptCache();
    var hourKey = 'n:' + Utilities.formatDate(now, 'Asia/Seoul', 'yyyyMMddHH');
    var n = Number(cache.get(hourKey) || 0) + 1;
    cache.put(hourKey, String(n), 7200);
    if (n > STOP_AFTER) return ok_();
    if (n === QUIET_AFTER + 1) warn_(now);

    // 같은 번호 10분 안 되풀이는 하나만
    if (real && !isTap) {
      var dupKey = 'p:' + digits;
      if (cache.get(dupKey)) return ok_();
      cache.put(dupKey, '1', 600);
    }

    var loud = real && n <= QUIET_AFTER;
    var title = (real ? '[견적 전화] ' : '[확인 필요] ') + [region, car, plate, phone].filter(String).join(' ') + ' [폼]';
    var desc;
    if (real) {
      desc =
        '진행: ▶견적 전화(10분 안에) ☐견적 ☐확정 ☐손님 지급 ☐탁송·입고 ☐폐차장 입금 ☐말소증 ☐말소 문자\n' +
        '다음 할 일: 지금 전화 → "폐차119입니다, 남겨 주신 차 번호 보고 연락드렸어요." 안 받으면 문자 1통\n\n' +
        '📞 ' + phone + ' · ' + (plate || '차번호 없음') + ' · 폼(랜딩)\n' +
        '남긴 곳: ' + where + '\n' +
        '받은 시각: ' + Utilities.formatDate(now, 'Asia/Seoul', 'MM/dd HH:mm') +
        (loud ? '' : '\n(한 시간에 알림이 몰려 소리 없이 남김)');
    } else {
      desc =
        '⚠ 사이트를 거치지 않은 것으로 보이는 알림입니다(번호·지역·페이지가 비었거나 이상함). 진짜 손님 같으면 그대로 전화하세요.\n\n' +
        '📞 ' + phone + ' · ' + (plate || '차번호 없음') + '\n' +
        '남긴 곳: ' + where + '\n' +
        '받은 시각: ' + Utilities.formatDate(now, 'Asia/Seoul', 'MM/dd HH:mm');
    }
    var start = new Date(now.getTime() + 10 * 60000);   // 10분 뒤
    var end = new Date(start.getTime() + 15 * 60000);
    var ev = CalendarApp.getDefaultCalendar().createEvent(title, start, end, { description: desc });
    ev.removeAllReminders();
    if (loud) {
      ev.setColor(CalendarApp.EventColor.RED);
      ev.addPopupReminder(10);   // 지금 바로 울림
      ev.addPopupReminder(0);    // 10분 뒤 한 번 더
    } else {
      ev.setColor(CalendarApp.EventColor.GRAY);   // 소리 없음
    }
  } finally {
    if (locked) lock.releaseLock();
  }
  return ok_();
}

// 한 시간에 10건이 넘으면 한 번만 알림
function warn_(now) {
  var start = new Date(now.getTime() + 60000);
  var ev = CalendarApp.getDefaultCalendar().createEvent(
    '⚠ 폐차119 견적 알림이 한 시간에 ' + QUIET_AFTER + '건을 넘음', start, new Date(start.getTime() + 15 * 60000),
    { description: '가짜 알림이 몰려 오는 것일 수 있습니다. 이 시간에 오는 알림은 소리 없이 회색으로만 남기고, ' + STOP_AFTER +
      '건을 넘으면 더 만들지 않습니다.\n진짜 문의는 지메일 "견적문의"에도 따로 옵니다. 이 화면을 클로드 채팅에 보내 주세요.' });
  ev.setColor(CalendarApp.EventColor.YELLOW);
  ev.removeAllReminders();
  ev.addPopupReminder(1);
}

// 줄바꿈·링크를 지우고 길이를 자름
function clean_(v, max) {
  return String(v || '')
    .replace(/[\r\n\t]+/g, ' ')
    .replace(/(https?:\/\/|www\.)\S*/gi, '(링크 지움)')
    .trim()
    .slice(0, max);
}

function doGet() { return ok_(); }
function ok_() { return ContentService.createTextOutput('ok'); }

function 시험() {        // 진짜 손님처럼: 빨간 알림 + 소리
  doPost({ parameter: { key: 'pyecha119', region: '시험 지역', car: '2010 시험차', plate: '00가0000', phone: '010-1234-5678', form: '시험', page: '/시험.html' } });
}
function 시험_가짜() {   // 12/20 같은 가짜: 회색 [확인 필요], 소리 없음
  doPost({ parameter: { key: 'pyecha119' } });
}
```
