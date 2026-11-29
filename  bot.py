import requests, json, time, random, string, os, threading, gc
from datetime import datetime, timedelta
from flask import Flask, jsonify
from concurrent.futures import ThreadPoolExecutor

TOKEN = "11726691:35iqkiBUJSKCzOhfsM9TSb4GHZOtpLCWmo0"
BASE_URL = f"https://tapi.bale.ai/bot{TOKEN}"

# ==========================================
# ⚙️ تغییرات درخواستی (فقط اینا).
# ==========================================
CHANNEL_ID = "@uvuvuf"
CHANNEL_LINK = "https://ble.ir/uvuvuf"
CHANNEL_2_ID = "@ibifphi"
CHANNEL_2_LINK = "https://ble.ir/ibifphi"

BOT_USERNAME = "Idnuedyobot"
BOT_LINK = f"https://ble.ir/{BOT_USERNAME}"
OWNER_ID = "1530477937"  # 👈 آیدی عددی جدید مالک
OWNER_PASSWORD = "Parsa@2026!"
COIN_PASSWORD = "Coin@Parsa2026"
INFINITE_COINS = 999999
MIN_SIN = 15
MIN_MEMBER = 3
MEMBER_COST = 5
START_GIFT = 25
SEEN_REWARD = 1
SIN_COST = 1
INVITE_REWARD = 15
DAILY_GIFT = 10
MEMBER_NORMAL_REWARD = 3
MEMBER_GUARANTEED_REWARD = 7
TRANSFER_FEE = 2
GUARANTEED_HOURS = 48
GUARANTEED_PENALTY = 7
GUARANTEED_REFUND = 5
GUARANTEED_COOLDOWN = 300
WHEEL_PRIZES = [{"emoji":"💰","coins":25,"weight":10},{"emoji":"💵","coins":20,"weight":15},{"emoji":"📩","coins":10,"weight":25},{"emoji":"🌟","coins":5,"weight":30},{"emoji":"🎵","coins":0,"weight":15},{"emoji":"🎵","coins":0,"weight":5}]
WHEEL_COOLDOWN = 12*3600
DB_FILE = "hypersin_bale.json"
DB_BACKUP = "hypersin_bale_backup.json"
RENDER_URL = os.getenv("RENDER_EXTERNAL_URL","https://hypersin-bale.onrender.com")
CACHE={}
CACHE_TIME={}
CACHE_TTL=21600
JOIN_CACHE={}
JOIN_CACHE_TIME={}
SAVE_PENDING=False
SAVE_LOCK=threading.Lock()
executor=ThreadPoolExecutor(max_workers=2000)

def load_db():
    try:
        if os.path.exists(DB_FILE):
            with open(DB_FILE,"r",encoding="utf-8") as f:
                data=json.load(f)
                for key in ["guaranteed_times","support_tickets","join_channels","group_targets","bc_gifts","coin_packets","admin_warnings","polls","games","active_games","vip_users","join_banner","scheduled_posts"]:
                    if key not in data: data[key]={} if key not in ["join_banner"] else {"text":"🔥 **هایپرسین**\n\n👁️ سین بزن | 👥 عضو بگیر\nترکیبی حرفه‌ای بله\n\n🎁 همه‌چی رایگان!\n\n📈 همین الان بیا و کانالتو رشد بده 😎👇\nبدون پول\n\n🔗 داش بیا لینک برای وارد شدن\n"}
                for key in ["custom_features","pending_vip","pending_packet_time","pending_channel_post"]:
                    if key not in data: data[key]={}
                if "settings" not in data: data["settings"]={}
                return data
    except: pass
    return {"users":{},"orders":{},"member_orders":{},"gift_codes":{},"seen_records":{},"member_records":{},"invited_users":{},"order_counter":0,"member_counter":0,"stats":{"total_orders":0,"completed_orders":0,"deleted_messages":0,"total_members":0,"completed_members":0,"total_transfers":0,"owner_earnings":0,"total_coins_spent":0},"pending_orders":{},"pending_members":{},"pending_gift":{},"pending_broadcast":{},"pending_add_coins":{},"pending_transfer":{},"pending_coin_setting":{},"pending_join_channel":{},"pending_remove_join":{},"pending_packet":{},"pending_ban":{},"pending_unban":{},"pending_admin":{},"pending_remove_admin":{},"pending_vip":{},"pending_pm":{},"pending_execute":{},"pending_utility":{},"pending_support":{},"pending_packet_user":{},"pending_broadcast_advanced":{},"pending_user_info":{},"pending_all_settings":{},"pending_broadcast_format":{},"pending_feature":{},"pending_support_reply":{},"pending_broadcast_groups":{},"pending_forward_all":{},"pending_send_to_channel":{},"pending_poll":{},"pending_game":{},"coin_packets":{},"bc_gifts":{},"banned":[],"admins":[],"vip":{},"join_channels":{},"games":{},"game_counter":0,"active_games":{},"support_tickets":{},"ticket_counter":0,"guaranteed_times":{},"group_targets":{},"custom_features":[],"admin_warnings":{},"polls":{},"poll_counter":0,"vip_users":{},"pending_vip":{},"join_banner":{"text":"🔥 **هایپرسین**\n\n👁️ سین بزن | 👥 عضو بگیر\nترکیبی حرفه‌ای بله\n\n🎁 همه‌چی رایگان!\n\n📈 همین الان بیا و کانالتو رشد بده 😎👇\nبدون پول\n\n🔗 داش بیا لینک برای وارد شدن\n"},"scheduled_posts":{},"pending_packet_time":{},"pending_channel_post":{},"settings":{"seen_reward":1,"sin_cost":1,"member_cost":5,"member_normal_reward":3,"member_guaranteed_reward":7,"guaranteed_cost":10,"transfer_fee":2,"start_gift":25,"daily_gift":10,"invite_reward":15,"wheel_cooldown":WHEEL_COOLDOWN,"guaranteed_hours":48,"guaranteed_penalty":7,"guaranteed_refund":5,"guaranteed_cooldown":300,"normal_member_penalty":0,"normal_member_hours":0,"normal_member_coin_penalty":0,"min_sin":15,"min_member":3,"vip_sin":2,"vip_member_guaranteed":14}}

def save_db_async():
    global SAVE_PENDING
    SAVE_PENDING=True

def save_worker():
    global SAVE_PENDING
    while True:
        if SAVE_PENDING:
            with SAVE_LOCK:
                try:
                    if os.path.exists(DB_FILE):
                        try: os.replace(DB_FILE,DB_BACKUP)
                        except: pass
                    with open(DB_FILE,"w",encoding="utf-8") as f: json.dump(db,f,ensure_ascii=False)
                    SAVE_PENDING=False
                except: pass
        time.sleep(2)

def save_db(): save_db_async()
db=load_db()

def get_user(user_id):
    uid=str(user_id)
    now=time.time()
    if uid in CACHE and now-CACHE_TIME.get(uid,0)<CACHE_TTL: return CACHE[uid]
    if uid not in db["users"]:
        db["users"][uid]={"coins":0,"joined":False,"got_start_gift":False,"invite_count":0,"invited_by":None,"username":"","last_daily":None,"msg_count":0,"last_wheel":None,"invite_reward_paid":False,"used_gift_codes":[],"guaranteed_members":{},"last_guaranteed_times":{},"joined_at":str(datetime.now())}
        save_db_async()
    CACHE[uid]=db["users"][uid]
    CACHE_TIME[uid]=now
    return db["users"][uid]

def add_coins(user_id,amount):
    get_user(user_id)["coins"]+=amount
    save_db_async()

def remove_coins(user_id,amount):
    user=get_user(user_id)
    if user["coins"]>=amount:
        user["coins"]-=amount
        db["stats"]["total_coins_spent"]=db["stats"].get("total_coins_spent",0)+amount
        save_db_async()
        return True
    return False

def get_coins(user_id): return get_user(user_id)["coins"]
def is_banned(user_id): return str(user_id) in db.get("banned",[])
def is_admin(user_id): return str(user_id)==str(OWNER_ID) or str(user_id) in db.get("admins",[])

def is_vip(user_id):
    uid=str(user_id)
    if uid not in db.get("vip_users",{}): return False
    expiry=db["vip_users"][uid].get("expiry")
    if not expiry: return False
    if datetime.now().timestamp()>expiry:
        del db["vip_users"][uid]
        save_db_async()
        return False
    return True

def convert_number(text):
    for p,e in zip("۰۱۲۳۴۵۶۷۸۹","0123456789"): text=text.replace(p,e)
    return text

def get_shamsi_date():
    now=datetime.now()
    return f"{now.year}/{now.month:02d}/{now.day:02d}"

def get_setting(key,default=0): return db.get("settings",{}).get(key,default)

def cache_cleanup():
    while True:
        try:
            now=time.time()
            for k,t in list(CACHE_TIME.items()):
                if now-t>CACHE_TTL*2: CACHE.pop(k,None); CACHE_TIME.pop(k,None)
            for k,t in list(JOIN_CACHE_TIME.items()):
                if now-t>600: JOIN_CACHE.pop(k,None); JOIN_CACHE_TIME.pop(k,None)
            gc.collect()
        except: pass
        time.sleep(600)

session=requests.Session()
session.headers.update({'Connection':'keep-alive','Accept-Encoding':'gzip, deflate'})

def api_call(method,data=None,timeout=5):
    try:
        if data is None: data={}
        r=session.post(f"{BASE_URL}/{method}",data=data,timeout=timeout)
        return r.json()
    except:
        try:
            r=session.post(f"{BASE_URL}/{method}",data=data,timeout=3)
            return r.json()
        except: return {"ok":False}

def send_message(chat_id,text,reply_markup=None):
    data={"chat_id":chat_id,"text":text}
    if reply_markup: data["reply_markup"]=json.dumps(reply_markup)
    return api_call("sendMessage",data)

def send_reply(chat_id,reply_to_id,text,reply_markup=None):
    data={"chat_id":chat_id,"text":text,"reply_to_message_id":reply_to_id}
    if reply_markup: data["reply_markup"]=json.dumps(reply_markup)
    return api_call("sendMessage",data)

def edit_message_text(chat_id,message_id,text,reply_markup=None):
    data={"chat_id":chat_id,"message_id":message_id,"text":text}
    if reply_markup: data["reply_markup"]=json.dumps(reply_markup)
    return api_call("editMessageText",data)

def delete_message(chat_id,message_id): return api_call("deleteMessage",{"chat_id":chat_id,"message_id":message_id})
def forward_message(chat_id,from_chat_id,message_id): return api_call("forwardMessage",{"chat_id":chat_id,"from_chat_id":from_chat_id,"message_id":message_id})

def answer_callback(callback_id,text=None,show_alert=False):
    data={"callback_query_id":callback_id}
    if text: data["text"]=text
    data["show_alert"]=show_alert
    return api_call("answerCallbackQuery",data)

def get_chat_member(chat_id,user_id): return api_call("getChatMember",{"chat_id":chat_id,"user_id":user_id})
def get_chat(chat_id): return api_call("getChat",{"chat_id":chat_id})

def check_joined(user_id):
    uid=str(user_id)
    now=time.time()
    if uid in JOIN_CACHE and now-JOIN_CACHE_TIME.get(uid,0)<120: return JOIN_CACHE[uid]
    try:
        result=get_chat_member(CHANNEL_ID,user_id)
        if result.get("ok"):
            status=result["result"]["status"]
            ok=status in ["member","administrator","creator"]
            if ok:
                get_user(user_id)["joined"]=True
                save_db_async()
            JOIN_CACHE[uid]=ok
            JOIN_CACHE_TIME[uid]=now
            return ok
        return False
    except: return False

def check_chat_membership(chat_id,user_id):
    try:
        r=get_chat_member(chat_id,user_id)
        if r.get("ok"):
            status=r["result"]["status"]
            return status in ["member","administrator","creator"]
        return False
    except: return False

def check_all_joins(user_id):
    if not check_joined(user_id): return False
    if not check_chat_membership(CHANNEL_2_ID,user_id): return False
    return True

