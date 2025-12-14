import logging
import asyncio
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
import os
import traceback

import db

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

API_TOKEN = os.getenv('API_TOKEN', '8508248737:AAHBhVZvbpCBDBqRPQZr8zC3od9_bNUmPg0')

# Initialize bot and dispatcher
bot = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# States
class RegistrationState(StatesGroup):
    waiting_for_name = State()
    waiting_for_photo = State()

class AddUserState(StatesGroup):
    waiting_for_name = State()
    waiting_for_photo = State()

class StoryState(StatesGroup):
    waiting_for_story = State()

# --- Error Handler ---
@dp.errors()
async def error_handler(event, exception):
    """
    Global error handler to prevent bot crashes.
    """
    logger.error(f"Error occurred: {exception}")
    logger.error(traceback.format_exc())
    
    try:
        if hasattr(event, 'update') and event.update.message:
            await event.update.message.answer(
                "⚠️ Произошла ошибка. Попробуйте снова или используйте /start"
            )
        elif hasattr(event, 'update') and event.update.callback_query:
            await event.update.callback_query.answer(
                "⚠️ Произошла ошибка. Попробуйте снова.",
                show_alert=True
            )
    except Exception as e:
        logger.error(f"Error in error handler: {e}")
    
    return True

# --- Handlers ---

@dp.message(Command("start"))
async def send_welcome(message: types.Message):
    """
    Shows the list of all registered players.
    """
    try:
        users = db.get_all_users()
        
        if not users:
            await message.answer(
                "👋 Добро пожаловать в Школаманию!\n\n"
                "В списке пока нет игроков. Зарегистрируйся первым!\n\n"
                "📝 Команды:\n"
                "/register - Зарегистрироваться\n"
                "/add - Добавить одноклассника\n"
                "/help - Помощь"
            )
            return

        builder = InlineKeyboardBuilder()
        for user in users:
            human_id, name = user
            builder.button(text=name, callback_data=f"user_{human_id}")
        builder.adjust(2)
        
        current_user = db.get_user(message.from_user.id)
        if current_user:
            await message.answer(
                f"👋 Привет, {current_user[1]}!\n\n"
                "📋 Список всех одноклассников:",
                reply_markup=builder.as_markup()
            )
        else:
            await message.answer(
                "👋 Добро пожаловать!\n\n"
                "📋 Список всех одноклассников:",
                reply_markup=builder.as_markup()
            )
            await message.answer(
                "💡 Чтобы писать истории, зарегистрируйся: /register"
            )
    except Exception as e:
        logger.error(f"Error in send_welcome: {e}")
        await message.answer("⚠️ Ошибка при загрузке списка. Попробуйте /start снова.")

@dp.message(Command("history"))
async def show_history(message: types.Message):
    """
    Shows only users who have stories.
    """
    try:
        users_with_stories = db.get_users_with_stories()
        
        if not users_with_stories:
            await message.answer(
                "📭 Пока нет историй!\n\n"
                "Будь первым, кто напишет историю про одноклассника.\n\n"
                "Используй /start чтобы увидеть список."
            )
            return

        builder = InlineKeyboardBuilder()
        for user in users_with_stories:
            human_id, name = user
            builder.button(text=f"📖 {name}", callback_data=f"user_{human_id}")
        builder.adjust(2)
        
        await message.answer(
            "📚 Одноклассники с историями:",
            reply_markup=builder.as_markup()
        )
    except Exception as e:
        logger.error(f"Error in show_history: {e}")
        await message.answer("⚠️ Ошибка при загрузке историй. Попробуйте снова.")

