"""
PC 화면 딱지 — 병한님 할 일을 화면 구석에 늘 띄워 둔다(2026-12-24 병한님 "1").

왜: 병한님은 저녁에 PC 로 일하면서 화면 전체를 캡처해 클로드에게 주는 일이 많다. 달력 알림은 낮에 보고 잊는다.
화면 오른쪽 아래(시계 위)에 `폐차 ●1 ●3 ●2`(빨강 고장 · 노랑 하실 일 · 파랑 확인만) 딱지가 늘 떠 있으면 어느 창을
캡처해도 같이 찍히고, 클로드가 그 숫자를 보고 목록(scripts/todo.py show)을 직접 읽어 이어 간다.

어떻게 도나
- 목록 계산은 scripts/todo.py 가 한다(이 파일은 화면만). 20분마다 따로 받아 둔 저장소 사본을 새로 받고
  `python todo.py json` 을 돌려 그 결과를 그린다. 사본은 %LOCALAPPDATA%\\pyecha_todo\\repo (scripts·data·docs 만 받는
  가벼운 사본). 병한님 작업 폴더(pyecha-landing)는 건드리지 않는다 — 낮 PC 작업이 그 폴더에서 커밋·푸시하는데
  딱지가 같은 폴더에서 git 을 돌리면 서로 걸릴 수 있다.
- 읽기만 한다. 저장소·달력·손님 기록을 고치지 않는다. 이 프로그램이 쓰는 것은 %LOCALAPPDATA%\\pyecha_todo 안의
  설정(자리·숨김)·마지막 결과·로그뿐이다.
- 모니터마다 하나씩 뜬다(전체 화면 캡처는 어느 모니터든 찍히게). 끌어서 옮길 수 있고 자리는 기억한다.
- 딱지를 누르면 목록이 펼쳐진다. 줄을 누르면 그 줄이 복사된다(클로드 채팅에 붙여 넣기).
- Windows 작업 "폐차_할일딱지"(10분마다)가 띄운다. 이미 떠 있으면 새로 뜬 쪽이 바로 끝난다(하나만 뜸).
  꺼져도 10분 안에 다시 뜬다. 딱지 파일이 바뀌면(새로 받은 뒤) 스스로 다시 시작한다.

사용법 (PC, pyecha-landing 폴더에서)
  python scripts\\pc_todo_badge.py --install     사본 받기 + Windows 작업 만들기 + 지금 띄우기 + 상태 출력
  python scripts\\pc_todo_badge.py --status      작업·프로세스·마지막 결과·로그 끝 줄
  python scripts\\pc_todo_badge.py --dump        화면 없이 한 번 받아 숫자만 출력(자료 길 시험)
  python scripts\\pc_todo_badge.py --selftest    화면을 3초 띄웠다 닫음(화면 부품 시험, 로그에 "selftest ok")
  python scripts\\pc_todo_badge.py --uninstall   Windows 작업 지우기(사본·설정은 남김)
  pythonw scripts\\pc_todo_badge.py              딱지 띄우기(보통은 Windows 작업이 함)
"""
import json
import os
import queue
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

HERE_ROOT = Path(__file__).resolve().parent.parent
APP_DIR = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / ".local" / "share")) / "pyecha_todo"
REPO_DIR = APP_DIR / "repo"
SETTINGS = APP_DIR / "settings.json"
CACHE = APP_DIR / "last.json"
LOG = APP_DIR / "badge.log"
REPO_URL = "https://github.com/kus250304-hash/pyecha-landing.git"
TASK = "폐차_할일딱지"
MUTEX = "pyecha_todo_badge_single"
WIN = sys.platform == "win32"
NO_WINDOW = 0x08000000 if WIN else 0

REFRESH_MIN = 20         # 이 분마다 새로 받는다
STACK_UP = 40            # 주 모니터에서는 이만큼(화면 배율 곱함) 위에 뜬다 — 같은 구석(시계 바로 위)에 다른 사업의 딱지가
                         # 따로 뜨므로(2026-12-24) 겹치지 않게 한 칸 위. 끌어서 옮긴 자리는 그대로 둔다
