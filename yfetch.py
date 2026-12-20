import json
import os
import random
import time
from matplotlib import ticker
import pandas as pd
import yfinance as yf
from datetime import date, datetime, timedelta, timezone
from dataclasses import dataclass


def delay():
    # Random delay to avoid hitting yfinance API rate limits
    time.sleep(random.uniform(1, 2))

history_cache_dir = os.path.join(
    os.path.dirname(__file__), 'data', 'history_cache')
os.makedirs(history_cache_dir, exist_ok=True)

metadata_cache_dir = os.path.join(
    os.path.dirname(__file__), 'data', 'metadata_cache')
os.makedirs(metadata_cache_dir, exist_ok=True)


def _metadata_file(symbol):
    return os.path.join(metadata_cache_dir, f"{symbol}.json")


def _jsonable(obj):
    """Make non-JSON-serializable metadata values (DataFrames, Timestamps)
    serializable. Called by json.dump via the `default` hook."""
    if isinstance(obj, pd.DataFrame):
        return json.loads(obj.reset_index().to_json(orient='records', date_format='iso'))
    if isinstance(obj, pd.Series):
        return json.loads(obj.to_json(date_format='iso'))
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    return str(obj)


def _save_metadata(symbol, meta):
    # yfinance >= 1.7 returns a HistoryMetadata Mapping, not a plain dict
    meta = dict(meta)
    if not meta:
        return  # a delisted or unknown symbol yields nothing worth caching
    # Serialize first, then write: a failure here must not leave a truncated
    # file behind, and a concurrent reader must never see a half-written one.
    text = json.dumps(meta, indent=2, ensure_ascii=False, default=_jsonable)
    f = _metadata_file(symbol)
    tmp = f'{f}.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        fh.write(text)
    os.replace(tmp, f)


def _load_metadata(symbol):
    f = _metadata_file(symbol)
    if os.path.exists(f):
        try:
            with open(f, encoding='utf-8') as fh:
                return json.load(fh)
        except (json.JSONDecodeError, OSError) as e:
            # Empty or corrupt cache entry (e.g. written by an older, non-atomic
            # save): drop it so the next call can fetch it again.
            print(f'Discarding corrupt metadata cache for {symbol}: {e}')
            try:
                os.remove(f)
            except OSError:
                pass
    return None


# Symbols whose metadata could not be fetched in this session. Kept in memory
# only, so that a later run retries a symbol that was merely temporarily down.
_metadata_misses = set()


def get_stock_metadata(symbol):
    """Get the full history metadata for a symbol, cached permanently as
    data/metadata_cache/<symbol>.json.

    Reuses metadata captured during get_stock_history (no extra request).
    Only on a true miss does it make a single lightweight chart request.

    Returns an empty dict when the symbol has no metadata (delisted, unknown,
    or a failed request), so that callers degrade to their fallbacks instead of
    failing the whole run.
    """
    meta = _load_metadata(symbol)
    if meta is not None:
        return meta
    if symbol in _metadata_misses:
        return {}

    delay()
    try:
        meta = yf.Ticker(symbol).get_history_metadata()
        _save_metadata(symbol, meta)
    except Exception as e:
        print(f'No metadata for {symbol}: {e}')
        _metadata_misses.add(symbol)
        return {}
    # round-trip so callers get plain JSON types
    meta = _load_metadata(symbol)
    if not meta:
        _metadata_misses.add(symbol)
    return meta or {}


def get_stock_name(symbol):
    """Get the stock/ETF display name from the cached metadata."""
    meta = get_stock_metadata(symbol)
    return meta.get('longName') or meta.get('shortName') or symbol


_interval_units = {
    'm': 'minutes',
    'h': 'hours',
    'd': 'days',
    'wk': 'weeks',
    'mo': 'months',
}


def _interval_unit(interval):
    """Name the time unit of an interval (e.g. '1d' -> 'days')."""
    return _interval_units.get(interval.lstrip('0123456789'), 'rows')


# The fetch time is stamped into the first line of each history cache file.
# The file mtime cannot be used: the caches are committed to git, and a fresh
# checkout (e.g. in a GitHub Actions job) sets every mtime to the checkout time,
# which made stale caches look freshly fetched.
_fetched_prefix = '# fetched '


