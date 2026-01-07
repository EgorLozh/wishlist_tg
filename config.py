import os
from dotenv import load_dotenv

load_dotenv()

TG_TOKEN = os.getenv("TG_TOKEN")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")

if not TG_TOKEN:
    raise ValueError("TG_TOKEN не найден в переменных окружения. Проверьте файл .env")

if not ADMIN_USERNAME:
    raise ValueError("ADMIN_USERNAME не найден в переменных окружения. Проверьте файл .env")

# Убираем @ если пользователь указал его
ADMIN_USERNAME = ADMIN_USERNAME.lstrip("@")

DB_NAME = "wishlist.db"

