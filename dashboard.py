import streamlit as st
import yfinance as yf
import pandas as pd
import pandas_ta as ta
import plotly.graph_objects as go
from datetime import datetime, timedelta

# --- PAGE CONFIG ---
st.set_page_config(page_title="Vanguard Pro Dashboard", layout="wide", page_icon="🌍")
st.title("🌍 Vanguard Decision Engine")

# --- CONFIGURATION ---
MY_FUND = "0P0000UGLG.L"   # Your Fund
BENCHMARK = "VWRL.L"       # Global Benchmark
MACRO_TICKERS = {
    "🇺🇸 S&P 500": "^GSPC",
    "🇬🇧 FTSE 100": "^FTSE",
    "🥇 Gold": "GC=F",
    "😨 VIX (Fear)": "^VIX"
}

# --- DATA LOADING ---
@st.cache_data
def get_data(ticker, period="2y"):
    try:
        data = yf.Ticker(ticker).history(period=period)
        return data
    except:
        return pd.DataFrame()

# --- SIDEBAR: GLOBAL MACRO CONTEXT ---
with st.sidebar:
    st.header("🌎 Global Context")
    st.write("Live market pulse:")
    
    for name, ticker in MACRO_TICKERS.items():
        macro_data = get_data(ticker, period="5d")
        if not macro_data.empty:
            latest = macro_data['Close'].iloc[-1]
            change = macro_data['Close'].iloc[-1] - macro_data['Close'].iloc[-2]
            pct = (change / macro_data['Close'].iloc[-2]) * 100
            
            color = "green" if change >= 0 else "red"
            st.metric(name, f"{latest:,.0f}", f"{pct:.2f}%")
        else:
            st.write(f"{name}: No Data")
            
    st.markdown("---")
    st.info("💡 **Tip:** If S&P 500 and FTSE are down, your fund drop is likely just market noise, not a specific fund failure.")

# --- MAIN DATA & CALCS ---
with st.spinner('Crunching the numbers...'):
    df = get_data(MY_FUND)
    bench = get_data(BENCHMARK)

    # Indicators
    df['RSI'] = ta.rsi(df['Close'], length=14)
    df['SMA_50'] = ta.sma(df['Close'], length=50)
    df['SMA_200'] = ta.sma(df['Close'], length=200)
    
    # Bollinger Bands
    bbands = ta.bbands(df['Close'], length=20, std=2)
    df = pd.concat([df, bbands], axis=1)
    bbu = [c for c in df.columns if c.startswith('BBU')][0]
    bbl = [c for c in df.columns if c.startswith('BBL')][0]

    # Streak Logic
    df['Change'] = df['Close'].diff()
    df['Direction'] = df['Change'].apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
    
    # Calculate Current Streak
    streak = 0
    last_dir = 0
    recent = df['Direction'].tail(20).values[::-1] # Check last 20 days reverse
    for d in recent:
        if d == 0: continue # Skip flat days
        if last_dir == 0: last_dir = d
        if d == last_dir: streak += d
        else: break

# --- DASHBOARD UI ---

# ROW 1: HEADLINES
c1, c2, c3, c4 = st.columns(4)
current_price = df['Close'].iloc[-1]
c1.metric("Fund Price", f"£{current_price:.2f}", f"{df['Change'].iloc[-1]:.2f}")

# Streak Display
streak_emoji = "🔥" if streak > 0 else "❄️"
c2.metric("Current Streak", f"{abs(streak)} Days", f"{'Up' if streak > 0 else 'Down'}", delta_color="off")

# RSI
rsi = df['RSI'].iloc[-1]
rsi_color = "normal"
if rsi > 70: rsi_color = "inverse" # Red
if rsi < 30: rsi_color = "normal"  # Green is usually good for RSI < 30 buy
c3.metric("RSI Strength", f"{rsi:.0f}", "Overbought > 70 | Oversold < 30")

# Drawdown
peak = df['Close'].cummax().iloc[-1]
dd = ((current_price - peak) / peak) * 100
c4.metric("Discount from Peak", f"{dd:.2f}%", "Good entry if < -10%")

st.markdown("---")

# ROW 2: MAIN CHART
st.subheader("📉 Price Action & Volatility")
fig = go.Figure()
fig.add_trace(go.Scatter(x=df.index, y=df['Close'], mode='lines', name='Price', line=dict(color='blue', width=2)))
fig.add_trace(go.Scatter(x=df.index, y=df[bbu], line=dict(width=0), showlegend=False))
fig.add_trace(go.Scatter(x=df.index, y=df[bbl], fill='tonexty', fillcolor='rgba(0,0,255,0.05)', line=dict(width=0), name='Volatility Band'))
fig.add_trace(go.Scatter(x=df.index, y=df['SMA_200'], line=dict(color='red', width=1), name='200-Day Trend'))
fig.update_layout(height=450, margin=dict(l=0, r=0, t=0, b=0))
st.plotly_chart(fig, use_container_width=True)

# ROW 3: DEEP DIVE STATS
c_left, c_right = st.columns([1,1])

with c_left:
    st.subheader("🔍 Streak Forensics")
    # Calculate historical streaks
    df['group'] = (df['Direction'] != df['Direction'].shift()).cumsum()
    streaks = df.groupby('group')['Direction'].agg(['sum', 'count', 'first'])
    
    max_win = streaks[streaks['first'] == 1]['count'].max()
    max_loss = streaks[streaks['first'] == -1]['count'].max()
    
    st.write(f"**Historical Context (Last 2 Years):**")
    st.write(f"- Longest Winning Streak: **{max_win} days**")
    st.write(f"- Longest Losing Streak: **{max_loss} days**")
    
    if abs(streak) >= 3:
        if streak < 0:
            st.warning(f"⚠️ We are in a {abs(streak)}-day slide. The longest slide in 2 years was {max_loss} days.")
        else:
            st.success(f"🚀 We are in a {streak}-day rally. The longest rally in 2 years was {max_win} days.")
    else:
        st.info("Market is currently chopping (no significant streak).")

with c_right:
    st.subheader("⚖️ vs. The World")
    # Compare last 30 days
    fund_ret = (df['Close'].iloc[-1] / df['Close'].iloc[-30] - 1) * 100
    bench_ret = (bench['Close'].iloc[-1] / bench['Close'].iloc[-30] - 1) * 100
    
    col_a, col_b = st.columns(2)
    col_a.metric("My Fund (30d)", f"{fund_ret:.2f}%")
    col_b.metric("Global Market (30d)", f"{bench_ret:.2f}%")
    
    if fund_ret > bench_ret:
        st.success("You are outperforming the global average! 🎉")
    else:
        st.write("You are trailing the global average slightly.")