PANEL_GAP_OTHER = 56     # 둘째 모니터에서는 그 딱지가 우리 딱지 바로 위에 선다 — 목록이 그것을 가리지 않게 이만큼 띄워 연다
# 자리 약속(2026-12-24, 둘째 사업 대화와 맞춤 — 프로젝트 문서 claude/상자-코덱스-PC딱지-12-24.md 의 자리 표):
#   주 모니터 = 우리가 한 칸 위 · 그쪽이 맨 아래 / 둘째 모니터 = 우리가 맨 아래 · 그쪽이 한 칸 위.
#   STACK_UP·기본 자리를 바꾸면 겹친다. 바꾸기 전에 그 표를 먼저 보고 그쪽 대화에 알린다.
STALE_MIN = 180          # 마지막으로 받은 지 이만큼 지나면 회색 ? 를 같이 보인다(죽은 숫자를 믿지 않게)
PANEL_CLOSE_SEC = 90     # 펼친 목록은 이만큼 뒤 저절로 닫힌다

BG, EDGE, FG, DIM = "#1f2430", "#4b5563", "#f3f4f6", "#9ca3af"
COLORS = {"red": "#ef4444", "yellow": "#facc15", "blue": "#3b82f6", "green": "#22c55e", "gray": "#6b7280"}
NAMES = {"red": "고장", "yellow": "하실 일", "blue": "확인만"}
FONTS = ["Malgun Gothic", "맑은 고딕", "Noto Sans CJK KR", "NanumGothic", "DejaVu Sans"]

SAMPLE = {"now": "시험", "red": [{"title": "시험용 고장 줄", "where": "마지막 12/23 — 클로드가 볼게요"}],
          "yellow": [{"title": "시험용 하실 일 하나", "where": "어디서 무엇을"}, {"title": "시험용 하실 일 둘", "where": ""}],
          "blue": [{"title": "시험용 확인만", "where": "클로드 채팅에 한마디"}], "fault_error": None,
          "counts": {"red": 1, "yellow": 2, "blue": 1}}


def log(msg: str) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        if LOG.exists() and LOG.stat().st_size > 200_000:
            LOG.write_text(LOG.read_text(encoding="utf-8", errors="replace")[-60_000:], encoding="utf-8")
        with LOG.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")
    except Exception:  # noqa: BLE001 — 로그 때문에 딱지가 죽으면 안 된다
        pass


def load_json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def save_json(p: Path, obj) -> None:
    try:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        log(f"save fail {p.name}: {e}")


def python_exe(windowless: bool = False) -> str:
    """같은 파이썬의 python.exe / pythonw.exe. 딱지는 pythonw 로 뜨지만 계산은 python 으로 돌려 출력을 받는다."""
    exe = Path(sys.executable)
    if not WIN:
        return str(exe)
    want = "pythonw.exe" if windowless else "python.exe"
    cand = exe.with_name(want)
    return str(cand if cand.exists() else exe)


def _dec(b: bytes) -> str:
    """파이썬·git 은 utf-8, schtasks 같은 Windows 도구는 한글 코드페이지로 낸다."""
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp949", "replace")


def run(cmd: list[str], timeout: int = 180, cwd: Path | None = None) -> tuple[int, str]:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", GIT_TERMINAL_PROMPT="0")
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, cwd=str(cwd) if cwd else None,
                           env=env, creationflags=NO_WINDOW)
        return r.returncode, (_dec(r.stdout) + _dec(r.stderr)).strip()
    except Exception as e:  # noqa: BLE001
        return 99, f"{type(e).__name__}: {e}"


def fetch_once(pull: bool = True) -> dict | None:
    """사본을 새로 받고 목록을 계산한다. 실패하면 None(딱지는 마지막 결과를 그대로 두고 오래되면 ? 를 보인다)."""
    root = REPO_DIR if (REPO_DIR / "scripts" / "todo.py").exists() else HERE_ROOT
    pull_ok = None
    if pull and root == REPO_DIR:
        rc, out = run(["git", "-C", str(root), "pull", "--ff-only", "--quiet"], timeout=180)
        pull_ok = rc == 0
        if rc != 0:
            log(f"pull fail: {out[-160:]}")
    rc, out = run([python_exe(), str(root / "scripts" / "todo.py"), "json"], timeout=240, cwd=root)
    line = next((ln for ln in reversed(out.splitlines()) if ln.startswith("{")), "")
    try:
        data = json.loads(line)
    except Exception:  # noqa: BLE001
        log(f"todo.py json fail rc={rc}: {out[-200:]}")
        return None
    data["fetched"] = datetime.now().isoformat(timespec="seconds")
    data["pull_ok"] = pull_ok
    save_json(CACHE, data)
    return data


