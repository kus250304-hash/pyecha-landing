"""
문자로 받은 차 사진이 문자 백업 안에 들어 있는지 살펴보기(2026-12-02, docs/fable-2026-12-02/photo-path.md).

왜: 끝난 거래의 사진이 사이트·블로그까지 오지 않는 가장 큰 까닭은 병한님 휴대폰 문자창에 있는 사진(손님·탁송기사가 보낸 것)을
  손으로 드라이브에 올려야 하는 단계다. 문자 백업 앱(SMS Backup & Restore)이 이미 매시간 문자를 드라이브로 올리고 있으므로,
  그 백업에 사진까지 실리면 손을 안 대고 PC 로 올 수 있다. 그 전에 지금 백업 파일에 "사진이 달린 문자"가 어떤 꼴로, 얼마나
  적혀 있는지부터 센다(지금은 첨부를 빼고 백업하므로 사진 자체는 없고 "사진이 있었다"는 자리만 있다).

  python scripts/sms_photos.py probe          세어서 보여 주기만
  python scripts/sms_photos.py probe --push   data/sms_photo_probe.json 에 쓰고 그 파일 하나만 올림

지키는 것(읽기만 하는 도구):
- 문자 글·전화번호·이름·파일 이름은 적지도 내보내지도 않는다. 세는 것은 개수·날짜·칸 이름(XML 속성 이름)·짧은 표시 값뿐이다.
  문자 글에서는 "비어 있는지"와 "파일 이름 꼴(.jpg 등)·파일 주소 꼴이 들어 있는지"만 세고, 주소 칸에서는 "끝이 @rcs.google.com 인지"만 센다
  (채팅+ 로 온 사진이 백업에 어떤 꼴로 남는지 알아보려는 것. 글·번호 자체는 어디에도 남지 않는다).
- 백업 파일을 고치거나 옮기거나 지우지 않는다. 사진을 꺼내지 않는다(꺼내는 단계는 이 결과를 보고 따로 만든다).
- 백업 파일 형식(2026-12-02 다시 확인): https://synctech.com.au/sms-backup-restore/fields-in-xml-backup-files/
  · 삼성 채팅+(RCS) 글은 <sms s_chat="1"> 로 적힌다(앱 10.15.002 부터, https://www.synctech.com.au/faqs/rcs-messages/). 채팅+ 로 온 "사진"이
    어떻게 적히는지는 공식 설명에 없어서, 이 도구가 직접 센다.
  · 사진 알맹이는 <part ct="image/jpeg" data="…"> 의 data 칸이고, "media backup" 을 꺼 두면 data 칸이 없다.
- 2026-12-03 첫 결과: 최근 14일에 사진 달린 문자 0통 · 채팅+ 글 0통(s_chat 칸 자체가 없음). 앱을 만든 곳은 "10.15.002 부터 삼성 메시지의
  채팅 글을 보통 문자·사진 문자로 백업한다"고 적어 두었으므로(https://www.synctech.com.au/faqs/advanced-messages/), 까닭을 가르려고
  ① 백업 파일 맨 위에 적힌 앱 판(app_version) ② 전체 기간의 사진 달린 문자·알맹이·채팅+ 글 수와 마지막 날짜(all)를 더 센다.
  앱 판이 낮으면 앱 업데이트 한 번, 판이 높은데 채팅+ 글이 전체 기간 0이면 이 휴대폰의 채팅+ 는 백업 앱이 못 읽는 것이다.
- 2026-12-04 둘째 결과: 앱 판 10.30.009(충분히 새것)인데 전체 기간에 사진 달린 문자 0통 · 채팅+ 표시 0통. 문자 백업에서 사진을 꺼내는 길은
  닫았다(사진까지 실으려면 매시간 통째로 올리는 백업 방식을 바꿔야 하고, 그 파일은 통화 인박스가 같이 읽는다 —
  docs/fable-2026-12-02/photo-path.md "2단계 결론"). 남은 물음은 하나: 채팅+ 로 주고받은 "글"은 백업에 들어오고 있나
  (안 들어오면 문자 → 캘린더 길에 구멍이 있는 것). 그래서 text 칸을 더 센다 — ① 옛 글 문자 한 통에 못 담는 긴 글이 <sms> 로 적혀
  있는 수(있으면 채팅+ 글이 보통 문자 꼴로 들어오는 것) ② 이름이 "탁송"으로 시작하는 대화의 문자 수. 글은 길이만, 이름은
  첫머리가 맞는지만 보고 개수·날짜만 적는다.
- 2026-12-05 셋째 결과(이것으로 날마다 도는 살펴보기는 끝냄 — PC 지시문 2-10 단계를 지움. 이 스크립트는 남겨 둠):
  이름이 "탁송"으로 시작하는 대화의 문자는 최근 14일에 93통(대화 20곳, 받은 글 문자 56 · 보낸 글 문자 33 · 받은 긴 글 문자 4)으로
  백업에 들어와 있다. 한편 140바이트를 넘는 <sms> 는 최근 0통 · 전체 1통뿐이고 채팅+ 표시도 없다 — 백업에 있는 글은 옛 방식 문자(글 문자·긴 글 문자)이고,
  채팅+ 로 오간 글·사진은 들어 있지 않은 것으로 보인다(단정은 못 함: 휴대폰의 백업 앱 설정 화면을 봐야 앎). 문의를 놓치는 일은 아니고
  (문자는 병한님이 휴대폰에서 바로 봄, 폼 문의 알림은 문자 백업과 따로 감) 문자 → 캘린더 기록에 빈칸이 있을 수 있다는 것이라 12/17 판단 때 같이 본다.
"""
import argparse
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "sms_photo_probe.json"
# 통화 인박스가 PC 에 최신 1개를 두는 곳 → 드라이브 폴더(앱이 최근 몇 개를 둠) 순으로 찾는다
DIRS_DEFAULT = (r"C:\Users\AOMG\Documents\통화녹음백업\_인박스", r"G:\내 드라이브\SMSBackupRestore")
DRIVE_ROOTS = (r"G:\내 드라이브", r"G:\My Drive")  # 위 두 곳에 없을 때만: 드라이브 맨 위 폴더들 바로 안쪽에서 파일 이름으로 찾아본다
DAYS = 14
NAME_RE = re.compile(r"sms-(\d{14})")
FLAG_NAME_RE = re.compile(r"chat|rcs|im_|reserved|restrict|spam|using_mode|safe", re.I)  # 채팅+(RCS) 표시일 수 있는 칸 이름
FILE_LIKE_RE = re.compile(r"\.(jpe?g|png|gif|heic|webp|mp4|mov|3gp)\b|content://|file://", re.I)  # 글 안의 파일 이름·파일 주소 꼴(있다/없다만 셈)
RCS_ADDR = "rcs.google.com"  # 구글 메시지 채팅의 주소 끝(있다/없다만 셈)
FLAG_VALUE_RE = re.compile(r"[\w\-]{0,4}")  # 아주 짧은 표시 값만 센다(0·1·null 같은 것 — 번호·글이 들어갈 수 없는 길이)
COUNT_ATTRS = ("msg_box", "m_type", "text_only", "type")  # 값이 몇 가지뿐인 칸
DAY0 = {"받은 사진 문자": 0, "받은 사진 장수": 0, "보낸 사진 문자": 0, "받은 영상": 0, "채팅+ 빈 글·파일 꼴": 0}
VERSION_RE = re.compile(rb"SMS Backup (?:&amp;|&|and) Restore v?\s*(\d+(?:\.\d+){1,3})")  # 백업 파일 맨 위 설명 줄의 앱 판(숫자와 점만)
SMS_LIMIT_BYTES = 140  # 옛 글 문자 한 통의 한도(통신사에 따라 90~140바이트, 한글은 2바이트). 이보다 긴 글은 옛 방식이면 긴 글 문자(<mms>)가 된다
DRIVER_PREFIX = "탁송"  # 병한님이 탁송기사 대화에 붙이는 이름의 첫머리(맞는지만 봄)


