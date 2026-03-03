import os
import asyncio
import sqlite3
import uuid
import yt_dlp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile

# --- SOZLAMALAR ---
BOT_TOKEN = "8006936255:AAFBQFqyk4rXYpDpTcxk3Gtujpvrngy-E4Y"
ADMINS = [7715235794]  # o'z Telegram ID ingni yoz

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- BAZA ---
db = sqlite3.connect("cache.db", check_same_thread=False)
cursor = db.cursor()
cursor.execute("CREATE TABLE IF NOT EXISTS cache (url TEXT, file_id TEXT)")
cursor.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER UNIQUE)")
cursor.execute("CREATE TABLE IF NOT EXISTS channels (username TEXT UNIQUE)")
cursor.execute("CREATE TABLE IF NOT EXISTS admins (user_id INTEGER UNIQUE)")
db.commit()

for adm in ADMINS:
    cursor.execute("INSERT OR IGNORE INTO admins VALUES (?)", (adm,))
db.commit()

user_modes = {}
user_states = {}


# --- YORDAMCHI FUNKSIYALAR ---
def get_admins():
    return [row[0] for row in cursor.execute("SELECT user_id FROM admins").fetchall()]

def get_channels():
    return [row[0] for row in cursor.execute("SELECT username FROM channels").fetchall()]

def get_user_count():
    return cursor.execute("SELECT COUNT(*) FROM users").fetchone()[0]

def is_admin(user_id):
    return user_id in get_admins()

def save_user(user_id):
    cursor.execute("INSERT OR IGNORE INTO users VALUES (?)", (user_id,))
    db.commit()


# --- OBUNA TEKSHIRUVI ---
async def check_subs(user_id: int) -> tuple[bool, list]:
    """True qaytaradi agar barcha kanallarga obuna bo'lsa.
    Obuna bo'lmagan kanallar ro'yxatini ham qaytaradi."""
    channels = get_channels()
    not_subscribed = []
    for ch in channels:
        try:
            member = await bot.get_chat_member(ch, user_id)
            if member.status == "left":
                not_subscribed.append(ch)
        except Exception:
            # Kanal topilmasa yoki bot admin bo'lmasa — o'tkazib yuboramiz
            pass
    return len(not_subscribed) == 0, not_subscribed

def sub_keyboard(channels: list) -> InlineKeyboardMarkup:
    """Obuna bo'lish uchun tugmalar + tekshirish tugmasi"""
    buttons = []
    for ch in channels:
        link = f"https://t.me/{ch.lstrip('@')}"
        buttons.append([InlineKeyboardButton(text=f"📢 {ch}", url=link)])
    buttons.append([InlineKeyboardButton(text="✅ Obuna bo'ldim", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# --- TUGMALAR ---
def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎤 Oddiy Golos",   callback_data="voice_normal")],
        [InlineKeyboardButton(text="🤖 Robot Ovozi",   callback_data="voice_robot")],
        [InlineKeyboardButton(text="🐿 Sincap",        callback_data="voice_chipmunk")],
        [InlineKeyboardButton(text="🌑 Dahshatli",     callback_data="voice_deep")],
        [InlineKeyboardButton(text="🌊 Exo Effekti",   callback_data="voice_echo")],
        [InlineKeyboardButton(text="📹 Dumaloq video", callback_data="note")],
        [InlineKeyboardButton(text="⚡️ Dumaloq 2x",   callback_data="note_2x")],
        [InlineKeyboardButton(text="⚡️ Tezkor (2x)",  callback_data="speed_2x")],
        [InlineKeyboardButton(text="📥 Linkdan yuklash", callback_data="downloader")],
    ])

def admin_panel():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="➕ Kanal qo'shish",  callback_data="add_channel"),
            InlineKeyboardButton(text="➖ Kanal o'chirish", callback_data="del_channel"),
        ],
        [
            InlineKeyboardButton(text="👤 Admin qo'shish",  callback_data="add_admin"),
            InlineKeyboardButton(text="❌ Admin o'chirish", callback_data="del_admin"),
        ],
        [
            InlineKeyboardButton(text="📊 Statistika",       callback_data="stats"),
            InlineKeyboardButton(text="📢 Reklama yuborish", callback_data="ads"),
        ],
        [
            InlineKeyboardButton(text="📋 Kanallar ro'yxati", callback_data="list_channels"),
        ],
    ])


