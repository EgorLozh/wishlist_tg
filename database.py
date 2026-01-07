import aiosqlite
from datetime import datetime
from config import DB_NAME, ADMIN_USERNAME


async def init_db():
    """Инициализация базы данных и создание таблиц"""
    async with aiosqlite.connect(DB_NAME) as db:
        # Таблица пользователей
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                is_admin BOOLEAN NOT NULL DEFAULT 0,
                username TEXT UNIQUE
            )
        """)
        
        # Таблица подарков
        await db.execute("""
            CREATE TABLE IF NOT EXISTS items (
                item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                created_by INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by) REFERENCES users(user_id)
            )
        """)
        
        # Таблица резервирований
        await db.execute("""
            CREATE TABLE IF NOT EXISTS reservations (
                reservation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                reserved_by INTEGER NOT NULL,
                reserved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE CASCADE,
                FOREIGN KEY (reserved_by) REFERENCES users(user_id),
                UNIQUE(item_id, reserved_by)
            )
        """)
        
        await db.commit()
        
        # Администратор будет создан автоматически при первом использовании бота
        # через функцию get_or_create_user


async def get_or_create_user(user_id: int, username: str = None):
    """Получение или создание пользователя"""
    if not username:
        # Если у пользователя нет username, используем user_id как fallback
        username = f"user_{user_id}"
    
    # Проверяем, является ли этот username админом
    is_admin_flag = (username == ADMIN_USERNAME)
    
    async with aiosqlite.connect(DB_NAME) as db:
        # Сначала проверяем по user_id (приоритет, так как user_id не меняется)
        async with db.execute(
            "SELECT username, is_admin FROM users WHERE user_id = ?",
            (user_id,)
        ) as cursor:
            user_by_id = await cursor.fetchone()
            
            if user_by_id:
                # Пользователь найден по user_id - обновляем username и is_admin
                old_username = user_by_id[0]
                if old_username != username:
                    # Освобождаем старый username (если он был уникальным)
                    # и обновляем на новый
                    await db.execute(
                        "UPDATE users SET username = ?, is_admin = ? WHERE user_id = ?",
                        (username, 1 if is_admin_flag else 0, user_id)
                    )
                    await db.commit()
                elif user_by_id[1] != (1 if is_admin_flag else 0):
                    # Username не изменился, но статус админа мог измениться
                    await db.execute(
                        "UPDATE users SET is_admin = ? WHERE user_id = ?",
                        (1 if is_admin_flag else 0, user_id)
                    )
                    await db.commit()
                return is_admin_flag
            else:
                # Пользователь не найден по user_id - проверяем по username
                async with db.execute(
                    "SELECT user_id FROM users WHERE username = ?",
                    (username,)
                ) as cursor:
                    user_by_username = await cursor.fetchone()
                    
                    if user_by_username:
                        # Username уже занят другим пользователем
                        # Обновляем user_id для этого username (username перешел к новому пользователю)
                        await db.execute(
                            "UPDATE users SET user_id = ?, is_admin = ? WHERE username = ?",
                            (user_id, 1 if is_admin_flag else 0, username)
                        )
                        await db.commit()
                        return is_admin_flag
                    else:
                        # Пользователь не найден - создаем нового
                        await db.execute(
                            "INSERT INTO users (user_id, is_admin, username) VALUES (?, ?, ?)",
                            (user_id, 1 if is_admin_flag else 0, username)
                        )
                        await db.commit()
                        return is_admin_flag


async def is_admin(username: str) -> bool:
    """Проверка, является ли пользователь администратором по username"""
    if not username:
        return False
    return username == ADMIN_USERNAME


async def add_item(name: str, description: str, created_by: int) -> int:
    """Добавление подарка в вишлист"""
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "INSERT INTO items (name, description, created_by) VALUES (?, ?, ?)",
            (name, description if description else None, created_by)
        )
        await db.commit()
        return cursor.lastrowid


async def get_all_items(limit: int = 10, offset: int = 0):
    """Получение всех подарков с пагинацией (для админа)"""
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM items ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset)
        ) as cursor:
            return await cursor.fetchall()


async def count_all_items() -> int:
    """Подсчет общего количества подарков"""
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT COUNT(*) FROM items") as cursor:
            result = await cursor.fetchone()
            return result[0] if result else 0


async def get_available_items(limit: int = 10, offset: int = 0):
    """Получение незарезервированных подарков с пагинацией"""
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT i.* FROM items i
            LEFT JOIN reservations r ON i.item_id = r.item_id
            WHERE r.item_id IS NULL
            ORDER BY i.created_at DESC
            LIMIT ? OFFSET ?
        """, (limit, offset)) as cursor:
            return await cursor.fetchall()


