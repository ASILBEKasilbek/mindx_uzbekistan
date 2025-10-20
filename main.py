import asyncio
import logging
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime
from dotenv import load_dotenv
import os

# O'z modullarini import qilish
from database import (
    create_tables, register_user, is_user_registered,
    add_or_update_pomidor, get_today_stats,
    get_user_info, has_submitted_today, get_user_history
)
from admin_panel import register_admin_handlers

# .env fayldan o‘qish
load_dotenv()

API_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID"))
CHAT_ID = int(os.getenv("CHAT_ID"))
TOPIC_ID = int(os.getenv("TOPIC_ID"))

# Bot va Dispatcher
bot = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Admin handlerlar ro'yxatdan o'tkaziladi
register_admin_handlers(dp, bot)


# Holatlar
class RegistrationState(StatesGroup):
    waiting_for_first_name = State()
    waiting_for_last_name = State()
    waiting_for_phone = State()


class PomidorState(StatesGroup):
    waiting_for_number = State()


# /start komandasi
@dp.message(CommandStart())
async def start_cmd(message: types.Message, state: FSMContext):
    if not is_user_registered(message.from_user.id):
        await message.answer("Assalomu alaykum! Ismingizni kiriting:")
        await state.set_state(RegistrationState.waiting_for_first_name)
    else:
        await show_user_panel(message, state)


# Ro‘yxatdan o‘tish bosqichlari
@dp.message(RegistrationState.waiting_for_first_name, F.text)
async def receive_first_name(message: types.Message, state: FSMContext):
    await state.update_data(first_name=message.text)
    await message.answer("Familiyangizni kiriting:")
    await state.set_state(RegistrationState.waiting_for_last_name)


@dp.message(RegistrationState.waiting_for_last_name, F.text)
async def receive_last_name(message: types.Message, state: FSMContext):
    await state.update_data(last_name=message.text)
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
        user_id=message.from_user.id,
        first_name=data['first_name'],
        last_name=data['last_name'],
        phone=phone,
        username=message.from_user.username
    )

    await message.answer("Ro'yxatdan o'tdingiz! ✅", reply_markup=ReplyKeyboardRemove())
    await show_user_panel(message, state)


# Pomidor kiritish
@dp.message(PomidorState.waiting_for_number, F.text)
async def receive_pomidor(message: types.Message, state: FSMContext):
    try:
        count = int(message.text)
        if count < 0:
            raise ValueError

        already_submitted = has_submitted_today(message.from_user.id)
        add_or_update_pomidor(message.from_user.id, count)
        action = "tahrirlandi" if already_submitted else "qo'shildi"

        await message.answer(f"Tasdiqlandi ✅\nBugungi pomidor soningiz ({count} ta) {action}.")
        await state.clear()
        await show_user_panel(message, state)

    except ValueError:
        await message.answer("Iltimos, faqat musbat raqam kiriting (masalan: 10).")


# 🔘 Tugmalar uchun funksiya
def get_main_keyboard(today_submission):
    if today_submission:
        keyboard = [
            [KeyboardButton(text="✏️ Pomidorni tahrirlash")]
        ]
    else:
        keyboard = [
            [KeyboardButton(text="➕ Pomidor qo'shish")]
        ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


# 🧾 Foydalanuvchi paneli
@dp.message(Command("panel"))
async def show_user_panel(message: types.Message, state: FSMContext):
    if not is_user_registered(message.from_user.id):
        await message.answer("Iltimos, avval ro'yxatdan o'ting. /start")
        return

    user_info = get_user_info(message.from_user.id)
    full_name = f"{user_info[0]} {user_info[1]}"
    history = get_user_history(message.from_user.id)

    text = f"👤 *{full_name} uchun Pomidor Paneli*\n\n📜 *So‘nggi pomidorlaringiz:*\n"
    total = 0
    for date, count in history[:5]:
        text += f"{date}: {count} 🍅\n"
        total += count
    text += f"\n📊 *Jami*: {total} 🍅\n"

    today_submission = has_submitted_today(message.from_user.id)
    if today_submission:
        text += f"\n📅 *Bugungi pomidor*: {today_submission[0]} 🍅"

    await message.answer(
        text,
        parse_mode="Markdown",
        reply_markup=get_main_keyboard(today_submission)
    )


# 🔘 Oddiy tugmalarni ishlovchi handlerlar
@dp.message(F.text == "➕ Pomidor qo'shish")
async def add_pomidor_button(message: types.Message, state: FSMContext):
    await message.answer("Bugungi pomidor sonini kiriting:")
    await state.set_state(PomidorState.waiting_for_number)


@dp.message(F.text == "✏️ Pomidorni tahrirlash")
async def edit_pomidor_button(message: types.Message, state: FSMContext):
    await message.answer("Yangi pomidor sonini kiriting:")
    await state.set_state(PomidorState.waiting_for_number)


@dp.message(F.text == "🔄 Yangilash")
async def refresh_panel_button(message: types.Message, state: FSMContext):
    await show_user_panel(message, state)


# Har kuni reyting yuborish
async def send_leaderboard():
    try:
        stats = get_today_stats()
        if not stats:
            print("⚠️ Bugun hech kim pomidor qo'shmadi.")
            return

        text = "🏆 *Bugungi Pomidor Reytingi:*\n\n"
        for i, (full_name, count) in enumerate(stats, start=1):
            text += f"{i}. {full_name} — {count} 🍅\n"

        await bot.send_message(chat_id=CHAT_ID, message_thread_id=TOPIC_ID, text=text, parse_mode="Markdown")
        print("✅ Reyting yuborildi!")
    except Exception as e:
        print(f"❌ Reyting yuborishda xato: {e}")


# Scheduler
async def scheduler_setup():
    scheduler = AsyncIOScheduler(timezone="Asia/Tashkent")
    scheduler.add_job(send_leaderboard, trigger="cron", hour=23, minute=59)
    scheduler.start()
    print("✅ Scheduler ishga tushdi.")


# Asosiy ishga tushirish
async def main():
    logging.basicConfig(level=logging.INFO)
    create_tables()
    await scheduler_setup()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
