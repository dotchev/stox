Run some stats on stocks using historical price data from Yahoo finance API

## Setup

Install dependencies
```sh
pip install -r requirements.txt
```

## Annualized Returns

[stocks-52w.md](stocks-52w.md) tracks the annualized geometric mean, std and
Sharpe ratio of rolling returns over the history common to all symbols
(max 5 years), updated weekly by a GitHub Actions job. The rolling window is
1/5 of the history, max 52 weeks.

## Ideas

[Measuring stock performance](docs/measuring-stock-performance.md) explains,
in plain language, why the geometric mean of one-year returns over a sliding
52-week window is a steadier measure than CAGR, and how std and Sharpe
describe the ride.