def file_sig() -> tuple:
    try:
        st = Path(__file__).stat()
        return (int(st.st_mtime), st.st_size)
    except Exception:  # noqa: BLE001
        return ()


# ---------------------------------------------------------------- 화면

PRIMARY: list[tuple[int, int, int, int]] = []     # 주 모니터의 작업 영역(monitors 가 채움)


def monitors(root) -> list[tuple[int, int, int, int]]:
    """모니터마다 작업 영역(작업 표시줄 뺀 곳) (왼, 위, 오른, 아래)."""
    if WIN:
        try:
            import ctypes
            from ctypes import wintypes

            class MONITORINFO(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                            ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

            user32 = ctypes.windll.user32
            found = []
            proc_t = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                                        ctypes.POINTER(wintypes.RECT), ctypes.c_void_p)

            def cb(hmon, _hdc, _rc, _lp):
                mi = MONITORINFO()
                mi.cbSize = ctypes.sizeof(MONITORINFO)
                if user32.GetMonitorInfoW(ctypes.c_void_p(hmon), ctypes.byref(mi)):
                    w = mi.rcWork
                    rect = (int(w.left), int(w.top), int(w.right), int(w.bottom))
                    found.append(rect)
                    if mi.dwFlags & 1:          # MONITORINFOF_PRIMARY
                        PRIMARY.clear()
                        PRIMARY.append(rect)
                return 1

            user32.EnumDisplayMonitors(None, None, proc_t(cb), None)
            if found:
                return sorted(found)
        except Exception as e:  # noqa: BLE001
            log(f"monitors fail: {e}")
    only = (0, 0, root.winfo_screenwidth(), root.winfo_screenheight())
    PRIMARY.clear()
    PRIMARY.append(only)
    return [only]


