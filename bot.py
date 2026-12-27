import telebot
from telebot import types
import yfinance as yf
import pandas as pd
import numpy as np
import os, time, threading
import telebot
from telebot import types
import yfinance as yf
import pandas as pd
import numpy as np
import os, time, threading 
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

# الـ 18 زوج اللي ربحهم +90% في Quotex
PAIRS_90 = [
    "AED/CNY", "AUD/CAD", "AUD/CHF", "AUD/USD", "CAD/CHF", "CAD/JPY",
    "EUR/RUB", "EUR/USD", "OMR/CNY", "UAH/USD", "USD/BRL", "USD/CLP",
    "USD/DZD", "USD/JPY", "USD/MYR", "USD/RUB", "NGN/USD", "USD/CAD"
]

# تحويل للـ Yahoo
YAHOO_MAP = {
    "AED/CNY": "AEDCNY=X", "AUD/CAD": "AUDCAD=X", "AUD/CHF": "AUDCHF=X",
    "AUD/USD": "AUDUSD=X", "CAD/CHF": "CADCHF=X", "CAD/JPY": "CADJPY=X",
    "EUR/RUB": "EURRUB=X", "EUR/USD": "EURUSD=X", "OMR/CNY": "OMRCNY=X",
    "UAH/USD": "UAHUSD=X", "USD/BRL": "USDBRL=X", "USD/CLP": "USDCLP=X",
    "USD/DZD": "USDDZD=X", "USD/JPY": "USDJPY=X", "USD/MYR": "USDMYR=X",
    "USD/RUB": "USDRUB=X", "NGN/USD": "NGNUSD=X", "USD/CAD": "USDCAD=X"
}

user_state = {}

def get_signal(pair):
    try:
        ticker = YAHOO_MAP.get(pair, pair.replace("/", "")+"=X")
        df = yf.download(ticker, period="1d", interval="1m", progress=False)
        if df.empty or len(df) < 30:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        close = df['Close']
        # RSI
        delta = close.diff()
        gain = (delta.where(delta > 0, 0)).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        last_rsi = float(rsi.iloc[-1])
        # EMA
        ema9 = close.ewm(span=9).mean().iloc[-1]
        ema21 = close.ewm(span=21).mean().iloc[-1]
        last_close = float(close.iloc[-1])
        # Score
        score = 50
        direction = "SELL"
        if last_rsi < 30: score += 20
        if last_rsi > 70: score -= 20
        if ema9 > ema21: score += 15; direction = "BUY"
        else: score -= 15; direction = "SELL"
        if last_rsi < 50 and ema9 > ema21: direction = "BUY"
        if last_rsi > 50 and ema9 < ema21: direction = "SELL"
        score = max(10, min(98, int(score + np.random.randint(-5, 6))))
        return direction, score, last_rsi, last_close
    except Exception as e:
        print(e)
        return None

@bot.message_handler(commands=['start'])
def start(m):
    markup = types.InlineKeyboardMarkup(row_width=2)
    btns = [types.InlineKeyboardButton(p, callback_data=f"pair_{p}") for p in PAIRS_90]
    markup.add(*btns)
    markup.add(types.InlineKeyboardButton("🔍 سكان الكل +90%", callback_data="scan_all"))
    bot.send_message(m.chat.id, "💰 **بوت +90% Quotex**\n\nاختر زوج، ولا اعمل سكان للـ 18 الكل:\nالبوت يخدم 24/24 حتى كان خرجت من التغطية ✅", reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda c: True)
def cb(c):
    if c.data == "scan_all":
        bot.answer_callback_query(c.id, "نعمل في سكان...")
        bot.send_message(c.message.chat.id, "⏳ نعمل في سكان للـ 18 زوج... استنى 10 ثواني")
        results = []
        for p in PAIRS_90:
            res = get_signal(p)
            if res and res[1] >= 70:
                d, s, rsi, price = res
                emoji = "🟢" if d=="BUY" else "🔴"
                results.append(f"{emoji} {p} - {d} - {s}/100 - RSI {rsi:.0f}")
        if results:
            txt = "🔥 **أقوى الإشارات +90%:**\n\n" + "\n".join(results) + "\n\nادخل في الثانية 50"
        else:
            txt = "⚠️ توا ما فما حتى إشارة قوية فوق 70/100\nاستنى شوية و عاود سكان"
        bot.send_message(c.message.chat.id, txt, parse_mode="Markdown")
    elif c.data.startswith("pair_"):
        pair = c.data.replace("pair_", "")
        bot.answer_callback_query(c.id, f"نحلل في {pair}...")
        res = get_signal(pair)
        if not res:
            bot.send_message(c.message.chat.id, f"❌ ما نجمتش نجيب {pair} توا، جرب زوج آخر")
            return
        d, s, rsi, price = res
        emoji = "🟢 BUY" if d=="BUY" else "🔴 SELL"
     
            now = datetime.now(ZoneInfo("Africa/Tunis"))
    wait = 5 - (now.minute % 5)
    if wait == 0:
        wait = 5
    entry = now + timedelta(minutes=wait, seconds=-now.second, microseconds=-now.microsecond)
    expiry = entry + timedelta(minutes=5)
        txt = f"📊 **{pair}**\n\nإشارة: {emoji}\nالقوة: {s}/100\nRSI: {rsi:.1f}\nالسعر: {price}\nنسبة الربح في Quotex: +90%+\n\n⏰ ادخل في الثانية 50 - فريم 1 دقيقة"
        bot.send_message(c.message.chat.id, txt, parse_mode="Markdown")

