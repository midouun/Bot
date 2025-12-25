import logging
import json
import os
import sys

# ==========================================
# إصلاح التوقيت الخاص بـ Termux
# ==========================================
import pytz
import apscheduler.util

def force_utc_timezone(timezone):
    return pytz.utc

apscheduler.util.astimezone = force_utc_timezone

# ==========================================
from telegram import Update, ChatMember, ChatMemberUpdated
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ChatMemberHandler,
    filters,
)

# ==========================================
# إعدادات النظام
# ==========================================
TOKEN = "8284852163:AAFp-ZLYD5Ry9rYJfpse-uBgWKlsTwMfl7s"
ADMIN_IDS = ["6378237659", "6902486567"]
GROUP_ID = "-1003677667927"
DATABASE_FILE = "users_db.json"

logging.basicConfig(
    format="%(asctime)s - [SYSTEM] - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("SecurityBot")

# ==========================================
# إدارة قاعدة البيانات
# ==========================================
def load_db():
    if not os.path.exists(DATABASE_FILE):
        return {"authorized_ids": []}
    try:
        with open(DATABASE_FILE, "r", encoding='utf-8') as f:
            data = json.load(f)
        data["authorized_ids"] = [str(x) for x in data["authorized_ids"]]
        return data
    except Exception:
        return {"authorized_ids": []}

def save_db(data):
    try:
        with open(DATABASE_FILE, "w", encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Save Error: {e}")

# ==========================================
# وظائف مساعدة (تنسيق الروابط)
# ==========================================
async def get_clickable_name(bot, user_id):
    """جلب الاسم وتحويله لرابط قابل للضغط"""
    try:
        chat = await bot.get_chat(user_id)
        name = chat.full_name
        return f"[{name}](tg://user?id={user_id})"
    except:
        return f"[مستخدم {user_id}](tg://user?id={user_id})"

async def generate_token_link(context: ContextTypes.DEFAULT_TYPE, user_id: str):
    try:
        invite = await context.bot.create_chat_invite_link(
            chat_id=GROUP_ID,
            name=str(user_id),
            member_limit=1
        )
        return invite.invite_link
    except Exception as e:
        logger.error(f"Link Gen Error: {e}")
        return None

async def alert_admins(context, message):
    for admin in ADMIN_IDS:
        try:
            await context.bot.send_message(
                chat_id=int(admin),
                text=message,
                parse_mode="Markdown"
            )
        except:
            pass

# ==========================================
# الأوامر
# ==========================================
async def add_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """الأمر: /add <id>"""
    user_id = str(update.effective_user.id)

    if user_id not in ADMIN_IDS:
        return

    try:
        target_id = str(context.args[0]).strip()
        current_db = load_db()

        if target_id not in current_db["authorized_ids"]:
            current_db["authorized_ids"].append(target_id)
            save_db(current_db)

            target_link = await get_clickable_name(context.bot, target_id)

            msg = (
                f"اهلا سي محمد راكم طلبتم منا ندخلو  {target_link} وإضافته للقائمة البيضاء."
            )
            await update.message.reply_text(msg, parse_mode="Markdown")
        else:
            await update.message.reply_text("ℹ️ هذا المعرف مسجل عندنا من قبل.")
    except IndexError:
        await update.message.reply_text("دير: /add والايدي وراه")
    except Exception as e:
        await update.message.reply_text(f"كاين مشكل: {e}")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = str(update.effective_user.id)
    current_db = load_db()

    if user_id not in current_db["authorized_ids"]:
        await update.message.reply_text(
            "⛔ النظام: الوصول مرفوض.\nماكش مسجل فالقائمة."
        )
        return

    link = await generate_token_link(context, user_id)

    if link:
        msg = (
            "🔐 تأكيد الصلاحية الأمنية\n\n"
            "تم التحقق من هويتك بنجاح. اشتراكك ساري المفعول.\n"
            "--------------------------------\n"
            "⬇️ رابط الدخول الخاص بك:\n"
            f"{link}\n"
            "--------------------------------\n"
            "متكونش قافز راني مادلك رابط امانة"
        )
        await update.message.reply_text(msg, parse_mode="Markdown")
    else:
        await update.message.reply_text("كاين خلل فالنظام، شوف الادارة.")

# ==========================================
# المراقبة والتبليغ (الأمني)
# ==========================================
async def monitor_entry(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = extract_status_change(update.chat_member)
    if not result:
        return

    was_member, is_member = result

    if not was_member and is_member:
        new_member = update.chat_member.new_chat_member
        invite_link = update.chat_member.invite_link

        if invite_link and invite_link.creator.id == context.bot.id:
            try:
                owner_id = str(invite_link.name)
                intruder_id = str(new_member.user.id)

                if owner_id != intruder_id:
                    owner_link = await get_clickable_name(context.bot, owner_id)
                    intruder_link = await get_clickable_name(context.bot, intruder_id)

                    report = (
                        "🚨 تقرير أمني:سي محمد بوجمعة راه كاين  دخول غير مصرح به اتخذ الاجرائات اللازمة \n"
                        "===================================\n"
                        f"👤 المسرب {owner_link} \n"
                        f"🕵️ {intruder_link}\n"
                        f"📝 {intruder_link} \n"
                        "-----------------------------------\n"
                        f"⚠️ الحالة: تم رصد الدخول ( {intruder_link} ) وتسجيل المخالفة للمراجعة"
                    )
                    await alert_admins(context, report)
                    logger.warning(f"Leak: {owner_id} -> {intruder_id}")

            except Exception as e:
                logger.error(f"Monitor Error: {e}")

def extract_status_change(chat_member_update):
    status_change = chat_member_update.difference().get("status")
    old_is_member, new_is_member = chat_member_update.difference().get(
        "is_member", (None, None)
    )

    if status_change is None:
        return None

    old_status = chat_member_update.old_chat_member.status
    new_status = chat_member_update.new_chat_member.status

    was_member = (
        old_status in [
            ChatMember.MEMBER,
            ChatMember.OWNER,
            ChatMember.ADMINISTRATOR
        ]
        or (old_status == ChatMember.RESTRICTED and old_is_member is True)
    )

    is_member = (
        new_status in [
            ChatMember.MEMBER,
            ChatMember.OWNER,
            ChatMember.ADMINISTRATOR
        ]
        or (new_status == ChatMember.RESTRICTED and new_is_member is True)
    )

    return was_member, is_member

# ==========================================
# التشغيل
# ==========================================
def main():
    print("System: Booting Custom Security Module...")
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("add", add_user))
    app.add_handler(
        ChatMemberHandler(monitor_entry, ChatMemberHandler.CHAT_MEMBER)
    )

    print("✅ البوت راه يمشي كيما طلبت.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
