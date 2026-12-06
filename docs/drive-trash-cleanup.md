# 드라이브 휴지통 정리 (2026-12-02 병한님 "1")

구글 계정 abh777900 의 저장용량이 15GB 중 12GB(80%)가 됐고, 그중 휴지통이 8GB 였습니다. PC 작업이 인박스 사진·영상을
`폐차사진원본` 폴더로 옮기거나(`inbox_cases.py`) 14일 지난 백업을 지우면(`pc_backup.ps1`) 구글 드라이브는 지운 것을 휴지통에
30일 동안 두고, 휴지통도 용량을 차지합니다. 꽉 차면 휴대폰 → 인박스 올리기와 매일 밤 백업이 멈춥니다.

그래서 병한님 구글 계정에 Apps Script "폐차 휴지통 정리"를 둡니다. 매일 새벽 3시에 **폐차_인박스·폐차_백업·문자 백업(SMSBackupRestore)에서 지워진 것만**
휴지통에서 영구 삭제합니다(부모 폴더를 4단계까지 따라 올라가 둘 중 하나 밑이면). 다른 곳에서 지운 파일은 30일 그대로 둡니다.
코드는 이 문서 한 곳에만 두고, 고칠 때는 이 상자를 고친 뒤 Apps Script 에 다시 붙여 넣습니다.

휴지통이 실제로 어디서 찼는지(2026-12-02 오후 1시, `trashReport`): 전체 896개·6.81GB 가운데 **SMSBackupRestore 6.36GB(475개)** — 문자 백업 앱(SMS Backup & Restore)이 몇 시간마다 새 백업(평균 13MB)을 올리고 옛 것이 지워질 때마다 30일씩 쌓임 — · 통화_인박스 0.45GB(419개) · 업무위키 0GB. 그래서 문자 백업 폴더를 넣은 판으로 바꿨습니다. 통화_인박스(통화 녹음)는 원본이 PC에만 있어 휴지통이 30일 예비 사본 노릇을 하므로 넣지 않습니다.

바뀌는 것: 위 폴더들에서 지운 것은 30일 동안 되살릴 수 있던 것이 이제는 다음 새벽에 사라집니다. 인박스 사진·영상은 PC `폐차사진원본` 폴더(와 올린 휴대폰)에 남아 있고, 백업은 14일치가, 문자 백업은 가장 최근 것이 폴더에 그대로 있습니다.

## 처음 한 번 설치 (크롬, 5분)

1. 크롬 새 탭 주소창에 `script.google.com` → 오른쪽 위 동그라미를 눌러 계정이 abh777900 인지 확인(아니면 바꾸기) → 왼쪽 위 "새 프로젝트".
2. 맨 위 "제목 없는 프로젝트"를 눌러 이름을 `폐차 휴지통 정리`로 → 가운데 코드 칸의 글을 모두 지우고 아래 코드 붙여넣기 → 저장(Ctrl+S).
3. 왼쪽 "서비스" 옆 "+" → 목록에서 "Drive API" → 버전은 v3 그대로 → "추가".
4. 위쪽 함수 칸에서 `setup` 을 고르고 "실행" → 권한 창 "권한 검토" → 계정 고르기 → "고급" → "폐차 휴지통 정리(으)로 이동(안전하지 않음)" → (체크 칸이 나오면 "모두 선택") → "허용"(또는 "계속").
   아래 실행 로그에 "영구 삭제 ○개, 약 ○GB" 가 나오면 끝입니다. "안전하지 않음" 은 본인이 만든 스크립트에 늘 나오는 말입니다.
   휴지통에 파일이 많아 "5분이 지나 ○개 남김" 이 나오면 함수 칸에서 `cleanTrash` 를 골라 "실행"을 한 번 더 누르거나 다음 새벽을 기다립니다(구글이 한 번에 6분까지만 돌게 해서).

코드를 바꿀 때: 코드 칸 클릭 → Ctrl+A → 아래 상자 붙여넣기 → Ctrl+S → 함수 칸 `cleanTrash` → 실행.

`setup` 은 예전 시간 설정을 지우고 매일 새벽 3시 실행을 한 번 만든 뒤, 그 자리에서 한 번 정리합니다(다시 돌려도 시간 설정은 하나).

## 코드

