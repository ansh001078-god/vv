import asyncio
try:
    asyncio.get_event_loop()
except RuntimeError:
    asyncio.set_event_loop(asyncio.new_event_loop())
from telegram.ext import CommandHandler
import re
import logging
import os
import sys
import asyncio
import time
import html
from datetime import datetime
import pytz
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)
from telegram.ext import MessageHandler, filters
from telegram import InlineKeyboardMarkup, InlineKeyboardButton
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from forcejoin import force_join, check_joined_callback
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.constants import ParseMode
from telegram.error import BadRequest, TimedOut, NetworkError
from broad import broad
from scr import handle_scr_command, initialize_pyrogram, stop_pyrogram
from pv import handle_pv_command

logger = logging.getLogger(__name__)

# ==============================
# PYROGRAM LIFECYCLE
# ==============================
async def on_startup(application):
    logger.info("🚀 Starting Pyrogram user client...")
    await initialize_pyrogram()

async def on_shutdown(application):
    logger.info("🛑 Stopping Pyrogram user client...")
    await stop_pyrogram()

from forcejoin import force_join, check_joined_callback
from cmds import cmds_command, cmds_callback_handler
from rz import handle_rz_command
from credits import handle_credits_command
from sh import handle_sh_command
from chk import handle_chk_command
from msh import (
    handle_msh_command,
    handle_msh_confirm_callback,
    active_mass_checks as msh_active_mass_checks
)
from database import setup_custom_gates_table
from vbv import handle_vbv_command
from cmds import cmds_command, cmds_callback_handler
from redeem import (
    handle_gplan1, handle_gplan2, handle_gplan3, handle_gplan4, handle_gcodes, handle_claim
)
from au import handle_au_command
from pf import handle_pf_command
from status import status_command
from st import handle_st_command
from pp import handle_pp_command
from p1 import handle_p1_command
from py import handle_py_command
from proxy import handle_proxy_command, handle_rproxy_command, handle_myproxy_command
from mau import handle_mau_command, active_mass_checks as mau_active_mass_checks
from gen import handle_gen_command
from gate import handle_gate_command
from database import get_or_create_user, get_user_credits, create_connection_pool, setup_database, close_connection_pool

# ==============================
# DATABASE CONFIGURATION
# ==============================
os.environ["DB_HOST"] = os.getenv("DB_HOST", "localhost")
os.environ["DB_PORT"] = os.getenv("DB_PORT", "5432")
os.environ["DB_NAME"] = os.getenv("DB_NAME", "cardxchk")
os.environ["DB_USER"] = os.getenv("DB_USER", "postgres")
os.environ["DB_PASS"] = os.getenv("DB_PASS", "")

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# ==============================
# TIMEZONE SETUP
# ==============================
IST = pytz.timezone('Asia/Kolkata')

def format_indian_datetime(dt):
    if dt.tzinfo is None:
        dt = pytz.utc.localize(dt)
    ist_dt = dt.astimezone(IST)
    return ist_dt.strftime('%d/%m/%y %H:%M:%S')

ADMIN_ID = 8053801270

# ==============================
# HELPER FUNCTIONS
# ==============================
async def safe_send_message(context, chat_id, text, parse_mode=None, reply_markup=None, retries=3):
    for attempt in range(retries):
        try:
            return await context.bot.send_message(
                chat_id=chat_id, text=text,
                parse_mode=parse_mode, reply_markup=reply_markup)
        except (TimedOut, NetworkError) as e:
            if attempt < retries - 1:
                await asyncio.sleep(1)
                continue
            else:
                logging.error(f"Failed to send message after {retries} attempts: {e}")
                raise
        except Exception as e:
            logging.error(f"Unexpected error sending message: {e}")
            raise

async def safe_edit_message(context, chat_id, message_id, text=None, reply_markup=None,
                            parse_mode=None, retries=3):
    for attempt in range(retries):
        try:
            if text:
                return await context.bot.edit_message_text(
                    chat_id=chat_id, message_id=message_id,
                    text=text, parse_mode=parse_mode, reply_markup=reply_markup)
            else:
                return await context.bot.edit_message_reply_markup(
                    chat_id=chat_id, message_id=message_id, reply_markup=reply_markup)
        except (TimedOut, NetworkError) as e:
            if attempt < retries - 1:
                await asyncio.sleep(1)
                continue
            else:
                logging.error(f"Failed to edit message after {retries} attempts: {e}")
                raise
        except Exception as e:
            logging.error(f"Unexpected error editing message: {e}")
            raise

async def safe_edit_message_media(context, chat_id, message_id, media, reply_markup=None, retries=3):
    for attempt in range(retries):
        try:
            return await context.bot.edit_message_media(
                chat_id=chat_id, message_id=message_id,
                media=media, reply_markup=reply_markup)
        except (TimedOut, NetworkError) as e:
            if attempt < retries - 1:
                await asyncio.sleep(1)
                continue
            else:
                logging.error(f"Failed to edit message media after {retries} attempts: {e}")
                raise
        except Exception as e:
            logging.error(f"Unexpected error editing message media: {e}")
            raise

async def safe_send_photo(context, chat_id, photo, caption=None, parse_mode=None,
                          reply_markup=None, retries=3):
    for attempt in range(retries):
        try:
            return await context.bot.send_photo(
                chat_id=chat_id, photo=photo, caption=caption,
                parse_mode=parse_mode, reply_markup=reply_markup)
        except (TimedOut, NetworkError) as e:
            if attempt < retries - 1:
                await asyncio.sleep(1)
                continue
            else:
                logging.error(f"Failed to send photo after {retries} attempts: {e}")
                raise
        except Exception as e:
            logging.error(f"Unexpected error sending photo: {e}")
            raise

async def safe_answer_callback_query(query, text=None, show_alert=False, retries=3):
    for attempt in range(retries):
        try:
            return await query.answer(text=text, show_alert=show_alert)
        except (TimedOut, NetworkError) as e:
            if attempt < retries - 1:
                await asyncio.sleep(0.5)
                continue
            else:
                logging.error(f"Failed to answer callback query after {retries} attempts: {e}")
                raise
        except Exception as e:
            logging.error(f"Unexpected error answering callback query: {e}")
            raise

# ==============================
# START COMMAND
# ==============================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    asyncio.create_task(start_sequence(update.effective_chat.id, context, update.effective_user, is_new_message=True))

