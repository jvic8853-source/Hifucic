# -*- coding: utf-8 -*-
from __future__ import annotations
import copy, json, logging, os, re, signal, tempfile, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from flask import Flask, jsonify

try:
    from cryptography.fernet import Fernet, InvalidToken
    CRYPTO = True
except ImportError:
    CRYPTO = False
    import base64
    class InvalidToken(Exception): pass
    class Fernet:
        def __init__(self, k): self.k = k.encode() if isinstance(k, str) else k
        def encrypt(self, d): return base64.urlsafe_b64encode(d.encode() if isinstance(d, str) else d)
        def decrypt(self, d):
            try: return base64.urlsafe_b64decode(d.encode() if isinstance(d, str) else d)
            except Exception: raise InvalidToken()
    @staticmethod
    def _gk(): return base64.urlsafe_b64encode(os.urandom(32)).decode()
    Fernet.generate_key = _gk

BASE = Path(__file__).resolve().parent
DB = Path(os.getenv("BOTBUILDER_DB", str(BASE / "botbuilder_db.json")))
BDIR = Path(os.getenv("BOTS_DATA_DIR", str(BASE / "bots_data")))
API = os.getenv("BALE_API_ROOT", "https://tapi.bale.ai/bot").rstrip("/")
TOKEN = os.getenv("BALE_MASTER_TOKEN", "1441473363:OcGeOdpVABK2hliK95JSL-TVJq5ZpAAxRiM").strip()
OWNER = int(os.getenv("OWNER_ID", "1530477937"))
GAP = os.getenv("GAPGPT_BASE_URL", "https://api.gapgpt.ir/v1").rstrip("/")
GKEY = os.getenv("GAPGPT_API_KEY", "sk-l0niilYL0gg8LB4ryhulsV6aEsq6cgetqzGqvWii0xnAOyNp").strip()
GMODEL = os.getenv("GAPGPT_MODEL", "gpt-4o").strip()
PAY = os.getenv("BALE_PROVIDER_TOKEN", "WALLET-VOKz82DenabVZaa1").strip()
EKEY = os.getenv("TOKEN_ENCRYPTION_KEY", "").strip()
BCH = int(os.getenv("BACKUP_CHANNEL_ID", "0"))
PORT = int(os.getenv("PORT", "10000"))
MAXP = max(1, int(os.getenv("MAX_BOT_POLLERS", "5")))
MAXB = min(MAXP, max(1, int(os.getenv("MAX_BOTS", "5"))))
TMO = (15, 60); PTMO = 50
PROXY_URL = os.getenv("PROXY_URL", "").strip()

CH = [("@iofrGimk", "https://ble.ir/iofrGimk"), ("@uvuvuf", "https://ble.ir/uvuvuf"), ("@ibifphi", "https://ble.ir/ibifphi")]
logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s [%(threadName)s] %(message)s")
log = logging.getLogger("hypersin")
if not TOKEN: raise RuntimeError("TOKEN required")
if not EKEY:
    EKEY = Fernet.generate_key().decode("ascii") if CRYPTO else Fernet.generate_key()
    log.warning("EKEY auto-generated")
FERN = Fernet(EKEY.encode("ascii") if isinstance(EKEY, str) else EKEY)
BDIR.mkdir(parents=True, exist_ok=True); DB.parent.mkdir(parents=True, exist_ok=True)

PROXIES = {"http": PROXY_URL, "https": PROXY_URL} if PROXY_URL else None
if PROXIES: log.info(f"Using proxy: {PROXY_URL}")

WELCOME = """✨ <b>به ربات‌ساز هایپرسین خوش آمدی</b> ✨
━━━━━━━━━━━━━━━━━━

🤖 <b>اینجا می‌تونی هر رباتی که دوست داری بسازی!</b>
فقط کافیه ایده‌ات رو بگی، بقیه‌اش با ما! 🚀

💡 <b>شعار ما:</b>
<i>ایده بده، ساختنش با ما</i>

━━━━━━━━━━━━━━━━━━
📌 <b>از منوی زیر شروع کن:</b>"""

HELP = """📖 <b>راهنمای کامل ربات‌ساز هایپرسین</b>
━━━━━━━━━━━━━━━━━━

🤖 <b>ساخت ربات جدید:</b>
۱️⃣ روی «🤖 ساخت ربات» بزن (هزینه: ۵۰ سکه)
۲️⃣ ۵۰ سکه از حسابت کم می‌شه
۳️⃣ برو به BotFather توی بله:
   @botfather
۴️⃣ دکمه «ساخت ربات» رو بزن
۵️⃣ اسم و یوزرنیم رباتت رو انتخاب کن
۶️⃣ توکن رباتت رو کپی کن و همین‌جا بفرست
۷️⃣ توکن معتبر می‌شه و ایده‌ات رو با توضیح کامل بگو
۸️⃣ هوش مصنوعی رباتت رو دقیقاً بر اساس ایده‌ات می‌سازه

━━━━━━━━━━━━━━━━━━
⏰ <b>مدت اعتبار ربات:</b> یک ماه (۳۰ روز)
🔄 <b>تمدید:</b> با ۵۰ سکه (از دعوت دوستان)

━━━━━━━━━━━━━━━━━━
💰 <b>چطور سکه به دست بیارم؟</b>
• فقط از طریق <b>دعوت دوستان</b>!
• با دعوت هر دوستت، ۲ سکه هدیه بگیر
• هر نفر فقط یک بار می‌تونه دعوت بشه
• دوستت باید عضو هر سه کانال اجباری بشه

━━━━━━━━━━━━━━━━━━
⚠️ <b>نکات مهم و حیاتی:</b>

🔸 <b>هر کاربر فقط یک ربات می‌تونه بسازه</b>
   اگه رباتت رو حذف کنی، برای ساخت ربات جدید باید <b>دوباره ۵۰ سکه</b> بدی!

🔸 <b>اگه رباتت رو حذف کنی:</b>
   • رباتت از سرور حذف می‌شه
   • همه‌ی تنظیمات و کاربران ربات از بین می‌ره
   • برای ساخت ربات جدید، <b>۵۰ سکه</b> لازمه
   • باید از اول از منو «ساخت ربات» رو بزنی

🔸 <b>اگه دوستت از کانال خارج بشه:</b>
   • سکه‌ای که گرفتی پس گرفته می‌شه
   • حتی اگه سکه‌ات صفر باشه، حساب تو <b>منفی</b> می‌شه

🔸 <b>توکن ربات مثل رمز عبوره:</b>
   • به هیچ‌کس نده
   • حتی به پشتیبانی

━━━━━━━━━━━━━━━━━━
📌 <b>خلاصه:</b>
• ساخت ربات: ۵۰ سکه
• تمدید ربات: ۵۰ سکه
• حذف ربات: ۵۰ سکه دوباره برای ساخت
• کسب سکه: فقط با دعوت دوستان

━━━━━━━━━━━━━━━━━━
💡 <i>ایده بده، ساختنش با ما</i>"""

PAY_OK = """✅ <b>پرداخت موفق!</b>

🪙 {coins} سکه اضافه شد.
💰 موجودی جدید: {new_coins} سکه

🙏 ممنون از استفاده از خدمات هایپرسین."""

CREATE_INS = """برای ساخت ربات:
۱) برو به BotFather توی بله:
   @botfather
۲) «ساخت ربات» رو بزن
۳) نام و username انتخاب کن
۴) توکن رو کپی کن و اینجا بفرست

⚠️ توکن مثل رمزه، به کسی نده."""

def utc(): return datetime.now(timezone.utc)
def iso(d=None): return (d or utc()).isoformat()
def pdt(v):
    if not v: return utc()
    try:
        d = datetime.fromisoformat(v)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception: return utc()

class Store:
    def __init__(self, p, df):
        self.p = p; self.df = df; self.lock = threading.RLock()
        self.p.parent.mkdir(parents=True, exist_ok=True)
        if not self.p.exists(): self.write(self.df())
    def read(self):
        with self.lock:
            try:
                with self.p.open("r", encoding="utf-8") as f:
                    o = json.load(f)
                if not isinstance(o, dict): raise ValueError("not dict")
                return o
            except FileNotFoundError: return self.df()
            except Exception: log.exception("read failed"); raise
    def write(self, o):
        with self.lock:
            fd, tmp = tempfile.mkstemp(prefix=self.p.name + ".", suffix=".tmp", dir=str(self.p.parent))
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
                    f.flush(); os.fsync(f.fileno())
                try: os.chmod(tmp, 0o600)
                except OSError: pass
                os.replace(tmp, self.p)
                try: os.chmod(self.p, 0o600)
                except OSError: pass
            finally:
                try:
                    if os.path.exists(tmp): os.unlink(tmp)
                except OSError: pass
    def update(self, cb):
        with self.lock:
            d = self.read(); r = cb(d); self.write(d); return r

def mdb_default():
    return {"version": 1, "settings": {"create_cost": 50, "referral_reward": 2, "channels": CH},
        "users": {}, "states": {}, "referrals": {}, "invitee_used": {},
        "payments": {}, "gift_codes": {}, "bots": {}, "support_tickets": {},
        "meta": {"master_offset": None, "master_username": None, "started_at": iso()}, "ledger": []}

MDB = Store(DB, mdb_default)

def bpath(bid): return BDIR / (re.sub(r"[^0-9A-Za-z_-]", "_", str(bid)) + ".json")
def cdb_default(): return {"version": 1, "users": {}, "last_update": None, "bootstrapped": False, "renewal_visitors": []}
_CS = {}; _CSL = threading.RLock()
def cstore(bid):
    with _CSL:
        if bid not in _CS: _CS[bid] = Store(bpath(bid), cdb_default)
        return _CS[bid]

def enc(v): return FERN.encrypt(v.encode()).decode("ascii")
def dec(v):
    try: return FERN.decrypt(v.encode("ascii")).decode()
    except Exception as ex: raise RuntimeError("decrypt failed") from ex

