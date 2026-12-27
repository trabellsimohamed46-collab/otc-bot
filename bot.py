import telebot
from telebot import types
import yfinance as yf
import pandas as pd
import numpy as np
import os, time, threading, io
from datetime import datetime
from flask import Flask
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

# --- سيرفر باش Render ما يرقدش ---
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is alive!"

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_flask, daemon=True).start()

PAIRS_90 = [
    "AED/CNY", "AUD/CAD", "AUD/CHF", "AUD/USD", "CAD/CHF", "CAD/JPY",
    "EUR/RUB", "EUR/USD", "OMR/CNY", "UAH/USD", "USD/BRL", "USD/CLP",
    "USD/DZD", "USD/JPY", "USD/MYR", "USD/RUB", "NGN/USD", "USD/CAD"
]

YAHOO_MAP = {
    "AED/CNY": "AEDCNY=X", "AUD/CAD": "AUDCAD=X", "AUD/CHF": "AUDCHF=X",
    "AUD/USD": "AUDUSD=X", "CAD/CHF": "CADCHF=X", "CAD/JPY": "CADJPY=X",
    "EUR/RUB": "EURRUB=X", "EUR/USD": "EURUSD=X", "OMR/CNY": "OMRCNY=X",
    "UAH/USD": "UAHUSD=X", "USD/BRL": "USDBRL=X", "USD/CLP": "USDCLP=X",
    "USD/DZD": "USDDZD=X", "USD/JPY": "USDJPY=X", "USD/MYR": "USDMYR=X",
    "USD/RUB": "USDRUB=X", "NGN/USD": "NGNUSD=X", "USD/CAD": "USDCAD=X"
}

subscribed = set()
stats = {"win": 0, "loss": 0, "total": 0}
last_alert = {}

def get_data(pair):
    try:
        ticker = YAHOO_MAP.get(pair, pair.replace("/", "")+"=X")
        df = yf.download(ticker, period="1d", interval="1m", progress=False)
        if df.empty or len(df) < 30:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df
    except Exception as e:
        print(e)
        return None

def get_signal(pair):
    df = get_data(pair)
    if df is None:
        return None
    close = df['Close']
    delta = close.diff()
    gain = (delta.where(delta > 0, 0)).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    last_rsi = float(rsi.iloc[-1])
    ema9 = close.ewm(span=9).mean().iloc[-1]
    ema21 = close.ewm(span=21).mean().iloc[-1]
    last_close = float(close.iloc[-1])
    score = 50
    direction = "SELL"
    if last_rsi < 30: score += 20
    if last_rsi > 70: score -= 20
    if ema9 > ema21: score += 15; direction = "BUY"
    else: score -= 15; direction = "SELL"
    if last_rsi < 50 and ema9 > ema21: direction = "BUY"
    if last_rsi > 50 and ema9 < ema21: direction = "SELL"
    score = max(10, min(98, int(score + np.random.randint(-5, 6))))
    return direction, score, last_rsi, last_close, df

def make_chart(pair, df):
    try:
        close = df['Close']
        ema9 = close.ewm(span=9).mean()
        ema21 = close.ewm(span=21).mean()
        plt.figure(figsize=(6,3))
        plt.plot(close.values[-60:], label='Price', color='black', linewidth=1.2)
        plt.plot(ema9.values[-60:], label='EMA9', color='green', linewidth=1)
        plt.plot(ema21.values[-60:], label='EMA21', color='red', linewidth=1)
        plt.title(pair)
        plt.legend(fontsize=8)
        plt.grid(alpha=0.3)
        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        plt.close()
        buf.seek(0)
        return buf
    except Exception as e:
        print(e)
        return None

def send_signal(chat_id, pair, res):
    d, s, rsi, price, df = res
    emoji = "🟢" if d=="BUY" else "🔴"
    strength = "قوية 🔥" if s >= 70 else "متوسطة ⚠️" if s >= 55 else "ضعيفة"
    txt = f"{emoji} **{pair} - {d}**\n\n💪 القوة: {s}/100 - {strength}\n📊 RSI: {rsi:.0f}\n💵 السعر: {price:.5f}\n\nادخل في الثانية 50"
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("✅ ربحت", callback_data="win"),
        types.InlineKeyboardButton("❌ خسرت", callback_data="loss")
    )
    chart = make_chart(pair, df)
    if chart:
        bot.send_photo(chat_id, chart, caption=txt, reply_markup=markup, parse_mode="Markdown")
    else:
        bot.send_message(chat_id, txt, reply_markup=markup, parse_mode="Markdown")