async def start_sequence(chat_id, context, user, is_new_message=True):
    user_id = user.id
    username = user.username if user.username else None

    async def fetch_user_data():
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(executor, get_or_create_user, user_id, username)

    try:
        db_user_data = await asyncio.wait_for(fetch_user_data(), timeout=5.0)
    except asyncio.TimeoutError:
        error_msg = """
<a href='https://t.me/paycomeback'>⚠️</a> <b>Database Connection Timeout</b>
<pre>⊀ Error: Database request timed out</pre>
<a href='https://t.me/paycomeback'>ℭ</a> <b>Action Required:</b> Please try again later
<a href='https://t.me/paycomeback'>⌬</a> <b>Support:</b> <a href='https://t.me/paycomeback'>papa</a>
"""
        await safe_send_message(context, chat_id, error_msg, parse_mode=ParseMode.HTML)
        return

    if not db_user_data:
        error_msg = """
<a href='https://t.me/paycomeback'>⚠️</a> <b>Database Connection Failed</b>
<pre>⊀ Error: Unable to connect to database</pre>
<a href='https://t.me/paycomeback'>ℭ</a> <b>Action Required:</b> Please contact support
<a href='https://t.me/paycomeback'>⌬</a> <b>Support:</b> <a href='https://t.me/TERAHIBAAP'>papa</a>
"""
        await safe_send_message(context, chat_id, error_msg, parse_mode=ParseMode.HTML)
        return

    db_username, db_joined_date, db_tier, db_credits = db_user_data

    current_credits = get_user_credits(user_id)
    if current_credits == float('inf'):
        credits_display = "Infinite😎"
    else:
        credits_display = str(db_credits)

    formatted_joined_date = format_indian_datetime(db_joined_date)
    display_username = f"@{html.escape(db_username)}" if db_username else "None"
    escaped_first_name = html.escape(user.first_name)

    caption = f"""
<pre>⊀ 𝑺𝒕𝒂𝒕𝒖𝒔: 𝐀𝐜𝐭𝐢𝐯𝐞 ✅</pre>

<a href='https://t.me/paycomeback'>⊀</a> <b>𝐈𝐃</b> ↬ <code>{user_id}</code>
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐔𝐬𝐞𝐫</b> ↬ {display_username}
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐌𝒂𝒏𝒆</b> ↬ <a href='tg://user?id={user_id}'>{escaped_first_name}</a> <code>[{html.escape(db_tier)}]</code>
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐂𝐫𝐞𝐝𝐢𝐭𝐬</b> ↬ <code>{credits_display}</code>
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐉𝒐𝒏𝒆𝒅</b> ↬ <code>{formatted_joined_date}</code>
<a href='https://t.me/paycomeback'>⌬</a> <b>𝐃𝐞𝐯</b> ↬ <a href='https://t.me/TERAHIBAAP'>papa</a>"""

    try:
        image_url = "https://i.ibb.co/9kQbF5T3/5028670151544474400.jpg"
        import requests
        try:
            response = requests.head(image_url, timeout=5)
            if response.status_code != 200:
                image_url = "https://i.ibb.co/9kQbF5T3/5028670151544474400.jpg"
        except:
            image_url = "https://i.ibb.co/9kQbF5T3/5028670151544474400.jpg"

        await safe_send_photo(
            context=context, chat_id=chat_id, photo=image_url,
            caption=caption.strip(), parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Gates", callback_data="menu_gates"),
                 InlineKeyboardButton("Pricing", callback_data="menu_pricing")],
                [InlineKeyboardButton("Group", url="https://t.me/paycomeback"),
                 InlineKeyboardButton("Updates", url="https://t.me/paycomeback")],
                [InlineKeyboardButton("Dev", url="https://t.me/TERAHIBAAP"),
                 InlineKeyboardButton("Support", url="https://t.me/TERAHIBAAP")]
            ]))
    except Exception as e:
        fallback_msg = f"""
<a href='https://t.me/paycomeback'>⚠️</a> <b>Profile Display Issue</b>
<pre>⊀ Error: Unable to load profile image</pre>
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐈𝐃</b> ↬ <code>{user_id}</code>
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐔𝐬𝐞𝐫</b> ↬ {display_username}
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐌𝒂𝒏𝒆</b> ↬ <a href='tg://user?id={user_id}'>{escaped_first_name}</a> <code>[{html.escape(db_tier)}]</code>
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐂𝐫𝐞𝐝𝐢𝐭𝐬</b> ↬ <code>{credits_display}</code>
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐉𝒐𝒏𝒆𝒅</b> ↬ <code>{formatted_joined_date}</code>
<a href='https://t.me/paycomeback'>⌬</a> <b>𝐃𝐞𝐯</b> ↬ <a href='https://t.me/TERAHIBAAP'>papa</a>
"""
        await safe_send_message(context, chat_id, fallback_msg, parse_mode=ParseMode.HTML)

# ==============================
# ADMIN PANEL
# ==============================
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        await update.message.reply_text("<b>⛔ Access Denied.</b>", parse_mode=ParseMode.HTML)
        return
    text = "<b>🛠️ ADMIN PANEL</b>\n━━━━━━━━━━━━━━━━\n<i>Manage users, plans, stats & bot.</i>\n━━━━━━━━━━━━━━━━"
    kb = [
        [InlineKeyboardButton("👥 User Stats", callback_data="ap_stats"),
         InlineKeyboardButton("📋 All Users", callback_data="ap_users")],
        [InlineKeyboardButton("🎫 Give Plan", callback_data="ap_giveplan"),
         InlineKeyboardButton("❌ Remove Plan", callback_data="ap_removeplan")],
        [InlineKeyboardButton("💰 Add Credits", callback_data="ap_addcreds"),
         InlineKeyboardButton("💸 Remove Credits", callback_data="ap_removecreds")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="ap_broadcast"),
         InlineKeyboardButton("🔍 Lookup User", callback_data="ap_lookup")],
        [InlineKeyboardButton("🚫 Ban User", callback_data="ap_ban"),
         InlineKeyboardButton("✅ Unban User", callback_data="ap_unban")],
        [InlineKeyboardButton("📊 Bot Stats", callback_data="ap_botstats")]
    ]
    await update.message.reply_text(text, parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(kb))


def _ap_main_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👥 User Stats", callback_data="ap_stats"),
         InlineKeyboardButton("📋 All Users", callback_data="ap_users")],
        [InlineKeyboardButton("🎫 Give Plan", callback_data="ap_giveplan"),
         InlineKeyboardButton("❌ Remove Plan", callback_data="ap_removeplan")],
        [InlineKeyboardButton("💰 Add Credits", callback_data="ap_addcreds"),
         InlineKeyboardButton("💸 Remove Credits", callback_data="ap_removecreds")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="ap_broadcast"),
         InlineKeyboardButton("🔍 Lookup User", callback_data="ap_lookup")],
        [InlineKeyboardButton("🚫 Ban User", callback_data="ap_ban"),
         InlineKeyboardButton("✅ Unban User", callback_data="ap_unban")],
        [InlineKeyboardButton("📊 Bot Stats", callback_data="ap_botstats")]
    ])

