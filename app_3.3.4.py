import streamlit as st
import time
import json
import os
import uuid
from datetime import datetime, date, timedelta

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="🍅 Pomodoro Timer",
    page_icon="🍅",
    layout="wide",
    initial_sidebar_state="expanded",
)

with open("style.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# ── One-time injection: floating widget + title fix ──────────────────────────
# Rendered once; survives reruns because Streamlit never replaces components.v1.html
# that have already been mounted (the iframe DOM is preserved).
if "widget_injected" not in st.session_state:
    st.session_state.widget_injected = True


TELEGRAM_USERNAME = "paraleragram"

# ── Persistence ───────────────────────────────────────────────────────────────
DATA_FILE = "pomodoro_data.json"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE) as f:
            return json.load(f)
    return {
        "sessions": [],
        "total_focus_min": 0,
        "total_breaks": 0,
        "streak_days": [],
        "badges": [],
        "notes": [],
        "tasks_done": 0,
    }

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

# ── Streak helper ─────────────────────────────────────────────────────────────
def _streak(data):
    days = sorted(set(data.get("streak_days", [])))
    if not days:
        return 0
    streak = max_streak = 1
    for i in range(1, len(days)):
        d1 = datetime.strptime(days[i-1], "%Y-%m-%d").date()
        d2 = datetime.strptime(days[i], "%Y-%m-%d").date()
        if (d2 - d1).days == 1:
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 1
    return max_streak

# ── Badges ────────────────────────────────────────────────────────────────────
def _completed(d):
    return [s for s in d["sessions"] if s.get("completed")]

BADGES = [
    {"id": "first_tomato",    "emoji": "🍅", "name": "Первый помидор",    "desc": "Завершить первый сеанс",          "req": lambda d: len(_completed(d)) >= 1},
    {"id": "five_sessions",   "emoji": "🔥", "name": "В огне!",            "desc": "5 завершённых сеансов",           "req": lambda d: len(_completed(d)) >= 5},
    {"id": "twenty_sessions", "emoji": "💪", "name": "Качаю мозг",         "desc": "20 завершённых сеансов",          "req": lambda d: len(_completed(d)) >= 20},
    {"id": "fifty_sessions",  "emoji": "🎖️","name": "Ветеран фокуса",     "desc": "50 завершённых сеансов",          "req": lambda d: len(_completed(d)) >= 50},
    {"id": "one_hour",        "emoji": "⏰", "name": "Час концентрации",    "desc": "60+ минут фокуса суммарно",       "req": lambda d: d["total_focus_min"] >= 60},
    {"id": "five_hours",      "emoji": "🕔", "name": "Полдня в потоке",     "desc": "300+ минут фокуса суммарно",      "req": lambda d: d["total_focus_min"] >= 300},
    {"id": "ten_hours",       "emoji": "🏆", "name": "Мастер фокуса",       "desc": "600+ минут фокуса суммарно",      "req": lambda d: d["total_focus_min"] >= 600},
    {"id": "marathon",        "emoji": "🏃", "name": "Марафонец",           "desc": "Сеанс 90+ минут",                 "req": lambda d: any(s.get("duration_min", 0) >= 90 for s in d["sessions"])},
    {"id": "streak_2",        "emoji": "📅", "name": "2 дня подряд",        "desc": "Заниматься 2 дня подряд",         "req": lambda d: _streak(d) >= 2},
    {"id": "streak_7",        "emoji": "🌟", "name": "Недельный герой",     "desc": "7 дней подряд",                   "req": lambda d: _streak(d) >= 7},
    {"id": "streak_30",       "emoji": "🌙", "name": "Месяц силы",          "desc": "30 дней подряд",                  "req": lambda d: _streak(d) >= 30},
    {"id": "night_owl",       "emoji": "🦉", "name": "Ночная сова",         "desc": "Сеанс после 22:00",               "req": lambda d: any(s.get("hour", 0) >= 22 for s in d["sessions"])},
    {"id": "early_bird",      "emoji": "🐦", "name": "Ранняя пташка",       "desc": "Сеанс до 8:00",                  "req": lambda d: any(s.get("hour", 12) < 8 for s in d["sessions"])},
    {"id": "breaker",         "emoji": "☕", "name": "Мастер перерывов",    "desc": "10+ перерывов",                   "req": lambda d: d["total_breaks"] >= 10},
    {"id": "breaker50",       "emoji": "🫖", "name": "Чай-мастер",          "desc": "50 перерывов",                    "req": lambda d: d["total_breaks"] >= 50},
    {"id": "task_1",          "emoji": "✅", "name": "Первая галочка",      "desc": "Выполнить первое задание",        "req": lambda d: d.get("tasks_done", 0) >= 1},
    {"id": "task_10",         "emoji": "📋", "name": "Список выполнен",     "desc": "10 выполненных заданий",          "req": lambda d: d.get("tasks_done", 0) >= 10},
    {"id": "task_50",         "emoji": "🗂️","name": "Продуктивный монстр", "desc": "50 выполненных заданий",          "req": lambda d: d.get("tasks_done", 0) >= 50},
    {"id": "note_writer",     "emoji": "📝", "name": "Писатель заметок",    "desc": "Создать 5+ заметок",              "req": lambda d: len(d.get("notes", [])) >= 5},
]

