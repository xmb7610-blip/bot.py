"""
📈 Stock Signal Telegram Bot — v7.0 (AI qo'shildi)
=====================================================
Yangiliklar:
  ✅ OpenAI GPT-4o-mini — aksiya tahlilini o'zbekcha tushuntiradi
  ✅ Foydalanuvchi istalgan savol berishi mumkin
  ✅ Musaffa.com + Akooda.com halollik
  ✅ Real vaqt narxlar
  ✅ Trendline + S/R + Breakout
  ✅ Faqat o'zbek tilida xabarlar

pip install requests schedule beautifulsoup4 lxml matplotlib numpy pillow openai
"""

import requests
import schedule
import time
import logging
import threading
import re
import io
import json
import numpy as np
from datetime import datetime, timedelta
from bs4 import BeautifulSoup

try:
    from openai import OpenAI
    OPENAI_OK = True
except ImportError:
    OPENAI_OK = False
    logging.warning("openai o'rnatilmagan: pip install openai")

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker
    MATPLOTLIB_OK = True
except ImportError:
    MATPLOTLIB_OK = False

logging.basicConfig(level=logging.INFO, format="%(asctime)s — %(message)s")

# ══════════════════════════════════════════════
#  🔧 SOZLAMALAR
# ══════════════════════════════════════════════

TELEGRAM_TOKEN  = "8644202231:AAGIgpy78-IDeLcKyjFiVMMn2WN7W9DeX7s"
TELEGRAM_CHAT_ID = "8644202231"
POLYGON_API_KEY = "r5Vx6piDI5BbdWk1S6pqmDwmbx2ENxzt"
OPENAI_API_KEY  = "sk-proj-SC1oE2l_NusdoN5_JWTMl9E12U3D3YiACC5WMJeWmuBEWED0uSsFP2cNCEExuga5UlyGfIkocaT3BlbkFJ5CMLRXsDsPYCh0oGPHAz46KR7TSUx4Ecin2a--NjsvK7LiFcB2pKETi5wMnrYLqn8K5CXb0ph8A"

MIN_VOLUME_USD = 1_000_000
MIN_CHANGE_PCT = 2.0
MAX_CHANGE_PCT = 15.0
MIN_MARKET_CAP = 2_000_000_000

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

WATCHLIST = [
    "AAPL","MSFT","NVDA","GOOGL","AMZN","META","TSLA","AVGO",
    "JPM","V","UNH","XOM","LLY","MA","JNJ","PG",
    "HD","MRK","ABBV","CVX","CRM","BAC","COST","NFLX",
    "AMD","ADBE","WMT","TMO","ACN","ORCL","MCD","QCOM",
    "DIS","TXN","INTC","INTU","AMGN","CAT","GS","HOOD",
    "PLTR","SOFI","COIN","SQ","SNAP","UBER","LYFT","RBLX",
    "PYPL","SHOP","CRWD","DDOG","NET","SNOW","ARM","SMCI",
    "MU","LRCX","AMAT","MRVL","F","GM","WFC","C","MS",
    "BLK","SCHW","AXP","NKE","SBUX","ABNB","PINS","TWLO",
]

# Foydalanuvchi suhbat tarixi (AI uchun)
user_history = {}

# ══════════════════════════════════════════════
#  🤖 OPENAI — AI tahlil va suhbat
# ══════════════════════════════════════════════

def ai_tahlil(ticker, price, details, tech, supports, resistances,
              trendline, breakouts, atr, halal):
    """AI aksiya tahlilini o'zbekcha tushuntiradi."""
    if not OPENAI_OK:
        return "⚠️ AI hozir mavjud emas."
    try:
        client = OpenAI(api_key=OPENAI_API_KEY)

        chg   = price.get("change_pct", 0)
        c     = price.get("price", 0)
        vol   = price.get("volume", 0) * c

        sup_str = ", ".join([f"${s}" for s in supports[:3]]) or "aniqlanmadi"
        res_str = ", ".join([f"${r}" for r in resistances[:3]]) or "aniqlanmadi"
        trend   = trendline["direction"] if trendline else "N/A"
        bo_str  = breakouts[0]["type"] if breakouts else "yo'q"
        h_str   = halal.get("final", "NOMA'LUM")

        prompt = f"""
Siz professional moliyaviy tahlilchisiz. Quyidagi aksiya ma'lumotlarini O'ZBEK TILIDA qisqa va aniq tushuntiring.

Aksiya: {ticker} — {details.get('name','')}
Sektor: {details.get('sector','')}
Joriy narx: ${c:.2f} ({chg:+.2f}%)
Hajm: ${vol/1e6:.1f} mln
ATR: ${atr}
RSI: {tech.get('rsi','N/A')}
SMA50: ${tech.get('sma50','N/A')}
SMA200: ${tech.get('sma200','N/A')}
Trend: {trend}
Support: {sup_str}
Resistance: {res_str}
Breakout: {bo_str}
Halollik: {h_str}

Quyidagilarni O'ZBEK TILIDA yozing (maksimal 200 so'z):
1. Aksiya hozirgi holati qanday?
2. Texnik jihatdan qanday ko'rinmoqda?
3. Tavsiya: sotib olish, sotish yoki kutish?
4. Halolligi haqida qisqa fikr

Javobni oddiy, tushunarli o'zbek tilida yozing. Emoji ishlating.
"""
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=400,
            temperature=0.7,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        logging.error(f"AI tahlil xato: {e}")
        return "⚠️ AI tahlil hozir mavjud emas."


def ai_savol(chat_id, savol):
    """Foydalanuvchi istalgan savol berishi — AI javob beradi."""
    if not OPENAI_OK:
        return "⚠️ AI hozir mavjud emas."
    try:
        client = OpenAI(api_key=OPENAI_API_KEY)

        # Suhbat tarixini saqlash
        if chat_id not in user_history:
            user_history[chat_id] = [
                {
                    "role": "system",
                    "content": (
                        "Siz professional moliyaviy maslahatchi va investitsiya bo'yicha "
                        "mutaxassissiz. Faqat O'ZBEK TILIDA javob bering. "
                        "Amerika fond bozori, aksiyalar, kripto, forex haqida bilimingiz bor. "
                        "Javoblar qisqa, aniq va foydali bo'lsin. Emoji ishlating. "
                        "Moliyaviy maslahat bermayman, faqat ma'lumot va tahlil beraman deb aytmang — "
                        "foydali ma'lumot bering. "
                        "Agar halollik haqida so'rashsa, islomiy moliya nuqtai nazaridan javob bering."
                    )
                }
            ]

        # Tarix 10 ta xabardan oshmasin (xotira tejash)
        if len(user_history[chat_id]) > 20:
            user_history[chat_id] = user_history[chat_id][:1] + user_history[chat_id][-10:]

        user_history[chat_id].append({"role": "user", "content": savol})

        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=user_history[chat_id],
            max_tokens=500,
            temperature=0.8,
        )
        javob = resp.choices[0].message.content.strip()
        user_history[chat_id].append({"role": "assistant", "content": javob})
        return javob

    except Exception as e:
        logging.error(f"AI savol xato: {e}")
        return "⚠️ AI hozir band. Keyinroq urinib ko'ring."


