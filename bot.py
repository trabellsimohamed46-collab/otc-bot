import os, telebot, yfinance as yf, pandas as pd, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from flask import Flask
from threading import Thread
from datetime import datetime, timedelta
import pytz, time
from io import BytesIO

TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)
@app.route('/')
def home(): return "Bot is alive! - Tunis Time Sync"

def run_flask():
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

TZ = pytz.timezone("Africa/Tunis")
USERS = set()
ALERTED = {}

def now_tunis():
    return datetime.now(TZ)

def get_rsi(close, period=14):
    delta = close.diff()
    gain = delta.where(delta > 0, 0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
    rs = gain / loss.replace(0, 0.00001)
    return 100 - (100 / (1 + rs))

def get_macd(close):
    e12 = close.ewm(span=12, adjust=False).mean()
    e26 = close.ewm(span=26, adjust=False).mean()
    macd = e12 - e26
    sig = macd.ewm(span=9, adjust=False).mean()
    return macd, sig

def analyze(symbol="EURUSD=X"):
    # 3 فريمات
    results = {}
    total_score = 0
    for tf, interval, period in [("M1","1m","1d"),("M5","5m","5d"),("M15","15m","5d")]:
        d = yf.download(symbol, period=period, interval=interval, progress=False)
        if d.empty: continue
        if isinstance(d.columns, pd.MultiIndex): d.columns = d.columns.get_level_values(0)
        close = d['Close']
        ema9 = close.ewm(span=9, adjust=False).mean()
        ema21 = close.ewm(span=21, adjust=False).mean()
        ema50 = close.ewm(span=50, adjust=False).mean()
        rsi = get_rsi(close)
        macd, macd_sig = get_macd(close)
        # Bollinger
        ma20 = close.rolling(20).mean()
        std = close.rolling(20).std()
        upper = ma20 + 2*std
        lower = ma20 - 2*std
        lp = float(close.iloc[-1]); e9=float(ema9.iloc[-1]); e21=float(ema21.iloc[-1]); e50=float(ema50.iloc[-1])
        lr = float(rsi.iloc[-1]) if not pd.isna(rsi.iloc[-1]) else 50.0
        lm = float(macd.iloc[-1]); lms = float(macd_sig.iloc[-1])
        up = float(upper.iloc[-1]); low = float(lower.iloc[-1])
        score = 0; direction = 0
        if e9 > e21: score+=15; direction+=1
        else: score+=15; direction-=1
        if e9 > e50: score+=10; direction+=1
        else: score+=10; direction-=1
        if 30 < lr < 70: score+=10
        if lr < 30: score+=15; direction+=1
        if lr > 70: score+=15; direction-=1
        if lm > lms: score+=15; direction+=1
        else: score+=15; direction-=1
        if lp < low: score+=10; direction+=1
        if lp > up: score+=10; direction-=1
        results[tf] = {"price":lp,"ema9":e9,"ema21":e21,"rsi":lr,"macd":lm,"macd_sig":lms,"dir":direction,"score":score,"close":close,"ema9_s":ema9,"ema21_s":ema21}
        total_score += direction
    return results, total_score

def build_signal():
    res, total = analyze()
    if not res or "M1" not in res: return None
    m1 = res["M1"]
    price = m1["price"]
    rsi = m1["rsi"]
    # نسبة النجاح من التوافق بين الفريمات
    agree = sum(1 for v in res.values() if (v["dir"]>0) == (total>0))
    success = 50 + agree*10 + min(20, abs(total)*5)
    success = max(45, min(92, success))
    if total >= 2:
        sig, emoji = "BUY", "🟢"
        strength = "قوية 💪💪" if success >= 75 else "متوسطة ⚠️"
    elif total <= -2:
        sig, emoji = "SELL", "🔴"
        strength = "قوية 💪💪" if success >= 75 else "متوسطة ⚠️"
    else:
        sig, emoji = "WAIT", "🟡"
        strength = "ضعيفة ⚠️"
        success = 45
    # مدة الصفقة
    if sig == "WAIT": duration_min, duration_txt = 0, "ما تدخلش ⛔"
    elif success >= 78: duration_min, duration_txt = 5, "5 دقايق"
    elif success >= 65: duration_min, duration_txt = 3, "3 دقايق"
    else: duration_min, duration_txt = 1, "1 دقيقة"
    now = now_tunis()
    # الدخول مع بداية الشمعة الجاية
    entry_time = (now + timedelta(minutes=1)).replace(second=0, microsecond=0)
    exit_time = entry_time + timedelta(minutes=duration_min) if duration_min else entry_time
    return {"res":res,"sig":sig,"emoji":emoji,"price":price,"rsi":rsi,"success":success,"strength":strength,"duration":duration_txt,"duration_min":duration_min,"entry":entry_time,"exit":exit_time,"now":now}

def make_chart(res):
    m1 = res["M1"]
    plt.figure(figsize=(10,5))
    plt.plot(m1["close"].values[-120:], label='Price', color='black', linewidth=1)
    plt.plot(m1["ema9_s"].values[-120:], label='EMA9', color='blue')
    plt.plot(m1["ema21_s"].values[-120:], label='EMA21', color='red')
    plt.legend(); plt.grid(True); plt.title("EUR/USD - M1 + EMA")
    buf = BytesIO(); plt.savefig(buf, format='png'); buf.seek(0); plt.close()
    return buf

@bot.message_handler(commands=['start'])
def start(m):
    USERS.add(m.chat.id)
    bot.reply_to(m, "🔥 بوت OTC PRO تونس 🇹🇳\n\n/start - البداية\n/signal - إشارة فورية\n/auto - تفعيل تنبيه الصفقات القوية قبل بـ 3 دقايق\n/stop - إيقاف التنبيهات\n\nالبوت يحلل M1 + M5 + M15 و يعطيك وقت الدخول و الخروج و نسبة النجاح.")

@bot.message_handler(commands=['signal'])
def signal_cmd(m):
    USERS.add(m.chat.id)
    bot.send_message(m.chat.id, "جاري تحليل 3 فريمات... ⏳")
    try:
        s = build_signal()
        if not s: bot.send_message(m.chat.id, "ما لقيتش بيانات، عاود بعد شوية"); return
        r = s["res"]
        txt = f"📊 EUR/USD - {s['emoji']} {s['sig']}\n\n"
        for tf in ["M1","M5","M15"]:
            if tf in r: txt += f"{tf}: RSI {r[tf]['rsi']:.1f} | EMA9 {r[tf]['ema9']:.5f} | EMA21 {r[tf]['ema21']:.5f}\n"
        txt += f"\n💰 السعر: {s['price']:.5f}\n"
        txt += f"💪 القوة: {s['strength']}\n"
        txt += f"🎯 نسبة النجاح: {s['success']}%\n"
        txt += f"⏱️ مدة الصفقة: {s['duration']}\n\n"
        if s['sig'] != "WAIT":
            txt += f"🟢 ادخل: {s['entry'].strftime('%H:%M:%S')}\n"
            txt += f"🔴 اخرج: {s['exit'].strftime('%H:%M:%S')}\n"
            txt += f"📅 اليوم: {s['entry'].strftime('%d/%m/%Y')}\n"
        else:
            txt += "⛔ ما تدخلش توا، استنى إشارة أقوى\n"
        txt += f"\n🕐 الآن (تونس): {s['now'].strftime('%H:%M:%S')}"
        bot.send_photo(m.chat.id, make_chart(r), caption=txt)
    except Exception as e:
        bot.send_message(m.chat.id, f"خطأ: {e}")

@bot.message_handler(commands=['auto'])
def auto(m):
    USERS.add(m.chat.id)
    bot.reply_to(m, "✅ التنبيهات مفعلة!\nباش نعلمك قبل بـ 3 دقايق كان جات صفقة قوية +75%")

@bot.message_handler(commands=['stop'])
def stop(m):
    USERS.discard(m.chat.id)
    bot.reply_to(m, "⛔ التنبيهات وقفت")

def alert_loop():
    while True:
        try:
            if USERS:
                s = build_signal()
                if s and s['sig'] != "WAIT" and s['success'] >= 75:
                    key = s['entry'].strftime("%H:%M") + s['sig']
                    if key not in ALERTED:
                        ALERTED[key] = True
                        # تنبيه قبل بـ 3 دقايق من الدخول
                        for uid in list(USERS):
                            try:
                                bot.send_message(uid, f"🚨 صفقة قوية جاية بعد 3 دقايق!\n\n📊 EUR/USD - {s['emoji']} {s['sig']}\n🎯 نسبة النجاح: {s['success']}%\n💰 السعر الآن: {s['price']:.5f}\n⏱️ مدة الصفقة: {s['duration']}\n🟢 ادخل: {s['entry'].strftime('%H:%M:%S')}\n🔴 اخرج: {s['exit'].strftime('%H:%M:%S')}\n\nجهز روحك! 🔥")
                            except: pass
            time.sleep(60)
        except:
            time.sleep(60)

Thread(target=run_flask, daemon=True).start()
Thread(target=alert_loop, daemon=True).start()
bot.infinity_polling()