# --- START ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    save_user(message.from_user.id)
    ok, missing = await check_subs(message.from_user.id)
    if not ok:
        await message.reply(
            "❌ Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:",
            reply_markup=sub_keyboard(missing)
        )
        return
    await message.reply(
        "👋 Salom!  🎤 Rejimni tanlang yoki 📹 video yuboring va natijani koring!",
        reply_markup=main_menu()
    )


# --- ADMIN PANEL ---
@dp.message(Command("admin"))
async def cmd_admin(message: types.Message):
    if not is_admin(message.from_user.id):
        return await message.answer("❌ Siz admin emassiz.")
    await message.answer("🔐 Admin Panel", reply_markup=admin_panel())


# --- CALLBACK HANDLER ---
@dp.callback_query()
async def handle_callback(callback: types.CallbackQuery):
    data = callback.data
    user_id = callback.from_user.id

    # --- OBUNA TEKSHIRISH TUGMASI ---
    if data == "check_sub":
        ok, missing = await check_subs(user_id)
        if ok:
            await callback.message.edit_text(
                "✅ Obuna tasdiqlandi! Botdan foydalanishingiz mumkin.",
            )
            await callback.message.answer(
                "👋 Kreativ rejimni tanlang yoki video yuboring:",
                reply_markup=main_menu()
            )
        else:
            await callback.answer("❌ Hali obuna bo'lmadingiz!", show_alert=True)
            await callback.message.edit_reply_markup(reply_markup=sub_keyboard(missing))
        return

    # --- ASOSIY MENYU REJIMLARI ---
    mode_names = {
        "voice_normal":   "🎤 Oddiy Golos",
        "voice_robot":    "🤖 Robot Ovozi",
        "voice_chipmunk": "🐿 Sincap",
        "voice_deep":     "🌑 Dahshatli",
        "voice_echo":     "🌊 Exo Effekti",
        "note":           "📹 Dumaloq video",
        "note_2x":        "⚡️ Dumaloq 2x",
        "speed_2x":       "⚡️ Tezkor (2x)",
        "downloader":     "📥 Linkdan yuklash",
    }
    if data in mode_names:
        user_modes[user_id] = data
        await callback.answer("Rejim saqlandi!")
        await callback.message.edit_text(
            f"✅ Rejim: <b>{mode_names[data]}</b>\n\nEndi fayl yoki link yuboring.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_menu")]
            ])
        )
        return

    if data == "back_menu":
        await callback.message.edit_text(
            "Kreativ rejimni tanlang yoki video yuboring:",
            reply_markup=main_menu()
        )
        return

    # --- ADMIN PANEL ---
    if not is_admin(user_id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return

    if data == "stats":
        await callback.message.edit_text(
            f"📊 <b>Statistika:</b>\n\n"
            f"👥 Foydalanuvchilar: <b>{get_user_count()}</b>\n"
            f"📢 Kanallar: <b>{len(get_channels())}</b>\n"
            f"👤 Adminlar: <b>{len(get_admins())}</b>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_admin")]
            ])
        )

    elif data == "list_channels":
        channels = get_channels()
        text = "📋 <b>Kanallar:</b>\n\n" + "\n".join(f"• {ch}" for ch in channels) if channels else "📋 Hozircha kanallar yo'q"
        await callback.message.edit_text(
            text, parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_admin")]
            ])
        )

    elif data == "add_channel":
        user_states[user_id] = "waiting_add_channel"
        await callback.message.edit_text(
            "📢 Kanal username yuboring:\nMisol: <code>@mening_kanalim</code>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="back_admin")]
            ])
        )

    elif data == "del_channel":
        channels = get_channels()
        if not channels:
            await callback.answer("Kanallar yo'q!", show_alert=True)
            return
        buttons = [[InlineKeyboardButton(text=f"🗑 {ch}", callback_data=f"delch_{ch}")] for ch in channels]
        buttons.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_admin")])
        await callback.message.edit_text("O'chiriladigan kanalni tanlang:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

    elif data.startswith("delch_"):
        ch = data[6:]
        cursor.execute("DELETE FROM channels WHERE username=?", (ch,))
        db.commit()
        await callback.answer(f"✅ {ch} o'chirildi!")
        await callback.message.edit_text("🔐 Admin Panel", reply_markup=admin_panel())

    elif data == "add_admin":
        user_states[user_id] = "waiting_add_admin"
        await callback.message.edit_text(
            "👤 Admin qilinadigan user ID yuboring:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="back_admin")]
            ])
        )

    elif data == "del_admin":
        # ADMINS ro'yxatidagi asosiy adminlar o'chirilmaydi
        removable = [a for a in get_admins() if a not in ADMINS]
        if not removable:
            await callback.answer("O'chirsa bo'ladigan admin yo'q!", show_alert=True)
            return
        buttons = [[InlineKeyboardButton(text=f"🗑 {a}", callback_data=f"deladm_{a}")] for a in removable]
        buttons.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="back_admin")])
        await callback.message.edit_text("O'chiriladigan adminni tanlang:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

    elif data.startswith("deladm_"):
        adm_id = int(data[7:])
        cursor.execute("DELETE FROM admins WHERE user_id=?", (adm_id,))
        db.commit()
        await callback.answer(f"✅ {adm_id} admin o'chirildi!")
        await callback.message.edit_text("🔐 Admin Panel", reply_markup=admin_panel())

    elif data == "ads":
        user_states[user_id] = "waiting_ads"
        await callback.message.edit_text(
            "📢 Yuboriladigan reklama matnini yuboring:\n(Rasm yoki video ham yuborishingiz mumkin)",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="back_admin")]
            ])
        )

    elif data == "back_admin":
        user_states.pop(user_id, None)
        await callback.message.edit_text("🔐 Admin Panel", reply_markup=admin_panel())

    await callback.answer()


