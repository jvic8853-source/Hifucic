# -*- coding: utf-8 -*-
import os, json, time, random, string, threading, gc, re, signal, tempfile, uuid, logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any, List
from concurrent.futures import ThreadPoolExecutor
import requests
from flask import Flask, jsonify, request

# ============================ تنظیمات ============================
TOKEN = os.getenv("BALE_TOKEN", "1566501587:EoMh5LxCnnXKV20CVLieInZqa8u-HIJF-Hc")
BASE_URL = f"https://tapi.bale.ai/bot{TOKEN}"
OWNER_ID = str(os.getenv("OWNER_ID", "1530477937"))
CHANNEL_ID = os.getenv("CHANNEL_ID", "@ovovjbj")
CHANNEL_LINK = f"https://ble.ir/{CHANNEL_ID.lstrip('@')}"
CHANNEL_2_ID = os.getenv("CHANNEL_2_ID", "@uxif8c")
CHANNEL_2_LINK = f"https://ble.ir/{CHANNEL_2_ID.lstrip('@')}"
BOT_USERNAME = "Uhugiuubot"
BOT_LINK = f"https://ble.ir/{BOT_USERNAME}"
RENDER_URL = os.getenv("RENDER_URL", "").strip()
WEBHOOK_PATH = "/webhook"
PORT = int(os.getenv("PORT", 10000))
DB_FILE = "hypersin_bale_v16.json"
DB_LOCK = threading.RLock()
SAVE_PENDING = False

INFINITE_COINS = 999999
START_GIFT = 25
SEEN_REWARD = 1
SIN_COST = 1
INVITE_REWARD = 15
DAILY_GIFT = 10
MEMBER_COST = 5
MEMBER_NORMAL_REWARD = 3
MEMBER_GUARANTEED_REWARD = 7
GUARANTEED_HOURS = 48
GUARANTEED_PENALTY = 7
GUARANTEED_REFUND = 5
GUARANTEED_COOLDOWN = 300
WHEEL_COOLDOWN = 12 * 3600
TRANSFER_FEE = 2
MIN_SIN = 15
MIN_MEMBER = 3
WHEEL_PRIZES = [
    {"emoji": "💰", "coins": 25, "weight": 10},
    {"emoji": "💵", "coins": 20, "weight": 15},
    {"emoji": "📩", "coins": 10, "weight": 25},
    {"emoji": "🌟", "coins": 5, "weight": 30},
    {"emoji": "🎵", "coins": 0, "weight": 15},
    {"emoji": "🎵", "coins": 0, "weight": 5},
]

# ============================ Rate Limiter (طبق مستندات بله) ============================
# مستندات: 20 پیام/ثانیه سراسری، 1 پیام/ثانیه هر چت، 120 پیام/دقیقه هر چت
class TokenBucket:
    def __init__(self, rate, capacity):
        self.rate = rate; self.capacity = capacity; self.tokens = capacity
        self.last = time.monotonic(); self.lock = threading.Lock()
    def consume(self, n=1):
        with self.lock:
            now = time.monotonic()
            self.tokens = min(self.capacity, self.tokens + (now - self.last) * self.rate)
            self.last = now
            if self.tokens >= n:
                self.tokens -= n; return True
            return False
    def wait_time(self, n=1):
        with self.lock:
            now = time.monotonic()
            self.tokens = min(self.capacity, self.tokens + (now - self.last) * self.rate)
            self.last = now
            return max(0.0, (n - self.tokens) / self.rate) if self.tokens < n else 0.0

GLOBAL_LIMITER = TokenBucket(1.0, 20)  # 20 پیام/ثانیه سراسری
CHAT_LIMITERS = {}
CHAT_LIMITER_LOCK = threading.Lock()

def get_chat_limiter(chat_id):
    with CHAT_LIMITER_LOCK:
        if chat_id not in CHAT_LIMITERS:
            CHAT_LIMITERS[chat_id] = TokenBucket(1.0, 2)  # 2 توکن، refill 1/ثانیه
        return CHAT_LIMITERS[chat_id]

# ============================ Store ============================
def default_user():
    return {
        "coins": 0, "joined": False, "got_start_gift": False,
        "invite_count": 0, "invited_by": None, "username": "",
        "first_name": "", "last_daily": None, "msg_count": 0,
        "last_wheel": None, "invite_reward_paid": False,
        "used_gift_codes": [], "guaranteed_members": {},
        "last_guaranteed_times": {}, "joined_at": str(datetime.now()),
        "ban_reason": "", "unban_request_sent": False,
    }

def default_db():
    return {
        "users": {}, "orders": {}, "member_orders": {}, "gift_codes": {},
        "seen_records": {}, "member_records": {}, "invited_users": {},
        "order_counter": 0, "member_counter": 0,
        "stats": {"total_orders": 0, "completed_orders": 0, "deleted_messages": 0,
            "total_members": 0, "completed_members": 0, "total_transfers": 0,
            "owner_earnings": 0, "total_coins_spent": 0},
        "pending_orders": {}, "pending_members": {}, "pending_gift": {},
        "pending_broadcast": {}, "pending_add_coins": {}, "pending_transfer": {},
        "pending_coin_setting": {}, "pending_packet": {}, "pending_ban": {},
        "pending_unban": {}, "pending_admin": {}, "pending_remove_admin": {},
        "pending_vip": {}, "pending_pm": {}, "pending_execute": {},
        "pending_support": {}, "pending_support_reply": {}, "pending_user_info": {},
        "pending_feature": {}, "pending_broadcast_groups": {}, "pending_forward_all": {},
        "pending_send_to_channel": {}, "pending_poll": {}, "pending_packet_time": {},
        "pending_channel_post": {}, "pending_unban_request": {},
        "pending_msg_to_user": {}, "pending_ban_user": {},
        "coin_packets": {}, "bc_gifts": {}, "banned": [], "admins": [],
        "vip_users": {}, "support_tickets": {}, "ticket_counter": 0,
        "group_targets": {}, "admin_warnings": {}, "polls": {}, "poll_counter": 0,
        "join_banner": {"text": "🔥 **هایپرسین**\n\n👁️ سین بزن | 👥 عضو بگیر\nترکیبی حرفه‌ای بله\n\n🎁 همه‌چی رایگان!\n\n📈 همین الان بیا و کانالتو رشد بده 😎👇\nبدون پول\n\n🔗 داش بیا لینک برای وارد شدن\n"},
        "scheduled_posts": {},
        "settings": {
            "seen_reward": SEEN_REWARD, "sin_cost": SIN_COST, "member_cost": MEMBER_COST,
            "member_normal_reward": MEMBER_NORMAL_REWARD, "member_guaranteed_reward": MEMBER_GUARANTEED_REWARD,
            "guaranteed_cost": 10, "transfer_fee": TRANSFER_FEE, "start_gift": START_GIFT,
            "daily_gift": DAILY_GIFT, "invite_reward": INVITE_REWARD, "wheel_cooldown": WHEEL_COOLDOWN,
            "guaranteed_hours": GUARANTEED_HOURS, "guaranteed_penalty": GUARANTEED_PENALTY,
            "guaranteed_refund": GUARANTEED_REFUND, "guaranteed_cooldown": GUARANTEED_COOLDOWN,
            "normal_member_penalty": 0, "normal_member_hours": 0, "normal_member_coin_penalty": 0,
            "min_sin": MIN_SIN, "min_member": MIN_MEMBER, "vip_sin": 2, "vip_member_guaranteed": 14,
            "vip_member_normal": 6, "vip_daily_gift": 20, "vip_invite_reward": 30,
            "vip_wheel_multiplier": 2,
        },
    }

