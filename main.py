import asyncio
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime
from database import create_tables, register_user, is_user_registered, add_or_update_pomidor, get_today_stats, get_user_info, has_submitted_today, get_user_history
from admin_panel import register_admin_handlers
from aiogram.types import CallbackQuery
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from dotenv import load_dotenv
import os
load_dotenv()

API_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
CHAT_ID = int(os.getenv("CHAT_ID"))
TOPIC_ID = int(os.getenv("TOPIC_ID"))

bot = Bot(token=API_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# Ro'yxatdan o'tish holatlari
class RegistrationState(StatesGroup):
    waiting_for_first_name = State()
    waiting_for_last_name = State()
    waiting_for_phone = State()

# Pomidor yuborish holati
class PomidorState(StatesGroup):
    waiting_for_number = State()

@dp.message(CommandStart())
async def start_cmd(message: types.Message, state: FSMContext):
    if not is_user_registered(message.from_user.id):
        await message.answer("Assalomu alaykum! Ro'yxatdan o'tish uchun ism-familiya va telefon raqamingizni kiriting.\n\nIsmingizni kiriting:")
        await state.set_state(RegistrationState.waiting_for_first_name)
    else:
        await show_user_panel(message, state)

@dp.message(RegistrationState.waiting_for_first_name, F.text)
async def receive_first_name(message: types.Message, state: FSMContext):
    await state.update_data(first_name=message.text)
    await message.answer("Familiyangizni kiriting:")
    await state.set_state(RegistrationState.waiting_for_last_name)

@dp.message(RegistrationState.waiting_for_last_name, F.text)
async def receive_last_name(message: types.Message, state: FSMContext):
    await state.update_data(last_name=message.text)
    
    # Telefon raqamini yuborish tugmasi
    keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True
    )

    await message.answer("Iltimos, telefon raqamingizni yuboring 👇", reply_markup=keyboard)
    await state.set_state(RegistrationState.waiting_for_phone)

@dp.message(RegistrationState.waiting_for_phone, F.contact)
async def receive_phone(message: types.Message, state: FSMContext):
    phone = message.contact.phone_number
    data = await state.get_data()
    register_user(
        message.from_user.id,
        data['first_name'],
        data['last_name'],
        phone,
        message.from_user.username
    )

    # Tugmalarni olib tashlaymiz
    await message.answer("Ro'yxatdan o'tdingiz! ✅", reply_markup=types.ReplyKeyboardRemove())
    await show_user_panel(message, state)

@dp.message(PomidorState.waiting_for_number, F.text)
async def receive_pomidor(message: types.Message, state: FSMContext):
    try:
        count = int(message.text)
        if count < 0:
            raise ValueError
        add_or_update_pomidor(message.from_user.id, count)
        action = "tahrirlandi" if has_submitted_today(message.from_user.id) else "qo'shildi"
        await message.answer(f"Tasdiqlandi ✅\nBugungi pomidor soningiz ({count} ta) {action}.")
        await state.clear()
        await show_user_panel(message, state)
    except ValueError:
        await message.answer("Iltimos, faqat musbat raqam kiriting (masalan: 10).")

@dp.message(Command("panel"))
async def show_user_panel(message: types.Message, state: FSMContext):
    if not is_user_registered(message.from_user.id):
        await message.answer("Iltimos, avval ro'yxatdan o'ting. /start")
        return
    user_info = get_user_info(message.from_user.id)
    full_name = f"{user_info[0]} {user_info[1]}"
    history = get_user_history(message.from_user.id)
    
    text = f"👤 *{full_name} uchun Pomidor Paneli*\n\n"
    text += "📜 *Sizning pomidorlaringiz*:\n"
    total = 0
    for date, count in history[:5]:  # So'nggi 5 kunni ko'rsatamiz
        text += f"{date}: {count} 🍅\n"
        total += count
    text += f"\n📊 *Jami*: {total} 🍅\n"
    
    today_submission = has_submitted_today(message.from_user.id)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    if today_submission:
        text += f"\n📅 *Bugungi pomidor*: {today_submission[0]} 🍅"
        keyboard.inline_keyboard.append([InlineKeyboardButton(text="✏️ Tahrirlash", callback_data="edit_pomidor")])
    else:
        keyboard.inline_keyboard.append([InlineKeyboardButton(text="➕ Yangi pomidor qo'shish", callback_data="add_pomidor")])
    keyboard.inline_keyboard.append([InlineKeyboardButton(text="🔄 Yangilash", callback_data="refresh_panel")])
    
    await message.answer(text, parse_mode="Markdown", reply_markup=keyboard)

@dp.callback_query(lambda c: c.data in ["add_pomidor", "edit_pomidor"])
async def add_or_edit_pomidor(callback: CallbackQuery, state: FSMContext):
    action = "tahrirlang" if callback.data == "edit_pomidor" else "kiriting"
    await callback.message.edit_text(f"Bugungi pomidor sonini {action}:")
    await state.set_state(PomidorState.waiting_for_number)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "refresh_panel")
async def refresh_panel(callback: CallbackQuery, state: FSMContext):
    await callback.message.delete()
    await show_user_panel(callback.message, state)
    await callback.answer()

# Har kuni 00:00 da leaderboard jo'natish
async def send_leaderboard():
    stats = get_today_stats()
    if not stats:
        return
    text = "🏆 *Bugungi Pomidor Reytingi*\n\n"
    for i, (full_name, count) in enumerate(stats, start=1):
        text += f"{i}. {full_name} — {count} 🍅\n"
    await bot.send_message(chat_id=CHAT_ID, message_thread_id=TOPIC_ID, text=text, parse_mode="Markdown")

async def scheduler_setup():
    scheduler = AsyncIOScheduler(timezone="Asia/Tashkent")
    scheduler.add_job(send_leaderboard, trigger="cron", hour=0, minute=0)
    scheduler.start()

async def main():
    logging.basicConfig(level=logging.INFO)
    create_tables()
    register_admin_handlers(dp, bot)
    await scheduler_setup()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())