"""Avenor Studio Bot - Professional upgrade
Features: Inline menus, services catalog, portfolio links, order/ticket flow,
admin panel (stats, broadcast, ban/unban, welcome text), SQLite storage.
Run:  pip install -r requirements.txt  &&  python studio_bot.py
Env:  BOT_TOKEN, ADMIN_IDS (comma separated), SUPPORT_USERNAME in .env
"""
import os, sqlite3, time, asyncio, random
from pathlib import Path
BASE = Path(__file__).parent
def load_env():
    f = BASE / ".env"
    if not f.exists(): f = BASE / ".env.example"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line=line.strip()
            if line and not line.startswith("#") and "=" in line:
                k,v=line.split("=",1); os.environ.setdefault(k.strip(), v.strip())
load_env()
TOKEN=os.getenv("BOT_TOKEN","").strip()
ADMINS={int(x) for x in os.getenv("ADMIN_IDS","").split(",") if x.strip().isdigit()}
SUPPORT=os.getenv("SUPPORT_USERNAME","avenor_studio")
_inst=os.getenv("INSTAGRAM_USERNAME","").strip().lstrip("@")
INSTAGRAM_URL=os.getenv("INSTAGRAM_URL","").strip() or (f"https://www.instagram.com/{_inst}/" if _inst else "")
DB=str(BASE/"avenor.db")
if not TOKEN or ":" not in TOKEN:
    raise SystemExit("BOT_TOKEN تنظیم نشده! در .env.example توکن @BotFather را بگذارید.")

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K, Update
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

SERVICES=[
 ("design","🎨 طراحی گرافیک","لوگو، هویت بصری، پوستر و پست شبکه‌های اجتماعی"),
 ("photo","📸 عکاسی / ویدیو","عکاسی محصول و استودیویی، تیزر و ریلز"),
 ("web","💻 وب و برندینگ","پیج تجاری، کاتالوگ دیجیتال و محتوای برند"),
 ("ai","✨ تولید محتوای AI","عکس تبلیغاتی و محتوای تصویری با هوش مصنوعی"),
]
def conn():
    c=sqlite3.connect(DB); c.execute("PRAGMA journal_mode=WAL"); return c
def init():
    with conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS users(user_id INTEGER PRIMARY KEY,username TEXT,first_name TEXT,joined INTEGER,banned INTEGER DEFAULT 0)")
        c.execute("CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,service TEXT,detail TEXT,status TEXT DEFAULT 'open',created INTEGER)")
        c.execute("CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT)")
def upsert(u):
    with conn() as c: c.execute("INSERT INTO users VALUES(?,?,?,?,0) ON CONFLICT(user_id) DO UPDATE SET username=excluded.username,first_name=excluded.first_name",(u.id,u.username or "",u.first_name or "",int(time.time())))
def banned(uid):
    with conn() as c:
        r=c.execute("SELECT banned FROM users WHERE user_id=?",(uid,)).fetchone(); return bool(r and r[0])
def setting(k,d=""):
    with conn() as c:
        r=c.execute("SELECT v FROM settings WHERE k=?",(k,)).fetchone(); return r[0] if r else d
def set_setting(k,v):
    with conn() as c: c.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",(k,v))
def is_admin(uid): return uid in ADMINS

def main_kb(uid):
    rows=[[B("🎨 خدمات استودیو",callback_data="services"),B("🖼 نمونه‌کارها",callback_data="portfolio")],
          [B("🧾 ثبت سفارش",callback_data="order"),B("🎲 ایده / فال خلاقیت",callback_data="idea")],
          [B("📸 اینستاگرام ما",callback_data="instagram"),B("📞 پشتیبانی",callback_data="support"),B("👤 حساب من",callback_data="profile")]]
    if is_admin(uid): rows.append([B("⚙️ پنل مدیریت Avenor",callback_data="admin")])
    return K(rows)
def back(): return K([[B("🔙 بازگشت به منو",callback_data="home")]])
def admin_kb(): return K([[B("📊 آمار",callback_data="adm:stats")],[B("📢 ارسال همگانی",callback_data="adm:broadcast")],[B("✏️ متن خوش‌آمد",callback_data="adm:welcome")],[B("🚫 بن/آن‌بن",callback_data="adm:ban")],[B("🧾 سفارش‌های باز",callback_data="adm:orders")],[B("🔙 بازگشت",callback_data="home")]])

DEFAULT_WELCOME="🎨 به <b>Avenor Studio</b> خوش آمدی!\n\nاینجا می‌تونی خدمات استودیو رو ببینی، نمونه‌کارها رو چک کنی و سفارش ثبت کنی. 👇"

async def start(update:Update,ctx:ContextTypes.DEFAULT_TYPE):
    u=update.effective_user; upsert(u)
    if banned(u.id): return await update.message.reply_text("⛔️ حساب شما مسدود شده است.")
    txt=setting("welcome",DEFAULT_WELCOME)
    if update.callback_query: await update.callback_query.edit_message_text(txt,parse_mode="HTML",reply_markup=main_kb(u.id))
    else: await update.message.reply_text(txt,parse_mode="HTML",reply_markup=main_kb(u.id))