# --- MATN XABARLAR ---
@dp.message(F.text & ~F.text.startswith("http"))
async def handle_text(message: types.Message):
    user_id = message.from_user.id
    state = user_states.get(user_id)

    if state == "waiting_add_channel":
        username = message.text.strip()
        if not username.startswith("@"):
            username = "@" + username
        cursor.execute("INSERT OR IGNORE INTO channels VALUES (?)", (username,))
        db.commit()
        user_states.pop(user_id, None)
        await message.answer(f"✅ <b>{username}</b> qo'shildi!", parse_mode="HTML", reply_markup=admin_panel())

    elif state == "waiting_add_admin":
        try:
            new_id = int(message.text.strip())
            cursor.execute("INSERT OR IGNORE INTO admins VALUES (?)", (new_id,))
            db.commit()
            user_states.pop(user_id, None)
            await message.answer(f"✅ <b>{new_id}</b> admin qilindi!", parse_mode="HTML", reply_markup=admin_panel())
        except ValueError:
            await message.answer("❌ Noto'g'ri ID! Faqat raqam yuboring.")

    elif state == "waiting_ads":
        users_list = cursor.execute("SELECT user_id FROM users").fetchall()
        user_states.pop(user_id, None)
        success = fail = 0
        status_msg = await message.answer(f"📤 Yuborilmoqda... 0/{len(users_list)}")
        for i, (uid,) in enumerate(users_list):
            try:
                await message.copy_to(uid)
                success += 1
            except Exception:
                fail += 1
            if (i + 1) % 20 == 0:
                await status_msg.edit_text(f"📤 Yuborilmoqda... {i+1}/{len(users_list)}")
        await status_msg.edit_text(
            f"✅ Reklama yuborildi!\n\n✔️ Muvaffaqiyatli: {success}\n❌ Xato: {fail}",
            reply_markup=admin_panel()
        )
    else:
        await message.reply("Rejim tanlang:", reply_markup=main_menu())


# --- LINK YUKLASH ---
@dp.message(F.text.startswith("http"))
async def link_downloader(message: types.Message):
    save_user(message.from_user.id)

    # Obuna tekshiruvi
    ok, missing = await check_subs(message.from_user.id)
    if not ok:
        await message.reply("❌ Avval kanallarga obuna bo'ling:", reply_markup=sub_keyboard(missing))
        return

    url = message.text
    cursor.execute("SELECT file_id FROM cache WHERE url=?", (url,))
    res = cursor.fetchone()
    if res:
        return await message.reply_video(res[0], caption="⚡️ Keshdan yuborildi!")

    status = await message.reply("🚀 Yuklanmoqda...")
    # UUID — bir vaqtda ko'p foydalanuvchi uchun fayl nomi to'qnashmaydi
    file_path = f"dl_{uuid.uuid4().hex}.mp4"

    try:
        ydl_opts = {'format': 'best', 'outtmpl': file_path, 'quiet': True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            await asyncio.to_thread(ydl.download, [url])

        video = FSInputFile(file_path)
        sent = await message.reply_video(video, caption="✅ Yuklab olindi!")
        cursor.execute("INSERT INTO cache VALUES (?, ?)", (url, sent.video.file_id))
        db.commit()
    except Exception as e:
        await message.reply(f"❌ Xatolik: {e}")
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)
        await status.delete()


