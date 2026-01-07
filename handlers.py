from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery
from aiogram.utils.formatting import Bold, Text
import database as db
import keyboards as kb

router = Router()


class AddItemStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_description = State()


class SearchStates(StatesGroup):
    waiting_for_query = State()


def format_item(item, show_reserved: bool = False) -> str:
    """Форматирование информации о подарке"""
    text = f"🎁 {Bold(item['name']).as_html()}\n"
    # sqlite3.Row не имеет метода .get(), используем try/except или проверку значения
    try:
        description = item['description']
        if description:
            text += f"📝 {description}\n"
    except (KeyError, TypeError):
        pass
    if show_reserved:
        text += f"📅 Добавлен: {item['created_at']}"
    return text


@router.message(Command("start"))
async def cmd_start(message: Message):
    """Обработка команды /start"""
    user_id = message.from_user.id
    username = message.from_user.username
    
    is_admin = await db.get_or_create_user(user_id, username)
    
    if is_admin:
        text = Text(
            Bold("👋 Добро пожаловать, администратор!\n\n"),
            "Доступные команды:\n",
            "/add_item - добавить подарок в вишлист\n",
            "/view_all - просмотреть весь вишлист\n",
            "/delete_item - удалить подарок\n",
            "\n",
            "Вы не видите, какие подарки зарезервированы, чтобы сохранить сюрприз! 🎁"
        )
    else:
        text = Text(
            Bold("👋 Добро пожаловать!\n\n"),
            "Доступные команды:\n",
            "/view_available - просмотреть доступные подарки\n",
            "/search - найти подарок по названию\n",
            "/my_reservations - мои резервирования"
        )
    
    await message.answer(text.as_html(), parse_mode="HTML")


@router.message(Command("add_item"), StateFilter(None))
async def cmd_add_item(message: Message, state: FSMContext):
    """Обработка команды /add_item (только для админа)"""
    username = message.from_user.username
    
    if not await db.is_admin(username):
        await message.answer("❌ У вас нет прав администратора.")
        return
    
    await message.answer(
        "📝 Введите название подарка:",
        reply_markup=None
    )
    await state.set_state(AddItemStates.waiting_for_name)


@router.message(StateFilter(AddItemStates.waiting_for_name))
async def process_item_name(message: Message, state: FSMContext):
    """Обработка названия подарка"""
    name = message.text.strip()
    
    if not name or len(name) > 200:
        await message.answer(
            "❌ Название не может быть пустым или длиннее 200 символов. Попробуйте снова:"
        )
        return
    
    await state.update_data(name=name)
    await message.answer(
        "📝 Введите описание подарка (или отправьте /skip, чтобы пропустить):"
    )
    await state.set_state(AddItemStates.waiting_for_description)


@router.message(Command("skip"), StateFilter(AddItemStates.waiting_for_description))
async def skip_description(message: Message, state: FSMContext):
    """Пропуск описания"""
    data = await state.get_data()
    name = data["name"]
    user_id = message.from_user.id
    
    item_id = await db.add_item(name, None, user_id)
    await message.answer(f"✅ Подарок '{name}' успешно добавлен в вишлист!")
    await state.clear()


@router.message(StateFilter(AddItemStates.waiting_for_description))
async def process_item_description(message: Message, state: FSMContext):
    """Обработка описания подарка"""
    description = message.text.strip()
    data = await state.get_data()
    name = data["name"]
    user_id = message.from_user.id
    
    if len(description) > 1000:
        await message.answer(
            "❌ Описание не может быть длиннее 1000 символов. Попробуйте снова:"
        )
        return
    
    item_id = await db.add_item(name, description, user_id)
    await message.answer(f"✅ Подарок '{name}' успешно добавлен в вишлист!")
    await state.clear()