def _write_history_cache(cache_file, history):
    with open(cache_file, 'w', encoding='utf-8', newline='') as fh:
        fh.write(f'{_fetched_prefix}{datetime.now(timezone.utc).isoformat()}\n')
        history.to_csv(fh)


# Yahoo sometimes returns the latest bar with volume but no prices, and fills
# it in hours later. A cache ending in such a bar is retried after this long
# instead of waiting the full cache_days. The refetch rewrites the fetch stamp,
# so a bar that stays empty is retried at most once per this interval.
_incomplete_max_age = timedelta(hours=2)


def _incomplete_tail(history):
    """Whether the latest bar has no closing price yet."""
    return not history.empty and pd.isna(history['Close'].iloc[-1])


# How long after a session end the quote is surely final
_quote_delay = timedelta(hours=1)


def _fill_tail_from_quote(history, meta):
    """Fill the Close of an empty latest bar from the quote price in the chart
    metadata of the same request.

    Only a final close is used: the quote must be from the bar's own trading
    day, and either stamped at or after that day's regular session end, or
    that session must be over. An intraday price is left out, and the bar
    stays empty for the retry to pick up.

    Returns the history, with the latest Close filled when that was possible.
    """
    if not _incomplete_tail(history) or not meta:
        return history
    price = meta.get('regularMarketPrice')
    quote_time = meta.get('regularMarketTime')
    session = (meta.get('currentTradingPeriod') or {}).get('regular') or {}
    session_end = session.get('end')
    tz = meta.get('exchangeTimezoneName')
    if price is None or pd.isna(price) or quote_time is None \
            or session_end is None or not tz:
        return history

    quote_time = pd.Timestamp(quote_time).tz_convert(tz)
    session_end = pd.Timestamp(session_end).tz_convert(tz)
    bar = history.index[-1]
    bar_day = (bar.tz_convert(tz) if bar.tz is not None else bar).date()
    if session_end.date() != bar_day or quote_time.date() != bar_day:
        return history
    # A thinly traded listing may have no trade after the session end, so its
    # last trade becomes final once the session is over. Yahoo's quotes lag by
    # up to about 20 minutes, hence the margin.
    session_over = datetime.now(timezone.utc) >= session_end + _quote_delay
    if quote_time < session_end and not session_over:
        return history

    history = history.copy()
    history.iloc[-1, history.columns.get_loc('Close')] = price
    print(f"Filled the latest close on {bar_day} from the quote: {price}")
    return history


def _complete(history):
    """Drop the trailing bars Yahoo has not filled in yet, so that callers never
    see a NaN latest price. The cache file keeps them, to trigger the retry."""
    n = len(history)
    while n and pd.isna(history['Close'].iloc[n - 1]):
        n -= 1
    return history.iloc[:n]


def _read_history_cache(cache_file, max_age):
    """Read a cached history and tell whether it is still fresh.

    Returns (history, fresh). history is None when the file is unusable, e.g. a
    cache without a fetch stamp (written before it was added). A cache is fresh
    if it was fetched less than max_age ago, or less than _incomplete_max_age
    ago when its latest bar is incomplete."""
    with open(cache_file, encoding='utf-8') as fh:
        first = fh.readline()
        if not first.startswith(_fetched_prefix):
            return None, False
        try:
            fetched = datetime.fromisoformat(first[len(_fetched_prefix):].strip())
        except ValueError:
            return None, False
        history = pd.read_csv(fh, index_col=0, parse_dates=True)
    history.index = pd.to_datetime(history.index, utc=True)
    if _incomplete_tail(history):
        max_age = min(max_age, _incomplete_max_age)
    return history, datetime.now(timezone.utc) - fetched < max_age


