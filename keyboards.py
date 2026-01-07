from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

ITEMS_PER_PAGE = 10


def get_pagination_buttons(page: int, total_pages: int, callback_prefix: str) -> list[list[InlineKeyboardButton]]:
    """Создание кнопок навигации для пагинации"""
    buttons = []
    
    if total_pages <= 1:
        return buttons
    
    nav_buttons = []
    
    if page > 1:
        nav_buttons.append(
            InlineKeyboardButton(
                text="◀️ Назад",
                callback_data=f"{callback_prefix}:{page - 1}"
            )
        )
    
    nav_buttons.append(
        InlineKeyboardButton(
            text=f"Страница {page} из {total_pages}",
            callback_data="ignore"
        )
    )
    
    if page < total_pages:
        nav_buttons.append(
            InlineKeyboardButton(
                text="Вперед ▶️",
                callback_data=f"{callback_prefix}:{page + 1}"
            )
        )
    
    if nav_buttons:
        buttons.append(nav_buttons)
    
    return buttons


def get_items_keyboard(items, page: int = 1, total_pages: int = 1, action: str = "reserve") -> InlineKeyboardMarkup:
    """Создание клавиатуры со списком подарков с пагинацией"""
    builder = InlineKeyboardBuilder()
    
    for item in items:
        item_name = item["name"][:50]  # Ограничиваем длину названия
        if len(item["name"]) > 50:
            item_name += "..."
        
        callback_data = f"{action}_item:{item['item_id']}"
        builder.add(
            InlineKeyboardButton(
                text=f"🎁 {item_name}",
                callback_data=callback_data
            )
        )
    
    builder.adjust(1)  # По одной кнопке в ряд
    
    # Добавляем кнопки пагинации
    pagination_buttons = get_pagination_buttons(page, total_pages, f"page_{action}")
    for row in pagination_buttons:
        builder.row(*row)
    
    return builder.as_markup()


def get_reservations_keyboard(reservations, page: int = 1, total_pages: int = 1) -> InlineKeyboardMarkup:
    """Создание клавиатуры с резервированиями пользователя с пагинацией"""
    builder = InlineKeyboardBuilder()
    
    for reservation in reservations:
        item_name = reservation["name"][:45]  # Ограничиваем длину названия
        if len(reservation["name"]) > 45:
            item_name += "..."
        
        builder.add(
            InlineKeyboardButton(
                text=f"🎁 {item_name} ❌",
                callback_data=f"cancel_reservation:{reservation['item_id']}"
            )
        )
    
    builder.adjust(1)  # По одной кнопке в ряд
    
    # Добавляем кнопки пагинации
    pagination_buttons = get_pagination_buttons(page, total_pages, "page_reservations")
    for row in pagination_buttons:
        builder.row(*row)
    
    return builder.as_markup()


def get_admin_items_keyboard(items, page: int = 1, total_pages: int = 1) -> InlineKeyboardMarkup:
    """Создание клавиатуры для админа с возможностью удаления и пагинацией"""
    builder = InlineKeyboardBuilder()
    
    for item in items:
        item_name = item["name"][:40]  # Ограничиваем длину названия
        if len(item["name"]) > 40:
            item_name += "..."
        
        builder.add(
            InlineKeyboardButton(
                text=f"🗑️ {item_name}",
                callback_data=f"delete_item:{item['item_id']}"
            )
        )
    
    builder.adjust(1)  # По одной кнопке в ряд
    
    # Добавляем кнопки пагинации
    pagination_buttons = get_pagination_buttons(page, total_pages, "page_admin")
    for row in pagination_buttons:
        builder.row(*row)
    
    return builder.as_markup()


def get_confirm_keyboard(item_id: int, action: str = "reserve") -> InlineKeyboardMarkup:
    """Клавиатура подтверждения действия"""
    builder = InlineKeyboardBuilder()
    
    if action == "reserve":
        builder.add(
            InlineKeyboardButton(
                text="✅ Забронировать",
                callback_data=f"confirm_reserve:{item_id}"
            )
        )
        builder.add(
            InlineKeyboardButton(
                text="❌ Отмена",
                callback_data="cancel_action"
            )
        )
    elif action == "delete":
        builder.add(
            InlineKeyboardButton(
                text="✅ Удалить",
                callback_data=f"confirm_delete:{item_id}"
            )
        )
        builder.add(
            InlineKeyboardButton(
                text="❌ Отмена",
                callback_data="cancel_action"
            )
        )
    
    builder.adjust(2)
    return builder.as_markup()