def ai_signal_tavsif(signals):
    """Avtomatik signal ro'yxatini AI qisqacha tushuntiradi."""
    if not OPENAI_OK or not signals:
        return ""
    try:
        client = OpenAI(api_key=OPENAI_API_KEY)
        top3   = signals[:3]
        info   = "\n".join([
            f"{s['ticker']}: ${s['narx']:.2f} ({s['chg']:+.1f}%), {s['trend']}, {s['sabab']}"
            for s in top3
        ])
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{
                "role": "user",
                "content": (
                    f"Quyidagi eng kuchli 3 ta aksiya signalini O'ZBEK TILIDA "
                    f"2-3 jumlada qisqacha tushuntiring:\n{info}\n"
                    f"Savdogar uchun eng muhim narsani aytib bering."
                )
            }],
            max_tokens=200,
            temperature=0.7,
        )
        return "\n\n🤖 <b>AI xulosasi:</b>\n" + resp.choices[0].message.content.strip()
    except Exception:
        return ""


# ══════════════════════════════════════════════
#  ☪️ HALOLLIK — Musaffa + Akooda
# ══════════════════════════════════════════════

def check_musaffa(ticker):
    url    = f"https://musaffa.com/stock/{ticker}"
    result = {"status": "NOMA'LUM", "url": url}
    try:
        r    = requests.get(url, headers=HEADERS, timeout=15)
        soup = BeautifulSoup(r.text, "lxml")
        text = soup.get_text().lower()
        if any(w in text for w in ["halal", "compliant", "permissible"]):
            result["status"] = "HALOL"
        elif any(w in text for w in ["haram", "not compliant", "impermissible", "prohibited"]):
            result["status"] = "HAROM"
        elif any(w in text for w in ["doubtful", "questionable"]):
            result["status"] = "SHUBHALI"
    except Exception as e:
        logging.warning(f"Musaffa xato ({ticker}): {e}")
    return result


def check_akooda(ticker):
    url    = f"https://akooda.co/stocks/{ticker}"
    result = {"status": "NOMA'LUM", "url": url}
    try:
        r    = requests.get(url, headers=HEADERS, timeout=15)
        text = BeautifulSoup(r.text, "lxml").get_text().lower()
        if any(w in text for w in ["halal", "compliant", "permissible", "passed"]):
            result["status"] = "HALOL"
        elif any(w in text for w in ["haram", "not compliant", "failed", "prohibited"]):
            result["status"] = "HAROM"
        elif any(w in text for w in ["doubtful", "questionable", "borderline"]):
            result["status"] = "SHUBHALI"
    except Exception as e:
        logging.warning(f"Akooda xato ({ticker}): {e}")
    return result


def get_halal_status(ticker):
    m = check_musaffa(ticker)
    time.sleep(2)
    a = check_akooda(ticker)
    ms, as_ = m["status"], a["status"]

    if ms == "HALOL" or as_ == "HALOL":
        if "HAROM" not in [ms, as_]:
            final = "HALOL"
        else:
            final = "HAROM"
    elif "HAROM" in [ms, as_]:
        final = "HAROM"
    elif "SHUBHALI" in [ms, as_]:
        final = "SHUBHALI"
    else:
        final = "NOMA'LUM"

    return {
        "final":       final,
        "musaffa":     ms,
        "akooda":      as_,
        "musaffa_url": m["url"],
        "akooda_url":  a["url"],
    }


def h_emoji(status):
    return {
        "HALOL":    "✅ HALOL",
        "HAROM":    "❌ HAROM",
        "SHUBHALI": "⚠️ SHUBHALI",
        "NOMA'LUM": "❓ NOMA'LUM",
    }.get(status, "❓")


# ══════════════════════════════════════════════
#  📡 POLYGON
# ══════════════════════════════════════════════

def get_price(ticker):
    url = (f"https://api.polygon.io/v2/snapshot/locale/us/markets/stocks/tickers/{ticker}"
           f"?apiKey={POLYGON_API_KEY}")
    try:
        r    = requests.get(url, timeout=10)
        data = r.json().get("ticker", {})
        day  = data.get("day", {})
        prev = data.get("prevDay", {})
        last = data.get("lastTrade", {})
        return {
            "price":      last.get("p") or day.get("c", 0),
            "open":       day.get("o", 0),
            "high":       day.get("h", 0),
            "low":        day.get("l", 0),
            "close":      day.get("c", 0),
            "volume":     day.get("v", 0),
            "vwap":       day.get("vw", 0),
            "prev_close": prev.get("c", 0),
            "change_pct": data.get("todaysChangePerc", 0),
        }
    except Exception as e:
        logging.warning(f"Narx xato ({ticker}): {e}")
    return None


def get_candles(ticker, days=90):
    end   = datetime.now().strftime("%Y-%m-%d")
    start = (datetime.now() - timedelta(days=days+30)).strftime("%Y-%m-%d")
    url   = (f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day"
             f"/{start}/{end}?adjusted=true&sort=asc&limit=150&apiKey={POLYGON_API_KEY}")
    try:
        r = requests.get(url, timeout=15)
        d = r.json().get("results", [])
        return d[-days:] if len(d) >= days else d
    except Exception:
        return []


def get_details(ticker):
    url = (f"https://api.polygon.io/v3/reference/tickers/{ticker}"
           f"?apiKey={POLYGON_API_KEY}")
    try:
        r   = requests.get(url, timeout=10)
        res = r.json().get("results", {})
        return {
            "name":        res.get("name", ticker),
            "sector":      res.get("sic_description", "N/A"),
            "market_cap":  res.get("market_cap", 0) or 0,
            "employees":   res.get("total_employees", 0) or 0,
            "description": (res.get("description") or "")[:350],
        }
    except Exception:
        return {"name": ticker, "sector": "N/A",
                "market_cap": 0, "employees": 0, "description": ""}


def get_technicals(ticker):
    result = {"rsi": None, "sma50": None, "sma200": None}
    for ind, win, key in [("rsi",14,"rsi"),("sma",50,"sma50"),("sma",200,"sma200")]:
        try:
            r = requests.get(
                f"https://api.polygon.io/v1/indicators/{ind}/{ticker}"
                f"?timespan=day&window={win}&series_type=close&limit=1"
                f"&apiKey={POLYGON_API_KEY}", timeout=10)
            vals = r.json().get("results", {}).get("values", [])
            if vals:
                result[key] = round(vals[0]["value"], 2)
        except Exception:
            pass
        time.sleep(13)
    return result


# ══════════════════════════════════════════════
#  📐 TEXNIK TAHLIL
# ══════════════════════════════════════════════