def get_stock_history(symbol, period='5y', interval='1d', cache_days=2):
    """Get stock history with caching

    Args:
        symbol (str): Stock symbol
        period (str): Period to fetch data for (e.g. '5y', '1mo')
        interval (str): Interval for data points (e.g. '1d', '1h')
        cache_days (int): Number of days to consider cached data as fresh

    Returns:
        pandas.DataFrame: Historical stock data
    """
    cache_file = os.path.join(
        history_cache_dir, f"{symbol}_{period}_{interval}.csv")

    # Check if cache exists and is recent enough
    cached = None
    if os.path.exists(cache_file):
        cached, fresh = _read_history_cache(cache_file, timedelta(days=cache_days))
        if cached is not None and cached.empty:
            cached = None  # an empty cache file is a stale failed fetch
        if cached is not None and fresh:
            return _complete(cached)

    # Fetch fresh data
    delay()
    ticker_data = yf.Ticker(symbol)
    history = ticker_data.history(interval=interval, period=period)
    print(f"Fetched history for {symbol} ({len(history)} {_interval_unit(interval)})"
          + (", latest bar incomplete" if _incomplete_tail(history) else ""))

    # Capture the full metadata from the same request (no extra API call)
    try:
        meta = ticker_data.get_history_metadata()
        _save_metadata(symbol, meta)
    except Exception as e:
        print(f'No metadata for {symbol}: {e}')
        _metadata_misses.add(symbol)
        meta = None

    # The quote describes the current day, so it can only stand in for a daily bar
    if interval == '1d':
        history = _fill_tail_from_quote(history, meta)

    # Cache the result, but never an empty fetch: Yahoo returns no rows on
    # transient failures, and caching that would hide good data for cache_days.
    if history.empty:
        if cached is not None:
            # A failed refetch must not discard a cache that is merely stale
            print(f"No history for {symbol}, using the stale cache")
            return _complete(cached)
        print(f"No history for {symbol}, not caching")
    else:
        _write_history_cache(cache_file, history)

    return _complete(history)


_weekly_agg = {
    'Open': 'first',
    'High': 'max',
    'Low': 'min',
    'Close': 'last',
    'Volume': 'sum',
    'Dividends': 'sum',
    'Stock Splits': 'sum',
    'Capital Gains': 'sum',
}


def to_weekly(daily, symbol=None):
    """Aggregate daily bars into Monday-anchored weekly bars, matching Yahoo's
    1wk data.

    Weeks are binned in the exchange timezone (taken from the cached metadata
    when a symbol is given), so that a Monday bar of a non-US exchange does not
    fall into the previous week.

    Args:
        daily (pandas.DataFrame): Daily history, as returned by get_stock_history
        symbol (str): Symbol the history belongs to, to look up its exchange timezone

    Returns:
        pandas.DataFrame: Weekly history, indexed by the Monday of each week
    """
    if daily.empty:
        return daily

    index_tz = daily.index.tz
    exchange_tz = get_stock_metadata(symbol).get(
        'exchangeTimezoneName') if symbol else None
    if exchange_tz and index_tz is not None:
        daily = daily.tz_convert(exchange_tz)

    agg = {c: a for c, a in _weekly_agg.items() if c in daily.columns}
    weekly = daily.resample('W-MON', label='left', closed='left').agg(agg)
    weekly = weekly.dropna(subset=['Open'])  # weeks without trading days

    if exchange_tz and index_tz is not None:
        weekly = weekly.tz_convert(index_tz)
    return weekly


# Yahoo quotes a few listings in minor units (e.g. London ETFs in pence):
# currency code -> (major currency, minor units per major unit)
_minor_currencies = {
    'GBp': ('GBP', 100),
    'ZAc': ('ZAR', 100),
    'ILA': ('ILS', 100),
}

# One step longer than the requested period: the rate cache and the history
# cache are filled on different days, and rates must cover the older of the two
_longer_period = {
    '1mo': '3mo', '3mo': '6mo', '6mo': '1y',
    '1y': '2y', '2y': '5y', '5y': '10y', '10y': 'max',
}

# Columns holding a price, i.e. the ones an FX conversion applies to
_price_columns = ['Open', 'High', 'Low', 'Close', 'Dividends', 'Capital Gains']


def get_stock_currency(symbol):
    """Get the currency a symbol is quoted in, from the cached metadata."""
    return get_stock_metadata(symbol).get('currency')


def get_fx_history(from_currency, to_currency='USD', period='5y', cache_days=2):
    """Get the daily exchange rate history of a currency pair, cached like any
    other symbol (e.g. EURUSD=X -> data/history_cache/EURUSD=X_5y_1d.csv)."""
    return get_stock_history(f'{from_currency}{to_currency}=X',
                             period=period, interval='1d', cache_days=cache_days)