def _ap_db_conn():
    import psycopg2
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "cardxchk"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASS", ""))


async def handle_admin_callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    if user_id != ADMIN_ID:
        await query.answer("⛔ Not your panel!", show_alert=True)
        return
    await query.answer()
    data = query.data
    chat_id = query.message.chat_id
    message_id = query.message.message_id
    loop = asyncio.get_running_loop()
    bk = [[InlineKeyboardButton("🔙 Back", callback_data="ap_back")]]

    # ── BACK / CANCEL ──
    if data in ("ap_back", "ap_cancel_state"):
        context.user_data.pop("ap_state", None)
        await safe_edit_message(context, chat_id, message_id,
            text="<b>🛠️ ADMIN PANEL</b>\n━━━━━━━━━━━━━━━━\n<i>Manage users, plans, stats & bot.</i>\n━━━━━━━━━━━━━━━━",
            parse_mode=ParseMode.HTML, reply_markup=_ap_main_kb())

    # ── BOT STATS ──
    elif data == "ap_botstats":
        def q():
            conn = _ap_db_conn(); cur = conn.cursor()
            def cnt(w): cur.execute(f"SELECT COUNT(*) FROM users {w}"); return cur.fetchone()[0]
            r = (cnt(""), cnt("WHERE tier NOT IN ('Free','Banned')"),
                 cnt("WHERE tier='Free'"), cnt("WHERE tier='Core'"),
                 cnt("WHERE tier='Elite'"), cnt("WHERE tier='Root'"),
                 cnt("WHERE tier='X-Access'"), cnt("WHERE tier='Banned'"))
            cur.close(); conn.close(); return r
        try:
            total,paid,free,core,elite,root,xa,banned = await loop.run_in_executor(executor, q)
            txt = (f"<b>📊 BOT STATISTICS</b>\n━━━━━━━━━━━━━━━━\n"
                   f"<b>Total ↬</b> <code>{total}</code>\n<b>Paid ↬</b> <code>{paid}</code>\n"
                   f"<b>Free ↬</b> <code>{free}</code>\n<b>Banned ↬</b> <code>{banned}</code>\n"
                   f"━━━━━━━━━━━━━━━━\n"
                   f"<b>Core ↬</b> <code>{core}</code>\n<b>Elite ↬</b> <code>{elite}</code>\n"
                   f"<b>Root ↬</b> <code>{root}</code>\n<b>X-Access ↬</b> <code>{xa}</code>\n━━━━━━━━━━━━━━━━")
        except Exception as e:
            txt = f"<b>❌ DB Error:</b> <code>{e}</code>"
        await safe_edit_message(context, chat_id, message_id, text=txt,
            parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(bk))

    # ── USER STATS ──
    elif data == "ap_stats":
        def q():
            conn = _ap_db_conn(); cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM users"); total = cur.fetchone()[0]
            cur.execute("SELECT user_id,username,tier FROM users ORDER BY joined_date DESC LIMIT 5")
            recent = cur.fetchall(); cur.close(); conn.close(); return total, recent
        try:
            total, recent = await loop.run_in_executor(executor, q)
            rec = "".join(f"  <code>{u}</code> {'@'+n if n else 'None'} [{t}]\n" for u,n,t in recent)
            txt = f"<b>👥 USER STATS</b>\n━━━━━━━━━━━━━━━━\n<b>Total ↬</b> <code>{total}</code>\n━━━━━━━━━━━━━━━━\n<b>Recent Joins:</b>\n{rec}"
        except Exception as e:
            txt = f"<b>❌ DB Error:</b> <code>{e}</code>"
        await safe_edit_message(context, chat_id, message_id, text=txt,
            parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(bk))

    # ── ALL USERS ──
    elif data == "ap_users":
        def q():
            conn = _ap_db_conn(); cur = conn.cursor()
            cur.execute("SELECT user_id,username,tier FROM users ORDER BY joined_date DESC LIMIT 20")
            rows = cur.fetchall(); cur.close(); conn.close(); return rows
        try:
            rows = await loop.run_in_executor(executor, q)
            lines = "".join(f"<code>{u}</code> | {'@'+n if n else 'None'} | <b>{t}</b>\n" for u,n,t in rows)
            txt = f"<b>📋 ALL USERS (last 20)</b>\n━━━━━━━━━━━━━━━━\n{lines}"
        except Exception as e:
            txt = f"<b>❌ DB Error:</b> <code>{e}</code>"
        await safe_edit_message(context, chat_id, message_id, text=txt,
            parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(bk))

    # ── ACTION PROMPTS ──
    elif data in ("ap_giveplan","ap_removeplan","ap_addcreds","ap_removecreds",
                  "ap_broadcast","ap_lookup","ap_ban","ap_unban"):
        context.user_data["ap_state"] = data.replace("ap_","")
        prompts = {
            "ap_giveplan":    ("🎫 GIVE PLAN",     "Format: <code>USER_ID PLAN DAYS</code>\nPlans: Core, Elite, Root, X-Access\nExample: <code>123456789 Elite 15</code>"),
            "ap_removeplan":  ("❌ REMOVE PLAN",   "User ID bhejo:\n<code>USER_ID</code>"),
            "ap_addcreds":    ("💰 ADD CREDITS",   "Format: <code>USER_ID AMOUNT</code>\nExample: <code>123456789 500</code>"),
            "ap_removecreds": ("💸 REMOVE CREDITS","Format: <code>USER_ID AMOUNT</code>\nExample: <code>123456789 100</code>"),
            "ap_broadcast":   ("📢 BROADCAST",     "Apna message bhejo — sabko jaayega.\nSupports: Text, Photo, Video"),
            "ap_lookup":      ("🔍 LOOKUP USER",   "User ID bhejo:\n<code>USER_ID</code>"),
            "ap_ban":         ("🚫 BAN USER",      "User ID bhejo ban karne ke liye:\n<code>USER_ID</code>"),
            "ap_unban":       ("✅ UNBAN USER",    "User ID bhejo unban karne ke liye:\n<code>USER_ID</code>"),
        }
        title, body = prompts[data]
        txt = f"<b>{title}</b>\n━━━━━━━━━━━━━━━━\n{body}\n━━━━━━━━━━━━━━━━"
        kb = [[InlineKeyboardButton("🔙 Cancel", callback_data="ap_cancel_state")]]
        await safe_edit_message(context, chat_id, message_id, text=txt,
            parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))