class App:
    def __init__(self, selftest: float = 0.0, sample: bool = False):
        import tkinter as tk
        import tkinter.font as tkfont
        self.tk = tk
        if WIN:
            try:
                import ctypes
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:  # noqa: BLE001
                pass
        self.root = tk.Tk()
        self.root.withdraw()
        self.S = max(1.0, self.root.winfo_fpixels("1i") / 96.0)
        fams = set(tkfont.families(self.root))
        fam = next((f for f in FONTS if f in fams), "TkDefaultFont")
        self.f_badge = tkfont.Font(root=self.root, family=fam, size=11, weight="bold")
        self.f_title = tkfont.Font(root=self.root, family=fam, size=10, weight="bold")
        self.f_text = tkfont.Font(root=self.root, family=fam, size=9)
        self.settings = load_json(SETTINGS, {})
        self.settings.setdefault("pos", {})
        self.data = SAMPLE if sample else load_json(CACHE, None)
        self.sample = sample
        self.q: queue.Queue = queue.Queue()
        self.fetching = False
        self.last_try = 0.0
        self.sig = file_sig()
        self.badges: list[Badge] = []
        self.mons: list = []
        self.ticks = 0
        self.selftest_until = time.time() + selftest if selftest else 0
        self.rebuild()
        self.root.after(300, self.tick)

    # --- 자료
    def start_fetch(self) -> None:
        if self.fetching or self.sample:
            return
        self.fetching = True
        self.last_try = time.time()

        def work():
            try:
                self.q.put(fetch_once())
            except Exception as e:  # noqa: BLE001
                log(f"fetch crash: {e}")
                self.q.put(None)

        threading.Thread(target=work, daemon=True).start()

    def stale(self) -> bool:
        if self.sample:
            return False
        try:
            return datetime.now() - datetime.fromisoformat(self.data["fetched"]) > timedelta(minutes=STALE_MIN)
        except Exception:  # noqa: BLE001
            return True

    def hidden(self) -> bool:
        try:
            return datetime.now() < datetime.fromisoformat(self.settings.get("hide_until", ""))
        except Exception:  # noqa: BLE001
            return False

    # --- 창
    def rebuild(self) -> None:
        for b in self.badges:
            b.destroy()
        self.mons = monitors(self.root)
        self.badges = [Badge(self, m) for m in self.mons]
        self.apply_hidden()

    def redraw(self) -> None:
        for b in self.badges:
            was_open = b.panel is not None
            b.close_panel()
            b.draw()
            b.place()
            if was_open:            # 펼쳐 둔 목록은 새 숫자로 다시 펼친다
                b.open_panel()

    def apply_hidden(self) -> None:
        h = self.hidden()
        for b in self.badges:
            if h:
                b.close_panel()
                b.win.withdraw()
            else:
                b.win.deiconify()
                b.win.attributes("-topmost", True)

    def hide_for(self, minutes: int | None) -> None:
        if minutes is None:      # 오늘은 숨기기 = 다음 날 새벽 5시까지
            t = datetime.now().replace(hour=5, minute=0, second=0, microsecond=0)
            if t <= datetime.now():
                t += timedelta(days=1)
        else:
            t = datetime.now() + timedelta(minutes=minutes)
        self.settings["hide_until"] = t.isoformat(timespec="seconds")
        save_json(SETTINGS, self.settings)
        self.apply_hidden()

    def reset_pos(self) -> None:
        self.settings["pos"] = {}
        save_json(SETTINGS, self.settings)
        self.redraw()

    def restart(self) -> None:
        log("restart: badge file changed")
        try:
            release_mutex()
            subprocess.Popen([python_exe(windowless=True), str(Path(__file__).resolve()), "--detached"],
                             creationflags=(0x00000008 | 0x00000200) if WIN else 0, close_fds=True)
        except Exception as e:  # noqa: BLE001
            log(f"restart fail: {e}")
        self.root.destroy()

    def tick(self) -> None:
        self.ticks += 1
        try:
            got = None
            while True:
                try:
                    got = self.q.get_nowait()
                    self.fetching = False
                    if got is not None:
                        self.data = got
                        self.redraw()
                        c = got.get("counts", {})
                        log(f"ok red {c.get('red')} yellow {c.get('yellow')} blue {c.get('blue')}"
                            + (f" (fault_error {got.get('fault_error')})" if got.get("fault_error") else ""))
                        if file_sig() != self.sig and not self.selftest_until:
                            self.restart()
                            return
                    else:
                        self.redraw()
                except queue.Empty:
                    break
            if not self.fetching and time.time() - self.last_try > REFRESH_MIN * 60:
                self.start_fetch()
            if self.ticks % 4 == 0 and not self.hidden():       # 다른 창 아래로 내려가지 않게
                for b in self.badges:
                    b.win.attributes("-topmost", True)
                    b.win.lift()
                    if b.panel is not None:
                        b.panel.lift()
                        if time.time() - b.panel_at > PANEL_CLOSE_SEC:
                            b.close_panel()
            if self.ticks % 30 == 0:
                if monitors(self.root) != self.mons:
                    self.rebuild()
                else:
                    self.apply_hidden()
                    if self.stale():
                        self.redraw()
            if self.selftest_until and time.time() > self.selftest_until:
                log("selftest ok")
                self.root.destroy()
                return
        except Exception as e:  # noqa: BLE001
            log(f"tick error: {type(e).__name__}: {e}")
        self.root.after(1000, self.tick)


