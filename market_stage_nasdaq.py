import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta

# ============ 下載 QQQ 數據 ============
end_date = datetime.now()
start_date = end_date - timedelta(days=365*2)

print("下載 QQQ (NASDAQ 100) 數據中...")
qqq = yf.download('QQQ', start=start_date, end=end_date, auto_adjust=True)
if isinstance(qqq.columns, pd.MultiIndex):
    qqq.columns = qqq.columns.droplevel(1)

# ============ 計算指標 ============
qqq['SMA50'] = qqq['Close'].rolling(50).mean()
qqq['SMA150'] = qqq['Close'].rolling(150).mean()
qqq['SMA200'] = qqq['Close'].rolling(200).mean()

last = qqq.iloc[-1]
prev50 = qqq['SMA50'].iloc[-2] if len(qqq) > 51 else last['SMA50']
prev150 = qqq['SMA150'].iloc[-2] if len(qqq) > 151 else last['SMA150']
prev200 = qqq['SMA200'].iloc[-2] if len(qqq) > 201 else last['SMA200']

price = last['Close']
sma50 = last['SMA50']
sma150 = last['SMA150']
sma200 = last['SMA200']

high_52w = qqq['High'].rolling(252).max().iloc[-1]
low_52w = qqq['Low'].rolling(252).min().iloc[-1]

# ============ Minervini 趨勢模板檢查 ============
checks = {
    '價格 > SMA50': price > sma50,
    'SMA50 > SMA150': sma50 > sma150,
    'SMA50 > SMA200': sma50 > sma200,
    'SMA150 > SMA200': sma150 > sma200,
    'SMA50 向上': sma50 > prev50,
    'SMA150 向上': sma150 > prev150,
    'SMA200 向上': sma200 > prev200,
    '價格 > 52週低點 +30%': price > low_52w * 1.30,
    '價格在52週高點 -25%內': price > high_52w * 0.75,
}

print("\n" + "="*60)
print("📊 NASDAQ 100 (QQQ) 市場階段診斷")
print(f"日期: {qqq.index[-1].strftime('%Y-%m-%d')}")
print(f"價格: ${price:.2f}")
print(f"SMA50: ${sma50:.2f} | SMA150: ${sma150:.2f} | SMA200: ${sma200:.2f}")
print(f"52週高點: ${high_52w:.2f} | 52週低點: ${low_52w:.2f}")
print("="*60)

print("\n🔍 Minervini 趨勢模板檢查:")
print("-"*40)
passed = 0
failed = []
for check, result in checks.items():
    status = "✅" if result else "❌"
    print(f"  {status}  {check}")
    if result:
        passed += 1
    else:
        failed.append(check)

print(f"\n通過: {passed}/9")

# ============ 判斷市場階段 ============
print("\n" + "="*60)
print("📈 市場階段判斷:")
print("="*60)

if passed >= 8:
    stage = "階段2 (上升趨勢) - 可積極做多"
    detail = "NASDAQ 100 處於強勢多頭，適合全力進攻"
elif passed >= 6:
    stage = "階段2初期或階段1末期 - 謹慎做多"
    detail = "趨勢基本確認，可小部位試單"
elif passed >= 4:
    stage = "階段1 (打底) 或 階段3 (頭部) - 觀望為主"
    detail = "趨勢不明確，建議等待"
else:
    stage = "階段4 (下跌趨勢) - 應空手或做空"
    detail = "趨勢空頭，不持有多頭部位"

print(f"  ➡️  {stage}")
print(f"  💡  {detail}")

# ============ 與 SPY 比較 ============
print(f"\n📊 近20日漲跌統計:")
recent = qqq.tail(20)
up_days = len(recent[recent['Close'] > recent['Open']])
print(f"  上漲日: {up_days}/20")
print(f"  近5日報酬: {((qqq['Close'].iloc[-1] / qqq['Close'].iloc[-6]) - 1) * 100:.2f}%")

# ============ 科技股 vs 大盤相對強度 ============
# 同時間下載 SPY 做比較
print("\n下載 SPY 做相對強度比較...")
spy = yf.download('SPY', start=start_date, end=end_date, auto_adjust=True)
if isinstance(spy.columns, pd.MultiIndex):
    spy.columns = spy.columns.droplevel(1)

qqq_return_3m = (qqq['Close'].iloc[-1] / qqq['Close'].iloc[-63] - 1) * 100 if len(qqq) > 63 else 0
spy_return_3m = (spy['Close'].iloc[-1] / spy['Close'].iloc[-63] - 1) * 100 if len(spy) > 63 else 0

qqq_return_6m = (qqq['Close'].iloc[-1] / qqq['Close'].iloc[-126] - 1) * 100 if len(qqq) > 126 else 0
spy_return_6m = (spy['Close'].iloc[-1] / spy['Close'].iloc[-126] - 1) * 100 if len(spy) > 126 else 0

print(f"\n📈 QQQ vs SPY 相對表現:")
print(f"{'='*40}")
print(f"  近3月: QQQ {qqq_return_3m:+.1f}% vs SPY {spy_return_3m:+.1f}%")
print(f"  近6月: QQQ {qqq_return_6m:+.1f}% vs SPY {spy_return_6m:+.1f}%")

if qqq_return_3m > spy_return_3m:
    print(f"\n  🔥 NASDAQ 100 跑贏 S&P 500 — 科技股領漲")
    print(f"  💡 Minervini 建議：集中在科技/成長股，這些是市場領導者")
else:
    print(f"\n  ⚠️ S&P 500 跑贏 NASDAQ 100 — 資金轉向防禦性板塊")

if failed:
    print(f"\n⚠️  未通過的條件:")
    for f in failed:
        print(f"  - {f}")