class APIErr(RuntimeError): pass
class Client:
    def __init__(self, t): self.t = t; self.b = f"{API}{t}"
    def call(self, m, p=None, g=False):
        u = f"{self.b}/{m}"
        for attempt in range(3):
            try:
                r = requests.get(u, params=p or {}, timeout=TMO, proxies=PROXIES) if g else requests.post(u, json=p or {}, timeout=TMO, proxies=PROXIES)
                r.raise_for_status(); d = r.json()
                if not isinstance(d, dict) or not d.get("ok"):
                    raise APIErr(f"{m}: {d.get('description','?') if isinstance(d,dict) else 'bad'}")
                return d
            except requests.RequestException as ex:
                if attempt < 2: time.sleep(2 ** attempt); continue
                raise APIErr(f"{m}: net") from ex
            except ValueError as ex: raise APIErr(f"{m}: non-json") from ex
    def me(self): return self.call("getMe").get("result", {})
    def updates(self, off=None, t=PTMO, lim=100):
        p = {"timeout": t, "limit": lim}
        if off is not None: p["offset"] = off
        return self.call("getUpdates", p, g=True).get("result", [])
    def send(self, cid, txt, kb=None, rt=None):
        txt = str(txt or "")
        parts = [txt[i:i+3900] for i in range(0, len(txt), 3900)] or [" "]
        for i, ch in enumerate(parts):
            p = {"chat_id": int(cid), "text": ch, "parse_mode": "HTML"}
            if kb and i == len(parts)-1: p["reply_markup"] = kb
            if rt and i == 0: p["reply_to_message_id"] = int(rt)
            try: self.call("sendMessage", p)
            except Exception: log.exception("send failed"); return False
        return True
    def invoice(self, cid, title, desc, payload, pv, rial):
        return self.call("sendInvoice", {"chat_id": int(cid), "title": title[:32],
            "description": desc[:255], "payload": payload, "provider_token": pv,
            "currency": "IRR", "prices": [{"label": title[:32], "amount": int(rial)}]}).get("result")

MC = Client(TOKEN)
def sendm(cid, txt, kb=None, rt=None): return MC.send(cid, txt, kb, rt)
def ans_cb(cid, txt=None, alert=False):
    try:
        p = {"callback_query_id": cid}
        if txt: p["text"] = txt[:200]
        if alert: p["show_alert"] = True
        return MC.call("answerCallbackQuery", p)
    except Exception as ex: log.warning(f"ans_cb: {ex}"); return None

def rkb(rows, ot=False):
    return {"keyboard": [[{"text": str(i)} for i in r] for r in rows if r], "resize_keyboard": True, "one_time_keyboard": ot}

def mk(is_o=False):
    r = [["🤖 ساخت ربات", "📋 ربات‌های من"], ["👥 دعوت دوستان"],
         ["💰 موجودی", "🎁 کد هدیه"], ["❓ راهنمایی", "💬 پشتیبانی"]]
    if is_o: r.append(["👑 پنل مالک"])
    return rkb(r)

OKB = rkb([["📢 پیام همگانی (ربات خودم)", "📢 پیام همگانی (ربات‌های مردم)"],
    ["📊 آمار", "⚙️ تنظیم سکه"], ["🚫 مسدود کردن کاربر", "✅ رفع مسدودیت کاربر"],
    ["🚫 مسدود کردن ربات", "✅ رفع مسدودیت ربات"], ["🎁 ساخت کد هدیه", "🤖 حرف زدن با ربات مادر"],
    ["📋 لیست ربات‌ها", "👥 لیست کاربران"], ["🔙 بازگشت"]])

def send_owner(txt, kb=None): sendm(OWNER, txt, kb or OKB)
def join_kb():
    rows = [[{"text": f"📢 عضویت در کانال {i+1}", "url": u}] for i, (_, u) in enumerate(CH)]
    rows.append([{"text": "✅ عضو شدم", "callback_data": "check_join"}])
    return {"inline_keyboard": rows}

DRE = re.compile(r"(پورنو|سکس|جنسی|خشونت|قتل|اسلحه|قمار|هک|کلاهبردار|مواد مخدر)", re.I)
SRE = re.compile(r"(توکن|رمز|کلید.?خصوصی|api.?key|پنل.?مالک|آمار.?کاربران|دیتابیس)", re.I)

def gapgpt(msgs, temp=0.2, mt=1800):
    if not GKEY: raise RuntimeError("GKEY missing")
    r = requests.post(f"{GAP}/chat/completions", headers={"Authorization": f"Bearer {GKEY}", "Content-Type": "application/json"},
        json={"model": GMODEL, "messages": msgs, "temperature": temp, "max_tokens": mt}, timeout=(15, 70), proxies=PROXIES)
    r.raise_for_status(); return r.json()["choices"][0]["message"]["content"]

def jparse(t):
    t = t.strip()
    if t.startswith("```"): t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I)
    try: return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", t, re.S)
        if not m: raise ValueError("no json")
        return json.loads(m.group(0))

def build_cfg(idea):
    if DRE.search(idea): return {"error": True, "reason": "این نوع ربات قابل ساخت نیست."}
    sys = (
        "You are a config generator for a no-code bot builder. Return ONLY valid JSON with keys: name, description, buttons, welcome, auto_replies. "
        "ALWAYS add professional details (welcome, auto_replies). If idea is short, expand with standard details but DO NOT add buttons not requested. "
        "If idea is detailed, respect it exactly. No admin panel unless requested. "
        "Refuse illegal content with {\"error\":true,\"reason\":\"...\"}. "
        "CRITICAL: You MUST detect and REFUSE any idea that requires an external API (even free APIs). "
        "Examples of API-dependent bots that MUST be refused: image generators, video generators, voice/audio generators, "
        "text-to-speech, speech-to-text, chatgpt/gpt chatbots, live translators, face recognition, image analysis, "
        "weather bots, news bots, crypto/stock bots, payment gateway bots, QR/barcode bots, map/location bots, "
        "music bots, OCR bots, video call bots, voice chat bots, and ANY bot whose main functionality depends on calling an external service. "
        "For these, return ONLY {\"error\":true,\"reason\":\"این ایده نیاز به API دارد (حتی رایگان) و در حال حاضر پشتیبانی نمی‌شود. لطفاً ایده‌ی دیگری بده.\"}. "
        "Also refuse any bot that tries to clone or imitate this bot builder or any AI assistant itself. "
        "Also refuse any bot whose main purpose is to provide AI chat or general-purpose assistant functionality. "
        "buttons = Persian strings; every button must have matching auto_replies key."
    )
    raw = gapgpt([{"role": "system", "content": sys}, {"role": "user", "content": idea[:5000]}])
    cfg = jparse(raw)
    if cfg.get("error"): return {"error": True, "reason": str(cfg.get("reason","نامعتبر"))[:500]}
    req = {"name","description","buttons","welcome","auto_replies"}
    if set(cfg) != req or not isinstance(cfg["buttons"], list) or not isinstance(cfg["auto_replies"], dict):
        raise ValueError("schema invalid")
    cfg["name"] = str(cfg["name"])[:80]; cfg["description"] = str(cfg["description"])[:1000]
    cfg["welcome"] = str(cfg["welcome"])[:3000]
    cfg["buttons"] = [str(x)[:50] for x in cfg["buttons"][:12] if str(x).strip()]
    cfg["auto_replies"] = {str(k)[:80]: str(v)[:1500] for k, v in list(cfg["auto_replies"].items())[:50]}
    return cfg

def ai_support(q, cfg=None):
    if SRE.search(q): return None
    ctx = "ربات‌ساز هایپرسین: هزینه ساخت طبق پنل، اعتبار یک ماهه."
    if cfg: ctx += f"\nربات: {cfg.get('name','')}\n{cfg.get('description','')}\n{cfg.get('welcome','')}"
    sys = "به‌عنوان پشتیبان فقط بر اساس اطلاعات عمومی پاسخ بده. هرگز درباره توکن، پنل، آمار یا کاربران دیگر اطلاعات نده. فارسی کوتاه."
    return gapgpt([{"role": "system", "content": sys + "\n\n" + ctx}, {"role": "user", "content": q[:2500]}], mt=500)

def ai_master(msg, is_o=False):
    d = MDB.read(); us = d.get("users",{}); bs = d.get("bots",{})
    coins = sum(int(u.get("coins",0)) for u in us.values())
    rev = sum(int(p.get("amount_toman",0)) for p in d.get("payments",{}).values() if p.get("status")=="paid")
    act = sum(1 for b in bs.values() if b.get("status")=="active" and pdt(b.get("expires_at"))>utc())
    stats = f"کاربران: {len(us)}\nربات‌ها: {len(bs)}\nفعال: {act}\nدرآمد: {rev:,} تومان\nسکه: {coins}"
    sys = f"تو ربات مادر هایپرسین هستی، دستیار هوشمند. آمار:\n{stats}\nمالک: {'بله' if is_o else 'خیر'}. فارسی، کوتاه، حرفه‌ای."
    return gapgpt([{"role":"system","content":sys},{"role":"user","content":msg[:2500]}], mt=800)

def get_u(db, uid, un="", fn=""):
    k = str(uid)
    u = db["users"].setdefault(k, {"coins":0,"blocked":False,"opted_in":True,"username":un or "","first_name":fn or "","created_at":iso(),"created_bot":None})
    if un: u["username"] = un
    if fn: u["first_name"] = fn
    return u

def ledger(db, uid, delta, reason, ref=""):
    db.setdefault("ledger",[]).append({"id":uuid.uuid4().hex[:16],"user_id":int(uid),"delta":int(delta),"reason":reason[:120],"ref":ref[:120],"at":iso()})
    if len(db["ledger"]) > 20000: del db["ledger"][:5000]

def is_owner(uid): return int(uid) == OWNER
def is_priv(msg):
    c = msg.get("chat") or {}; u = msg.get("from") or {}
    return c.get("type") == "private" and str(c.get("id")) == str(u.get("id"))
def master_username(): return str(MDB.read().get("meta",{}).get("master_username") or "")