@dp.message(Command("me"))
async def show_my_profile(message: types.Message):
    """
    Shows current user's profile.
    """
    try:
        user = db.get_user(message.from_user.id)
        
        if not user:
            await message.answer(
                "❌ Ты не зарегистрирован!\n\n"
                "Используй команду /register для регистрации."
            )
            return
        
        _, name, photo_id = user
        
        # Get story about this user
        story = db.get_story(message.from_user.id)
        
        caption = f"👤 Твой профиль\n\n"
        caption += f"Имя: {name}\n"
        caption += f"ID: {message.from_user.id}"
        
        if story:
            content, _ = story
            caption += f"\n\n📖 История о тебе:\n\n{content}"
        else:
            caption += "\n\n📭 О тебе пока нет историй"
        
        await bot.send_photo(
            message.from_user.id,
            photo_id,
            caption=caption
        )
    except Exception as e:
        logger.error(f"Error in show_my_profile: {e}")
        await message.answer("⚠️ Ошибка при загрузке профиля.")

@dp.message(Command("register"))
async def start_registration(message: types.Message, state: FSMContext):
    """
    Starts the registration process.
    """
    try:
        user = db.get_user(message.from_user.id)
        if user:
            await message.answer(
                f"Ты уже зарегистрирован как {user[1]}!\n\n"
                "Хочешь изменить данные? Просто продолжи регистрацию заново."
            )
        
        await state.set_state(RegistrationState.waiting_for_name)
        await message.answer(
            "📝 Регистрация\n\n"
            "Как тебя зовут? Напиши свое имя:"
        )
    except Exception as e:
        logger.error(f"Error in start_registration: {e}")
        await message.answer("⚠️ Ошибка при начале регистрации.")

@dp.message(RegistrationState.waiting_for_name)
async def process_registration_name(message: types.Message, state: FSMContext):
    """
    Saves the name and asks for photo.
    """
    try:
        name = message.text.strip()
        
        if len(name) < 2 or len(name) > 50:
            await message.reply("Имя должно быть от 2 до 50 символов. Попробуй еще раз:")
            return
        
        await state.update_data(name=name)
        await state.set_state(RegistrationState.waiting_for_photo)
        
        await message.answer(
            f"Отлично, {name}! 📸\n\n"
            "Теперь отправь свое фото (селфи или любое фото лица):"
        )
    except Exception as e:
        logger.error(f"Error in process_registration_name: {e}")
        await message.answer("⚠️ Ошибка. Попробуй снова.")

@dp.message(RegistrationState.waiting_for_photo, F.photo)
async def process_registration_photo(message: types.Message, state: FSMContext):
    """
    Saves the photo and completes registration.
    """
    try:
        data = await state.get_data()
        name = data['name']
        photo_id = message.photo[-1].file_id
        user_id = message.from_user.id
        
        db.add_user(user_id, name, photo_id)
        await state.clear()
        
        await message.reply(
            f"✅ Отлично, {name}! Ты успешно зарегистрирован!\n\n"
            "Теперь ты можешь писать истории про своих одноклассников.\n\n"
            "Нажми /start чтобы увидеть список класса."
        )
    except Exception as e:
        logger.error(f"Error in process_registration_photo: {e}")
        await message.answer("⚠️ Ошибка при сохранении данных. Попробуй /register снова.")
        await state.clear()

@dp.message(RegistrationState.waiting_for_photo)
async def process_registration_photo_invalid(message: types.Message):
    """
    Handles invalid input when photo is expected.
    """
    await message.reply(
        "📸 Пожалуйста, отправь фото (не текст или другой файл).\n\n"
        "Если хочешь отменить регистрацию, нажми /start"
    )

@dp.message(Command("add"))
async def start_add_user(message: types.Message, state: FSMContext):
    """
    Starts the process of adding another classmate.
    """
    try:
        # Check if current user is registered
        current_user = db.get_user(message.from_user.id)
        if not current_user:
            await message.answer(
                "❌ Сначала зарегистрируйся сам!\n\n"
                "Используй команду /register"
            )
            return
        
        await state.set_state(AddUserState.waiting_for_name)
        await message.answer(
            "➕ Добавление одноклассника\n\n"
            "Напиши имя одноклассника, которого хочешь добавить:"
        )
    except Exception as e:
        logger.error(f"Error in start_add_user: {e}")
        await message.answer("⚠️ Ошибка. Попробуй снова.")