class Badge:
    def __init__(self, app: App, mon: tuple[int, int, int, int]):
        tk = app.tk
        self.app, self.mon = app, mon
        self.key = ",".join(map(str, mon))
        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.cv = tk.Canvas(self.win, highlightthickness=0, bd=0, bg=BG, cursor="hand2")
        self.cv.pack()
        self.cv.bind("<ButtonPress-1>", self.on_press)
        self.cv.bind("<B1-Motion>", self.on_move)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        self.cv.bind("<Button-3>", lambda _e: self.toggle_panel())
        self.panel = None
        self.panel_at = 0.0
        self.w = self.h = 10
        self.drag = None
        self.draw()
        self.place()

    def destroy(self) -> None:
        self.close_panel()
        try:
            self.win.destroy()
        except Exception:  # noqa: BLE001
            pass

    # --- 그리기
    def segments(self) -> list[tuple[str, str]]:
        d = self.app.data
        if not d:
            return [("gray", "?")]
        c = d.get("counts", {})
        segs = [(k, str(c.get(k, 0))) for k in ("red", "yellow", "blue") if c.get(k, 0)]
        if d.get("fault_error"):
            segs.insert(0, ("gray", "고장?"))      # 고장 계산을 못 했으면 0 으로 보이지 않게
        if not segs:
            segs = [("green", "0")]
        if self.app.stale():
            segs.append(("gray", "?"))
        return segs

    def draw(self) -> None:
        S, f = self.app.S, self.app.f_badge
        cv = self.cv
        cv.delete("all")
        pad, gap, r = int(9 * S), int(8 * S), int(7 * S)
        h = int(30 * S)
        x = pad
        cy = h // 2
        cv.create_text(x, cy, text="폐차", anchor="w", fill=FG, font=f)
        x += f.measure("폐차") + gap
        for color, text in self.segments():
            cv.create_oval(x, cy - r, x + 2 * r, cy + r, fill=COLORS[color], outline="")
            x += 2 * r + int(3 * S)
            cv.create_text(x, cy, text=text, anchor="w", fill=FG, font=f)
            x += f.measure(text) + gap
        w = x - gap + pad
        cv.config(width=w, height=h)
        cv.create_rectangle(0, 0, w - 1, h - 1, outline=EDGE)
        self.w, self.h = w, h

    def place(self) -> None:
        l, t, r, b = self.mon
        S = self.app.S
        pos = self.app.settings["pos"].get(self.key)
        if pos and l <= pos[0] - self.w and pos[0] <= r and t <= pos[1] <= b - self.h:
            right, top = pos
        else:
            up = int(STACK_UP * S) if self.mon in PRIMARY else 0
            right, top = r - int(14 * S), b - self.h - int(10 * S) - up
        self.win.geometry(f"{self.w}x{self.h}+{int(right - self.w)}+{int(top)}")

    # --- 끌기·누르기
    def on_press(self, e) -> None:
        self.drag = (e.x_root, e.y_root, self.win.winfo_x(), self.win.winfo_y(), False)

    def on_move(self, e) -> None:
        if not self.drag:
            return
        x0, y0, wx, wy, _moved = self.drag
        dx, dy = e.x_root - x0, e.y_root - y0
        if abs(dx) + abs(dy) < 5:
            return
        self.drag = (x0, y0, wx, wy, True)
        self.close_panel()
        self.win.geometry(f"+{wx + dx}+{wy + dy}")

    def on_release(self, _e) -> None:
        if not self.drag:
            return
        moved = self.drag[4]
        self.drag = None
        if moved:
            self.win.update_idletasks()
            l, t, r, b = self.mon
            x = min(max(self.win.winfo_x(), l), r - self.w)
            y = min(max(self.win.winfo_y(), t), b - self.h)
            self.app.settings["pos"][self.key] = [x + self.w, y]
            save_json(SETTINGS, self.app.settings)
            self.place()
        else:
            self.toggle_panel()

    # --- 목록
    def toggle_panel(self) -> None:
        if self.panel is not None:
            self.close_panel()
        else:
            self.open_panel()

    def close_panel(self) -> None:
        if self.panel is not None:
            try:
                self.panel.destroy()
            except Exception:  # noqa: BLE001
                pass
            self.panel = None

    def open_panel(self) -> None:
        tk, app, S = self.app.tk, self.app, self.app.S
        d = app.data or {}
        p = tk.Toplevel(app.root)
        p.overrideredirect(True)
        p.attributes("-topmost", True)
        box = tk.Frame(p, bg="#111827", highlightbackground=EDGE, highlightthickness=1)
        box.pack()
        wrap = int(430 * S)
        when = (d.get("fetched") or "")[5:16].replace("T", " ").replace("-", "/") or "아직 못 받음"
        tk.Label(box, text=f"폐차 할 일 · {when} 확인", bg="#111827", fg=FG, font=app.f_title,
                 anchor="w").pack(fill="x", padx=int(10 * S), pady=(int(8 * S), int(2 * S)))
        self.note = tk.Label(box, text="줄을 누르면 복사됩니다 → 클로드 채팅에 붙여 넣기(Ctrl+V)", bg="#111827", fg=DIM,
                             font=app.f_text, anchor="w")
        self.note.pack(fill="x", padx=int(10 * S))
        any_row = False
        for color in ("red", "yellow", "blue"):
            rows = d.get(color) or []
            if not rows:
                continue
            any_row = True
            head = tk.Frame(box, bg="#111827")
            head.pack(fill="x", padx=int(10 * S), pady=(int(8 * S), 0))
            dot = tk.Canvas(head, width=int(12 * S), height=int(12 * S), bg="#111827", highlightthickness=0)
            dot.create_oval(1, 1, int(11 * S), int(11 * S), fill=COLORS[color], outline="")
            dot.pack(side="left")
            tk.Label(head, text=f" {NAMES[color]} {len(rows)}", bg="#111827", fg=FG, font=app.f_title).pack(side="left")
            for it in rows:
                text = it.get("title", "")
                where = it.get("where", "")
                row = tk.Frame(box, bg="#111827", cursor="hand2")
                row.pack(fill="x", padx=int(14 * S), pady=(int(3 * S), 0))
                a = tk.Label(row, text="· " + text, bg="#111827", fg=FG, font=app.f_text, anchor="w",
                             justify="left", wraplength=wrap)
                a.pack(fill="x")
                widgets = [row, a]
                if where:
                    bl = tk.Label(row, text="   " + where, bg="#111827", fg=DIM, font=app.f_text, anchor="w",
                                  justify="left", wraplength=wrap)
                    bl.pack(fill="x")
                    widgets.append(bl)
                copy = f"[딱지 {NAMES[color]}] {text}" + (f" — {where}" if where else "")
                for wdg in widgets:
                    wdg.bind("<Button-1>", lambda _e, s=copy: self.copy(s))
        if not any_row:
            msg = "남은 것 없음" if d else "아직 목록을 못 받았습니다(인터넷·git 확인)"
            tk.Label(box, text=msg, bg="#111827", fg=FG, font=app.f_text, anchor="w").pack(
                fill="x", padx=int(14 * S), pady=(int(8 * S), 0))
        if d.get("fault_error"):
            tk.Label(box, text=f"고장 계산을 못 했습니다: {d['fault_error']}", bg="#111827", fg="#fca5a5",
                     font=app.f_text, anchor="w", wraplength=wrap, justify="left").pack(
                fill="x", padx=int(10 * S), pady=(int(6 * S), 0))
        bar = tk.Frame(box, bg="#111827")
        bar.pack(fill="x", padx=int(8 * S), pady=int(8 * S))
        for label, fn in (("새로 고침", self.do_refresh), ("1시간 숨기기", lambda: app.hide_for(60)),
                          ("오늘은 숨기기", lambda: app.hide_for(None)), ("자리 처음으로", app.reset_pos),
                          ("닫기", self.close_panel)):
            bt = tk.Label(bar, text=label, bg="#374151", fg=FG, font=app.f_text, padx=int(6 * S), pady=int(2 * S),
                          cursor="hand2")
            bt.pack(side="left", padx=int(2 * S))
            bt.bind("<Button-1>", lambda _e, f=fn: f())
        p.update_idletasks()
        w, h = p.winfo_reqwidth(), p.winfo_reqheight()
        l, t, r, b = self.mon
        bx, by = self.win.winfo_x(), self.win.winfo_y()
        x = min(max(l + 4, bx + self.w - w), r - w - 4)
        moved = self.key in self.app.settings["pos"]          # 끌어서 옮긴 딱지는 그냥 바로 위에 연다
        gap = 6 if (self.mon in PRIMARY or moved) else PANEL_GAP_OTHER
        y = by - h - int(gap * S)
        if y < t + 4:
            y = min(by + self.h + int(6 * S), b - h - 4)
        p.geometry(f"+{int(x)}+{int(y)}")
        self.panel, self.panel_at = p, time.time()

    def copy(self, text: str) -> None:
        try:
            self.app.root.clipboard_clear()
            self.app.root.clipboard_append(text)
            self.app.root.update()
            self.note.config(text="복사됨 — 클로드 채팅에 붙여 넣으세요(Ctrl+V)", fg="#86efac")
            self.panel_at = time.time()
        except Exception as e:  # noqa: BLE001
            log(f"copy fail: {e}")

    def do_refresh(self) -> None:
        self.app.last_try = 0.0
        self.app.start_fetch()
        try:
            self.note.config(text="새로 받는 중… 1분쯤 걸립니다", fg=DIM)
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------- 하나만 뜨게