MS_CACHE = {}; MS_LOCK = threading.RLock()
def ms_status(cl, ch, uid):
    try: return str(cl.call("getChatMember", {"chat_id": ch, "user_id": int(uid)}).get("result",{}).get("status",""))
    except Exception as ex: log.warning(f"getChatMember {ch}: {ex}"); return None

def check_mem(uid, force=False):
    now = time.monotonic()
    with MS_LOCK:
        c = MS_CACHE.get(int(uid))
        if c and not force and now - c[0] < 8: return c[1], c[2]
    ok = []; err = False
    for ch, _ in CH:
        st = ms_status(MC, ch, uid)
        if st is None: err = True; continue
        ok.append(st in {"member","administrator","creator","owner","restricted"})
    r = (len(ok)==len(CH) and all(ok), err)
    with MS_LOCK: MS_CACHE[int(uid)] = (now, r[0], r[1])
    return r

def join_msg(): return "برای استفاده، ابتدا عضو هر سه کانال شو:\n👇 روی دکمه‌های زیر بزن و عضو شو:"

def active_bot(db, uid):
    u = db.get("users",{}).get(str(uid),{}); bid = u.get("created_bot")
    if not bid: return None
    m = db.get("bots",{}).get(str(bid))
    if m and m.get("status")=="active" and pdt(m.get("expires_at"))>utc(): return str(bid), m
    return None

def bot_count(db): return sum(1 for m in db.get("bots",{}).values() if m.get("status")!="deleted")
def get_bm(bid): return MDB.read().get("bots",{}).get(str(bid))
def upd_bm(bid, cb): return MDB.update(lambda d: cb(d["bots"][str(bid)], d) if str(bid) in d.get("bots",{}) else None)

def notify_new_bot(uid, un, bid, bun, cfg):
    d = MDB.read(); u = d.get("users",{}).get(str(uid),{})
    tb = len([b for b in d.get("bots",{}).values() if b.get("status")!="deleted"])
    txt = (f"🤖 <b>ربات جدید ساخته شد!</b>\n━━━━━━━━━━━━━━━━━━\n"
           f"👤 <b>سازنده:</b> {u.get('first_name','نامشخص')}\n"
           f"🔗 @{un or 'ندارد'}\n🆔 <code>{uid}</code>\n━━━━━━━━━━━━━━━━━━\n"
           f"🤖 <b>ربات:</b>\n   • نام: {cfg.get('name','?')}\n   • یوزرنیم: @{bun or '?'}\n"
           f"   • شناسه: <code>{bid}</code>\n   • توضیح: {cfg.get('description','')[:300]}\n"
           f"━━━━━━━━━━━━━━━━━━\n📊 کاربران: {len(d.get('users',{})):,} | ربات‌ها: {tb:,}\n"
           f"🔐 توکن رمزنگاری‌شده در DB.")
    send_owner(txt)

def credit_ref(inv_id):
    def m(db):
        r = db.get("referrals",{}).get(str(inv_id))
        if not r or r.get("status")!="pending": return None
        iid = int(r["inviter_id"]); rw = int(db["settings"].get("referral_reward",2))
        iu = get_u(db, iid); iu["coins"] = int(iu.get("coins",0)) + rw
        r["status"]="credited"; r["credited_amount"]=rw; r["credited_at"]=iso()
        ledger(db, iid, rw, "successful_referral", str(inv_id))
        return iid, rw, int(iu["coins"])
    res = MDB.update(m)
    if res:
        iid, rw, bal = res
        sendm(iid, f"🎉 <b>دعوت موفق!</b>\n━━━━━━━━━━━━━━━━━━\n✅ دوستت عضو کانال‌ها شد!\n\n🎁 {rw} سکه اضافه شد.\n💰 موجودی: {bal} سکه\n━━━━━━━━━━━━━━━━━━\n💡 دوستان بیشتری دعوت کن!", mk(iid==OWNER))

def reg_ref(db, iid, arg):
    m = re.fullmatch(r"ref_(\d+)", arg or "")
    if not m: return
    inviter = int(m.group(1))
    if inviter == iid: return
    if str(iid) in db.get("invitee_used",{}): return
    if str(inviter) not in db.get("users",{}): return
    db["invitee_used"][str(iid)] = inviter
    db["referrals"][str(iid)] = {"inviter_id": inviter, "status":"pending", "created_at": iso(), "credited_amount": 0}

def process_pay(msg, uid):
    p = msg.get("successful_payment") or {}
    pl = str(p.get("invoice_payload",""))
    if not pl: return
    cid = str(p.get("provider_payment_charge_id") or p.get("telegram_payment_charge_id") or pl)
    ta = int(p.get("total_amount",-1)); cur = str(p.get("currency",""))
    def m(db):
        pend = db.get("payments",{}).get(pl)
        if not pend or pend.get("status")!="pending": return None
        if int(pend.get("user_id",-1))!=int(uid): return None
        if cur!="IRR" or ta!=int(pend.get("amount_rial",-2)):
            pend["status"]="rejected"; pend["charge_id"]=cid; return None
        if any(x.get("charge_id")==cid and x.get("status")=="paid" for x in db["payments"].values()): return None
        u = get_u(db, uid); c = int(pend["coins"]); u["coins"] = int(u.get("coins",0))+c
        pend.update({"status":"paid","charge_id":cid,"paid_at":iso()})
        ledger(db, uid, c, "coin_purchase", pl)
        return c, int(u["coins"]), int(pend["amount_toman"])
    res = MDB.update(m)
    if res:
        c, bal, amt = res
        sendm(uid, PAY_OK.format(coins=c, new_coins=bal), mk(uid==OWNER))
        d = MDB.read(); u = d.get("users",{}).get(str(uid),{})
        txt = (f"💰 <b>خرید سکه جدید</b>\n━━━━━━━━━━━━━━━━━━\n"
               f"👤 {u.get('first_name','نامشخص')}\n🔗 @{u.get('username','ندارد')}\n🆔 <code>{uid}</code>\n"
               f"━━━━━━━━━━━━━━━━━━\n🪙 {c:,} سکه\n💵 {amt:,} تومان\n💳 موجودی: {bal:,}\n"
               f"━━━━━━━━━━━━━━━━━━\n✅ پرداخت موفق")
        send_owner(txt)

def send_main(uid, txt="منوی اصلی:"): sendm(uid, txt, mk(uid==OWNER))

def start_create(uid):
    def m(db):
        u = get_u(db, uid)
        if active_bot(db, uid): return "already"
        if bot_count(db) >= MAXB: return "capacity"
        cost = int(db["settings"].get("create_cost", 50))
        if int(u.get("coins",0)) < cost: return ("coins", int(u.get("coins",0)), cost)
        u["coins"] -= cost
        db["states"][str(uid)] = {"step": "await_bot_token", "charged": cost, "created_at": iso()}
        ledger(db, uid, -cost, "bot_creation_reservation")
        return ("ok", int(u["coins"]), cost)
    res = MDB.update(m)
    if res == "already":
        sendm(uid, "⚠️ در حال حاضر یک ربات فعال داری.", mk(uid==OWNER))
    elif res == "capacity":
        sendm(uid, "ظرفیت تکمیل شده.", mk(uid==OWNER))
    elif res[0] == "coins":
        sendm(uid, f"❌ موجودی کافی نیست.\n💰 {res[1]} سکه\n🪙 هزینه: {res[2]} سکه", mk(uid==OWNER))
    else:
        sendm(uid, CREATE_INS, {"inline_keyboard": [
            [{"text": "🤖 رفتن به BotFather", "url": "https://ble.ir/botfather"}],
            [{"text": "❌ انصراف", "callback_data": "cancel_create"}],
        ]})

def refund_create(uid, reason="cancelled"):
    def m(db):
        st = db.get("states",{}).get(str(uid),{})
        if st.get("step") not in {"await_bot_token","await_bot_idea"} or st.get("refunded"): return None
        amt = int(st.get("charged",0))
        u = get_u(db, uid); u["coins"] = int(u.get("coins",0)) + amt
        st["refunded"] = True; db["states"].pop(str(uid), None)
        ledger(db, uid, amt, reason)
        return amt, int(u["coins"])
    res = MDB.update(m)
    if res:
        sendm(uid, f"لغو شد و {res[0]} سکه برگشت.\nموجودی: {res[1]} سکه", mk(uid==OWNER))

def handle_token(uid, tok):
    if len(tok) < 20 or len(tok) > 300 or any(c.isspace() for c in tok):
        sendm(uid, "توکن قالب معتبر ندارد. دوباره بفرست یا «❌ انصراف».")
        return
    try:
        cl = Client(tok); me = cl.me()
        bid = str(me.get("id","")); bun = str(me.get("username",""))
        if not bid or me.get("is_bot") is False: raise ValueError("bad")
    except Exception:
        sendm(uid, "❌ توکن تأیید نشد."); return
    def m(db):
        st = db.get("states",{}).get(str(uid),{})
        if st.get("step") != "await_bot_token": return False
        if bid in db.get("bots",{}) and db["bots"][bid].get("status") not in {"deleted"}: return "dup"
        st.update({"step": "await_bot_idea", "token_enc": enc(tok), "bot_id": bid, "bot_username": bun})
        return True
    res = MDB.update(m)
    if res == "dup": sendm(uid, "این ربات قبلاً اضافه شده."); return
    if not res: return
    sendm(uid, f"✅ <b>توکن با موفقیت تأیید شد!</b>\n━━━━━━━━━━━━━━━━━━\n🤖 <b>مشخصات ربات شما:</b>\n   • یوزرنیم: @{bun or '?'}\n   • وضعیت: ✅ آماده برای ساخت\n   • مرحله: ۱ از ۲\n━━━━━━━━━━━━━━━━━━\n📌 <b>مرحله بعدی: نوشتن ایده</b>\n\n💡 حالا نوبت توئه! ایده‌ی رباتت رو با <b>جزئیات کامل</b> بنویس تا هوش مصنوعی دقیقاً همون چیزی که می‌خوای رو بسازه.\n\n📝 <b>چی بنویسم؟</b>\n   • اسم ربات\n   • کار اصلی ربات (چه کاری انجام بده)\n   • دکمه‌هایی که می‌خوای\n   • پیام خوش‌آمدگویی\n   • هر چیز دیگه‌ای که تو ذهنته\n\n━━━━━━━━━━━━━━━━━━\n⚠️ <b>نکته مهم:</b>\nهرچی تو بگی اضافه می‌کنم، چیز دیگه‌ای اضافه نمی‌کنم.\nپس هرچه توضیحات کامل‌تر باشه، ربات بهتری ساخته می‌شه.\n━━━━━━━━━━━━━━━━━━\n📝 <b>ایده‌ات رو بنویس:</b>")

