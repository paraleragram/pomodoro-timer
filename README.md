# 🍅 Pomodoro Timer

## 🚀 Быстрый запуск

```bash
pip install -r requirements.txt
streamlit run app.py
```

Откроется браузер: `http://localhost:8501`

---

## 📱 Запуск в локальной сети (телефон)

```bash
streamlit run app.py --server.address 0.0.0.0
```

Зайди с телефона: `http://<IP вашего ПК>:8501`  
IP узнать: `ipconfig` (Windows) / `ifconfig` (Mac/Linux)

---

## 🚫 Блокировка сайтов — права администратора

Блокировка работает через изменение файла `hosts`.

**Windows** — запусти cmd/PowerShell от Администратора:
```cmd
streamlit run app.py
```

**Linux / macOS** — запусти с sudo:
```bash
sudo streamlit run app.py
```

---

## 📁 Структура

```
pomodoro_app/
├── app.py                # Основной файл
├── style.css             # Стили
├── requirements.txt      # Зависимости
├── pomodoro_data.json    # Данные (создаётся автоматически)
└── README.md
```

---

## ✨ Функции

| Функция | Описание |
|---|---|
| ⏱ Секундомер / ⏳ Таймер | 5–120 минут, кольцо прогресса |
| ☕ Перерыв | 5–120 минут |
| 🔔 Звук | Сигнал в браузере |
| 🚫 Блокировка приложений | Windows: Suspend-Process / Linux/Mac: pkill -STOP |
| 🌐 Блокировка сайтов | Запись в /etc/hosts (нужны права админа) |
| 📝 Заметки и задания | Чекбоксы, зачёркивание, прогресс-бар |
| 🏅 20 значков-наград | Таймер, серии, время суток, задания |
| 📊 Инфографика | Неделя, 4 метрики, прогресс значков |