async def handle_admin_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        return
    state = context.user_data.get("ap_state")
    if not state:
        return

    from datetime import timedelta
    text_input = (update.message.text or "").strip()
    parts = text_input.split()
    loop = asyncio.get_running_loop()

    async def reply(msg):
        await update.message.reply_text(msg, parse_mode=ParseMode.HTML)

    if state == "giveplan":
        if len(parts) < 3:
            await reply("<b>❌ Format: <code>USER_ID PLAN DAYS</code></b>"); return
        try:
            tid, plan, days = int(parts[0]), parts[1].capitalize(), int(parts[2])
            expiry = datetime.utcnow() + timedelta(days=days)
            def do():
                conn = _ap_db_conn(); cur = conn.cursor()
                cur.execute("UPDATE users SET tier=%s,plan_expiry=%s,credits=999999 WHERE user_id=%s",
                            (plan, expiry, tid))
                conn.commit(); aff = cur.rowcount; cur.close(); conn.close(); return aff
            aff = await loop.run_in_executor(executor, do)
            if aff:
                await reply(f"<b>✅ Done!</b> User <code>{tid}</code> → <b>{plan}</b> ({days} din)")
                try: await context.bot.send_message(tid, f"<b>🎉 Plan Activated!</b>\n<b>{plan}</b> plan {days} din ke liye active ho gaya.", parse_mode=ParseMode.HTML)
                except: pass
            else:
                await reply(f"<b>❌ User <code>{tid}</code> nahi mila.</b>")
        except Exception as e:
            await reply(f"<b>❌ Error:</b> <code>{e}</code>")

    elif state == "removeplan":
        try:
            tid = int(parts[0])
            def do():
                conn = _ap_db_conn(); cur = conn.cursor()
                cur.execute("UPDATE users SET tier='Free',plan_expiry=NULL,credits=0 WHERE user_id=%s",(tid,))
                conn.commit(); aff = cur.rowcount; cur.close(); conn.close(); return aff
            aff = await loop.run_in_executor(executor, do)
            await reply(f"<b>✅ Done!</b> User <code>{tid}</code> ka plan remove ho gaya." if aff else f"<b>❌ User <code>{tid}</code> nahi mila.</b>")
        except Exception as e:
            await reply(f"<b>❌ Error:</b> <code>{e}</code>")

    elif state == "addcreds":
        if len(parts) < 2:
            await reply("<b>❌ Format: <code>USER_ID AMOUNT</code></b>"); return
        try:
            tid, amt = int(parts[0]), int(parts[1])
            def do():
                conn = _ap_db_conn(); cur = conn.cursor()
                cur.execute("UPDATE users SET credits=credits+%s WHERE user_id=%s",(amt,tid))
                conn.commit(); aff = cur.rowcount; cur.close(); conn.close(); return aff
            aff = await loop.run_in_executor(executor, do)
            await reply(f"<b>✅ Done!</b> <code>{tid}</code> → +<b>{amt}</b> credits." if aff else f"<b>❌ User <code>{tid}</code> nahi mila.</b>")
        except Exception as e:
            await reply(f"<b>❌ Error:</b> <code>{e}</code>")

    elif state == "removecreds":
        if len(parts) < 2:
            await reply("<b>❌ Format: <code>USER_ID AMOUNT</code></b>"); return
        try:
            tid, amt = int(parts[0]), int(parts[1])
            def do():
                conn = _ap_db_conn(); cur = conn.cursor()
                cur.execute("UPDATE users SET credits=GREATEST(0,credits-%s) WHERE user_id=%s",(amt,tid))
                conn.commit(); aff = cur.rowcount; cur.close(); conn.close(); return aff
            aff = await loop.run_in_executor(executor, do)
            await reply(f"<b>✅ Done!</b> <code>{tid}</code> → -<b>{amt}</b> credits." if aff else f"<b>❌ User <code>{tid}</code> nahi mila.</b>")
        except Exception as e:
            await reply(f"<b>❌ Error:</b> <code>{e}</code>")

    elif state == "lookup":
        try:
            tid = int(parts[0])
            def do():
                conn = _ap_db_conn(); cur = conn.cursor()
                cur.execute("SELECT user_id,username,tier,credits,joined_date,plan_expiry FROM users WHERE user_id=%s",(tid,))
                row = cur.fetchone(); cur.close(); conn.close(); return row
            row = await loop.run_in_executor(executor, do)
            if row:
                uid,uname,tier,creds,joined,expiry = row
                await reply(f"<b>🔍 USER LOOKUP</b>\n━━━━━━━━━━━━━━━━\n"
                            f"<b>ID ↬</b> <code>{uid}</code>\n"
                            f"<b>Username ↬</b> {'@'+uname if uname else 'None'}\n"
                            f"<b>Tier ↬</b> <code>{tier}</code>\n"
                            f"<b>Credits ↬</b> <code>{creds}</code>\n"
                            f"<b>Joined ↬</b> <code>{joined}</code>\n"
                            f"<b>Expiry ↬</b> <code>{expiry or 'N/A'}</code>\n━━━━━━━━━━━━━━━━")
            else:
                await reply(f"<b>❌ User <code>{tid}</code> nahi mila.</b>")
        except Exception as e:
            await reply(f"<b>❌ Error:</b> <code>{e}</code>")

    elif state == "ban":
        try:
            tid = int(parts[0])
            def do():
                conn = _ap_db_conn(); cur = conn.cursor()
                cur.execute("UPDATE users SET tier='Banned',credits=0 WHERE user_id=%s",(tid,))
                conn.commit(); aff = cur.rowcount; cur.close(); conn.close(); return aff
            aff = await loop.run_in_executor(executor, do)
            if aff:
                await reply(f"<b>🚫 Done!</b> User <code>{tid}</code> ban ho gaya.")
                try: await context.bot.send_message(tid, "<b>🚫 Tumhara account ban ho gaya hai.</b>", parse_mode=ParseMode.HTML)
                except: pass
            else:
                await reply(f"<b>❌ User <code>{tid}</code> nahi mila.</b>")
        except Exception as e:
            await reply(f"<b>❌ Error:</b> <code>{e}</code>")

    elif state == "unban":
        try:
            tid = int(parts[0])
            def do():
                conn = _ap_db_conn(); cur = conn.cursor()
                cur.execute("UPDATE users SET tier='Free',credits=10 WHERE user_id=%s AND tier='Banned'",(tid,))
                conn.commit(); aff = cur.rowcount; cur.close(); conn.close(); return aff
            aff = await loop.run_in_executor(executor, do)
            if aff:
                await reply(f"<b>✅ Done!</b> User <code>{tid}</code> unban ho gaya.")
                try: await context.bot.send_message(tid, "<b>✅ Tumhara account unban ho gaya hai.</b>", parse_mode=ParseMode.HTML)
                except: pass
            else:
                await reply(f"<b>❌ User <code>{tid}</code> ban nahi tha ya mila nahi.</b>")
        except Exception as e:
            await reply(f"<b>❌ Error:</b> <code>{e}</code>")

    elif state == "broadcast":
        def get_ids():
            conn = _ap_db_conn(); cur = conn.cursor()
            cur.execute("SELECT user_id FROM users WHERE tier != 'Banned'")
            ids = [r[0] for r in cur.fetchall()]; cur.close(); conn.close(); return ids
        ids = await loop.run_in_executor(executor, get_ids)
        sent = failed = 0
        status_msg = await update.message.reply_text(
            f"<b>📢 Broadcasting...</b>\n<code>0/{len(ids)}</code>", parse_mode=ParseMode.HTML)
        for uid in ids:
            try:
                if update.message.photo:
                    await context.bot.send_photo(uid, update.message.photo[-1].file_id,
                        caption=update.message.caption or "", parse_mode=ParseMode.HTML)
                elif update.message.video:
                    await context.bot.send_video(uid, update.message.video.file_id,
                        caption=update.message.caption or "", parse_mode=ParseMode.HTML)
                else:
                    await context.bot.send_message(uid, update.message.text or "", parse_mode=ParseMode.HTML)
                sent += 1
            except: failed += 1
            if (sent+failed) % 25 == 0:
                try:
                    await context.bot.edit_message_text(
                        chat_id=status_msg.chat_id, message_id=status_msg.message_id,
                        text=f"<b>📢 Broadcasting...</b>\n<code>{sent+failed}/{len(ids)}</code>",
                        parse_mode=ParseMode.HTML)
                except: pass
            await asyncio.sleep(0.05)
        await context.bot.edit_message_text(
            chat_id=status_msg.chat_id, message_id=status_msg.message_id,
            text=f"<b>✅ Broadcast Done!</b>\n<b>Sent ↬</b> <code>{sent}</code>\n<b>Failed ↬</b> <code>{failed}</code>",
            parse_mode=ParseMode.HTML)

    context.user_data.pop("ap_state", None)


