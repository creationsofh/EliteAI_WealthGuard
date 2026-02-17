# app_secure.py - Elite AI Wealth Guard v3 Secure Multi-User

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
from ta.momentum import RSIIndicator
from ta.trend import SMAIndicator
import json, os, base64
from cryptography.fernet import Fernet
import bcrypt

st.set_page_config(layout="wide", page_title="Elite AI Wealth Guard Secure")

st.title("💹 Elite AI Wealth Guard v3 – Secure Multi-User")

# -------------------------------
# Encryption Setup
# -------------------------------
# Environment variable for encryption key
if "ENCRYPT_KEY" not in os.environ:
    os.environ["ENCRYPT_KEY"] = Fernet.generate_key().decode()  # generate once
cipher = Fernet(os.environ["ENCRYPT_KEY"].encode())

# -------------------------------
# User Authentication
# -------------------------------
st.sidebar.header("Login / Register")
username = st.sidebar.text_input("Username")
password = st.sidebar.text_input("Password", type="password")

# Load or initialize encrypted users file
if os.path.exists("users_secure.json"):
    with open("users_secure.json","rb") as f:
        encrypted_data = f.read()
    try:
        decrypted_data = cipher.decrypt(encrypted_data)
        users_data = json.loads(decrypted_data)
    except:
        users_data = {}
else:
    users_data = {}

login_success=False

if st.sidebar.button("Login/Register"):
    if username in users_data:
        hashed = users_data[username]["password"].encode()
        if bcrypt.checkpw(password.encode(), hashed):
            st.sidebar.success("✅ Login successful")
            login_success=True
        else:
            st.sidebar.error("❌ Incorrect password")
    else:
        # Register new user
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
        users_data[username] = {
            "password": hashed.decode(),
            "portfolio": [],
            "capital": 50000,
            "core_percent": 60,
            "active_percent": 25,
            "telegram": {"bot":"", "chat_id":""}
        }
        login_success=True
        st.sidebar.success("✅ New user registered!")

# -------------------------------
# Helper functions
# -------------------------------
def save_users():
    data = json.dumps(users_data).encode()
    encrypted = cipher.encrypt(data)
    with open("users_secure.json","wb") as f:
        f.write(encrypted)

def send_telegram_alert(message):
    user_telegram = users_data[username]["telegram"]
    bot, chat_id = user_telegram.get("bot",""), user_telegram.get("chat_id","")
    if bot and chat_id:
        url = f"https://api.telegram.org/bot{bot}/sendMessage"
        payload={"chat_id":chat_id,"text":message}
        try: requests.post(url, data=payload)
        except: st.warning("Telegram alert failed. Check credentials.")

def halal_screen(stock):
    try:
        info = yf.Ticker(stock).info
        debt = info.get("totalDebt",0)
        market_cap = info.get("marketCap",1)
        sector = info.get("sector","")
        banned = ["Banks","Alcohol","Gambling","Insurance","Financial Services"]
        if sector in banned or debt/market_cap>0.33: return False
        return True
    except: return True

def dividend_projection(stock, allocation):
    try:
        ticker = yf.Ticker(stock)
        dividend = ticker.info.get("dividendRate",0)
        price = ticker.info.get("currentPrice",1)
        if dividend and price:
            yield_percent = dividend/price
            return round(yield_percent*100,2), round(allocation*yield_percent,2)
        return 0,0
    except: return 0,0

# -------------------------------
# Main Dashboard
# -------------------------------
if login_success:
    user_data = users_data[username]

    # Sidebar inputs
    st.sidebar.header("Portfolio Settings")
    capital = st.sidebar.number_input("Total Capital", value=user_data["capital"])
    core_percent = st.sidebar.slider("Core %", 40, 80, value=user_data["core_percent"])
    active_percent = st.sidebar.slider("Active %",10,40,value=user_data["active_percent"])
    protection_percent = 100-core_percent-active_percent

    st.sidebar.header("Telegram Alerts")
    BOT_TOKEN = st.sidebar.text_input("Bot Token", value=user_data["telegram"]["bot"])
    CHAT_ID = st.sidebar.text_input("Chat ID", value=user_data["telegram"]["chat_id"])

    # Portfolio table
    st.sidebar.header("Portfolio Input")
    portfolio_df = pd.DataFrame(user_data["portfolio"])
    if portfolio_df.empty: portfolio_df = pd.DataFrame(columns=["Stock","Allocation","Type"])
    st.sidebar.dataframe(portfolio_df, height=200)

    if st.sidebar.button("Save Updates"):
        # update user data
        users_data[username]["portfolio"] = portfolio_df.to_dict("records")
        users_data[username]["capital"]=capital
        users_data[username]["core_percent"]=core_percent
        users_data[username]["active_percent"]=active_percent
        users_data[username]["telegram"]["bot"]=BOT_TOKEN
        users_data[username]["telegram"]["chat_id"]=CHAT_ID
        save_users()
        st.success("✅ User data saved securely!")

    # Portfolio Overview
    st.header("💼 Portfolio Overview")
    results=[]
    total_value=0
    halal_count=0
    alloc_per_stock = capital / max(len(portfolio_df),1)

    for idx,row in portfolio_df.iterrows():
        stock=row["Stock"]
        allocation=row.get("Allocation",alloc_per_stock)
        try:
            data=yf.download(stock,period="3mo")
            price=data["Close"].iloc[-1]
            rsi=RSIIndicator(data["Close"],14).rsi().iloc[-1]
            score=50
            if rsi>55: score+=10
            if price>data["Close"].rolling(50).mean().iloc[-1]: score+=10
            is_halal = halal_screen(stock)
            if is_halal: halal_count+=1
            div_y, div_proj=dividend_projection(stock,allocation)
            total_value+=allocation
            results.append({
                "Stock":stock,
                "Price (₹)":round(price,2),
                "RSI":round(rsi,2),
                "Score":score,
                "Halal":"Yes" if is_halal else "No",
                "Div Yield %":div_y,
                "Projected Dividend (₹)":div_proj
            })
        except: continue

    df=pd.DataFrame(results)
    st.dataframe(df)
    halal_compliance = round((halal_count/max(len(portfolio_df),1))*100,2)
    st.metric("Halal Compliance %", halal_compliance)
    st.metric("Portfolio Total Value", total_value)
