"""Return and trend metrics shared by the reports (stocks-52w.py, folio.py),
so that the same symbol gets the same numbers in each.
"""
import math
from scipy.stats import gmean

change_weeks = 52  # period of the rolling changes
risk_free_return = 0.04  # yearly, for the Sharpe ratio
sma_window = 200  # days


def return_stats(weekly_closes, change_weeks=change_weeks,
                 risk_free_return=risk_free_return):
    """Geometric mean, standard deviation and Sharpe ratio of the rolling
    change_weeks changes of the weekly closes.

    Sharpe = (gmean - risk_free_return) / std. All three are NaN when there are
    too few closes for a single change.

    Args:
        weekly_closes (pandas.Series): Weekly closes over the period to
            measure, oldest first
        change_weeks (int): Period of each change, in weeks
        risk_free_return (float): Return over change_weeks without risk

    Returns:
        tuple: (gmean, std, sharpe) as fractions (0.1958 = 19.58%)
    """
    changes = weekly_closes.pct_change(periods=change_weeks, fill_method=None).dropna()
    if changes.empty:
        return math.nan, math.nan, math.nan
    gmean_change = gmean(1 + changes) - 1
    std = changes.std()
    return gmean_change, std, (gmean_change - risk_free_return) / std


def sma_temperature(daily_closes, window=sma_window):
    """Percentile of the last close's distance to the SMA among the distances
    of the earlier closes: the share of them at or below it. NaN when there are
    no earlier distances, i.e. less than `window` + 1 days of history.

    Args:
        daily_closes (pandas.Series): Daily closes, oldest first
        window (int): SMA window, in days

    Returns:
        float: Fraction from 0 to 1 (0 = the furthest below the SMA so far,
            1 = the furthest above)
    """
    # Yahoo sometimes returns a last row with volume but no prices
    closes = daily_closes.dropna()
    dist = (closes / closes.rolling(window=window).mean() - 1).dropna()
    if len(dist) < 2:
        return math.nan
    return (dist.iloc[:-1] <= dist.iloc[-1]).mean()


def sma_temperature_price(daily_closes, window, percentile=0.5):
    """Price at which the last close would have the given SMA temperature:
    the close whose distance to the SMA (which itself includes that close)
    equals the `percentile` quantile of the earlier distances. The earlier
    closes stay as they are. NaN when there are no earlier distances.

    With d the target distance and S the sum of the window - 1 closes before
    the last, P / ((S + P) / window) - 1 = d gives
    P = (1 + d) * S / (window - 1 - d).

    Args:
        daily_closes (pandas.Series): Daily closes, oldest first
        window (int): SMA window, in days
        percentile (float): Target temperature, from 0 to 1

    Returns:
        float: Price in the closes' currency
    """
    closes = daily_closes.dropna()
    dist = (closes / closes.rolling(window=window).mean() - 1).dropna()
    if len(dist) < 2:
        return math.nan
    d = dist.iloc[:-1].quantile(percentile)
    s = closes.iloc[-window:-1].sum()
    return (1 + d) * s / (window - 1 - d)