async def stats_cmd(update,ctx):
    if not is_admin(update.effective_user.id): return
    with conn() as c:
        t=c.execute("SELECT COUNT(*) FROM users").fetchone()[0]; o=c.execute("SELECT COUNT(*) FROM orders WHERE status='open'").fetchone()[0]
    await update.message.reply_text(f"📊 کاربران: {t}\n🧾 سفارش باز: {o}")

async def btn(update:Update,ctx:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    try: await q.answer()
    except Exception as e: print("ANSWER_ERROR", repr(e))
    uid=q.from_user.id; upsert(q.from_user)
    print("BUTTON_CLICKED", q.data, uid)
    if banned(uid): return await q.edit_message_text("⛔️ شما مسدود شده‌اید.")
    d=q.data
    if d=="home": return await start(update,ctx)
    if d=="services":
        kb=K([[B(t,callback_data=f"svc:{k}")] for k,t,_ in SERVICES]+[[B("🔙 بازگشت",callback_data="home")]])
        return await q.edit_message_text("🎨 <b>خدمات Avenor Studio</b>\nیکی را انتخاب کن:",parse_mode="HTML",reply_markup=kb)
    if d.startswith("svc:"):
        k=d[4:]; s=next(x for x in SERVICES if x[0]==k)
        return await q.edit_message_text(f"{s[1]}\n\n{s[2]}\n\nبرای سفارش روی «ثبت سفارش» بزن.",reply_markup=K([[B("🧾 ثبت سفارش این خدمت",callback_data=f"order:{k}")],[B("🔙 بازگشت",callback_data="services")]]))
    if d=="portfolio":
        kb=[]
        if INSTAGRAM_URL: kb.append([B("📸 مشاهده نمونه‌کارها در اینستاگرام",url=INSTAGRAM_URL)])
        link=setting("portfolio_link","")
        if link and link!=INSTAGRAM_URL: kb.append([B("🖼 نمونه‌کارها (لینک اضافی)",url=link)])
        kb.append([B("🔙 بازگشت به منو",callback_data="home")])
        txt="🖼 <b>نمونه‌کارهای Avenor Studio</b>\n\nبرای دیدن عکس‌ها و ویدیوهای واقعی استودیو، روی دکمهٔ زیر بزن و پیج اینستاگرام ما را ببین: 👇" if INSTAGRAM_URL else "🖼 <b>نمونه‌کارها</b>\nلینک پیج اینستاگرام هنوز تنظیم نشده است."
        return await q.edit_message_text(txt,parse_mode="HTML",reply_markup=K(kb))
    if d=="instagram":
        if INSTAGRAM_URL:
            return await q.edit_message_text("📸 <b>اینستاگرام Avenor Studio</b>\n\nنمونه‌کارها، پشت صحنه و سفارش از طریق دایرکت اینستاگرام هم اونجاست 👇",parse_mode="HTML",reply_markup=K([[B("📸 رفتن به پیج اینستاگرام",url=INSTAGRAM_URL)],[B("🖼 نمونه‌کارها",callback_data="portfolio")],[B("🔙 بازگشت به منو",callback_data="home")]]))
        return await q.edit_message_text("📸 اینستاگرام ما به‌زودی اینجا قرار می‌گیرد.",reply_markup=back())
    if d.startswith("order"):
        ctx.user_data["order_service"]=d.split(":")[1] if ":" in d else "general"
        ctx.user_data["awaiting"]="order"
        return await q.edit_message_text("🧾 <b>ثبت سفارش</b>\nتو یک پیام بنویس: نوع کار، ابعاد/مدت، ددلاین و توضیح.\n(در پیام بعدی بفرست)",parse_mode="HTML",reply_markup=back())
    if d=="support":
        return await q.edit_message_text(f"📞 پشتیبانی Avenor Studio:\n@{SUPPORT}\n\nیا از بخش «ثبت سفارش» پیامت را بفرست تا پیگیری شود.",reply_markup=back())
    if d=="profile":
        with conn() as c: r=c.execute("SELECT COUNT(*) FROM orders WHERE user_id=?",(uid,)).fetchone()
        return await q.edit_message_text(f"👤 {q.from_user.first_name}\n🆔 {uid}\n🔖 @{q.from_user.username or '-'}\n🧾 سفارش‌های شما: {r[0]}",reply_markup=back())
    if d=="idea":
        ideas=["امروز: یک پست دو اسلایدی قبل/بعد منتشر کن 📸","رنگ مکمل برندت را در یک استوری تست کن 🎨","یک ریلز ۱۵ ثانیه‌ای از پشت صحنه بگیر 🎬","عنوان‌های تیزر را با AI طوفان فکری کن ✨"]
        return await q.edit_message_text(f"💡 ایده امروز:\n{random.choice(ideas)}",reply_markup=K([[B("💡 ایده دیگر",callback_data="idea")],[B("🔙 بازگشت",callback_data="home")]]))
    if d=="admin" and is_admin(uid):
        return await q.edit_message_text("⚙️ <b>پنل مدیریت Avenor Studio</b>",parse_mode="HTML",reply_markup=admin_kb())
    if d.startswith("adm:") and is_admin(uid):
        a=d[4:]
        if a=="stats": return await stats_cmd(update,ctx) if False else await q.edit_message_text("برای آمار دستور /stats را در چت بزن.",reply_markup=admin_kb())
        if a=="broadcast": ctx.user_data["awaiting"]="broadcast"; return await q.edit_message_text("📢 متن همگانی را در پیام بعدی بفرست:",reply_markup=admin_kb())
        if a=="welcome": ctx.user_data["awaiting"]="welcome"; return await q.edit_message_text("✏️ متن خوش‌آمد جدید را بفرست (HTML مجاز است):",reply_markup=admin_kb())
        if a=="ban": ctx.user_data["awaiting"]="ban"; return await q.edit_message_text("🚫 آی‌دی عددی کاربر را بفرست تا بن/آن‌بن شود:",reply_markup=admin_kb())
        if a=="orders":
            with conn() as c: rows=c.execute("SELECT id,user_id,service,substr(detail,1,80) FROM orders WHERE status='open' ORDER BY id DESC LIMIT 20").fetchall()
            txt="🧾 سفارش‌های باز:\n"+"\n".join(f"#{i} | 👤{u} | {s}\n{d}" for i,u,s,d in rows) if rows else "سفارش بازی وجود ندارد."
            return await q.edit_message_text(txt,reply_markup=admin_kb())
    try: await q.answer("به‌زودی",show_alert=True)
    except Exception: pass

async def txt(update:Update,ctx:ContextTypes.DEFAULT_TYPE):
    u=update.effective_user; upsert(u)
    if banned(u.id): return await update.message.reply_text("⛔️ شما مسدود شده‌اید.")
    msg=update.message.text or ""; aw=ctx.user_data.get("awaiting")
    if aw=="order":
        ctx.user_data.pop("awaiting",None); svc=ctx.user_data.pop("order_service","general")
        with conn() as c: cur=c.execute("INSERT INTO orders(user_id,service,detail,created) VALUES(?,?,?,?)",(u.id,svc,msg,int(time.time()))); oid=cur.lastrowid
        for adm in ADMINS:
            try: await ctx.bot.send_message(adm,f"🧾 سفارش جدید #{oid}\n👤 {u.first_name} (@{u.username or '-'}) id={u.id}\nخدمت: {svc}\n{msg}")
            except Exception: pass
        return await update.message.reply_text(f"✅ سفارش #{oid} ثبت شد. پشتیبانی Avenor به‌زودی جواب می‌دهه.",reply_markup=main_kb(u.id))
    if aw and is_admin(u.id):
        ctx.user_data.pop("awaiting",None)
        if aw=="welcome": set_setting("welcome",msg); return await update.message.reply_text("✅ ذخیره شد.")
        if aw=="ban":
            if not msg.strip().isdigit(): return await update.message.reply_text("آی‌دی عددی بفرست.")
            tid=int(msg)
            with conn() as c:
                cur=c.execute("SELECT banned FROM users WHERE user_id=?",(tid,)).fetchone()
                if not cur: return await update.message.reply_text("کاربر پیدا نشد (هنوز /start نزده).")
                nv=0 if cur[0] else 1; c.execute("UPDATE users SET banned=? WHERE user_id=?",(nv,tid))
            return await update.message.reply_text(f"✅ {'بن شد' if nv else 'آن‌بن شد'}: {tid}")
        if aw=="broadcast":
            with conn() as c: ids=[r[0] for r in c.execute("SELECT user_id FROM users WHERE banned=0")]
            ok=0
            for i in ids:
                try: await ctx.bot.send_message(i,msg,parse_mode="HTML"); ok+=1; await asyncio.sleep(0.05)
                except Exception: pass
            return await update.message.reply_text(f"📢 ارسال شد به {ok}/{len(ids)} کاربر.")
    if msg in ("/start",): return await start(update,ctx)
    await update.message.reply_text("از منوی زیر انتخاب کن:",reply_markup=main_kb(u.id))

async def err(update,ctx): print("ERROR",ctx.error)

if __name__=="__main__":
    init()
    app=ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start",start)); app.add_handler(CommandHandler("stats",stats_cmd))
    app.add_handler(CallbackQueryHandler(btn)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,txt))
    app.add_error_handler(err)
    print("Avenor Studio Bot running...")
    _port=os.getenv("PORT")
    if _port:
        from http.server import BaseHTTPRequestHandler,HTTPServer
        from threading import Thread
        class _H(BaseHTTPRequestHandler):
            def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b"Avenor Bot OK")
            def log_message(self,*a): pass
        Thread(target=lambda: HTTPServer(("0.0.0.0",int(_port)),_H).serve_forever(),daemon=True).start()
    try:
        loop=asyncio.get_event_loop()
        if loop.is_closed(): raise RuntimeError
    except RuntimeError:
        loop=asyncio.new_event_loop(); asyncio.set_event_loop(loop)
    app.run_polling()
