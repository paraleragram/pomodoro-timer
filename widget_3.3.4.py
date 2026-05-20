"""
widget.py — мини-окно поверх всех окон для Pomodoro Timer
Запустить отдельно: python widget.py
Читает widget_state.json который пишет app.py каждую секунду.
"""
import tkinter as tk
import json
import os
import sys

STATE_FILE = os.path.join(os.path.dirname(__file__), "widget_state.json")
REFRESH_MS = 600   # как часто читать файл

# ── цвета ─────────────────────────────────────────────────────────────────────
BG       = "#fff8f0"
TEXT     = "#3d2c2c"
MUTED    = "#9e7b7b"
BORDER_DEFAULT = "#ff6b6b"

COLOR_MAP = {
    "#ff6b6b": "#ff6b6b",   # focus
    "#51cf66": "#51cf66",   # break
    "#339af0": "#339af0",   # stopwatch
}

class FloatWidget:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Pomodoro")
        self.root.resizable(False, False)
        self.root.configure(bg=BG)

        # Поверх всех окон
        self.root.attributes("-topmost", True)

        # Без стандартной рамки — рисуем свою
        self.root.overrideredirect(True)

        # Полупрозрачность (Windows + macOS)
        try:
            self.root.attributes("-alpha", 0.93)
        except Exception:
            pass

        self._build_ui()
        self._place_bottom_right()
        self._drag_init()

        # Запуск чтения состояния
        self._last_mtime = 0
        self._poll()
        self.root.mainloop()

    def _build_ui(self):
        root = self.root

        # Внешняя рамка (имитация border-radius через padding + relief)
        self.frame = tk.Frame(root, bg=BG, bd=2, relief="groove",
                              highlightbackground=BORDER_DEFAULT,
                              highlightthickness=2)
        self.frame.pack(padx=0, pady=0, fill="both", expand=True)

        # Заголовок строки с кнопкой закрытия
        top_row = tk.Frame(self.frame, bg=BG)
        top_row.pack(fill="x", padx=10, pady=(8, 0))

        self.lbl_mode = tk.Label(top_row, text="Таймер", bg=BG,
                                 fg=MUTED, font=("Arial", 10, "bold"))
        self.lbl_mode.pack(side="left")

        close_btn = tk.Button(top_row, text="✕", bg=BG, fg=MUTED,
                              relief="flat", bd=0, cursor="hand2",
                              font=("Arial", 11, "bold"),
                              activebackground=BG, activeforeground=BORDER_DEFAULT,
                              command=self.root.destroy)
        close_btn.pack(side="right")

        # Большой таймер
        self.lbl_time = tk.Label(self.frame, text="00:00", bg=BG,
                                 fg=TEXT, font=("Arial", 42, "bold"))
        self.lbl_time.pack(padx=24, pady=(2, 2))

        # Статус
        self.lbl_status = tk.Label(self.frame, text="⏸ пауза", bg=BG,
                                   fg=MUTED, font=("Arial", 10))
        self.lbl_status.pack(pady=(0, 10))

        # Сделать все элементы перетаскиваемыми
        for w in (self.frame, self.lbl_mode, self.lbl_time, self.lbl_status, top_row):
            w.bind("<ButtonPress-1>",   self._drag_start)
            w.bind("<B1-Motion>",       self._drag_move)

    def _place_bottom_right(self):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w  = self.root.winfo_reqwidth()
        h  = self.root.winfo_reqheight()
        x  = sw - w - 28
        y  = sh - h - 60
        self.root.geometry(f"+{x}+{y}")

    # ── drag ──────────────────────────────────────────────────────────────────
    def _drag_init(self):
        self._dx = 0
        self._dy = 0

    def _drag_start(self, e):
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def _drag_move(self, e):
        x = e.x_root - self._dx
        y = e.y_root - self._dy
        self.root.geometry(f"+{x}+{y}")

    # ── state polling ─────────────────────────────────────────────────────────
    def _poll(self):
        try:
            mtime = os.path.getmtime(STATE_FILE)
            if mtime != self._last_mtime:
                self._last_mtime = mtime
                with open(STATE_FILE, "r", encoding="utf-8") as f:
                    s = json.load(f)
                self._apply(s)
        except Exception:
            pass
        self.root.after(REFRESH_MS, self._poll)

    def _apply(self, s):
        time_str = s.get("time", "00:00")
        label    = s.get("label", "Таймер")
        color    = s.get("color", BORDER_DEFAULT)
        running  = s.get("running", False)

        # Убрать эмодзи из label для tkinter (не все шрифты поддерживают)
        clean_label = label.replace("🎯","").replace("☕","").replace("⏱","").strip()

        self.lbl_time.config(text=time_str, fg=color if color != "#339af0" else TEXT)
        self.lbl_mode.config(text=clean_label)
        self.lbl_status.config(text="▶ идёт…" if running else "⏸ пауза")

        # Обновить цвет рамки
        self.frame.config(highlightbackground=color)


if __name__ == "__main__":
    if not os.path.exists(STATE_FILE):
        # Создать файл-заглушку если app.py ещё не запущен
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"time":"00:00","label":"Таймер","color":"#ff6b6b","running":False}, f)
    FloatWidget()