def calc_sr(candles):
    if len(candles) < 10: return [], []
    highs  = np.array([c["h"] for c in candles])
    lows   = np.array([c["l"] for c in candles])
    closes = np.array([c["c"] for c in candles])
    sups, ress = [], []
    for i in range(3, len(lows)-3):
        if lows[i] == min(lows[i-3:i+4]): sups.append(round(lows[i], 2))
    for i in range(3, len(highs)-3):
        if highs[i] == max(highs[i-3:i+4]): ress.append(round(highs[i], 2))
    def cluster(lvs, thr=0.02):
        if not lvs: return []
        lvs = sorted(set(lvs)); out = [lvs[0]]
        for lv in lvs[1:]:
            if abs(lv-out[-1])/out[-1] > thr: out.append(lv)
        return out
    cur = closes[-1]
    return (sorted([s for s in cluster(sups) if s < cur], reverse=True)[:4],
            sorted([r for r in cluster(ress) if r > cur])[:4])


def calc_trend(candles, lb=30):
    if len(candles) < lb: lb = len(candles)
    recent = candles[-lb:]
    x = np.arange(len(recent))
    closes = np.array([c["c"] for c in recent])
    slope, intercept = np.polyfit(x, closes, 1)
    if slope > closes[-1]*0.0003:   direction = "📈 Yuqoriga (Uptrend)"
    elif slope < -closes[-1]*0.0003: direction = "📉 Pastga (Downtrend)"
    else:                            direction = "➡️ Yon (Sideways)"
    return {"slope": slope, "intercept": intercept,
            "direction": direction, "lookback": lb}


def calc_atr(candles, period=14):
    if len(candles) < period+1: return 0
    trs = []
    for i in range(1, len(candles)):
        h, l, pc = candles[i]["h"], candles[i]["l"], candles[i-1]["c"]
        trs.append(max(h-l, abs(h-pc), abs(l-pc)))
    return round(np.mean(trs[-period:]), 2)


def detect_breakout(candles, sups, ress, price):
    if not candles or len(candles) < 5: return []
    cur = price.get("price", 0)
    vol = price.get("volume", 0)
    chg = price.get("change_pct", 0)
    avg_vol = np.mean([c["v"] for c in candles[-20:]]) if len(candles)>=20 else vol
    vol_ratio = vol/avg_vol if avg_vol > 0 else 1
    results = []

    for res in ress:
        dist = (cur-res)/res*100
        if 0 < dist < 3:
            score, omil = 2, [f"Resistance yorildi +{dist:.1f}%"]
            if vol_ratio > 1.5: score += 2; omil.append(f"Hajm {vol_ratio:.1f}x yuqori")
            if chg > 2:         score += 1; omil.append(f"O'sish +{chg:.1f}%")
            results.append({
                "type":    "⚡ RESISTANCE YORILDI",
                "level":   res, "score": score, "omillar": omil,
                "signal":  "🟢 KUCHLI SOTIB OL" if score>=4 else "🟡 EHTIYOT BILAN",
            })
        elif -1 < dist <= 0:
            results.append({
                "type": "🔔 Resistance ga yaqin", "level": res,
                "score": 1, "omillar": [f"${res} — kuzat"], "signal": "👀 KUZAT",
            })

    for sup in sups:
        dist = (sup-cur)/sup*100
        if 0 < dist < 3:
            score, omil = 2, [f"Support yorildi -{dist:.1f}%"]
            if vol_ratio > 1.5: score += 2; omil.append(f"Hajm {vol_ratio:.1f}x yuqori")
            if chg < -2:        score += 1; omil.append(f"Tushish {chg:.1f}%")
            results.append({
                "type":    "⚠️ SUPPORT YORILDI",
                "level":   sup, "score": score, "omillar": omil,
                "signal":  "🔴 KUCHLI SOT" if score>=4 else "🟡 EHTIYOT BO'L",
            })
        elif -1 < dist <= 0:
            results.append({
                "type": "🔔 Support ga yaqin", "level": sup,
                "score": 1, "omillar": [f"${sup} — kuzat"], "signal": "👀 KUZAT",
            })
    return results


# ══════════════════════════════════════════════
#  🎨 CHART
# ══════════════════════════════════════════════