def load_db():
    try:
        if os.path.exists(DB_FILE):
            with open(DB_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                defaults = default_db()
                for k in defaults:
                    if k not in d:
                        d[k] = defaults[k]
                for k in defaults["settings"]:
                    if k not in d.get("settings", {}):
                        d.setdefault("settings", {})[k] = defaults["settings"][k]
                return d
    except Exception:
        pass
    return default_db()

db = load_db()

def save_db_async():
    global SAVE_PENDING
    SAVE_PENDING = True

def save_worker():
    global SAVE_PENDING
    while True:
        if SAVE_PENDING:
            with DB_LOCK:
                try:
                    tmp = DB_FILE + ".tmp"
                    with open(tmp, "w", encoding="utf-8") as f:
                        json.dump(db, f, ensure_ascii=False)
                    os.replace(tmp, DB_FILE)
                    SAVE_PENDING = False
                except Exception:
                    pass
        time.sleep(1)

def save_db():
    save_db_async()

# ============================ Helpers ============================
def get_user(user_id):
    uid = str(user_id)
    with DB_LOCK:
        if uid not in db["users"]:
            db["users"][uid] = default_user()
            save_db_async()
        return db["users"][uid]

def add_coins(user_id, amount):
    with DB_LOCK:
        get_user(user_id)["coins"] += amount
    save_db_async()

def remove_coins(user_id, amount):
    with DB_LOCK:
        u = get_user(user_id)
        if u["coins"] >= amount:
            u["coins"] -= amount
            db["stats"]["total_coins_spent"] = db["stats"].get("total_coins_spent", 0) + amount
            save_db_async()
            return True
    return False

def get_coins(user_id):
    return get_user(user_id)["coins"]

def is_banned(user_id):
    return str(user_id) in db.get("banned", [])

def is_admin(user_id):
    return str(user_id) == str(OWNER_ID) or str(user_id) in db.get("admins", [])

def is_vip(user_id):
    uid = str(user_id)
    if uid not in db.get("vip_users", {}):
        return False
    expiry = db["vip_users"][uid].get("expiry")
    if not expiry or datetime.now().timestamp() > expiry:
        with DB_LOCK:
            db["vip_users"].pop(uid, None)
        save_db_async()
        return False
    return True

def convert_number(text):
    for p, e in zip("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"):
        text = text.replace(p, e)
    return text

def get_shamsi_date():
    now = datetime.now()
    return f"{now.year}/{now.month:02d}/{now.day:02d}"

def get_setting(key, default=0):
    return db.get("settings", {}).get(key, default)

# ============================ API Client ============================
session = requests.Session()
session.headers.update({"Connection": "keep-alive", "Accept-Encoding": "gzip, deflate"})

def api_call(method, data=None, timeout=10):
    data = data or {}
    chat_id = data.get("chat_id")
    limiter = get_chat_limiter(str(chat_id)) if chat_id else None
    for attempt in range(3):
        if limiter:
            wait = limiter.wait_time()
            if wait > 0: time.sleep(wait)
            if not limiter.consume(): time.sleep(0.5); continue
        wait = GLOBAL_LIMITER.wait_time()
        if wait > 0: time.sleep(wait)
        GLOBAL_LIMITER.consume()
        try:
            r = session.post(f"{BASE_URL}/{method}", data=data, timeout=timeout)
            resp = r.json()
            if resp.get("ok"): return resp
            if resp.get("error_code") == 429:
                retry_after = resp.get("parameters", {}).get("retry_after", 2)
                time.sleep(min(retry_after, 10)); continue
            return resp
        except requests.RequestException:
            if attempt < 2: time.sleep(2 ** attempt); continue
            return {"ok": False, "description": "network error"}
    return {"ok": False, "description": "rate limit exhausted"}

def send_message(chat_id, text, reply_markup=None):
    data = {"chat_id": chat_id, "text": text}
    if reply_markup: data["reply_markup"] = json.dumps(reply_markup)
    data["disable_web_page_preview"] = True
    return api_call("sendMessage", data)

def send_reply(chat_id, reply_to_id, text, reply_markup=None):
    data = {"chat_id": chat_id, "text": text, "reply_to_message_id": reply_to_id}
    if reply_markup: data["reply_markup"] = json.dumps(reply_markup)
    return api_call("sendMessage", data)

def edit_message_text(chat_id, message_id, text, reply_markup=None):
    data = {"chat_id": chat_id, "message_id": message_id, "text": text}
    if reply_markup: data["reply_markup"] = json.dumps(reply_markup)
    return api_call("editMessageText", data)

def delete_message(chat_id, message_id):
    return api_call("deleteMessage", {"chat_id": chat_id, "message_id": message_id})

def forward_message(chat_id, from_chat_id, message_id):
    return api_call("forwardMessage", {"chat_id": chat_id, "from_chat_id": from_chat_id, "message_id": message_id})

def answer_callback(callback_id, text=None, show_alert=False):
    data = {"callback_query_id": callback_id, "show_alert": show_alert}
    if text: data["text"] = text
    return api_call("answerCallbackQuery", data)

def get_chat_member(chat_id, user_id):
    return api_call("getChatMember", {"chat_id": chat_id, "user_id": user_id})

def get_chat(chat_id):
    return api_call("getChat", {"chat_id": chat_id})

# ============================ عضویت اجباری ============================
def check_membership(chat_id, user_id):
    r = get_chat_member(chat_id, user_id)
    if not r.get("ok"):
        return False
    status = r["result"]["status"]
    if status in ("member", "administrator", "creator"): return True
    if status == "restricted": return r["result"].get("is_member", False)
    return False

def check_all_joins(user_id):
    return check_membership(CHANNEL_ID, user_id) and check_membership(CHANNEL_2_ID, user_id)

def must_join(user_id):
    kb = {"inline_keyboard": [
        [{"text": "📢 عضویت در کانال اصلی", "url": CHANNEL_LINK}],
        [{"text": "📢 عضویت در کانال دوم", "url": CHANNEL_2_LINK}],
        [{"text": "✅ عضو شدم", "callback_data": "check_join"}],
    ]}
    send_message(user_id, "🔒 **برای استفاده از ربات باید عضو بشی!**\n\n⚠️ **حتماً تو هر دو کانال عضو شو!**\n\n1️⃣ کانال اصلی\n2️⃣ کانال دوم\n\n✅ بعد دکمه «عضو شدم» رو بزن.", kb)

# ============================ کیبوردها ============================
def main_keyboard(user_id=None):
    rows = [
        [{"text": "🪙 کسب سکه"}],
        [{"text": "👁️ ثبت سفارش سین"}, {"text": "👥 ثبت سفارش عضو"}],
        [{"text": "💰 سکه‌های من"}, {"text": "🎁 زدن کد هدیه"}],
        [{"text": "👥 دعوت دوستان"}, {"text": "👤 حساب کاربری"}],
        [{"text": "🎁 هدیه روزانه"}, {"text": "🎡 گردونه شانس"}],
        [{"text": "💬 پشتیبانی"}],
        [{"text": "📖 راهنما"}],
    ]
    if user_id and str(user_id) == str(OWNER_ID):
        rows.append([{"text": "👑 پنل مالک"}])
    return {"keyboard": rows, "resize_keyboard": True}

def owner_keyboard():
    return {"keyboard": [
        [{"text": "⚙️ تنظیم سکه"}, {"text": "⚙️ تنظیم محدودیت‌ها"}],
        [{"text": "🚫 مسدود کردن"}, {"text": "✅ رفع مسدودیت"}],
        [{"text": "👑 افزودن ادمین"}, {"text": "🗑️ حذف ادمین"}],
        [{"text": "📨 پیام به کاربر"}, {"text": "💻 اجرای کد"}],
        [{"text": "💻 اجرای قابلیت"}, {"text": "👤 مشخصات کاربر"}],
        [{"text": "🎁 سکه پاکت"}, {"text": "🛡️ ضدتقلب"}],
        [{"text": "📊 آمار پیشرفته"}, {"text": "📊 آمار کل"}],
        [{"text": "🎁 ساخت کد هدیه"}, {"text": "🎁 تغییر سکه دعوت"}],
        [{"text": "✏️ تغییر بنر دعوت"}, {"text": "💰 افزودن سکه به همه"}],
        [{"text": "📢 ارسال به کانال"}, {"text": "📊 نظرسنجی"}],
        [{"text": "⏰ پست زمان‌بندی"}, {"text": "📢 پیام همگانی"}],
        [{"text": "🚀 هدایت همگانی"}, {"text": "📢 پیام به گروه‌ها"}],
        [{"text": "🏆 رتبه‌بندی"}, {"text": "⭐ ویژه VIP"}],
        [{"text": "💸 انتقال سکه"}, {"text": "🔙 بازگشت"}],
    ], "resize_keyboard": True}

def settings_keyboard():
    return {"keyboard": [
        [{"text": "👁️ سکه دیدم"}, {"text": "📝 سکه سفارش سین"}],
        [{"text": "👥 سکه سفارش عضو"}, {"text": "🪙 سکه عضو معمولی"}],
        [{"text": "🛡️ سکه عضو تضمینی"}, {"text": "💸 کارمزد انتقال"}],
        [{"text": "🎁 هدیه شروع"}, {"text": "📅 هدیه روزانه"}],
        [{"text": "👥 سکه دعوت"}, {"text": "🎡 زمان گردونه"}],
        [{"text": "⏰ مدت تضمینی"}, {"text": "💸 جریمه تضمینی"}],
        [{"text": "↩️ برگشت تضمینی"}, {"text": "⏳ کول‌داون تضمینی"}],
        [{"text": "👥 هزینه عضو تضمینی"}, {"text": "⚠️ جریمه عضو معمولی"}],
        [{"text": "⏰ مدت عضو معمولی"}, {"text": "🪙 سکه جریمه معمولی"}],
        [{"text": "💎 سکه VIP"}, {"text": "💎 سکه VIP عضو تضمینی"}],
        [{"text": "💎 سکه VIP عضو معمولی"}, {"text": "🎁 هدیه روزانه VIP"}],
        [{"text": "👥 سکه دعوت VIP"}, {"text": "🔙 بازگشت"}],
    ], "resize_keyboard": True}

def limits_keyboard():
    return {"keyboard": [
        [{"text": "📝 حداقل سین"}, {"text": "👥 حداقل عضو"}],
        [{"text": "🔙 بازگشت"}],
    ], "resize_keyboard": True}

def cancel_keyboard():
    return {"keyboard": [[{"text": "🔙 بازگشت"}]], "resize_keyboard": True}

# ============================ Worker Threads ============================
executor = ThreadPoolExecutor(max_workers=100, thread_name_prefix="worker")

def check_guaranteed_members():
    """بررسی ترک کانال/گروه قبل از اتمام مدت تضمینی - v16 (دست‌نخورده از v13)"""
    while True:
        try:
            time.sleep(3)
            now = datetime.now()
            penalty = get_setting("guaranteed_penalty", GUARANTEED_PENALTY)
            refund = get_setting("guaranteed_refund", GUARANTEED_REFUND)
            hours_setting = get_setting("guaranteed_hours", GUARANTEED_HOURS)
            with DB_LOCK:
                users_snapshot = [(uid, dict(u)) for uid, u in db.get("users", {}).items()]
            for uid, user in users_snapshot:
                gm_dict = user.get("guaranteed_members", {})
                if not gm_dict:
                    continue
                for mid, gm in list(gm_dict.items()):
                    order = db.get("member_orders", {}).get(mid)
                    if not order:
                        with DB_LOCK:
                            if uid in db["users"] and mid in db["users"][uid].get("guaranteed_members", {}):
                                db["users"][uid]["guaranteed_members"].pop(mid, None)
                        continue
                    if order.get("order_type") != "guaranteed":
                        continue
                    if order.get("status") == "removed":
                        with DB_LOCK:
                            if uid in db["users"] and mid in db["users"][uid].get("guaranteed_members", {}):
                                db["users"][uid]["guaranteed_members"].pop(mid, None)
                        continue
                    try:
                        deadline = datetime.fromisoformat(gm["deadline"])
                    except Exception:
                        continue
                    if now >= deadline:
                        with DB_LOCK:
                            if uid in db["users"] and mid in db["users"][uid].get("guaranteed_members", {}):
                                db["users"][uid]["guaranteed_members"].pop(mid, None)
                        continue
                    tcid = order["chat_id"]
                    r = None
                    for attempt in range(5):
                        r = get_chat_member(tcid, int(uid))
                        if r.get("ok"):
                            break
                        if r.get("error_code") == 404:
                            break
                        time.sleep(1)
                    if r is None:
                        continue
                    if not r.get("ok"):
                        if r.get("error_code") == 404:
                            is_member = False
                        else:
                            continue
                    else:
                        res = r["result"]
                        status = res["status"]
                        if status in ("member", "administrator", "creator"):
                            is_member = True
                        elif status == "restricted":
                            is_member = res.get("is_member", False)
                        elif status in ("left", "kicked"):
                            is_member = False
                        else:
                            is_member = False
                    if is_member:
                        continue
                    with DB_LOCK:
                        u = db["users"].get(uid)
                        if not u:
                            continue
                        if mid not in u.get("guaranteed_members", {}):
                            continue
                        actual = min(u.get("coins", 0), penalty)
                        u["coins"] = u.get("coins", 0) - actual
                        u["guaranteed_members"].pop(mid, None)
                        owner = order.get("user_id")
                        owner_u = db["users"].get(str(owner))
                        if owner_u:
                            owner_u["coins"] = owner_u.get("coins", 0) + refund
                        db["stats"]["total_coins_spent"] = db["stats"].get("total_coins_spent", 0) + actual
                    save_db_async()
                    try:
                        send_message(int(uid), f"⚠️ **شما کانال/گروه رو قبل از {hours_setting} ساعت ترک کردید!**\n\n📢 {order.get('link', '')}\n📋 نوع سفارش: تضمینی\n⏰ باید {hours_setting} ساعت عضو می‌ماندید!\n\n💰 **{actual} سکه از موجودی شما کم شد.**\n💳 موجودی: {get_coins(uid):,} سکه")
                    except Exception:
                        pass
                    try:
                        send_message(int(owner), f"🔔 **یه کاربر کانال/گروه رو قبل از {hours_setting} ساعت ترک کرد!**\n\n📢 {order.get('link', '')}\n📋 نوع سفارش: تضمینی\n\n💰 **{refund} سکه به موجودی شما برگشت داده شد.**\n💳 موجودی: {get_coins(owner):,} سکه")
                    except Exception:
                        pass
        except Exception as e:
            print(f"⚠️ خطا guaranteed: {e}")

def check_admin_orders():
    """بررسی حذف ادمینی ربات - v16 (رفع باگ 404/403)"""
    while True:
        try:
            time.sleep(3)
            bot_id = int(TOKEN.split(":")[0])
            for mid, order in list(db.get("member_orders", {}).items()):
                if order.get("status") != "active":
                    continue
                tcid = order["chat_id"]
                r = None
                for _ in range(3):
                    r = get_chat_member(tcid, bot_id)
                    if r.get("ok"):
                        break
                    if r.get("error_code") in (404, 403):
                        break
                    time.sleep(0.5)
                is_admin = False
                if r and r.get("ok"):
                    if r["result"]["status"] in ("administrator", "creator"):
                        is_admin = True
                if is_admin:
                    continue
                if r and r.get("ok"):
                    time.sleep(2)
                    r2 = get_chat_member(tcid, bot_id)
                    if r2.get("ok") and r2["result"]["status"] in ("administrator", "creator"):
                        continue
                order["status"] = "removed"
                owner = order["user_id"]
                count = order["count"]
                otype = order.get("order_type", "normal")
                cost_per = get_setting("member_cost", MEMBER_COST) if otype == "normal" else get_setting("guaranteed_cost", 10)
                refund = count * cost_per
                add_coins(owner, refund)
                with DB_LOCK:
                    db.setdefault("admin_warnings", {})
                    if owner not in db["admin_warnings"]:
                        db["admin_warnings"][owner] = {"count": 0, "dates": []}
                    db["admin_warnings"][owner]["count"] += 1
                    db["admin_warnings"][owner]["dates"].append(str(datetime.now()))
                    warn_count = db["admin_warnings"][owner]["count"]
                    if mid in db.get("member_records", {}):
                        db["member_records"][mid].clear()
                    if str(tcid) in db.get("group_targets", {}):
                        db["group_targets"].pop(str(tcid), None)
                save_db_async()
                # ===== پیام به مالک با دو دکمه شیشه‌ای =====
                kb_owner = {"inline_keyboard": [
                    [{"text": "💬 پیام به کاربر", "callback_data": f"msg_to_user_{owner}"}],
                    [{"text": "🚫 مسدود کردن", "callback_data": f"ban_user_{owner}"}],
                ]}
                if warn_count >= 5:
                    if owner not in db.get("banned", []):
                        with DB_LOCK:
                            db.setdefault("banned", []).append(owner)
                            db["users"].setdefault(str(owner), default_user())["ban_reason"] = "۵ بار تخلف در ادمینی"
                        save_db_async()
                        try:
                            send_message(int(owner), "🚫 **شما از ربات مسدود شدید!**\n\n⚠️ دلیل: شما ۵ بار ربات را از ادمینی کانال/گروه درآوردید.\n❌ این کار باعث اختلال در سفارشات می‌شود.\n\n📩 **درخواست رفع مسدودی**",
                                         {"inline_keyboard": [[{"text": "📩 درخواست رفع مسدودی", "callback_data": "request_unban"}]]})
                        except Exception:
                            pass
                        try:
                            send_message(int(OWNER_ID), f"🚨 **کاربر بن شد!**\n\n👤 کاربر: `{owner}`\n⚠️ تعداد اخطار: {warn_count}\n🚫 دلیل: ۵ بار تخلف در ادمینی کانال/گروه.", kb_owner)
                        except Exception:
                            pass
                    if order.get("message_id"):
                        for _ in range(3):
                            rr = delete_message(CHANNEL_ID, order["message_id"])
                            if rr.get("ok"): break
                            time.sleep(0.5)
                    continue
                try:
                    send_message(int(OWNER_ID), f"⚠️ **گزارش تخلف** (اخطار {warn_count}/۴)\n\n👤 کاربر متخلف: `{owner}`\n📝 شماره سفارش: #{order.get('order_number', '?')}\n🔗 لینک: {order.get('link', '?')}\n💰 سکه برگشتی: {refund:,}\n📅 تاریخ: {get_shamsi_date()}\n\n⚠️ **توجه: با یک اخطار دیگر، کاربر بن خواهد شد!**", kb_owner)
                except Exception:
                    pass
                try:
                    send_message(int(owner), f"⚠️ **اخطار {warn_count} از ۴**\n\nکاربر عزیز، شما ربات را از ادمینی کانال/گروه درآوردید! ❌\n\n🗑️ سفارش شما باطل شد.\n💰 **{refund:,} سکه** به موجودی شما برگشت داده شد.\n\n🚨 **هشدار جدی:** با یک اخطار دیگر، حساب شما **مسدود** خواهد شد!\n🛡️ لطفاً ربات را در کانال/گروه ادمین نگه دارید.")
                except Exception:
                    pass
                if order.get("message_id"):
                    for _ in range(3):
                        rr = delete_message(CHANNEL_ID, order["message_id"])
                        if rr.get("ok"): break
                        time.sleep(0.5)
        except Exception as e:
            print(f"⚠️ خطا چک ادمین: {e}")

def check_vip_expiry():
    while True:
        try:
            time.sleep(8)
            now = datetime.now().timestamp()
            for uid, vdata in list(db.get("vip_users", {}).items()):
                expiry = vdata.get("expiry", 0)
                if expiry <= now:
                    with DB_LOCK:
                        db["vip_users"].pop(uid, None)
                    save_db_async()
                    try:
                        send_message(int(uid), f"⏰ **VIP شما تموم شد!**\n\nشما به کاربر عادی برگشتید. 🎉\n💡 سکه‌های شما به حالت عادی برگشت.\n🙏 ممنون از استفاده شما.")
                    except Exception:
                        pass
        except Exception:
            pass

def check_scheduled_packets():
    while True:
        try:
            time.sleep(3)
            now = datetime.now()
            for pid, pdata in list(db.get("pending_packet_time", {}).items()):
                try:
                    scheduled_time = datetime.fromisoformat(pdata["scheduled_time"])
                    if now >= scheduled_time:
                        coins = pdata["coins"]
                        cap = pdata["capacity"]
                        ptext = pdata["text"]
                        target_channel = pdata["channel"]
                        with DB_LOCK:
                            db["coin_packets"][pid] = {"coins": coins, "capacity": cap, "text": ptext, "used_by": []}
                            db["pending_packet_time"].pop(pid, None)
                        kb = {"inline_keyboard": [[{"text": "🎁 باز کردن پاکت", "callback_data": f"packet_{pid}"}]]}
                        send_message(target_channel, f"🎁 **سکه پاکت**\n\n{ptext}\n\n💰 هر نفر: {coins} سکه\n👥 ظرفیت: {cap}", kb)
                        save_db_async()
                except Exception:
                    continue
        except Exception:
            pass

def check_scheduled_posts():
    while True:
        try:
            time.sleep(3)
            now = datetime.now()
            for pid, pdata in list(db.get("scheduled_posts", {}).items()):
                try:
                    scheduled_time = datetime.fromisoformat(pdata["scheduled_time"])
                    if now >= scheduled_time:
                        text = pdata["text"]
                        target_channel = pdata["channel"]
                        send_message(target_channel, text)
                        with DB_LOCK:
                            db["scheduled_posts"].pop(pid, None)
                        save_db_async()
                except Exception:
                    continue
        except Exception:
            pass

def broadcast_worker(owner_id, text):
    sent = failed = 0
    all_users = list(db["users"].keys())
    total = len(all_users)
    for i, uid in enumerate(all_users, 1):
        try:
            r = send_message(int(uid), text)
            if r.get("ok"): sent += 1
            else: failed += 1
        except Exception:
            failed += 1
        if i % 100 == 0:
            try: send_message(owner_id, f"📊 پیشرفت: {i}/{total}")
            except Exception: pass
    send_message(owner_id, f"📢 **ارسال کامل شد!**\n\n✅ موفق: {sent}\n❌ ناموفق: {failed}\n📊 کل: {total}", owner_keyboard())

def broadcast_to_groups_worker(owner_id, text):
    sent = failed = 0
    groups = list(db.get("group_targets", {}).keys())
    total = len(groups)
    for gid in groups:
        try:
            r = send_message(gid, text)
            if r.get("ok"): sent += 1
            else: failed += 1
        except Exception:
            failed += 1
    send_message(owner_id, f"📢 **ارسال به گروه‌ها کامل شد!**\n\n✅ موفق: {sent}\n❌ ناموفق: {failed}\n📊 کل: {total}", owner_keyboard())

def forward_to_all_worker(owner_id, from_chat_id, message_id):
    sent = failed = 0
    all_users = list(db["users"].keys())
    total = len(all_users)
    for i, uid in enumerate(all_users, 1):
        try:
            r = forward_message(int(uid), from_chat_id, message_id)
            if r.get("ok"): sent += 1
            else: failed += 1
        except Exception:
            failed += 1
        if i % 100 == 0:
            try: send_message(owner_id, f"📊 پیشرفت: {i}/{total}")
            except Exception: pass
    send_message(owner_id, f"🚀 **هدایت کامل شد!**\n\n✅ موفق: {sent}\n❌ ناموفق: {failed}\n📊 کل: {total}", owner_keyboard())

# ============================ Pending Helpers ============================
def set_pending(user_id, key, value):
    with DB_LOCK:
        db.setdefault(key, {})[user_id] = value
    save_db_async()

def clear_all_pending(user_id):
    keys = [k for k in db if k.startswith("pending_")]
    with DB_LOCK:
        for k in keys:
            db.get(k, {}).pop(user_id, None)
    save_db_async()

# ============================ Pending Processor ============================
def process_pending(user_id, chat_id, text, message):
    pur = db.get("pending_unban_request", {}).get(user_id, {})
    if pur.get("step") == "waiting_reason":
        reason = text.strip()[:500]
        if not reason:
            send_message(chat_id, "❌ دلیل نمی‌تواند خالی باشد!", cancel_keyboard())
            return True
        u = get_user(user_id)
        with DB_LOCK:
            u["unban_request_sent"] = True
        save_db_async()
        clear_all_pending(user_id)
        kb = {"inline_keyboard": [
            [{"text": "✅ رفع مسدودی", "callback_data": f"unban_approve_{user_id}"}],
            [{"text": "❌ رد کردن", "callback_data": f"unban_reject_{user_id}"}],
        ]}
        send_message(int(OWNER_ID), f"📩 **درخواست رفع مسدودی**\n\n👤 کاربر: {u.get('first_name', '?')} (آیدی: `{user_id}`)\n📝 دلیل: {reason}", kb)
        send_message(chat_id, "✅ **درخواست شما ارسال شد. منتظر پاسخ باشید.**")
        return True

    po = db.get("pending_orders", {}).get(user_id, {})
    if po.get("step") == "waiting_forward":
        if "forward_from_chat" in message and message["forward_from_chat"]["type"] == "channel":
            set_pending(user_id, "pending_orders", {"step": "waiting_count", "message_id": message["message_id"]})
            send_message(chat_id, f"🔢 **چند سین نیاز داری داداش؟**\n\n💰 هر سین = {get_setting('sin_cost', 1)} سکه\n💳 موجودی: {get_coins(user_id):,} سکه\n\n⚠️ حداقل: {get_setting('min_sin', 15)} سین\n\n📌 فقط یه عدد بفرست!", cancel_keyboard())
        else:
            send_message(chat_id, "❌ **این پیام از کانال نیست!**\n\n⚠️ حتماً باید از کانال فوروارد شود!", cancel_keyboard())
        return True
    if po.get("step") == "waiting_count":
        try:
            count = int(convert_number(text))
            min_sin = get_setting("min_sin", MIN_SIN)
            if count < min_sin:
                send_message(chat_id, f"❌ **حداقل باید {min_sin} سین ثبت کنی!**", cancel_keyboard())
                return True
            coins = get_coins(user_id)
            total_cost = count * get_setting("sin_cost", SIN_COST)
            if coins < total_cost:
                send_message(chat_id, f"❌ **سکه کافی نداری!**\n💰 موجودی: {coins:,} | 💰 نیاز: {total_cost:,}", cancel_keyboard())
                clear_all_pending(user_id)
                return True
            remove_coins(user_id, total_cost)
            fwd_result = forward_message(CHANNEL_ID, chat_id, po["message_id"])
            if fwd_result.get("ok"):
                fwd_msg_id = fwd_result["result"]["message_id"]
                with DB_LOCK:
                    db["order_counter"] = db.get("order_counter", 0) + 1
                    onum = db["order_counter"]
                    oid = str(int(time.time() * 1000))
                    db["orders"][oid] = {"user_id": user_id, "count": count, "message_id": fwd_msg_id, "reply_message_id": None, "seen_count": 0, "status": "active", "order_number": onum}
                    db["seen_records"][oid] = []
                    db["stats"]["total_orders"] += 1
                kb = {"inline_keyboard": [[{"text": "👁️ دیدم", "callback_data": f"seen_{oid}"}, {"text": "🤖 مشاهده ربات", "url": BOT_LINK}], [{"text": "🚨 گزارش", "callback_data": f"report_{oid}"}]]}
                rr = send_reply(CHANNEL_ID, fwd_msg_id, f"📋 **سفارش سین**\n\n👤 سین درخواستی: {count}\n👁️ سین خورده: 0\n#{onum}", kb)
                if rr.get("ok"):
                    with DB_LOCK:
                        db["orders"][oid]["reply_message_id"] = rr["result"]["message_id"]
                clear_all_pending(user_id)
                send_message(chat_id, f"✅ **سفارش با موفقیت ثبت شد!** 🎉\n\n🔢 تعداد سین: {count}\n💰 هزینه: {total_cost} سکه\n💳 موجودی جدید: {get_coins(user_id):,} سکه\n📝 شماره سفارش: #{onum}", main_keyboard(user_id))
            else:
                add_coins(user_id, total_cost)
                clear_all_pending(user_id)
                send_message(chat_id, "❌ **خطا در ثبت سفارش!**", main_keyboard(user_id))
        except Exception:
            send_message(chat_id, "❌ **عدد معتبر وارد کن!**", cancel_keyboard())
        return True
    if po.get("step") == "waiting_gift_code":
        code = text.upper().strip()
        if code in db["gift_codes"]:
            g = db["gift_codes"][code]
            u = get_user(user_id)
            if code in u.get("used_gift_codes", []):
                send_message(chat_id, "❌ **شما قبلاً این کد را استفاده کرده‌اید!**", main_keyboard(user_id))
            elif len(g["used_by"]) >= g["capacity"]:
                send_message(chat_id, "❌ **ظرفیت این کد هدیه تکمیل شده است!**", main_keyboard(user_id))
            else:
                add_coins(user_id, g["coins"])
                with DB_LOCK:
                    g["used_by"].append(user_id)
                    u.setdefault("used_gift_codes", []).append(code)
                save_db_async()
                send_message(chat_id, f"🎉 **تبریک! {g['coins']:,} سکه!**\n💳 موجودی: {get_coins(user_id):,} سکه", main_keyboard(user_id))
        else:
            send_message(chat_id, "❌ **کد هدیه نامعتبر است!**", main_keyboard(user_id))
        clear_all_pending(user_id)
        return True

    pm = db.get("pending_members", {}).get(user_id, {})
    if pm.get("step") == "waiting_link":
        link = text.strip()
        if "ble.ir/" in link:
            cu = "@" + link.split("ble.ir/")[-1].strip("/")
        elif link.startswith("@"):
            cu = link
        else:
            send_message(chat_id, "❌ **لینک نامعتبر است!**", cancel_keyboard())
            return True
        ci = get_chat(cu)
        if not ci.get("ok"):
            send_message(chat_id, "❌ **لینک نامعتبره!**", cancel_keyboard())
            return True
        chat_type = ci["result"].get("type", "")
        if chat_type not in ("channel", "group", "supergroup"):
            send_message(chat_id, "❌ **فقط کانال یا گروه قبول میشه!**", cancel_keyboard())
            return True
        channel_username = cu.lstrip("@")
        channel_url = f"https://ble.ir/{channel_username}"
        type_label = "کانال" if chat_type == "channel" else "گروه"
        set_pending(user_id, "pending_members", {"step": "waiting_admin", "link": link, "chat_username": cu, "channel_url": channel_url, "chat_type": chat_type})
        kb_admin = {"inline_keyboard": [
            [{"text": "✅ ادمین کردم", "callback_data": "admin_done"}],
            [{"text": "🔙 بازگشت", "callback_data": "back_to_main"}],
        ]}
        send_message(chat_id, f"🔗 **لطفاً منو توی اون {type_label} ادمین کن!**\n\n✅ بعد روی دکمه زیر بزن یا بنویس: **ادمین کردم**", kb_admin)
        return True
    if pm.get("step") == "waiting_admin":
        if text.strip() == "ادمین کردم":
            link = pm["link"]
            cu = pm["chat_username"]
            channel_url = pm["channel_url"]
            ci = get_chat(cu)
            if not ci.get("ok"):
                send_message(chat_id, "❌ **لینک نامعتبره!**", cancel_keyboard())
                return True
            tcid = ci["result"]["id"]
            chat_type = ci["result"].get("type", "channel")
            if chat_type not in ("channel", "group", "supergroup"):
                send_message(chat_id, "❌ **فقط کانال یا گروه!**", cancel_keyboard())
                return True
            ms = get_chat_member(tcid, int(TOKEN.split(":")[0]))
            if ms.get("ok") and ms["result"]["status"] in ("administrator", "creator"):
                set_pending(user_id, "pending_members", {"step": "waiting_type", "link": link, "chat_id": tcid, "chat_type": chat_type, "channel_url": channel_url})
                type_label = "کانال" if chat_type == "channel" else "گروه"
                send_message(chat_id, f"📥 **نوع عضویت را انتخاب کنید ({type_label}):**\n\n━━━━━━━━━━━━━━━━\n🥉 **۱. نوع معمولی**\n💰 هزینه هر عضو: {get_setting('member_cost', MEMBER_COST)} سکه\n👤 کاربر می‌تونه هر وقت ترک کنه\n⭐ بستگی به جذابیت کانال/گروهت داره\n━━━━━━━━━━━━━━━━\n🥇 **۲. نوع تضمینی**\n💰 هزینه هر عضو: {get_setting('guaranteed_cost', 10)} سکه\n🛡️ کاربر {get_setting('guaranteed_hours', 48)} ساعت بمونه\n❌ اگه زودتر ترک کنه\n→ کاربر جریمه میشه\n→ سکه به شما برگشت\n━━━━━━━━━━━━━━━━\n\n🔢 لطفاً عدد ۱ یا ۲ را وارد کنید:", cancel_keyboard())
            else:
                send_message(chat_id, "❌ **هنوز ادمین نشدم!**", cancel_keyboard())
        else:
            send_message(chat_id, "⚠️ **لطفاً دقیقاً بنویس: ادمین کردم**", cancel_keyboard())
        return True
    if pm.get("step") == "waiting_type":
        choice = text.strip()
        if choice in ("1", "2", "۱", "۲"):
            order_type = "normal" if choice in ("1", "۱") else "guaranteed"
            set_pending(user_id, "pending_members", {**pm, "order_type": order_type, "step": "waiting_count"})
            cost_per = get_setting("member_cost", MEMBER_COST) if order_type == "normal" else get_setting("guaranteed_cost", 10)
            tname = "معمولی" if order_type == "normal" else "تضمینی"
            send_message(chat_id, f"📥 **ثبت سفارش عضو - {tname}**\n\n👥 تعداد عضو موردنیاز را وارد کن داداش\n💰 هزینه هر عضو: {cost_per} سکه\n📌 حداقل سفارش: {get_setting('min_member', MIN_MEMBER)} عضو\n\n⌨️ لطفاً فقط عدد بفرست!", cancel_keyboard())
        else:
            send_message(chat_id, "❌ **فقط عدد ۱ یا ۲ را وارد کنید!**", cancel_keyboard())
        return True
    if pm.get("step") == "waiting_count":
        try:
            count = int(convert_number(text))
            min_member = get_setting("min_member", MIN_MEMBER)
            if count < min_member:
                send_message(chat_id, f"❌ **حداقل باید {min_member} عضو سفارش بدی داداش!**", cancel_keyboard())
                return True
            link = pm["link"]
            tcid = pm["chat_id"]
            channel_url = pm.get("channel_url", link)
            otype = pm.get("order_type", "normal")
            chat_type = pm.get("chat_type", "channel")
            cost_per = get_setting("member_cost", MEMBER_COST) if otype == "normal" else get_setting("guaranteed_cost", 10)
            total_cost = count * cost_per
            coins = get_coins(user_id)
            if coins < total_cost:
                send_message(chat_id, f"❌ **سکه کافی نداری!**\n💰 موجودی: {coins:,} | 💰 نیاز: {total_cost:,}", cancel_keyboard())
                clear_all_pending(user_id)
                return True
            remove_coins(user_id, total_cost)
            with DB_LOCK:
                db["member_counter"] = db.get("member_counter", 0) + 1
                mnum = db["member_counter"]
                mid = str(int(time.time() * 1000))
                reward = get_setting("member_normal_reward", MEMBER_NORMAL_REWARD) if otype == "normal" else get_setting("member_guaranteed_reward", MEMBER_GUARANTEED_REWARD)
                tname = "معمولی" if otype == "normal" else "تضمینی"
                type_label = "کانال" if chat_type == "channel" else "گروه"
                db["member_orders"][mid] = {"user_id": user_id, "count": count, "link": link, "channel_url": channel_url, "chat_id": tcid, "message_id": None, "seen_count": 0, "status": "active", "order_number": mnum, "order_type": otype, "reward": reward, "chat_type": chat_type}
                db["member_records"][mid] = []
                db["stats"]["total_members"] = db["stats"].get("total_members", 0) + 1
            kb = {"inline_keyboard": [
                [{"text": f"🪙 {reward} سکه میگیری!", "callback_data": f"info_{mid}"}],
                [{"text": f"🔗 عضویت در {type_label}", "url": channel_url}, {"text": "✅ عضو شدم", "callback_data": f"mjoin_{mid}"}],
                [{"text": "🚨 گزارش", "callback_data": f"mreport_{mid}"}, {"text": "🤖 ربات", "url": BOT_LINK}],
            ]}
            sent = send_message(CHANNEL_ID, f"📋 **سفارش عضو ({type_label}) - {tname}**\n\n🔗 لینک: {link}\n👥 تعداد درخواستی: {count}\n✅ تعداد عضو شده: 0\n#{mnum}\n\n🪙 **{reward} سکه میگیری!**", kb)
            if sent.get("ok"):
                with DB_LOCK:
                    db["member_orders"][mid]["message_id"] = sent["result"]["message_id"]
            clear_all_pending(user_id)
            send_message(chat_id, f"🎉 **سفارش ثبت شد!**\n💰 موجودی جدید: {get_coins(user_id):,} سکه", main_keyboard(user_id))
        except Exception:
            send_message(chat_id, "❌ **عدد معتبر وارد کن!**", cancel_keyboard())
        return True

    ps = db.get("pending_support", {}).get(user_id, {})
    if ps.get("step") == "waiting":
        user_name = db["users"].get(user_id, {}).get("first_name", "کاربر")
        with DB_LOCK:
            db["ticket_counter"] = db.get("ticket_counter", 0) + 1
            tid = db["ticket_counter"]
            db.setdefault("support_tickets", {})[str(tid)] = {"user_id": user_id, "name": user_name, "text": text, "status": "open", "date": str(datetime.now())}
        save_db_async()
        kb = {"inline_keyboard": [[{"text": "❌ رد کردن", "callback_data": f"ticket_reject_{tid}"}], [{"text": "📝 جواب دادن", "callback_data": f"ticket_reply_{tid}"}], [{"text": "⏳ بعدی", "callback_data": f"ticket_next_{tid}"}]]}
        send_message(int(OWNER_ID), f"💬 **تیکت پشتیبانی جدید** #{tid}\n\n👤 ارسال‌کننده: {user_name}\n🆔 آیدی عددی: {user_id}\n\n📝 متن پیام:\n{text}", kb)
        send_message(chat_id, "✅ **پیام شما با موفقیت برای تیم پشتیبانی ارسال شد!**\n\n⏳ لطفاً منتظر بمانید تا در اسرع وقت به شما پاسخ داده شود. 🙏", main_keyboard(user_id))
        clear_all_pending(user_id)
        return True

    psr = db.get("pending_support_reply", {}).get(user_id, {})
    if psr.get("step") == "waiting_reply":
        tid = psr["ticket_id"]
        t = db.get("support_tickets", {}).get(tid)
        if t:
            try:
                send_message(int(t["user_id"]), f"📩 **پاسخ پشتیبانی** (#{tid}):\n\n{text}")
                with DB_LOCK:
                    t["status"] = "replied"
                    t["reply"] = text
                save_db_async()
                send_message(chat_id, f"✅ پاسخ به تیکت #{tid} ارسال شد!", owner_keyboard())
            except Exception:
                send_message(chat_id, "❌ خطا در ارسال!", owner_keyboard())
        else:
            send_message(chat_id, "❌ تیکت یافت نشد!", owner_keyboard())
        clear_all_pending(user_id)
        return True

    pban = db.get("pending_ban", {}).get(user_id, {})
    if pban.get("step") == "waiting_id":
        target = text.strip()
        if not target.isdigit():
            send_message(chat_id, "❌ آیدی باید عددی باشد!", cancel_keyboard())
            return True
        set_pending(user_id, "pending_ban", {"step": "waiting_reason", "target": target})
        send_message(chat_id, "📝 **دلیل مسدودیت را وارد کنید:**", cancel_keyboard())
        return True
    if pban.get("step") == "waiting_reason":
        target = pban["target"]
        reason = text.strip()[:200]
        if not reason:
            send_message(chat_id, "❌ دلیل نمی‌تواند خالی باشد!", cancel_keyboard())
            return True
        with DB_LOCK:
            db.setdefault("banned", [])
            if target not in db["banned"]:
                db["banned"].append(target)
            get_user(target)["ban_reason"] = reason
        save_db_async()
        clear_all_pending(user_id)
        send_message(chat_id, f"🚫 کاربر `{target}` با دلیل «{reason}» مسدود شد!", owner_keyboard())
        kb = {"inline_keyboard": [[{"text": "📩 درخواست رفع مسدودی", "callback_data": "request_unban"}]]}
        try:
            send_message(int(target), f"🚫 **شما مسدود شدید!**\n\n📝 دلیل: {reason}", kb)
        except Exception:
            pass
        return True

    punb = db.get("pending_unban", {}).get(user_id, {})
    if punb.get("step") == "waiting_id":
        target = text.strip()
        with DB_LOCK:
            if target in db.get("banned", []):
                db["banned"].remove(target)
            if target in db.get("users", {}):
                db["users"][target]["ban_reason"] = ""
                db["users"][target]["unban_request_sent"] = False
        save_db_async()
        clear_all_pending(user_id)
        send_message(chat_id, f"✅ کاربر `{target}` رفع مسدود شد!", owner_keyboard())
        return True

    padm = db.get("pending_admin", {}).get(user_id, {})
    if padm.get("step") == "waiting_id":
        target = text.strip()
        if not target.isdigit():
            send_message(chat_id, "❌ آیدی عددی!", cancel_keyboard())
            return True
        with DB_LOCK:
            db.setdefault("admins", [])
            if target not in db["admins"]:
                db["admins"].append(target)
        save_db_async()
        clear_all_pending(user_id)
        send_message(chat_id, f"👑 کاربر `{target}` ادمین شد!", owner_keyboard())
        return True

    pradm = db.get("pending_remove_admin", {}).get(user_id, {})
    if pradm.get("step") == "waiting_id":
        target = text.strip()
        with DB_LOCK:
            if target in db.get("admins", []):
                db["admins"].remove(target)
        save_db_async()
        clear_all_pending(user_id)
        send_message(chat_id, f"🗑️ کاربر `{target}` از ادمینی حذف شد!", owner_keyboard())
        return True

    ppm = db.get("pending_pm", {}).get(user_id, {})
    if ppm.get("step") == "waiting_id":
        target = text.strip()
        if not target.isdigit():
            send_message(chat_id, "❌ آیدی عددی!", cancel_keyboard())
            return True
        set_pending(user_id, "pending_pm", {"step": "waiting_message", "target": target})
        send_message(chat_id, "📝 متن پیام را بفرست:", cancel_keyboard())
        return True
    if ppm.get("step") == "waiting_message":
        target = ppm["target"]
        try:
            r = send_message(int(target), f"📨 **پیام از طرف مدیریت:**\n\n{text}")
            if r.get("ok"):
                send_message(chat_id, f"✅ پیام به `{target}` ارسال شد!", owner_keyboard())
            else:
                send_message(chat_id, "❌ خطا در ارسال!", owner_keyboard())
        except Exception:
            send_message(chat_id, "❌ خطا!", owner_keyboard())
        clear_all_pending(user_id)
        return True

    pui = db.get("pending_user_info", {}).get(user_id, {})
    if pui.get("step") == "waiting_id":
        target = text.strip()
        u = db["users"].get(target)
        if not u:
            send_message(chat_id, "❌ کاربر یافت نشد!", owner_keyboard())
        else:
            send_message(chat_id, f"👤 **مشخصات کاربر**\n\n🆔 `{target}`\n📛 نام: {u.get('first_name', '?')}\n🔗 @{u.get('username') or 'ندارد'}\n🪙 سکه: {u.get('coins', 0):,}\n👥 دعوت: {u.get('invite_count', 0)}\n🚫 مسدود: {'بله' if target in db.get('banned', []) else 'خیر'}\n📝 دلیل مسدودیت: {u.get('ban_reason', 'ندارد')}", owner_keyboard())
        clear_all_pending(user_id)
        return True

    ptr = db.get("pending_transfer", {}).get(user_id, {})
    if ptr.get("step") == "waiting_id":
        target = text.strip()
        if not target.isdigit() or target == str(user_id):
            send_message(chat_id, "❌ آیدی نامعتبر!", cancel_keyboard())
            return True
        set_pending(user_id, "pending_transfer", {"step": "waiting_amount", "target": target})
        send_message(chat_id, "💰 مقدار سکه:", cancel_keyboard())
        return True
    if ptr.get("step") == "waiting_amount":
        try:
            amt = int(convert_number(text))
            if amt <= 0:
                raise ValueError
        except Exception:
            send_message(chat_id, "❌ عدد معتبر!", cancel_keyboard())
            return True
        fee = get_setting("transfer_fee", TRANSFER_FEE)
        if get_coins(user_id) < amt + fee:
            send_message(chat_id, f"❌ موجودی کافی نیست! نیاز: {amt + fee}", cancel_keyboard())
            return True
        remove_coins(user_id, amt + fee)
        add_coins(ptr["target"], amt)
        save_db_async()
        send_message(chat_id, f"✅ {amt:,} سکه به `{ptr['target']}` منتقل شد!\n💸 کارمزد: {fee}", owner_keyboard())
        try:
            send_message(int(ptr["target"]), f"💸 **{amt:,} سکه از طرف مدیریت دریافت کردی!**")
        except Exception:
            pass
        clear_all_pending(user_id)
        return True

    pv = db.get("pending_vip", {}).get(user_id, {})
    if pv.get("step") == "waiting_vip_sin":
        try:
            if text == "-":
                vs = get_setting("vip_sin", 2)
            else:
                vs = int(convert_number(text))
        except Exception:
            send_message(chat_id, "❌ عدد یا - !", cancel_keyboard())
            return True
        set_pending(user_id, "pending_vip", {"step": "waiting_vip_time", "vip_sin": vs})
        send_message(chat_id, "⏰ مدت VIP (دقیقه):", cancel_keyboard())
        return True
    if pv.get("step") == "waiting_vip_time":
        try:
            minutes = int(convert_number(text))
        except Exception:
            send_message(chat_id, "❌ عدد!", cancel_keyboard())
            return True
        expiry = datetime.now().timestamp() + minutes * 60
        code = "VIP-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        with DB_LOCK:
            db.setdefault("vip_users", {})[code] = {"expiry": expiry, "vip_sin": pv["vip_sin"], "used": False}
        save_db_async()
        clear_all_pending(user_id)
        send_message(chat_id, f"✅ **کد VIP ساخته شد!**\n\n🔑 کد: `{code}`\n⏰ مدت: {minutes} دقیقه\n💰 سکه سین VIP: {pv['vip_sin']}", owner_keyboard())
        return True

    if db.get("pending_execute", {}).get(user_id, {}).get("step") == "waiting_code":
        clear_all_pending(user_id)
        send_message(chat_id, "⚠️ قابلیت اجرای کد به دلایل امنیتی غیرفعال است.", owner_keyboard())
        return True
    if db.get("pending_feature", {}).get(user_id, {}).get("step") == "waiting_code":
        clear_all_pending(user_id)
        send_message(chat_id, "⚠️ قابلیت اجرای قابلیت به دلایل امنیتی غیرفعال است.", owner_keyboard())
        return True

    pcs = db.get("pending_coin_setting", {}).get(user_id, {})
    if pcs.get("type"):
        try:
            val = int(convert_number(text))
            with DB_LOCK:
                db["settings"][pcs["type"]] = val
            save_db_async()
            clear_all_pending(user_id)
            kb = limits_keyboard() if pcs["type"] in ("min_sin", "min_member") else settings_keyboard()
            send_message(chat_id, f"✅ **ذخیره شد: {val}**", kb)
        except Exception:
            send_message(chat_id, "❌ **عدد معتبر وارد کن!**", settings_keyboard())
        return True

    pg = db.get("pending_gift", {}).get(user_id, {})
    if pg.get("step") == "waiting_coins":
        try:
            coins = int(convert_number(text))
            set_pending(user_id, "pending_gift", {"step": "waiting_capacity", "coins": coins})
            send_message(chat_id, "👥 **ظرفیت چند نفر؟**", cancel_keyboard())
        except Exception:
            send_message(chat_id, "❌ عدد معتبر!", cancel_keyboard())
        return True
    if pg.get("step") == "waiting_capacity":
        try:
            cap = int(convert_number(text))
            code = "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
            with DB_LOCK:
                db.setdefault("gift_codes", {})[code] = {"coins": pg["coins"], "capacity": cap, "used_by": [], "used": 0}
            save_db_async()
            clear_all_pending(user_id)
            send_message(chat_id, f"🎁 **کد هدیه ساخته شد!**\n\nکد: `{code}`\n💰 {pg['coins']:,} سکه\n👥 {cap} نفر", owner_keyboard())
        except Exception:
            send_message(chat_id, "❌ عدد معتبر!", cancel_keyboard())
        return True
    if pg.get("step") == "waiting_invite_reward":
        try:
            val = int(convert_number(text))
            with DB_LOCK:
                db["settings"]["invite_reward"] = val
            save_db_async()
            clear_all_pending(user_id)
            send_message(chat_id, f"✅ **سکه دعوت به {val} تغییر یافت!**", owner_keyboard())
        except Exception:
            send_message(chat_id, "❌ عدد معتبر!", owner_keyboard())
        return True
    if pg.get("step") == "waiting_banner":
        with DB_LOCK:
            db["join_banner"] = {"text": text}
        save_db_async()
        clear_all_pending(user_id)
        send_message(chat_id, "✅ **بنر تغییر کرد!**", owner_keyboard())
        return True

    pp = db.get("pending_packet", {}).get(user_id, {})
    if pp.get("step") == "waiting_coins":
        try:
            coins = int(convert_number(text))
            set_pending(user_id, "pending_packet", {"step": "waiting_capacity", "coins": coins})
            send_message(chat_id, "👥 **ظرفیت چند نفر؟**", cancel_keyboard())
        except Exception:
            send_message(chat_id, "❌ عدد معتبر!", cancel_keyboard())
        return True
    if pp.get("step") == "waiting_capacity":
        try:
            cap = int(convert_number(text))
            set_pending(user_id, "pending_packet", {**pp, "step": "waiting_text", "capacity": cap})
            send_message(chat_id, "📝 **متن پاکت را وارد کنید:**", cancel_keyboard())
        except Exception:
            send_message(chat_id, "❌ عدد معتبر!", cancel_keyboard())
        return True
    if pp.get("step") == "waiting_text":
        set_pending(user_id, "pending_packet", {**pp, "step": "waiting_time", "text": text.strip()})
        send_message(chat_id, "⏰ **چند ثانیه دیگه؟** (0 = الان)", cancel_keyboard())
        return True
    if pp.get("step") == "waiting_time":
        try:
            seconds = int(convert_number(text))
            coins = pp["coins"]
            cap = pp["capacity"]
            ptext = pp["text"]
            pid = str(int(time.time() * 1000))
            if seconds <= 0:
                with DB_LOCK:
                    db.setdefault("coin_packets", {})[pid] = {"coins": coins, "capacity": cap, "text": ptext, "used_by": []}
                kb = {"inline_keyboard": [[{"text": "🎁 باز کردن پاکت", "callback_data": f"packet_{pid}"}]]}
                send_message(CHANNEL_ID, f"🎁 **سکه پاکت**\n\n{ptext}\n\n💰 هر نفر: {coins} سکه\n👥 ظرفیت: {cap}", kb)
                send_message(chat_id, "✅ **پاکت الان ارسال شد!**", owner_keyboard())
            else:
                scheduled_time = datetime.now() + timedelta(seconds=seconds)
                with DB_LOCK:
                    db.setdefault("pending_packet_time", {})[pid] = {"coins": coins, "capacity": cap, "text": ptext, "scheduled_time": str(scheduled_time), "channel": CHANNEL_ID}
                send_message(chat_id, f"✅ **پاکت زمان‌بندی شد!** (تا {seconds} ثانیه)", owner_keyboard())
            clear_all_pending(user_id)
        except Exception:
            send_message(chat_id, "❌ عدد معتبر!", cancel_keyboard())
        return True

    pac = db.get("pending_add_coins", {}).get(user_id, {})
    if pac.get("step") == "waiting_amount":
        try:
            amount = int(convert_number(text))
            count = 0
            with DB_LOCK:
                for uid in list(db["users"].keys()):
                    db["users"][uid]["coins"] = db["users"][uid].get("coins", 0) + amount
                    count += 1
            save_db_async()
            clear_all_pending(user_id)
            send_message(chat_id, f"✅ **{amount} سکه به {count} کاربر اضافه شد!**", owner_keyboard())
        except Exception:
            send_message(chat_id, "❌ عدد معتبر!", cancel_keyboard())
        return True

    pbc = db.get("pending_broadcast", {}).get(user_id, {})
    if pbc.get("step") == "waiting_message":
        clear_all_pending(user_id)
        send_message(chat_id, "📢 **ارسال شروع شد...**", owner_keyboard())
        executor.submit(broadcast_worker, user_id, text)
        return True

    pbg = db.get("pending_broadcast_groups", {}).get(user_id, {})
    if pbg.get("step") == "waiting_message":
        clear_all_pending(user_id)
        send_message(chat_id, "📢 **ارسال به گروه‌ها شروع شد...**", owner_keyboard())
        executor.submit(broadcast_to_groups_worker, user_id, text)
        return True

    pfa = db.get("pending_forward_all", {}).get(user_id, {})
    if pfa.get("step") == "waiting_forward":
        # ===== رفع باگ: from_chat_id = chat_id (نه forward_from_chat) =====
        from_chat_id = chat_id
        msg_id = message["message_id"]
        clear_all_pending(user_id)
        send_message(chat_id, "🚀 **شروع شد...**", owner_keyboard())
        executor.submit(forward_to_all_worker, user_id, from_chat_id, msg_id)
        return True

    psc = db.get("pending_send_to_channel", {}).get(user_id, {})
    if psc.get("step") == "waiting_link":
        link = text.strip()
        if "ble.ir/" in link:
            cu = "@" + link.split("ble.ir/")[-1].strip("/")
        elif link.startswith("@"):
            cu = link
        else:
            send_message(chat_id, "❌ **لینک نامعتبر!**", cancel_keyboard())
            return True
        ci = get_chat(cu)
        if not ci.get("ok"):
            send_message(chat_id, "❌ **کانال پیدا نشد!**", cancel_keyboard())
            return True
        tcid = ci["result"]["id"]
        set_pending(user_id, "pending_send_to_channel", {"step": "waiting_text", "chat_id": tcid})
        send_message(chat_id, "📝 **متن پیام را وارد کنید:**", cancel_keyboard())
        return True
    if psc.get("step") == "waiting_text":
        tcid = psc["chat_id"]
        result = send_message(tcid, text)
        clear_all_pending(user_id)
        send_message(chat_id, "✅ **ارسال شد!**" if result.get("ok") else "❌ **خطا!**", owner_keyboard())
        return True

    ppo = db.get("pending_poll", {}).get(user_id, {})
    if ppo.get("step") == "waiting_question":
        set_pending(user_id, "pending_poll", {"step": "waiting_options", "question": text})
        send_message(chat_id, "📝 **جواب‌ها (هر خط یه جواب):**", cancel_keyboard())
        return True
    if ppo.get("step") == "waiting_options":
        options = [opt.strip() for opt in text.strip().split("\n") if opt.strip()]
        if len(options) < 2:
            send_message(chat_id, "❌ **حداقل ۲ جواب!**", cancel_keyboard())
            return True
        with DB_LOCK:
            db["poll_counter"] = db.get("poll_counter", 0) + 1
            poll_id = str(db["poll_counter"])
            db.setdefault("polls", {})[poll_id] = {"question": ppo["question"], "options": options, "votes": {opt: [] for opt in options}, "creator": user_id}
        save_db_async()
        kb_rows = [[{"text": opt, "callback_data": f"poll_vote_{poll_id}_{i}"}] for i, opt in enumerate(options)]
        kb = {"inline_keyboard": kb_rows}
        sent = send_message(CHANNEL_ID, f"📊 **نظرسنجی**\n\n❓ {ppo['question']}\n\n🔘 **رای بده:**", kb)
        if sent.get("ok"):
            with DB_LOCK:
                db["polls"][poll_id]["message_id"] = sent["result"]["message_id"]
        clear_all_pending(user_id)
        send_message(chat_id, "✅ **نظرسنجی ساخته شد!**", owner_keyboard())
        return True

    pcp = db.get("pending_channel_post", {}).get(user_id, {})
    if pcp.get("step") == "waiting_text":
        set_pending(user_id, "pending_channel_post", {"step": "waiting_seconds", "text": text})
        send_message(chat_id, "⏰ **چند ثانیه دیگه؟**", cancel_keyboard())
        return True
    if pcp.get("step") == "waiting_seconds":
        try:
            seconds = int(convert_number(text))
            scheduled_time = datetime.now() + timedelta(seconds=seconds)
            pid = str(int(time.time() * 1000))
            with DB_LOCK:
                db.setdefault("scheduled_posts", {})[pid] = {"text": pcp["text"], "scheduled_time": str(scheduled_time), "channel": CHANNEL_ID}
            clear_all_pending(user_id)
            save_db_async()
            send_message(chat_id, f"✅ **پست زمان‌بندی شد!** (تا {seconds} ثانیه)", owner_keyboard())
        except Exception:
            send_message(chat_id, "❌ عدد معتبر!", cancel_keyboard())
        return True

    return False

# ============================ Owner Buttons ============================
def handle_owner_buttons(user_id, chat_id, text):
    if text == "⚙️ تنظیم سکه":
        send_message(chat_id, "⚙️ **تنظیم سکه**:", settings_keyboard())
        return True
    if text == "⚙️ تنظیم محدودیت‌ها":
        send_message(chat_id, "⚙️ **تنظیم محدودیت‌ها**:", limits_keyboard())
        return True
    mapping = {
        "👁️ سکه دیدم": "seen_reward", "📝 سکه سفارش سین": "sin_cost",
        "👥 سکه سفارش عضو": "member_cost", "🪙 سکه عضو معمولی": "member_normal_reward",
        "🛡️ سکه عضو تضمینی": "member_guaranteed_reward", "💎 سکه VIP": "vip_sin",
        "💎 سکه VIP عضو تضمینی": "vip_member_guaranteed",
        "💎 سکه VIP عضو معمولی": "vip_member_normal",
        "🎁 هدیه روزانه VIP": "vip_daily_gift",
        "👥 سکه دعوت VIP": "vip_invite_reward",
        "💸 کارمزد انتقال": "transfer_fee",
        "🎁 هدیه شروع": "start_gift", "📅 هدیه روزانه": "daily_gift",
        "👥 سکه دعوت": "invite_reward", "🎡 زمان گردونه": "wheel_cooldown",
        "⏰ مدت تضمینی": "guaranteed_hours", "💸 جریمه تضمینی": "guaranteed_penalty",
        "↩️ برگشت تضمینی": "guaranteed_refund", "⏳ کول‌داون تضمینی": "guaranteed_cooldown",
        "👥 هزینه عضو تضمینی": "guaranteed_cost", "⚠️ جریمه عضو معمولی": "normal_member_penalty",
        "⏰ مدت عضو معمولی": "normal_member_hours", "🪙 سکه جریمه معمولی": "normal_member_coin_penalty",
        "📝 حداقل سین": "min_sin", "👥 حداقل عضو": "min_member",
    }
    if text in mapping:
        key = mapping[text]
        cur = get_setting(key, 0)
        set_pending(user_id, "pending_coin_setting", {"type": key})
        send_message(chat_id, f"✏️ **{text}**\n\nمقدار فعلی: {cur}\n\nمقدار جدید را وارد کنید:", limits_keyboard() if key in ("min_sin", "min_member") else settings_keyboard())
        return True
    if text == "🚫 مسدود کردن":
        set_pending(user_id, "pending_ban", {"step": "waiting_id"})
        send_message(chat_id, "🚫 **آیدی عددی کاربر را وارد کنید:**", cancel_keyboard())
        return True
    if text == "✅ رفع مسدودیت":
        set_pending(user_id, "pending_unban", {"step": "waiting_id"})
        send_message(chat_id, "✅ **آیدی عددی کاربر را وارد کنید:**", cancel_keyboard())
        return True
    if text == "👑 افزودن ادمین" and user_id == str(OWNER_ID):
        set_pending(user_id, "pending_admin", {"step": "waiting_id"})
        send_message(chat_id, "👑 **آیدی عددی کاربر را وارد کنید:**", cancel_keyboard())
        return True
    if text == "🗑️ حذف ادمین" and user_id == str(OWNER_ID):
        set_pending(user_id, "pending_remove_admin", {"step": "waiting_id"})
        send_message(chat_id, "🗑️ **آیدی عددی کاربر را وارد کنید:**", cancel_keyboard())
        return True
    if text == "📨 پیام به کاربر":
        set_pending(user_id, "pending_pm", {"step": "waiting_id"})
        send_message(chat_id, "📨 **آیدی عددی کاربر را وارد کنید:**", cancel_keyboard())
        return True
    if text == "👤 مشخصات کاربر":
        set_pending(user_id, "pending_user_info", {"step": "waiting_id"})
        send_message(chat_id, "🆔 **آیدی عددی کاربر را وارد کنید:**", cancel_keyboard())
        return True
    if text == "💸 انتقال سکه" and user_id == str(OWNER_ID):
        fee = get_setting("transfer_fee", TRANSFER_FEE)
        set_pending(user_id, "pending_transfer", {"step": "waiting_id"})
        send_message(chat_id, f"🆔 **آیدی مقصد را وارد کنید:**\n\n💸 کارمزد: {fee}", cancel_keyboard())
        return True
    if text == "⭐ ویژه VIP":
        set_pending(user_id, "pending_vip", {"step": "waiting_vip_sin"})
        send_message(chat_id, "💰 **سکه سین VIP چند باشد؟** (یا - برای پیش‌فرض)", cancel_keyboard())
        return True
    if text == "💻 اجرای کد":
        set_pending(user_id, "pending_execute", {"step": "waiting_code"})
        send_message(chat_id, "💻 **کد را وارد کنید:** (غیرفعال به دلایل امنیتی)", cancel_keyboard())
        return True
    if text == "💻 اجرای قابلیت":
        set_pending(user_id, "pending_feature", {"step": "waiting_code"})
        send_message(chat_id, "💻 **کد قابلیت را وارد کنید:** (غیرفعال به دلایل امنیتی)", cancel_keyboard())
        return True
    if text == "📊 آمار پیشرفته":
        total_users = len(db["users"])
        total_coins = sum(u.get("coins", 0) for u in db["users"].values())
        spent = db["stats"].get("total_coins_spent", 0)
        active_orders = len([o for o in db["orders"].values() if o["status"] == "active"])
        active_members = len([o for o in db["member_orders"].values() if o["status"] == "active"])
        guaranteed_count = len([o for o in db["member_orders"].values() if o.get("order_type") == "guaranteed" and o["status"] == "active"])
        total_groups = len(db.get("group_targets", {}))
        send_message(chat_id, f"📊 **آمار پیشرفته**\n\n👥 کل کاربران: {total_users}\n💰 سکه در گردش: {total_coins:,}\n💸 سکه خرج شده: {spent:,}\n📝 سفارش فعال سین: {active_orders}\n👥 سفارش فعال عضو: {active_members}\n🛡️ تضمینی: {guaranteed_count}\n👥 گروه‌های ثبت‌شده: {total_groups}\n🚫 بن: {len(db.get('banned', []))}\n👑 ادمین: {len(db.get('admins', []))}", owner_keyboard())
        return True
    if text == "📊 آمار کل":
        stats = db["stats"]
        send_message(chat_id, f"📊 **آمار کل**\n\n👥 کاربران: {len(db['users'])}\n📝 سفارش سین: {stats['total_orders']}\n✅ تکمیل سین: {stats['completed_orders']}\n👥 سفارش عضو: {stats.get('total_members', 0)}\n✅ تکمیل عضو: {stats.get('completed_members', 0)}\n💸 کارمزد: {stats.get('owner_earnings', 0)}", owner_keyboard())
        return True
    if text == "🎁 ساخت کد هدیه":
        set_pending(user_id, "pending_gift", {"step": "waiting_coins"})
        send_message(chat_id, "💰 **چند سکه؟**", owner_keyboard())
        return True
    if text == "📢 پیام همگانی":
        set_pending(user_id, "pending_broadcast", {"step": "waiting_message"})
        send_message(chat_id, "📢 **متن پیام همگانی رو بفرست:**", cancel_keyboard())
        return True
    if text == "📢 پیام به گروه‌ها":
        set_pending(user_id, "pending_broadcast_groups", {"step": "waiting_message"})
        send_message(chat_id, "📢 **متن پیام رو بفرست:**", cancel_keyboard())
        return True
    if text == "🚀 هدایت همگانی":
        set_pending(user_id, "pending_forward_all", {"step": "waiting_forward"})
        send_message(chat_id, "🚀 **پیام را فوروارد کنید:**", cancel_keyboard())
        return True
    if text == "📢 ارسال به کانال":
        set_pending(user_id, "pending_send_to_channel", {"step": "waiting_link"})
        send_message(chat_id, "📢 **لینک کانال را وارد کنید:**", cancel_keyboard())
        return True
    if text == "📊 نظرسنجی":
        set_pending(user_id, "pending_poll", {"step": "waiting_question"})
        send_message(chat_id, "📊 **سوال نظرسنجی را وارد کنید:**", cancel_keyboard())
        return True
    if text == "⏰ پست زمان‌بندی":
        set_pending(user_id, "pending_channel_post", {"step": "waiting_text"})
        send_message(chat_id, "📝 **متن پست را وارد کنید:**", cancel_keyboard())
        return True
    if text == "🎁 سکه پاکت":
        set_pending(user_id, "pending_packet", {"step": "waiting_coins"})
        send_message(chat_id, "💰 **چند سکه؟**", cancel_keyboard())
        return True
    if text == "🎁 تغییر سکه دعوت":
        set_pending(user_id, "pending_gift", {"step": "waiting_invite_reward"})
        send_message(chat_id, f"🎁 **سکه دعوت**\n\nمقدار فعلی: {get_setting('invite_reward', INVITE_REWARD)}\n\nمقدار جدید:", owner_keyboard())
        return True
    if text == "✏️ تغییر بنر دعوت":
        set_pending(user_id, "pending_gift", {"step": "waiting_banner"})
        send_message(chat_id, f"✏️ **بنر فعلی:**\n\n{db.get('join_banner', {}).get('text', '')}\n\n📝 **متن جدید:**", cancel_keyboard())
        return True
    if text == "💰 افزودن سکه به همه":
        set_pending(user_id, "pending_add_coins", {"step": "waiting_amount"})
        send_message(chat_id, "💰 **چند سکه؟**", owner_keyboard())
        return True
    if text == "🏆 رتبه‌بندی":
        us = sorted(db["users"].items(), key=lambda x: x[1]["coins"], reverse=True)[:30]
        msg = "🏆 **رتبه‌بندی ۳۰ نفر برتر:**\n\n"
        for i, (uid, d) in enumerate(us, 1):
            un = d.get("username") or "کاربر"
            msg += f"{i}. @{un}\n   🆔 `{uid}`\n   🪙 {d.get('coins', 0):,} سکه\n   👥 {d.get('invite_count', 0)} دعوت\n─────────────────\n"
        send_message(chat_id, msg, owner_keyboard())
        return True
    if text == "🛡️ ضدتقلب":
        banned_count = len(db.get("banned", []))
        send_message(chat_id, f"🛡️ **ضدتقلب**\n\n🚫 تعداد مسدود: {banned_count}", owner_keyboard())
        return True
    return False

# ============================ Callback Handler ============================
def handle_callback(callback):
    try:
        callback_id = callback["id"]
        data = callback["data"]
        user_id = str(callback["from"]["id"])
        message = callback.get("message", {})
        chat_id = message.get("chat", {}).get("id", CHANNEL_ID)
        if data.startswith(("unban_approve_", "unban_reject_")):
            if user_id != str(OWNER_ID):
                answer_callback(callback_id, "❌ دسترسی ندارید!", show_alert=True); return
        if data.startswith(("ticket_reply_", "ticket_reject_", "ticket_next_")):
            if user_id != str(OWNER_ID) and not is_admin(user_id):
                answer_callback(callback_id, "❌ دسترسی ندارید!", show_alert=True); return
        if is_banned(user_id) and not data.startswith("request_unban") and not data.startswith("unban_"):
            answer_callback(callback_id, "🚫 شما مسدود هستید.", show_alert=True); return
        if data == "check_join":
            if check_all_joins(user_id):
                user = get_user(user_id)
                if not user.get("got_start_gift"):
                    add_coins(user_id, get_setting("start_gift", START_GIFT))
                    with DB_LOCK:
                        user["got_start_gift"] = True
                    save_db_async()
                    answer_callback(callback_id, f"✅ عضو شدی! 🎁 {get_setting('start_gift', START_GIFT)} سکه!")
                    send_message(user_id, f"✅ **عضو شدی!** 🎉\n\n🎁 {get_setting('start_gift', START_GIFT)} سکه هدیه!", main_keyboard(user_id))
                else:
                    answer_callback(callback_id, "✅ عضو شدی!")
                    send_message(user_id, "✅ **حالا استفاده کن!**", main_keyboard(user_id))
                inviter_id = user.get("invited_by")
                if inviter_id and inviter_id != user_id and not user.get("invite_reward_paid"):
                    try:
                        with DB_LOCK:
                            inviter = get_user(inviter_id)
                            add_coins(inviter_id, get_setting("invite_reward", INVITE_REWARD))
                            inviter["invite_count"] = inviter.get("invite_count", 0) + 1
                            user["invite_reward_paid"] = True
                        save_db_async()
                        send_message(int(inviter_id), f"🎉 **کاربر عضو کانال هم شد!**\n\n👤 کاربر: {user.get('username') or user_id}\n🎁 **{get_setting('invite_reward', INVITE_REWARD)} سکه بهت اهدا شد!** 💰\n💰 موجودی: {get_coins(inviter_id):,} سکه")
                    except Exception:
                        pass
            else:
                answer_callback(callback_id, "❌ هنوز عضو نشدی!", show_alert=True)
                must_join(user_id)
            return
        if data == "back_to_main":
            answer_callback(callback_id)
            send_message(user_id, "🏠 **منوی اصلی:**", main_keyboard(user_id))
            return
        if data == "copy_id":
            # ===== کپی آیدی با copy_text (طبق مستندات بله) =====
            answer_callback(callback_id, "✅ آیدی کپی شد!", show_alert=True)
            return
        if data == "spin_wheel":
            can, remaining = can_spin_wheel(user_id)
            if not can:
                h = remaining // 3600
                m = (remaining % 3600) // 60
                s = remaining % 60
                answer_callback(callback_id, f"⏰ صبر! {h}h {m}m {s}s", show_alert=True); return
            prize = spin_wheel()
            user = get_user(user_id)
            with DB_LOCK:
                user["last_wheel"] = str(datetime.now())
            if prize["coins"] == 0:
                save_db_async()
                answer_callback(callback_id, "😢 پوچ! 🍀 دفعه بعد!", show_alert=True); return
            add_coins(user_id, prize["coins"])
            save_db_async()
            answer_callback(callback_id, f"🎉 {prize['emoji']} {prize['coins']} سکه!", show_alert=True)
            return
        if data.startswith("packet_"):
            pid = data.replace("packet_", "")
            if pid not in db.get("coin_packets", {}):
                answer_callback(callback_id, "❌ نیست!", show_alert=True); return
            p = db["coin_packets"][pid]
            if str(user_id) in p["used_by"]:
                answer_callback(callback_id, "⚠️ قبلاً باز کردی!", show_alert=True); return
            if len(p["used_by"]) >= p["capacity"]:
                answer_callback(callback_id, "😢 دیر رسیدی!", show_alert=True); return
            p["used_by"].append(str(user_id))
            amount = p.get("coins", 0)
            add_coins(user_id, amount)
            save_db_async()
            answer_callback(callback_id, f"🎉 {amount} سکه گرفتی!", show_alert=True)
            return
        if data.startswith("seen_"):
            oid = data.replace("seen_", "")
            if oid not in db["orders"]:
                answer_callback(callback_id, "❌ نیست!"); return
            order = db["orders"][oid]
            if order["status"] != "active":
                answer_callback(callback_id, "✅ تکمیل شده!"); return
            if str(user_id) in db["seen_records"].get(oid, []):
                answer_callback(callback_id, "⚠️ قبلاً دیدم زدی!"); return
            with DB_LOCK:
                db["seen_records"][oid].append(str(user_id))
                order["seen_count"] += 1
            reward = get_setting("seen_reward", SEEN_REWARD)
            if is_vip(user_id):
                reward = get_setting("vip_sin", 2)
            add_coins(user_id, reward)
            ns = order["seen_count"]
            count = order["count"]
            onum = order.get("order_number", "?")
            answer_callback(callback_id, f"👁️ +{reward} سکه! 💰 موجودی: {get_coins(user_id):,}")
            if order.get("reply_message_id"):
                kb = {"inline_keyboard": [[{"text": "👁️ دیدم", "callback_data": f"seen_{oid}"}, {"text": "🤖 ربات", "url": BOT_LINK}], [{"text": "🚨 گزارش", "callback_data": f"report_{oid}"}]]}
                try:
                    edit_message_text(CHANNEL_ID, order["reply_message_id"], f"📋 **سفارش سین**\n\n👤 درخواستی: {count}\n👁️ خورده: {ns}\n#{onum}", kb)
                except Exception:
                    pass
            if ns >= count:
                order["status"] = "completed"
                db["stats"]["completed_orders"] += 1
                save_db_async()
                for _ in range(3):
                    r = delete_message(CHANNEL_ID, order["message_id"])
                    if r.get("ok"):
                        db["stats"]["deleted_messages"] = db["stats"].get("deleted_messages", 0) + 1
                        break
                    time.sleep(0.5)
                if order.get("reply_message_id"):
                    for _ in range(3):
                        r = delete_message(CHANNEL_ID, order["reply_message_id"])
                        if r.get("ok"):
                            db["stats"]["deleted_messages"] = db["stats"].get("deleted_messages", 0) + 1
                            break
                        time.sleep(0.5)
                try:
                    send_message(int(order["user_id"]), f"🎉 **تبریک داداش!**\n\n🔢 **{count}** سین درخواستی تو کامل خورد!\n📩 پیام از کانال حذف شد.", main_keyboard(order["user_id"]))
                except Exception:
                    pass
            save_db_async()
            return
        if data.startswith("mjoin_"):
            mid = data.replace("mjoin_", "")
            if mid not in db["member_orders"]:
                answer_callback(callback_id, "❌ نیست!", show_alert=True); return
            order = db["member_orders"][mid]
            if order["status"] != "active":
                answer_callback(callback_id, "✅ تکمیل شده!", show_alert=True); return
            if str(user_id) in db["member_records"].get(mid, []):
                answer_callback(callback_id, "⚠️ قبلاً عضو شدی!", show_alert=True); return
            if order.get("user_id") == str(user_id):
                answer_callback(callback_id, "❌ توی سفارش خودت نشو!", show_alert=True); return
            tcid = order["chat_id"]
            if order.get("order_type") == "guaranteed":
                user_t = get_user(user_id)
                times = user_t.get("last_guaranteed_times", {})
                last = times.get(str(tcid))
                if last:
                    try:
                        lt = datetime.fromisoformat(last)
                        cooldown = get_setting("guaranteed_cooldown", GUARANTEED_COOLDOWN)
                        diff = (datetime.now() - lt).total_seconds()
                        if diff < cooldown:
                            rem = int(cooldown - diff)
                            answer_callback(callback_id, f"⏰ صبر! {rem // 60}m {rem % 60}s", show_alert=True); return
                    except Exception:
                        pass
            ms = get_chat_member(tcid, user_id)
            if not ms.get("ok"):
                answer_callback(callback_id, "❌ خطا در بررسی عضویت!", show_alert=True); return
            res = ms["result"]
            status = res["status"]
            if status in ("member", "administrator", "creator"):
                is_member = True
            elif status == "restricted":
                is_member = res.get("is_member", False)
            else:
                is_member = False
            if not is_member:
                # ===== نوتیفیکیشن جدید (فقط برای عضو نشده) =====
                answer_callback(callback_id, "❌ هنوز عضو نشدی!", show_alert=True)
                type_label = "کانال" if order.get("chat_type") == "channel" else "گروه"
                kb = {"inline_keyboard": [
                    [{"text": f"🔗 عضویت در {type_label}", "url": order.get("channel_url", order["link"])}],
                    [{"text": "✅ عضو شدم", "callback_data": f"mjoin_{mid}"}],
                ]}
                send_message(user_id, f"❌ **هنوز عضو نشدی!**\n\n📢 لطفاً اول عضو {type_label} شو، بعد دکمه «✅ عضو شدم» رو بزن.", kb)
                return
            # ===== عضو شد - پاداش با در نظر گرفتن VIP =====
            with DB_LOCK:
                db["member_records"].setdefault(mid, []).append(str(user_id))
                order["seen_count"] += 1
            reward = order.get("reward", MEMBER_NORMAL_REWARD)
            if is_vip(user_id):
                if order.get("order_type") == "guaranteed":
                    reward = get_setting("vip_member_guaranteed", 14)
                else:
                    reward = get_setting("vip_member_normal", 6)
            add_coins(user_id, reward)
            user = get_user(user_id)
            if order.get("order_type") == "guaranteed":
                with DB_LOCK:
                    user.setdefault("last_guaranteed_times", {})[str(tcid)] = str(datetime.now())
                    hours = get_setting("guaranteed_hours", GUARANTEED_HOURS)
                    deadline = datetime.now() + timedelta(hours=hours)
                    user.setdefault("guaranteed_members", {})[mid] = {"joined_at": str(datetime.now()), "deadline": str(deadline)}
                save_db_async()
            ns = order["seen_count"]
            count = order["count"]
            mnum = order.get("order_number", "?")
            answer_callback(callback_id, f"🎉 **عضوی شدی!** +{reward} سکه 💰 موجودی: {get_coins(user_id):,}", show_alert=True)
            if order.get("message_id"):
                tname = "معمولی" if order.get("order_type") == "normal" else "تضمینی"
                type_label = "کانال" if order.get("chat_type") == "channel" else "گروه"
                kb = {"inline_keyboard": [[{"text": f"🪙 {reward} سکه!", "callback_data": f"info_{mid}"}], [{"text": f"🔗 عضویت در {type_label}", "url": order.get("channel_url", order["link"])}, {"text": "✅ عضو شدم", "callback_data": f"mjoin_{mid}"}], [{"text": "🚨 گزارش", "callback_data": f"mreport_{mid}"}, {"text": "🤖 ربات", "url": BOT_LINK}]]}
                try:
                    edit_message_text(CHANNEL_ID, order["message_id"], f"📋 **سفارش عضو ({type_label}) - {tname}**\n\n🔗 {order['link']}\n👥 درخواستی: {count}\n✅ عضو شده: {ns}\n#{mnum}", kb)
                except Exception:
                    pass
            if ns >= count:
                order["status"] = "completed"
                db["stats"]["completed_members"] = db["stats"].get("completed_members", 0) + 1
                save_db_async()
                if order.get("message_id"):
                    for _ in range(3):
                        r = delete_message(CHANNEL_ID, order["message_id"])
                        if r.get("ok"):
                            db["stats"]["deleted_messages"] = db["stats"].get("deleted_messages", 0) + 1
                            break
                        time.sleep(0.5)
                try:
                    send_message(int(order["user_id"]), f"🎉 **تبریک!**\n\n👥 **{count}** عضو کامل شد!\n📩 پیام از کانال حذف شد.", main_keyboard(order["user_id"]))
                except Exception:
                    pass
            save_db_async()
            return
        if data == "admin_done":
            pm = db.get("pending_members", {}).get(user_id, {})
            if pm.get("step") != "waiting_admin":
                answer_callback(callback_id, "❌ درخواست منقضی شده!", show_alert=True); return
            cu = pm.get("chat_username", "")
            ci = get_chat(cu)
            if not ci.get("ok"):
                answer_callback(callback_id, "❌ لینک نامعتبره!", show_alert=True); return
            tcid = ci["result"]["id"]
            chat_type = ci["result"].get("type", "channel")
            if chat_type not in ("channel", "group", "supergroup"):
                answer_callback(callback_id, "❌ فقط کانال یا گروه!", show_alert=True); return
            ms = get_chat_member(tcid, int(TOKEN.split(":")[0]))
            if not (ms.get("ok") and ms["result"]["status"] in ("administrator", "creator")):
                answer_callback(callback_id, "❌ هنوز ادمین نشدم!", show_alert=True); return
            link = pm["link"]
            channel_url = pm["channel_url"]
            set_pending(user_id, "pending_members", {"step": "waiting_type", "link": link, "chat_id": tcid, "chat_type": chat_type, "channel_url": channel_url})
            answer_callback(callback_id, "✅ ادمین تأیید شد!")
            type_label = "کانال" if chat_type == "channel" else "گروه"
            send_message(user_id, f"📥 **نوع عضویت را انتخاب کنید ({type_label}):**\n\n━━━━━━━━━━━━━━━━\n🥉 **۱. نوع معمولی**\n💰 هزینه هر عضو: {get_setting('member_cost', MEMBER_COST)} سکه\n👤 کاربر می‌تونه هر وقت ترک کنه\n⭐ بستگی به جذابیت کانال/گروهت داره\n━━━━━━━━━━━━━━━━\n🥇 **۲. نوع تضمینی**\n💰 هزینه هر عضو: {get_setting('guaranteed_cost', 10)} سکه\n🛡️ کاربر {get_setting('guaranteed_hours', 48)} ساعت بمونه\n❌ اگه زودتر ترک کنه\n→ کاربر جریمه میشه\n→ سکه به شما برگشت\n━━━━━━━━━━━━━━━━\n\n🔢 لطفاً عدد ۱ یا ۲ را وارد کنید:", cancel_keyboard())
            return
        if data == "request_unban":
            if not is_banned(user_id):
                answer_callback(callback_id, "شما مسدود نیستید."); return
            u = get_user(user_id)
            if u.get("unban_request_sent"):
                answer_callback(callback_id, "⏳ قبلاً درخواست دادی.", show_alert=True); return
            set_pending(user_id, "pending_unban_request", {"step": "waiting_reason"})
            answer_callback(callback_id, "📝 دلیلت رو بنویس.", show_alert=True)
            send_message(user_id, "📝 **لطفاً دلیل خود را برای رفع مسدودی بنویسید:**", cancel_keyboard())
            return
        if data.startswith("unban_approve_"):
            target = data.replace("unban_approve_", "")
            with DB_LOCK:
                if target in db.get("banned", []):
                    db["banned"].remove(target)
                if target in db.get("users", {}):
                    db["users"][target]["ban_reason"] = ""
                    db["users"][target]["unban_request_sent"] = False
                    db["admin_warnings"].pop(target, None)
            save_db_async()
            answer_callback(callback_id, "✅ رفع مسدودی انجام شد.")
            send_message(int(target), "✅ **شما با موفقیت رفع مسدود شدید!**\n\n🙏 لطفاً دوباره آن را تکرار نکنید.\n⚠️ اگر دوباره تکرار کنید، ممکن است دیگر رفع مسدود نشوید.")
            return
        if data.startswith("unban_reject_"):
            target = data.replace("unban_reject_", "")
            answer_callback(callback_id, "❌ رد شد.")
            send_message(int(target), "❌ **درخواست رفع مسدودی شما رد شد.**")
            return
        if data.startswith("ticket_reply_"):
            tid = data.replace("ticket_reply_", "")
            if tid not in db.get("support_tickets", {}):
                answer_callback(callback_id, "❌ نیست!", show_alert=True); return
            set_pending(user_id, "pending_support_reply", {"step": "waiting_reply", "ticket_id": tid})
            answer_callback(callback_id, "📝 جوابت رو بفرست", show_alert=True)
            send_message(user_id, "📝 **پاسخ را وارد کنید:**", cancel_keyboard())
            return
        if data.startswith("ticket_reject_"):
            tid = data.replace("ticket_reject_", "")
            if tid in db.get("support_tickets", {}):
                db["support_tickets"][tid]["status"] = "rejected"
                save_db_async()
            answer_callback(callback_id, "❌ رد شد!", show_alert=True)
            return
        if data.startswith("report_"):
            oid = data.replace("report_", "")
            if oid not in db["orders"]:
                answer_callback(callback_id, "❌ نیست!", show_alert=True); return
            order = db["orders"][oid]
            rn = callback["from"].get("username", "نامشخص")
            answer_callback(callback_id, "🚨 ثبت شد!", show_alert=True)
            try: send_message(int(OWNER_ID), f"🚨 **گزارش سین**\n\n👤 @{rn} (`{user_id}`)\n👤 سفارش: `{order['user_id']}`\n📝 #{order.get('order_number', '?')}\n🔗 `{order['message_id']}`")
            except Exception: pass
            return
        if data.startswith("mreport_"):
            mid = data.replace("mreport_", "")
            if mid not in db["member_orders"]:
                answer_callback(callback_id, "❌ نیست!", show_alert=True); return
            order = db["member_orders"][mid]
            rn = callback["from"].get("username", "نامشخص")
            answer_callback(callback_id, "🚨 ثبت شد!", show_alert=True)
            try: send_message(int(OWNER_ID), f"🚨 **گزارش عضو**\n\n👤 @{rn} (`{user_id}`)\n👤 سفارش: `{order['user_id']}`\n📝 #{order.get('order_number', '?')}\n🔗 {order['link']}")
            except Exception: pass
            return
        if data.startswith("info_"):
            mid = data.replace("info_", "")
            o = db["member_orders"].get(mid, {})
            reward = o.get("reward", 3)
            if o.get("order_type") == "guaranteed":
                answer_callback(callback_id, f"🪙 {reward} سکه! باید {get_setting('guaranteed_hours', 48)} ساعت بمونی!", show_alert=True)
            else:
                answer_callback(callback_id, f"🪙 {reward} سکه!", show_alert=True)
            return
        if data.startswith("ticket_next_"):
            open_tickets = [(k, v) for k, v in db.get("support_tickets", {}).items() if v.get("status") == "open"]
            if not open_tickets:
                answer_callback(callback_id, "✅ تیکت باز نیست!", show_alert=True); return
            k, v = open_tickets[0]
            kb = {"inline_keyboard": [[{"text": "❌ رد", "callback_data": f"ticket_reject_{k}"}], [{"text": "📝 جواب", "callback_data": f"ticket_reply_{k}"}], [{"text": "⏳ بعدی", "callback_data": f"ticket_next_{k}"}]]}
            answer_callback(callback_id)
            send_message(user_id, f"💬 **پشتیبانی** #{k}\n\n👤 {v.get('name', '?')}\n🆔 {v['user_id']}\n\n📝 {v['text']}", kb)
            return
        if data.startswith("poll_vote_"):
            parts = data.replace("poll_vote_", "").split("_")
            if len(parts) < 2:
                answer_callback(callback_id, "❌ خطا!", show_alert=True); return
            poll_id = parts[0]
            try: opt_index = int(parts[1])
            except Exception: answer_callback(callback_id, "❌ خطا!", show_alert=True); return
            if poll_id not in db.get("polls", {}):
                answer_callback(callback_id, "❌ نیست!", show_alert=True); return
            poll = db["polls"][poll_id]
            options = poll.get("options", [])
            if opt_index >= len(options):
                answer_callback(callback_id, "❌ گزینه نیست!", show_alert=True); return
            selected = options[opt_index]
            votes = poll.get("votes", {})
            already = False
            for opt, voters in votes.items():
                if str(user_id) in voters:
                    if opt == selected:
                        votes[opt].remove(str(user_id)); already = True
                        answer_callback(callback_id, "🗑️ رای برداشته شد!", show_alert=True); break
                    else:
                        votes[opt].remove(str(user_id)); votes[selected].append(str(user_id)); already = True
                        answer_callback(callback_id, f"✅ رای تغییر یافت: {selected}", show_alert=True); break
            if not already:
                votes.setdefault(selected, []).append(str(user_id))
                answer_callback(callback_id, f"✅ رای ثبت شد: {selected}", show_alert=True)
            total = sum(len(v) for v in votes.values())
            results = sorted([{"opt": opt, "count": len(votes.get(opt, [])), "percent": (len(votes.get(opt, [])) / total * 100 if total else 0)} for opt in options], key=lambda x: x["count"], reverse=True)
            medals = ["🥇", "🥈", "🥉"]
            new_text = f"📊 **نظرسنجی**\n\n❓ {poll['question']}\n\n━━━━━━━━━━━━━━━━\n"
            for i, r in enumerate(results):
                medal = medals[i] if i < 3 and r["count"] > 0 else "❌"
                new_text += f"{medal} {r['opt']} — {r['percent']:.0f}٪ ({r['count']} رای)\n"
            new_text += f"━━━━━━━━━━━━━━━━\n\n👥 کل: {total}\n\n🔘 **رای بده:**"
            kb = {"inline_keyboard": [[{"text": opt, "callback_data": f"poll_vote_{poll_id}_{i}"}] for i, opt in enumerate(options)]}
            if poll.get("message_id"):
                try: edit_message_text(CHANNEL_ID, poll["message_id"], new_text, kb)
                except Exception: pass
            save_db_async()
            return
        if data.startswith("bc_gift_"):
            parts = data.split("_")
            if len(parts) < 4:
                answer_callback(callback_id, "❌ خطا!", show_alert=True); return
            coins = int(parts[2])
            gid = f"bc_gift_{coins}_{parts[3]}"
            gifts = db.get("bc_gifts", {})
            if gid not in gifts:
                answer_callback(callback_id, "❌ نیست!", show_alert=True); return
            gift = gifts[gid]
            if str(user_id) in gift["used"]:
                answer_callback(callback_id, "⚠️ قبلاً گرفتی!", show_alert=True); return
            gift["used"].append(str(user_id))
            add_coins(user_id, coins)
            save_db_async()
            answer_callback(callback_id, f"🎉 {coins} سکه!", show_alert=True)
            return
        if data.startswith("msg_to_user_"):
            target = data.replace("msg_to_user_", "")
            set_pending(user_id, "pending_msg_to_user", {"step": "waiting_message", "target": target})
            answer_callback(callback_id, "📝 پیام رو بفرست", show_alert=True)
            send_message(user_id, f"📝 **پیام به کاربر `{target}`:**", cancel_keyboard())
            return
        if data.startswith("ban_user_"):
            target = data.replace("ban_user_", "")
            with DB_LOCK:
                db.setdefault("banned", [])
                if target not in db["banned"]:
                    db["banned"].append(target)
                get_user(target)["ban_reason"] = "تخلف در ادمینی کانال/گروه"
            save_db_async()
            answer_callback(callback_id, "🚫 مسدود شد!")
            try:
                send_message(int(target), "🚫 **شما مسدود شدید!**\n\n⚠️ دلیل: تخلف در ادمینی کانال/گروه.\n\n📩 **درخواست رفع مسدودی**",
                             {"inline_keyboard": [[{"text": "📩 درخواست رفع مسدودی", "callback_data": "request_unban"}]]})
            except Exception:
                pass
            return
        answer_callback(callback_id)
    except Exception as e:
        print(f"⚠️ خطا callback: {e}")

last_update_id = 0

def poll_loop():
    global last_update_id
    api_call("deleteWebhook", {})
    while True:
        try:
            updates = api_call("getUpdates", {"offset": last_update_id + 1, "limit": 100, "timeout": 30})
            if updates.get("ok") and updates.get("result"):
                for up in updates["result"]:
                    last_update_id = up["update_id"]
                    if "message" in up:
                        executor.submit(handle_message, up["message"])
                    elif "callback_query" in up:
                        executor.submit(handle_callback, up["callback_query"])
            time.sleep(0.01)
        except Exception as e:
            print(f"⚠️ poll error: {e}")
            time.sleep(1)

app = Flask(__name__)

@app.route("/", methods=["GET"])
def home():
    return "🤖 Hypersin Bale Bot (v16) is running!"

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "online", "users": len(db.get("users", {})), "groups": len(db.get("group_targets", {}))})

