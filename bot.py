from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
def keep_alive():
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b"OK")
        def log_message(self,*a): pass
    HTTPServer(("0.0.0.0", int(__import__("os").environ.get("PORT",10000))), H).serve_forever()
threading.Thread(target=keep_alive, daemon=True).start() os, asyncio, requests, numpy as np, pandas as pd, yfinance as yf
from datetime import datetime, timedelta, timezone
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
TOKEN = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_TOKEN")
PAIRS = [("EURUSD","EUR/USD OTC",92),("GBPUSD","GBP/USD OTC",92),("USDJPY","USD/JPY OTC",91),("AUDUSD","AUD/USD OTC",91),("EURGBP","EUR/GBP OTC",90),("USDCHF","USD/CHF OTC",90),("NZDUSD","NZD/USD OTC",90),("EURJPY","EUR/JPY OTC",92),("GBPJPY","GBP/JPY OTC",92),("AUDJPY","AUD/JPY OTC",91),("EURAUD","EUR/AUD OTC",91),("USDCAD","USD/CAD OTC",90),("EURCAD","EUR/CAD OTC",90),("GBPCAD","GBP/CAD OTC",90),("AUDCAD","AUD/CAD OTC",90),("NZDJPY","NZD/JPY OTC",91),("EURNZD","EUR/NZD OTC",90),("GBPAUD","GBP/AUD OTC",91)]

def net_time():
    try:
        r = requests.get("http://worldtimeapi.org/api/timezone/Africa/Tunis", timeout=5)
        if r.status_code==200: return datetime.fromisoformat(r.json()["datetime"])
    except: pass
    return datetime.now(timezone.utc).astimezone()

def get_data(s, interval):
    try:
        df = yf.download(f"{s}=X", period="1d", interval=interval, progress=False, auto_adjust=True)
        if df.empty: return None
        if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
        return df
    except: return None

def analyze(sym, name, payout):
    res=[]
    for it in ["1m","5m","15m"]:
        df=get_data(sym,it)
        if df is None or len(df)<20: continue
        ma5=df["Close"].rolling(5).mean().iloc[-1]
        ma15=df["Close"].rolling(15).mean().iloc[-1]
        low=df["Low"].rolling(14).min(); high=df["High"].rolling(14).max()
        k=100*(df["Close"]-low)/(high-low)
        kval=k.iloc[-1]
        last_close=df["Close"].iloc[-1]
        last_low=df["Low"].tail(30).min(); last_high=df["High"].tail(30).max()
        zz="BOTTOM" if abs(last_close-last_low)<abs(last_close-last_high) else "TOP"
        price=last_close
        spread=abs(ma5-ma15)/price*100
        res.append({"ma5":ma5,"ma15":ma15,"k":kval,"zz":zz,"open":spread>0.03})
    if len(res)<3: return None
    up=sum(1 for r in res if r["ma5"]>r["ma15"]); down=sum(1 for r in res if r["ma5"]<r["ma15"])
    avg_k=np.mean([r["k"] for r in res]); zz_up=sum(1 for r in res if r["zz"]=="BOTTOM"); zz_down=sum(1 for r in res if r["zz"]=="TOP"); open_n=sum(1 for r in res if r["open"])
    score=0; direction=None; reason=[]
    if up>=2 and zz_up>=2 and avg_k<35:
        direction="CALL"; score+=70; reason.append("ZigZag قاع + MA5 قطع MA15 للفوق + Stochastic تحت 35")
    elif down>=2 and zz_down>=2 and avg_k>65:
        direction="PUT"; score+=70; reason.append("ZigZag قمة + MA5 قطع MA15 للوطا + Stochastic فوق 65")
    else:
        direction="CALL" if up>down else "PUT"; score=20+max(up,down)*5; reason.append("اشارة ضعيفة - الفتحة موش محلولة")
    if open_n>=2: score+=10; reason.append("الفتحة محلولة بالباهي")
    else: score-=10; reason.append("الفتحة مسكرة")
    if payout>=90: score+=10
    if up==3 or down==3: score+=5
    score=max(10,min(95,score))
    return {"name":name,"direction":direction,"score":score,"reason":reason,"payout":payout}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⭐ البوت النجمة ⭐\nZigZag + MA5/15 + Stochastic\nM3+M5+M15 | 18 سوق 90%+ | قبل 3 دقايق | غير محدود - يدوي\n\n/signal - اطلب صفقة\n/stop - ايقاف")

async def signal_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⭐ نمسح في 18 سوق...")
    nt=net_time(); entry=(nt+timedelta(minutes=3)).replace(second=0,microsecond=0); exit_t=entry+timedelta(minutes=3)
    best=[]
    for sym,name,pay in PAIRS:
        r=analyze(sym,name,pay)
        if r: best.append(r)
        await asyncio.sleep(0.05)
    best=sorted(best,key=lambda x:x["score"],reverse=True)[:5]
    if not best:
        await update.message.reply_text("ما فماش اشارة قوية توا"); return
    msg=f"⭐ البوت النجمة ⭐\n⏰ توا (شبكة): {nt.strftime('%H:%M:%S')}\n\n"
    for b in best:
        e="✅" if b["score"]>=75 else "⚠️" if b["score"]>=50 else "❌"
        a="⬆️ CALL - طلوع" if b["direction"]=="CALL" else "⬇️ PUT - هبوط"
        msg+=f"{e} {b['name']} - ربح {b['payout']}%\n{a} - نجاح {b['score']}%\nادخل: {entry.strftime('%H:%M:%S')} - اخرج: {exit_t.strftime('%H:%M:%S')}\nمدة 3 دقايق | مبلغ 5$ (2%)\nالسبب: {', '.join(b['reason'])}\n\n"
    msg+="💡 ادخل كان في 75% و فوق"
    await update.message.reply_text(msg)

async def stop_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⏹️ وقفت - ابعث /signal كي تحب صفقة")

if __name__=="__main__":
    app=ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("signal", signal_cmd))
    app.add_handler(CommandHandler("stop", stop_cmd))
    print("⭐ STAR BOT running...")
    app.run_polling()
