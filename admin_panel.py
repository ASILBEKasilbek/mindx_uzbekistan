from aiogram import Router, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from database import get_today_stats, get_all_stats, get_user_history, get_all_users, get_total_pomidors, get_average_daily
from aiogram.types import CallbackQuery
from dotenv import load_dotenv
import os
load_dotenv()
admin_router = Router()
ADMIN_ID = int(os.getenv("ADMIN_ID"))

def register_admin_handlers(dp, bot):
    dp.include_router(admin_router)
    admin_router.message.filter(lambda m: m.from_user.id == ADMIN_ID)
    dp.callback_query.filter(lambda c: c.from_user.id == ADMIN_ID)

@admin_router.message(Command("admin"))
async def admin_menu(message: types.Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📅 Bugungi natijalar", callback_data="today_stats")],
        [InlineKeyboardButton(text="📊 Umumiy reyting", callback_data="all_stats")],
        [InlineKeyboardButton(text="👥 Foydalanuvchilar ro'yxati", callback_data="users_list")],
        [InlineKeyboardButton(text="📈 Umumiy statistika", callback_data="general_stats")],
        [InlineKeyboardButton(text="❌ Yopish", callback_data="close_menu")]
    ])
    await message.answer("Admin panel: Quyidagi variantlarni tanlang.", reply_markup=keyboard)

@admin_router.callback_query(lambda c: c.data == "today_stats")
async def today_stats_callback(callback: CallbackQuery):
    stats = get_today_stats()
    if not stats:
        await callback.message.edit_text("Bugun hech kim pomidor qilmagan 😅")
        return
    text = "📅 *Bugungi natijalar*\n\n"
    for i, (full_name, count) in enumerate(stats, start=1):
        text += f"{i}. {full_name} — {count} 🍅\n"
    await callback.message.edit_text(text, parse_mode="Markdown")

@admin_router.callback_query(lambda c: c.data == "all_stats")
async def all_stats_callback(callback: CallbackQuery):
    stats = get_all_stats()
    if not stats:
        await callback.message.edit_text("Hali hech kim pomidor qilmagan 😅")
        return
    text = "📊 *Umumiy Reyting*\n\n"
    for i, (full_name, count) in enumerate(stats, start=1):
        text += f"{i}. {full_name} — {count} 🍅\n"
    await callback.message.edit_text(text, parse_mode="Markdown")

@admin_router.callback_query(lambda c: c.data == "users_list")
async def users_list_callback(callback: CallbackQuery):
    users = get_all_users()
    if not users:
        await callback.message.edit_text("Hali foydalanuvchilar yo'q.")
        return
    keyboard = InlineKeyboardMarkup(inline_keyboard=[])
    for user_id, full_name in users:
        keyboard.inline_keyboard.append([InlineKeyboardButton(text=full_name, callback_data=f"user_history_{user_id}")])
    keyboard.inline_keyboard.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_to_menu")])
    await callback.message.edit_text("Foydalanuvchilar ro'yxati: Tarixni ko'rish uchun tanlang.", reply_markup=keyboard)

@admin_router.callback_query(lambda c: c.data.startswith("user_history_"))
async def user_history_callback(callback: CallbackQuery):
    user_id = int(callback.data.split("_")[-1])
    history = get_user_history(user_id)
    if not history:
        await callback.message.edit_text("Bu foydalanuvchi hali pomidor qilmagan.")
        return
    text = "📜 *Foydalanuvchi tarixi*\n\n"
    total = 0
    for date, count in history:
        text += f"{date}: {count} 🍅\n"
        total += count
    text += f"\nJami: {total} 🍅"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Orqaga", callback_data="users_list")]])
    await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=keyboard)

@admin_router.callback_query(lambda c: c.data == "general_stats")
async def general_stats_callback(callback: CallbackQuery):
    total = get_total_pomidors()
    average = get_average_daily()
    text = "📈 *Umumiy Statistika*\n\n"
    text += f"Jami pomidorlar: {total} 🍅\n"
    text += f"O'rtacha kunlik: {average:.2f} 🍅"
    await callback.message.edit_text(text, parse_mode="Markdown")

@admin_router.callback_query(lambda c: c.data in ["back_to_menu", "close_menu"])
async def back_or_close(callback: CallbackQuery):
    if callback.data == "close_menu":
        await callback.message.delete()
    else:
        await admin_menu(callback.message)
    await callback.answer()