async def count_available_items() -> int:
    """Подсчет количества доступных (незарезервированных) подарков"""
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("""
            SELECT COUNT(*) FROM items i
            LEFT JOIN reservations r ON i.item_id = r.item_id
            WHERE r.item_id IS NULL
        """) as cursor:
            result = await cursor.fetchone()
            return result[0] if result else 0


async def search_items(query: str, limit: int = 10, offset: int = 0):
    """Поиск подарков по названию с пагинацией"""
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        search_pattern = f"%{query}%"
        async with db.execute("""
            SELECT i.* FROM items i
            LEFT JOIN reservations r ON i.item_id = r.item_id
            WHERE r.item_id IS NULL AND i.name LIKE ?
            ORDER BY i.created_at DESC
            LIMIT ? OFFSET ?
        """, (search_pattern, limit, offset)) as cursor:
            return await cursor.fetchall()


async def count_search_items(query: str) -> int:
    """Подсчет результатов поиска"""
    async with aiosqlite.connect(DB_NAME) as db:
        search_pattern = f"%{query}%"
        async with db.execute("""
            SELECT COUNT(*) FROM items i
            LEFT JOIN reservations r ON i.item_id = r.item_id
            WHERE r.item_id IS NULL AND i.name LIKE ?
        """, (search_pattern,)) as cursor:
            result = await cursor.fetchone()
            return result[0] if result else 0


async def delete_item(item_id: int):
    """Удаление подарка из вишлиста"""
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM items WHERE item_id = ?", (item_id,))
        await db.commit()


async def reserve_item(item_id: int, user_id: int) -> bool:
    """Резервирование подарка"""
    async with aiosqlite.connect(DB_NAME) as db:
        try:
            await db.execute(
                "INSERT INTO reservations (item_id, reserved_by) VALUES (?, ?)",
                (item_id, user_id)
            )
            await db.commit()
            return True
        except aiosqlite.IntegrityError:
            # Подарок уже зарезервирован этим пользователем
            return False


async def cancel_reservation(item_id: int, user_id: int):
    """Отмена резервирования подарка"""
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "DELETE FROM reservations WHERE item_id = ? AND reserved_by = ?",
            (item_id, user_id)
        )
        await db.commit()


async def get_user_reservations(user_id: int, limit: int = 10, offset: int = 0):
    """Получение резервирований пользователя с пагинацией"""
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT i.*, r.reserved_at 
            FROM reservations r
            JOIN items i ON r.item_id = i.item_id
            WHERE r.reserved_by = ?
            ORDER BY r.reserved_at DESC
            LIMIT ? OFFSET ?
        """, (user_id, limit, offset)) as cursor:
            return await cursor.fetchall()


async def count_user_reservations(user_id: int) -> int:
    """Подсчет резервирований пользователя"""
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM reservations WHERE reserved_by = ?",
            (user_id,)
        ) as cursor:
            result = await cursor.fetchone()
            return result[0] if result else 0


async def is_item_reserved(item_id: int) -> bool:
    """Проверка, зарезервирован ли подарок"""
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM reservations WHERE item_id = ?",
            (item_id,)
        ) as cursor:
            result = await cursor.fetchone()
            return result[0] > 0 if result else False