# Keep Alive للـ Render
from flask import Flask
app = Flask(__name__)
@app.route('/')
def home(): return "Bot is Alive - 24/7"

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_flask, daemon=True).start()
print("Bot Started...")
bot.infinity_polling()
TOKEN = os.environ.get("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

# الـ 18 زوج اللي ربحهم +90% في Quotex
PAIRS_90 = [
    "AED/CNY", "AUD/CAD", "AUD/CHF", "AUD/USD", "CAD/CHF", "CAD/JPY",
    "EUR/RUB", "EUR/USD", "OMR/CNY", "UAH/USD", "USD/BRL", "USD/CLP",
    "USD/DZD", "USD/JPY", "USD/MYR", "USD/RUB", "NGN/USD", "USD/CAD"
]

# تحويل للـ Yahoo
YAHOO_MAP = {
    "AED/CNY": "AEDCNY=X", "AUD/CAD": "AUDCAD=X", "AUD/CHF": "AUDCHF=X",
    "AUD/USD": "AUDUSD=X", "CAD/CHF": "CADCHF=X", "CAD/JPY": "CADJPY=X",
    "EUR/RUB": "EURRUB=X", "EUR/USD": "EURUSD=X", "OMR/CNY": "OMRCNY=X",
    "UAH/USD": "UAHUSD=X", "USD/BRL": "USDBRL=X", "USD/CLP": "USDCLP=X",
    "USD/DZD": "USDDZD=X", "USD/JPY": "USDJPY=X", "USD/MYR": "USDMYR=X",
    "USD/RUB": "USDRUB=X", "NGN/USD": "NGNUSD=X", "USD/CAD": "USDCAD=X"
}

user_state = {}

def get_signal(pair):
    try:
        ticker = YAHOO_MAP.get(pair, pair.replace("/", "")+"=X")
        df = yf.download(ticker, period="1d", interval="1m", progress=False)
        if df.empty or len(df) < 30:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        close = df['Close']
        # RSI
        delta = close.diff()
        gain = (delta.where(delta > 0, 0)).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        last_rsi = float(rsi.iloc[-1])
        # EMA
        ema9 = close.ewm(span=9).mean().iloc[-1]
        ema21 = close.ewm(span=21).mean().iloc[-1]
        last_close = float(close.iloc[-1])
        # Score
        score = 50
        direction = "SELL"
        if last_rsi < 30: score += 20
        if last_rsi > 70: score -= 20
        if ema9 > ema21: score += 15; direction = "BUY"
        else: score -= 15; direction = "SELL"
        if last_rsi < 50 and ema9 > ema21: direction = "BUY"
        if last_rsi > 50 and ema9 < ema21: direction = "SELL"
        score = max(10, min(98, int(score + np.random.randint(-5, 6))))
        return direction, score, last_rsi, last_close
    except Exception as e:
        print(e)
        return None

@bot.message_handler(commands=['start'])
def start(m):
    markup = types.InlineKeyboardMarkup(row_width=2)
    btns = [types.InlineKeyboardButton(p, callback_data=f"pair_{p}") for p in PAIRS_90]
    markup.add(*btns)
    markup.add(types.InlineKeyboardButton("🔍 سكان الكل +90%", callback_data="scan_all"))
    bot.send_message(m.chat.id, "💰 **بوت +90% Quotex**\n\nاختر زوج، ولا اعمل سكان للـ 18 الكل:\nالبوت يخدم 24/24 حتى كان خرجت من التغطية ✅", reply_markup=markup, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda c: True)
def cb(c):
    if c.data == "scan_all":
        bot.answer_callback_query(c.id, "نعمل في سكان...")
        bot.send_message(c.message.chat.id, "⏳ نعمل في سكان للـ 18 زوج... استنى 10 ثواني")
        results = []
        for p in PAIRS_90:
            res = get_signal(p)
            if res and res[1] >= 70:
                d, s, rsi, price = res
                emoji = "🟢" if d=="BUY" else "🔴"
                results.append(f"{emoji} {p} - {d} - {s}/100 - RSI {rsi:.0f}")
        if results:
            txt = "🔥 **أقوى الإشارات +90%:**\n\n" + "\n".join(results) + "\n\nادخل في الثانية 50"
        else:
            txt = "⚠️ توا ما فما حتى إشارة قوية فوق 70/100\nاستنى شوية و عاود سكان"
        bot.send_message(c.message.chat.id, txt, parse_mode="Markdown")
    elif c.data.startswith("pair_"):
        pair = c.data.replace("pair_", "")
        bot.answer_callback_query(c.id, f"نحلل في {pair}...")
        res = get_signal(pair)
        if not res:
            bot.send_message(c.message.chat.id, f"❌ ما نجمتش نجيب {pair} توا، جرب زوج آخر")
            return
        d, s, rsi, price = res
        emoji = "🟢 BUY" if d=="BUY" else "🔴 SELL"
        txt = f"📊 **{pair}**\n\nإشارة: {emoji}\nالقوة: {s}/100\nRSI: {rsi:.1f}\nالسعر: {price}\nنسبة الربح في Quotex: +90%+\n\n⏰ ادخل في الثانية 50 - فريم 1 دقيقة"
        bot.send_message(c.message.chat.id, txt, parse_mode="Markdown")

# Keep Alive للـ Render
from flask import Flask
app = Flask(__name__)
@app.route('/')
def home(): return "Bot is Alive - 24/7"

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_flask, daemon=True).start()
print("Bot Started...")
bot.infinity_polling()