def handle_idea(uid, idea, mfrom):
    if re.search(r"ربات\s*(مثل\s*خودت|شبیه\s*خودت)", idea, re.I):
        sendm(uid, "😅 نمی‌تونم رباتی مثل خودم بسازم! یه ایده دیگه بده."); return
    if DRE.search(idea):
        sendm(uid, "این ایده قابل ساخت نیست. کاربرد امن بده."); return
    sendm(uid, "⏳ در حال طراحی با AI…")
    try: cfg = build_cfg(idea)
    except Exception:
        log.exception("ai cfg fail"); sendm(uid, "ساخت تنظیمات ناموفق. دوباره بگو."); return
    if cfg.get("error"):
        sendm(uid, f"❌ امکان ساخت نیست.\nدلیل: {cfg.get('reason','?')}"); return
    def m(db):
        st = db.get("states",{}).get(str(uid),{})
        if st.get("step") != "await_bot_idea": return None
        bid = str(st["bot_id"]); u = get_u(db, uid)
        if active_bot(db, uid):
            rf = int(st.get("charged",0)); u["coins"] += rf
            db["states"].pop(str(uid), None); ledger(db, uid, rf, "refund_existing")
            return {"error": "already"}
        te = st["token_enc"]; now = utc()
        meta = {"bot_id": bid, "owner_id": uid, "owner_username": (mfrom.get("username") or ""),
                "username": st.get("bot_username",""), "name": cfg["name"],
                "description": cfg["description"], "config": cfg, "token_enc": te,
                "status": "active", "created_at": iso(now), "expires_at": iso(now+timedelta(days=30)),
                "ai_mode": "translator" if re.search(r"ترجمه|مترجم|translate", idea, re.I) else "none",
                "idea": idea[:2000], "blocked_reason": "", "renewal_alert_sent": False}
        db["bots"][bid] = meta; u["created_bot"] = bid; db["states"].pop(str(uid), None)
        return {"ok": True, "bot_id": bid, "username": meta["username"], "token_enc": te, "meta": meta, "cfg": cfg}
    res = MDB.update(m)
    if not res:
        sendm(uid, "فرآیند منقضی شد. دوباره شروع کن.", mk(uid==OWNER)); return
    if res.get("error"):
        sendm(uid, "ربات دیگری ثبت شده؛ رزرو برگشت.", mk(uid==OWNER)); return
    cstore(res["bot_id"]).write(cdb_default())
    exp = pdt(res["meta"]["expires_at"])
    sendm(uid, f"🎉 <b>تبریک! ربات شما با موفقیت ساخته شد!</b>\n━━━━━━━━━━━━━━━━━━\n🤖 <b>اطلاعات ربات:</b>\n   • یوزرنیم: @{res['username'] or '?'}\n   • نام: {res['cfg'].get('name','?')}\n   • توضیحات: {res['cfg'].get('description','')}\n━━━━━━━━━━━━━━━━━━\n⏰ <b>مدت اعتبار:</b> ۳۰ روز\n📅 <b>تاریخ انقضا:</b> {exp.strftime('%Y-%m-%d')}\n━━━━━━━━━━━━━━━━━━\n💡 ربات شما الان آماده استفاده‌ست!\nمی‌تونی توی بله آیدی رباتت رو جستجو کنی و باهاش چت کنی.\n━━━━━━━━━━━━━━━━━━\n⚠️ <b>یادآوری:</b>\n• هر کاربر فقط یک ربات می‌تونه بسازه\n• بعد از ۳۰ روز، ربات غیرفعال می‌شه\n• برای تمدید، ۵۰ سکه لازمه\n\n🎯 <i>ایده بده، ساختنش با ما!</i>", mk(uid==OWNER))
    notify_new_bot(uid, str(mfrom.get("username","")), res["bot_id"], res["username"], res["cfg"])
    ensure_worker(res["bot_id"])

def show_my_bots(uid):
    db = MDB.read(); entry = active_bot(db, uid)
    if not entry:
        sendm(uid, "هنوز ربات فعالی نداری.", mk(uid==OWNER)); return
    bid, meta = entry; exp = pdt(meta.get("expires_at"))
    st = "فعال" if meta.get("status")=="active" and exp > utc() else "منقضی"
    sendm(uid, f"🤖 <b>ربات‌های من</b>\n━━━━━━━━━━━━━━━━━━\n🤖 @{meta.get('username') or bid}\n📝 {meta.get('description','')}\n📌 وضعیت: {st}\n⏰ انقضا: {exp.strftime('%Y-%m-%d %H:%M UTC')}", rkb([["🗑 حذف ربات"], ["🔙 بازگشت"]]))

def delete_user_bot(uid):
    def m(db):
        u = db.get("users",{}).get(str(uid),{})
        bid = u.get("created_bot")
        if not bid: return None
        meta = db.get("bots",{}).get(str(bid))
        if not meta or meta.get("status")=="deleted": return None
        meta["status"]="deleted"; meta["deleted_at"]=iso(); meta["token_enc"]=""
        u["created_bot"]=None; return bid
    bid = MDB.update(m)
    if bid:
        sendm(uid, f"🗑 <b>ربات حذف شد!</b>\n━━━━━━━━━━━━━━━━━━\n⚠️ برای ساخت ربات جدید، <b>۵۰ سکه</b> لازمه.\n\n━━━━━━━━━━━━━━━━━━\n💡 ایده بده، ساختنش با ما", mk(uid==OWNER))

def redeem_gift(uid, code):
    code = code.strip().upper()
    def m(db):
        g = db.get("gift_codes",{}).get(code)
        if not g or not g.get("active", True): return ("invalid",)
        if uid in g.get("used_by",[]) or str(uid) in g.get("used_by",[]): return ("used",)
        if int(g.get("used",0)) >= int(g.get("capacity",0)): return ("full",)
        g.setdefault("used_by",[]).append(uid); g["used"] = int(g.get("used",0))+1
        u = get_u(db, uid); c = int(g["coins"]); u["coins"] = int(u.get("coins",0))+c
        ledger(db, uid, c, "gift_code", code)
        return ("ok", c, int(u["coins"]))
    res = MDB.update(m)
    if res[0]=="ok": sendm(uid, f"🎁 کد هدیه پذیرفته شد!\n{res[1]} سکه اضافه شد.\nموجودی: {res[2]}", mk(uid==OWNER))
    elif res[0]=="used": sendm(uid, "قبلاً استفاده کرده‌ای.", mk(uid==OWNER))
    elif res[0]=="full": sendm(uid, "ظرفیت کد تمام شده.", mk(uid==OWNER))
    else: sendm(uid, "کد معتبر نیست.", mk(uid==OWNER))

def create_ticket(uid, q):
    tid = uuid.uuid4().hex[:8].upper()
    MDB.update(lambda d: d["support_tickets"].__setitem__(tid, {"ticket_id": tid, "user_id": uid, "question": q[:3000], "status": "open", "created_at": iso()}))
    sendm(uid, "✅ <b>پیام شما با موفقیت ارسال شد!</b>\n\n📩 تیکت شما در صف بررسی قرار گرفت.\n⏳ به زودی توسط پشتیبانی پاسخ داده می‌شود.\n\n🙏 <i>از صبر شما سپاسگزاریم.</i>", mk(uid==OWNER))
    d = MDB.read(); u = d.get("users",{}).get(str(uid),{})
    txt = (f"📩 <b>تیکت پشتیبانی جدید</b>\n━━━━━━━━━━━━━━━━━━\n"
           f"🎫 <b>شماره تیکت:</b> <code>#{tid}</code>\n"
           f"👤 <b>نام کاربر:</b> {u.get('first_name','نامشخص')}\n"
           f"🔗 <b>یوزرنیم:</b> @{u.get('username','ندارد')}\n"
           f"🆔 <b>آیدی عددی:</b> <code>{uid}</code>\n"
           f"━━━━━━━━━━━━━━━━━━\n📝 <b>متن پیام:</b>\n{q[:2500]}\n"
           f"━━━━━━━━━━━━━━━━━━\n💡 <i>برای پاسخ، یکی از دکمه‌های زیر را انتخاب کن:</i>")
    kb = {"inline_keyboard": [[
        {"text": "✍️ جواب دادن (خودم)", "callback_data": f"sup_h_{tid}"},
        {"text": "🤖 جواب دادن (هوش مصنوعی)", "callback_data": f"sup_a_{tid}"},
    ]]}
    send_owner(txt, kb)

def deliver_sup(ticket, reply):
    uid = int(ticket["user_id"])
    sendm(uid, f"💬 <b>پاسخ پشتیبانی هایپرسین</b>\n━━━━━━━━━━━━━━━━━━\n\n📩 <b>سوال شما:</b>\n<i>{ticket['question']}</i>\n\n━━━━━━━━━━━━━━━━━━\n✅ <b>پاسخ پشتیبانی:</b>\n{reply}\n\n━━━━━━━━━━━━━━━━━━\n🙏 <i>با تشکر از اعتماد شما به هایپرسین</i>", mk(uid==OWNER))
    MDB.update(lambda d: d.get("support_tickets",{}).get(ticket["ticket_id"],{}).update({"status":"answered","answered_at":iso(),"reply":reply[:3000]}))