@bot.message_handler(commands=['start'])
def start(m):
    subscribed.add(m.chat.id)
    markup = types.InlineKeyboardMarkup(row_width=2)
    btns = [types.InlineKeyboardButton(p, callback_data=f"pair_{p}") for p in PAIRS_90]
    markup.add(*btns)
    markup.add(types.InlineKeyboardButton("🔍 سكان الكل +90%", callback_data="scan_all"))
    markup.add(types.InlineKeyboardButton("🔔 تفعيل التنبيه الأوتوماتيك", callback_data="auto_on"))
    markup.add(types.InlineKeyboardButton("📊 نسبتي", callback_data="my_stats"))
    bot.send_message(m.chat.id, "💰 **بوت +90% Quotex - النسخة الجديدة**\n\nاختر زوج، ولا اعمل سكان للـ 18 الكل:\n✅ تنبيه أوتوماتيك كل 5 دق\n✅ نسبة نجاحك\n✅ صورة الشارت مع كل إشارة\n✅ يخدم 24/24 حتى كان خرجت من الريزو", reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda c: True)
def cb(c):
    if c.data == "scan_all":
        bot.answer_callback_query(c.id, "نعمل في سكان...")
        bot.send_message(c.message.chat.id, "⏳ نعمل في سكان للـ 18 زوج... استنى 10 ثواني")
        results = []
        for p in PAIRS_90:
            res = get_signal(p)
            if res and res[1] >= 70:
                d, s, rsi, price, _ = res
                emoji = "🟢" if d=="BUY" else "🔴"
                results.append(f"{emoji} {p} - {d} - {s}/100 - RSI {rsi:.0f}")
        if results:
            txt = "🔥 **أقوى الإشارات +90%:**\n\n" + "\n".join(results) + "\n\nادخل في الثانية 50"
        else:
            txt = "⚠️ توا ما فما حتى إشارة قوية فوق 70/100\nاستنى شوية و عاود سكان"
        bot.send_message(c.message.chat.id, txt, parse_mode="Markdown")
    elif c.data == "auto_on":
        subscribed.add(c.message.chat.id)
        bot.answer_callback_query(c.id, "تم التفعيل!")
        bot.send_message(c.message.chat.id, "🔔 **تم تفعيل التنبيه الأوتوماتيك**\n\nكل 5 دقايق البوت يعمل سكان وحدو، و كي يلقى إشارة قوية فوق 75 يبعثهالك وحدو حتى كان تليفونك مسكر.")
    elif c.data == "my_stats":
        total = stats["total"]
        win = stats["win"]
        rate = (win/total*100) if total > 0 else 0
        bot.send_message(c.message.chat.id, f"📊 **نسبتك:**\n\n✅ ربح: {win}\n❌ خسارة: {stats['loss']}\n📈 المجموع: {total}\n🏆 نسبة النجاح: {rate:.0f}%")
    elif c.data == "win":
        stats["win"] += 1; stats["total"] += 1
        bot.answer_callback_query(c.id, "مبروك! سجلتها ربح ✅")
    elif c.data == "loss":
        stats["loss"] += 1; stats["total"] += 1
        bot.answer_callback_query(c.id, "سجلتها خسارة، الجاية خير ❌")
    elif c.data.startswith("pair_"):
        pair = c.data.replace("pair_", "")
        bot.answer_callback_query(c.id, f"نجيب في {pair}...")
        res = get_signal(pair)
        if res:
            send_signal(c.message.chat.id, pair, res)
        else:
            bot.send_message(c.message.chat.id, "⚠️ ما نجمتش نجيب بيانات الزوج هذا، جرب زوج آخر")

def auto_scan():
    while True:
        try:
            time.sleep(300)
            if not subscribed:
                continue
            for p in PAIRS_90:
                res = get_signal(p)
                if res and res[1] >= 75:
                    now = datetime.now()
                    if p in last_alert and (now - last_alert[p]).seconds < 900:
                        continue
                    last_alert[p] = now
                    for chat_id in list(subscribed):
                        try:
                            bot.send_message(chat_id, f"🔔 **تنبيه أوتوماتيك!**")
                            send_signal(chat_id, p, res)
                        except Exception as e:
                            print(e)
        except Exception as e:
            print("auto error", e)
            time.sleep(60)

threading.Thread(target=auto_scan, daemon=True).start()

print("Bot started...")
bot.infinity_polling(skip_pending=True, timeout=60, long_polling_timeout=60)