@app.route(WEBHOOK_PATH, methods=["POST"])
def webhook():
    update = request.get_json(force=True, silent=True)
    if update:
        if "message" in update:
            executor.submit(handle_message, update["message"])
        elif "callback_query" in update:
            executor.submit(handle_callback, update["callback_query"])
    return "ok", 200

def start_webhook():
    url = f"{RENDER_URL}{WEBHOOK_PATH}"
    r = api_call("setWebhook", {"url": url})
    if r.get("ok"):
        print(f"✅ Webhook set: {url}")
    else:
        print(f"⚠️ Webhook failed: {r}")

def spin_wheel():
    total = sum(p["weight"] for p in WHEEL_PRIZES)
    r = random.randint(1, total)
    cum = 0
    for p in WHEEL_PRIZES:
        cum += p["weight"]
        if r <= cum: return p
    return WHEEL_PRIZES[0]

def can_spin_wheel(user_id):
    user = get_user(user_id)
    last = user.get("last_wheel")
    if not last: return True, 0
    try:
        lt = datetime.fromisoformat(last)
        cooldown = get_setting("wheel_cooldown", WHEEL_COOLDOWN)
        diff = (datetime.now() - lt).total_seconds()
        if diff < cooldown: return False, int(cooldown - diff)
        return True, 0
    except Exception: return True, 0