def draw_chart(ticker, candles, sups, ress, price, trend, breakouts, atr):
    if not MATPLOTLIB_OK or len(candles) < 10: return None
    try:
        fig = plt.figure(figsize=(16, 10), facecolor="#0d1117")
        gs  = fig.add_gridspec(3, 1, height_ratios=[4,1,1], hspace=0.06)
        ax1 = fig.add_subplot(gs[0])
        ax2 = fig.add_subplot(gs[1], sharex=ax1)
        ax3 = fig.add_subplot(gs[2], sharex=ax1)
        for ax in [ax1,ax2,ax3]:
            ax.set_facecolor("#0d1117")
            ax.tick_params(colors="#8b949e", labelsize=7)
            ax.spines[:].set_color("#21262d")

        opens  = [c["o"] for c in candles]
        highs  = [c["h"] for c in candles]
        lows   = [c["l"] for c in candles]
        closes = [c["c"] for c in candles]
        vols   = [c["v"] for c in candles]

        for i in range(len(candles)):
            o,h,l,c_ = opens[i],highs[i],lows[i],closes[i]
            col = "#26a69a" if c_>=o else "#ef5350"
            ax1.bar(i, abs(c_-o) or 0.01, bottom=min(o,c_),
                    color=col, width=0.7, zorder=3, alpha=0.9)
            ax1.plot([i,i],[l,h], color=col, linewidth=0.8, zorder=2)

        if len(closes)>=20:
            sma20=np.convolve(closes,np.ones(20)/20,mode="valid")
            ax1.plot(range(19,len(closes)),sma20,color="#7986cb",linewidth=1.2,
                     label="SMA20",zorder=4,alpha=0.85)
        if len(closes)>=50:
            sma50=np.convolve(closes,np.ones(50)/50,mode="valid")
            ax1.plot(range(49,len(closes)),sma50,color="#ffb300",linewidth=1.2,
                     label="SMA50",zorder=4,alpha=0.85)

        if trend:
            lb = trend["lookback"]
            tx = np.arange(len(candles)-lb, len(candles))
            ty = trend["slope"]*np.arange(lb)+trend["intercept"]
            tc = ("#26a69a" if "Yuqoriga" in trend["direction"] else
                  "#ef5350" if "Pastga" in trend["direction"] else "#90a4ae")
            ax1.plot(tx,ty,color=tc,linewidth=2,linestyle="--",zorder=5,
                     label="Trend",alpha=0.9)
            fx = np.arange(len(candles),len(candles)+6)
            fy = trend["slope"]*np.arange(lb,lb+6)+trend["intercept"]
            ax1.plot(fx,fy,color=tc,linewidth=1.5,linestyle=":",zorder=5,alpha=0.45)

        for i,s in enumerate(sups[:4]):
            ax1.axhline(y=s,color="#26a69a",linewidth=1.2,linestyle="--",alpha=0.8,zorder=4)
            ax1.text(len(candles)+0.3,s,f" S{i+1} ${s:.2f}",
                     color="#26a69a",fontsize=7.5,va="center",fontweight="bold",zorder=6)
        for i,r in enumerate(ress[:4]):
            ax1.axhline(y=r,color="#ef5350",linewidth=1.2,linestyle="--",alpha=0.8,zorder=4)
            ax1.text(len(candles)+0.3,r,f" R{i+1} ${r:.2f}",
                     color="#ef5350",fontsize=7.5,va="center",fontweight="bold",zorder=6)

        if breakouts:
            for bo in breakouts:
                if "YORILDI" in bo["type"]:
                    col = "#26a69a" if "RESISTANCE" in bo["type"] else "#ef5350"
                    mk  = "^" if "RESISTANCE" in bo["type"] else "v"
                    ax1.scatter([len(candles)-1],[price.get("price",closes[-1])],
                                color=col,s=250,marker=mk,zorder=8)

        cur = price.get("price",closes[-1])
        ax1.axhline(y=cur,color="#f5a623",linewidth=1.8,linestyle="-",zorder=5)
        ax1.text(0,cur,f" ${cur:.2f}",color="#f5a623",fontsize=9.5,
                 fontweight="bold",va="bottom",zorder=7)
        chg = price.get("change_pct",0)
        ax1.set_title(
            f"{ticker}  |  ${cur:.2f}  ({chg:+.2f}%)  |  ATR: ${atr}",
            color="#26a69a" if chg>=0 else "#ef5350",
            fontsize=13,fontweight="bold",pad=10,loc="left"
        )
        ax1.legend(loc="upper left",fontsize=8,facecolor="#161b22",
                   labelcolor="white",framealpha=0.9,edgecolor="#30363d")
        ax1.set_xlim(-1,len(candles)+8)
        ax1.yaxis.set_label_position("right")
        ax1.yaxis.tick_right()

        avg_vol = np.mean(vols) if vols else 1
        for i,(o,c_,v) in enumerate(zip(opens,closes,vols)):
            col   = "#26a69a" if c_>=o else "#ef5350"
            alpha = min(1.0,0.35+0.65*v/(avg_vol*2))
            ax2.bar(i,v,color=col,width=0.7,alpha=alpha)
        ax2.axhline(y=avg_vol,color="#90a4ae",linewidth=0.8,linestyle="--",alpha=0.6)
        ax2.set_ylabel("Vol",color="#8b949e",fontsize=7)
        ax2.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda x,_: f"{x/1e6:.0f}M" if x>=1e6 else f"{x/1e3:.0f}K")
        )
        ax2.yaxis.set_label_position("right")
        ax2.yaxis.tick_right()

        if len(closes)>=28:
            deltas=np.diff(closes)
            gains=np.where(deltas>0,deltas,0); losses=np.where(deltas<0,-deltas,0)
            ag=np.convolve(gains,np.ones(14)/14,mode="valid")
            al=np.convolve(losses,np.ones(14)/14,mode="valid")
            rs=np.where(al!=0,ag/al,100); rsi=100-100/(1+rs)
            rx=range(14+13,len(closes))
            ax3.plot(list(rx),rsi,color="#ce93d8",linewidth=1.2,zorder=3)
            ax3.axhline(y=70,color="#ef5350",linewidth=0.7,linestyle="--",alpha=0.7)
            ax3.axhline(y=30,color="#26a69a",linewidth=0.7,linestyle="--",alpha=0.7)
            ax3.fill_between(list(rx),rsi,70,where=rsi>=70,alpha=0.12,color="#ef5350")
            ax3.fill_between(list(rx),rsi,30,where=rsi<=30,alpha=0.12,color="#26a69a")
            ax3.set_ylim(0,100)
            ax3.set_ylabel("RSI",color="#8b949e",fontsize=7)
            ax3.yaxis.set_label_position("right")
            ax3.yaxis.tick_right()

        plt.setp(ax1.get_xticklabels(),visible=False)
        plt.setp(ax2.get_xticklabels(),visible=False)
        fig.text(0.01,0.005,
                 f"📊 {ticker} | 90 kun | {datetime.now().strftime('%d.%m.%Y %H:%M')} | Stock Signal Bot v7.0",
                 color="#484f58",fontsize=7)

        buf = io.BytesIO()
        plt.savefig(buf,format="png",dpi=130,bbox_inches="tight",facecolor="#0d1117")
        buf.seek(0)
        plt.close(fig)
        return buf
    except Exception as e:
        logging.error(f"Chart xato: {e}")
        try: plt.close("all")
        except Exception: pass
        return None


# ══════════════════════════════════════════════
#  📺 TRADINGVIEW
# ══════════════════════════════════════════════

def get_tv(ticker):
    url = "https://scanner.tradingview.com/america/scan"
    payload = {
        "symbols": {"tickers": [f"NASDAQ:{ticker}",f"NYSE:{ticker}",f"AMEX:{ticker}"]},
        "columns": ["Recommend.All","Recommend.MA","Recommend.Other",
                    "RSI","MACD.macd","MACD.signal","ADX"]
    }
    result = {"rating":"N/A","ma":"N/A","osc":"N/A","rsi":"N/A","macd":"N/A","adx":"N/A"}
    try:
        r    = requests.post(url,json=payload,headers=HEADERS,timeout=12)
        data = r.json().get("data",[])
        if data:
            row = data[0].get("d",[])
            def lbl(v):
                if v is None: return "N/A"
                if v>=0.5:   return "💪 KUCHLI SOTIB OL"
                if v>=0.1:   return "🟢 SOTIB OL"
                if v>-0.1:   return "⚪ NEYTRAL"
                if v>-0.5:   return "🔴 SOT"
                return "💥 KUCHLI SOT"
            if len(row)>=5:
                result["rating"]=lbl(row[0]); result["ma"]=lbl(row[1])
                result["osc"]=lbl(row[2]); result["rsi"]=round(row[3],1) if row[3] else "N/A"
                if row[4] is not None and row[5] is not None:
                    result["macd"]="🟢 Yuqoriga" if row[4]>row[5] else "🔴 Pastga"
                if len(row)>6 and row[6]: result["adx"]=round(row[6],1)
    except Exception as e:
        logging.warning(f"TV xato ({ticker}): {e}")
    return result


# ══════════════════════════════════════════════
#  📊 YAHOO + FINVIZ
# ══════════════════════════════════════════════

def get_yahoo(ticker):
    result = {"pe":"N/A","eps":"N/A","div":"N/A","w52h":"N/A","w52l":"N/A","avg_vol":"N/A","beta":"N/A"}
    try:
        r    = requests.get(f"https://finance.yahoo.com/quote/{ticker}/",headers=HEADERS,timeout=15)
        soup = BeautifulSoup(r.text,"lxml")
        for field,key in [("PE_RATIO","pe"),("EPS_RATIO","eps"),
                          ("FIFTY_TWO_WK_HIGH","w52h"),("FIFTY_TWO_WK_LOW","w52l"),
                          ("AVERAGE_VOLUME_3MONTH","avg_vol"),("BETA_3Y","beta"),
                          ("DIVIDEND_AND_YIELD","div")]:
            el = soup.find("fin-streamer",{"data-field":field})
            if el: result[key]=el.get_text(strip=True)
    except Exception: pass
    return result