def newest_ticket():
    ts = [t for t in MDB.read().get("support_tickets",{}).values() if t.get("status")=="open"]
    ts.sort(key=lambda t: t.get("created_at",""), reverse=True)
    return ts[0] if ts else None

def set_ost(step, extra=None):
    st = {"step": step, "created_at": iso()}
    if extra: st.update(extra)
    MDB.update(lambda d: d.setdefault("states",{}).__setitem__(str(OWNER), st))

def clr_st(uid): MDB.update(lambda d: d.get("states",{}).pop(str(uid), None))

def owner_stats():
    d = MDB.read(); us = d.get("users",{}); bs = d.get("bots",{})
    pd = sum(1 for p in d.get("payments",{}).values() if p.get("status")=="paid")
    rv = sum(int(p.get("amount_toman",0)) for p in d.get("payments",{}).values() if p.get("status")=="paid")
    co = sum(int(u.get("coins",0)) for u in us.values())
    ac = sum(1 for b in bs.values() if b.get("status")=="active" and pdt(b.get("expires_at"))>utc())
    return f"📊 <b>آمار سامانه</b>\n━━━━━━━━━━━━━━━━━━\n👥 کاربران: {len(us)}\n🤖 ربات‌ها: {len(bs)}\n✅ فعال: {ac}\n💳 پرداخت‌ها: {pd}\n💰 درآمد: {rv:,} تومان\n🪙 سکه: {co}"

def list_bots_txt():
    bs = MDB.read().get("bots",{})
    if not bs: return "📋 لیست ربات‌های ساخته‌شده\n━━━━━━━━━━━━━━━━━━\n\nهیچ رباتی ثبت نشده است."
    lines = ["📋 <b>لیست ربات‌های ساخته‌شده</b>", "━━━━━━━━━━━━━━━━━━", ""]
    ac = 0
    for i, (bid, meta) in enumerate(list(bs.items())[-80:], 1):
        is_act = meta.get("status")=="active" and pdt(meta.get("expires_at"))>utc()
        if is_act: ac += 1
        lines.append(f"🤖 <b>ربات شماره {i}</b>")
        lines.append(f"   • یوزرنیم: @{meta.get('username') or 'ندارد'}")
        lines.append(f"   • شناسه: {bid}")
        lines.append(f"   • مالک: {meta.get('owner_id')}")
        lines.append(f"   • وضعیت: {'✅ فعال' if is_act else '❌ غیرفعال'}")
        lines.append("")
    lines.append("━━━━━━━━━━━━━━━━━━")
    lines.append(f"📊 مجموع: {len(bs)} ربات | ✅ فعال: {ac}")
    return "\n".join(lines)

def list_users_txt():
    us = MDB.read().get("users",{})
    if not us: return "👥 لیست کاربران\n━━━━━━━━━━━━━━━━━━\n\nکاربری ثبت نشده است."
    lines = ["👥 <b>لیست کاربران</b>", "━━━━━━━━━━━━━━━━━━", ""]
    for i, (uid, u) in enumerate(list(us.items())[-100:], 1):
        bl = u.get("blocked", False)
        lines.append(f"👤 <b>کاربر شماره {i}</b>")
        lines.append(f"   • نام: {u.get('first_name','نامشخص')}")
        lines.append(f"   • یوزرنیم: @{u.get('username') or 'ندارد'}")
        lines.append(f"   • آیدی عددی: {uid}")
        lines.append(f"   • سکه: {u.get('coins',0)}")
        lines.append(f"   • وضعیت: {'🚫 مسدود' if bl else '✅ عادی'}")
        lines.append("")
    lines.append("━━━━━━━━━━━━━━━━━━")
    lines.append(f"📊 مجموع: {len(us)} کاربر")
    return "\n".join(lines)

SEND_POOL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="bc")

def bc_master(txt):
    us = MDB.read().get("users",{})
    tgts = [int(uid) for uid, u in us.items() if u.get("opted_in", True) and not u.get("blocked")]
    def t():
        s = 0
        for uid in tgts:
            if sendm(uid, txt, mk(uid==OWNER)): s += 1
            time.sleep(0.1)
        log.info(f"bc_master: {s}/{len(tgts)}")
    SEND_POOL.submit(t)
    send_owner(f"📢 <b>پیام همگانی در صف ارسال قرار گرفت</b>\n━━━━━━━━━━━━━━━━━━\n👥 کاربران هدف: {len(tgts):,}\n📤 وضعیت: در حال ارسال...")

def bc_child(txt):
    bs = MDB.read().get("bots",{})
    tgts = []
    for bid, meta in bs.items():
        if meta.get("status") not in {"active","expired"}: continue
        try:
            tok = dec(meta.get("token_enc",""))
            cd = cstore(bid).read()
            for uid, u in cd.get("users",{}).items():
                if u.get("opted_in", True): tgts.append((tok, int(uid), bid))
        except Exception: log.exception("bc_child prep")
    def t():
        s = 0
        for tok, uid, bid in tgts:
            if Client(tok).send(uid, txt): s += 1
            time.sleep(0.1)
        log.info(f"bc_child: {s}/{len(tgts)}")
    SEND_POOL.submit(t)
    send_owner(f"📢 <b>پیام همگانی در صف ارسال قرار گرفت</b>\n━━━━━━━━━━━━━━━━━━\n👥 کاربران هدف: {len(tgts):,}\n📤 وضعیت: در حال ارسال...")

def owner_action(uid, txt):
    if not is_owner(uid): return False
    if txt == "👑 پنل مالک":
        clr_st(uid); sendm(uid, "👑 <b>پنل مدیریت</b>", OKB); return True
    if txt == "🔙 بازگشت":
        clr_st(uid); sendm(uid, "به منوی اصلی برگشتی.", mk(True)); return True
    if txt == "📊 آمار":
        clr_st(uid); sendm(uid, owner_stats(), OKB); return True
    if txt == "📋 لیست ربات‌ها":
        clr_st(uid); sendm(uid, list_bots_txt(), OKB); return True
    if txt == "👥 لیست کاربران":
        clr_st(uid); sendm(uid, list_users_txt(), OKB); return True
    if txt == "📢 پیام همگانی (ربات خودم)":
        set_ost("bc_master"); sendm(uid, "متن پیام همگانی:", rkb([["🔙 بازگشت"]])); return True
    if txt == "📢 پیام همگانی (ربات‌های مردم)":
        set_ost("bc_child"); sendm(uid, "متن پیام همگانی:", rkb([["🔙 بازگشت"]])); return True
    if txt == "⚙️ تنظیم سکه":
        clr_st(uid)
        d = MDB.read()
        txt2 = (f"⚙️ <b>تنظیمات سکه</b>\n━━━━━━━━━━━━━━━━━━\n\n"
                f"💰 هزینه ساخت ربات: {d['settings'].get('create_cost',50)} سکه\n"
                f"🎁 پاداش دعوت: {d['settings'].get('referral_reward',2)} سکه\n\n"
                f"━━━━━━━━━━━━━━━━━━\n👇 یک گزینه را انتخاب کن:")
        kb = {"inline_keyboard": [
            [{"text": "✏️ تغییر هزینه ساخت", "callback_data": "ost_cost"}, {"text": "✏️ تغییر پاداش دعوت", "callback_data": "ost_rew"}],
            [{"text": "🔙 بازگشت", "callback_data": "back_owner"}],
        ]}
        sendm(uid, txt2, kb); return True
    if txt == "🚫 مسدود کردن کاربر":
        set_ost("block_u"); sendm(uid, "🚫 <b>مسدود کردن کاربر</b>\n━━━━━━━━━━━━━━━━━━\n\n📝 آیدی عددی کاربر را بفرست:\n\n💡 مثال: <code>1530477937</code>", rkb([["🔙 بازگشت"]])); return True
    if txt == "✅ رفع مسدودیت کاربر":
        set_ost("unblock_u"); sendm(uid, "✅ <b>رفع مسدودیت کاربر</b>\n━━━━━━━━━━━━━━━━━━\n\n📝 آیدی عددی کاربر را بفرست:", rkb([["🔙 بازگشت"]])); return True
    if txt == "🚫 مسدود کردن ربات":
        set_ost("block_b_id")
        sendm(uid, "🚫 <b>مسدود کردن ربات</b>\n━━━━━━━━━━━━━━━━━━\n\n📝 لطفاً <b>شناسه ربات</b> را بفرست:\n\n💡 مثال:\n<code>375058363</code>\n\n━━━━━━━━━━━━━━━━━━\n⚠️ در مرحله بعد، دلیل مسدودسازی را می‌پرسیم.", rkb([["🔙 بازگشت"]])); return True
    if txt == "✅ رفع مسدودیت ربات":
        set_ost("unblock_b"); sendm(uid, "✅ <b>رفع مسدودیت ربات</b>\n━━━━━━━━━━━━━━━━━━\n\n📝 شناسه ربات را بفرست:", rkb([["🔙 بازگشت"]])); return True
    if txt == "🎁 ساخت کد هدیه":
        set_ost("gift_cap")
        sendm(uid, "🎁 <b>ساخت کد هدیه</b>\n━━━━━━━━━━━━━━━━━━\n\n📝 مرحله ۱ از ۲: <b>ظرفیت کد</b> را وارد کن\n(تعداد نفراتی که می‌توانند استفاده کنند)\n\n💡 مثال: 10\n\n━━━━━━━━━━━━━━━━━━\n⚠️ برای لغو «🔙 بازگشت» بزن.", rkb([["🔙 بازگشت"]])); return True
    if txt == "🤖 حرف زدن با ربات مادر":
        set_ost("owner_chat")
        sendm(uid, "💬 <b>حالت گفت‌وگو با ربات مادر فعال شد.</b>\n\nهر پیامی بفرستی، ربات مادر جواب می‌ده.\nبرای خروج «🔙 بازگشت» را بزن.", rkb([["🔙 بازگشت"]])); return True
    if txt == "✍️ جواب دادن (خودم)":
        t = newest_ticket()
        if not t: sendm(uid, "تیکت بازی نیست.", OKB); return True
        set_ost("sup_manual", {"ticket_id": t["ticket_id"]})
        sendm(uid, f"✍️ <b>پاسخ تیکت #{t['ticket_id']}</b>\n━━━━━━━━━━━━━━━━━━\n\n📝 جوابت را بنویس:", rkb([["🔙 بازگشت"]])); return True
    if txt == "🤖 جواب دادن (هوش مصنوعی)":
        t = newest_ticket()
        if not t: sendm(uid, "تیکت بازی نیست.", OKB); return True
        try: ans = ai_support(t["question"])
        except Exception: log.exception("ai sup"); ans = None
        if ans is None:
            sendm(int(t["user_id"]), "برای این پرسش، پشتیبانی انسانی پاسخ می‌دهد.", mk())
            sendm(uid, f"⚠️ پاسخ خودکار برای #{t['ticket_id']} ارسال نشد.", OKB)
        else:
            deliver_sup(t, ans); sendm(uid, f"پاسخ AI برای #{t['ticket_id']} ارسال شد.", OKB)
        return True
    return False