_mutex = None


def take_mutex() -> bool:
    global _mutex
    if not WIN:
        return True
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.restype = ctypes.c_void_p
        k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
        ctypes.set_last_error(0)
        _mutex = k.CreateMutexW(None, 0, MUTEX)
        return ctypes.get_last_error() != 183      # ERROR_ALREADY_EXISTS
    except Exception as e:  # noqa: BLE001
        log(f"mutex fail: {e}")
        return True


def release_mutex() -> None:
    global _mutex
    if WIN and _mutex:
        try:
            import ctypes
            ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(_mutex))
        except Exception:  # noqa: BLE001
            pass
        _mutex = None


def running() -> bool:
    """딱지가 이미 떠 있나(같은 이름의 잠금이 있는지로 본다)."""
    if not WIN:
        return False
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenMutexW.restype = ctypes.c_void_p
        k.OpenMutexW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
        h = k.OpenMutexW(0x00100000, 0, MUTEX)      # SYNCHRONIZE
        if h:
            k.CloseHandle(ctypes.c_void_p(h))
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


# ---------------------------------------------------------------- 설치·상태

def status() -> int:
    print(f"폴더: {APP_DIR}")
    print(f"사본: {'있음' if (REPO_DIR / 'scripts' / 'todo.py').exists() else '없음'} ({REPO_DIR})")
    if WIN:
        rc, out = run(["schtasks", "/Query", "/TN", TASK, "/FO", "LIST"], timeout=30)
        print(f"Windows 작업 {TASK}: {'있음' if rc == 0 else '없음'}")
        print(f"딱지 프로세스: {'떠 있음' if running() else '안 떠 있음'}")
    d = load_json(CACHE, None)
    if d:
        c = d.get("counts", {})
        print(f"마지막 결과: {d.get('fetched')} · 빨강 {c.get('red')} · 노랑 {c.get('yellow')} · 파랑 {c.get('blue')}"
              + (f" · 고장 계산 못 함({d.get('fault_error')})" if d.get("fault_error") else ""))
    else:
        print("마지막 결과: 없음")
    if LOG.exists():
        tail = LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-6:]
        print("로그 끝:")
        for ln in tail:
            print("  " + ln)
    return 0


