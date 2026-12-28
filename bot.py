import yfinance as yf
import pandas as pd
import requests
import os

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    r = requests.post(url, data={"chat_id": CHAT_ID, "text": msg, "parse_mode": "Markdown"})
    print(f"TELEGRAM STATUS: {r.status_code} - {r.text[:300]}")
    print(f"TOKEN existe? {bool(TOKEN)} CHAT_ID: {CHAT_ID}")
def get_data():
    # Tenta primeiro o ouro à vista, igual tua corretora, se falhar usa o futuro
    for ticker in ["XAUUSD=X", "GC=F"]:
        try:
            df = yf.download(ticker, period="5d", interval="15m", auto_adjust=True, progress=False)
            if df is not None and not df.empty and len(df) > 30:
                print(f"Usando ticker: {ticker} - velas: {len(df)}")
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                return df.dropna()
        except Exception as e:
            print(f"Falha {ticker}: {e}")
    return None

def calc_adx_wilder(df, period=14):
    high = df['High']; low = df['Low']; close = df['Close']
    plus_dm = high.diff()
    minus_dm = -low.diff()
    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm < 0] = 0
    plus_dm[(plus_dm < minus_dm)] = 0
    minus_dm[(minus_dm < plus_dm)] = 0
    tr1 = high - low
    tr2 = abs(high - close.shift())
    tr3 = abs(low - close.shift())
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/period, adjust=False).mean()
    plus_di = 100 * (plus_dm.ewm(alpha=1/period, adjust=False).mean() / atr)
    minus_di = 100 * (minus_dm.ewm(alpha=1/period, adjust=False).mean() / atr)
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di)) * 100
    return dx.ewm(alpha=1/period, adjust=False).mean()

def main():
    df = get_data()
    if df is None or len(df) < 30:
        print("Sem dados")
        return
    df['ADX'] = calc_adx_wilder(df)
    low_min = df['Low'].rolling(5).min()
    high_max = df['High'].rolling(5).max()
    raw_k = 100 * ((df['Close'] - low_min) / (high_max - low_min))
    df['%K'] = raw_k.rolling(3).mean()
    df['%D'] = df['%K'].rolling(3).mean()
    df = df.dropna()

    # Mostra as últimas 3 velas FECHADAS pra tu conferir no log
    for i in range(-4, -1):
        row = df.iloc[i]
        print(f"Vela {df.index[i]} - Preço: {float(row['Close']):.2f} K: {float(row['%K']):.2f} D: {float(row['%D']):.2f}")

    # Procura cruzamento nas últimas 3 velas fechadas, não só na última
    # Assim não perde se o GitHub atrasar
    found = False
    # iloc[-2] é a última fechada, -4 é 3 velas atrás
    for idx in range(len(df)-4, len(df)-1):
        prev = df.iloc[idx-1]
        curr = df.iloc[idx]
        k = float(curr['%K']); d = float(curr['%D'])
        prev_k = float(prev['%K']); prev_d = float(prev['%D'])
        price = float(curr['Close']); adx = float(curr['ADX'])

        if prev_k < prev_d and k > d:
            send(f"🟢 *CRUZAMENTO - POSSÍVEL COMPRA XAUUSD*\nPreço: {price:.2f}\nStoch K: {k:.2f} cruzou pra CIMA de D: {d:.2f}\nADX: {adx:.2f}\nTimeframe: M15")
            print(f"ENVIADO COMPRA na vela {df.index[idx]}")
            found = True
            break
        elif prev_k > prev_d and k < d:
            send(f"🔴 *CRUZAMENTO - POSSÍVEL VENDA XAUUSD*\nPreço: {price:.2f}\nStoch K: {k:.2f} cruzou pra BAIXO de D: {d:.2f}\nADX: {adx:.2f}\nTimeframe: M15")
            print(f"ENVIADO VENDA na vela {df.index[idx]}")
            found = True
            break

    if not found:
        print("Sem cruzamento nas últimas 3 velas")

if __name__ == "__main__":
    main()
