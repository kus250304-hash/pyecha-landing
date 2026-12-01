"""
견적 폼 막이 — 같은 사람이 되풀이해 보내는 것·단순한 로봇·번호 꼴이 아닌 연락처를 손님 눈에 안 띄게 거른다.
(2026-12-01 설계. 병한님 "1" = 12월 15일 뒤에 넣기, 그 전에 가짜 문의가 몰려 오면 그날 바로 켠다. docs/fable-2026-12-01/form-guard.md)

켜고 끄기
  data/site_config.json 의 "form_guard" 가 true 일 때만 페이지에 들어간다. false(또는 없음)이면 아무것도 넣지 않아 페이지 글자가 하나도 안 바뀐다.
  켜는 순서: "form_guard": true → python3 scripts/build_site.py --keep-dates → python3 scripts/build_index.py
            → python3 scripts/check_pages.py 오류 0건 → main 에 올림 → docs/changelog.md 전환 변경 표에 한 줄.
  끄는 순서: false 로 바꾸고 같은 순서.

무엇을 하나 (폼이 있는 모든 페이지와 접수 화면, scripts/analytics.py 의 body_end_html 이 </body> 앞에 같이 넣음)
  1. 연락처가 전화번호 꼴(0으로 시작하는 숫자 9~11자리, +82 는 0으로 바꿔 봄)이 아니면 보내지 않고 "연락처를 한 번만 확인해 주세요"를 보인다.
  2. 페이지가 열리고 MIN_MS(1.5초) 안에 누른 것은 보내지 않는다(사람은 그 안에 못 누른다).
  3. 같은 브라우저에서 WINDOW_MIN(10분) 안에 MAX_SENDS(3)번 접수됐으면 그다음은 보내지 않고 "방금 접수됐습니다"를 보인다.
     접수된 횟수는 접수 화면(thanks.html)이 열릴 때 센다(보내다 실패한 것은 세지 않음. 새로 고침·뒤로 가기도 세지 않음).
  걸리면 버튼 아래에 한 줄만 보이고, 폼의 원래 스크립트(Web3Forms·캘린더 알림)는 돌지 않는다.
  걸린 횟수는 GA4 이벤트 guard_phone·guard_fast·guard_many 로 센다(진짜 손님이 얼마나 걸리는지 보려고. data/ga4_daily.json totals).

못 막는 것 (알고 쓰기)
  - 페이지를 거치지 않고 접수 주소로 바로 보내는 프로그램, 매번 새 브라우저(시크릿 창)로 여는 매크로. 이런 것은 받는 쪽
    (캘린더 알림을 만드는 Apps Script, Web3Forms 설정)에서 같은 번호·짧은 사이 되풀이를 걸러야 한다.
  - 숨은 칸(botcheck)은 예전부터 있고 그대로 둔다.
"""
import json

MARK = "/* pyecha-form-guard */"
WINDOW_MIN = 10      # 이 시간(분) 안에
MAX_SENDS = 3        # 이만큼 접수됐으면 그다음은 막는다
MIN_MS = 1500        # 페이지가 열리고 이 시간(밀리초) 안에 누른 것은 막는다
MSG_PHONE = "연락처를 한 번만 확인해 주세요. 예: 010-1234-5678"
MSG_FAST = "잠시 뒤 다시 눌러 주세요."
MSG_MANY = "방금 접수됐습니다. 영업시간엔 10분 안에 전화드립니다. 급하시면 {phone} 로 전화 주세요."


def enabled(cfg: dict) -> bool:
    return cfg.get("form_guard") is True


def _js(s: str) -> str:
    return json.dumps(s, ensure_ascii=False).replace("</", "<\\/")


def script_html(cfg: dict) -> str:
    """</body> 앞에 넣을 스크립트 한 줄. 꺼져 있으면 빈 문자열."""
    if not enabled(cfg):
        return ""
    many = MSG_MANY.format(phone=cfg.get("phone_display", "1600-6011"))
    js = (
        "(function(){" + MARK +
        f"var K='pyecha_fg',WIN={WINDOW_MIN * 60000},MAX={MAX_SENDS},MIN={MIN_MS},T0=Date.now(),"
        f"M1={_js(MSG_PHONE)},M2={_js(MSG_FAST)},M3={_js(many)};"
        "function recent(){try{return(JSON.parse(localStorage.getItem(K)||'[]')||[]).filter(function(t){"
        "return typeof t==='number'&&Date.now()-t<WIN;});}catch(e){return[];}}"
        "function keep(a){try{localStorage.setItem(K,JSON.stringify(a));}catch(e){}}"
        # 접수 화면: 방금 접수된 것을 한 번 센다(새로 고침·뒤로 가기는 세지 않는다)
        "if(/\\/thanks\\.html$/.test(location.pathname)){"
        "var nv=(window.performance&&performance.getEntriesByType)?performance.getEntriesByType('navigation')[0]:null;"
        "if(!nv||nv.type==='navigate'){var a=recent();a.push(Date.now());keep(a);}return;}"
        "function note(f,m){var p=f.querySelector('.fg-note');if(!p){p=document.createElement('p');p.className='fg-note';"
        "p.setAttribute('role','alert');p.style.cssText='margin:8px 0 0;font-size:14px;line-height:1.5;color:#B42318;font-weight:600';"
        "var b=f.querySelector('button[type=\"submit\"]');if(b&&b.parentNode)b.parentNode.insertBefore(p,b.nextSibling);else f.appendChild(p);}"
        "p.textContent=m;}"
        "function okPhone(v){var d=(v||'').replace(/\\D/g,'');if(d.slice(0,2)==='82'){d=d.slice(2);if(d.charAt(0)!=='0')d='0'+d;}"
        "return /^0\\d{8,10}$/.test(d);}"
        # 폼의 원래 submit 처리보다 먼저(문서에서 캡처 단계로) 본다. 걸리면 원래 처리까지 가지 않게 멈춘다
        "document.addEventListener('submit',function(e){var f=e.target;"
        "if(!f||!f.matches||!f.matches('form.quote-form'))return;"
        "var ph=f.querySelector('input[name=\"phone\"]'),m='';"
        "if(ph&&!okPhone(ph.value))m=M1;else if(Date.now()-T0<MIN)m=M2;else if(recent().length>=MAX)m=M3;"
        "if(!m){var p=f.querySelector('.fg-note');if(p)p.textContent='';return;}"
        "e.preventDefault();e.stopImmediatePropagation();note(f,m);if(m===M1&&ph)ph.focus();"
        # 얼마나 걸리는지 세기(GA4 이벤트 guard_phone·guard_fast·guard_many, scripts/ga4_daily.py 가 받음). 번호·차번호는 보내지 않는다
        "try{if(window.pyechaTrack)window.pyechaTrack(m===M1?'guard_phone':m===M2?'guard_fast':'guard_many',"
        "f.closest('header')?'top':'bottom');}catch(x){}"
        "},true);})();"
    )
    return f"<script>{js}</script>"
