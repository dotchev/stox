"""Return and trend metrics shared by the reports (stocks-52w.py, folio.py),
so that the same symbol gets the same numbers in each.
"""
import math
from scipy.stats import gmean

weeks_per_year = 52
window_to_history_ratio = 1/5  # sliding window size / length of the whole history
risk_free_return = 0.04  # yearly, for the Sharpe ratio
sma_window = 200  # days


def change_period(history_weeks):
    """Period of the rolling changes, in weeks: window_to_history_ratio of the
    history, rounded to whole weeks, but no more than a year."""
    return min(round(history_weeks * window_to_history_ratio), weeks_per_year)


def rolling_return_stats(weekly_closes, risk_free_return=risk_free_return):
    """Yearly geometric mean, standard deviation and Sharpe ratio of the
    rolling changes of the weekly closes over change_period weeks.

    Changes over less than a year are annualized: the mean is compounded to 52
    weeks, the standard deviation is scaled by the square root of time.
    Sharpe = (gmean - risk_free_return) / std. All three are NaN when there are
    too few closes for a single change.

    Args:
        weekly_closes (pandas.Series): Weekly closes over the period to
            measure, oldest first
        risk_free_return (float): Yearly return without risk

    Returns:
        tuple: (gmean, std, sharpe) as fractions (0.1958 = 19.58%)
    """
    period = change_period(len(weekly_closes))
    if period < 1:
        return math.nan, math.nan, math.nan
    changes = weekly_closes.pct_change(periods=period, fill_method=None).dropna()
    if changes.empty:
        return math.nan, math.nan, math.nan
    periods_per_year = weeks_per_year / period
    gmean_change = gmean(1 + changes) ** periods_per_year - 1
    std = changes.std() * math.sqrt(periods_per_year)
    return gmean_change, std, (gmean_change - risk_free_return) / std


def sma_temperature(daily_closes, window=sma_window, price=None):
    """Percentile of a price's distance to the last SMA among the distances of
    all closes to their SMA, the last one included: the share of them at or
    below it. The inverse of sma_temperature_price, which uses the same
    distances and the same last SMA. NaN when there is less than `window`
    days of history.

    Args:
        daily_closes (pandas.Series): Daily closes, oldest first
        window (int): SMA window, in days
        price (float): Price to rate; the last close when None

    Returns:
        float: Fraction from 0 to 1 (0 = the furthest below the SMA so far,
            1 = the furthest above)
    """
    # Yahoo sometimes returns a last row with volume but no prices
    closes = daily_closes.dropna()
    sma = closes.rolling(window=window).mean()
    dist = (closes / sma - 1).dropna()
    if dist.empty:
        return math.nan
    d = dist.iloc[-1] if price is None else price / sma.iloc[-1] - 1
    return (dist <= d).mean()


def sma_temperature_price(daily_closes, window=sma_window, percentile=0.5):
    """Price at the given SMA temperature, the inverse of sma_temperature, as
    in stock-range.ipynb: the last SMA moved by the `percentile` quantile of
    all distances to the SMA, SMA * (1 + quantile). Like sma_temperature, it
    holds the SMA at its last value: if the price really moved there, the SMA
    would move slightly too. NaN when there is less than `window` days of
    history.

    Args:
        daily_closes (pandas.Series): Daily closes, oldest first
        window (int): SMA window, in days
        percentile (float): Target temperature, from 0 to 1

    Returns:
        float: Price in the closes' currency
    """
    closes = daily_closes.dropna()
    sma = closes.rolling(window=window).mean()
    dist = (closes / sma - 1).dropna()
    if dist.empty:
        return math.nan
    return sma.iloc[-1] * (1 + dist.quantile(percentile))
