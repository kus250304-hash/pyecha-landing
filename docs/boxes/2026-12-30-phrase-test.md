# 상자: 손님이 치는 말 시험 넣기 (2026-12-30 준비, 병한님 "ㅇ" 뒤에만)

까닭과 설계는 프로젝트 문서 `claude/끊긴-곳-진단-12-30.md`. 준비한 것은 저장소 가지 `test/phrase-faq`(main 아님 — 사이트에는 아직 아무것도 안 나감).

## 무엇을 넣나

- 시·군 구 쪽 132장을 "지난 8주 네이버에서 들어온 날 수"가 비슷한 것끼리 둘씩 짝지어, 짝마다 한 장은 넣는 쪽(A 66장), 한 장은 그대로 두는 쪽(B 66장). 어느 쪽이 A 인지는 쪽 이름으로만 정해짐(`data/phrase_test.json`, 손으로 고치지 않음).
- 따로 넣는 곳 2장: 강릉시(화면으로 빠진 것이 확인됨)·포천시(방문이 크게 줆). 넣기는 하되 A·B 견줌에서는 뺌.
- 넣는 것: 자주 묻는 질문 둘째 자리에 질문 하나 — "{짧은 이름} 폐차장은 어떤 절차로 진행되나요?"(강릉시 쪽이면 "강릉 폐차장은 …") + 답(5벌 가운데 쪽 이름으로 정해지는 하나, `scripts/phrase_test.py` 의 `ANSWERS`).
- 안 바뀌는 것: 제목·큰 제목·첫 화면·전화 버튼·폼. 전환 변경이 아님.

## 넣는 순서 (사람 세션)

```
1. git checkout main && git pull origin main
2. git merge --no-ff origin/test/phrase-faq   (scripts/phrase_test.py · build_gu.py · check_pages.py · naver_own_rank.py · data/phrase_test.json)
   - 겹치면: naver_own_rank.py 는 main 것을 살리고 test_lines 함수와 report() 끝 줄의 `lambda: test_lines(days, day, nm)` 만 다시 넣는다.
3. data/phrase_test.json 의 "started" 에 쪽이 실제로 나가는 날(다음 날 아침 날짜, YYYY-MM-DD)을 적는다.
4. data/big_change_ok.json 을 그 날짜로: {"date": "<그 날짜>", "why": "손님이 치는 말 시험 — 시·군 쪽 68장에 질문 하나", "max": {"gu": 200}}
   (그날 아침 다른 까닭으로 바뀌는 구 쪽과 합쳐 120장을 넘으면 게이트가 멈추므로)
5. python3 scripts/build_site.py → 끝 줄 "구 페이지 N개" 가 68 + 그날 다른 변경 수인지 본다 → python3 scripts/check_pages.py 오류 0건
6. 지은 쪽 파일은 되돌리고(git checkout -- gu guide si rss.xml sitemap.xml sitemap-core.xml data/page_hashes.json) 스크립트·자료만 올린다
   — 쪽은 다음 날 아침 6시 2분 루틴이 지어서 내보낸다.
7. docs/changelog.md "색인·링크·사이트맵·운영 변경" 표에 한 줄, CLAUDE.md "네이버 노출 지금" 줄 끝에 시험 한 문장, docs/wiki/지금-할-일.md 에 읽는 날(아래).
```

## 읽는 날

- 달력 "네이버 자리 (자동)" 일정에 "손님이 치는 말 시험" 줄이 날마다 나옴(묶음별 보인 곳 수·가운데 자리·10번째 안 — 지역 이름 없이). 이 줄은 저장소에 옮기지 않는다.
- 시작 + 18일쯤(달력 기록이 시작 전날을 아직 갖고 있을 때) 한 번, 시작 + 28일에 `python3 scripts/phrase_test.py report`(우리 GA4 방문 — 저장소에 적어도 됨)로 한 번.
- 정하는 법: 넣은 쪽이 뚜렷이 나으면 그대로 두는 쪽에도 넣고 제목(1/5 뒤 전환 변경 후보)까지 검토, 차이가 없으면 그대로 두고 더 넓히지 않음, 넣은 쪽이 나빠졌으면 뺌(`data/phrase_test.json` 을 지우고 다시 지으면 원래대로).
- 방문 수로는 2~3할보다 작은 차이는 가려지지 않는다(한 장에 한 주 한 번꼴). 그래서 네이버 자리 줄을 먼저 본다.

## 하지 않는 것

- 묶음을 다시 나누지 않는다(`assign --write` 는 파일이 있으면 거절).
- 시험 중에는 A·B 어느 한쪽에만 다른 변경을 넣지 않는다(양쪽에 똑같이 들어가는 변경은 괜찮음).