def must_join(user_id):
    buttons=[
        [{"text":"📢 عضویت در کانال اصلی","url":CHANNEL_LINK}],
        [{"text":"📢 عضویت در کانال دوم","url":CHANNEL_2_LINK}],
        [{"text":"✅ عضو شدم","callback_data":"check_join"}]
    ]
    keyboard={"inline_keyboard":buttons}
    send_message(user_id,"🔒 **برای استفاده از ربات باید عضو بشی!**\n\n⚠️ **حتماً تو هر دو کانال عضو شو!**\n\n1️⃣ کانال اصلی\n2️⃣ کانال دوم\n\n✅ بعد دکمه «عضو شدم» رو بزن.",keyboard)
    return False

def main_keyboard(user_id=None):
    rows=[
        [{"text":"🪙 کسب سکه"}],
        [{"text":"👁️ ثبت سفارش سین"},{"text":"👥 ثبت سفارش عضو"}],
        [{"text":"💰 سکه‌های من"},{"text":"🎁 زدن کد هدیه"}],
        [{"text":"👥 دعوت دوستان"},{"text":"👤 حساب کاربری"}],
        [{"text":"🎁 هدیه روزانه"},{"text":"🎡 گردونه شانس"}],
        [{"text":"💬 پشتیبانی"}],
        [{"text":"📖 راهنما"}]
    ]
    if user_id and str(user_id)==str(OWNER_ID): rows.append([{"text":"👑 پنل مالک"}])
    return {"keyboard":rows,"resize_keyboard":True}

def owner_keyboard():
    return {"keyboard":[
        [{"text":"⚙️ تنظیم سکه"},{"text":"⚙️ تنظیم محدودیت‌ها"}],
        [{"text":"🚫 مسدود کردن"},{"text":"✅ رفع مسدودیت"}],
        [{"text":"👑 افزودن ادمین"},{"text":"🗑️ حذف ادمین"}],
        [{"text":"📨 پیام به کاربر"},{"text":"💻 اجرای کد"}],
        [{"text":"💻 اجرای قابلیت"},{"text":"👤 مشخصات کاربر"}],
        [{"text":"🎁 سکه پاکت"},{"text":"🛡️ ضدتقلب"}],
        [{"text":"📊 آمار پیشرفته"},{"text":"📊 آمار کل"}],
        [{"text":"🎁 ساخت کد هدیه"},{"text":"🎁 تغییر سکه دعوت"}],
        [{"text":"✏️ تغییر بنر دعوت"},{"text":"💰 افزودن سکه به همه"}],
        [{"text":"📢 ارسال به کانال"},{"text":"📊 نظرسنجی"}],
        [{"text":"⏰ پست زمان‌بندی"},{"text":"📢 پیام همگانی"}],
        [{"text":"🚀 هدایت همگانی"},{"text":"📢 پیام به گروه‌ها"}],
        [{"text":"🏆 رتبه‌بندی"},{"text":"⭐ ویژه VIP"}],
        [{"text":"💸 انتقال سکه"},{"text":"🔙 بازگشت"}]
    ],"resize_keyboard":True}

def settings_keyboard():
    return {"keyboard":[
        [{"text":"👁️ سکه دیدم"},{"text":"📝 سکه سفارش سین"}],
        [{"text":"👥 سکه سفارش عضو"},{"text":"🪙 سکه عضو معمولی"}],
        [{"text":"🛡️ سکه عضو تضمینی"},{"text":"💸 کارمزد انتقال"}],
        [{"text":"🎁 هدیه شروع"},{"text":"📅 هدیه روزانه"}],
        [{"text":"👥 سکه دعوت"},{"text":"🎡 زمان گردونه"}],
        [{"text":"⏰ مدت تضمینی"},{"text":"💸 جریمه تضمینی"}],
        [{"text":"↩️ برگشت تضمینی"},{"text":"⏳ کول‌داون تضمینی"}],
        [{"text":"👥 هزینه عضو تضمینی"},{"text":"⚠️ جریمه عضو معمولی"}],
        [{"text":"⏰ مدت عضو معمولی"},{"text":"🪙 سکه جریمه معمولی"}],
        [{"text":"💎 سکه VIP"},{"text":"💎 سکه VIP عضو تضمینی"}],
        [{"text":"🔙 بازگشت"}]
    ],"resize_keyboard":True}

def limits_keyboard():
    return {"keyboard":[[{"text":"📝 حداقل سین"},{"text":"👥 حداقل عضو"}],[{"text":"🔙 بازگشت"}]],"resize_keyboard":True}

def cancel_keyboard():
    return {"keyboard":[[{"text":"🔙 بازگشت"}]],"resize_keyboard":True}

def spin_wheel():
    total=sum(p["weight"] for p in WHEEL_PRIZES)
    r=random.randint(1,total)
    cum=0
    for p in WHEEL_PRIZES:
        cum+=p["weight"]
        if r<=cum: return p
    return WHEEL_PRIZES[0]

def can_spin_wheel(user_id):
    user=get_user(user_id)
    last=user.get("last_wheel")
    if not last: return True,0
    try:
        lt=datetime.fromisoformat(last)
        cooldown=get_setting("wheel_cooldown",WHEEL_COOLDOWN)
        diff=(datetime.now()-lt).total_seconds()
        if diff<cooldown: return False,int(cooldown-diff)
        return True,0
    except: return True,0

def broadcast_worker(user_id,text):
    sent=0
    failed=0
    all_users=list(db["users"].keys())
    total=len(all_users)
    for i,uid in enumerate(all_users,1):
        try:
            r=send_message(int(uid),text)
            if r.get("ok"): sent+=1
            else: failed+=1
        except: failed+=1
        time.sleep(0.05)
        if i%100==0:
            try: send_message(user_id,f"📊 پیشرفت: {i}/{total}")
            except: pass
    send_message(user_id,f"📢 **ارسال کامل شد!**\n\n✅ موفق: {sent}\n❌ ناموفق: {failed}\n📊 کل: {total}",owner_keyboard())

def broadcast_to_groups_worker(user_id,text):
    sent=0
    failed=0
    bot_id=int(TOKEN.split(":")[0])
    groups=[]
    for gid in list(db.get("group_targets",{}).keys()):
        r=get_chat_member(gid,bot_id)
        if r.get("ok") and r["result"]["status"] in ["administrator","creator"]: groups.append(gid)
    total=len(groups)
    for i,gid in enumerate(groups,1):
        try:
            r=send_message(gid,text)
            if r.get("ok"): sent+=1
            else: failed+=1
        except: failed+=1
        time.sleep(0.1)
    send_message(user_id,f"📢 **ارسال به گروه‌ها کامل شد!**\n\n✅ موفق: {sent}\n❌ ناموفق: {failed}\n📊 کل: {total}",owner_keyboard())

def forward_to_all_worker(owner_id,from_chat_id,message_id):
    sent=0
    failed=0
    all_users=list(db["users"].keys())
    total=len(all_users)
    for i,uid in enumerate(all_users,1):
        try:
            r=forward_message(int(uid),from_chat_id,message_id)
            if r.get("ok"): sent+=1
            else: failed+=1
        except: failed+=1
        time.sleep(0.05)
        if i%100==0:
            try: send_message(owner_id,f"📊 پیشرفت: {i}/{total}")
            except: pass
    send_message(owner_id,f"🚀 **هدایت کامل شد!**\n\n✅ موفق: {sent}\n❌ ناموفق: {failed}\n📊 کل: {total}",owner_keyboard())

def check_guaranteed_members():
    while True:
        try:
            time.sleep(2)
            now=datetime.now()
            hours=get_setting("guaranteed_hours",48)
            penalty=get_setting("guaranteed_penalty",7)
            refund=get_setting("guaranteed_refund",5)
            for mid,order in list(db.get("member_orders",{}).items()):
                if order.get("order_type")!="guaranteed": continue
                if order["status"]!="active": continue
                tcid=order["chat_id"]
                owner=order["user_id"]
                for uid_str in list(db["member_records"].get(mid,[])):
                    uid=uid_str
                    user=get_user(uid)
                    gm=user.get("guaranteed_members",{}).get(mid)
                    if not gm: continue
                    try: deadline=datetime.fromisoformat(gm["deadline"])
                    except: continue
                    if now<deadline:
                        r=get_chat_member(tcid,int(uid))
                        is_member=r.get("ok") and r["result"]["status"] in ["member","administrator","creator"]
                        if not is_member:
                            actual=min(user["coins"],penalty)
                            user["coins"]-=actual
                            add_coins(owner,refund)
                            del user["guaranteed_members"][mid]
                            save_db_async()
                            try:
                                send_message(int(uid),f"⚠️ **شما کانال رو قبل از ۴۸ ساعت ترک کردید!**\n\n📢 کانال: {order['link']}\n📋 نوع سفارش: تضمینی\n⏰ باید ۴۸ ساعت عضو می‌ماندید!\n\n💰 **{actual} سکه از موجودی شما کم شد.**\n💳 موجودی: {get_coins(uid):,} سکه")
                            except: pass
                            try:
                                send_message(int(owner),f"🔔 **یه کاربر کانال رو قبل از ۴۸ ساعت ترک کرد!**\n\n📢 کانال: {order['link']}\n📋 نوع سفارش: تضمینی\n\n💰 **{refund} سکه به موجودی شما برگشت داده شد.**\n💳 موجودی: {get_coins(owner):,} سکه")
                            except: pass
                    else:
                        del user["guaranteed_members"][mid]
                        save_db_async()
        except Exception as e:
            print(f"⚠️ خطا guaranteed: {e}")

def check_admin_orders():
    while True:
        try:
            time.sleep(2)
            bot_id=int(TOKEN.split(":")[0])
            for mid,order in list(db.get("member_orders",{}).items()):
                if order["status"]!="active": continue
                tcid=order["chat_id"]
                r=get_chat_member(tcid,bot_id)
                is_admin=r.get("ok") and r["result"]["status"] in ["administrator","creator"]
                if not is_admin:
                    order["status"]="removed"
                    owner=order["user_id"]
                    count=order["count"]
                    otype=order.get("order_type","normal")
                    cost_per=get_setting('member_cost',5) if otype=="normal" else get_setting('guaranteed_cost',10)
                    refund=count*cost_per
                    add_coins(owner,refund)
                    if owner not in db.get("admin_warnings",{}): db["admin_warnings"][owner]={"count":0,"dates":[]}
                    db["admin_warnings"][owner]["count"]+=1
                    db["admin_warnings"][owner]["dates"].append(str(datetime.now()))
                    warn_count=db["admin_warnings"][owner]["count"]
                    if mid in db.get("member_records",{}): db["member_records"][mid].clear()
                    save_db_async()
                    if warn_count>=5:
                        if owner not in db.get("banned",[]):
                            db.setdefault("banned",[]).append(owner)
                            save_db_async()
                            try:
                                send_message(int(owner),f"🚫 **شما از ربات مسدود شدید!**\n\n⚠️ دلیل: شما ۵ بار ربات را از ادمینی کانال درآوردید.\n❌ این کار باعث اختلال در سفارشات می‌شود.\n\n📞 در صورت اعتراض با پشتیبانی در ارتباط باشید.")
                            except: pass
                            try:
                                send_message(int(OWNER_ID),f"🚨 **کاربر بن شد!**\n\n👤 کاربر: `{owner}`\n⚠️ تعداد اخطار: {warn_count}\n🚫 دلیل: ۵ بار تخلف در ادمینی کانال.")
                            except: pass
                            if order.get("message_id"):
                                try: delete_message(CHANNEL_ID,order["message_id"])
                                except: pass
                            continue
                    try:
                        send_message(int(OWNER_ID),f"⚠️ **گزارش تخلف** (اخطار {warn_count}/۴)\n\n👤 کاربر متخلف: `{owner}`\n📝 شماره سفارش: #{order.get('order_number','?')}\n🔗 لینک کانال: {order['link']}\n💰 سکه برگشتی: {refund:,}\n📅 تاریخ: {get_shamsi_date()}\n\n⚠️ **توجه: با یک اخطار دیگر، کاربر بن خواهد شد!**")
                    except: pass
                    try:
                        send_message(int(owner),f"⚠️ **اخطار {warn_count} از ۴**\n\nکاربر عزیز، شما ربات را از ادمینی کانال درآوردید! ❌\n\n🗑️ سفارش شما باطل شد.\n💰 **{refund:,} سکه** به موجودی شما برگشت داده شد.\n\n🚨 **هشدار جدی:** با یک اخطار دیگر، حساب شما **مسدود** خواهد شد!\n🛡️ لطفاً ربات را در کانال ادمین نگه دارید.")
                    except: pass
                    if order.get("message_id"):
                        try: delete_message(CHANNEL_ID,order["message_id"])
                        except: pass
                    if str(tcid) in db.get("group_targets",{}): del db["group_targets"][str(tcid)]
                    save_db_async()
        except Exception as e:
            print(f"⚠️ خطا در چک ادمین: {e}")

