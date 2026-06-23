import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

def get_sp500_tickers():
    try:
        url = 'https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv'
        df = pd.read_csv(url)
        return df['Symbol'].str.replace('.', '-').tolist()
    except:
        return []

def get_nasdaq100_tickers():
    try:
        url = 'https://en.wikipedia.org/wiki/Nasdaq-100'
        tables = pd.read_html(url)
        for table in tables:
            if 'Symbol' in table.columns or 'Ticker' in table.columns:
                col = 'Symbol' if 'Symbol' in table.columns else 'Ticker'
                tickers = table[col].str.replace('.', '-').tolist()
                if len(tickers) > 50:
                    return tickers
        return []
    except:
        return []

EXTRA_TICKERS = [
    'PLTR', 'SNOW', 'U', 'RBLX', 'COIN', 'HOOD', 'SOFI', 'AFRM',
    'IONQ', 'QS', 'RIVN', 'NU', 'PATH', 'GTLB', 'HCP',
    'S', 'NET', 'SHOP', 'SQ', 'TTD', 'ROKU', 'ZM', 'DOCU',
    'SPOT', 'SNAP', 'PINS', 'ETSY', 'TWLO', 'UBER', 'LYFT',
    'CVNA', 'W', 'DKNG', 'PENN',
]

def get_all_tickers():
    tickers = set()
    sp500 = get_sp500_tickers()
    nasdaq100 = get_nasdaq100_tickers()
    for t in sp500 + nasdaq100 + EXTRA_TICKERS:
        tickers.add(t)
    bad = ['BF.B', 'BRK.B', 'BF-B', 'BRK-B']
    for b in bad:
        tickers.discard(b)
    tickers = sorted(list(tickers))
    print(f"股票池: {len(tickers)} 檔 (S&P500:{len(sp500)}, NASDAQ100:{len(nasdaq100)}, 額外:{len(EXTRA_TICKERS)})")
    return tickers

def load_spy_data():
    """只下載一次 SPY 數據"""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=120)
    spy = yf.download('SPY', start=start_date, end=end_date, progress=False, auto_adjust=True)
    if isinstance(spy.columns, pd.MultiIndex):
        spy.columns = [c[0].lower() for c in spy.columns]
    else:
        spy.columns = [c.lower() for c in spy.columns]
    return spy

def check_ticker(ticker, spy):
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        price = info.get('currentPrice') or info.get('regularMarketPrice') or 0
        market_cap = info.get('marketCap') or 0
        avg_volume = info.get('averageVolume') or 0
        if price < 10 or market_cap < 2_000_000_000 or avg_volume < 900_000:
            return None
        end_date = datetime.now()
        start_date = end_date - timedelta(days=365)
        df = stock.history(start=start_date, end=end_date)
        if len(df) < 200:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0].lower() for c in df.columns]
        else:
            df.columns = [c.lower() for c in df.columns]
        df['SMA50'] = df['close'].rolling(50).mean()
        df['SMA200'] = df['close'].rolling(200).mean()
        
        # SMA穿插檢查
        recent_50 = df.tail(50)
        crosses = 0
        for i in range(1, len(recent_50)):
            c_today = recent_50['close'].iloc[i]
            c_prev = recent_50['close'].iloc[i-1]
            s_today = recent_50['SMA50'].iloc[i]
            s_prev = recent_50['SMA50'].iloc[i-1]
            if (c_prev <= s_prev and c_today > s_today) or (c_prev >= s_prev and c_today < s_today):
                crosses += 1
        if crosses > 6:
            return None
        
        last = df.iloc[-1]
        prev = df.iloc[-2]
        sma50 = last['SMA50']
        sma200 = last['SMA200']
        cond1 = last['close'] > sma50
        cond2 = sma50 > sma200
        cond3 = sma50 > prev['SMA50']
        cond4 = sma200 > prev['SMA200']
        distance = (last['close'] - sma50) / sma50 * 100
        
        # RS：65日報酬必須跑贏 SPY
        spy_return = (spy['close'].iloc[-1] / spy['close'].iloc[-65] - 1) if len(spy) >= 65 else 0
        stock_return = (df['close'].iloc[-1] / df['close'].iloc[-65] - 1) if len(df) >= 65 else 0
        rs_ok = stock_return > spy_return
        
        score = sum([cond1, cond2, cond3, cond4])
        all_ok = cond1 and cond2 and cond3 and cond4 and rs_ok
        
        return {
            'ticker': ticker,
            'price': last['close'],
            'sma50': sma50,
            'sma200': sma200,
            'distance': distance,
            'market_cap': market_cap,
            'avg_volume': avg_volume,
            'score': score,
            'all_pass': all_ok,
            'stock_return': stock_return,
            'spy_return': spy_return,
            'rs_ok': rs_ok,
        }
    except:
        return None