```javascript
// 폐차119 휴지통 정리 (2026-12-02)
// 폐차_인박스·폐차_백업·문자 백업(SMSBackupRestore)에서 지워져 휴지통에 들어간 것만 매일 새벽 3시에 영구 삭제합니다.
// PC가 사진·영상을 옮기거나 지난 백업을 지우거나, 몇 시간마다 새로 올라오는 문자 백업의 옛 파일이 지워지면
// 드라이브 휴지통에 30일 남아 용량을 차지해서 만들었습니다(2026-12-02 휴지통 6.8GB 중 문자 백업 6.4GB).
// 다른 곳에서 지운 파일은 건드리지 않습니다(휴지통에 30일 그대로). 통화_인박스(통화 녹음)도 30일 예비로 둡니다.
var TARGET_FOLDERS = ['폐차_인박스', '폐차_백업', 'SMSBackupRestore'];
var TIME_LIMIT_MS = 5 * 60 * 1000;  // 한 번에 5분까지(구글 제한 6분). 남은 것은 다음 실행 때 이어서
var FOLDER = 'application/vnd.google-apps.folder';

function cleanTrash() {
  var start = Date.now();
  var roots = {};
  TARGET_FOLDERS.forEach(function (name) {
    var it = DriveApp.getFoldersByName(name);
    while (it.hasNext()) roots[it.next().getId()] = true;
  });
  if (Object.keys(roots).length === 0) {
    console.log('정리할 폴더를 못 찾음');
    return;
  }
  var parentsOf = {};
  function isUnder(id, depth) {
    if (roots[id]) return true;
    if (depth > 4) return false;
    if (!(id in parentsOf)) {
      try {
        parentsOf[id] = Drive.Files.get(id, {fields: 'parents'}).parents || [];
      } catch (e) {
        parentsOf[id] = [];
      }
    }
    return parentsOf[id].some(function (p) { return isUnder(p, depth + 1); });
  }
  // 1) 휴지통에서 위 폴더들 밑에 있던 것만 모으기
  var picked = [], token = null;
  do {
    var args = {q: 'trashed = true', fields: 'nextPageToken, files(id, size, parents, mimeType)', pageSize: 200};
    if (token) args.pageToken = token;
    var res = Drive.Files.list(args);
    (res.files || []).forEach(function (f) {
      if ((f.parents || []).some(function (p) { return isUnder(p, 1); })) picked.push(f);
    });
    token = res.nextPageToken;
  } while (token);
  // 2) 파일 먼저, 폴더는 나중에 영구 삭제
  picked.sort(function (a, b) { return (a.mimeType === FOLDER) - (b.mimeType === FOLDER); });
  var n = 0, bytes = 0, left = 0;
  for (var i = 0; i < picked.length; i++) {
    if (Date.now() - start > TIME_LIMIT_MS) {
      left = picked.length - i;
      break;
    }
    try {
      Drive.Files.remove(picked[i].id);
      n++;
      bytes += Number(picked[i].size || 0);
    } catch (e) {}
  }
  console.log('영구 삭제 ' + n + '개, 약 ' + (bytes / 1e9).toFixed(2) + 'GB' +
    (left ? ' — 5분이 지나 ' + left + '개 남김(cleanTrash 를 한 번 더 실행하거나 다음 새벽 3시에 이어서)' : ''));
}

function setup() {
  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('cleanTrash').timeBased().everyDays(1).atHour(3).create();
  cleanTrash();
}

// 휴지통에 무엇이 남았는지 보기만 함(지우지 않음)
function trashReport() {
  var info = {};
  function up(id) {
    if (!(id in info)) {
      try {
        var f = Drive.Files.get(id, {fields: 'name, parents'});
        info[id] = [f.name, (f.parents || [])[0] || null];
      } catch (e) {
        info[id] = ['(알 수 없음)', null];
      }
    }
    return info[id];
  }
  function place(id) {
    var names = [], guard = 0;
    while (id && guard++ < 20) {
      var x = up(id);
      names.unshift(x[0]);
      id = x[1];
    }
    return names.slice(0, 2).join(' > ') || '(위치 없음)';
  }
  var groups = {}, total = 0, count = 0, token = null;
  do {
    var args = {q: 'trashed = true', fields: 'nextPageToken, files(size, parents)', pageSize: 1000};
    if (token) args.pageToken = token;
    var res = Drive.Files.list(args);
    (res.files || []).forEach(function (f) {
      var key = place((f.parents || [])[0]);
      var g = groups[key] || (groups[key] = {n: 0, b: 0});
      var s = Number(f.size || 0);
      g.n++;
      g.b += s;
      total += s;
      count++;
    });
    token = res.nextPageToken;
  } while (token);
  console.log('휴지통 전체: ' + count + '개, 약 ' + (total / 1e9).toFixed(2) + 'GB');
  Object.keys(groups).sort(function (a, b) { return groups[b].b - groups[a].b; }).slice(0, 10)
    .forEach(function (k) {
      console.log((groups[k].b / 1e9).toFixed(2) + 'GB · ' + groups[k].n + '개 · ' + k);
    });
}
```

## 확인

- Google One 저장용량 화면(one.google.com/storage, 계정 abh777900)에서 "휴지통에 있는 파일"이 며칠 뒤에도 거의 0이면 돌고 있는 것입니다.
- 실행 기록: script.google.com → "폐차 휴지통 정리" → 왼쪽 "실행" 목록.
- 휴지통에 무엇이 남았나: 함수 칸에서 `trashReport` 를 골라 "실행" — 지우지 않고, 휴지통 전체 개수·크기와 위치(맨 위 두 단계 폴더 이름)별 상위 10줄을 실행 로그에 보입니다.
- 설치·첫 실행: 2026-12-02 오후 12시 32분~35분(병한님), 영구 삭제 295개·약 0.13GB(그때 판은 폐차_인박스·폐차_백업만).
- 2026-12-02 오후 1시 `trashReport`: 휴지통 896개·6.81GB = SMSBackupRestore 6.36GB(475개) · 통화_인박스 0.45GB(419개) · 업무위키 0GB → 문자 백업 폴더를 넣은 판(위 상자)으로 바꿔 넣기를 병한님께 부탁함.
- 2026-12-06 오후 3시 37분: 병한님이 위 상자(문자 백업 폴더를 넣은 판)로 바꿔 넣음 — 구글이 "저장용량이 거의 없음"을 띄운 날. 첫 실행 영구 삭제 313개·약 3.19GB, 5분이 지나 360개 남김(한 번 더 실행하거나 새벽 3시에 이어서). 매일 새벽 3시 실행 설정은 12/2 것을 그대로 씀(`cleanTrash` 이름이 같아서).
