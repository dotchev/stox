"""Update stocks-52w.md with the annualized stats of the rolling returns,
over the weekly history common to all symbols (max 5 years), and save the
stats over that period, 3 years and 5 years to data/stocks-52w-*.csv.
"""
import math
from datetime import datetime, timezone
from textwrap import dedent
import pandas as pd
from metrics import (change_period, rolling_return_stats, risk_free_return, sma_temperature,
                     sma_window, weeks_per_year)
from yfetch import (get_stock_history, get_stock_name, get_stock_currency,
                    to_currency, to_weekly)

symbols = [
    'SPY',      # State Street SPDR S&P 500 ETF Trust
    'QQQ',      # Invesco QQQ Trust
    'TOPT',     # iShares Top 20 U.S. Stocks ETF
    'MAGS',     # Roundhill Magnificent Seven ETF
    'QTOP',     # iShares Nasdaq Top 30 Stocks ETF
    'SPMO',     # Invesco S&P 500 Momentum ETF
    'VHVE.MI',  # Vanguard FTSE Developed World UCITS ETF USD Accumulation
    'AIFS.DE',  # iShares AI Infrastructure UCITS ETF USD (Acc)
    'XAIX.DE',  # Xtrackers Artificial Intelligence & Big Data UCITS ETF 1C
    'CHIP.PA',  # Amundi MSCI Semiconductors UCITS ETF Acc
    'XWEM.DE',  # Xtrackers MSCI World Momentum ESG UCITS ETF 1C
    'TDIV.AS',  # VanEck Morningstar Developed Markets Dividend Leaders UCITS ETF
    'ESIF.DE',  # iShares MSCI Europe Financials Sector UCITS ETF
    'FBT.MI',   # First Trust NYSE Arca Biotechnology UCITS ETF Class A USD Accumulation
    'JEDI.DE',  # VanEck Space Innovators UCITS ETF A USD Acc
    'IFSW.MI',  # iShares STOXX World Equity Multifactor UCITS ETF USD (Acc)
    'ASWC.DE',  # HANetf Future of Defence UCITS ETF
]

# Reuse history fetched within the last day
cache_days = 1


def load_histories():
    """Weekly USD histories for the returns, and T200 per symbol from the
    native-currency daily closes, both from one fetch of the daily history."""
    histories, t200 = {}, {}
    for symbol in symbols:
        daily = get_stock_history(symbol, period='5y', interval='1d', cache_days=cache_days)
        if daily.empty:
            raise RuntimeError(f'No history for {symbol}')
        t200[symbol] = sma_temperature(daily.Close)
        usd = to_currency(daily, symbol, 'USD', period='5y', cache_days=cache_days)
        histories[symbol] = to_weekly(usd, symbol)
    return histories, t200


def crunch(histories, t200, history_weeks):
    """Stats over the last history_weeks. A symbol with less history gets
    empty gmean, std and sharpe."""
    rows = []
    for symbol, history in histories.items():
        if len(history) < history_weeks:
            gmean_change = std = sharpe = math.nan
        else:
            gmean_change, std, sharpe = rolling_return_stats(history.Close.tail(history_weeks))
        rows.append({
            'symbol': symbol,
            'name': get_stock_name(symbol),
            'currency': get_stock_currency(symbol),
            'weeks': len(history),
            'gmean': gmean_change,
            'std': std,
            'sharpe': sharpe,
            't200': t200[symbol],
        })
    return pd.DataFrame(rows).sort_values(by='sharpe', ascending=False).reset_index(drop=True)


def fmt(x, spec):
    return '' if pd.isna(x) else format(x, spec)


def fmt_t200(t200):
    text = fmt(t200, '.0%')
    if text and (t200 > 0.9 or t200 < 0.1):
        return f'**{text}**'
    return text


def main():
    histories, t200 = load_histories()
    # Common period: all symbols trade to the present, so the shortest
    # history sets how many recent weeks they share. Histories up to a year
    # are too short to annualize: they are left out and get empty values.
    lengths = {s: len(h) for s, h in histories.items() if len(h) > weeks_per_year}
    limiting_symbol = min(lengths, key=lengths.get, default=None)
    history_weeks = lengths.get(limiting_symbol, 0)

    # The common period, and the weekly bars in 3 and 5 years
    periods = {'short': history_weeks, '3y': 156, '5y': 261}
    stats = {period: crunch(histories, t200, n) for period, n in periods.items()}
    for period, n in periods.items():
        path = f'data/stocks-52w-{period}.csv'
        # unrounded fractions (0.1958 = 19.58%), empty when NaN
        stats[period].to_csv(path, index=False)
        print(f'Wrote {path} ({n} weeks)')

    df = stats['short']
    print(df.to_string())

    with open('stocks-52w.md', 'w') as f:
        f.write(dedent(f"""\
            # Annualized Returns

            Geometric mean and standard deviation of rolling {change_period(history_weeks)}-week returns in USD,
            annualized, over the weekly history common to all symbols (max 5 years).

            The rolling window is 1/5 of the history, max {weeks_per_year} weeks.

            Sharpe = (gmean - {risk_free_return:.0%}) / std.

            T200 = percentile of the current distance from the {sma_window}-day SMA
            within its 5-year history. Empty if history < {sma_window} days.

            Return Period: last {history_weeks} weeks (limited by {limiting_symbol})

            _Last updated: {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}_

            | Symbol | Name | Currency | History (weeks) | Gmean | Std | Sharpe | T200 |
            |---|---|---|---|---|---|---|---|
            """))
        
        for r in df.itertuples():
            f.write(f'| {r.symbol} | {r.name} | {r.currency} | {r.weeks} | '
                    f'{fmt(r.gmean, ".2%")} | {fmt(r.std, ".2%")} | {fmt(r.sharpe, ".2f")} | '
                    f'{fmt_t200(r.t200)} |\n')
            
        f.write(dedent(f"""
            CSV files, with empty values for symbols with less history than the period:

            - [Common period ({history_weeks} weeks, {change_period(history_weeks)}-week returns)](data/stocks-52w-short.csv)
            - [3 years ({periods['3y']} weeks, {change_period(periods['3y'])}-week returns)](data/stocks-52w-3y.csv)
            - [5 years ({periods['5y']} weeks, {change_period(periods['5y'])}-week returns)](data/stocks-52w-5y.csv)

            Generated by [stocks-52w.py](stocks-52w.py).
            """))

    print('Wrote stocks-52w.md')


if __name__ == '__main__':
    main()