def get_finviz(ticker):
    result = {"industry":"N/A","country":"N/A","target":"N/A","recom":"N/A","news":[]}
    try:
        r    = requests.get(f"https://finviz.com/quote.ashx?t={ticker}",headers=HEADERS,timeout=15)
        soup = BeautifulSoup(r.text,"lxml")
        cells=soup.select("td.snapshot-td2"); labels=soup.select("td.snapshot-td2-cp")
        data = {l.get_text(strip=True):c.get_text(strip=True) for l,c in zip(labels,cells)}
        result.update({
            "industry":data.get("Industry","N/A"),"country":data.get("Country","N/A"),
            "target":data.get("Target Price","N/A"),"recom":data.get("Recom","N/A"),
        })
        for row in soup.select("table.fullview-news-outer tr")[:4]:
            a = row.find("a",class_="tab-link-news")
            if a: result["news"].append({"title":a.get_text(strip=True),"url":a.get("href","")})
    except Exception: pass
    return result


def get_news(ticker=None, count=6):
    url  = f"https://finance.yahoo.com/quote/{ticker}/news/" if ticker else "https://finance.yahoo.com/news/"
    news = []
    try:
        r    = requests.get(url,headers=HEADERS,timeout=15)
        soup = BeautifulSoup(r.text,"lxml")
        for art in soup.find_all("h3",limit=count*2):
            a = art.find("a")
            if a and len(a.get_text(strip=True))>15:
                title=a.get_text(strip=True); href=a.get("href","")
                if href and not href.startswith("http"):
                    href="https://finance.yahoo.com"+href
                news.append({"title":title,"url":href})
            if len(news)>=count: break
    except Exception: pass
    return news


# ══════════════════════════════════════════════
#  🚀 IPO
# ══════════════════════════════════════════════

def get_ipos():
    ipos = []
    try:
        r    = requests.get("https://api.nasdaq.com/api/ipo/calendar",headers=HEADERS,timeout=15)
        data = r.json().get("data",{})
        for ipo in data.get("upcoming",{}).get("upcomingTable",{}).get("rows",[])[:6]:
            ipos.append({
                "nomi":  ipo.get("companyName","N/A"),
                "ticker":ipo.get("proposedTickerSymbol","N/A"),
                "birja": ipo.get("proposedExchange","N/A"),
                "narx":  ipo.get("priceRangeLow","")+"–"+ipo.get("priceRangeHigh",""),
                "sana":  ipo.get("expectedPriceDate","N/A"),
                "holat": "Kutilmoqda",
            })
        for ipo in data.get("recent",{}).get("recentTable",{}).get("rows",[])[:4]:
            ipos.append({
                "nomi":      ipo.get("companyName","N/A"),
                "ticker":    ipo.get("proposedTickerSymbol","N/A"),
                "ipo_narxi": ipo.get("ipoPrice","N/A"),
                "hozir":     ipo.get("currentPrice","N/A"),
                "daromad":   ipo.get("pctChange","N/A"),
                "sana":      ipo.get("pricedDate","N/A"),
                "holat":     "Yangi",
            })
    except Exception as e:
        logging.warning(f"IPO xato: {e}")
    return ipos


def ipo_xabari(ipos):
    if not ipos: return "📋 IPO ma'lumotlari topilmadi."
    now   = datetime.now().strftime("%d.%m.%Y %H:%M")
    lines = ["━━━━━━━━━━━━━━━━━━━━",
             "🚀 <b>IPO YANGILIKLARI</b>",f"🕐 {now}","━━━━━━━━━━━━━━━━━━━━\n"]
    for ipo in ipos:
        if ipo["holat"]=="Kutilmoqda":
            lines.append(f"🗓 <b>{ipo['nomi']}</b> (<code>{ipo['ticker']}</code>)\n"
                         f"  🏦 {ipo['birja']} | 💰 ${ipo['narx']} | 📅 {ipo['sana']}\n")
        else:
            try: pct=float(str(ipo.get("daromad","0")).replace("%","").replace("+","") or 0)
            except Exception: pct=0
            emoji="🟢" if pct>=0 else "🔴"
            lines.append(f"{emoji} <b>{ipo['nomi']}</b> (<code>{ipo['ticker']}</code>)\n"
                         f"  💰 IPO: ${ipo.get('ipo_narxi','N/A')} → Hozir: ${ipo.get('hozir','N/A')}\n"
                         f"  📊 {ipo.get('daromad','N/A')}% | 📅 {ipo['sana']}\n")
    lines.append("\n<i>⚠️ Moliyaviy maslahat emas.</i>")
    return "\n".join(lines)


# ══════════════════════════════════════════════
#  📤 TELEGRAM
# ══════════════════════════════════════════════

def send_msg(text, chat_id=None, markup=None):
    cid    = chat_id or TELEGRAM_CHAT_ID
    url    = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    chunks = [text[i:i+4000] for i in range(0,len(text),4000)]
    for i,chunk in enumerate(chunks):
        payload = {"chat_id":cid,"text":chunk,"parse_mode":"HTML",
                   "disable_web_page_preview":True}
        if markup and i==len(chunks)-1:
            payload["reply_markup"]=json.dumps(markup)
        try:
            r=requests.post(url,json=payload,timeout=15)
            if r.status_code!=200:
                payload.pop("parse_mode",None)
                requests.post(url,json=payload,timeout=15)
        except Exception as e: logging.error(f"Xabar xatosi: {e}")
        time.sleep(0.4)


def send_photo(buf, caption, chat_id=None, markup=None):
    cid=chat_id or TELEGRAM_CHAT_ID
    url=f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto"
    try:
        files={"photo":("chart.png",buf,"image/png")}
        payload={"chat_id":cid,"caption":caption[:1024],"parse_mode":"HTML"}
        if markup: payload["reply_markup"]=json.dumps(markup)
        requests.post(url,data=payload,files=files,timeout=30)
    except Exception as e: logging.error(f"Rasm xatosi: {e}")


def asosiy_menu():
    return {"inline_keyboard":[
        [{"text":"📊 Signal","callback_data":"signal"},
         {"text":"☪️ Halol","callback_data":"halol"}],
        [{"text":"🚀 IPO","callback_data":"ipo"},
         {"text":"📰 Yangilik","callback_data":"yangilik"}],
        [{"text":"⚡ Breakout","callback_data":"breakout"}],
    ]}


def aksiya_menu(ticker):
    return {"inline_keyboard":[
        [{"text":"📺 TradingView","url":f"https://www.tradingview.com/chart/?symbol={ticker}"},
         {"text":"☪️ Musaffa","url":f"https://musaffa.com/stock/{ticker}"}],
        [{"text":"🔄 Yangilash","callback_data":f"yangi_{ticker}"},
         {"text":"📰 Yangiliklar","callback_data":f"xabar_{ticker}"}],
    ]}