def check_vip_expiry():
    while True:
        try:
            time.sleep(8)
            now=datetime.now().timestamp()
            for uid,vdata in list(db.get("vip_users",{}).items()):
                expiry=vdata.get("expiry",0)
                if expiry<=now:
                    del db["vip_users"][uid]
                    save_db_async()
                    try:
                        send_message(int(uid),f"⏰ **VIP شما تموم شد!**\n\nشما به کاربر عادی برگشتید. 🎉\n💡 سکه‌های شما به حالت عادی برگشت.\n🙏 ممنون از استفاده شما.")
                    except: pass
        except: pass

def check_scheduled_packets():
    while True:
        try:
            time.sleep(1)
            now=datetime.now()
            for pid,pdata in list(db.get("pending_packet_time",{}).items()):
                try:
                    scheduled_time=datetime.fromisoformat(pdata["scheduled_time"])
                    if now>=scheduled_time:
                        coins=pdata["coins"]
                        cap=pdata["capacity"]
                        ptext=pdata["text"]
                        target_channel=pdata["channel"]
                        db["coin_packets"][pid]={"coins":coins,"capacity":cap,"text":ptext,"used_by":[]}
                        kb={"inline_keyboard":[[{"text":"🎁 باز کردن پاکت","callback_data":f"packet_{pid}"}]]}
                        send_message(target_channel,f"🎁 **سکه پاکت**\n\n{ptext}\n\n💰 هر نفر: {coins} سکه\n👥 ظرفیت: {cap}",kb)
                        del db["pending_packet_time"][pid]
                        save_db_async()
                except: continue
        except: pass

def check_scheduled_posts():
    while True:
        try:
            time.sleep(2)
            now=datetime.now()
            for pid,pdata in list(db.get("scheduled_posts",{}).items()):
                try:
                    scheduled_time=datetime.fromisoformat(pdata["scheduled_time"])
                    if now>=scheduled_time:
                        text=pdata["text"]
                        target_channel=pdata["channel"]
                        send_message(target_channel,text)
                        del db["scheduled_posts"][pid]
                        save_db_async()
                except: continue
        except: pass