@dp.message(AddUserState.waiting_for_name)
async def process_add_user_name(message: types.Message, state: FSMContext):
    """
    Saves the name and asks for photo.
    """
    try:
        name = message.text.strip()
        
        if len(name) < 2 or len(name) > 50:
            await message.reply("Имя должно быть от 2 до 50 символов. Попробуй еще раз:")
            return
        
        await state.update_data(name=name, added_by=message.from_user.id)
        await state.set_state(AddUserState.waiting_for_photo)
        
        await message.answer(
            f"Отлично! 📸\n\n"
            f"Теперь отправь фото {name}:"
        )
    except Exception as e:
        logger.error(f"Error in process_add_user_name: {e}")
        await message.answer("⚠️ Ошибка. Попробуй снова.")

@dp.message(AddUserState.waiting_for_photo, F.photo)
async def process_add_user_photo(message: types.Message, state: FSMContext):
    """
    Saves the photo and completes adding user.
    """
    try:
        data = await state.get_data()
        name = data['name']
        photo_id = message.photo[-1].file_id
        
        # Generate unique ID for added user (negative to distinguish from real users)
        # Use timestamp-based ID
        import time
        user_id = -int(time.time() * 1000)
        
        db.add_user(user_id, name, photo_id)
        await state.clear()
        
        await message.reply(
            f"✅ {name} добавлен в список!\n\n"
            "Теперь можешь написать историю про него.\n\n"
            "Нажми /start чтобы увидеть обновленный список."
        )
    except Exception as e:
        logger.error(f"Error in process_add_user_photo: {e}")
        await message.answer("⚠️ Ошибка при добавлении. Попробуй /add снова.")
        await state.clear()

@dp.message(AddUserState.waiting_for_photo)
async def process_add_user_photo_invalid(message: types.Message):
    """
    Handles invalid input when photo is expected.
    """
    await message.reply(
        "📸 Пожалуйста, отправь фото (не текст или другой файл).\n\n"
        "Если хочешь отменить, нажми /start"
    )

@dp.callback_query(F.data.startswith('user_'))
async def process_user_selection(callback_query: CallbackQuery):
    """
    Shows selected user's profile with photo, story, and action buttons.
    """
    try:
        target_id = int(callback_query.data.split('_')[1])
        target_user = db.get_user(target_id)
        
        if not target_user:
            await callback_query.answer("❌ Пользователь не найден.")
            return

        _, name, photo_id = target_user
        story = db.get_story(target_id)
        
        # Send photo with name and story
        caption = f"👤 {name}"
        if story:
            content, _ = story
            caption += f"\n\n📖 История:\n\n{content}"
        else:
            caption += "\n\n📭 История пока не написана"
        
        # Create buttons
        builder = InlineKeyboardBuilder()
        
        # Check if current user is registered
        current_user_id = callback_query.from_user.id
        current_user = db.get_user(current_user_id)
        
        if current_user:
            if story:
                builder.button(text="✏️ Написать новую историю", callback_data=f"write_{target_id}")
            else:
                builder.button(text="✍️ Написать историю", callback_data=f"write_{target_id}")
        else:
            builder.button(text="🔒 Зарегистрируйся чтобы писать", callback_data="need_register")
        
        builder.button(text="« Назад к списку", callback_data="back_to_list")
        builder.adjust(1)
        
        await bot.send_photo(
            callback_query.from_user.id,
            photo_id,
            caption=caption,
            reply_markup=builder.as_markup()
        )
        await callback_query.answer()
    except Exception as e:
        logger.error(f"Error in process_user_selection: {e}")
        await callback_query.answer("⚠️ Ошибка при загрузке профиля.", show_alert=True)

@dp.callback_query(F.data == 'need_register')
async def process_need_register(callback_query: CallbackQuery):
    """
    Prompts user to register.
    """
    await callback_query.answer(
        "Используй команду /register для регистрации",
        show_alert=True
    )

