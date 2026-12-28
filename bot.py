from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
import os
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

def keep():
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        def log_message(self,*a):
            pass
    p=int(os.environ.get("PORT",10000))
    HTTPServer(("0.0.0.0",p),H).serve_forever()
threading.Thread(target=keep,daemon=True).start()

TOKEN=os.getenv("BOT_TOKEN")
PAIRS=["EUR/USD","GBP/USD","USD/JPY","AUD/USD"]
MAP={"EUR/USD":"EURUSD=X","GBP/USD":"GBPUSD=X","USD/JPY":"USDJPY=X","AUD/USD":"AUDUSD=X"}

def get_sig(pair):
    try:
        df=yf.download(MAP[pair],period="1d",interval="1m",progress=False)
        if df is None or len(df)<30:
            return None
        if hasattr(df.columns,"get_level_values"):
            try:
                df.columns=df.columns.get_level_values(0)
            except:
                pass
        c=df["Close"]
        e9=c.ewm(span=9).mean().iloc[-1]
        e21=c.ewm(span=21).mean().iloc[-1]
        price=float(c.iloc[-1])
        up=c.diff().clip(lower=0).rolling(14).mean().iloc[-1]
        dn=c.diff().clip(upper=0).abs().rolling(14).mean().iloc[-1]
        rs=100-(100/(1+up/(dn+0.0001)))
        if e9>e21:
            d="BUY"
            cf=90
        else:
            d="SELL"
            cf=90
        return d,cf,price
    except Exception as e:
        print(e)
        return None

async def start(u,c):
    await u.message.reply_text("STAR BOT\nاكتب /signal")

async def signal(u,c):
    await u.message.reply_text("نحلل...")
    best=None
    for pair in PAIRS:
        r=get_sig(pair)
        if r:
            d,cf,price=r
            if best is None or cf>best[1]:
                best=(pair,cf,d,price)
    if not best:
        await u.message.reply_text("مافما صفقة توا")
        return
    pair,cf,d,price=best
    now=datetime.now()
    en=now+timedelta(minutes=1)
    ex=en+timedelta(minutes=3)
    m="STAR BOT\n\n"
    m+=f"Pair: {pair}\n"
    m+=f"Dir: {d}\n"
    m+=f"Conf: {cf}%\n"
    m+=f"Price: {price:.5f}\n"
    m+=f"Enter: {en.strftime('%H:%M:%S')}\n"
    m+=f"Exit: {ex.strftime('%H:%M:%S')}\n"
    m+="Dur: 3 min"
    await u.message.reply_text(m)

def main():
    print("STAR BOT running...")
    app=ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start",start))
    app.add_handler(CommandHandler("signal",signal))
    app.run_polling()

if __name__=="__main__":
    main()
