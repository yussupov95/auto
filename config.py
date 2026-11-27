"""Настройки бота. Впиши значения тут или задай через переменные окружения."""
import os, re

# Ключ доступа сообщества (НОВЫЙ, старый был опубликован — отзови его!)
# Права ключа: управление стеной, фотографии, сообщения
TOKEN = os.getenv("VK_TOKEN", "vk1.a.RtkYURBS7g8VLtTfzJK5J6TAEXxeD8vHAwjXvYaGfirylT5p5DZYNsze1u-CgVklHe6Ub02kX4TsCsHxvkwG4wmz04WlDUiDUPtastcHM2fFybVYV0gDXB5-RqCr1VC3Zo5iVqzq29j6epwGdD3slxoIks4ukf9Rp2ztSoM6ODMU1G6VbgZ_c1WqzSZXNre78HGPLYx6C8TOVed9aTDP9g")
GROUP_ID = int(os.getenv("VK_GROUP_ID", "243763847"))      # число без минуса
ADMIN_ID = int(os.getenv("VK_ADMIN_ID", "609908758"))      # твой VK ID
ALBUM_ID = int(os.getenv("VK_ALBUM_ID", "311310362"))      # альбом сообщества для фото объявлений
BANK = os.getenv("BANK_NUMBER", "14214")  # игровой банк

PRICE = 200_000      # цена публикации (игровые ₽)
PRICE_REAL = 25      # цена публикации (реальные ₽)
CARD = os.getenv("CARD", "2202208204178454")  # карта Сбер для реальных ₽ (впиши сюда или в переменную CARD)
SERVER = "Grozny"
MAX_PHOTOS = 5
CATS = ["Дом", "Автомобиль", "Гараж", "Аксессуар", "Материалы"]
BAD = ["хуй", "хуе", "пизд", "бляд", "блят", "ебан", "ебат", "сука", "гандон", "мудак", "пидор", "долбо"]  # дополняй
LINK = re.compile(r"(https?://|vk\.com|vk\.ru|t\.me|\.ru\b|\.com\b)", re.I)
