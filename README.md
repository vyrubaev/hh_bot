# hh_bot

[English](#english) | [Русский](#русский)

---

## English

Automated job vacancy monitor and resume bumper for hh.ru. Designed to run unattended on a Linux server via cron.

### Features

*   **Vacancy Tracking:** Polls hh.ru RSS feeds using custom boolean search queries and filters out irrelevant listings via stop-words.
*   **Telegram Alerts:** Delivers new job matches via Telegram Bot API using a persistent HTTP session with automatic retries and forced IPv4 routing.
*   **State Persistence:** Tracks processed vacancy IDs and bump timestamps in `state.json` to prevent duplicate alerts.
*   **Automated Resume Bumping:** Refreshes resume visibility every 4 hours using headless Chromium (Playwright) with session cookies.

### Project Structure

*   `hh_monitor.py` — main monitoring and resume bumping script.
*   `requirements.txt` — Python dependencies list.
*   `.env.example` — environment variables configuration template.

### Setup

1. Clone the repository and create a virtual environment:
   ```bash
   git clone git@github.com:vyrubaev/hh_bot.git
   cd hh_bot
   python3 -m venv venv
   ./venv/bin/pip install -r requirements.txt
   ./venv/bin/playwright install chromium
   sudo ./venv/bin/playwright install-deps chromium
   ```

2. Configure environment variables:
   ```bash
   cp .env.example .env
   chmod 600 .env
   ```
   Fill in `TG_BOT_TOKEN`, `TG_CHAT_ID`, and comma-separated `RESUME_IDS`.

3. Export your authenticated hh.ru session cookies as a JSON array into `hh_cookies.json` (`chmod 600 hh_cookies.json`).

4. Run the script manually to initialize `state.json`:
   ```bash
   ./venv/bin/python hh_monitor.py
   ```

### Scheduling (cron)

Add a cron job (`crontab -e`) to poll for new vacancies every 30 minutes and bump resumes automatically every 4 hours:

```cron
*/30 * * * * /path/to/hh_bot/venv/bin/python /path/to/hh_bot/hh_monitor.py >> /path/to/hh_bot/bot.log 2>&1
```

---

## Русский

Автоматический мониторинг свежих вакансий на hh.ru через RSS и периодическое поднятие резюме в поиске. Скрипт рассчитан на автономную фоновую работу на Linux-сервере по расписанию (cron).

### Возможности

*   **Мониторинг вакансий:** опрос RSS-ленты hh.ru по заданным поисковым запросам с фильтрацией нерелевантных заголовков по стоп-словам.
*   **Уведомления в Telegram:** отправка карточек новых вакансий в личный чат через Telegram Bot API с использованием постоянной HTTP-сессии, принудительной маршрутизацией по IPv4 и автоматическими повторами при сетевых сбоях.
*   **Дедупликация:** сохранение идентификаторов уже просмотренных вакансий в локальный файл `state.json` для исключения повторных уведомлений.
*   **Автоподнятие резюме:** обновление даты публикации резюме раз в 4 часа через headless-браузер Chromium (Playwright) с использованием экспортированных cookies.

### Структура проекта

*   `hh_monitor.py` — основной скрипт мониторинга и обновления резюме.
*   `requirements.txt` — список зависимостей Python.
*   `.env.example` — шаблон файла конфигурации с переменными окружения.

### Установка и запуск

1. Клонируйте репозиторий и перейдите в директорию проекта:
   ```bash
   git clone git@github.com:vyrubaev/hh_bot.git
   cd hh_bot
   ```

2. Создайте виртуальное окружение и установите зависимости:
   ```bash
   python3 -m venv venv
   ./venv/bin/pip install -r requirements.txt
   ./venv/bin/playwright install chromium
   sudo ./venv/bin/playwright install-deps chromium
   ```

3. Настройте переменные окружения:
   ```bash
   cp .env.example .env
   chmod 600 .env
   ```
   Заполните в файле `.env` токен Telegram-бота (`TG_BOT_TOKEN`), ваш `TG_CHAT_ID` и список идентификаторов резюме (`RESUME_IDS`) через запятую.

4. Для работы функции поднятия резюме экспортируйте cookies авторизованной сессии hh.ru в формате JSON в файл `hh_cookies.json` в корне проекта (`chmod 600 hh_cookies.json`).

5. Выполните тестовый запуск:
   ```bash
   ./venv/bin/python hh_monitor.py
   ```

### Автоматизация (cron)

Для регулярной проверки вакансий каждые 30 минут и поднятия резюме раз в 4 часа добавьте задачу в `crontab -e`:

```cron
*/30 * * * * /path/to/hh_bot/venv/bin/python /path/to/hh_bot/hh_monitor.py >> /path/to/hh_bot/bot.log 2>&1
```