@dp.callback_query(F.data == 'back_to_list')
async def process_back_to_list(callback_query: CallbackQuery):
    """
    Returns to the main list of users.
    """
    try:
        users = db.get_all_users()
        
        if not users:
            await bot.send_message(
                callback_query.from_user.id,
                "Список пока пуст. Используй /register для регистрации."
            )
            await callback_query.answer()
            return
        
        builder = InlineKeyboardBuilder()
        for user in users:
            human_id, name = user
            builder.button(text=name, callback_data=f"user_{human_id}")
        builder.adjust(2)
        
        await bot.send_message(
            callback_query.from_user.id,
            "📋 Список одноклассников:",
            reply_markup=builder.as_markup()
        )
        await callback_query.answer()
    except Exception as e:
        logger.error(f"Error in process_back_to_list: {e}")
        await callback_query.answer("⚠️ Ошибка при загрузке списка.", show_alert=True)

@dp.callback_query(F.data.startswith('write_'))
async def process_write_story_start(callback_query: CallbackQuery, state: FSMContext):
    """
    Starts the story writing flow.
    """
    try:
        target_id = int(callback_query.data.split('_')[1])
        
        # Check if user is registered
        current_user = db.get_user(callback_query.from_user.id)
        if not current_user:
            await callback_query.answer(
                "Сначала зарегистрируйся! /register",
                show_alert=True
            )
            return

        await state.update_data(target_id=target_id)
        await state.set_state(StoryState.waiting_for_story)
        
        target_user = db.get_user(target_id)
        target_name = target_user[1] if target_user else "этого пользователя"
        
        existing_story = db.get_story(target_id)
        if existing_story:
            await bot.send_message(
                callback_query.from_user.id,
                f"✍️ Напиши новую историю про {target_name}\n\n"
                "⚠️ Новая история заменит существующую."
            )
        else:
            await bot.send_message(
                callback_query.from_user.id,
                f"✍️ Напиши свою историю про {target_name}\n\n"
                "Может быть смешной, выдуманной или любой другой 😊"
            )
        
        await callback_query.answer()
    except Exception as e:
        logger.error(f"Error in process_write_story_start: {e}")
        await callback_query.answer("⚠️ Ошибка. Попробуй снова.", show_alert=True)

@dp.message(StoryState.waiting_for_story)
async def process_story_content(message: types.Message, state: FSMContext):
    """
    Saves the story to the database.
    """
    try:
        data = await state.get_data()
        target_id = data['target_id']
        author_id = message.from_user.id
        content = message.text
        
        if len(content) < 10:
            await message.reply("История слишком короткая! Напиши хотя бы 10 символов:")
            return
        
        if len(content) > 4000:
            await message.reply("История слишком длинная! Максимум 4000 символов:")
            return
        
        db.add_story(target_id, content, author_id)
        
        await state.clear()
        
        target_user = db.get_user(target_id)
        target_name = target_user[1] if target_user else "пользователя"
        
        await message.reply(
            f"✅ История про {target_name} сохранена!\n\n"
            "Теперь все могут её прочитать.\n\n"
            "Нажми /start чтобы вернуться к списку."
        )
    except Exception as e:
        logger.error(f"Error in process_story_content: {e}")
        await message.answer("⚠️ Ошибка при сохранении истории. Попробуй снова.")
        await state.clear()

