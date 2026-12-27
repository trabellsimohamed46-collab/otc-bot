import os, time, requests

TOKEN = os.getenv("BOT_TOKEN", "")
BASE = f"https://api.telegram.org/bot{TOKEN}"

def send(chat_id, text):
    try:
        requests.post(f"{BASE}/sendMessage", json={"chat_id": chat_id, "text": text}, timeout=15)
    except: pass

def get_price(symbol):
    try:
        ysym = symbol + "=X"
        r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ysym}?range=1d&interval=5m", headers={"User-Agent":"Mozilla/5.0"}, timeout=15).json()
        closes = r["chart"]["result"][0]["indicators"]["quote"][0]["close"]
        return [c for c in closes if c]
    except:
        return []

def rsi(closes, period=14):
    if len(closes) < period+1: return 50
    gains, losses = [], []
    for i in range(1, len(closes)):
        d = closes[i]-closes[i-1]
        gains.append(max(d,0)); losses.append(max(-d,0))
    avg_g = sum(gains[-period:])/period
    avg_l = sum(losses[-period:])/period
    if avg_l == 0: return 100
    rs = avg_g/avg_l
    return 100 - (100/(1+rs))

def analyze(pair, tf):
    pair = pair.upper().replace("/","").replace("-","")
    closes = get_price(pair)
    if len(closes) < 20:
        return f"❌ ما لقيتش سعر لـ {pair}\nجرّب: /signal EURUSD 1m"
    price = closes[-1]
    r = rsi(closes)
    sma = sum(closes[-20:])/20
    trend = "صاعد 📈" if price > sma else "هابط 📉"
    if r < 30:
        sig, conf = "BUY 🟢", 78
    elif r > 70:
        sig, conf = "SELL 🔴", 78
    elif price > sma:
        sig, conf = "BUY 🟢", 62
    else:
        sig, conf = "SELL 🔴", 62
    return f"📊 {pair} OTC - {tf}\n💰 السعر: {price:.5f}\n📈 RSI: {r:.1f}\n📉 الترند: {trend}\n\n✅ الإشارة: {sig}\n🎯 الثقة: {conf}%\n⚠️ تحليل فقط"

print("OTC Bot started...", flush=True)
offset = 0
while True:
    try:
        r = requests.get(f"{BASE}/getUpdates", params={"offset": offset, "timeout": 20}, timeout=30).json()
        for u in r.get("result", []):
            offset = u["update_id"]+1
            msg = u.get("message", {})
            text = msg.get("text","")
            chat = msg.get("chat",{}).get("id")
            if not text or not chat: continue
            if text.startswith("/start"):
                send(chat, "أهلا بيك 👋\n\nابعثلي:\n/signal EURUSD 1m\n\nو نعطيك BUY ولا SELL")
            elif text.startswith("/signal"):
                parts = text.split()
                pair = parts[1] if len(parts)>1 else "EURUSD"
                tf = parts[2] if len(parts)>2 else "1m"
                send(chat, "⏳ نحلل في السوق...")
                send(chat, analyze(pair, tf))
    except Exception as e:
        print("error", e, flush=True)
        time.sleep(5)