def run_scan():
    print(f"\n{'='*60}")
    print(f"全市場趨勢篩選掃描器")
    print(f"{'='*60}")
    print(f"條件: Price>SMA50, SMA50>SMA200, 均線向上, RS>SPY")
    print(f"過濾: SMA穿插>6次排除")
    print(f"基本: 價格>=$10, 市值>=$2B, 日均量>=900K")
    
    tickers = get_all_tickers()
    total = len(tickers)
    
    print(f"\n下載 SPY 基準數據...")
    spy = load_spy_data()
    spy_return = (spy['close'].iloc[-1] / spy['close'].iloc[-65] - 1) if len(spy) >= 65 else 0
    
    passed = []
    partial = []
    filtered_crosses = 0
    filtered_rs = 0
    
    print(f"開始掃描...\n")
    for i, ticker in enumerate(tickers):
        pct = (i + 1) / total * 100
        print(f"\r[{i+1}/{total}] {pct:.0f}% | 通過:{len(passed)} | {ticker}...", end='', flush=True)
        r = check_ticker(ticker, spy)
        if r is None:
            filtered_crosses += 1
            continue
        if r['all_pass']:
            passed.append(r)
        elif r['score'] >= 3:
            partial.append(r)
        elif not r['rs_ok']:
            filtered_rs += 1
    
    print(f"\n\n{'='*60}")
    print(f"結果摘要")
    print(f"{'='*60}")
    print(f"掃描總數: {total}")
    print(f"✅ 完全通過 (4/4 + RS>SPY): {len(passed)} 檔")
    print(f"⚠️ 接近通過 (3/4): {len(partial)} 檔")
    print(f"🚫 SMA穿插過多: {filtered_crosses} 檔")
    print(f"📉 RS跑輸SPY: {filtered_rs} 檔")
    print(f"📊 SPY 65日報酬: {spy_return:+.1%}")

    if passed:
        green = [r for r in passed if r['distance'] < 5]
        yellow = [r for r in passed if 5 <= r['distance'] < 15]
        red = [r for r in passed if r['distance'] >= 15]

        print(f"\n{'='*60}")
        print(f"🟢 回調到位 (<5%): {len(green)} 檔 - 優先看圖")
        print(f"{'='*60}")
        if green:
            print(f"{'股票':<8} {'價格':>8} {'距SMA50':>8} {'RS':>8} {'市值':>10} {'日均量':>10}")
            print("-" * 60)
            for r in sorted(green, key=lambda x: x['distance']):
                cap_str = f"${r['market_cap']/1e9:.1f}B"
                vol_str = f"{r['avg_volume']/1e6:.1f}M"
                rs_str = f"{r['stock_return']*100:+.0f}%"
                print(f"{r['ticker']:<8} ${r['price']:>7.1f} {r['distance']:>+7.1f}% {rs_str:>8} {cap_str:>10} {vol_str:>10}")
        else:
            print("  (無)")

        if yellow:
            print(f"\n{'='*60}")
            print(f"🟡 正常範圍 (5-15%): {len(yellow)} 檔")
            print(f"{'='*60}")
            print(f"{'股票':<8} {'價格':>8} {'距SMA50':>8} {'RS':>8} {'市值':>10} {'日均量':>10}")
            print("-" * 60)
            for r in sorted(yellow, key=lambda x: x['distance']):
                cap_str = f"${r['market_cap']/1e9:.1f}B"
                vol_str = f"{r['avg_volume']/1e6:.1f}M"
                rs_str = f"{r['stock_return']*100:+.0f}%"
                print(f"{r['ticker']:<8} ${r['price']:>7.1f} {r['distance']:>+7.1f}% {rs_str:>8} {cap_str:>10} {vol_str:>10}")

        if red:
            print(f"\n{'='*60}")
            print(f"🔴 延伸過度 (>15%): {len(red)} 檔 - 等回調再看")
            print(f"{'='*60}")
            print(f"{'股票':<8} {'價格':>8} {'距SMA50':>8} {'RS':>8} {'市值':>10} {'日均量':>10}")
            print("-" * 60)
            for r in sorted(red, key=lambda x: x['distance']):
                cap_str = f"${r['market_cap']/1e9:.1f}B"
                vol_str = f"{r['avg_volume']/1e6:.1f}M"
                rs_str = f"{r['stock_return']*100:+.0f}%"
                print(f"{r['ticker']:<8} ${r['price']:>7.1f} {r['distance']:>+7.1f}% {rs_str:>8} {cap_str:>10} {vol_str:>10}")

    if partial:
        print(f"\n{'='*60}")
        print(f"⚠️ 接近通過 3/4 ({len(partial)} 檔):")
        print(f"{'='*60}")
        for r in sorted(partial, key=lambda x: x['distance'] if x['distance'] else 0)[:20]:
            print(f"  {r['ticker']:<8} ${r['price']:>7.1f} | 距SMA50:{r['distance']:+.1f}% | RS:{r['stock_return']*100:+.0f}%")
        if len(partial) > 20:
            print(f"  ... 另有 {len(partial)-20} 檔")

    if passed:
        df = pd.DataFrame(passed)
        filename = f"trend_scan_{datetime.now().strftime('%Y%m%d')}.csv"
        df.to_csv(filename, index=False)
        print(f"\n📁 結果已儲存至: {filename}")

    print(f"\n{'='*60}")
    print(f"掃描完成")
    print(f"{'='*60}")

if __name__ == '__main__':
    run_scan()