def owner_cb(uid, data, cid):
    if data == "back_owner":
        clr_st(uid); ans_cb(cid); sendm(uid, "👑 <b>پنل مدیریت</b>", OKB); return
    if data == "back_main":
        ans_cb(cid); send_main(uid); return
    if data == "check_join":
        joined, err = check_mem(uid, force=True)
        if joined:
            ans_cb(cid, "✅ عضویت تأیید شد!"); credit_ref(uid)
            send_main(uid, "✅ <b>عضویتت تأیید شد!</b>\n━━━━━━━━━━━━━━━━━━\n\n🎉 حالا می‌تونی از ربات‌ساز هایپرسین استفاده کنی!\n\n" + WELCOME)
        else: ans_cb(cid, "هنوز عضو نشدی!", True)
        return
    if data == "cancel_create":
        ans_cb(cid); refund_create(uid); return
    if data == "ost_cost":
        ans_cb(cid); set_ost("set_cost")
        cur = MDB.read()["settings"].get("create_cost",50)
        sendm(uid, f"✏️ <b>تغییر هزینه ساخت ربات</b>\n━━━━━━━━━━━━━━━━━━\n\n💰 هزینه فعلی: {cur} سکه\n\n📝 هزینه جدید را وارد کن (به سکه):", rkb([["🔙 بازگشت"]])); return
    if data == "ost_rew":
        ans_cb(cid); set_ost("set_rew")
        cur = MDB.read()["settings"].get("referral_reward",2)
        sendm(uid, f"✏️ <b>تغییر پاداش دعوت</b>\n━━━━━━━━━━━━━━━━━━\n\n🎁 پاداش فعلی: {cur} سکه\n\n📝 پاداش جدید را وارد کن (به سکه):", rkb([["🔙 بازگشت"]])); return
    if data.startswith("sup_h_"):
        if not is_owner(uid): return
        tid = data.split("_",2)[2]; ans_cb(cid)
        t = MDB.read().get("support_tickets",{}).get(tid)
        if not t or t.get("status")!="open": ans_cb(cid, "بسته شده", True); return
        set_ost("sup_manual", {"ticket_id": tid})
        sendm(uid, f"✍️ <b>پاسخ تیکت #{tid}</b>\n━━━━━━━━━━━━━━━━━━\n\n📝 جوابت را بنویس:", rkb([["🔙 بازگشت"]])); return
    if data.startswith("sup_a_"):
        if not is_owner(uid): return
        tid = data.split("_",2)[2]; ans_cb(cid)
        t = MDB.read().get("support_tickets",{}).get(tid)
        if not t or t.get("status")!="open": ans_cb(cid, "بسته شده", True); return
        try: ans = ai_support(t["question"])
        except Exception: log.exception("ai sup"); ans = None
        if ans is None:
            sendm(int(t["user_id"]), "برای این پرسش، پشتیبانی انسانی پاسخ می‌دهد.", mk())
            sendm(uid, f"⚠️ پاسخ خودکار برای #{tid} ارسال نشد.", OKB)
        else: deliver_sup(t, ans); sendm(uid, f"پاسخ AI برای #{tid} ارسال شد.", OKB)
        return
    ans_cb(cid)

def handle_owner_pending(uid, txt, st):
    step = st.get("step")
    if txt == "🔙 بازگشت":
        clr_st(uid); sendm(uid, "به منوی اصلی برگشتی.", mk(True)); return True
    if step == "bc_master":
        clr_st(uid); bc_master(txt); return True
    if step == "bc_child":
        clr_st(uid); bc_child(txt); return True
    if step == "set_cost":
        try:
            v = max(0, min(1000000, int(txt.strip())))
        except ValueError:
            sendm(uid, "فقط عدد صحیح.", rkb([["🔙 بازگشت"]])); return True
        MDB.update(lambda d: d["settings"].__setitem__("create_cost", v))
        clr_st(uid)
        sendm(uid, f"✅ <b>هزینه ساخت</b> به {v} سکه تغییر کرد.\n(در همه جا اعمال می‌شود.)", OKB); return True
    if step == "set_rew":
        try:
            v = max(0, min(1000000, int(txt.strip())))
        except ValueError:
            sendm(uid, "فقط عدد صحیح.", rkb([["🔙 بازگشت"]])); return True
        MDB.update(lambda d: d["settings"].__setitem__("referral_reward", v))
        clr_st(uid)
        sendm(uid, f"✅ <b>پاداش دعوت</b> به {v} سکه تغییر کرد.\n(در همه جا اعمال می‌شود.)", OKB); return True
    if step in {"block_u","unblock_u"}:
        try: t = str(int(txt.strip()))
        except ValueError: sendm(uid, "آیدی باید عددی باشد.", rkb([["🔙 بازگشت"]])); return True
        bl = step == "block_u"
        MDB.update(lambda d: get_u(d, int(t)).__setitem__("blocked", bl))
        clr_st(uid)
        if bl: sendm(uid, f"🚫 <b>کاربر مسدود شد</b>\n━━━━━━━━━━━━━━━━━━\n👤 {t}\n✅ وضعیت: مسدود", OKB)
        else: sendm(uid, f"✅ <b>کاربر رفع مسدود شد</b>\n━━━━━━━━━━━━━━━━━━\n👤 {t}\n✅ وضعیت: عادی", OKB)
        return True
    if step == "block_b_id":
        bid = txt.strip()
        if not bid.isdigit():
            sendm(uid, "❌ شناسه باید عددی باشد.", rkb([["🔙 بازگشت"]])); return True
        set_ost("block_b_reason", {"bot_id": bid})
        sendm(uid, f"✅ شناسه <code>{bid}</code> ثبت شد.\n\n📝 حالا <b>دلیل مسدودسازی</b> را بفرست:", rkb([["🔙 بازگشت"]])); return True
    if step == "block_b_reason":
        bid = st.get("bot_id",""); rsn = txt.strip()[:300]
        if not rsn: sendm(uid, "دلیل نمی‌تواند خالی باشد.", rkb([["🔙 بازگشت"]])); return True
        def m(db):
            meta = db.get("bots",{}).get(bid)
            if not meta: return None
            meta.update({"status":"blocked","blocked_reason":rsn,"blocked_at":iso()})
            return int(meta["owner_id"])
        ow = MDB.update(m); clr_st(uid)
        if ow:
            sendm(ow, f"🚫 <b>ربات شما متوقف شد</b>\n\nدلیل: {rsn}", mk(ow==OWNER))
            sendm(uid, f"✅ <b>ربات مسدود شد</b>\n━━━━━━━━━━━━━━━━━━\n🤖 {bid}\n📝 دلیل: {rsn}", OKB)
        else: sendm(uid, f"❌ ربات <code>{bid}</code> یافت نشد.", OKB)
        return True
    if step == "unblock_b":
        bid = txt.strip()
        def m(db):
            meta = db.get("bots",{}).get(bid)
            if not meta or meta.get("status")!="blocked": return False
            meta.update({"status":"active","blocked_reason":"","expires_at":iso(utc()+timedelta(days=30))})
            return True
        ok = MDB.update(m); clr_st(uid)
        sendm(uid, f"✅ <b>ربات رفع مسدود شد</b>\n━━━━━━━━━━━━━━━━━━\n🤖 {bid}\n✅ وضعیت: فعال\n⏰ ۳۰ روز اعتبار" if ok else "❌ ربات مسدودشده یافت نشد.", OKB)
        return True
    if step == "gift_cap":
        try:
            cap = int(txt.strip())
            if not (1 <= cap <= 1000000): raise ValueError
        except ValueError:
            sendm(uid, "ظرفیت باید عدد مثبت باشد.", rkb([["🔙 بازگشت"]])); return True
        set_ost("gift_coins", {"cap": cap})
        sendm(uid, f"✅ ظرفیت: {cap} نفر\n\n📝 مرحله ۲ از ۲: <b>تعداد سکه هر نفر</b> را وارد کن:\n\n💡 مثال: 100", rkb([["🔙 بازگشت"]])); return True
    if step == "gift_coins":
        cap = int(st.get("cap",0))
        try:
            coins = int(txt.strip())
            if not (1 <= coins <= 1000000): raise ValueError
        except ValueError:
            sendm(uid, "تعداد سکه نامعتبر.", rkb([["🔙 بازگشت"]])); return True
        code = f"HYP{int(time.time())}"
        MDB.update(lambda d: d["gift_codes"].__setitem__(code, {"coins": coins, "capacity": cap, "used": 0, "used_by": [], "active": True, "created_at": iso()}))
        clr_st(uid)
        kb = {"inline_keyboard": [[{"text": "📋 کپی کد", "copy_text": {"text": code}}]]}
        sendm(uid, f"✅ <b>کد هدیه ساخته شد!</b>\n━━━━━━━━━━━━━━━━━━\n\n🎁 کد: <code>{code}</code>\n🪙 سکه هر نفر: {coins:,}\n👥 ظرفیت: {cap:,} نفر\n\n━━━━━━━━━━━━━━━━━━\n👇 روی دکمه زیر بزن تا کپی کنی:", kb); return True
    if step == "sup_manual":
        t = MDB.read().get("support_tickets",{}).get(st.get("ticket_id"))
        clr_st(uid)
        if not t or t.get("status")!="open": sendm(uid, "تیکت باز نیست.", OKB); return True
        deliver_sup(t, txt); sendm(uid, "✅ پاسخ ارسال شد.", OKB); return True
    if step == "owner_chat":
        if DRE.search(txt): sendm(uid, "نمی‌توانم در این موضوع کمک کنم.", rkb([["🔙 بازگشت"]])); return True
        try: ans = ai_master(txt, True)
        except Exception: log.exception("ai master"); ans = "ارتباط با AI برقرار نشد."
        sendm(uid, ans[:3500], rkb([["🔙 بازگشت"]])); return True
    return False

