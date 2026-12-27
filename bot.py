import yfinance as yf
import pandas as pd
import requests
import os

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, data={"chat_id": CHAT_ID, "text": msg, "parse_mode": "Markdown"})

def get_data():
    df = yf.download("GC=F", period="5d", interval="15m", auto_adjust=True, progress=False)
    if df.empty:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.dropna()
    return df

def calc_adx(df, period=14):
    high = df['High']; low = df['Low']; close = df['Close']
    plus_dm = high.diff()
    minus_dm = low.diff() * -1
    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm < 0] = 0
    tr1 = high - low
    tr2 = abs(high - close.shift())
    tr3 = abs(low - close.shift())
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(period).mean()
    plus_di = 100 * (plus_dm.rolling(period).mean() / atr)
    minus_di = 100 * (minus_dm.rolling(period).mean() / atr)
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di)) * 100
    return dx.rolling(period).mean()

def main():
    df = get_data()
    if df is None or len(df) < 30:
        print("Sem dados")
        return
    df['ADX'] = calc_adx(df)
    low_min = df['Low'].rolling(5).min()
    high_max = df['High'].rolling(5).max()
    df['%K'] = 100 * ((df['Close'] - low_min) / (high_max - low_min))
    df['%D'] = df['%K'].rolling(3).mean()
    df = df.dropna()

    last = df.iloc[-1]
    prev = df.iloc[-2]
    price = float(last['Close'])
    adx = float(last['ADX'])
    k = float(last['%K'])
    d = float(last['%D'])
    prev_k = float(prev['%K'])
    prev_d = float(prev['%D'])

    print(f"Preço: {price:.2f} ADX: {adx:.2f} K: {k:.2f} D: {d:.2f}")

    # COMPRA - só cruzamento pra cima
    if prev_k < prev_d and k > d:
        send(f"🟢 *CRUZAMENTO - POSSÍVEL COMPRA XAUUSD*\nPreço: {price:.2f}\nStoch K: {k:.2f} cruzou pra CIMA de D: {d:.2f}\nADX: {adx:.2f} (analise no gráfico)\nTimeframe: M15")
    # VENDA - só cruzamento pra baixo
    elif prev_k > prev_d and k < d:
        send(f"🔴 *CRUZAMENTO - POSSÍVEL VENDA XAUUSD*\nPreço: {price:.2f}\nStoch K: {k:.2f} cruzou pra BAIXO de D: {d:.2f}\nADX: {adx:.2f} (analise no gráfico)\nTimeframe: M15")
    else:
        print("Sem cruzamento")

if __name__ == "__main__":
    main()