def is_driver(name) -> bool:
    """대화 이름이 탁송기사 대화의 첫머리로 시작하는지(맞는지만 봄, 이름은 어디에도 적지 않는다)."""
    return (name or "").strip().startswith(DRIVER_PREFIX)


def app_version(path: Path) -> str:
    """백업 파일 맨 위 4KB 에서 만든 앱의 판(예: 10.19.021)만 읽는다. 없으면 빈 글."""
    try:
        with open(path, "rb") as f:
            m = VERSION_RE.search(f.read(4096))
    except OSError:
        return ""
    return m.group(1).decode("ascii") if m else ""


def newest(dirs) -> Path | None:
    found = []
    for d in dirs:
        p = Path(d)
        if p.is_dir():
            found += [f for f in p.glob("sms-*.xml") if NAME_RE.search(f.name)]
    return max(found, key=lambda f: NAME_RE.search(f.name).group(1)) if found else None


def wide_dirs() -> list[str]:
    out = []
    for root in DRIVE_ROOTS:
        r = Path(root)
        try:
            out += [str(r)] + [str(d) for d in r.iterdir() if d.is_dir()] if r.is_dir() else []
        except OSError:
            pass
    return out


def day_of(ms: str) -> str:
    try:
        return datetime.fromtimestamp(int(ms) / 1000).strftime("%Y-%m-%d")
    except (ValueError, OSError, OverflowError):
        return ""