# --- VIDEO/AUDIO QAYTA ISHLASH ---
@dp.message(F.video | F.audio | F.voice | F.document)
async def process_media(message: types.Message):
    save_user(message.from_user.id)
    user_id = message.from_user.id

    # Obuna tekshiruvi
    ok, missing = await check_subs(user_id)
    if not ok:
        await message.reply("❌ Avval kanallarga obuna bo'ling:", reply_markup=sub_keyboard(missing))
        return

    if user_id not in user_modes:
        return await message.reply("Avval rejimni tanlang!", reply_markup=main_menu())

    mode = user_modes[user_id]
    status = await message.reply("⚙️ Qayta ishlanmoqda...")

    file_id = None
    if message.video:    file_id = message.video.file_id
    elif message.audio:  file_id = message.audio.file_id
    elif message.voice:  file_id = message.voice.file_id
    elif message.document: file_id = message.document.file_id

    file = await bot.get_file(file_id)
    uid = uuid.uuid4().hex  # UUID — fayl nomi to'qnashmaydi
    input_path  = f"in_{uid}"
    output_path = f"out_{uid}.ogg" if "voice" in mode else f"out_{uid}.mp4"

    await bot.download_file(file.file_path, input_path)

    try:
        note_vf = "scale=480:480:force_original_aspect_ratio=increase,crop=480:480"

        cmds = {
            "voice_normal":   f'ffmpeg -i "{input_path}" -vn -acodec libvorbis -y "{output_path}"',
            "voice_robot":    f'ffmpeg -i "{input_path}" -vn -af "adelay=30|30,aecho=0.8:0.88:60:0.4" -acodec libvorbis -y "{output_path}"',
            "voice_chipmunk": f'ffmpeg -i "{input_path}" -vn -af "asetrate=44100*1.5,atempo=1/1.5" -acodec libvorbis -y "{output_path}"',
            "voice_deep":     f'ffmpeg -i "{input_path}" -vn -af "asetrate=44100*0.7,atempo=1/0.7" -acodec libvorbis -y "{output_path}"',
            "voice_echo":     f'ffmpeg -i "{input_path}" -vn -af "aecho=0.8:0.9:1000:0.3" -acodec libvorbis -y "{output_path}"',
            "note":           f'ffmpeg -i "{input_path}" -vf "{note_vf}" -c:v libx264 -crf 24 -preset ultrafast -c:a aac -y "{output_path}"',
            "speed_2x":       f'ffmpeg -i "{input_path}" -vf "setpts=0.5*PTS" -af "atempo=2.0" -c:v libx264 -preset ultrafast -y "{output_path}"',
            "note_2x":        f'ffmpeg -i "{input_path}" -vf "{note_vf},setpts=0.5*PTS" -af "atempo=2.0" -c:v libx264 -crf 24 -preset ultrafast -c:a aac -y "{output_path}"',
        }

        if mode not in cmds:
            await message.reply("❓ Noma'lum rejim.", reply_markup=main_menu())
            return

        process = await asyncio.create_subprocess_shell(cmds[mode])
        await process.communicate()

        out_file = FSInputFile(output_path)
        if "voice" in mode:
            await message.reply_voice(out_file)
        elif "note" in mode:
            await message.reply_video_note(out_file)
        else:
            # speed_2x va boshqa video rejimlar
            await message.reply_video(out_file, caption="⚡️ Tayyor!")

    except Exception as e:
        await message.reply(f"❌ Xatolik: {e}")
    finally:
        if os.path.exists(input_path):  os.remove(input_path)
        if os.path.exists(output_path): os.remove(output_path)
        await status.delete()


# --- RUN ---
async def main():
    print("🤖 Bot ishga tushdi!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