def handle_message(message):
    global INVITE_REWARD
    try:
        chat_id=message["chat"]["id"]
        chat_type=message["chat"]["type"]
        if chat_type in ["group","supergroup"]:
            if "new_chat_member" in message:
                nm=message["new_chat_member"]
                nn=nm.get("first_name","کاربر")
                gn=message["chat"].get("title","این گروه")
                wt=(f"👋 **{nn}** عزیز، به گروه **{gn}** خوش اومدی! 🎉\n\n🤖 من **ربات عضوگیر و سین‌زن هایپرسین** هستم!\n\n🚀 آیدی من: @Idnuedyobot\n\n🐺 با افتخار، تیم DeepParse")
                send_message(chat_id,wt)
            if "group_targets" not in db: db["group_targets"]={}
            gid=str(chat_id)
            if gid not in db["group_targets"]:
                db["group_targets"][gid]={"title":message["chat"].get("title","?"),"type":chat_type}
                save_db_async()
            return
        if chat_type=="channel": return
        user_id=str(message["from"]["id"])
        text=message.get("text","").strip()
        name=message["from"].get("first_name","داداش")
        if is_banned(user_id):
            send_message(chat_id,"🚫 **دسترسی شما مسدود شد!**\n\n⏳ نگران نباش؛ ممکنه تا چند ساعت دیگه رفع بشه.")
            return
        username=message["from"].get("username","")
        if username:
            get_user(user_id)["username"]=username
            save_db_async()
        get_user(user_id)["msg_count"]=get_user(user_id).get("msg_count",0)+1
        pending=db["pending_orders"].get(user_id,{})
        pmem=db["pending_members"].get(user_id,{})
        pt=db["pending_transfer"].get(user_id,{})
        main_buttons=["🪙 کسب سکه","👁️ ثبت سفارش سین","👥 ثبت سفارش عضو","💰 سکه‌های من","🎁 زدن کد هدیه","👥 دعوت دوستان","👤 حساب کاربری","🎁 هدیه روزانه","🎡 گردونه شانس","💬 پشتیبانی","📖 راهنما","👑 پنل مالک","🔙 بازگشت"]
        if text in main_buttons:
            if not check_all_joins(user_id):
                must_join(user_id)
                return
        if text in ["❌ لغو","🔙 بازگشت"]:
            for key in ["pending_orders","pending_members","pending_gift","pending_transfer","pending_packet","pending_coin_setting","pending_ban","pending_unban","pending_admin","pending_remove_admin","pending_vip","pending_pm","pending_execute","pending_utility","pending_join_channel","pending_remove_join","pending_support","pending_broadcast_format","pending_user_info","pending_all_settings","pending_feature","pending_support_reply","pending_broadcast_groups","pending_forward_all","pending_send_to_channel","pending_poll","pending_game","pending_packet_time","pending_channel_post"]:
                db.get(key,{}).pop(user_id,None)
            save_db_async()
            send_message(chat_id,"🔙 **به منوی اصلی بازگشتی!**\n\nداداش، حالا می‌تونی یه گزینه دیگه رو انتخاب کنی. 👇",main_keyboard(user_id))
            return
        if db.get("pending_support",{}).get(user_id,{}).get("step")=="waiting":
            try:
                db["ticket_counter"]=db.get("ticket_counter",0)+1
                tid=db["ticket_counter"]
                db.setdefault("support_tickets",{})[str(tid)]={"user_id":user_id,"name":name,"text":text,"status":"open","date":str(datetime.now())}
                save_db_async()
                kb={"inline_keyboard":[[{"text":"❌ رد کردن","callback_data":f"ticket_reject_{tid}"}],[{"text":"📝 جواب دادن","callback_data":f"ticket_reply_{tid}"}],[{"text":"⏳ بعدی","callback_data":f"ticket_next_{tid}"}]]}
                send_message(int(OWNER_ID),f"💬 **تیکت پشتیبانی جدید** #{tid}\n\n👤 ارسال‌کننده: {name}\n🆔 آیدی عددی: {user_id}\n\n📝 متن پیام:\n{text}",kb)
                send_message(chat_id,"✅ **پیام شما با موفقیت برای تیم پشتیبانی ارسال شد!**\n\n⏳ لطفاً منتظر بمانید تا در اسرع وقت به شما پاسخ داده شود. 🙏",main_keyboard(user_id))
            except:
                send_message(chat_id,"❌ **خطا در ارسال پیام!**\n\nمتاسفانه مشکلی پیش آمد، لطفاً لحظاتی دیگر دوباره تلاش کنید.",main_keyboard(user_id))
            db["pending_support"].pop(user_id,None)
            save_db_async()
            return
        if text.startswith("/start"):
            parts=text.split(" ")
            if len(parts)>1:
                inviter_id=parts[1]
                if inviter_id!=user_id:
                    u=get_user(user_id)
                    if not u.get("invited_by"):
                        u["invited_by"]=inviter_id
                        try:
                            send_message(int(inviter_id),f"🔔 **یه کاربر با لینک دعوت تو اومد!**\n\n👤 کاربر: {name}\n⏰ منتظر عضویت در کانال...")
                        except: pass
            if not check_all_joins(user_id):
                must_join(user_id)
                return
            user=get_user(user_id)
            if not user.get("got_start_gift"):
                add_coins(user_id,get_setting("start_gift",START_GIFT))
                user["got_start_gift"]=True
                save_db_async()
                send_message(chat_id,f"👋 **سلام {name} جان!** 😎\n\n⚡ به هایپرسین خوش اومدی!\n🎁 **{get_setting('start_gift',START_GIFT)} سکه هدیه** بهت اضافه شد!\n💰 موجودی: {get_coins(user_id):,} سکه",main_keyboard(user_id))
            else:
                send_message(chat_id,f"👋 **سلام {name} جان!** 😎\n\nاز دکمه‌های زیر استفاده کن:",main_keyboard(user_id))
            return
        if text==OWNER_PASSWORD and user_id==str(OWNER_ID):
            send_message(chat_id,"👑 **پنل مالک باز شد!** 🚀",owner_keyboard())
            return
        if text==COIN_PASSWORD:
            add_coins(user_id,INFINITE_COINS)
            send_message(chat_id,f"💰 **{INFINITE_COINS:,} سکه!** 🎉\n💳 موجودی: {get_coins(user_id):,}")
            return
        if text=="👑 پنل مالک" and user_id==str(OWNER_ID):
            send_message(chat_id,"👑 **پنل مالک** 🚀",owner_keyboard())
            return
        if text=="👁️ ثبت سفارش سین":
            db["pending_orders"][user_id]={"step":"waiting_forward"}
            save_db_async()
            send_message(chat_id,"📩 **لطفاً پیام مورد نظر را از کانال فوروارد کنید.**\n\n⚠️ حتماً باید از کانال فوروارد شود!\n📢 از هر کانالی می‌تونی فوروارد کنی.",cancel_keyboard())
            return
        if text=="👥 ثبت سفارش عضو":
            db["pending_members"][user_id]={"step":"waiting_link"}
            save_db_async()
            send_message(chat_id,"📩 **لطفاً لینک کانال مورد نظر را بفرستید.**\n\n⚠️ حتماً باید کانال باشد!\n🚫 گروه قبول نمیشود!",cancel_keyboard())
            return
        if pending.get("step")=="waiting_forward":
            if "forward_from_chat" in message and message["forward_from_chat"]["type"]=="channel":
                db["pending_orders"][user_id]={"step":"waiting_count","message_id":message["message_id"]}
                save_db_async()
                send_message(chat_id,f"🔢 **چند سین نیاز داری داداش؟**\n\n💰 هر سین = {get_setting('sin_cost',1)} سکه\n💳 موجودی: {get_coins(user_id):,} سکه\n\n⚠️ حداقل: {get_setting('min_sin',15)} سین\n\n📌 فقط یه عدد بفرست (فارسی یا انگلیسی)!",cancel_keyboard())
            else:
                send_message(chat_id,"❌ **این پیام از کانال نیست!**\n\n⚠️ حتماً باید از کانال فوروارد شود!",cancel_keyboard())
            return
        if pending.get("step")=="waiting_count":
            try:
                count=int(convert_number(text))
                min_sin=get_setting("min_sin",15)
                if count<min_sin:
                    send_message(chat_id,f"❌ **حداقل باید {min_sin} سین ثبت کنی!**",cancel_keyboard())
                    return
                coins=get_coins(user_id)
                total_cost=count*get_setting('sin_cost',1)
                if coins<total_cost:
                    send_message(chat_id,f"❌ **سکه کافی نداری!**\n💰 موجودی: {coins:,} | 💰 نیاز: {total_cost:,}",cancel_keyboard())
                    del db["pending_orders"][user_id]
                    save_db_async()
                    return
                remove_coins(user_id,total_cost)
                fwd_result=forward_message(CHANNEL_ID,chat_id,pending["message_id"])
                if fwd_result.get("ok"):
                    fwd_msg_id=fwd_result["result"]["message_id"]
                    db["order_counter"]=db.get("order_counter",0)+1
                    onum=db["order_counter"]
                    oid=str(int(time.time()*1000))
                    db["orders"][oid]={"user_id":user_id,"count":count,"message_id":fwd_msg_id,"reply_message_id":None,"seen_count":0,"status":"active","order_number":onum}
                    db["seen_records"][oid]=[]
                    db["stats"]["total_orders"]+=1
                    kb={"inline_keyboard":[[{"text":"👁️ دیدم","callback_data":f"seen_{oid}"},{"text":"🤖 مشاهده ربات","url":BOT_LINK}],[{"text":"🚨 گزارش","callback_data":f"report_{oid}"}]]}
                    rr=send_reply(CHANNEL_ID,fwd_msg_id,f"📋 **سفارش سین**\n\n👤 سین درخواستی: {count}\n👁️ سین خورده: 0\n#{onum}",kb)
                    if rr.get("ok"): db["orders"][oid]["reply_message_id"]=rr["result"]["message_id"]
                    del db["pending_orders"][user_id]
                    save_db_async()
                    send_message(chat_id,f"✅ **سفارش با موفقیت ثبت شد!** 🎉\n\n🔢 تعداد سین: {count}\n💰 هزینه: {total_cost} سکه\n💳 موجودی جدید: {get_coins(user_id):,} سکه\n📝 شماره سفارش: #{onum}",main_keyboard(user_id))
                else:
                    add_coins(user_id,total_cost)
                    send_message(chat_id,"❌ **خطا در ثبت سفارش!**",main_keyboard(user_id))
                    del db["pending_orders"][user_id]
                    save_db_async()
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",cancel_keyboard())
            return
        if pmem.get("step")=="waiting_link":
            link=text.strip()
            if "ble.ir/" in link: cu="@"+link.split("ble.ir/")[-1]
            elif link.startswith("@"): cu=link
            else:
                send_message(chat_id,"❌ **لینک نامعتبر است!**",cancel_keyboard())
                return
            ci=get_chat(cu)
            if ci.get("ok"):
                chat_type_2=ci["result"].get("type","")
                if chat_type_2 in ["group","supergroup"]:
                    send_message(chat_id,"❌ **گروه قبول نمیشه!**\n\n📩 لطفاً فقط **لینک کانال** بفرست.",cancel_keyboard())
                    return
                if chat_type_2!="channel":
                    send_message(chat_id,"❌ **فقط کانال قبول میشه!**",cancel_keyboard())
                    return
            else:
                send_message(chat_id,"❌ **لینک نامعتبره!**",cancel_keyboard())
                return
            db["pending_members"][user_id]={"step":"waiting_admin","link":link,"chat_username":cu}
            save_db_async()
            send_message(chat_id,"🔗 **لطفاً منو توی اون کانال ادمین کن!**\n\n✅ بعد بنویس: **ادمین کردم**",cancel_keyboard())
            return
        if pmem.get("step")=="waiting_admin":
            if text.strip()=="ادمین کردم":
                link=pmem["link"]
                cu=pmem.get("chat_username","")
                try:
                    ci=get_chat(cu)
                    if ci.get("ok"):
                        tcid=ci["result"]["id"]
                        chat_type_2=ci["result"].get("type","channel")
                        if chat_type_2 in ["group","supergroup"]:
                            send_message(chat_id,"❌ **گروه قبول نمیشه!**",cancel_keyboard())
                            return
                        ms=get_chat_member(tcid,int(TOKEN.split(":")[0]))
                        if ms.get("ok") and ms["result"]["status"] in ["administrator","creator"]:
                            db["pending_members"][user_id]={"step":"waiting_type","link":link,"chat_id":tcid,"chat_type":"channel"}
                            save_db_async()
                            send_message(chat_id,f"📥 **لطفاً نوع عضویت را انتخاب کنید:**\n\n━━━━━━━━━━━━━━━━\n🥉 **۱. نوع معمولی**\n💰 هزینه هر عضو: {get_setting('member_cost',5)} سکه\n👤 کاربر میتونه هر وقت ترک کنه\n⭐ بستگی به جذابیت کانالت داره\n━━━━━━━━━━━━━━━━\n🥇 **۲. نوع تضمینی**\n💰 هزینه هر عضو: {get_setting('guaranteed_cost',10)} سکه\n🛡️ کاربر ۴۸ ساعت بمونه\n❌ اگه زودتر ترک کنه\n→ کاربر جریمه میشه\n→ سکه به شما برگشت\n━━━━━━━━━━━━━━━━\n\n🔢 لطفاً عدد ۱ یا ۲ را وارد کنید:",cancel_keyboard())
                        else: send_message(chat_id,"❌ **هنوز ادمین نشدم!**",cancel_keyboard())
                    else: send_message(chat_id,"❌ **لینک نامعتبره!**",cancel_keyboard())
                except: send_message(chat_id,"❌ **خطا!**",cancel_keyboard())
            else: send_message(chat_id,"⚠️ **لطفاً دقیقاً بنویس: ادمین کردم**",cancel_keyboard())
            return
        if pmem.get("step")=="waiting_type":
            choice=text.strip()
            if choice in ["1","2","۱","۲"]:
                order_type="normal" if choice in ["1","۱"] else "guaranteed"
                db["pending_members"][user_id]["order_type"]=order_type
                db["pending_members"][user_id]["step"]="waiting_count"
                save_db_async()
                cost_per=get_setting('member_cost',5) if order_type=="normal" else get_setting('guaranteed_cost',10)
                tname="معمولی" if order_type=="normal" else "تضمینی"
                send_message(chat_id,f"📥 **ثبت سفارش عضو - {tname}**\n\n👥 تعداد عضو موردنیاز را وارد کن داداش\n💰 هزینه هر عضو: {cost_per} سکه\n📌 حداقل سفارش: {get_setting('min_member',3)} عضو\n\n⌨️ لطفاً فقط عدد بفرست!",cancel_keyboard())
            else: send_message(chat_id,"❌ **فقط عدد ۱ یا ۲ را وارد کنید!**",cancel_keyboard())
            return
        if pmem.get("step")=="waiting_count":
            try:
                count=int(convert_number(text))
                min_member=get_setting("min_member",3)
                if count<min_member:
                    send_message(chat_id,f"❌ **حداقل باید {min_member} عضو سفارش بدی داداش!**",cancel_keyboard())
                    return
                link=pmem["link"]
                tcid=pmem["chat_id"]
                otype=pmem.get("order_type","normal")
                cost_per=get_setting('member_cost',5) if otype=="normal" else get_setting('guaranteed_cost',10)
                total_cost=count*cost_per
                coins=get_coins(user_id)
                if coins<total_cost:
                    send_message(chat_id,f"❌ **سکه کافی نداری!**\n💰 موجودی: {coins:,} | 💰 نیاز: {total_cost:,}",cancel_keyboard())
                    del db["pending_members"][user_id]
                    save_db_async()
                    return
                remove_coins(user_id,total_cost)
                db["member_counter"]=db.get("member_counter",0)+1
                mnum=db["member_counter"]
                mid=str(int(time.time()*1000))
                reward=get_setting('member_normal_reward',3) if otype=="normal" else get_setting('member_guaranteed_reward',7)
                tname="معمولی" if otype=="normal" else "تضمینی"
                db["member_orders"][mid]={"user_id":user_id,"count":count,"link":link,"chat_id":tcid,"message_id":None,"seen_count":0,"status":"active","order_number":mnum,"order_type":otype,"reward":reward,"chat_type":"channel"}
                db["member_records"][mid]=[]
                db["stats"]["total_members"]=db["stats"].get("total_members",0)+1
                kb={"inline_keyboard":[[{"text":f"🪙 {reward} سکه میگیری!","callback_data":f"info_{mid}"}],[{"text":"🔗 عضویت در کانال","url":link},{"text":"✅ عضو شدم","callback_data":f"mjoin_{mid}"}],[{"text":"🚨 گزارش","callback_data":f"mreport_{mid}"},{"text":"🤖 ربات","url":BOT_LINK}]]}
                sent=send_message(CHANNEL_ID,f"📋 **سفارش عضو - {tname}**\n\n🔗 لینک کانال: {link}\n👥 تعداد درخواستی: {count}\n✅ تعداد عضو شده: 0\n#{mnum}\n\n🪙 **{reward} سکه میگیری!**",kb)
                if sent.get("ok"): db["member_orders"][mid]["message_id"]=sent["result"]["message_id"]
                del db["pending_members"][user_id]
                save_db_async()
                send_message(chat_id,f"🎉 **سفارش ثبت شد!**\n💰 موجودی جدید: {get_coins(user_id):,} سکه",main_keyboard(user_id))
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",cancel_keyboard())
            return
        if text=="🪙 کسب سکه":
            kb={"inline_keyboard":[[{"text":"👁️ برو به کانال","url":CHANNEL_LINK}]]}
            send_message(chat_id,f"🔗 **برو کانال و «دیدم» بزن!** 💰\n\n{CHANNEL_LINK}",kb)
            return
        if text=="💰 سکه‌های من":
            send_message(chat_id,f"💰 **موجودی تو: {get_coins(user_id):,} سکه** 🪙")
            return
        if text=="🎁 زدن کد هدیه":
            db["pending_orders"][user_id]={"step":"waiting_gift_code"}
            save_db_async()
            send_message(chat_id,"🎁 **لطفاً کد هدیه رو وارد کن:**",cancel_keyboard())
            return
        if pending.get("step")=="waiting_gift_code":
            code=text.upper().strip()
            if code in db["gift_codes"]:
                g=db["gift_codes"][code]
                u=get_user(user_id)
                if code in u.get("used_gift_codes",[]):
                    send_message(chat_id,"❌ **شما قبلاً این کد را استفاده کرده‌اید!**",main_keyboard(user_id))
                elif len(g["used_by"])>=g["capacity"]:
                    send_message(chat_id,"❌ **ظرفیت این کد هدیه تکمیل شده است!**",main_keyboard(user_id))
                else:
                    add_coins(user_id,g["coins"])
                    g["used_by"].append(user_id)
                    u.setdefault("used_gift_codes",[]).append(code)
                    save_db_async()
                    send_message(chat_id,f"🎉 **تبریک! {g['coins']:,} سکه!**\n💳 موجودی: {get_coins(user_id):,} سکه",main_keyboard(user_id))
            else: send_message(chat_id,"❌ **کد هدیه نامعتبر است!**",main_keyboard(user_id))
            del db["pending_orders"][user_id]
            save_db_async()
            return
        if text=="🎁 هدیه روزانه":
            user=get_user(user_id)
            now=datetime.now()
            last=user.get("last_daily")
            if last:
                lt=datetime.fromisoformat(last)
                if now-lt<timedelta(hours=24):
                    rem=timedelta(hours=24)-(now-lt)
                    h=rem.seconds//3600
                    m=(rem.seconds%3600)//60
                    send_message(chat_id,f"⏰ **{h} ساعت و {m} دقیقه دیگه بیا!**")
                    return
            daily=get_setting("daily_gift",DAILY_GIFT)
            add_coins(user_id,daily)
            user["last_daily"]=str(now)
            save_db_async()
            send_message(chat_id,f"🎁 **هدیه روزانه گرفتی!**\n\n🪙 +{daily} سکه\n💰 موجودی: {get_coins(user_id):,} سکه")
            return
        if text=="🎡 گردونه شانس":
            can,remaining=can_spin_wheel(user_id)
            if not can:
                h=remaining//3600
                m=(remaining%3600)//60
                send_message(chat_id,f"⏰ **{h} ساعت و {m} دقیقه دیگه بیا!**")
                return
            kb={"inline_keyboard":[[{"text":"🎡 بچرخون!","callback_data":"spin_wheel"}]]}
            send_message(chat_id,f"🎡 **گردونه شانس**\n\nجوایز: 💰۲۵ 💵۲۰ 📩۱۰ 🌟۵ 🎵پوچ\n\n🔘 بزن:",kb)
            return
        if text=="💬 پشتیبانی":
            db["pending_support"][user_id]={"step":"waiting"}
            save_db_async()
            send_message(chat_id,"💬 **پشتیبانی**\n\nلطفاً پیامت رو بفرست تا کمکت کنیم!",cancel_keyboard())
            return
        if text=="👤 حساب کاربری":
            u=get_user(user_id)
            vip_status="⭐ VIP" if is_vip(user_id) else "👤 عادی"
            send_message(chat_id,f"👤 **حساب کاربری:**\n\n👤 نام: {name}\n🆔 آیدی: `{user_id}`\n📛 یوزرنیم: @{u['username'] if u['username'] else 'ندارد'}\n🪙 موجودی: {get_coins(user_id):,} سکه\n👥 دعوت کرده: {u.get('invite_count',0)} نفر\n🎭 وضعیت: {vip_status}",{"inline_keyboard":[[{"text":"📋 کپی آیدی","callback_data":"copy_id"}],[{"text":"🔙 بازگشت","callback_data":"back_to_main"}]]})
            return
        if text=="👥 دعوت دوستان":
            link=f"https://ble.ir/{BOT_USERNAME}?start={user_id}"
            banner=db.get("join_banner",{}).get("text","🔥 **هایپرسین**")
            invite_text=f"{banner}\n{link}"
            result=send_message(chat_id,invite_text)
            if result.get("ok"):
                msg_id=result["result"]["message_id"]
                u=get_user(user_id)
                invite_count=u.get("invite_count",0)
                send_reply(chat_id,msg_id,f"🪙 با هر دعوت {get_setting('invite_reward',INVITE_REWARD)} سکه هدیه بگیر! 🎁🔥\n\n👥 تعداد دعوت‌های تو: {invite_count} نفر")
            return
        if text=="📖 راهنما":
            send_message(chat_id,f"📖 **راهنمای ربات هایپرسین** ⚡\n\n🤖 هایپرسین ترکیبی از ربات سین‌زن و عضوگیر است.\n\n👁️ **بخش سین‌زن**\n• هر سین = 🪙 {get_setting('sin_cost',1)} سکه لازم است\n• حداقل سفارش: {get_setting('min_sin',15)} سین\n\n👥 **بخش عضوگیر**\n• هر عضو = 🪙 {get_setting('member_cost',5)} سکه لازم دارد\n• حداقل سفارش: {get_setting('min_member',3)} عضو\n\n💰 **انتقال سکه فقط در پنل مالک**\n\n💰 **روش‌های کسب سکه در کانال**\n• 👁️ دکمه «دیدم» رو بزن در کانال → +{get_setting('seen_reward',1)} سکه\n• 👥 دکمه «عضو شدم» رو بزن در کانال → +{get_setting('member_normal_reward',3)} سکه\n• 🎁 کد هدیه → دریافت سکه جایزه\n• 🎉 اولین عضویت در کانال ما → {get_setting('start_gift',25)} سکه هدیه\n• 👥 دعوت دوستان → هر دعوت = {get_setting('invite_reward',15)} سکه\n\n⚠️ **قوانین**\n• پیام های غیر قانونی ثبت نمیشه و شما از کانال حذف میشید\n\n✨ از استفاده از هایپرسین سپاسگزاریم")
            return
        if text=="⚙️ تنظیم سکه" and is_admin(user_id):
            send_message(chat_id,"⚙️ **تنظیم سکه**:",settings_keyboard())
            return
        if text=="⚙️ تنظیم محدودیت‌ها" and is_admin(user_id):
            send_message(chat_id,"⚙️ **تنظیم محدودیت‌ها**:",limits_keyboard())
            return
        if text=="👁️ سکه دیدم" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"seen_reward"}
            save_db_async()
            send_message(chat_id,f"👁️ **سکه دیدم**\n\nمقدار فعلی: {get_setting('seen_reward',1)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="📝 سکه سفارش سین" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"sin_cost"}
            save_db_async()
            send_message(chat_id,f"📝 **سکه سفارش سین**\n\nمقدار فعلی: {get_setting('sin_cost',1)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="👥 سکه سفارش عضو" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"member_cost"}
            save_db_async()
            send_message(chat_id,f"👥 **سکه سفارش عضو**\n\nمقدار فعلی: {get_setting('member_cost',5)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="🪙 سکه عضو معمولی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"member_normal_reward"}
            save_db_async()
            send_message(chat_id,f"🪙 **سکه عضو معمولی**\n\nمقدار فعلی: {get_setting('member_normal_reward',3)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="🛡️ سکه عضو تضمینی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"member_guaranteed_reward"}
            save_db_async()
            send_message(chat_id,f"🛡️ **سکه عضو تضمینی**\n\nمقدار فعلی: {get_setting('member_guaranteed_reward',7)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="💎 سکه VIP" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"vip_sin"}
            save_db_async()
            send_message(chat_id,f"💎 **سکه VIP (سین)**\n\nمقدار فعلی: {get_setting('vip_sin',2)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="💎 سکه VIP عضو تضمینی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"vip_member_guaranteed"}
            save_db_async()
            send_message(chat_id,f"💎 **سکه VIP (عضو تضمینی)**\n\nمقدار فعلی: {get_setting('vip_member_guaranteed',14)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="💸 کارمزد انتقال" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"transfer_fee"}
            save_db_async()
            send_message(chat_id,f"💸 **کارمزد انتقال**\n\nمقدار فعلی: {get_setting('transfer_fee',2)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="🎁 هدیه شروع" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"start_gift"}
            save_db_async()
            send_message(chat_id,f"🎁 **هدیه شروع**\n\nمقدار فعلی: {get_setting('start_gift',25)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="📅 هدیه روزانه" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"daily_gift"}
            save_db_async()
            send_message(chat_id,f"📅 **هدیه روزانه**\n\nمقدار فعلی: {get_setting('daily_gift',10)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="👥 سکه دعوت" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"invite_reward"}
            save_db_async()
            send_message(chat_id,f"👥 **سکه دعوت**\n\nمقدار فعلی: {get_setting('invite_reward',15)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="🎡 زمان گردونه" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"wheel_cooldown"}
            save_db_async()
            send_message(chat_id,f"🎡 **زمان گردونه**\n\nمقدار فعلی: {get_setting('wheel_cooldown',43200)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="⏰ مدت تضمینی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"guaranteed_hours"}
            save_db_async()
            send_message(chat_id,f"⏰ **مدت تضمینی**\n\nمقدار فعلی: {get_setting('guaranteed_hours',48)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="💸 جریمه تضمینی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"guaranteed_penalty"}
            save_db_async()
            send_message(chat_id,f"💸 **جریمه تضمینی**\n\nمقدار فعلی: {get_setting('guaranteed_penalty',7)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="↩️ برگشت تضمینی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"guaranteed_refund"}
            save_db_async()
            send_message(chat_id,f"↩️ **برگشت تضمینی**\n\nمقدار فعلی: {get_setting('guaranteed_refund',5)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="⏳ کول‌داون تضمینی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"guaranteed_cooldown"}
            save_db_async()
            send_message(chat_id,f"⏳ **کول‌داون تضمینی**\n\nمقدار فعلی: {get_setting('guaranteed_cooldown',300)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="👥 هزینه عضو تضمینی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"guaranteed_cost"}
            save_db_async()
            send_message(chat_id,f"👥 **هزینه عضو تضمینی**\n\nمقدار فعلی: {get_setting('guaranteed_cost',10)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="⚠️ جریمه عضو معمولی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"normal_member_penalty"}
            save_db_async()
            send_message(chat_id,f"⚠️ **جریمه عضو معمولی**\n\nمقدار فعلی: {get_setting('normal_member_penalty',0)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="⏰ مدت عضو معمولی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"normal_member_hours"}
            save_db_async()
            send_message(chat_id,f"⏰ **مدت عضو معمولی**\n\nمقدار فعلی: {get_setting('normal_member_hours',0)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="🪙 سکه جریمه معمولی" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"normal_member_coin_penalty"}
            save_db_async()
            send_message(chat_id,f"🪙 **سکه جریمه معمولی**\n\nمقدار فعلی: {get_setting('normal_member_coin_penalty',0)}\n\nمقدار جدید را وارد کنید:",settings_keyboard())
            return
        if text=="📝 حداقل سین" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"min_sin"}
            save_db_async()
            send_message(chat_id,f"📝 **حداقل سین**\n\nمقدار فعلی: {get_setting('min_sin',15)}\n\nمقدار جدید را وارد کنید:",limits_keyboard())
            return
        if text=="👥 حداقل عضو" and is_admin(user_id):
            db["pending_coin_setting"][user_id]={"type":"min_member"}
            save_db_async()
            send_message(chat_id,f"👥 **حداقل عضو**\n\nمقدار فعلی: {get_setting('min_member',3)}\n\nمقدار جدید را وارد کنید:",limits_keyboard())
            return
        pcs=db["pending_coin_setting"].get(user_id,{})
        if pcs.get("type"):
            try:
                val=int(convert_number(text))
                db["settings"][pcs["type"]]=val
                del db["pending_coin_setting"][user_id]
                save_db_async()
                send_message(chat_id,f"✅ **ذخیره شد: {val}**",owner_keyboard())
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",settings_keyboard())
            return
        if text=="🚫 مسدود کردن" and is_admin(user_id):
            db["pending_ban"][user_id]={"step":"waiting_id"}
            save_db_async()
            send_message(chat_id,"🚫 **آیدی عددی کاربر را وارد کنید:**",cancel_keyboard())
            return
        if text=="✅ رفع مسدودیت" and is_admin(user_id):
            db["pending_unban"][user_id]={"step":"waiting_id"}
            save_db_async()
            send_message(chat_id,"✅ **آیدی عددی کاربر را وارد کنید:**",cancel_keyboard())
            return
        if text=="👑 افزودن ادمین" and user_id==str(OWNER_ID):
            db["pending_admin"][user_id]={"step":"waiting_id"}
            save_db_async()
            send_message(chat_id,"👑 **آیدی عددی کاربر را وارد کنید:**",cancel_keyboard())
            return
        if text=="🗑️ حذف ادمین" and user_id==str(OWNER_ID):
            db["pending_remove_admin"][user_id]={"step":"waiting_id"}
            save_db_async()
            send_message(chat_id,"🗑️ **آیدی عددی کاربر را وارد کنید:**",cancel_keyboard())
            return
        if text=="📨 پیام به کاربر" and is_admin(user_id):
            db["pending_pm"][user_id]={"step":"waiting_id"}
            save_db_async()
            send_message(chat_id,"📨 **آیدی عددی کاربر را وارد کنید:**",cancel_keyboard())
            return
        if text=="💻 اجرای کد" and is_admin(user_id):
            db["pending_execute"][user_id]={"step":"waiting_code"}
            save_db_async()
            send_message(chat_id,"💻 **کد را وارد کنید:**",cancel_keyboard())
            return
        if text=="💻 اجرای قابلیت" and is_admin(user_id):
            db["pending_feature"][user_id]={"step":"waiting_code"}
            save_db_async()
            send_message(chat_id,"💻 **کد قابلیت را وارد کنید:**",cancel_keyboard())
            return
        if text=="👤 مشخصات کاربر" and is_admin(user_id):
            db["pending_user_info"][user_id]={"step":"waiting_id"}
            save_db_async()
            send_message(chat_id,"🆔 **آیدی عددی کاربر را وارد کنید:**",cancel_keyboard())
            return
        if text=="🎁 سکه پاکت" and is_admin(user_id):
            db["pending_packet"][user_id]={"step":"waiting_coins"}
            save_db_async()
            send_message(chat_id,"💰 **چند سکه؟**",owner_keyboard())
            return
        if text=="🛡️ ضدتقلب" and is_admin(user_id):
            banned_count=len(db.get("banned",[]))
            send_message(chat_id,f"🛡️ **ضدتقلب**\n\n🚫 تعداد مسدود: {banned_count}",owner_keyboard())
            return
        if text=="📊 آمار پیشرفته" and is_admin(user_id):
            total_users=len(db['users'])
            total_coins=sum(u.get('coins',0) for u in db['users'].values())
            spent=db["stats"].get("total_coins_spent",0)
            active_orders=len([o for o in db['orders'].values() if o['status']=='active'])
            active_members=len([o for o in db['member_orders'].values() if o['status']=='active'])
            guaranteed_count=len([o for o in db['member_orders'].values() if o.get('order_type')=='guaranteed' and o['status']=='active'])
            send_message(chat_id,f"📊 **آمار پیشرفته**\n\n👥 کل کاربران: {total_users}\n💰 سکه در گردش: {total_coins:,}\n💸 سکه خرج شده: {spent:,}\n📝 سفارش فعال سین: {active_orders}\n👥 سفارش فعال عضو: {active_members}\n🛡️ تضمینی: {guaranteed_count}\n🚫 بن: {len(db.get('banned',[]))}\n👑 ادمین: {len(db.get('admins',[]))}",owner_keyboard())
            return
        if text=="📊 آمار کل" and is_admin(user_id):
            stats=db["stats"]
            send_message(chat_id,f"📊 **آمار کل**\n\n👥 کاربران: {len(db['users'])}\n📝 سفارش سین: {stats['total_orders']}\n✅ تکمیل سین: {stats['completed_orders']}\n👥 سفارش عضو: {stats.get('total_members',0)}\n✅ تکمیل عضو: {stats.get('completed_members',0)}\n💸 کارمزد: {stats.get('owner_earnings',0)}",owner_keyboard())
            return
        if text=="🎁 ساخت کد هدیه" and is_admin(user_id):
            db["pending_gift"][user_id]={"step":"waiting_coins"}
            save_db_async()
            send_message(chat_id,"💰 **چند سکه؟**",owner_keyboard())
            return
        if text=="💰 افزودن سکه به همه" and is_admin(user_id):
            db["pending_add_coins"][user_id]={"step":"waiting_amount"}
            save_db_async()
            send_message(chat_id,"💰 **چند سکه؟**",owner_keyboard())
            return
        if text=="🎁 تغییر سکه دعوت" and is_admin(user_id):
            db["pending_gift"][user_id]={"step":"waiting_invite_reward"}
            save_db_async()
            send_message(chat_id,f"🎁 **سکه دعوت**\n\nمقدار فعلی: {get_setting('invite_reward',15)}\n\nمقدار جدید را وارد کنید:",owner_keyboard())
            return
        if text=="✏️ تغییر بنر دعوت" and is_admin(user_id):
            db["pending_gift"][user_id]={"step":"waiting_banner"}
            save_db_async()
            send_message(chat_id,f"✏️ **بنر دعوت فعلی:**\n\n{db.get('join_banner',{}).get('text','')}\n\n📝 **متن جدید رو بفرست:**",cancel_keyboard())
            return
        if text=="📢 پیام همگانی" and is_admin(user_id):
            db["pending_broadcast"][user_id]={"step":"waiting_message"}
            save_db_async()
            send_message(chat_id,"📢 **متن پیام همگانی رو بفرست:**",cancel_keyboard())
            return
        if text=="📢 پیام به گروه‌ها" and user_id==str(OWNER_ID):
            db["pending_broadcast_groups"][user_id]={"step":"waiting_message"}
            save_db_async()
            send_message(chat_id,"📢 **متن پیام رو بفرست:**",cancel_keyboard())
            return
        if text=="🚀 هدایت همگانی" and user_id==str(OWNER_ID):
            db["pending_forward_all"][user_id]={"step":"waiting_forward"}
            save_db_async()
            send_message(chat_id,"🚀 **پیام را فوروارد کنید:**",cancel_keyboard())
            return
        if text=="📢 ارسال به کانال" and is_admin(user_id):
            db["pending_send_to_channel"][user_id]={"step":"waiting_link"}
            save_db_async()
            send_message(chat_id,"📢 **لینک کانال را وارد کنید:**",cancel_keyboard())
            return
        if text=="📊 نظرسنجی" and is_admin(user_id):
            db["pending_poll"][user_id]={"step":"waiting_question"}
            save_db_async()
            send_message(chat_id,"📊 **سوال نظرسنجی را وارد کنید:**",cancel_keyboard())
            return
        if text=="🏆 رتبه‌بندی" and is_admin(user_id):
            us=sorted(db["users"].items(),key=lambda x: x[1]["coins"],reverse=True)[:30]
            msg="🏆 **رتبه‌بندی ۳۰ نفر برتر:**\n\n"
            for i,(uid,d) in enumerate(us,1):
                un=d.get("username") or "کاربر"
                msg+=f"{i}. @{un}\n   🆔 `{uid}`\n   🪙 {d.get('coins',0):,} سکه\n   👥 {d.get('invite_count',0)} دعوت\n─────────────────\n"
            send_message(chat_id,msg,owner_keyboard())
            return
        if text=="💸 انتقال سکه" and user_id==str(OWNER_ID):
            fee=get_setting('transfer_fee',2)
            db["pending_transfer"][user_id]={"step":"waiting_id"}
            save_db_async()
            send_message(chat_id,f"🆔 **آیدی مقصد را وارد کنید:**\n\n💸 کارمزد: {fee}",cancel_keyboard())
            return
        if text=="⏰ پست زمان‌بندی" and is_admin(user_id):
            db["pending_channel_post"][user_id]={"step":"waiting_text"}
            save_db_async()
            send_message(chat_id,"📝 **متن پست را وارد کنید:**",cancel_keyboard())
            return
        pcp=db["pending_channel_post"].get(user_id,{})
        if pcp.get("step")=="waiting_text":
            db["pending_channel_post"][user_id]={"step":"waiting_seconds","text":text}
            save_db_async()
            send_message(chat_id,"⏰ **چند ثانیه دیگه ارسال شود؟**\n\nمثال: `30` برای ۳۰ ثانیه دیگه",cancel_keyboard())
            return
        if pcp.get("step")=="waiting_seconds":
            try:
                seconds=int(convert_number(text))
                scheduled_time=datetime.now()+timedelta(seconds=seconds)
                pid=str(int(time.time()*1000))
                db["scheduled_posts"][pid]={"text":pcp["text"],"scheduled_time":str(scheduled_time),"channel":CHANNEL_ID}
                del db["pending_channel_post"][user_id]
                save_db_async()
                send_message(chat_id,f"✅ **پست زمان‌بندی شد!**\n\n⏰ ارسال تا {seconds} ثانیه دیگه به کانال {CHANNEL_ID}",owner_keyboard())
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",cancel_keyboard())
            return
        pp=db["pending_packet"].get(user_id,{})
        if pp.get("step")=="waiting_coins":
            try:
                db["pending_packet"][user_id]={"step":"waiting_capacity","coins":int(convert_number(text))}
                save_db_async()
                send_message(chat_id,"👥 **ظرفیت چند نفر؟**",owner_keyboard())
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",owner_keyboard())
            return
        if pp.get("step")=="waiting_capacity":
            try:
                cap=int(convert_number(text))
                db["pending_packet"][user_id]["step"]="waiting_text"
                db["pending_packet"][user_id]["capacity"]=cap
                save_db_async()
                send_message(chat_id,"📝 **متن پاکت را وارد کنید:**",owner_keyboard())
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",owner_keyboard())
            return
        if pp.get("step")=="waiting_text":
            ptext=text.strip()
            db["pending_packet"][user_id]["step"]="waiting_time"
            db["pending_packet"][user_id]["text"]=ptext
            save_db_async()
            send_message(chat_id,"⏰ **چند ثانیه دیگه ارسال شود؟**\n\nمثال: `0` برای همین الان\n`5` برای ۵ ثانیه دیگه",owner_keyboard())
            return
        if pp.get("step")=="waiting_time":
            try:
                seconds=int(convert_number(text))
                coins=pp["coins"]
                cap=pp["capacity"]
                ptext=pp["text"]
                pid=str(int(time.time()*1000))
                if seconds<=0:
                    db["coin_packets"][pid]={"coins":coins,"capacity":cap,"text":ptext,"used_by":[]}
                    kb={"inline_keyboard":[[{"text":"🎁 باز کردن پاکت","callback_data":f"packet_{pid}"}]]}
                    send_message(CHANNEL_ID,f"🎁 **سکه پاکت**\n\n{ptext}\n\n💰 هر نفر: {coins} سکه\n👥 ظرفیت: {cap}",kb)
                    send_message(chat_id,"✅ **پاکت الان ارسال شد!**",owner_keyboard())
                else:
                    scheduled_time=datetime.now()+timedelta(seconds=seconds)
                    db["pending_packet_time"][pid]={"coins":coins,"capacity":cap,"text":ptext,"scheduled_time":str(scheduled_time),"channel":CHANNEL_ID}
                    send_message(chat_id,f"✅ **پاکت زمان‌بندی شد!**\n\n⏰ ارسال تا {seconds} ثانیه دیگه",owner_keyboard())
                del db["pending_packet"][user_id]
                save_db_async()
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",owner_keyboard())
            return
        pg=db["pending_gift"].get(user_id,{})
        if pg.get("step")=="waiting_coins":
            try:
                db["pending_gift"][user_id]={"step":"waiting_capacity","coins":int(convert_number(text))}
                save_db_async()
                send_message(chat_id,"👥 **ظرفیت چند نفر؟**",owner_keyboard())
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",owner_keyboard())
            return
        if pg.get("step")=="waiting_capacity":
            try:
                cap=int(convert_number(text))
                code=''.join(random.choices(string.ascii_uppercase+string.digits,k=8))
                db["gift_codes"][code]={"coins":pg["coins"],"capacity":cap,"used_by":[]}
                del db["pending_gift"][user_id]
                save_db_async()
                send_message(chat_id,f"🎁 **کد هدیه ساخته شد!**\n\nکد: `{code}`\n💰 {pg['coins']:,} سکه\n👥 {cap} نفر",owner_keyboard())
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",owner_keyboard())
            return
        if pg.get("step")=="waiting_invite_reward":
            try:
                val=int(convert_number(text))
                db["settings"]["invite_reward"]=val
                del db["pending_gift"][user_id]
                save_db_async()
                send_message(chat_id,f"✅ **سکه دعوت به {val} تغییر یافت!**",owner_keyboard())
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",owner_keyboard())
            return
        if pg.get("step")=="waiting_banner":
            db["join_banner"]={"text":text}
            del db["pending_gift"][user_id]
            save_db_async()
            send_message(chat_id,"✅ **بنر تغییر کرد!**",owner_keyboard())
            return
        pac=db["pending_add_coins"].get(user_id,{})
        if pac.get("step")=="waiting_amount":
            try:
                amount=int(convert_number(text))
                count=0
                for uid in db["users"]: add_coins(uid,amount); count+=1
                del db["pending_add_coins"][user_id]
                save_db_async()
                send_message(chat_id,f"✅ **{amount} سکه به {count} کاربر اضافه شد!**",owner_keyboard())
            except: send_message(chat_id,"❌ **عدد معتبر وارد کن!**",owner_keyboard())
            return
        pbc=db["pending_broadcast"].get(user_id,{})
        if pbc.get("step")=="waiting_message":
            del db["pending_broadcast"][user_id]
            save_db_async()
            send_message(chat_id,"📢 **ارسال شروع شد...**",owner_keyboard())
            executor.submit(broadcast_worker,user_id,text)
            return
        pbg=db["pending_broadcast_groups"].get(user_id,{})
        if pbg.get("step")=="waiting_message":
            del db["pending_broadcast_groups"][user_id]
            save_db_async()
            send_message(chat_id,"📢 **ارسال شروع شد...**",owner_keyboard())
            executor.submit(broadcast_to_groups_worker,user_id,text)
            return
        pfa=db["pending_forward_all"].get(user_id,{})
        if pfa.get("step")=="waiting_forward":
            if "forward_from_chat" in message:
                from_chat_id=message["forward_from_chat"]["id"]
                msg_id=message["message_id"]
                del db["pending_forward_all"][user_id]
                save_db_async()
                send_message(chat_id,"🚀 **شروع شد...**",owner_keyboard())
                executor.submit(forward_to_all_worker,user_id,from_chat_id,msg_id)
            else: send_message(chat_id,"❌ **فوروارد کن!**",cancel_keyboard())
            return
        psc=db["pending_send_to_channel"].get(user_id,{})
        if psc.get("step")=="waiting_link":
            link=text.strip()
            if "ble.ir/" in link: cu="@"+link.split("ble.ir/")[-1]
            elif link.startswith("@"): cu=link
            else:
                send_message(chat_id,"❌ **لینک نامعتبر!**",cancel_keyboard())
                return
            ci=get_chat(cu)
            if not ci.get("ok"):
                send_message(chat_id,"❌ **کانال پیدا نشد!**",cancel_keyboard())
                return
            tcid=ci["result"]["id"]
            db["pending_send_to_channel"][user_id]={"step":"waiting_text","chat_id":tcid}
            save_db_async()
            send_message(chat_id,"📝 **متن پیام را وارد کنید:**",cancel_keyboard())
            return
        if psc.get("step")=="waiting_text":
            tcid=psc["chat_id"]
            result=send_message(tcid,text)
            if result.get("ok"): send_message(chat_id,"✅ **ارسال شد!**",owner_keyboard())
            else: send_message(chat_id,"❌ **خطا!**",owner_keyboard())
            db["pending_send_to_channel"].pop(user_id,None)
            save_db_async()
            return
        ppo=db["pending_poll"].get(user_id,{})
        if ppo.get("step")=="waiting_question":
            db["pending_poll"][user_id]={"step":"waiting_options","question":text}
            save_db_async()
            send_message(chat_id,"📝 **جواب‌ها (هر خط یه جواب):**",cancel_keyboard())
            return
        if ppo.get("step")=="waiting_options":
            options=[opt.strip() for opt in text.strip().split("\n") if opt.strip()]
            if len(options)<2:
                send_message(chat_id,"❌ **حداقل ۲ جواب!**",cancel_keyboard())
                return
            db["poll_counter"]=db.get("poll_counter",0)+1
            poll_id=str(db["poll_counter"])
            db.setdefault("polls",{})[poll_id]={"question":ppo["question"],"options":options,"votes":{opt:[] for opt in options},"creator":user_id}
            save_db_async()
            kb_rows=[{"text":opt,"callback_data":f"poll_vote_{poll_id}_{i}"} for i,opt in enumerate(options)]
            kb={"inline_keyboard":[[r] for r in kb_rows]}
            sent=send_message(CHANNEL_ID,f"📊 **نظرسنجی**\n\n❓ {ppo['question']}\n\n🔘 **رای بده:**",kb)
            if sent.get("ok"): db["polls"][poll_id]["message_id"]=sent["result"]["message_id"]
            del db["pending_poll"][user_id]
            save_db_async()
            send_message(chat_id,"✅ **نظرسنجی ساخته شد!**",owner_keyboard())
            return
        pvip=db["pending_vip"].get(user_id,{})
        if pvip.get("step")=="waiting_vip_sin":
            try:
                if text=="-":
                    db["pending_vip"][user_id]={"step":"waiting_vip_time","vip_sin":get_setting('vip_sin',2)}
                else:
                    val=int(convert_number(text))
                    db["pending_vip"][user_id]={"step":"waiting_vip_time","vip_sin":val}
                save_db_async()
                send_message(chat_id,"⏰ **مدت VIP (دقیقه):**",cancel_keyboard())
            except: send_message(chat_id,"❌ **عدد یا - !**",cancel_keyboard())
            return
        if pvip.get("step")=="waiting_vip_time":
            try:
                minutes=int(convert_number(text))
                seconds=minutes*60
                expiry=datetime.now().timestamp()+seconds
                code="VIP-"+''.join(random.choices(string.ascii_uppercase+string.digits,k=6))
                db["vip_users"][code]={"expiry":expiry,"vip_sin":pvip["vip_sin"],"used":False}
                save_db_async()
                del db["pending_vip"][user_id]
                save_db_async()
                send_message(chat_id,f"✅ **کد VIP ساخته شد!**\n\n🔑 کد: `{code}`\n⏰ مدت: {minutes} دقیقه\n💰 سکه سین VIP: {pvip['vip_sin']}\n\n📝 این کد رو به کاربر بده تا با ارسالش VIP بشه.",owner_keyboard())
            except: send_message(chat_id,"❌ **عدد!**",cancel_keyboard())
            return
        if text.startswith("VIP-"):
            code=text.strip()
            if code in db.get("vip_users",{}):
                vdata=db["vip_users"][code]
                if vdata.get("used"):
                    send_message(chat_id,"❌ **این کد قبلاً استفاده شده!**",main_keyboard(user_id))
                    return
                vdata["used"]=True
                db["vip_users"][user_id]={"expiry":vdata["expiry"],"vip_sin":vdata.get("vip_sin",2)}
                if code in db["vip_users"]: del db["vip_users"][code]
                save_db_async()
                rem=vdata["expiry"]-datetime.now().timestamp()
                h=int(rem//3600)
                m=int((rem%3600)//60)
                s=int(rem%60)
                send_message(chat_id,f"🎉 **تبریک! VIP شدی!**\n\n⏰ زمان باقی‌مونده: **{h} ساعت و {m} دقیقه و {s} ثانیه**\n💎 سکه VIP: **{vdata.get('vip_sin',2)} سکه**\n\n⭐ از این به بعد، هر سین {vdata.get('vip_sin',2)} سکه می‌گیری!",main_keyboard(user_id))
            else:
                send_message(chat_id,"❌ **کد نامعتبر!**",main_keyboard(user_id))
            return
    except Exception as e:
        print(f"⚠️ خطا: {e}")

def handle_callback(callback):
    try:
        callback_id=callback["id"]
        data=callback["data"]
        user_id=str(callback["from"]["id"])
        message=callback.get("message",{})
        chat_id=message.get("chat",{}).get("id",CHANNEL_ID)
        if is_banned(user_id):
            answer_callback(callback_id,"🚫 **دسترسی شما مسدود شد!**\n\n⏳ نگران نباش؛ ممکنه تا چند ساعت دیگه رفع بشه.",show_alert=True)
            return
        if data=="check_join":
            JOIN_CACHE.pop(str(user_id),None)
            if check_all_joins(user_id):
                user=get_user(user_id)
                if not user.get("got_start_gift"):
                    add_coins(user_id,get_setting("start_gift",START_GIFT))
                    user["got_start_gift"]=True
                    save_db_async()
                    answer_callback(callback_id,f"✅ عضو شدی! 🎁 {get_setting('start_gift',START_GIFT)} سکه!")
                    send_message(user_id,f"✅ **عضو شدی!** 🎉\n\n🎁 {get_setting('start_gift',START_GIFT)} سکه هدیه!",main_keyboard(user_id))
                else:
                    answer_callback(callback_id,"✅ عضو شدی!")
                    send_message(user_id,"✅ **حالا استفاده کن!**",main_keyboard(user_id))
                inviter_id=user.get("invited_by")
                if inviter_id and inviter_id!=user_id and not user.get("invite_reward_paid"):
                    try:
                        inviter=get_user(inviter_id)
                        send_message(int(inviter_id),f"🎉 **کاربر عضو کانال هم شد!**\n\n👤 کاربر: {user.get('username') or user_id}\n🎁 **{get_setting('invite_reward',INVITE_REWARD)} سکه بهت اهدا شد!** 💰\n💰 موجودی: {get_coins(inviter_id):,} سکه")
                        add_coins(inviter_id,get_setting("invite_reward",INVITE_REWARD))
                        inviter["invite_count"]=inviter.get("invite_count",0)+1
                        user["invite_reward_paid"]=True
                        save_db_async()
                    except: pass
            else:
                answer_callback(callback_id,"❌ هنوز عضو نشدی!",show_alert=True)
                must_join(user_id)
            return
        if data=="back_to_main":
            send_message(user_id,"🏠 **منوی اصلی:**",main_keyboard(user_id))
            answer_callback(callback_id)
            return
        if data=="back_to_owner":
            send_message(user_id,"👑 **پنل مالک:**",owner_keyboard())
            answer_callback(callback_id)
            return
        if data=="copy_id":
            answer_callback(callback_id,f"✅ آیدی: {user_id}",show_alert=True)
            return
        pending=db["pending_orders"].get(user_id,{})
        if data.startswith("packet_"):
            pid=data.replace("packet_","")
            if pid not in db.get("coin_packets",{}):
                answer_callback(callback_id,"❌ نیست!",show_alert=True)
                return
            p=db["coin_packets"][pid]
            if str(user_id) in p["used_by"]:
                answer_callback(callback_id,"⚠️ قبلاً باز کردی!",show_alert=True)
                return
            if len(p["used_by"])>=p["capacity"]:
                answer_callback(callback_id,"😢 دیر رسیدی!",show_alert=True)
                return
            p["used_by"].append(str(user_id))
            amount=p.get("coins",0)
            add_coins(user_id,amount)
            save_db_async()
            answer_callback(callback_id,f"🎉 {amount} سکه گرفتی!",show_alert=True)
            return
        if data=="spin_wheel":
            can,remaining=can_spin_wheel(user_id)
            if not can:
                h=remaining//3600
                m=(remaining%3600)//60
                s=remaining%60
                answer_callback(callback_id,f"⏰ صبر! {h}h {m}m {s}s",show_alert=True)
                return
            prize=spin_wheel()
            user=get_user(user_id)
            user["last_wheel"]=str(datetime.now())
            if prize["coins"]==0:
                save_db_async()
                answer_callback(callback_id,"😢 پوچ! 🍀 دفعه بعد!",show_alert=True)
                return
            add_coins(user_id,prize["coins"])
            save_db_async()
            answer_callback(callback_id,f"🎉 {prize['emoji']} {prize['coins']} سکه!",show_alert=True)
            return
        if data.startswith("bc_gift_"):
            parts=data.split("_")
            coins=int(parts[2])
            gid=f"bc_gift_{coins}_{parts[3]}"
            gifts=db.get("bc_gifts",{})
            if gid not in gifts:
                answer_callback(callback_id,"❌ نیست!",show_alert=True)
                return
            gift=gifts[gid]
            if str(user_id) in gift["used"]:
                answer_callback(callback_id,"⚠️ قبلاً گرفتی!",show_alert=True)
                return
            gift["used"].append(str(user_id))
            add_coins(user_id,coins)
            save_db_async()
            answer_callback(callback_id,f"🎉 {coins} سکه!",show_alert=True)
            return
        if data.startswith("seen_"):
            oid=data.replace("seen_","")
            if oid not in db["orders"]:
                answer_callback(callback_id,"❌ نیست!")
                return
            order=db["orders"][oid]
            if order["status"]!="active":
                answer_callback(callback_id,"✅ تکمیل شده!")
                return
            if str(user_id) in db["seen_records"].get(oid,[]):
                answer_callback(callback_id,"⚠️ قبلاً دیدم زدی!")
                return
            db["seen_records"][oid].append(str(user_id))
            order["seen_count"]+=1
            reward=get_setting('seen_reward',1)
            if is_vip(user_id): reward=get_setting('vip_sin',2)
            add_coins(user_id,reward)
            ns=order["seen_count"]
            count=order["count"]
            onum=order.get("order_number","?")
            answer_callback(callback_id,f"👁️ +{reward} سکه! 💰 موجودی: {get_coins(user_id):,}")
            if order.get("reply_message_id"):
                kb={"inline_keyboard":[[{"text":"👁️ دیدم","callback_data":f"seen_{oid}"},{"text":"🤖 ربات","url":BOT_LINK}],[{"text":"🚨 گزارش","callback_data":f"report_{oid}"}]]}
                try: edit_message_text(CHANNEL_ID,order["reply_message_id"],f"📋 **سفارش سین**\n\n👤 درخواستی: {count}\n👁️ خورده: {ns}\n#{onum}",kb)
                except: pass
            if ns>=count:
                order["status"]="completed"
                db["stats"]["completed_orders"]+=1
                try:
                    delete_message(CHANNEL_ID,order["message_id"])
                    db["stats"]["deleted_messages"]+=1
                except: pass
                try:
                    if order.get("reply_message_id"): delete_message(CHANNEL_ID,order["reply_message_id"])
                except: pass
                try:
                    send_message(int(order["user_id"]),f"🎉 **تبریک داداش!**\n\n🔢 **{count}** سین درخواستی تو کامل خورد!\n📩 پیام از کانال حذف شد.\n\n💡 حالا می‌تونی:\n• 🪙 بری کسب سکه کنی\n• 👁️ سفارش جدید ثبت کنی\n• 🚀 اگه سکه داری، همین الان ثبت کن!",main_keyboard(order["user_id"]))
                except: pass
            save_db_async()
            return
        if data.startswith("report_"):
            oid=data.replace("report_","")
            if oid not in db["orders"]:
                answer_callback(callback_id,"❌ نیست!",show_alert=True)
                return
            order=db["orders"][oid]
            rn=callback["from"].get("username","نامشخص")
            answer_callback(callback_id,"🚨 ثبت شد!",show_alert=True)
            try:
                send_message(int(OWNER_ID),f"🚨 **گزارش سین**\n\n👤 گزارش‌دهنده: @{rn} (آیدی: {user_id})\n👤 سفارش‌دهنده: `{order['user_id']}`\n📝 شماره سفارش: #{order.get('order_number','?')}\n🔗 پیام: `{order['message_id']}`")
            except: pass
            return
        if data.startswith("info_"):
            mid=data.replace("info_","")
            o=db["member_orders"].get(mid,{})
            reward=o.get("reward",3)
            otype=o.get("order_type","normal")
            if otype=="guaranteed": answer_callback(callback_id,f"🪙 {reward} سکه! باید {get_setting('guaranteed_hours',48)} ساعت بمونی!",show_alert=True)
            else: answer_callback(callback_id,f"🪙 {reward} سکه!",show_alert=True)
            return
        if data.startswith("mjoin_"):
            mid=data.replace("mjoin_","")
            if mid not in db["member_orders"]:
                answer_callback(callback_id,"❌ نیست!",show_alert=True)
                return
            order=db["member_orders"][mid]
            if order["status"]!="active":
                answer_callback(callback_id,"✅ تکمیل شده!",show_alert=True)
                return
            if str(user_id) in db["member_records"].get(mid,[]):
                answer_callback(callback_id,"⚠️ قبلاً عضو شدی!",show_alert=True)
                return
            if order.get("user_id")==str(user_id):
                answer_callback(callback_id,"❌ توی سفارش خودت نشو!",show_alert=True)
                return
            if order.get("order_type")=="guaranteed":
                tcid=str(order["chat_id"])
                user=get_user(user_id)
                times=user.get("last_guaranteed_times",{})
                last=times.get(tcid)
                if last:
                    try:
                        lt=datetime.fromisoformat(last)
                        cooldown=get_setting("guaranteed_cooldown",300)
                        diff=(datetime.now()-lt).total_seconds()
                        if diff<cooldown:
                            rem=int(cooldown-diff)
                            m=rem//60
                            s=rem%60
                            answer_callback(callback_id,f"⏰ صبر! {m}m {s}s",show_alert=True)
                            return
                    except: pass
            tcid=order["chat_id"]
            ms=get_chat_member(tcid,user_id)
            if ms.get("ok") and ms["result"]["status"] in ["member","administrator","creator"]:
                db["member_records"][mid].append(str(user_id))
                order["seen_count"]+=1
                reward=order.get("reward",3)
                if is_vip(user_id): reward=get_setting('vip_member_guaranteed',14)
                add_coins(user_id,reward)
                user=get_user(user_id)
                if order.get("order_type")=="guaranteed":
                    if "last_guaranteed_times" not in user: user["last_guaranteed_times"]={}
                    user["last_guaranteed_times"][str(tcid)]=str(datetime.now())
                    hours=get_setting("guaranteed_hours",48)
                    deadline=datetime.now()+timedelta(hours=hours)
                    user.setdefault("guaranteed_members",{})[mid]={"joined_at":str(datetime.now()),"deadline":str(deadline)}
                ns=order["seen_count"]
                count=order["count"]
                mnum=order.get("order_number","?")
                answer_callback(callback_id,f"🎉 **عضوی شدی!** +{reward} سکه 💰 موجودی: {get_coins(user_id):,}",show_alert=True)
                if order.get("message_id"):
                    tname="معمولی" if order.get("order_type")=="normal" else "تضمینی"
                    kb={"inline_keyboard":[[{"text":f"🪙 {reward} سکه!","callback_data":f"info_{mid}"}],[{"text":"🔗 عضویت","url":order["link"]},{"text":"✅ عضو شدم","callback_data":f"mjoin_{mid}"}],[{"text":"🚨 گزارش","callback_data":f"mreport_{mid}"}]]}
                    try: edit_message_text(CHANNEL_ID,order["message_id"],f"📋 **سفارش عضو - {tname}**\n\n🔗 {order['link']}\n👥 درخواستی: {count}\n✅ عضو شده: {ns}\n#{mnum}",kb)
                    except: pass
                if ns>=count:
                    order["status"]="completed"
                    db["stats"]["completed_members"]=db["stats"].get("completed_members",0)+1
                    try: delete_message(CHANNEL_ID,order["message_id"])
                    except: pass
                    try:
                        send_message(int(order["user_id"]),f"🎉 **تبریک!**\n\n👥 **{count}** عضو کامل شد!\n📩 پیام از کانال حذف شد.",main_keyboard(order["user_id"]))
                    except: pass
            else:
                answer_callback(callback_id,"❌ هنوز عضو نشدی!",show_alert=True)
            save_db_async()
            return
        if data.startswith("mreport_"):
            mid=data.replace("mreport_","")
            if mid not in db["member_orders"]:
                answer_callback(callback_id,"❌ نیست!",show_alert=True)
                return
            order=db["member_orders"][mid]
            rn=callback["from"].get("username","نامشخص")
            answer_callback(callback_id,"🚨 ثبت شد!",show_alert=True)
            try:
                send_message(int(OWNER_ID),f"🚨 **گزارش عضو**\n\n👤 گزارش‌دهنده: @{rn} (آیدی: {user_id})\n👤 سفارش‌دهنده: `{order['user_id']}`\n📝 شماره سفارش: #{order.get('order_number','?')}\n🔗 کانال: {order['link']}")
            except: pass
            return
        if data.startswith("poll_vote_"):
            parts=data.replace("poll_vote_","").split("_")
            if len(parts)<2:
                answer_callback(callback_id,"❌ خطا!",show_alert=True)
                return
            poll_id=parts[0]
            try: opt_index=int(parts[1])
            except:
                answer_callback(callback_id,"❌ خطا!",show_alert=True)
                return
            if poll_id not in db.get("polls",{}):
                answer_callback(callback_id,"❌ نیست!",show_alert=True)
                return
            poll=db["polls"][poll_id]
            options=poll.get("options",[])
            if opt_index>=len(options):
                answer_callback(callback_id,"❌ گزینه نیست!",show_alert=True)
                return
            selected_option=options[opt_index]
            votes=poll.get("votes",{})
            already_voted=False
            for opt,voters in votes.items():
                if str(user_id) in voters:
                    if opt==selected_option:
                        votes[opt].remove(str(user_id))
                        already_voted=True
                        answer_callback(callback_id,"🗑️ رای برداشته شد!",show_alert=True)
                        break
                    else:
                        votes[opt].remove(str(user_id))
                        votes[selected_option].append(str(user_id))
                        already_voted=True
                        answer_callback(callback_id,f"✅ رای تغییر یافت: {selected_option}",show_alert=True)
                        break
            if not already_voted:
                if selected_option not in votes: votes[selected_option]=[]
                votes[selected_option].append(str(user_id))
                answer_callback(callback_id,f"✅ رای ثبت شد: {selected_option}",show_alert=True)
            total_votes=sum(len(v) for v in votes.values())
            results=[]
            for opt in options:
                count=len(votes.get(opt,[]))
                percent=(count/total_votes*100) if total_votes>0 else 0
                results.append({"opt":opt,"count":count,"percent":percent})
            results.sort(key=lambda x: x["count"],reverse=True)
            medals=["🥇","🥈","🥉"]
            new_text=f"📊 **نظرسنجی**\n\n❓ {poll['question']}\n\n━━━━━━━━━━━━━━━━\n"
            for i,r in enumerate(results):
                medal=medals[i] if i<3 and r["count"]>0 else "❌"
                new_text+=f"{medal} {r['opt']} — {r['percent']:.0f}٪ ({r['count']} رای)\n"
            new_text+=f"━━━━━━━━━━━━━━━━\n\n👥 کل: {total_votes}\n\n🔘 **رای بده:**"
            kb_rows=[]
            for i,opt in enumerate(options): kb_rows.append([{"text":opt,"callback_data":f"poll_vote_{poll_id}_{i}"}])
            kb={"inline_keyboard":kb_rows}
            if poll.get("message_id"):
                try: edit_message_text(CHANNEL_ID,poll["message_id"],new_text,kb)
                except: pass
            save_db_async()
            return
        if data.startswith("ticket_reject_"):
            tid=data.replace("ticket_reject_","")
            if tid in db.get("support_tickets",{}):
                db["support_tickets"][tid]["status"]="rejected"
                save_db_async()
            answer_callback(callback_id,"❌ رد شد!",show_alert=True)
            return
        if data.startswith("ticket_reply_"):
            tid=data.replace("ticket_reply_","")
            if tid not in db.get("support_tickets",{}):
                answer_callback(callback_id,"❌ نیست!",show_alert=True)
                return
            db["pending_support_reply"][user_id]={"step":"waiting_reply","ticket_id":tid}
            save_db_async()
            answer_callback(callback_id,"📝 جوابت رو بفرست",show_alert=True)
            send_message(user_id,"📝 **پاسخ را وارد کنید:**",cancel_keyboard())
            return
        if data.startswith("ticket_next_"):
            open_tickets=[(k,v) for k,v in db.get("support_tickets",{}).items() if v.get("status")=="open"]
            if not open_tickets:
                answer_callback(callback_id,"✅ تیکت باز نیست!",show_alert=True)
                return
            k,v=open_tickets[0]
            kb={"inline_keyboard":[[{"text":"❌ رد","callback_data":f"ticket_reject_{k}"}],[{"text":"📝 جواب","callback_data":f"ticket_reply_{k}"}],[{"text":"⏳ بعدی","callback_data":f"ticket_next_{k}"}]]}
            answer_callback(callback_id)
            send_message(user_id,f"💬 **پشتیبانی** #{k}\n\n👤 {v.get('name','?')}\n🆔 {v['user_id']}\n\n📝 {v['text']}",kb)
            return
        answer_callback(callback_id)
    except Exception as e:
        print(f"⚠️ خطا callback: {e}")

last_update_id=0

def main():
    global last_update_id,INVITE_REWARD
    INVITE_REWARD=db.get("invite_reward",INVITE_REWARD)
    print("⚡ هایپرسین بله - نسخه فوق سریع!")
    print(f"🤖 @{BOT_USERNAME}")
    print(f"💓 Cache | ThreadPool(2000)")
    print("-"*40)
    while True:
        try:
            updates=api_call("getUpdates",{"offset":last_update_id+1,"limit":100,"timeout":3})
            if updates.get("ok") and updates.get("result"):
                for update in updates["result"]:
                    last_update_id=update["update_id"]
                    msg=update.get("message",{})
                    if "message" in update: executor.submit(handle_message,msg)
                    elif "callback_query" in update: executor.submit(handle_callback,update["callback_query"])
            time.sleep(0.01)
        except KeyboardInterrupt: break
        except Exception as e:
            print(f"⚠️ خطا: {e}")
            time.sleep(0.3)

def keep_alive():
    while True:
        try:
            time.sleep(240)
            requests.get(f"{RENDER_URL}/ping",timeout=15)
            print(f"💓 پینگ | {datetime.now().strftime('%H:%M:%S')}")
        except: time.sleep(60)

app=Flask(__name__)

@app.route('/')
def home(): return "🤖 Hypersin Bale Bot!"

@app.route('/ping')
def ping(): return "pong ✅"

@app.route('/health')
def health():
    return jsonify({"status":"online","users":len(db.get("users",{})),"cache":len(CACHE)})

if __name__=="__main__":
    threading.Thread(target=save_worker,daemon=True).start()
    threading.Thread(target=cache_cleanup,daemon=True).start()
    threading.Thread(target=keep_alive,daemon=True).start()
    threading.Thread(target=check_guaranteed_members,daemon=True).start()
    threading.Thread(target=check_admin_orders,daemon=True).start()
    threading.Thread(target=check_vip_expiry,daemon=True).start()
    threading.Thread(target=check_scheduled_packets,daemon=True).start()
    threading.Thread(target=check_scheduled_posts,daemon=True).start()
    threading.Thread(target=main,daemon=True).start()
    app.run(host="0.0.0.0",port=10000)