def flag_counts(counter: Counter, attrib: dict) -> None:
    """채팅+ 표시일 수 있는 칸과 값이 몇 가지뿐인 칸만, 짧은 값일 때만 센다."""
    for k, v in attrib.items():
        if (k in COUNT_ATTRS or FLAG_NAME_RE.search(k)) and FLAG_VALUE_RE.fullmatch(v or ""):
            counter[f"{k}={v}"] += 1


def probe(path: Path, days: int = DAYS, today: datetime | None = None) -> dict:
    today = today or datetime.now()
    since = (today - timedelta(days=days)).strftime("%Y-%m-%d")
    sms = {"total": 0, "recent": 0, "recent_in": 0, "recent_out": 0,
           # 채팅+(s_chat=1) 글: 받은 것·보낸 것, 글이 빈 것, 글에 파일 이름·주소 꼴이 든 것(채팅+ 사진이 글 문자 꼴로 남는지 보려는 숫자)
           "chat": 0, "chat_in": 0, "chat_out": 0, "chat_empty_body": 0, "chat_file_like": 0, "file_like": 0, "rcs_addr": 0}
    mms = {"total": 0, "recent": 0, "recent_in": 0, "recent_out": 0, "recent_with_image": 0, "recent_with_video": 0,
           "image_parts": 0, "video_parts": 0, "parts_with_data": 0, "rcs_addr": 0}
    # 전체 기간(최근 며칠이 아니라 백업 전부): 사진을 싣는 설정인지, 채팅+ 글을 읽는 앱 판인지 가르려는 숫자(개수·날짜만)
    whole = {"chat_sms": 0, "chat_last_day": "", "image_mms": 0, "image_parts": 0, "video_parts": 0, "parts_with_data": 0,
             "image_last_day": "", "image_mms_by_year": {}}
    # 채팅+ 로 주고받은 "글"이 백업에 들어오는지(2026-12-04): 옛 글 문자 한 통에 못 담는 긴 글이 <sms> 로 적힌 수, 탁송기사 대화의 문자 수 — 개수·날짜만
    text = {"sms_over_limit": 0, "sms_over_limit_last_day": "", "sms_over_limit_recent": 0, "sms_over_limit_recent_in": 0,
            "sms_over_limit_recent_out": 0, "sms_len_recent": {"90바이트까지": 0, "91~140바이트": 0, "141바이트부터": 0},
            "driver_all": 0, "driver_last_day": "", "driver_recent_sms_in": 0, "driver_recent_sms_out": 0,
            "driver_recent_mms_in": 0, "driver_recent_mms_out": 0, "driver_convos_recent": 0}
    driver_addrs = set()  # 대화가 몇 곳인지 세려는 것(내보내지 않음)
    sms_flags, mms_flags, part_types = Counter(), Counter(), Counter()
    sms_names, mms_names, part_names = set(), set(), set()
    by_day: dict[str, dict] = {}
    root_info = {}
    cur = None  # 지금 읽는 mms: {"day", "box", "img", "vid"}
    for event, el in ET.iterparse(str(path), events=("start", "end")):
        tag = el.tag
        if event == "start":
            if tag == "smses":
                root_info = {k: el.attrib.get(k, "") for k in ("count", "type", "backup_date") if k in el.attrib}
            elif tag == "mms":
                cur = {"day": day_of(el.attrib.get("date", "")), "box": el.attrib.get("msg_box", ""), "img": 0, "vid": 0, "img_all": 0,
                       "rcs": (el.attrib.get("address") or "").strip().lower().endswith(RCS_ADDR),
                       "driver": is_driver(el.attrib.get("contact_name")), "addr": (el.attrib.get("address") or "").strip()}
            continue
        if tag == "sms":
            sms["total"] += 1
            if el.attrib.get("s_chat") == "1":
                whole["chat_sms"] += 1
                whole["chat_last_day"] = max(whole["chat_last_day"], day_of(el.attrib.get("date", "")))
            size = len((el.attrib.get("body") or "").strip().encode("cp949", "replace"))
            driver = is_driver(el.attrib.get("contact_name"))
            if size > SMS_LIMIT_BYTES:
                text["sms_over_limit"] += 1
                text["sms_over_limit_last_day"] = max(text["sms_over_limit_last_day"], day_of(el.attrib.get("date", "")))
            if driver:
                text["driver_all"] += 1
                text["driver_last_day"] = max(text["driver_last_day"], day_of(el.attrib.get("date", "")))
            if day_of(el.attrib.get("date", "")) >= since:
                a = el.attrib
                sms["recent"] += 1
                inbound = a.get("type") == "1"
                sms["recent_in" if inbound else "recent_out"] += 1
                text["sms_len_recent"]["90바이트까지" if size <= 90 else "91~140바이트" if size <= SMS_LIMIT_BYTES else "141바이트부터"] += 1
                if size > SMS_LIMIT_BYTES:
                    text["sms_over_limit_recent"] += 1
                    text["sms_over_limit_recent_in" if inbound else "sms_over_limit_recent_out"] += 1
                if driver:
                    text["driver_recent_sms_in" if inbound else "driver_recent_sms_out"] += 1
                    driver_addrs.add((a.get("address") or "").strip())
                body = (a.get("body") or "").strip()
                file_like = bool(FILE_LIKE_RE.search(body))
                sms["file_like"] += file_like
                sms["rcs_addr"] += (a.get("address") or "").strip().lower().endswith(RCS_ADDR)
                if a.get("s_chat") == "1":
                    sms["chat"] += 1
                    sms["chat_in" if inbound else "chat_out"] += 1
                    sms["chat_empty_body"] += not body
                    sms["chat_file_like"] += file_like
                    if inbound and (not body or file_like):  # 채팅+ 로 받은 "사진일 수도 있는 것"을 날짜별로(문자 사진 날짜와 견줘 보려고)
                        d = by_day.setdefault(day_of(a.get("date", "")), dict(DAY0))
                        d["채팅+ 빈 글·파일 꼴"] += 1
                sms_names.update(a)
                flag_counts(sms_flags, a)
            el.clear()
        elif tag == "part" and cur is not None:
            ct = (el.attrib.get("ct") or "").lower()
            kind = ct.split("/")[0] if "/" in ct else ct
            if kind == "image":
                cur["img_all"] += 1
                whole["image_parts"] += 1
            elif kind == "video":
                whole["video_parts"] += 1
            if kind in ("image", "video") and len(el.attrib.get("data") or "") > 100:
                whole["parts_with_data"] += 1
            if cur["day"] >= since:
                part_names.update(el.attrib)
                part_types[ct if kind in ("image", "video", "audio") or ct in ("text/plain", "application/smil") else "기타"] += 1
                if kind == "image":
                    cur["img"] += 1
                    mms["image_parts"] += 1
                elif kind == "video":
                    cur["vid"] += 1
                    mms["video_parts"] += 1
                if kind in ("image", "video") and len(el.attrib.get("data") or "") > 100:
                    mms["parts_with_data"] += 1
            el.clear()
        elif tag == "mms":
            mms["total"] += 1
            if cur and cur["img_all"]:
                whole["image_mms"] += 1
                whole["image_last_day"] = max(whole["image_last_day"], cur["day"])
                year = cur["day"][:4] or "?"
                whole["image_mms_by_year"][year] = whole["image_mms_by_year"].get(year, 0) + 1
            if cur and cur["driver"]:
                text["driver_all"] += 1
                text["driver_last_day"] = max(text["driver_last_day"], cur["day"])
            if cur and cur["day"] >= since:
                mms["recent"] += 1
                mms["rcs_addr"] += cur["rcs"]
                mms_names.update(el.attrib)
                flag_counts(mms_flags, el.attrib)
                inbound = cur["box"] == "1"
                mms["recent_in" if inbound else "recent_out"] += 1
                if cur["driver"]:
                    text["driver_recent_mms_in" if inbound else "driver_recent_mms_out"] += 1
                    driver_addrs.add(cur["addr"])
                if cur["img"]:
                    mms["recent_with_image"] += 1
                if cur["vid"]:
                    mms["recent_with_video"] += 1
                if cur["img"] or cur["vid"]:
                    d = by_day.setdefault(cur["day"], dict(DAY0))
                    if inbound:
                        d["받은 사진 문자"] += 1 if cur["img"] else 0
                        d["받은 사진 장수"] += cur["img"]
                        d["받은 영상"] += cur["vid"]
                    else:
                        d["보낸 사진 문자"] += 1 if cur["img"] else 0
            cur = None
            el.clear()
    stamp = NAME_RE.search(path.name).group(1) if NAME_RE.search(path.name) else ""
    return {
        "written": today.strftime("%Y-%m-%dT%H:%M+09:00"),
        "backup_time": f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]} {stamp[8:10]}:{stamp[10:12]}" if stamp else "",
        "size_mb": round(path.stat().st_size / 1e6, 1),
        "app_version": app_version(path),
        "root": root_info,
        "days": days,
        "sms": sms,
        "mms": mms,
        "all": {**whole, "image_mms_by_year": dict(sorted(whole["image_mms_by_year"].items()))},
        "text": {**text, "driver_convos_recent": len(driver_addrs - {""})},
        "by_day": dict(sorted(by_day.items())),
        "part_types": dict(part_types.most_common()),
        "flags": {"sms": dict(sms_flags.most_common(30)), "mms": dict(mms_flags.most_common(30))},
        "attr_names": {"sms": sorted(sms_names), "mms": sorted(mms_names), "part": sorted(part_names)},
        "note": "개수·날짜·칸 이름만 센 것. 문자 글·번호·이름·파일 이름·사진은 적지 않음(글은 비었는지·파일 이름 꼴이 있는지·길이만, 이름은 '탁송'으로 시작하는지만 봄)",
    }