def process_master_msg(msg):
    if not is_priv(msg): return
    fu = msg.get("from") or {}; uid = int(fu.get("id",0))
    if uid <= 0: return
    txt = str(msg.get("text","")).strip()
    un = str(fu.get("username","")); fn = str(fu.get("first_name",""))
    d = MDB.read(); u = d.get("users",{}).get(str(uid),{})
    if u.get("blocked") and not is_owner(uid):
        sendm(uid, "دسترسی شما مسدود شده است."); return
    if is_owner(uid) and owner_action(uid, txt): return
    if msg.get("successful_payment"):
        process_pay(msg, uid); return
    if not txt: return
    if txt == "/stop":
        MDB.update(lambda db: db.get("users",{}).get(str(uid),{}).update({"opted_in": False}))
        sendm(uid, "دریافت پیام متوقف شد."); return
    if txt.startswith("/start"):
        args = txt.split(maxsplit=1); arg = args[1].strip() if len(args)>1 else ""
        def m(db):
            get_u(db, uid, un, fn); db["users"][str(uid)]["opted_in"] = True
            reg_ref(db, uid, arg)
            st = db.get("states",{}).get(str(uid),{})
            if st.get("step") not in {"await_bot_token","await_bot_idea"}: db["states"].pop(str(uid), None)
        MDB.update(m)
        joined, err = check_mem(uid)
        if not joined:
            sendm(uid, join_msg() + ("\n\nخطای موقت در بررسی عضویت." if err else ""), join_kb()); return
        credit_ref(uid)
        st = MDB.read().get("states",{}).get(str(uid),{})
        if st.get("step") == "await_bot_token": sendm(uid, CREATE_INS, {"inline_keyboard": [[{"text": "🤖 رفتن به BotFather", "url": "https://ble.ir/botfather"}], [{"text": "❌ انصراف", "callback_data": "cancel_create"}]]})
        elif st.get("step") == "await_bot_idea": sendm(uid, "توکن تأیید شد. ایده‌ات رو بگو یا «❌ انصراف».", {"inline_keyboard": [[{"text": "❌ انصراف", "callback_data": "cancel_create"}]]})
        else: send_main(uid, WELCOME)
        return
    if str(uid) not in d.get("users",{}): sendm(uid, "برای شروع، /start را بفرست."); return
    joined, err = check_mem(uid)
    if not joined: sendm(uid, join_msg(), join_kb()); return
    credit_ref(uid)
    if txt == "✅ عضو شدم": send_main(uid, "✅ <b>عضویتت تأیید شد.</b>\n\n" + WELCOME); return
    if txt == "❌ انصراف": refund_create(uid); return
    if txt in {"🔙 بازگشت","/cancel"}: clr_st(uid); send_main(uid); return
    st = MDB.read().get("states",{}).get(str(uid),{})
    if is_owner(uid) and handle_owner_pending(uid, txt, st): return
    step = st.get("step")
    if step == "await_bot_token": handle_token(uid, txt); return
    if step == "await_bot_idea": handle_idea(uid, txt, fu); return
    if step == "gift_code": clr_st(uid); redeem_gift(uid, txt); return
    if step == "support_q": clr_st(uid); create_ticket(uid, txt); return
    if txt == "🤖 ساخت ربات": start_create(uid); return
    if txt == "📋 ربات‌های من": show_my_bots(uid); return
    if txt == "👥 دعوت دوستان":
        link = f"https://ble.ir/{master_username().lstrip('@')}?start=ref_{uid}" if master_username() else "username ربات در دسترس نیست."
        rw = int(MDB.read()["settings"].get("referral_reward",2))
        sendm(uid, f"👥 <b>دعوت دوستان</b>\n━━━━━━━━━━━━━━━━━━\n\n🎁 با دعوت هر دوستت، {rw} سکه هدیه بگیر!\n\n💰 <b>سکه‌ها فقط از این راه به دست می‌آن!</b>\n\n━━━━━━━━━━━━━━━━━━\n⚠️ <b>شرایط دعوت موفق:</b>\n• دوستت باید عضو هر سه کانال اجباری بشه\n• هر نفر فقط یک بار می‌تونه دعوت بشه\n• نمی‌تونی خودت رو دعوت کنی\n• اگه دوستت از کانال خارج بشه، سکه پس گرفته می‌شه\n• حتی اگه سکه‌ات صفر باشه، حساب تو منفی می‌شه\n\n━━━━━━━━━━━━━━━━━━\n🔗 <b>لینک دعوت اختصاصی تو:</b>\n{link}\n\n━━━━━━━━━━━━━━━━━━\n💡 این لینک رو برای دوستات بفرست تا سکه بگیری!", mk(uid==OWNER)); return
    if txt == "💰 موجودی":
        b = int(MDB.read()["users"].get(str(uid),{}).get("coins",0))
        sendm(uid, f"💰 <b>موجودی شما:</b> {b:,} سکه", mk(uid==OWNER)); return
    if txt == "🎁 کد هدیه":
        MDB.update(lambda db: db["states"].__setitem__(str(uid), {"step":"gift_code","created_at":iso()}))
        sendm(uid, "🎁 کد هدیه را وارد کن:", rkb([["🔙 بازگشت"]])); return
    if txt == "❓ راهنمایی": sendm(uid, HELP, mk(uid==OWNER)); return
    if txt == "💬 پشتیبانی":
        MDB.update(lambda db: db["states"].__setitem__(str(uid), {"step":"support_q","created_at":iso()}))
        sendm(uid, "💬 <b>پشتیبانی هایپرسین</b>\n━━━━━━━━━━━━━━━━━━\n\n📝 <b>پیام یا سوال خود را بنویسید:</b>\nپشتیبانی ما در اسرع وقت پاسخ می‌دهد. 🙏\n\n⚠️ <i>لطفاً پیام خود را کامل و واضح بنویسید.</i>", rkb([["🔙 بازگشت"]])); return
    if txt == "🗑 حذف ربات": delete_user_bot(uid); return
    if txt == "تمدید ربات": sendm(uid, "تمدید در ربات ساخته‌شده انجام می‌شود.", mk(uid==OWNER)); return
    if txt == "📢 پیام همگانی (ربات خودم)" and is_owner(uid):
        set_ost("bc_master"); sendm(uid, "متن پیام:", rkb([["🔙 بازگشت"]])); return
    if txt == "📢 پیام همگانی (ربات‌های مردم)" and is_owner(uid):
        set_ost("bc_child"); sendm(uid, "متن پیام:", rkb([["🔙 بازگشت"]])); return
    send_main(uid, "از منوی زیر استفاده کن:")

def process_master_cb(cq):
    uid = int((cq.get("from") or {}).get("id",0))
    if uid <= 0: return
    data = str(cq.get("data","")); cid = cq.get("id","")
    if data.startswith("sup_") or data in {"back_owner","back_main","check_join","cancel_create"} or data.startswith("ost_"):
        owner_cb(uid, data, cid); return
    if data == "check_join":
        joined, _ = check_mem(uid, force=True)
        if joined: ans_cb(cid, "✅ عضویت تأیید شد!"); credit_ref(uid); send_main(uid, WELCOME)
        else: ans_cb(cid, "هنوز عضو نشدی!", True)
        return
    if data == "back_main": ans_cb(cid); send_main(uid); return
    ans_cb(cid)

def child_send(meta, cid, txt, kb=None):
    return Client(dec(meta["token_enc"])).send(cid, txt, kb)

def child_reg(bid, uid, uobj):
    s = cstore(bid); new = False
    def m(db):
        nonlocal new; k = str(uid); new = k not in db["users"]
        u = db["users"].setdefault(k, {"opted_in":True,"first_seen":iso(),"username":"","first_name":""})
        u["username"] = uobj.get("username", u.get("username",""))
        u["first_name"] = uobj.get("first_name", u.get("first_name",""))
        return copy.deepcopy(u)
    return s.update(m), new

def child_kb(cfg):
    bs = [str(x) for x in cfg.get("buttons", []) if str(x).strip()][:12]
    rows = [bs[i:i+2] for i in range(0, len(bs), 2)]
    rows.append(["/start","/stop"])
    return rkb(rows)

def child_renew_txt(meta, vis):
    bun = str(meta.get("username","")).lstrip("@"); oid = int(meta.get("owner_id",0))
    link = f"https://ble.ir/{bun}?start=renew_{oid}" if bun else "username ربات در دسترس نیست."
    return f"⏰ اعتبار این ربات به پایان رسیده است.\nبرای تمدید، {max(0,10-vis)} کاربر جدید دیگر باید /start کنند.\nلینک: {link}\n\nپس از ۱۰ کاربر جدید، ۳۰ روز تمدید می‌شود."