def check_badges(data):
    new_badges = []
    for badge in BADGES:
        if badge["id"] not in data["badges"]:
            try:
                if badge["req"](data):
                    data["badges"].append(badge["id"])
                    new_badges.append(badge)
            except Exception:
                pass
    return new_badges

# ── Sound ─────────────────────────────────────────────────────────────────────
BEEP_HTML = """<script>
(function(){
  var ctx = new (window.AudioContext || window.webkitAudioContext)();
  function beep(freq,dur,vol,delay){
    var o=ctx.createOscillator(),g=ctx.createGain();
    o.connect(g);g.connect(ctx.destination);
    o.type='sine';o.frequency.value=freq;
    g.gain.setValueAtTime(vol,ctx.currentTime+delay);
    g.gain.exponentialRampToValueAtTime(0.001,ctx.currentTime+delay+dur);
    o.start(ctx.currentTime+delay);o.stop(ctx.currentTime+delay+dur+0.05);
  }
  beep(880,0.3,0.5,0);beep(660,0.3,0.5,0.35);beep(880,0.5,0.5,0.7);
})();
</script>"""

def play_sound():
    if st.session_state.get("sound_on", True):
        st.components.v1.html(BEEP_HTML, height=0)

def fmt(s):
    s = max(0, int(s))
    return f"{s//60:02d}:{s%60:02d}"

def pct(elapsed, total):
    return 0.0 if total <= 0 else min(1.0, elapsed / total)

# ── Session state ─────────────────────────────────────────────────────────────
for k, v in {
    "timer_running": False, "break_running": False,
    "elapsed": 0, "countdown_left": 0, "break_left": 0,
    "start_time": None, "break_start_time": None,
    "session_completed": False, "break_completed": False,
    "new_badges": [], "data": load_data(),
    "sound_played": False, "sound_on": True,
    "show_feedback": False,
}.items():
    if k not in st.session_state:
        st.session_state[k] = v

data = st.session_state["data"]

# ═══════════════════════════════ SIDEBAR ══════════════════════════════════════
with st.sidebar:
    st.markdown('<div class="sidebar-title">🍅 Pomodoro</div>', unsafe_allow_html=True)

    mode = st.radio("Режим таймера", ["⏱ Секундомер", "⏳ Обратный отсчёт"], key="mode_radio")
    is_countdown = mode == "⏳ Обратный отсчёт"
    focus_min = st.slider("🎯 Фокус (мин)", 5, 120, 25, 5) if is_countdown else 25
    break_min = st.slider("☕ Перерыв (мин)", 5, 120, 5, 5)

    st.markdown("---")
    st.session_state.sound_on = st.toggle("🔔 Звук завершения", value=True)

    st.markdown("---")
    # ── Feedback button ───────────────────────────────────────────────────────
    st.markdown("### 💬 Обратная связь")
    st.caption("Нашли баг или есть идея? Напишите нам!")
    if st.button("📨 Написать об ошибке", use_container_width=True):
        st.session_state.show_feedback = not st.session_state.show_feedback

    if st.session_state.show_feedback:
        bug_text = st.text_area(
            "Опишите проблему:",
            placeholder="Например: таймер не останавливается после нажатия паузы...",
            height=100,
            key="bug_text_input",
        )
        if bug_text.strip():
            encoded = bug_text.strip().replace(" ", "%20").replace("\n", "%0A")
            tg_url = f"https://t.me/{TELEGRAM_USERNAME}?text=🐛%20Баг-репорт:%0A{encoded}"
            st.markdown(
                f'<a href="{tg_url}" target="_blank" class="tg-button">✈️ Отправить в Telegram</a>',
                unsafe_allow_html=True,
            )
        else:
            tg_url = f"https://t.me/{TELEGRAM_USERNAME}"
            st.markdown(
                f'<a href="{tg_url}" target="_blank" class="tg-button">✈️ Открыть чат</a>',
                unsafe_allow_html=True,
            )

