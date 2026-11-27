"""Настройки бота. Токены задавай через переменные окружения хостинга
(или впиши между кавычками, но тогда не публикуй этот файл нигде)."""
import os, re


def _env(name, default=""):
    """Читает переменную и убирает случайные пробелы, переносы строк и кавычки."""
    return os.getenv(name, default).strip().strip('"').strip("'").strip()


# Токен СООБЩЕСТВА (Управление → Работа с API → Ключи доступа). Нужен для сообщений.
TOKEN = _env("VK_TOKEN", "vk1.a.RtkYURBS7g8VLtTfzJK5J6TAEXxeD8vHAwjXvYaGfirylT5p5DZYNsze1u-CgVklHe6Ub02kX4TsCsHxvkwG4wmz04WlDUiDUPtastcHM2fFybVYV0gDXB5-RqCr1VC3Zo5iVqzq29j6epwGdD3slxoIks4ukf9Rp2ztSoM6ODMU1G6VbgZ_c1WqzSZXNre78HGPLYx6C8TOVed9aTDP9g")

GROUP_ID = int(os.getenv("VK_GROUP_ID", "243763847"))      # число без минуса
ADMIN_ID = int(os.getenv("VK_ADMIN_ID", "609908758"))      # твой VK ID
BANK = os.getenv("BANK_NUMBER", "333349")  # игровой банк

PRICE = 200_000      # цена публикации (игровые ₽)
PRICE_REAL = 25      # цена публикации (реальные ₽)
CARD = os.getenv("CARD", "2202208204178454")  # карта Сбер для реальных ₽
SERVER = "Grozny"
MAX_PHOTOS = 5
CATS = ["Дом", "Автомобиль", "Гараж", "Аксессуар", "Материалы", "Номерные знаки"]
BAD = ["хуй", "хуе", "пизд", "бляд", "блят", "ебан", "ебат", "сука", "гандон", "мудак", "пидор", "долбо"]  # дополняй
LINK = re.compile(r"(https?://|vk\.com|t\.me|\.ru\b|\.com\b)", re.I)

if not TOKEN:
    raise RuntimeError("Не задан VK_TOKEN (токен сообщества). Укажи его в переменных окружения.")