@router.message(Command("view_all"), StateFilter(None))
async def cmd_view_all(message: Message):
    """Обработка команды /view_all (только для админа)"""
    username = message.from_user.username
    
    if not await db.is_admin(username):
        await message.answer("❌ У вас нет прав администратора.")
        return
    
    total_items = await db.count_all_items()
    
    if total_items == 0:
        await message.answer("📋 Вишлист пуст. Используйте /add_item для добавления подарков.")
        return
    
    items = await db.get_all_items(limit=kb.ITEMS_PER_PAGE, offset=0)
    total_pages = (total_items + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
    
    text = f"📋 Весь вишлист (всего {total_items} подарков):\n\n"
    for item in items:
        text += format_item(item, show_reserved=True) + "\n\n"
    
    keyboard = kb.get_admin_items_keyboard(items, page=1, total_pages=total_pages)
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")


@router.message(Command("view_available"), StateFilter(None))
async def cmd_view_available(message: Message):
    """Обработка команды /view_available"""
    user_id = message.from_user.id
    await db.get_or_create_user(user_id, message.from_user.username)
    
    total_items = await db.count_available_items()
    
    if total_items == 0:
        await message.answer("📋 Нет доступных подарков. Все подарки уже зарезервированы.")
        return
    
    items = await db.get_available_items(limit=kb.ITEMS_PER_PAGE, offset=0)
    total_pages = (total_items + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
    
    text = f"📋 Доступные подарки (всего {total_items}):\n\n"
    for item in items:
        text += format_item(item) + "\n\n"
    
    keyboard = kb.get_items_keyboard(items, page=1, total_pages=total_pages, action="reserve")
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")


@router.message(Command("search"), StateFilter(None))
async def cmd_search(message: Message, state: FSMContext):
    """Обработка команды /search"""
    user_id = message.from_user.id
    await db.get_or_create_user(user_id, message.from_user.username)
    
    await message.answer("🔍 Введите название подарка для поиска:")
    await state.set_state(SearchStates.waiting_for_query)


@router.message(StateFilter(SearchStates.waiting_for_query))
async def process_search_query(message: Message, state: FSMContext):
    """Обработка поискового запроса"""
    query = message.text.strip()
    
    if not query or len(query) < 2:
        await message.answer("❌ Поисковый запрос должен содержать минимум 2 символа. Попробуйте снова:")
        return
    
    total_items = await db.count_search_items(query)
    
    if total_items == 0:
        await message.answer(f"❌ По запросу '{query}' ничего не найдено.")
        await state.clear()
        return
    
    items = await db.search_items(query, limit=kb.ITEMS_PER_PAGE, offset=0)
    total_pages = (total_items + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
    
    text = f"🔍 Результаты поиска по запросу '{query}' (найдено {total_items}):\n\n"
    for item in items:
        text += format_item(item) + "\n\n"
    
    keyboard = kb.get_items_keyboard(items, page=1, total_pages=total_pages, action="reserve")
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")
    await state.clear()


@router.message(Command("my_reservations"), StateFilter(None))
async def cmd_my_reservations(message: Message):
    """Обработка команды /my_reservations"""
    user_id = message.from_user.id
    await db.get_or_create_user(user_id, message.from_user.username)
    
    total_reservations = await db.count_user_reservations(user_id)
    
    if total_reservations == 0:
        await message.answer("📋 У вас нет зарезервированных подарков.")
        return
    
    reservations = await db.get_user_reservations(user_id, limit=kb.ITEMS_PER_PAGE, offset=0)
    total_pages = (total_reservations + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
    
    text = f"📋 Ваши резервирования (всего {total_reservations}):\n\n"
    for reservation in reservations:
        text += format_item(reservation) + "\n\n"
    text += "Нажмите на подарок, чтобы отменить резервирование."
    
    keyboard = kb.get_reservations_keyboard(reservations, page=1, total_pages=total_pages)
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")


@router.message(Command("delete_item"), StateFilter(None))
async def cmd_delete_item(message: Message):
    """Обработка команды /delete_item (только для админа)"""
    username = message.from_user.username
    
    if not await db.is_admin(username):
        await message.answer("❌ У вас нет прав администратора.")
        return
    
    total_items = await db.count_all_items()
    
    if total_items == 0:
        await message.answer("📋 Вишлист пуст.")
        return
    
    items = await db.get_all_items(limit=kb.ITEMS_PER_PAGE, offset=0)
    total_pages = (total_items + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
    
    text = "🗑️ Выберите подарок для удаления:\n\n"
    for item in items:
        text += format_item(item) + "\n\n"
    
    keyboard = kb.get_admin_items_keyboard(items, page=1, total_pages=total_pages)
    await message.answer(text, reply_markup=keyboard, parse_mode="HTML")


# Callback обработчики

@router.callback_query(F.data.startswith("page_"))
async def pagination_callback(callback: CallbackQuery):
    """Обработка пагинации"""
    data = callback.data
    parts = data.split(":")
    
    if len(parts) != 2:
        await callback.answer("Ошибка навигации")
        return
    
    action = parts[0]  # page_reserve, page_admin, page_reservations
    page = int(parts[1])
    
    user_id = callback.from_user.id
    offset = (page - 1) * kb.ITEMS_PER_PAGE
    
    if action == "page_reserve":
        total_items = await db.count_available_items()
        items = await db.get_available_items(limit=kb.ITEMS_PER_PAGE, offset=offset)
        total_pages = (total_items + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
        
        text = f"📋 Доступные подарки (всего {total_items}):\n\n"
        for item in items:
            text += format_item(item) + "\n\n"
        
        keyboard = kb.get_items_keyboard(items, page=page, total_pages=total_pages, action="reserve")
        
    elif action == "page_admin":
        username = callback.from_user.username
        if not await db.is_admin(username):
            await callback.answer("❌ У вас нет прав администратора.")
            return
        
        total_items = await db.count_all_items()
        items = await db.get_all_items(limit=kb.ITEMS_PER_PAGE, offset=offset)
        total_pages = (total_items + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
        
        text = f"📋 Весь вишлист (всего {total_items} подарков):\n\n"
        for item in items:
            text += format_item(item, show_reserved=True) + "\n\n"
        
        keyboard = kb.get_admin_items_keyboard(items, page=page, total_pages=total_pages)
        
    elif action == "page_reservations":
        total_reservations = await db.count_user_reservations(user_id)
        reservations = await db.get_user_reservations(user_id, limit=kb.ITEMS_PER_PAGE, offset=offset)
        total_pages = (total_reservations + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
        
        text = f"📋 Ваши резервирования (всего {total_reservations}):\n\n"
        for reservation in reservations:
            text += format_item(reservation) + "\n\n"
        text += "Нажмите на подарок, чтобы отменить резервирование."
        
        keyboard = kb.get_reservations_keyboard(reservations, page=page, total_pages=total_pages)
    else:
        await callback.answer("Неизвестное действие")
        return
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("reserve_item:"))
async def reserve_item_callback(callback: CallbackQuery):
    """Обработка резервирования подарка"""
    item_id = int(callback.data.split(":")[1])
    user_id = callback.from_user.id
    
    # Проверяем, не зарезервирован ли уже подарок
    if await db.is_item_reserved(item_id):
        await callback.answer("❌ Этот подарок уже зарезервирован!", show_alert=True)
        return
    
    success = await db.reserve_item(item_id, user_id)
    
    if success:
        await callback.answer("✅ Подарок успешно зарезервирован!", show_alert=True)
        # Обновляем список доступных подарков
        total_items = await db.count_available_items()
        
        if total_items == 0:
            await callback.message.edit_text(
                "📋 Нет доступных подарков. Все подарки уже зарезервированы."
            )
            return
        
        items = await db.get_available_items(limit=kb.ITEMS_PER_PAGE, offset=0)
        total_pages = (total_items + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
        
        text = f"📋 Доступные подарки (всего {total_items}):\n\n"
        for item in items:
            text += format_item(item) + "\n\n"
        
        keyboard = kb.get_items_keyboard(items, page=1, total_pages=total_pages, action="reserve")
        await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")
    else:
        await callback.answer("❌ Ошибка при резервировании", show_alert=True)


@router.callback_query(F.data.startswith("cancel_reservation:"))
async def cancel_reservation_callback(callback: CallbackQuery):
    """Обработка отмены резервирования"""
    item_id = int(callback.data.split(":")[1])
    user_id = callback.from_user.id
    
    await db.cancel_reservation(item_id, user_id)
    await callback.answer("✅ Резервирование отменено!", show_alert=True)
    
    # Обновляем список резервирований
    total_reservations = await db.count_user_reservations(user_id)
    
    if total_reservations == 0:
        await callback.message.edit_text("📋 У вас нет зарезервированных подарков.")
        return
    
    reservations = await db.get_user_reservations(user_id, limit=kb.ITEMS_PER_PAGE, offset=0)
    total_pages = (total_reservations + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
    
    text = f"📋 Ваши резервирования (всего {total_reservations}):\n\n"
    for reservation in reservations:
        text += format_item(reservation) + "\n\n"
    text += "Нажмите на подарок, чтобы отменить резервирование."
    
    keyboard = kb.get_reservations_keyboard(reservations, page=1, total_pages=total_pages)
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")


@router.callback_query(F.data.startswith("delete_item:"))
async def delete_item_callback(callback: CallbackQuery):
    """Обработка удаления подарка (для админа)"""
    item_id = int(callback.data.split(":")[1])
    username = callback.from_user.username
    
    if not await db.is_admin(username):
        await callback.answer("❌ У вас нет прав администратора.", show_alert=True)
        return
    
    await db.delete_item(item_id)
    await callback.answer("✅ Подарок удален!", show_alert=True)
    
    # Обновляем список подарков
    total_items = await db.count_all_items()
    
    if total_items == 0:
        await callback.message.edit_text("📋 Вишлист пуст. Используйте /add_item для добавления подарков.")
        return
    
    items = await db.get_all_items(limit=kb.ITEMS_PER_PAGE, offset=0)
    total_pages = (total_items + kb.ITEMS_PER_PAGE - 1) // kb.ITEMS_PER_PAGE
    
    text = f"📋 Весь вишлист (всего {total_items} подарков):\n\n"
    for item in items:
        text += format_item(item, show_reserved=True) + "\n\n"
    
    keyboard = kb.get_admin_items_keyboard(items, page=1, total_pages=total_pages)
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode="HTML")


@router.callback_query(F.data == "ignore")
async def ignore_callback(callback: CallbackQuery):
    """Игнорирование callback (для кнопки с номером страницы)"""
    await callback.answer()


@router.callback_query(F.data == "cancel_action")
async def cancel_action_callback(callback: CallbackQuery):
    """Отмена действия"""
    await callback.answer("Действие отменено")