# ═══════════════════════════ MAIN LAYOUT ══════════════════════════════════════
col_timer, col_right = st.columns([3, 2], gap="large")

# ══════════════════════════ TIMER COLUMN ══════════════════════════════════════
with col_timer:
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown('<h2 class="section-title">🍅 Таймер фокуса</h2>', unsafe_allow_html=True)

    now = time.time()

    # Timer logic
    if st.session_state.timer_running and not st.session_state.break_running:
        elapsed = now - st.session_state.start_time
        if is_countdown:
            left = focus_min * 60 - elapsed
            if left <= 0:
                st.session_state.timer_running = False
                st.session_state.session_completed = True
                st.session_state.elapsed = focus_min * 60
                today = date.today().isoformat()
                data["sessions"].append({
                    "date": today, "duration_min": focus_min,
                    "mode": "countdown", "completed": True,
                    "hour": datetime.now().hour,
                })
                data["total_focus_min"] += focus_min
                if today not in data["streak_days"]:
                    data["streak_days"].append(today)
                st.session_state.new_badges = check_badges(data)
                save_data(data)
                if not st.session_state.sound_played:
                    play_sound(); st.session_state.sound_played = True
            else:
                st.session_state.countdown_left = left
                st.session_state.elapsed = elapsed
        else:
            st.session_state.elapsed = elapsed

    # Break logic
    if st.session_state.break_running:
        break_elapsed = now - st.session_state.break_start_time
        left = break_min * 60 - break_elapsed
        if left <= 0:
            st.session_state.break_running = False
            st.session_state.break_completed = True
            data["total_breaks"] += 1
            save_data(data)
            if not st.session_state.sound_played:
                play_sound(); st.session_state.sound_played = True
        else:
            st.session_state.break_left = left

    # Display
    if st.session_state.break_running:
        display_time = fmt(st.session_state.break_left)
        progress     = pct(break_min*60 - st.session_state.break_left, break_min*60)
        label        = "☕ Перерыв"; color_class = "break"
    elif is_countdown:
        display_time = fmt(st.session_state.countdown_left if st.session_state.timer_running else focus_min*60)
        progress     = pct(st.session_state.elapsed, focus_min*60)
        label        = "🎯 Фокус";  color_class = "focus"
    else:
        display_time = fmt(st.session_state.elapsed)
        progress     = 0.0
        label        = "⏱ Секундомер"; color_class = "stopwatch"

    r = 110; circ = 2 * 3.14159 * r; dash_offset = circ * (1 - progress)
    ring_color = {"focus":"#ff6b6b","break":"#51cf66","stopwatch":"#339af0"}[color_class]

    st.markdown(f"""
    <div class="timer-ring-wrap">
      <svg width="280" height="280" viewBox="0 0 280 280">
        <circle cx="140" cy="140" r="{r}" fill="none" stroke="#f0e6e6" stroke-width="14"/>
        <circle cx="140" cy="140" r="{r}" fill="none"
                stroke="{ring_color}" stroke-width="14" stroke-linecap="round"
                stroke-dasharray="{circ:.1f}" stroke-dashoffset="{dash_offset:.1f}"
                transform="rotate(-90 140 140)"
                style="transition:stroke-dashoffset 1s linear;"/>
        <text x="140" y="128" text-anchor="middle"
              font-family="'Nunito',sans-serif" font-size="42" font-weight="800" fill="#3d2c2c">{display_time}</text>
        <text x="140" y="162" text-anchor="middle"
              font-family="'Nunito',sans-serif" font-size="16" fill="#9e7b7b">{label}</text>
      </svg>
    </div>""", unsafe_allow_html=True)

    # ── Write widget state for tkinter overlay ────────────────────────────────
    WIDGET_STATE_FILE = "widget_state.json"
    try:
        with open(WIDGET_STATE_FILE, "w", encoding="utf-8") as _wf:
            json.dump({
                "time":    display_time,
                "label":   label,
                "color":   ring_color,
                "running": bool(st.session_state.timer_running or st.session_state.break_running),
            }, _wf)
    except Exception:
        pass

    # ── Hint to launch tkinter widget ─────────────────────────────────────────
    st.markdown("""
    <div style="text-align:center;margin:6px 0 14px;">
      <div style="font-size:0.78rem;color:#9e7b7b;background:#fff0f0;
                  border-radius:12px;padding:8px 16px;display:inline-block;
                  border:1px solid #ffd6d6;line-height:1.6;">
        📌 Мини-окно поверх всех &mdash; запустите отдельно в терминале:<br>
        <code style="color:#ff6b6b;font-weight:700;">python widget.py</code>
      </div>
    </div>""", unsafe_allow_html=True)

    b1, b2, b3 = st.columns(3)
    with b1:
        if not st.session_state.timer_running and not st.session_state.break_running:
            if st.button("▶ Старт", use_container_width=True, type="primary"):
                st.session_state.timer_running = True
                st.session_state.start_time = time.time() - st.session_state.elapsed
                st.session_state.session_completed = False
                st.session_state.sound_played = False
                st.rerun()
        else:
            if st.button("⏸ Пауза", use_container_width=True):
                st.session_state.timer_running = False
                st.session_state.break_running = False
                st.rerun()
    with b2:
        if st.button("🔄 Сброс", use_container_width=True):
            st.session_state.update({
                "timer_running": False, "break_running": False,
                "elapsed": 0, "countdown_left": focus_min*60,
                "break_left": break_min*60,
                "session_completed": False, "break_completed": False,
                "sound_played": False,
            })
            st.rerun()
    with b3:
        if st.session_state.session_completed and not st.session_state.break_running:
            if st.button("☕ Перерыв", use_container_width=True, type="secondary"):
                st.session_state.break_running = True
                st.session_state.break_start_time = time.time()
                st.session_state.break_left = break_min * 60
                st.session_state.session_completed = False
                st.session_state.sound_played = False
                st.rerun()

    if st.session_state.session_completed:
        st.markdown('<div class="notif success">🎉 Сеанс завершён! Отличная работа!</div>', unsafe_allow_html=True)
    if st.session_state.break_completed:
        st.markdown('<div class="notif break-done">☀️ Перерыв окончен! Время работать!</div>', unsafe_allow_html=True)
        st.session_state.break_completed = False
    if st.session_state.new_badges:
        for b in st.session_state.new_badges:
            st.markdown(f'<div class="notif badge-notif">{b["emoji"]} Новый значок: <b>{b["name"]}</b> — {b["desc"]}</div>', unsafe_allow_html=True)
        st.session_state.new_badges = []

    st.markdown('</div>', unsafe_allow_html=True)

    # ════════════════════════ NOTES SECTION ══════════════════════════════════
    st.markdown('<div class="section-card notes-card">', unsafe_allow_html=True)
    st.markdown('<h2 class="section-title">📝 Заметки и задания</h2>', unsafe_allow_html=True)

    add_col, type_col = st.columns([4, 1])
    with add_col:
        new_note_text = st.text_input("", placeholder="Напишите заметку или задание…",
                                      label_visibility="collapsed", key="new_note_input")
    with type_col:
        is_task = st.toggle("☑ Задание", value=True, key="new_note_is_task")

    if st.button("➕ Добавить", use_container_width=True):
        if new_note_text.strip():
            data["notes"].append({
                "id": str(uuid.uuid4())[:8],
                "text": new_note_text.strip(),
                "done": False,
                "is_task": is_task,
                "created": datetime.now().isoformat(),
            })
            check_badges(data)
            save_data(data)
            st.rerun()

    notes = data.get("notes", [])
    to_delete = None

    if notes:
        for note in notes:
            nid = note["id"]
            nc1, nc2, nc3 = st.columns([0.5, 6, 0.5])
            with nc1:
                if note.get("is_task"):
                    checked = st.checkbox("", value=note["done"], key=f"chk_{nid}",
                                          label_visibility="collapsed")
                    if checked != note["done"]:
                        note["done"] = checked
                        if checked:
                            data["tasks_done"] = data.get("tasks_done", 0) + 1
                            new_b = check_badges(data)
                            if new_b:
                                st.session_state.new_badges.extend(new_b)
                        save_data(data)
                        st.rerun()
                else:
                    st.markdown("📌", unsafe_allow_html=True)
            with nc2:
                css_cls = "note-done" if note.get("done") else "note-text"
                st.markdown(f'<span class="{css_cls}">{note["text"]}</span>', unsafe_allow_html=True)
            with nc3:
                if st.button("✕", key=f"del_{nid}"):
                    to_delete = nid

        if to_delete:
            data["notes"] = [n for n in data["notes"] if n["id"] != to_delete]
            save_data(data)
            st.rerun()

        tasks      = [n for n in notes if n.get("is_task")]
        done_tasks = [n for n in tasks if n.get("done")]
        if tasks:
            pbar_w = int(len(done_tasks) / len(tasks) * 100)
            st.markdown(f"""
            <div class="task-progress-wrap">
              <div class="task-progress-bar" style="width:{pbar_w}%"></div>
            </div>
            <div class="task-progress-label">{len(done_tasks)}/{len(tasks)} заданий выполнено</div>
            """, unsafe_allow_html=True)
    else:
        st.markdown('<div class="notes-empty">Пока пусто — добавьте первое задание! ✨</div>',
                    unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

# ══════════════════════════ RIGHT COLUMN ══════════════════════════════════════
with col_right:
    # ── Quick stats ───────────────────────────────────────────────────────────
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown('<h2 class="section-title">📊 Статистика</h2>', unsafe_allow_html=True)
    total_sessions = len([s for s in data["sessions"] if s.get("completed")])
    total_hours    = round(data["total_focus_min"] / 60, 1)
    streak         = _streak(data)
    tasks_done     = data.get("tasks_done", 0)
    m1, m2 = st.columns(2)
    m1.markdown(f'<div class="metric-box"><div class="metric-val">{total_sessions}</div><div class="metric-lbl">сеансов</div></div>', unsafe_allow_html=True)
    m2.markdown(f'<div class="metric-box"><div class="metric-val">{total_hours}ч</div><div class="metric-lbl">фокуса</div></div>', unsafe_allow_html=True)
    m3, m4 = st.columns(2)
    m3.markdown(f'<div class="metric-box"><div class="metric-val">{streak}🔥</div><div class="metric-lbl">серия</div></div>', unsafe_allow_html=True)
    m4.markdown(f'<div class="metric-box"><div class="metric-val">{tasks_done}✅</div><div class="metric-lbl">заданий</div></div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Weekly chart ──────────────────────────────────────────────────────────
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown('<h2 class="section-title">📅 Неделя</h2>', unsafe_allow_html=True)
    today = date.today()
    week_days  = [(today - timedelta(days=6-i)) for i in range(7)]
    day_labels = ["Пн","Вт","Ср","Чт","Пт","Сб","Вс"]
    dow_labels = [day_labels[d.weekday()] for d in week_days]
    minutes_by_day = {}
    for s in data["sessions"]:
        if s.get("completed"):
            minutes_by_day[s["date"]] = minutes_by_day.get(s["date"], 0) + s.get("duration_min", 0)
    day_mins = [minutes_by_day.get(d.isoformat(), 0) for d in week_days]
    max_m = max(day_mins) if any(day_mins) else 1
    bars_html = '<div class="bar-chart">'
    for i, (lbl, mins) in enumerate(zip(dow_labels, day_mins)):
        h = max(4, int(80 * mins / max_m)) if mins > 0 else 4
        today_cls = " today-bar" if week_days[i] == today else ""
        bars_html += (f'<div class="bar-col"><div class="bar-val">{mins if mins else ""}</div>'
                      f'<div class="bar{today_cls}" style="height:{h}px"></div>'
                      f'<div class="bar-lbl">{lbl}</div></div>')
    bars_html += '</div>'
    st.markdown(bars_html, unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Badges ────────────────────────────────────────────────────────────────
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown(f'<h2 class="section-title">🏅 Значки <span class="badge-count">{len(data["badges"])}/{len(BADGES)}</span></h2>', unsafe_allow_html=True)
    earned     = set(data["badges"])
    badge_html = '<div class="badge-grid">'
    for b in BADGES:
        unlocked = b["id"] in earned
        cls = "badge-item unlocked" if unlocked else "badge-item locked"
        badge_html += (f'<div class="{cls}" title="{b["desc"]}">'
                       f'<span class="badge-emoji">{b["emoji"]}</span>'
                       f'<span class="badge-name">{b["name"]}</span></div>')
    badge_html += '</div>'
    st.markdown(badge_html, unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Feedback card ─────────────────────────────────────────────────────────
    st.markdown(f"""
    <div class="feedback-card">
      <div class="feedback-title">💬 Есть идея или нашли баг?</div>
      <div class="feedback-sub">Мы читаем каждое сообщение и улучшаем приложение!</div>
      <a href="https://t.me/{TELEGRAM_USERNAME}" target="_blank" class="feedback-link">
        ✈️ Написать @{TELEGRAM_USERNAME}
      </a>
    </div>
    """, unsafe_allow_html=True)

# ── Auto-rerun ────────────────────────────────────────────────────────────────
if st.session_state.timer_running or st.session_state.break_running:
    time.sleep(1)
    st.rerun()
