import json
import os
import socket
import time
import xml.etree.ElementTree as ET

import requests
import urllib3.util.connection as urllib3_cn
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Загружаем переменные из файла .env рядом со скриптом
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


# Принудительно используем только IPv4 для стабильной работы с Telegram API
def allowed_gai_family():
    return socket.AF_INET


urllib3_cn.allowed_gai_family = allowed_gai_family

# --- КОНФИГУРАЦИЯ ИЗ ОКРУЖЕНИЯ ---
TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN")
TG_CHAT_ID = os.getenv("TG_CHAT_ID")
RESUME_IDS = [r.strip() for r in os.getenv("RESUME_IDS", "").split(",") if r.strip()]

if not TG_BOT_TOKEN or not TG_CHAT_ID:
    raise RuntimeError("Не заданы TG_BOT_TOKEN или TG_CHAT_ID в файле .env")

# --- НАСТРОЙКИ ПОИСКА (не являются секретами) ---
SEARCH_QUERIES = [
    "(Linux OR Proxmox OR MikroTik) AND (администратор OR DevOps OR поддержка)",
    "(ESP32 OR KiCad OR ПЛИС OR FPGA) AND инженер",
    "(L2 OR L3) AND поддержка",
]

EXCLUDE_WORDS = ["менеджер по продажам", "стажер", "преподаватель", "курьер"]

STATE_FILE = os.path.join(BASE_DIR, "state.json")
COOKIES_FILE = os.path.join(BASE_DIR, "hh_cookies.json")

TG_API_BASE = "https://api." + "telegram.org/bot"
HH_SITE_BASE = "https://" + "hh.ru"
HH_RSS_URL = HH_SITE_BASE + "/search/vacancy/rss"

tg_session = requests.Session()
retries = Retry(
    total=3,
    backoff_factor=1.5,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["POST"],
)
tg_session.mount("https://", HTTPAdapter(max_retries=retries))


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"seen_ids": [], "last_bump": 0, "initialized": False}


def save_state(state):
    state["seen_ids"] = state["seen_ids"][-1000:]
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def send_telegram(text):
    url = f"{TG_API_BASE}{TG_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TG_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        resp = tg_session.post(url, json=payload, timeout=15)
        if resp.status_code != 200:
            print(f"Ошибка Telegram API: {resp.text}")
            return False
        return True
    except Exception as e:
        print(f"Ошибка отправки в TG: {e}")
        return False


def check_new_vacancies(state):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
    }
    is_first_run = not state.get("initialized", False)
    new_count = 0

    for query in SEARCH_QUERIES:
        params = {
          "text": query,
          "schedule": "remote",  # Фильтр графика: удаленная работа
          "work_format": (
              "REMOTE"
          ),  # Актуальный фильтр формата работы на hh.ru
          "order_by": "publication_time",
          "items_on_page": 20,
        }
        try:
            resp = requests.get(HH_RSS_URL, params=params, headers=headers, timeout=15)
            if resp.status_code != 200:
                print(f"Ошибка RSS hh.ru ({resp.status_code})")
                continue
            root = ET.fromstring(resp.content)
        except Exception as e:
            print(f"Ошибка запроса/парсинга RSS: {e}")
            continue

        for item in root.findall(".//item"):
            link = item.findtext("link", "")
            title = item.findtext("title", "Без названия")
            if not link:
                continue

            vac_id = link.split("/vacancy/")[-1].split("?")[0]
            if vac_id in state["seen_ids"]:
                continue

            if any(bad.lower() in title.lower() for bad in EXCLUDE_WORDS):
                state["seen_ids"].append(vac_id)
                continue

            if is_first_run:
                state["seen_ids"].append(vac_id)
                new_count += 1
                continue

            clean_url = f"{HH_SITE_BASE}/vacancy/{vac_id}"
            msg = f"🔥 <b>{title}</b>\n🔗 <a href='{clean_url}'>Открыть вакансию</a>"
            if send_telegram(msg):
                state["seen_ids"].append(vac_id)
                new_count += 1
                time.sleep(1.5)

    if is_first_run:
        state["initialized"] = True
        send_telegram(f"✅ Бот мониторинга hh.ru запущен! Запомнено текущих вакансий: {new_count}.")
        print(f"Первый запуск: запомнено {new_count} вакансий.")
    else:
        print(f"Проверка вакансий завершена. Новых: {new_count}")


def normalize_cookies(raw_cookies):
    valid_same_site = {"Strict", "Lax", "None"}
    cleaned = []
    for c in raw_cookies:
        cookie = {
            "name": c["name"],
            "value": c["value"],
            "domain": c["domain"],
            "path": c.get("path", "/"),
            "secure": bool(c.get("secure", False)),
            "httpOnly": bool(c.get("httpOnly", False)),
        }
        ss = str(c.get("sameSite", "")).capitalize()
        if ss in valid_same_site:
            cookie["sameSite"] = ss
        elif ss == "No_restriction":
            cookie["sameSite"] = "None"
        else:
            cookie["sameSite"] = "Lax"
        if c.get("expirationDate"):
            cookie["expires"] = int(c["expirationDate"])
        cleaned.append(cookie)
    return cleaned


def bump_resumes(state):
    if not RESUME_IDS:
        return

    now = time.time()
    if now - state.get("last_bump", 0) < 14700:
        print("Рано поднимать резюме (не прошло 4 часа).")
        return

    if not os.path.exists(COOKIES_FILE):
        print("Файл cookies не найден, пропускаем поднятие резюме.")
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            locale="ru-RU",
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        with open(COOKIES_FILE, "r", encoding="utf-8") as f:
            raw_cookies = json.load(f)
        context.add_cookies(normalize_cookies(raw_cookies))

        page = context.new_page()
        bumped = []

        for r_id in RESUME_IDS:
            try:
                page.goto(f"{HH_SITE_BASE}/resume/{r_id}", wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(3000)
                selector = (
                    "[data-qa*='update'], button:has-text('Поднять в поиске'), "
                    "button:has-text('Update'), a:has-text('Поднять в поиске'), a:has-text('Update')"
                )
                btn = page.locator(selector).first
                if btn.is_visible():
                    btn.click()
                    page.wait_for_timeout(2000)
                    bumped.append(r_id[:8])
                else:
                    print(f"Кнопка поднятия не видна для {r_id[:8]} (таймер или устарели куки).")
            except Exception as e:
                print(f"Ошибка поднятия {r_id}: {e}")

        with open(COOKIES_FILE, "w", encoding="utf-8") as f:
            json.dump(context.cookies(), f)

        browser.close()

    if bumped:
        state["last_bump"] = now
        send_telegram(f"⬆️ Резюме подняты в поиске: {', '.join(bumped)}")


if __name__ == "__main__":
    current_state = load_state()
    check_new_vacancies(current_state)
    bump_resumes(current_state)
    save_state(current_state)