def install() -> int:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    if not (REPO_DIR / ".git").exists():
        rc, out = run(["git", "clone", "--quiet", "--filter=blob:none", "--sparse", REPO_URL, str(REPO_DIR)], timeout=600)
        if rc != 0:
            print(f"사본 받기 실패: {out[-300:]}")
            return 1
        rc, out = run(["git", "-C", str(REPO_DIR), "sparse-checkout", "set", "scripts", "data", "docs"], timeout=600)
        if rc != 0:
            print(f"사본 고르기 실패: {out[-300:]}")
            return 1
        print(f"사본 받음: {REPO_DIR}")
    else:
        rc, out = run(["git", "-C", str(REPO_DIR), "pull", "--ff-only", "--quiet"], timeout=300)
        print("사본 새로 받음" if rc == 0 else f"사본 새로 받기 실패(있는 것으로 계속): {out[-200:]}")
    script = REPO_DIR / "scripts" / "pc_todo_badge.py"
    if not script.exists():
        print(f"사본에 딱지 파일이 없음: {script}")
        return 1
    if not WIN:
        print("Windows 가 아니라 작업은 만들지 않음")
        return 0
    pyw = python_exe(windowless=True)
    if not pyw.lower().endswith("pythonw.exe"):
        print(f"주의: pythonw.exe 를 못 찾아 {pyw} 로 띄움(검은 창이 같이 뜰 수 있음)")
    rc, out = run(["schtasks", "/Create", "/F", "/TN", TASK, "/SC", "MINUTE", "/MO", "10",
                   "/TR", f'"{pyw}" "{script}"'], timeout=60)
    print(f"Windows 작업 {TASK}: {'만듦(10분마다, 이미 떠 있으면 바로 끝남)' if rc == 0 else '실패 — ' + out[-300:]}")
    if rc != 0:
        return 1
    if not running():
        subprocess.Popen([pyw, str(script), "--detached"], creationflags=0x00000008 | 0x00000200, close_fds=True)
        print("딱지를 띄움 — 첫 숫자는 1분쯤 뒤에 나옵니다")
        for _ in range(45):
            time.sleep(2)
            d = load_json(CACHE, None)
            if d and d.get("fetched", "") > (datetime.now() - timedelta(minutes=3)).isoformat():
                break
    else:
        print("딱지가 이미 떠 있음")
    return status()