def _exchange_tz(symbol):
    """Timezone a symbol trades in, from the cached metadata."""
    return get_stock_metadata(symbol).get('exchangeTimezoneName')


def _local_dates(index, tz=None):
    """Reduce a daily index to plain calendar dates in the exchange timezone,
    so that histories of different exchanges can be aligned day by day. The
    cached index is in UTC, where a European midnight bar still belongs to the
    previous day."""
    if tz and index.tz is not None:
        index = index.tz_convert(tz)
    index = index.normalize()
    return index.tz_localize(None) if index.tz is not None else index


def get_fx_rates(from_currency, to_currency='USD', period='5y', cache_days=2):
    """Get daily closing exchange rates as a Series of `to_currency` per one
    `from_currency`, indexed by date (no time, no timezone).

    Minor units (GBp and friends) are scaled to their major currency, so the
    rates are per unit of the quoted price.
    """
    from_currency, factor = _minor_currencies.get(
        from_currency, (from_currency, 1))
    if from_currency == to_currency:
        return None  # nothing to convert

    pair = f'{from_currency}{to_currency}=X'
    rates = get_stock_history(pair, period=_longer_period.get(period, period),
                              interval='1d', cache_days=cache_days).Close / factor
    rates.index = _local_dates(rates.index, _exchange_tz(pair))
    return rates[~rates.index.duplicated()]


def to_currency(history, symbol, currency='USD', period='5y', cache_days=2):
    """Convert the prices of a history to `currency`.

    Yahoo quotes each listing in its own currency (EUR for the Frankfurt, Milan
    and Amsterdam ones, GBp for London), which makes returns of symbols in
    different currencies not comparable. Each bar is converted at the exchange
    rate of its own day, so that currency moves show up in the returns the way
    a USD investor experiences them.

    Args:
        history (pandas.DataFrame): History as returned by get_stock_history
        symbol (str): Symbol the history belongs to, to look up its currency
        currency (str): Currency to convert to
        period (str): Period of the history, so the rates cover the same span
        cache_days (int): Freshness of the cached rates, as in get_stock_history

    Returns:
        pandas.DataFrame: History with its price columns in `currency`
    """
    if history.empty:
        return history

    from_currency = get_stock_currency(symbol)
    if not from_currency:
        print(f'Unknown currency for {symbol}, leaving prices unconverted')
        return history

    rates = get_fx_rates(from_currency, currency,
                         period=period, cache_days=cache_days)
    if rates is None:
        return history  # already in the target currency

    dates = _local_dates(history.index, _exchange_tz(symbol))
    aligned = rates.reindex(dates, method='ffill')
    if aligned.isna().any():  # history reaching back before the rate history
        print(f'Missing {currency} rates for {symbol} before {rates.index[0].date()}')
        aligned = aligned.bfill()

    history = history.copy()
    for col in _price_columns:
        if col in history.columns:
            history[col] = history[col].values * aligned.values
    return history


def get_daily_history(symbol, period='5y', cache_days=2, currency=None):
    """Get daily stock history, optionally converted to `currency` - see
    to_currency."""
    history = get_stock_history(symbol, period=period,
                                interval='1d', cache_days=cache_days)
    if currency:
        history = to_currency(history, symbol, currency, period, cache_days)
    return history


def get_weekly_history(symbol, period='5y', cache_days=2, currency=None):
    """Get weekly stock history, derived from the daily history rather than
    fetched separately - see get_daily_history and to_weekly."""
    daily = get_daily_history(symbol, period=period,
                              cache_days=cache_days, currency=currency)
    return to_weekly(daily, symbol)


option_chains_dir = os.path.join(
    os.path.dirname(__file__), 'data', 'option_chains')
os.makedirs(option_chains_dir, exist_ok=True)