def handle_message(message):
    try:
        chat_id = message["chat"]["id"]
        chat_type = message["chat"]["type"]
        if chat_type in ("group", "supergroup"):
            if "new_chat_member" in message:
                nm = message["new_chat_member"]
                nn = nm.get("first_name", "کاربر")
                gn = message["chat"].get("title", "این گروه")
                wt = (f"👋 **{nn}** عزیز، به گروه **{gn}** خوش اومدی! 🎉\n\n"
                      f"امیدوارم اینجا روز خوبی داشته باشی! 🌟\n\n"
                      f"🤖 من **ربات عضوگیر و سین‌زن هایپرسین** هستم!\n\n"
                      f"🚀 آیدی من: @{BOT_USERNAME}")
                send_message(chat_id, wt)
            gid = str(chat_id)
            with DB_LOCK:
                if gid not in db.get("group_targets", {}):
                    db.setdefault("group_targets", {})[gid] = {"title": message["chat"].get("title", "?"), "type": chat_type}
            save_db_async()
            return
        if chat_type == "channel": return
        user_id = str(message["from"]["id"])
        text = message.get("text", "").strip()
        name = message["from"].get("first_name", "داداش")
        if is_banned(user_id):
            if db.get("pending_unban_request", {}).get(user_id, {}).get("step") == "waiting_reason":
                process_pending(user_id, chat_id, text, message)
                return
            reason = db["users"].get(user_id, {}).get("ban_reason", "تخلف از قوانین")
            kb = {"inline_keyboard": [[{"text": "📩 درخواست رفع مسدودی", "callback_data": "request_unban"}]]}
            send_message(chat_id, f"🚫 **شما مسدود شدید!**\n\n📝 دلیل: {reason}", kb)
            return
        username = message["from"].get("username", "")
        if username:
            with DB_LOCK:
                get_user(user_id)["username"] = username
            save_db_async()
        with DB_LOCK:
            get_user(user_id)["msg_count"] = get_user(user_id).get("msg_count", 0) + 1
        if text.startswith("/start"):
            parts = text.split(" ")
            if len(parts) > 1:
                inviter_id = parts[1]
                if inviter_id != user_id:
                    with DB_LOCK:
                        u = get_user(user_id)
                        if not u.get("invited_by"):
                            u["invited_by"] = inviter_id
                    try:
                        send_message(int(inviter_id), f"🔔 **یه کاربر با لینک دعوت تو اومد!**\n\n👤 کاربر: {name}\n⏰ منتظر عضویت در کانال...")
                    except Exception:
                        pass
            if not check_all_joins(user_id):
                must_join(user_id)
                return
            user = get_user(user_id)
            inviter_id = user.get("invited_by")
            if inviter_id and inviter_id != user_id and not user.get("invite_reward_paid"):
                try:
                    with DB_LOCK:
                        inviter = get_user(inviter_id)
                        add_coins(inviter_id, get_setting("invite_reward", INVITE_REWARD))
                        inviter["invite_count"] = inviter.get("invite_count", 0) + 1
                        user["invite_reward_paid"] = True
                    save_db_async()
                    send_message(int(inviter_id), f"🎉 **کاربر عضو کانال هم شد!**\n\n👤 کاربر: {user.get('username') or user_id}\n🎁 **{get_setting('invite_reward', INVITE_REWARD)} سکه بهت اهدا شد!** 💰\n💰 موجودی: {get_coins(inviter_id):,} سکه")
                except Exception:
                    pass
            if not user.get("got_start_gift"):
                add_coins(user_id, get_setting("start_gift", START_GIFT))
                with DB_LOCK:
                    user["got_start_gift"] = True
                save_db_async()
                send_message(chat_id, f"👋 **سلام {name} جان!** 😎\n\n⚡ به هایپرسین خوش اومدی!\n🎁 **{get_setting('start_gift', START_GIFT)} سکه هدیه** بهت اضافه شد!\n💰 موجودی: {get_coins(user_id):,} سکه", main_keyboard(user_id))
            else:
                send_message(chat_id, f"👋 **سلام {name} جان!** 😎\n\nاز دکمه‌های زیر استفاده کن:", main_keyboard(user_id))
            return
        main_buttons = ["🪙 کسب سکه", "👁️ ثبت سفارش سین", "👥 ثبت سفارش عضو",
            "💰 سکه‌های من", "🎁 زدن کد هدیه", "👥 دعوت دوستان",
            "👤 حساب کاربری", "🎁 هدیه روزانه", "🎡 گردونه شانس",
            "💬 پشتیبانی", "📖 راهنما", "👑 پنل مالک", "🔙 بازگشت"]
        if text in main_buttons:
            if not check_all_joins(user_id):
                must_join(user_id)
                return
        if text in ("❌ لغو", "🔙 بازگشت"):
            clear_all_pending(user_id)
            send_message(chat_id, "🔙 **به منوی اصلی بازگشتی!**\n\nداداش، حالا می‌تونی یه گزینه دیگه رو انتخاب کنی. 👇", main_keyboard(user_id))
            return
        if process_pending(user_id, chat_id, text, message):
            return
        if text == "🪙 کسب سکه":
            kb = {"inline_keyboard": [[{"text": "👁️ برو به کانال", "url": CHANNEL_LINK}]]}
            send_message(chat_id, f"🔗 **برو کانال و «دیدم» بزن!** 💰\n\n{CHANNEL_LINK}", kb)
            return
        if text == "💰 سکه‌های من":
            send_message(chat_id, f"💰 **موجودی تو: {get_coins(user_id):,} سکه** 🪙")
            return
        if text == "🎁 زدن کد هدیه":
            set_pending(user_id, "pending_orders", {"step": "waiting_gift_code"})
            send_message(chat_id, "🎁 **لطفاً کد هدیه رو وارد کن:**", cancel_keyboard())
            return
        if text == "🎁 هدیه روزانه":
            user = get_user(user_id)
            now = datetime.now()
            last = user.get("last_daily")
            if last:
                lt = datetime.fromisoformat(last)
                if now - lt < timedelta(hours=24):
                    rem = timedelta(hours=24) - (now - lt)
                    h = rem.seconds // 3600
                    m = (rem.seconds % 3600) // 60
                    send_message(chat_id, f"⏰ **{h} ساعت و {m} دقیقه دیگه بیا!**")
                    return
            daily = get_setting("vip_daily_gift", 20) if is_vip(user_id) else get_setting("daily_gift", DAILY_GIFT)
            add_coins(user_id, daily)
            with DB_LOCK:
                user["last_daily"] = str(now)
            save_db_async()
            send_message(chat_id, f"🎁 **هدیه روزانه گرفتی!**\n\n🪙 +{daily} سکه\n💰 موجودی: {get_coins(user_id):,} سکه")
            return
        if text == "🎡 گردونه شانس":
            can, remaining = can_spin_wheel(user_id)
            if not can:
                h = remaining // 3600
                m = (remaining % 3600) // 60
                send_message(chat_id, f"⏰ **{h} ساعت و {m} دقیقه دیگه بیا!**")
                return
            kb = {"inline_keyboard": [[{"text": "🎡 بچرخون!", "callback_data": "spin_wheel"}]]}
            send_message(chat_id, "🎡 **گردونه شانس**\n\nجوایز: 💰۲۵ 💵۲۰ 📩۱۰ 🌟۵ 🎵پوچ\n\n🔘 بزن:", kb)
            return
        if text == "💬 پشتیبانی":
            set_pending(user_id, "pending_support", {"step": "waiting"})
            send_message(chat_id, "💬 **پشتیبانی**\n\nلطفاً پیامت رو بفرست تا کمکت کنیم!", cancel_keyboard())
            return
        if text == "👤 حساب کاربری":
            u = get_user(user_id)
            vip_status = "⭐ VIP" if is_vip(user_id) else "👤 عادی"
            send_message(chat_id, f"👤 **حساب کاربری:**\n\n👤 نام: {name}\n🆔 آیدی: `{user_id}`\n📛 یوزرنیم: @{u['username'] if u['username'] else 'ندارد'}\n🪙 موجودی: {get_coins(user_id):,} سکه\n👥 دعوت کرده: {u.get('invite_count', 0)} نفر\n🎭 وضعیت: {vip_status}",
                         {"inline_keyboard": [
                             [{"text": "📋 کپی آیدی", "copy_text": {"text": str(user_id)}}],
                             [{"text": "🔙 بازگشت", "callback_data": "back_to_main"}]
                         ]})
            return
        if text == "👥 دعوت دوستان":
            link = f"https://ble.ir/{BOT_USERNAME}?start={user_id}"
            banner = db.get("join_banner", {}).get("text", "🔥 **هایپرسین**")
            invite_text = f"{banner}\n{link}"
            result = send_message(chat_id, invite_text)
            if result.get("ok"):
                msg_id = result["result"]["message_id"]
                u = get_user(user_id)
                reward = get_setting("vip_invite_reward", 30) if is_vip(user_id) else get_setting("invite_reward", INVITE_REWARD)
                send_reply(chat_id, msg_id, f"🪙 با هر دعوت {reward} سکه هدیه بگیر! 🎁🔥\n\n👥 تعداد دعوت‌های تو: {u.get('invite_count', 0)} نفر")
            return
        if text == "📖 راهنما":
            send_message(chat_id, f"📖 **راهنمای ربات هایپرسین** ⚡\n\n🤖 هایپرسین ترکیبی از ربات سین‌زن و عضوگیر است.\n\n👁️ **بخش سین‌زن**\n• هر سین = 🪙 {get_setting('sin_cost', 1)} سکه لازم است\n• حداقل سفارش: {get_setting('min_sin', 15)} سین\n\n👥 **بخش عضوگیر (کانال و گروه)**\n• هر عضو = 🪙 {get_setting('member_cost', 5)} سکه لازم دارد\n• حداقل سفارش: {get_setting('min_member', 3)} عضو\n• هم برای **کانال** و هم **گروه** قابل استفاده است\n\n💰 **انتقال سکه فقط در پنل مالک**\n\n💰 **روش‌های کسب سکه در کانال/گروه**\n• 👁️ دکمه «دیدم» رو بزن در کانال → +{get_setting('seen_reward', 1)} سکه\n• 👥 دکمه «عضو شدم» رو بزن در کانال/گروه → +{get_setting('member_normal_reward', 3)} سکه\n• 🎁 کد هدیه → دریافت سکه جایزه\n• 🎉 اولین عضویت در کانال ما → {get_setting('start_gift', 25)} سکه هدیه\n• 👥 دعوت دوستان → هر دعوت = {get_setting('invite_reward', 15)} سکه\n\n⚠️ **قوانین**\n• پیام‌های غیرقانونی ثبت نمی‌شه و شما از کانال حذف می‌شید\n\n✨ از استفاده از هایپرسین سپاسگزاریم")
            return
        if is_admin(user_id) and text == "👑 پنل مالک":
            send_message(chat_id, "👑 **پنل مالک** 🚀", owner_keyboard())
            return
        if is_admin(user_id):
            if handle_owner_buttons(user_id, chat_id, text):
                return
        if text == "👁️ ثبت سفارش سین":
            set_pending(user_id, "pending_orders", {"step": "waiting_forward"})
            send_message(chat_id, "📩 **لطفاً پیام مورد نظر را از کانال فوروارد کنید.**\n\n⚠️ حتماً باید از کانال فوروارد شود!\n📢 از هر کانالی می‌تونی فوروارد کنی.", cancel_keyboard())
            return
        if text == "👥 ثبت سفارش عضو":
            set_pending(user_id, "pending_members", {"step": "waiting_link"})
            send_message(chat_id, "📩 **لطفاً لینک کانال یا گروه مورد نظر را بفرستید.**\n\n⚠️ هم کانال و هم گروه قبول می‌شود!", cancel_keyboard())
            return
        if text == "📩 درخواست رفع مسدودی":
            if not is_banned(user_id):
                send_message(chat_id, "شما مسدود نیستید.")
                return
            u = get_user(user_id)
            if u.get("unban_request_sent"):
                send_message(chat_id, "⏳ شما قبلاً درخواست داده‌اید. لطفاً منتظر پاسخ باشید.")
                return
            set_pending(user_id, "pending_unban_request", {"step": "waiting_reason"})
            send_message(chat_id, "📝 **لطفاً دلیل خود را برای رفع مسدودی بنویسید:**", cancel_keyboard())
            return
        if text.startswith("VIP-"):
            code = text.strip()
            if code in db.get("vip_users", {}):
                vdata = db["vip_users"][code]
                if vdata.get("used"):
                    send_message(chat_id, "❌ **این کد قبلاً استفاده شده!**", main_keyboard(user_id))
                    return
                vdata["used"] = True
                with DB_LOCK:
                    db["vip_users"][user_id] = {"expiry": vdata["expiry"], "vip_sin": vdata.get("vip_sin", 2)}
                    if code in db["vip_users"]:
                        db["vip_users"].pop(code, None)
                save_db_async()
                rem = vdata["expiry"] - datetime.now().timestamp()
                h = int(rem // 3600)
                m = int((rem % 3600) // 60)
                s = int(rem % 60)
                send_message(chat_id, f"🎉 **تبریک! VIP شدی!**\n\n⏰ زمان باقی‌مونده: **{h} ساعت و {m} دقیقه و {s} ثانیه**\n💎 سکه VIP: **{vdata.get('vip_sin', 2)} سکه**\n\n⭐ از این به بعد، هر سین {vdata.get('vip_sin', 2)} سکه می‌گیری!", main_keyboard(user_id))
            else:
                send_message(chat_id, "❌ **کد نامعتبر!**", main_keyboard(user_id))
            return
        send_message(chat_id, "از منوی زیر استفاده کن:", main_keyboard(user_id))
    except Exception as e:
        print(f"⚠️ خطا handle_message: {e}")

if __name__ == "__main__":
    for target in [
        save_worker, check_guaranteed_members, check_admin_orders,
        check_vip_expiry, check_scheduled_packets, check_scheduled_posts,
    ]:
        threading.Thread(target=target, daemon=True).start()
    if RENDER_URL:
        start_webhook()
        print("🚀 Webhook mode")
        app.run(host="0.0.0.0", port=PORT, threaded=True)
    else:
        threading.Thread(target=poll_loop, daemon=True).start()
        print("🚀 Polling mode")
        app.run(host="0.0.0.0", port=PORT, threaded=True)