# ══════════════════════════════════════════════
#  📋 TAHLIL XABARI
# ══════════════════════════════════════════════

def tahlil_xabari(ticker, price, details, tech, yahoo, finviz, tv,
                  sups, ress, halal, trend, breakouts, atr, ai_text):
    c   = price.get("price",0); o=price.get("open",0)
    h   = price.get("high",0);  l=price.get("low",0)
    v   = price.get("volume",0);vw=price.get("vwap",c)
    chg = price.get("change_pct",0)
    vol_usd = v*(c or 1); cap_b=details["market_cap"]/1e9
    rsi=tech.get("rsi"); sma50=tech.get("sma50"); sma200=tech.get("sma200")

    h_line = (f"  {h_emoji(halal['final'])}\n"
              f"  Musaffa: {h_emoji(halal['musaffa'])}\n"
              f"  Akooda:  {h_emoji(halal['akooda'])}\n"
              f"  🔗 <a href='{halal['musaffa_url']}'>Musaffa da ko'rish</a>")

    sup_str = " | ".join([f"${s}" for s in sups[:3]]) or "Aniqlanmadi"
    res_str = " | ".join([f"${r}" for r in ress[:3]]) or "Aniqlanmadi"

    bo_text = ""
    if breakouts:
        strong = [b for b in breakouts if b["score"]>=3]
        if strong:
            bo_text = "\n\n⚡ <b>BREAKOUT SIGNALI</b>\n"
            for bo in strong:
                bo_text += (f"  {bo['type']} — ${bo['level']}\n"
                            f"  {bo['signal']}\n"
                            f"  "+" | ".join(bo["omillar"])+"\n")

    desc = details.get("description","")
    now  = datetime.now().strftime("%d.%m.%Y %H:%M")

    ai_block = f"\n\n🤖 <b>AI tahlili (o'zbekcha)</b>\n{ai_text}" if ai_text else ""

    return (
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 <b>{ticker}</b> — {details['name']}\n"
        f"🏭 {details['sector']} | {finviz.get('industry','N/A')}\n"
        f"🌍 {finviz.get('country','N/A')} | 🕐 {now}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📝 <b>Kompaniya haqida</b>\n"
        f"<i>{desc[:280]}{'...' if len(desc)>280 else ''}</i>\n\n"
        f"💰 <b>Narx</b>\n"
        f"  💵 Joriy: <b>${c:.2f}</b>  ({chg:+.2f}%)\n"
        f"  Ochilish: ${o:.2f} | VWAP: ${vw:.2f}\n"
        f"  Yuqori: ${h:.2f} | Past: ${l:.2f}\n"
        f"  52 hafta: ${yahoo.get('w52h','N/A')} / ${yahoo.get('w52l','N/A')}\n\n"
        f"📦 <b>Hajm</b>\n"
        f"  Bugungi: <b>${vol_usd/1e6:.1f} mln</b> | O'rtacha: {yahoo.get('avg_vol','N/A')}\n\n"
        f"🏦 <b>Fundamental</b>\n"
        f"  Bozor kap: <b>${cap_b:.1f} mlrd</b>\n"
        f"  P/E: {yahoo.get('pe','N/A')} | EPS: {yahoo.get('eps','N/A')}\n"
        f"  Beta: {yahoo.get('beta','N/A')} | Div: {yahoo.get('div','N/A')}\n"
        f"  Xodimlar: {details['employees']:,}\n\n"
        f"📐 <b>Texnik tahlil</b>\n"
        f"  RSI(14): {rsi or 'N/A'} {'⚠️ Yuqori' if rsi and rsi>70 else '✅ Past' if rsi and rsi<30 else '✅ Normal'}\n"
        f"  SMA50: ${sma50 or 'N/A'} {'✅' if sma50 and c>sma50 else '⚠️'}\n"
        f"  SMA200: ${sma200 or 'N/A'} {'✅ Bull' if sma200 and c>sma200 else '⚠️ Bear'}\n"
        f"  ATR: ${atr} | Trend: {trend['direction'] if trend else 'N/A'}\n\n"
        f"📏 <b>Support & Resistance</b>\n"
        f"  🟢 Support:    {sup_str}\n"
        f"  🔴 Resistance: {res_str}\n"
        f"{bo_text}\n\n"
        f"📺 <b>TradingView</b>\n"
        f"  Umumiy: {tv.get('rating','N/A')} | MACD: {tv.get('macd','N/A')}\n\n"
        f"☪️ <b>Halollik holati</b>\n"
        f"{h_line}\n\n"
        f"🎯 <b>Yakuniy signal</b>\n"
        f"  {'🟢 SOTIB OL' if chg>=0 else '🔴 SOT'}\n"
        f"  Narx maqsadi: ${finviz.get('target','N/A')} | Analitik: {finviz.get('recom','N/A')}"
        f"{ai_block}\n\n"
        f"<i>⚠️ Moliyaviy maslahat emas.</i>"
    )


# ══════════════════════════════════════════════
#  🔍 QO'LDA TAHLIL
# ══════════════════════════════════════════════

def ticker_tahlil(ticker, chat_id):
    ticker = ticker.upper().strip()
    send_msg(
        f"🔍 <b>{ticker}</b> tahlil boshlanmoqda...\n"
        f"⏳ Polygon • TV • Yahoo • Finviz • Musaffa • AI",
        chat_id
    )

    price = get_price(ticker)
    if not price or price.get("price",0)==0:
        send_msg(f"❌ <b>{ticker}</b> topilmadi.", chat_id)
        return
    time.sleep(13)

    details   = get_details(ticker);    time.sleep(13)
    tech      = get_technicals(ticker); time.sleep(2)
    candles   = get_candles(ticker, days=90)
    sups, ress = calc_sr(candles)
    trend     = calc_trend(candles) if candles else None
    atr       = calc_atr(candles)
    breakouts = detect_breakout(candles, sups, ress, price)
    time.sleep(13)
    tv        = get_tv(ticker);    time.sleep(2)
    yahoo     = get_yahoo(ticker); time.sleep(2)
    finviz    = get_finviz(ticker);time.sleep(2)
    halal     = get_halal_status(ticker); time.sleep(2)

    # AI tahlil
    send_msg("🤖 AI tahlil qilinmoqda...", chat_id)
    ai_text = ai_tahlil(ticker, price, details, tech, sups, ress, trend, breakouts, atr, halal)

    # Chart
    chart = draw_chart(ticker, candles, sups, ress, price, trend, breakouts, atr)
    caption = (
        f"<b>{ticker}</b> — {details['name']}\n"
        f"💵 ${price.get('price',0):.2f}  ({price.get('change_pct',0):+.2f}%)\n"
        f"🟢 S: {' | '.join([f'${s}' for s in sups[:2]]) or 'N/A'}\n"
        f"🔴 R: {' | '.join([f'${r}' for r in ress[:2]]) or 'N/A'}\n"
        f"📈 {trend['direction'] if trend else 'N/A'} | ☪️ {h_emoji(halal['final'])}"
    )
    if chart:
        send_photo(chart, caption, chat_id, aksiya_menu(ticker))
    else:
        send_msg(f"📺 <a href='https://www.tradingview.com/chart/?symbol={ticker}'>TradingView — {ticker}</a>", chat_id)

    # Kuchli breakout
    if breakouts:
        for bo in breakouts:
            if bo["score"]>=4:
                send_msg(
                    f"⚡ <b>KUCHLI BREAKOUT!</b>\n\n"
                    f"📊 <b>{ticker}</b>\n"
                    f"  {bo['type']} — ${bo['level']}\n"
                    f"  {bo['signal']}\n\n✅ "
                    + " | ".join(bo["omillar"]),
                    chat_id
                )

    # To'liq tahlil
    text = tahlil_xabari(ticker, price, details, tech, yahoo, finviz, tv,
                         sups, ress, halal, trend, breakouts, atr, ai_text)
    send_msg(text, chat_id, aksiya_menu(ticker))

    # Yangiliklar
    all_news = finviz.get("news",[]) + get_news(ticker, count=3)
    if all_news:
        news_lines = [f"📰 <b>{ticker} YANGILIKLARI</b>\n"]
        for i,n in enumerate(all_news[:5],1):
            news_lines.append(f"{i}. <a href='{n.get('url','')}'>{n['title'][:70]}</a>\n")
        send_msg("\n".join(news_lines), chat_id)


