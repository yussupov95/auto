"""Настройки бота. Впиши значения тут или задай через переменные окружения."""
import os, re

# Ключ доступа сообщества (НОВЫЙ, старый был опубликован — отзови его!)
# Права ключа: управление стеной, фотографии, сообщения
TOKEN = os.getenv("VK_TOKEN", "vk1.a.tLDxaaQ8PcxuS_GafGPA97VKeFQzzaIgfC7A0hBrNMVOawgLL_nbCQuF_70Mss4hvWyM2cKzx7p2gtbac7olXn_M9O1k6a9Os1Akg4xHlpWPLC_ottDl1DOh9ar8I0llTaMCyVGcbWTj-5libXLT0662R4iTN6sAprJJdayFSapz2FtRwxCW3a-NhoqnGk9OIMG9n0LtlBNERTWYcwiF2A
")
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