def lines(data: dict) -> list[str]:
    m, s = data["mms"], data["sms"]
    out = [f"문자 사진 살펴보기: 백업 {data['backup_time'] or '?'} ({data['size_mb']}MB) · 최근 {data['days']}일 글 문자 {s['recent']}통 · "
           f"사진·긴 글 문자 {m['recent']}통(받음 {m['recent_in']} · 보냄 {m['recent_out']})",
           f"  - 사진이 달린 문자 {m['recent_with_image']}통(사진 {m['image_parts']}장) · 영상이 달린 문자 {m['recent_with_video']}통 · "
           f"사진·영상 알맹이가 백업에 실린 것 {m['parts_with_data']}개" + (" (0이면 지금은 첨부를 빼고 백업하는 것 — 정상)" if not m["parts_with_data"] else "")]
    days = [f"{d[5:]} {v['받은 사진 장수']}장" for d, v in data["by_day"].items() if v["받은 사진 장수"]]
    if days:
        out.append("  - 받은 사진(날짜별): " + " · ".join(days[-14:]))
    chat_days = [f"{d[5:]} {v['채팅+ 빈 글·파일 꼴']}통" for d, v in data["by_day"].items() if v["채팅+ 빈 글·파일 꼴"]]
    if chat_days:
        out.append("  - 채팅+ 로 받은 빈 글·파일 꼴(날짜별, 사진일 수도 있는 것): " + " · ".join(chat_days[-14:]))
    chat = {k: v for k, v in {**data["flags"]["sms"], **data["flags"]["mms"]}.items() if FLAG_NAME_RE.search(k.split("=")[0])}
    out.append(f"  - 채팅+ 글 문자 {s['chat']}통(받음 {s['chat_in']} · 보냄 {s['chat_out']}) · 그중 글이 빈 것 {s['chat_empty_body']} · 파일 이름 꼴이 든 것 {s['chat_file_like']}"
               f" · 주소가 채팅 꼴인 것 {s['rcs_addr'] + m['rcs_addr']}")
    out.append("  - 채팅+ 표시로 보이는 칸: " + (", ".join(f"{k}({v})" for k, v in list(chat.items())[:8]) if chat else "못 찾음"))
    w = data.get("all") or {}
    if w:
        out.append(f"  - 백업 앱 판 {data.get('app_version') or '못 읽음'} · 전체 기간: 사진 달린 문자 {w['image_mms']}통"
                   + (f"(마지막 {w['image_last_day']})" if w["image_last_day"] else "")
                   + f" · 사진·영상 알맹이 {w['parts_with_data']}개 · 채팅+ 글 {w['chat_sms']}통"
                   + (f"(마지막 {w['chat_last_day']})" if w["chat_last_day"] else ""))
    t = data.get("text") or {}
    if t:
        drv = t["driver_recent_sms_in"] + t["driver_recent_sms_out"] + t["driver_recent_mms_in"] + t["driver_recent_mms_out"]
        out.append(f"  - 채팅+ 글이 백업에 들어오나: 옛 문자 한 통보다 긴 글 문자 최근 {t['sms_over_limit_recent']}통"
                   f"(받음 {t['sms_over_limit_recent_in']} · 보냄 {t['sms_over_limit_recent_out']}) · 전체 {t['sms_over_limit']}통"
                   + (f"(마지막 {t['sms_over_limit_last_day']})" if t["sms_over_limit_last_day"] else "")
                   + f" · 이름이 '{DRIVER_PREFIX}'으로 시작하는 대화의 문자 최근 {drv}통(대화 {t['driver_convos_recent']}곳) · 전체 {t['driver_all']}통"
                   + (f"(마지막 {t['driver_last_day']})" if t["driver_last_day"] else ""))
    return out


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def push(data: dict) -> str:
    rel = OUT.relative_to(ROOT).as_posix()
    existed = bool(git("ls-files", "--", rel).stdout.strip())
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    git("add", "--", rel)
    r = git("commit", "-m", f"SMS photo probe ({data['written'][:10]}): 사진 문자 {data['mms']['recent_with_image']}통", "--", rel)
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
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--dir", action="append", default=[], help="백업 파일(sms-*.xml)을 찾을 폴더. 여러 번 쓸 수 있음")
    p.add_argument("--days", type=int, default=DAYS)
    p.add_argument("--push", action="store_true")
    args = ap.parse_args()
    path = newest(args.dir or DIRS_DEFAULT) or (None if args.dir else newest(wide_dirs()))
    if not path:
        print("문자 사진 살펴보기: 백업 파일(sms-*.xml)을 못 찾음 — 건너뜀")
        return
    try:
        data = probe(path, args.days)
    except ET.ParseError as e:
        print(f"문자 사진 살펴보기: 백업 파일을 읽다 멈춤({str(e)[:80]}) — 건너뜀")
        return
    for line in lines(data):
        print(line)
    if args.push:
        old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
        if old.get("backup_time") == data["backup_time"]:
            print("  (같은 백업 파일을 이미 적음 — 올리지 않음)")
            return
        print("  " + push(data))


if __name__ == "__main__":
    main()