def uninstall() -> int:
    if WIN:
        rc, out = run(["schtasks", "/Delete", "/F", "/TN", TASK], timeout=60)
        print(f"Windows 작업 {TASK}: {'지움' if rc == 0 else '없거나 못 지움 — ' + out[-200:]}")
    print("떠 있는 딱지는 목록의 '오늘은 숨기기'로 숨기거나 PC 를 다시 켜면 사라집니다. 사본·설정은 남겨 둠: " + str(APP_DIR))
    return 0


def main() -> int:
    args = sys.argv[1:]
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    if "--install" in args:
        return install()
    if "--uninstall" in args:
        return uninstall()
    if "--status" in args:
        return status()
    if "--dump" in args:
        d = fetch_once(pull="--no-pull" not in args)
        if not d:
            print("못 받음 — 로그를 보세요: " + str(LOG))
            return 1
        c = d["counts"]
        print(f"빨강 {c['red']} · 노랑 {c['yellow']} · 파랑 {c['blue']}" + (f" · 고장 계산 못 함({d['fault_error']})" if d.get("fault_error") else ""))
        return 0
    if "--selftest" in args:
        sec = 3.0
        if "--seconds" in args:
            sec = float(args[args.index("--seconds") + 1])
        app = App(selftest=sec, sample="--sample" in args)
        if "--open" in args and app.badges:
            app.root.after(600, app.badges[0].open_panel)
        app.root.mainloop()
        return 0
    # Windows 작업이 띄운 프로세스는 기본 제한(72시간)에 걸려 사흘마다 꺼진다(2026-12-24 PC 설치 때 확인).
    # 그래서 작업이 띄운 쪽은 딱지를 따로 떼어 띄우고 바로 끝난다 — 작업은 1초 만에 끝나고 딱지는 제한 밖에서 돈다.
    if WIN and "--detached" not in args:
        if running():
            return 0
        me = [python_exe(windowless=True), str(Path(__file__).resolve()), "--detached"]
        try:
            try:
                subprocess.Popen(me, creationflags=0x00000008 | 0x00000200 | 0x01000000, close_fds=True)
            except OSError:      # 작업 묶음에서 떼어 내기가 막혀 있으면 그 표시 없이
                subprocess.Popen(me, creationflags=0x00000008 | 0x00000200, close_fds=True)
            return 0
        except Exception as e:  # noqa: BLE001 — 못 떼면 예전처럼 이 프로세스에서 띄운다
            log(f"detach fail: {type(e).__name__}: {e}")
    if not take_mutex():
        return 0
    log("start")
    try:
        app = App()
        app.start_fetch()
        app.root.mainloop()
    except Exception as e:  # noqa: BLE001
        log(f"crash: {type(e).__name__}: {e}")
        return 1
    finally:
        release_mutex()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