@dp.message(Command("clearme"))
async def clear_user_data(message: types.Message):
    """
    Allows user to delete their own data with confirmation.
    """
    try:
        user = db.get_user(message.from_user.id)
        
        if not user:
            await message.answer(
                "❌ Ты не зарегистрирован.\n\n"
                "Нечего удалять! Используй /start"
            )
            return
        
        # Create confirmation buttons
        builder = InlineKeyboardBuilder()
        builder.button(text="✅ Да, удалить", callback_data=f"confirm_delete_{message.from_user.id}")
        builder.button(text="❌ Отмена", callback_data="cancel_delete")
        builder.adjust(2)
        
        await message.answer(
            f"⚠️ Внимание!\n\n"
            f"Ты уверен, что хочешь удалить свои данные?\n\n"
            f"Будет удалено:\n"
            f"• Твой профиль ({user[1]})\n"
            f"• Твоя фотография\n"
            f"• История о тебе (если есть)\n"
            f"• Все истории, которые ты написал\n\n"
            f"⚠️ Это действие нельзя отменить!",
            reply_markup=builder.as_markup()
        )
    except Exception as e:
        logger.error(f"Error in clear_user_data: {e}")
        await message.answer("⚠️ Ошибка. Попробуй снова.")

@dp.callback_query(F.data.startswith('confirm_delete_'))
async def process_confirm_delete(callback_query: CallbackQuery):
    """
    Confirms and processes user data deletion.
    """
    try:
        user_id = int(callback_query.data.split('_')[2])
        
        # Security check: only user can delete their own data
        if callback_query.from_user.id != user_id:
            await callback_query.answer(
                "❌ Ты можешь удалить только свои данные!",
                show_alert=True
            )
            return
        
        user = db.get_user(user_id)
        if not user:
            await callback_query.answer("❌ Пользователь не найден.")
            return
        
        name = user[1]
        
        # Delete user data
        db.delete_user(user_id)
        
        await bot.edit_message_text(
            f"✅ Все данные удалены!\n\n"
            f"Прощай, {name}! Ты всегда можешь вернуться используя /register",
            chat_id=callback_query.message.chat.id,
            message_id=callback_query.message.message_id
        )
        await callback_query.answer()
    except Exception as e:
        logger.error(f"Error in process_confirm_delete: {e}")
        await callback_query.answer("⚠️ Ошибка при удалении. Попробуй снова.", show_alert=True)

@dp.callback_query(F.data == 'cancel_delete')
async def process_cancel_delete(callback_query: CallbackQuery):
    """
    Cancels the deletion process.
    """
    try:
        await bot.edit_message_text(
            "✅ Удаление отменено!\n\n"
            "Твои данные в безопасности. Нажми /start для продолжения.",
            chat_id=callback_query.message.chat.id,
            message_id=callback_query.message.message_id
        )
        await callback_query.answer()
    except Exception as e:
        logger.error(f"Error in process_cancel_delete: {e}")
        await callback_query.answer()

@dp.message(Command("help"))
async def send_help(message: types.Message):
    """
    Shows help information.
    """
    await message.answer(
        "📚 Помощь - Школамания\n\n"
        "🎮 Как играть:\n"
        "1. Зарегистрируйся командой /register\n"
        "2. Добавь своих одноклассников через /add\n"
        "3. Выбери кого-то из списка\n"
        "4. Читай истории или пиши свои!\n\n"
        "📝 Команды:\n"
        "/start - Главное меню (все пользователи)\n"
        "/history - Пользователи с историями\n"
        "/me - Твой профиль\n"
        "/register - Регистрация\n"
        "/add - Добавить одноклассника\n"
        "/clearme - Удалить свои данные\n"
        "/help - Эта справка\n\n"
        "💡 Совет: Истории могут быть смешными, креативными или любыми другими!"
    )

@dp.message()
async def handle_unknown(message: types.Message, state: FSMContext):
    """
    Handles unknown messages.
    """
    # Check if user is in some state
    current_state = await state.get_state()
    if current_state:
        return  # Let state handlers process it
    
    await message.reply(
        "Я не понимаю эту команду 🤔\n\n"
        "Используй /start для главного меню или /help для справки."
    )

async def main():
    # Initialize Database
    try:
        db.init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        return
    
    # Start polling
    try:
        logger.info("Starting bot...")
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Bot stopped with error: {e}")
    finally:
        await bot.session.close()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")