# ==============================
# CALLBACK HANDLER
# ==============================
async def handle_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    chat_id = query.message.chat_id
    message_id = query.message.message_id
    await safe_answer_callback_query(query)

    photo = query.message.photo[-1] if query.message.photo else None
    photo_file_id = photo.file_id if photo else None

    if data == "menu_gates":
        kb = [
            [InlineKeyboardButton("Auth", callback_data="auth_menu"),
             InlineKeyboardButton("Charge", callback_data="charge_menu")],
            [InlineKeyboardButton("Mass Gates", callback_data="mass_gates_menu")],
            [InlineKeyboardButton("Back", callback_data="back_main")]
        ]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id,
                        caption="<b>⚡ Choose your gateway mode:</b>", parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text="<b>⚡ Choose your gateway mode:</b>",
                    parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "mass_gates_menu":
        text = """
<b>⚡ MASS GATES STATUS</b>
━━━━━━━━━━━━━━━━
<b><i>Gate ↬</i></b> <i>Mass Stripe Auth</i>
<b><i>Command ↬</i></b> <i>/mau</i>
<b><i>Status ↬</i></b> <i>Online ✅</i>
━━━━━━━━━━━━━━━━
<b><i>Gate ↬</i></b> <i>Shopify Random</i>
<b><i>Command ↬</i></b> <i>/msh</i>
<b><i>Status ↬</i></b> <i>Online ✅</i>
━━━━━━━━━━━━━━━━
"""
        kb = [[InlineKeyboardButton("Back", callback_data="menu_gates")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "mass_auth_menu":
        text = """
━━━━━━━━━━━━━━━━
<b><i>Gate ↬</i></b> <i>Mass Stripe Auth</i>
<b><i>Command ↬</i></b> <i>/mtxt</i>
<b><i>Status ↬</i></b> <i>Online ✅</i>
━━━━━━━━━━━━━━━━
"""
        kb = [[InlineKeyboardButton("Back", callback_data="mass_gates_menu")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "mass_charge_menu":
        kb = [
            [InlineKeyboardButton("Shopify", callback_data="mass_charge_shopify"),
             InlineKeyboardButton("Paypal", callback_data="mass_charge_paypal")],
            [InlineKeyboardButton("SK Based", callback_data="mass_charge_sk")],
            [InlineKeyboardButton("Back", callback_data="mass_gates_menu")]
        ]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id,
                        caption="<b>⚡ Choose mass charge gateway:</b>", parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text="<b>⚡ Choose mass charge gateway:</b>",
                    parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "mass_charge_shopify":
        text = "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>Shopify Random</i>\n<b><i>Command ↬</i></b> <i>/msh</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n━━━━━━━━━━━━━━━━"
        kb = [[InlineKeyboardButton("Back", callback_data="mass_charge_menu")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "mass_charge_sk":
        text = "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>SK Based 1$</i>\n<b><i>Command ↬</i></b> <i>/msk</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n━━━━━━━━━━━━━━━━"
        kb = [[InlineKeyboardButton("Back", callback_data="mass_charge_menu")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "charge_menu":
        kb = [
            [InlineKeyboardButton("Stripe", callback_data="charge_stripe"),
             InlineKeyboardButton("Paypal", callback_data="charge_paypal")],
            [InlineKeyboardButton("PayU", callback_data="charge_payu"),
             InlineKeyboardButton("Razorpay", callback_data="charge_razorpay")],
            [InlineKeyboardButton("Shopify", callback_data="charge_shopify"),
             InlineKeyboardButton("PayFast", callback_data="charge_payfast")],
            [InlineKeyboardButton("Back", callback_data="menu_gates")]
        ]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id,
                        caption="<b>⚡ Choose charge gateway:</b>", parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text="<b>⚡ Choose charge gateway:</b>",
                    parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "charge_stripe":
        text = "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>Stripe 0.50$</i>\n<b><i>Command ↬</i></b> <i>/st</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n━━━━━━━━━━━━━━━━"
        kb = [[InlineKeyboardButton("Back", callback_data="charge_menu")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "charge_paypal":
        text = ("━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>Paypal 1$</i>\n<b><i>Command ↬</i></b> <i>/pp</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n"
                "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>Paypal 0.10$</i>\n<b><i>Command ↬</i></b> <i>/p1</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n"
                "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>Paypal 5$ CVV</i>\n<b><i>Command ↬</i></b> <i>/pv</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n━━━━━━━━━━━━━━━━")
        kb = [[InlineKeyboardButton("Back", callback_data="charge_menu")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "charge_payu":
        text = ("━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>PayU 0.29$</i>\n<b><i>Command ↬</i></b> <i>/py</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n"
                "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>PayU 1€</i>\n<b><i>Command ↬</i></b> <i>/pu</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n━━━━━━━━━━━━━━━━")
        kb = [[InlineKeyboardButton("Back", callback_data="charge_menu")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "charge_razorpay":
        text = "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>Razorpay 1₹</i>\n<b><i>Command ↬</i></b> <i>/rz</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n━━━━━━━━━━━━━━━━"
        kb = [[InlineKeyboardButton("Back", callback_data="charge_menu")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "charge_shopify":
        text = "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>Shopify 0.98$</i>\n<b><i>Command ↬</i></b> <i>/sh</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n━━━━━━━━━━━━━━━━"
        kb = [[InlineKeyboardButton("Back", callback_data="charge_menu")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "charge_payfast":
        text = "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>PayFast 0.30$</i>\n<b><i>Command ↬</i></b> <i>/pf</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n━━━━━━━━━━━━━━━━"
        kb = [[InlineKeyboardButton("Back", callback_data="charge_menu")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "auth_menu":
        text = ("<b><i>Gate ↬</i></b> <i>Braintree Auth</i>\n<b><i>Command ↬</i></b> <i>/chk</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n"
                "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>Stripe Auth</i>\n<b><i>Command ↬</i></b> <i>/au</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n"
                "━━━━━━━━━━━━━━━━\n<b><i>Gate ↬</i></b> <i>3DS Lookup</i>\n<b><i>Command ↬</i></b> <i>/vbv</i>\n<b><i>Status ↬</i></b> <i>Online ✅</i>\n━━━━━━━━━━━━━━━━")
        kb = [[InlineKeyboardButton("Back", callback_data="menu_gates")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "menu_pricing":
        text = """
<b>⚡ Available Access Plans</b>
━━━━━━━━━━━━━━━━━━
<pre>𝑪𝒐𝒓𝒆 𝑨𝒄𝒄𝒆𝒔🛠️</pre>
<b>Duration ↬</b> <i>7 days</i>
<b>Price ↬</b> <i>8$</i>
<b>Credits ↬</b> <i>Unlimited until plan ends</i>
━━━━━━━━━━━━━━━━━━
<pre>𝑬𝒍𝒊𝒕𝒆 𝑨𝒄𝒄𝒆𝒔⭐</pre>
<b>Duration ↬</b> <i>15 days</i>
<b>Price ↬</b> <i>14$</i>
<b>Credits ↬</b> <i>Unlimited until plan ends</i>
━━━━━━━━━━━━━━━━━━
<pre>𝑹𝒐𝒐𝒕 𝑨𝒄𝒄𝒆𝒔👑</pre>
<b>Duration ↬</b> <i>30 days</i>
<b>Price ↬</b> <i>25$</i>
<b>Credits ↬</b> <i>Unlimited until plan ends</i>
━━━━━━━━━━━━━━━━━━
<pre>𝑿-𝑨𝒄𝒄𝒆𝒔👑</pre>
<b>Duration ↬</b> <i>90 days</i>
<b>Price ↬</b> <i>60$</i>
<b>Credits ↬</b> <i>Unlimited until plan ends</i>
━━━━━━━━━━━━━━━━━━
"""
        kb = [
            [InlineKeyboardButton("Buy Now", callback_data="buy_now")],
            [InlineKeyboardButton("Back", callback_data="back_main")]
        ]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "buy_now":
        text = """
<b>💳 Payment Options</b>
━━━━━━━━━━━━━━━━━━
<b>USDT (BEP20)</b>
<code>0x0a7961b6a421053e2f3e2d8deb8c25b65d0b8bf7</code>
━━━━━━━━━━━━━━━━━━
<b>USDT (TRC20)</b>
<code>THWyGchAMFNSHX8w7Cn2orMahknF6aHPfk</code>
━━━━━━━━━━━━━━━━━━
<b>BITCOIN (BTC)</b>
<code>163E7AR2dxsudeywL4G3FFR9Ztzb2z3VTM</code>
━━━━━━━━━━━━━━━━━━
<b>SOLANA (SQL)</b>
<code>FkieNMuLoQdCjsdv38JRGVy1F5UnDAmVhQBNmEsSQQdF</code>
━━━━━━━━━━━━━━━━━━
<b>BINANCE ID</b>
<code>1212231800</code>
━━━━━━━━━━━━━━━━━━
<b>⚠️ After payment, contact admin</b>
<a href="https://t.me/TERAHIBAAP">@TERAHIBAAP</a>
"""
        kb = [[InlineKeyboardButton("Back", callback_data="menu_pricing")]]
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id, caption=text, parse_mode=ParseMode.HTML),
                    reply_markup=InlineKeyboardMarkup(kb))
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=text, parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(kb))
        except BadRequest as e:
            if "Message is not modified" not in str(e): raise

    elif data == "back_main":
        user = update.effective_user
        user_id = user.id
        username = user.username if user.username else ""
        first_name = user.first_name or "User"
        message_text = query.message.caption or query.message.text or ""

        try:
            tier_match = re.search(r'\[([^\]]+)\]', message_text)
            db_tier = tier_match.group(1) if tier_match else "Free"
            credits_match = re.search(r'<code>([^<]+)</code>',
                message_text.split("𝐂𝐫𝐞𝐝𝐢𝐭𝐬")[1].split("𝐉𝒐𝒏𝒆𝒅")[0]
                if "𝐂𝐫𝐞𝐝𝐢𝐭𝐬" in message_text else "")
            credits_display = credits_match.group(1) if credits_match else "0"
            joined_match = re.search(r'<code>([^<]+)</code>',
                message_text.split("𝐉𝒐𝒏𝒆𝒅")[1].split("𝐃𝐞𝐯")[0]
                if "𝐉𝒐𝒏𝒆𝒅" in message_text else "")
            formatted_joined_date = joined_match.group(1) if joined_match else format_indian_datetime(datetime.now())
            display_username = f"@{username}" if username else "None"
        except Exception:
            loop = asyncio.get_running_loop()
            db_user_data = await loop.run_in_executor(executor, get_or_create_user, user_id, username or None)
            if not db_user_data:
                await safe_edit_message(context, chat_id, message_id,
                    text="<b>❌ Database error. Try /start again.</b>", parse_mode=ParseMode.HTML)
                return
            db_username, db_joined_date, db_tier, db_credits = db_user_data
            current_credits = get_user_credits(user_id)
            credits_display = "Infinite😎" if current_credits == float('inf') else str(db_credits)
            formatted_joined_date = format_indian_datetime(db_joined_date)
            display_username = f"@{db_username}" if db_username else "None"

        caption = f"""
<pre>⊀ 𝑺𝒕𝒂𝒕𝒖𝒔: 𝐀𝐜𝐭𝐢𝐯𝐞 ✅</pre>

<a href='https://t.me/paycomeback'>⊀</a> <b>𝐈𝐃</b> ↬ <code>{user_id}</code>
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐔𝐬𝐞𝐫</b> ↬ {display_username}
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐌𝒂𝒏𝒈</b> ↬ <a href='tg://user?id={user_id}'>{first_name}</a> <code>[{db_tier}]</code>
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐂𝒓𝒆𝒅𝒊𝒕𝒔</b> ↬ <code>{credits_display}</code>
<a href='https://t.me/paycomeback'>⊀</a> <b>𝐉𝒐𝒏𝒆𝒅</b> ↬ <code>{formatted_joined_date}</code>
<a href='https://t.me/paycomeback'>⌬</a> <b>𝐃𝐞𝐯</b> ↬ <a href='https://t.me/TERAHIBAAP'>papa</a>"""

        main_kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("Gates", callback_data="menu_gates"),
             InlineKeyboardButton("Pricing", callback_data="menu_pricing")],
            [InlineKeyboardButton("Group", url="https://t.me/paycomeback"),
             InlineKeyboardButton("Updates", url="https://t.me/paycomeback")],
            [InlineKeyboardButton("Dev", url="https://t.me/TERAHIBAAP"),
             InlineKeyboardButton("Support", url="https://t.me/TERAHIBAAP")]
        ])
        try:
            if photo_file_id:
                await safe_edit_message_media(context, chat_id, message_id,
                    media=InputMediaPhoto(media=photo_file_id,
                        caption=caption.strip(), parse_mode=ParseMode.HTML),
                    reply_markup=main_kb)
            else:
                await safe_edit_message(context, chat_id, message_id,
                    text=caption.strip(), parse_mode=ParseMode.HTML, reply_markup=main_kb)
        except Exception as e:
            logging.error(f"Error updating profile: {e}")
            await safe_edit_message(context, chat_id, message_id,
                text=f"<b>⚠️ Error:</b> <code>{e}</code>", parse_mode=ParseMode.HTML)


# ==============================
# MAIN BOT LAUNCHER
# ==============================
def main():
    global executor
    executor = ThreadPoolExecutor(max_workers=4)

    if not create_connection_pool():
        logging.error("❌ Failed to connect DB.")
        return
    setup_database()

    from dotenv import load_dotenv
    load_dotenv()
    TOKEN = os.getenv("BOT_TOKEN")
    if not TOKEN:
        print("❌ BOT_TOKEN not found in .env file!")
        exit(1)

    app = Application.builder().token(TOKEN).build()
    app.post_init = on_startup
    app.post_shutdown = on_shutdown

    # ── CORE COMMANDS ──
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_panel))

    # ── WRAPPED COMMANDS (no force_join) ──
    async def wrapped_pv(u, c): return await handle_pv_command(u, c)
    async def wrapped_mau(u, c): return await handle_mau_command(u, c)
    async def wrapped_au(u, c): return await handle_au_command(u, c)
    async def wrapped_py(u, c): return await handle_py_command(u, c)
    async def wrapped_pf(u, c): return await handle_pf_command(u, c)
    async def wrapped_scr(u, c): return await handle_scr_command(u, c)
    async def wrapped_rz(u, c): return await handle_rz_command(u, c)
    async def wrapped_sh(u, c): return await handle_sh_command(u, c)
    async def wrapped_chk(u, c): return await handle_chk_command(u, c)
    async def wrapped_gate(u, c): return await handle_gate_command(u, c)
    async def wrapped_msh(u, c): return await handle_msh_command(u, c)
    async def wrapped_vbv(u, c): return await handle_vbv_command(u, c)
    async def wrapped_st(u, c): return await handle_st_command(u, c)
    async def wrapped_pp(u, c): return await handle_pp_command(u, c)
    async def wrapped_p1(u, c): return await handle_p1_command(u, c)
    async def wrapped_credits(u, c): return await handle_credits_command(u, c)
    async def wrapped_gen(u, c): return await handle_gen_command(u, c)
    async def wrapped_proxy(u, c): return await handle_proxy_command(u, c)
    async def wrapped_rproxy(u, c): return await handle_rproxy_command(u, c)
    async def wrapped_myproxy(u, c): return await handle_myproxy_command(u, c)
    async def wrapped_status(u, c): return await status_command(u, c)
    async def wrapped_gplan1(u, c): return await handle_gplan1(u, c)
    async def wrapped_gplan2(u, c): return await handle_gplan2(u, c)
    async def wrapped_gplan3(u, c): return await handle_gplan3(u, c)
    async def wrapped_gplan4(u, c): return await handle_gplan4(u, c)
    async def wrapped_claim(u, c): return await handle_claim(u, c)
    async def wrapped_gcodes(u, c): return await handle_gcodes(u, c)

    app.add_handler(CommandHandler("pv", wrapped_pv))
    app.add_handler(CommandHandler("mau", wrapped_mau))
    app.add_handler(CommandHandler("au", wrapped_au))
    app.add_handler(CommandHandler("py", wrapped_py))
    app.add_handler(CommandHandler("pf", wrapped_pf))
    app.add_handler(CommandHandler("scr", wrapped_scr))
    app.add_handler(CommandHandler("rz", wrapped_rz))
    app.add_handler(CommandHandler("sh", wrapped_sh))
    app.add_handler(CommandHandler("chk", wrapped_chk))
    app.add_handler(CommandHandler("gate", wrapped_gate))
    app.add_handler(CommandHandler("msh", wrapped_msh))
    app.add_handler(CommandHandler("vbv", wrapped_vbv))
    app.add_handler(CommandHandler("broad", broad))
    app.add_handler(CommandHandler("gplan1", wrapped_gplan1))
    app.add_handler(CommandHandler("gplan2", wrapped_gplan2))
    app.add_handler(CommandHandler("gplan3", wrapped_gplan3))
    app.add_handler(CommandHandler("gplan4", wrapped_gplan4))
    app.add_handler(CommandHandler("claim", wrapped_claim))
    app.add_handler(CommandHandler("gcodes", wrapped_gcodes))
    app.add_handler(CommandHandler("st", wrapped_st))
    app.add_handler(CommandHandler("pp", wrapped_pp))
    app.add_handler(CommandHandler("p1", wrapped_p1))
    app.add_handler(CommandHandler("credits", wrapped_credits))
    app.add_handler(CommandHandler("gen", wrapped_gen))
    app.add_handler(CommandHandler("proxy", wrapped_proxy))
    app.add_handler(CommandHandler("rproxy", wrapped_rproxy))
    app.add_handler(CommandHandler("myproxy", wrapped_myproxy))
    app.add_handler(CommandHandler("status", wrapped_status))

    from stop import handle_stop_command
    app.add_handler(CommandHandler("stop", handle_stop_command))

    # ── PLAN COMMANDS ──
    from plans import (handle_plan1, handle_plan2, handle_plan3, handle_plan4,
                       handle_rplan, handle_planall, handle_decreds)

    async def wrapped_plan1(u, c): return await handle_plan1(u, c)
    async def wrapped_plan2(u, c): return await handle_plan2(u, c)
    async def wrapped_plan3(u, c): return await handle_plan3(u, c)
    async def wrapped_plan4(u, c): return await handle_plan4(u, c)
    async def wrapped_rplan(u, c): return await handle_rplan(u, c)
    async def wrapped_planall(u, c): return await handle_planall(u, c)
    async def wrapped_decreds(u, c): return await handle_decreds(u, c)

    app.add_handler(CommandHandler("plan1", wrapped_plan1))
    app.add_handler(CommandHandler("plan2", wrapped_plan2))
    app.add_handler(CommandHandler("plan3", wrapped_plan3))
    app.add_handler(CommandHandler("plan4", wrapped_plan4))
    app.add_handler(CommandHandler("rplan", wrapped_rplan))
    app.add_handler(CommandHandler("planall", wrapped_planall))
    app.add_handler(CommandHandler("decreds", wrapped_decreds))

    # ── CMDS ──
    from cmds import cmds_command, cmds_callback_handler
    async def wrapped_cmds(u, c): return await cmds_command(u, c)
    app.add_handler(CommandHandler("cmds", wrapped_cmds))

    # ── SETURL ──
    from seturl import (handle_seturl_command, handle_delurl_command,
                        handle_delall_command, handle_resites_command,
                        handle_delall_callback, handle_seturl_price_callback)

    async def wrapped_seturl(u, c): return await handle_seturl_command(u, c)
    async def wrapped_delurl(u, c): return await handle_delurl_command(u, c)
    async def wrapped_delall(u, c): return await handle_delall_command(u, c)
    async def wrapped_resites(u, c): return await handle_resites_command(u, c)

    app.add_handler(CommandHandler("seturl", wrapped_seturl))
    app.add_handler(CommandHandler("delurl", wrapped_delurl))
    app.add_handler(CommandHandler("delall", wrapped_delall))
    app.add_handler(CommandHandler("resites", wrapped_resites))

    # ── CALLBACK HANDLERS ──
    app.add_handler(CallbackQueryHandler(handle_delall_callback, pattern=r'^delall_'))
    app.add_handler(CallbackQueryHandler(handle_seturl_price_callback, pattern=r'^seturl_price_'))
    app.add_handler(CallbackQueryHandler(handle_msh_confirm_callback, pattern=r'^msh_(yes|no)_'))
    app.add_handler(CallbackQueryHandler(cmds_callback_handler, pattern=r'^cmds_'))

    # ── ADMIN PANEL CALLBACKS ──
    app.add_handler(CallbackQueryHandler(handle_admin_callbacks, pattern=r'^ap_'))

    # ── MAU STOP CALLBACK ──
    async def mau_stop_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        data = query.data
        if not data.startswith("stop_mau_"):
            return
        await safe_answer_callback_query(query)
        try:
            callback_user_id = int(data.split("_")[-1])
            current_user_id = update.effective_user.id
            if callback_user_id != current_user_id:
                await context.bot.answer_callback_query(query.id, text="⛔ Not your business!", show_alert=True)
                return
            if callback_user_id not in mau_active_mass_checks:
                await context.bot.answer_callback_query(query.id, text="⚠️ No active MAU check found!", show_alert=True)
                return
            mau_active_mass_checks[callback_user_id]["stopped"] = True
            if "stop_event" in mau_active_mass_checks[callback_user_id]:
                mau_active_mass_checks[callback_user_id]["stop_event"].set()
            if "workers" in mau_active_mass_checks[callback_user_id]:
                workers = mau_active_mass_checks[callback_user_id]["workers"]
                for task in workers:
                    try:
                        if not task.done(): task.cancel()
                    except: pass
                try:
                    await asyncio.wait_for(asyncio.gather(*workers, return_exceptions=True), timeout=5.0)
                except asyncio.TimeoutError: pass
            await context.bot.answer_callback_query(query.id, text="⏹️ Stopped MAU checking!", show_alert=True)
            start_time = mau_active_mass_checks[callback_user_id].get("start_time", time.time())
            elapsed_time = round(abs(time.time() - start_time), 2)
            user_name = update.effective_user.first_name
            stats = mau_active_mass_checks[callback_user_id].get("stats",
                {"total":0,"checked":0,"approved":0,"declined":0,"error":0})
            from mau import format_final_response
            await safe_edit_message(context, query.message.chat_id, query.message.message_id,
                text=format_final_response(stats, elapsed_time, user_name, True),
                parse_mode="HTML")
            if callback_user_id in mau_active_mass_checks:
                del mau_active_mass_checks[callback_user_id]
        except (ValueError, IndexError) as e:
            logging.error(f"Error processing MAU stop callback: {str(e)}")

    app.add_handler(CallbackQueryHandler(mau_stop_callback, pattern=r'^stop_mau_'), group=0)

    # ── ADMIN MESSAGE HANDLER ──
    app.add_handler(MessageHandler(
        filters.Chat(ADMIN_ID) & ~filters.COMMAND,
        handle_admin_messages), group=1)

    # ── FORCE JOIN CALLBACK ──
    app.add_handler(CallbackQueryHandler(check_joined_callback, pattern="check_joined"))

    # ── GENERIC BUTTON HANDLER (last) ──
    app.add_handler(CallbackQueryHandler(handle_buttons))

    # ── RENDER PORT FIX ──
    import threading
    from aiohttp import web
    def run_fake_server():
        web_app = web.Application()
        web_app.router.add_get('/', lambda r: web.Response(text="Bot is alive!"))
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        runner = web.AppRunner(web_app)
        loop.run_until_complete(runner.setup())
        site = web.TCPSite(runner, '0.0.0.0', int(os.environ.get("PORT", 8080)))
        loop.run_until_complete(site.start())
        loop.run_forever()
    threading.Thread(target=run_fake_server, daemon=True).start()

    logging.info("🚀 CARD-X-CHK Bot Started Successfully")
    try:
        app.run_polling()
    finally:
        executor.shutdown(wait=True)
        close_connection_pool()
        logging.info("🔒 Database connections closed.")


if __name__ == "__main__":
    main()