# ══════════════════════════════════════════════
#  🤖 AVTOMATIK SKREENER
# ══════════════════════════════════════════════

def skreener(halol_only=False, breakout_only=False):
    tag = "HALOL " if halol_only else "BREAKOUT " if breakout_only else ""
    logging.info(f"🔍 {tag}Skreener...")
    signals = []

    for ticker in WATCHLIST:
        price = get_price(ticker)
        if not price or price.get("price",0)==0:
            time.sleep(13); continue

        chg     = price.get("change_pct",0)
        c       = price.get("price",0)
        vol_usd = price.get("volume",0)*c

        if vol_usd < MIN_VOLUME_USD:
            time.sleep(13); continue
        if not breakout_only and not (MIN_CHANGE_PCT<=abs(chg)<=MAX_CHANGE_PCT):
            time.sleep(13); continue

        details = get_details(ticker); time.sleep(13)
        if details["market_cap"] < MIN_MARKET_CAP: continue

        tv      = get_tv(ticker); time.sleep(2)
        candles = get_candles(ticker,days=60)
        sups, ress = calc_sr(candles)
        trend   = calc_trend(candles) if candles else None
        breakouts = detect_breakout(candles, sups, ress, price)
        time.sleep(13)

        if halol_only:
            halal = get_halal_status(ticker); time.sleep(2)
            if halal["final"]=="HAROM": continue

        if breakout_only and not breakouts: continue

        sabablar = []
        if abs(chg)>5:           sabablar.append("Kuchli harakat")
        if vol_usd>10_000_000:   sabablar.append("Yuqori hajm")
        if "SOTIB OL" in tv.get("rating",""): sabablar.append("TV: BUY")
        if breakouts:            sabablar.append(breakouts[0]["type"])
        if trend and "Yuqoriga" in trend["direction"]: sabablar.append("📈 Uptrend")

        signals.append({
            "ticker": ticker, "nomi": details["name"],
            "signal": "BUY" if chg>0 else "SELL",
            "narx":   c, "chg": chg, "vol_usd": vol_usd,
            "cap":    details["market_cap"],
            "tv":     tv.get("rating","N/A"),
            "trend":  trend["direction"] if trend else "N/A",
            "breakout": breakouts[0]["type"] if breakouts else "—",
            "sabab":  " | ".join(sabablar) or "Mezon bajarildi",
        })
        logging.info(f"  {ticker} {chg:+.1f}%")
        time.sleep(13)

    if signals:
        signals.sort(key=lambda x: abs(x["chg"]),reverse=True)
        now = datetime.now().strftime("%d.%m.%Y %H:%M")
        ai_xulosa = ai_signal_tavsif(signals)
        lines = [
            "━━━━━━━━━━━━━━━━━━━━",
            f"🤖 <b>AVTOMATIK {tag}SIGNAL</b>",
            f"🕐 {now}",
            f"Topilgan: <b>{len(signals)} ta aksiya</b>",
            "━━━━━━━━━━━━━━━━━━━━\n",
        ]
        for s in signals[:10]:
            emoji = "🟢" if s["signal"]=="BUY" else "🔴"
            amal  = "SOTIB OL" if s["signal"]=="BUY" else "SOT"
            cap_b = s["cap"]/1e9
            lines.append(
                f"{emoji} <b>{s['ticker']}</b> — {s['nomi']}\n"
                f"  💵 ${s['narx']:.2f}  ({s['chg']:+.1f}%)\n"
                f"  📦 ${s['vol_usd']/1e6:.1f} mln  🏦 ${cap_b:.1f} mlrd\n"
                f"  📈 {s['trend']} | ⚡ {s['breakout']}\n"
                f"  📺 {s['tv']}\n"
                f"  🎯 <b>{amal}</b> — {s['sabab']}\n"
            )
        if ai_xulosa:
            lines.append(ai_xulosa)
        lines.append("\n<i>⚠️ Moliyaviy maslahat emas.</i>")
        send_msg("\n".join(lines), markup=asosiy_menu())
    else:
        send_msg(f"📊 {tag}Hozir shart bajargan aksiya topilmadi.")


# ══════════════════════════════════════════════
#  👂 POLLING
# ══════════════════════════════════════════════