@dataclass
class OptionChain:
    calls: pd.DataFrame
    puts: pd.DataFrame

    def validate(self, stock_price: float, symbol: str, expiration: str):
        itm = self.calls[self.calls['inTheMoney'] == True]
        assert not itm.empty, f'No ITM calls for {symbol} on {expiration}'
        otm = self.calls[self.calls['inTheMoney'] == False]
        assert not otm.empty, f'No OTM calls for {symbol} on {expiration}'
        assert itm.iloc[-1].strike <= stock_price <= otm.iloc[0].strike, \
            f'Stock price {stock_price} for {symbol} is not between ITM and OTM strikes on {expiration}'

    def get_calls(self) -> list[tuple[float, float]]:
        """Return a list of all calls as (strike_price, mid_price) tuples."""
        result = []
        for _, row in self.calls.iterrows():
            strike_price = row['strike']
            mid_price = (row['bid'] + row['ask']) / 2
            result.append((strike_price, mid_price))
        return result

    def get_puts(self) -> list[tuple[float, float]]:
        """Return a list of all puts as (strike_price, mid_price) tuples."""
        result = []
        for _, row in self.puts.iterrows():
            strike_price = row['strike']
            mid_price = (row['bid'] + row['ask']) / 2
            result.append((strike_price, mid_price))
        return result

    def get_itm_calls(self) -> list[tuple[float, float]]:
        """Return a list of ITM calls as (strike_price, mid_price) tuples."""
        itm_calls = self.calls[self.calls['inTheMoney'] == True]
        result = []
        for _, row in itm_calls.iterrows():
            strike_price = row['strike']
            mid_price = (row['bid'] + row['ask']) / 2
            result.append((strike_price, mid_price))
        return result

    def get_otm_calls(self) -> list[tuple[float, float]]:
        """Return a list of OTM calls as (strike_price, mid_price) tuples."""
        otm_calls = self.calls[self.calls['inTheMoney'] == False]
        result = []
        for _, row in otm_calls.iterrows():
            strike_price = row['strike']
            mid_price = (row['bid'] + row['ask']) / 2
            result.append((strike_price, mid_price))
        return result

@dataclass
class OptionChains:
    symbol: str
    info: dict
    market_date: date
    stock_price: float
    chains: dict[str, OptionChain]  # expiration : OptionChain


def get_option_chains(symbol: str, as_of: str = None, expiry: str = None) -> OptionChains:
    ticker = yf.Ticker(symbol)
    if as_of is None:
        info = ticker.info
        market_date = datetime.fromtimestamp(info['regularMarketTime']).date()
        date_dir = os.path.join(option_chains_dir, symbol, market_date.isoformat())
        os.makedirs(date_dir, exist_ok=True)

        info_file = os.path.join(date_dir, 'info.json')
        with open(info_file, 'w') as f:
            json.dump(info, f, indent=2, default=str)
    else:
        market_date = date.fromisoformat(as_of)
        date_dir = os.path.join(option_chains_dir, symbol, market_date.isoformat())
        info = json.load(open(os.path.join(date_dir, 'info.json')))

    result = OptionChains(
        symbol=symbol,
        info=info,
        market_date=market_date,
        stock_price=info['regularMarketPrice'],
        chains={}
    )

    def fetch_chain(expiry: str) -> OptionChain:
        exp_dir = os.path.join(date_dir, expiry)
        os.makedirs(exp_dir, exist_ok=True)

        calls_file = os.path.join(exp_dir, 'calls.csv')
        puts_file = os.path.join(exp_dir, 'puts.csv')

        if os.path.exists(calls_file) and os.path.exists(puts_file):
            calls = pd.read_csv(calls_file, index_col=0, parse_dates=["lastTradeDate"])
            puts = pd.read_csv(puts_file, index_col=0, parse_dates=["lastTradeDate"])
            option_chain = OptionChain(calls=calls, puts=puts)
        else:
            print(f"Fetching option chain for {symbol} expiring on {expiry}")
            delay()
            chain = ticker.option_chain(expiry)
            chain.calls.to_csv(calls_file)
            chain.puts.to_csv(puts_file)
            option_chain = OptionChain(calls=chain.calls, puts=chain.puts)

        option_chain.validate(result.stock_price, symbol, expiry)
        return option_chain

    if expiry is None:
        # Fetch all expiration dates
        expiration_dates = ticker.options
        for expiry in expiration_dates:
            result.chains[expiry] = fetch_chain(expiry)
    else:
        # Fetch specific expiration date
        result.chains[expiry] = fetch_chain(expiry)

    return result