def process_child_msg(bid, msg):
    if not is_priv(msg): return
    meta = get_bm(bid)
    if not meta or meta.get("status") in {"deleted","blocked"}: return
    uid = int((msg.get("from") or {}).get("id",0))
    if uid <= 0: return
    txt = str(msg.get("text","")).strip()
    if not txt: return
    uobj = msg.get("from") or {}
    u, new = child_reg(bid, uid, uobj)
    tok = dec(meta["token_enc"]); cl = Client(tok)
    if txt == "/stop":
        cstore(bid).update(lambda db: db["users"].get(str(uid),{}).update({"opted_in": False}))
        cl.send(uid, "دریافت پیام متوقف شد."); return
    if txt.startswith("/start"):
        cstore(bid).update(lambda db: db["users"].get(str(uid),{}).update({"opted_in": True}))
        fm = get_bm(bid) or meta; exp = pdt(fm.get("expires_at"))
        if exp <= utc() or fm.get("status") == "expired":
            vis = cstore(bid).read().get("renewal_visitors",[])
            sp = txt.split(maxsplit=1); arg = sp[1].strip() if len(sp)>1 else ""
            exp_arg = f"renew_{int(fm.get('owner_id',0))}"
            if new and uid != int(fm.get("owner_id",0)) and arg == exp_arg:
                def av(db):
                    if str(uid) not in db["renewal_visitors"]: db["renewal_visitors"].append(str(uid))
                cstore(bid).update(av); vis = cstore(bid).read().get("renewal_visitors",[])
            if len(vis) >= 10:
                cstore(bid).update(lambda db: db.__setitem__("renewal_visitors",[]))
                def ac(b, _db):
                    b["status"]="active"; b["expires_at"]=iso(utc()+timedelta(days=30)); b["renewal_alert_sent"]=False
                upd_bm(bid, ac)
                cl.send(uid, "🎉 ربات ۳۰ روز تمدید شد!", child_kb(fm.get("config",{})))
                sendm(int(fm["owner_id"]), f"✅ ربات @{fm.get('username') or bid} تمدید شد.", mk(int(fm["owner_id"])==OWNER))
                return
            cl.send(uid, child_renew_txt(fm, len(vis)), rkb([["تمدید ربات"],["/start","/stop"]])); return
        cl.send(uid, fm.get("config",{}).get("welcome","سلام!"), child_kb(fm.get("config",{}))); return
    if txt == "تمدید ربات":
        vis = cstore(bid).read().get("renewal_visitors",[])
        cl.send(uid, child_renew_txt(meta, len(vis)), rkb([["تمدید ربات"],["/start","/stop"]])); return
    fm = get_bm(bid) or meta
    if pdt(fm.get("expires_at")) <= utc() or fm.get("status") == "expired":
        vis = cstore(bid).read().get("renewal_visitors",[])
        cl.send(uid, child_renew_txt(fm, len(vis)), rkb([["تمدید ربات"],["/start","/stop"]])); return
    if not u.get("opted_in", True): return
    cfg = fm.get("config",{}); norm = txt.casefold()
    for k, v in cfg.get("auto_replies",{}).items():
        if str(k).casefold() in norm: cl.send(uid, str(v), child_kb(cfg)); return
    if fm.get("ai_mode") == "translator":
        try:
            ans = gapgpt([{"role":"system","content":"تو فقط موتور ترجمه‌ای. فقط ترجمه کن."},{"role":"user","content":txt[:2500]}], mt=800)
            cl.send(uid, ans[:3500], child_kb(cfg))
        except Exception:
            log.exception("translator"); cl.send(uid, "سرویس ترجمه در دسترس نیست.", child_kb(cfg))
    else:
        cl.send(uid, "این ربات برای کاربرد مشخص طراحی شده. از دکمه‌ها استفاده کن.", child_kb(cfg))

def child_poll(bid):
    log.info(f"child poll {bid}")
    while not STOP.is_set():
        try:
            meta = get_bm(bid)
            if not meta or meta.get("status") in {"deleted","blocked"} or not meta.get("token_enc"):
                log.info(f"child {bid} stopped"); return
            tok = dec(meta["token_enc"]); cl = Client(tok); s = cstore(bid)
            cur = s.read(); lu = cur.get("last_update")
            off = (int(lu)+1) if lu is not None else None
            if not cur.get("bootstrapped"):
                try: cl.call("deleteWebhook", {})
                except Exception: pass
                old = cl.updates(off=None, t=0)
                nw = max([int(u.get("update_id",0)) for u in old] or [0])
                s.update(lambda db: db.update({"last_update": nw, "bootstrapped": True}))
                off = nw + 1
            ups = cl.updates(off=off, t=PTMO)
            for up in ups:
                i = int(up.get("update_id",0))
                s.update(lambda db, x=i: db.__setitem__("last_update", max(int(db.get("last_update") or 0), x)))
                if up.get("message"):
                    try: process_child_msg(bid, up["message"])
                    except Exception: log.exception(f"child {bid} upd {i}")
        except APIErr as ex:
            log.warning(f"child {bid} api: {ex}"); time.sleep(3)
        except Exception:
            log.exception(f"child {bid} crash"); time.sleep(5)

STOP = threading.Event()
BPOOL = ThreadPoolExecutor(max_workers=MAXP, thread_name_prefix="cp")
WORKERS = {}; WLOCK = threading.RLock()

def ensure_worker(bid):
    with WLOCK:
        old = WORKERS.get(str(bid))
        if old and not old.done(): return
        if len([f for f in WORKERS.values() if not f.done()]) >= MAXP:
            log.warning(f"max pollers; {bid} waits"); return
        WORKERS[str(bid)] = BPOOL.submit(child_poll, str(bid))

def master_poll():
    log.info("master poll start")
    while not STOP.is_set():
        try:
            d = MDB.read(); lu = d.get("meta",{}).get("master_offset")
            off = (int(lu)+1) if lu is not None else None
            ups = MC.updates(off=off, t=PTMO)
            for up in ups:
                i = int(up.get("update_id",0))
                MDB.update(lambda db, x=i: db["meta"].__setitem__("master_offset", max(int(db["meta"].get("master_offset") or 0), x)))
                if up.get("message"):
                    try: process_master_msg(up["message"])
                    except Exception: log.exception(f"master upd {i}")
                elif up.get("callback_query"):
                    try: process_master_cb(up["callback_query"])
                    except Exception: log.exception(f"master cb {i}")
        except APIErr as ex:
            log.warning(f"master api: {ex}"); time.sleep(3)
        except Exception:
            log.exception("master crash"); time.sleep(5)

def mem_mon():
    while not STOP.is_set():
        try:
            d = MDB.read()
            for ik, r in list(d.get("referrals",{}).items()):
                st = r.get("status")
                if st not in {"pending","credited"}: continue
                iid = int(ik)
                joined, err = check_mem(iid, force=True)
                if err: continue
                if st == "pending" and joined: credit_ref(iid)
                elif st == "credited" and not joined:
                    def rv(db, k=ik):
                        ref = db.get("referrals",{}).get(k)
                        if not ref or ref.get("status") != "credited": return None
                        inv = int(ref["inviter_id"]); amt = int(ref.get("credited_amount",0))
                        iu = get_u(db, inv); iu["coins"] = int(iu.get("coins",0)) - amt
                        ref["status"]="reversed"; ref["reversed_at"]=iso()
                        ledger(db, inv, -amt, "referral_left", k)
                        return inv, amt, int(iu["coins"])
                    res = MDB.update(rv)
                    if res:
                        inv, amt, bal = res
                        sendm(inv, f"⚠️ <b>دعوت ناموفق!</b>\n━━━━━━━━━━━━━━━━━━\n❌ دوستت از کانال‌ها خارج شد.\n\n🔻 {amt} سکه کسر شد.\n💰 موجودی: {bal} سکه", mk(inv==OWNER))
        except Exception: log.exception("mem_mon")
        STOP.wait(5)

def exp_mon():
    while not STOP.is_set():
        try:
            d = MDB.read()
            for bid, meta in d.get("bots",{}).items():
                if meta.get("status") in {"deleted","blocked","expired"}: continue
                if pdt(meta.get("expires_at")) <= utc():
                    def ex(b, _db):
                        if b.get("status")=="active" and pdt(b.get("expires_at")) <= utc():
                            b["status"]="expired"; b["renewal_alert_sent"]=True; return True
                        return False
                    ch = upd_bm(bid, ex)
                    if ch:
                        ow = int(meta.get("owner_id",0))
                        vis = len(cstore(bid).read().get("renewal_visitors",[]))
                        nt = child_renew_txt(meta, vis)
                        sendm(ow, "⏰ رباتت منقضی شد.\n" + nt, mk(ow==OWNER))
                        try: child_send(meta, ow, nt, rkb([["تمدید ربات"],["/start","/stop"]]))
                        except Exception: pass
        except Exception: log.exception("exp_mon")
        STOP.wait(30)

def sup_workers():
    while not STOP.is_set():
        try:
            d = MDB.read()
            for bid, meta in d.get("bots",{}).items():
                if meta.get("status") in {"active","expired"} and meta.get("token_enc"):
                    ensure_worker(bid)
        except Exception: log.exception("sup")
        STOP.wait(10)

app = Flask(__name__)
@app.get("/")
def h1(): return jsonify({"ok": True, "time": iso()})
@app.get("/health")
def h2(): return jsonify({"ok": True, "time": iso()})

def start_bg():
    try:
        me = MC.me()
        try: MC.call("deleteWebhook", {})
        except Exception: pass
        un = str(me.get("username",""))
        MDB.update(lambda d: d["meta"].__setitem__("master_username", un))
        log.info(f"master @{un}")
    except Exception: log.exception("startup")
    for t, n in [(master_poll,"mp"),(mem_mon,"mm"),(exp_mon,"em"),(sup_workers,"sw")]:
        threading.Thread(target=t, name=n, daemon=True).start()

def shutdown(*_):
    log.info("shutdown"); STOP.set()
    try:
        BPOOL.shutdown(wait=False, cancel_futures=True)
        SEND_POOL.shutdown(wait=False, cancel_futures=True)
    except Exception: pass

if __name__ == "__main__":
    try:
        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)
    except (ValueError, OSError): log.warning("signals not supported")
    start_bg()
    app.run(host="0.0.0.0", port=PORT, threaded=True, use_reloader=False)