def polling():
    offset = None
    logging.info("👂 Xabarlar tinglanmoqda...")

    while True:
        try:
            r = requests.get(
                f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getUpdates",
                params={"timeout":30,"offset":offset,
                        "allowed_updates":["message","callback_query"]},
                timeout=35
            )
            updates = r.json().get("result",[])

            for upd in updates:
                offset = upd["update_id"]+1

                # Callback
                if "callback_query" in upd:
                    cb      = upd["callback_query"]
                    data    = cb.get("data","")
                    chat_id = str(cb["message"]["chat"]["id"])
                    requests.post(
                        f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/answerCallbackQuery",
                        json={"callback_query_id":cb["id"],"text":"⏳"},timeout=5
                    )
                    if data=="signal":
                        threading.Thread(target=skreener,daemon=True).start()
                    elif data=="halol":
                        send_msg("☪️ Halol aksiyalar tekshirilmoqda...",chat_id)
                        threading.Thread(target=lambda:skreener(halol_only=True),daemon=True).start()
                    elif data=="ipo":
                        send_msg("🚀 IPO yuklanmoqda...",chat_id)
                        threading.Thread(
                            target=lambda c=chat_id:send_msg(ipo_xabari(get_ipos()),c),daemon=True
                        ).start()
                    elif data=="yangilik":
                        send_msg("📰 Yangiliklar yuklanmoqda...",chat_id)
                        threading.Thread(
                            target=lambda c=chat_id:send_msg(
                                "<b>📰 MOLIYAVIY YANGILIKLAR</b>\n\n"+
                                "\n".join(f"• <a href='{n.get(\"url\",\"\")}\">{n['title'][:75]}</a>"
                                          for n in get_news(count=8)),c
                            ),daemon=True
                        ).start()
                    elif data=="breakout":
                        send_msg("⚡ Breakout tekshirilmoqda...",chat_id)
                        threading.Thread(target=lambda:skreener(breakout_only=True),daemon=True).start()
                    elif data.startswith("yangi_"):
                        tkr=data.replace("yangi_","")
                        threading.Thread(target=ticker_tahlil,args=(tkr,chat_id),daemon=True).start()
                    elif data.startswith("xabar_"):
                        tkr=data.replace("xabar_","")
                        threading.Thread(
                            target=lambda t=tkr,c=chat_id:send_msg(
                                f"<b>📰 {t} YANGILIKLARI</b>\n\n"+
                                "\n".join(f"• <a href='{n.get(\"url\",\"\")}\">{n['title'][:70]}</a>"
                                          for n in get_news(t,count=5)),c
                            ),daemon=True
                        ).start()
                    continue

                # Xabar
                msg     = upd.get("message",{})
                text    = msg.get("text","").strip()
                chat_id = str(msg.get("chat",{}).get("id",""))
                if not text or not chat_id: continue

                logging.info(f"📩 '{text}' — {chat_id}")

                if text in ("/start","/help"):
                    send_msg(
                        "━━━━━━━━━━━━━━━━━━━━\n"
                        "👋 <b>Stock Signal Bot v7.0</b>\n"
                        "🤖 AI • Polygon • TV • Yahoo • Musaffa\n"
                        "━━━━━━━━━━━━━━━━━━━━\n\n"
                        "📌 <b>Qanday ishlatish:</b>\n"
                        "  • Ticker yozing: <code>AAPL</code>, <code>NVDA</code>\n"
                        "  • Istalgan savol bering: <i>TSLA haqida nima deysiz?</i>\n"
                        "  • /signal — Signallar\n"
                        "  • /halol  — Halol aksiyalar\n"
                        "  • /ipo    — IPO yangiliklari\n\n"
                        "🤖 AI O'ZBEK TILIDA tushuntiradi\n"
                        "☪️ Musaffa.com + Akooda.com halollik\n"
                        "⚡ Breakout + Trendline signallari\n\n"
                        "⬇️ Tugmalar:",
                        chat_id, asosiy_menu()
                    )

                elif text=="/signal":
                    send_msg("🔍 Signal tekshirilmoqda...",chat_id)
                    threading.Thread(target=skreener,daemon=True).start()

                elif text in ("/halol","/halal"):
                    send_msg("☪️ Halol aksiyalar tekshirilmoqda...",chat_id)
                    threading.Thread(target=lambda:skreener(halol_only=True),daemon=True).start()

                elif text=="/ipo":
                    send_msg("🚀 IPO yuklanmoqda...",chat_id)
                    threading.Thread(
                        target=lambda c=chat_id:send_msg(ipo_xabari(get_ipos()),c),daemon=True
                    ).start()

                elif text in ("/yangilik","/news"):
                    send_msg("📰 Yangiliklar yuklanmoqda...",chat_id)
                    threading.Thread(
                        target=lambda c=chat_id:send_msg(
                            "<b>📰 MOLIYAVIY YANGILIKLAR</b>\n\n"+
                            "\n".join(f"• <a href='{n.get(\"url\",\"\")}\">{n['title'][:75]}</a>"
                                      for n in get_news(count=8)),c
                        ),daemon=True
                    ).start()

                elif text=="/breakout":
                    send_msg("⚡ Breakout tekshirilmoqda...",chat_id)
                    threading.Thread(target=lambda:skreener(breakout_only=True),daemon=True).start()

                elif text=="/ai":
                    send_msg(
                        "🤖 <b>AI bilan suhbat</b>\n\n"
                        "Istalgan savol bering:\n"
                        "  • <i>NVDA aksiyasi haqida nima deysiz?</i>\n"
                        "  • <i>Hozir qaysi aksiya yaxshi?</i>\n"
                        "  • <i>Halol aksiya nima?</i>\n"
                        "  • <i>P/E nisbati nima?</i>\n\n"
                        "Yoki shunchaki yozib yuboring!",
                        chat_id
                    )

                elif text.startswith("/"):
                    send_msg("❓ Noma'lum buyruq. /help yozing.",chat_id)

                elif re.match(r'^[A-Za-z]{1,6}$', text):
                    # Ticker tahlil
                    threading.Thread(
                        target=ticker_tahlil,args=(text,chat_id),daemon=True
                    ).start()

                else:
                    # Istalgan savol — AI javob beradi
                    send_msg("🤖 AI javob tayyorlanmoqda...", chat_id)
                    threading.Thread(
                        target=lambda t=text,c=chat_id: send_msg(
                            f"🤖 <b>AI javobi:</b>\n\n{ai_savol(c,t)}", c
                        ),
                        daemon=True
                    ).start()

        except Exception as e:
            logging.error(f"Polling xato: {e}")
            time.sleep(5)


# ══════════════════════════════════════════════
#  🚀 MAIN
# ══════════════════════════════════════════════

def main():
    logging.info("🤖 Stock Signal Bot v7.0 ishga tushdi")

    schedule.every(4).hours.do(skreener)
    schedule.every().day.at("09:35").do(skreener)
    schedule.every().day.at("16:05").do(skreener)
    schedule.every().day.at("08:00").do(
        lambda: send_msg(
            "<b>🌅 ERTALABKI YANGILIKLAR</b>\n\n"+
            "\n".join(f"• <a href='{n.get(\"url\",\"\")}\">{n['title'][:75]}</a>"
                      for n in get_news(count=6))
        )
    )

    threading.Thread(
        target=lambda:[( schedule.run_pending(),time.sleep(60)) for _ in iter(int,1)],
        daemon=True
    ).start()

    send_msg(
        "━━━━━━━━━━━━━━━━━━━━\n"
        "🤖 <b>Stock Signal Bot v7.0 ishga tushdi!</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"
        "✅ Real vaqt narxlar\n"
        "✅ 🤖 OpenAI GPT-4o-mini — O'zbek tilida tahlil\n"
        "✅ Istalgan savol — AI javob beradi\n"
        "✅ Musaffa.com + Akooda.com ☪️\n"
        "✅ Trendline + S/R + Breakout\n"
        "✅ TradingView + Yahoo + Finviz\n\n"
        "💡 <code>AAPL</code> yozing yoki savol bering!",
        markup=asosiy_menu()
    )

    polling()


if __name__ == "__main__":
    main()
