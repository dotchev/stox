# Measuring stock performance: one-year windows, gmean and Sharpe

This note explains the simple ideas I use to judge how well a stock or fund has
done, and how bumpy the ride was. It needs no finance or statistics background.

All the examples use **made-up prices**, so the effects are easy to see.

---

## 1. The usual answer: CAGR

The usual way to describe a stock's performance is its **CAGR** (Compound Annual
Growth Rate). You take the price at the start, the price at the end, and ask:

> "What steady yearly growth would turn the start price into the end price?"

If a stock went from **$100 to $200 in 3 years**, the CAGR is about **26% a year**,
because $100 × 1.26 × 1.26 × 1.26 ≈ $200.

It is simple, but it looks at only **two prices**: the first one and the last one.
Everything in between is ignored.

### Problem 1: it ignores the journey

Here are two made-up stocks. Both start at $100 and both end at $200 three years
later, so **CAGR gives both the same 26% a year**.

![Two stocks with the same start and end price but very different paths](img/same-start-same-end.png)

- **Steady** climbs slowly and calmly.
- **Wild** shoots up to $345, crashes to $87, and only gets back to $200 in the
  last week.

Would you call them equally good? Someone who bought Wild in its first year and
needed the money a year later could have lost over 70%. CAGR can't tell the two
apart.

### Problem 2: it depends on the day you stop the clock

Since CAGR uses only the first and the last price, moving either date by a few
weeks can change the answer a lot. The chart below takes one stock and works out
its 3-year growth again and again, each time ending one week later:

![CAGR jumps around as the end date moves; gmean stays calm](img/stop-the-clock.png)

The length is always 3 years and the stock is always the same. Only the end date
changes, but the **CAGR (orange) swings between 9% and 32% a year**, just because
of where the last price happened to land: at a peak or in a dip.

The blue line is the measure described next. Over the same weeks it stays between
13% and 19%, and from one week to the next it moves about 8 times less than CAGR.

---

## 2. A better answer: look at every one-year window

Instead of one long measurement from start to end, ask a simpler question many
times:

> "If I had bought exactly one year ago and sold today, how would I have done?"

…and ask it **for every week** in the history. This is a **sliding 52-week
window**: a one-year ruler that you slide along the price chart one week at a
time.

![A one-year window sliding along the price history](img/sliding-window.png)

Each position of the window gives one **one-year result**. With 3 years of
weekly prices there are 105 such windows, so instead of one number you get
105 of them. Here are all of them for our two stocks:

![Every one-year result for Steady and Wild over time](img/one-year-results.png)

Now the difference is obvious:

| | Steady | Wild |
|---|---|---|
| Worst one-year result | +10% | −71% |
| Best one-year result | +52% | +241% |
| Windows that lost money | none | 56% of them |

### Squeezing many results into one number: the gmean

105 numbers are too many to compare at a glance, so we need a "typical" one-year
result. The obvious idea is the plain average, but for growth it is misleading.

**Why not the plain average?** Say a stock goes up 50% one year and down 50% the
next:

| | Price |
|---|---|
| Start | $100 |
| After +50% | $150 |
| After −50% | $75 |

The plain average of +50% and −50% is **0%**, as if nothing happened. In fact you
**lost 25%**. Losses hurt more than gains of the same size help, and the plain
average misses that.

**The geometric mean ("gmean")** gets this right. It is the steady yearly growth
that would have the same overall effect:

1. Turn each result into a multiplier: +50% → ×1.5, −50% → ×0.5
2. Multiply them all: 1.5 × 0.5 = 0.75
3. Take the root matching how many there are (here 2, so the square root):
   √0.75 ≈ 0.866
4. Turn it back into a percentage: 0.866 → **−13.4% a year**

Check: $100 × 0.866 × 0.866 ≈ $75. ✔

Another quick example with three results, +20%, −10% and +30%:
1.2 × 0.9 × 1.3 = 1.404, and the cube root of 1.404 is about 1.12, so the gmean
is **+12%** (the plain average would claim +13.3%).

So the **gmean of the sliding one-year results** answers:

> "If you bought at a random week and held for a year, what growth was typical?"

For our two stocks:

| | CAGR | Gmean of one-year results |
|---|---|---|
| Steady | 26% | **+28%** |
| Wild | 26% | **−12%** |

CAGR calls them equal. The gmean shows that a typical year in Wild was a
losing year, even though its price doubled overall. The plain average of Wild's
results would say +13%, flattered by a few huge early gains. The gmean is not
fooled by them.

### Why it is steadier than CAGR

- **Every weekly price counts**, not just the first and the last.
- **Moving the end date by one week** removes one window and adds one, out of
  about a hundred. The answer barely moves. With CAGR, moving the end date
  replaces half of what goes into the answer.
- **A single lucky or unlucky day** at either end can't dominate the result.

### Match the window to the history

A one-year window works well on a long history. On a short one it has a flaw: it
gives **too much weight to the middle**.

A week's price move counts once for every window that contains it. The first
week is in only one window, and so is the last. A week in the middle is in many.
The longer the window compared with the history, the stronger this effect:

![Weight of each week with a 52-week and a 21-week window over 2 years](img/window-weights.png)

With a 52-week window over 2 years, a week in the middle counts twice as much as
the average week, and the weeks near both ends hardly count at all.

Here is what that does to two made-up stocks. Both gain 50% within ten weeks and
stay flat for the rest of the 2 years. Only the timing differs:

| | CAGR | Gmean, 52-week window | Gmean, 21-week window |
|---|---|---|---|
| Gain in the first ten weeks | 22% | 4% | 7% |
| Gain in the middle ten weeks | 22% | 47% | 29% |

The same gain looks 11 times better in the middle than at the start with the
52-week window, and 4 times better with the 21-week one. The shorter window does
not remove the effect, but it makes it much smaller.

So the window should be **a small part of the history**. The rule I use:

> **Window = 1/5 of the history, but no more than 52 weeks.**

| History | Window | Share of the gmean decided by the middle third of the weeks |
|---|---|---|
| 2 years | 52 weeks (too long) | 56% |
| 2 years | **21 weeks** | 42% |
| 3 years | 52 weeks (too long) | 50% |
| 3 years | **31 weeks** | 41% |
| 5 years | **52 weeks** | 42% |

If every week counted equally, that share would be 33%. With this rule, about 60%
of the weeks get the full weight, and only the first and last fifth count less.

**Why not a tiny window, then?** Because the ends would get almost full weight
too, and the gmean would turn back into CAGR, with the same dependence on the
exact dates. One fifth is a compromise between the two problems.

**Results are still per year.** Growth over a shorter window is compounded to 52
weeks: +8% in 21 weeks is 1.08^(52/21) ≈ 1.21, or **+21% a year**. This keeps
different window lengths comparable.

*(The other examples in this note use a 52-week window on 3 years of prices, to
keep them simple. By this rule it would be 31 weeks.)*

---

## 3. How bumpy was the ride? Spread ("std")

Two stocks can have the same typical growth and still feel very different to
own. To measure that, look at **how spread out the one-year results are**. The
usual measure is the **standard deviation (std)**: roughly, how far a typical
one-year result lands from the middle.

- **Steady**: std **12%**. Most years were close to each other.
- **Wild**: std **82%**. One year could be +200% and another −70%.

A small std means a predictable ride, and a big std means you can't count on any
particular year.

With a window shorter than a year, the std is converted to a yearly one too, by
multiplying it by √(52 / window). For 21 weeks that is about 1.57. The square root
is there because ups and downs partly cancel out over time, so bumpiness grows
more slowly than time does. It is an approximation, but a common one.

---

## 4. Putting both together: the Sharpe ratio

Growth is good and bumps are bad. The **Sharpe ratio** combines the two into one
score:

```
Sharpe = (gmean − 4%) / std
```

In words:

1. **gmean − 4%**: the **extra** growth over a savings account or government bill
   that pays about 4% with no bumps at all. This is the reward for taking a risk.
2. **÷ std**: how much of that reward you get **per unit of bumpiness**.

| Stock | Gmean | Std | Sharpe |
|---|---|---|---|
| Steady | 28% | 12% | (28 − 4) / 12 = **2.0** |
| Rocket | 55% | 45% | (55 − 4) / 45 = **1.1** |
| Sleepy | 10% | 8% | (10 − 4) / 8 = **0.75** |
| Wild | −12% | 82% | (−12 − 4) / 82 = **−0.2** |

*(Rocket and Sleepy are two more made-up examples, given only as numbers.)*

You can picture it: put each stock on a chart with bumpiness across and typical
growth up, then draw a line from the savings account to each stock. **Sharpe is
how steep that line is.** A steeper line means more growth for each unit of
bumpiness.

![Sharpe as the steepness of the line from the savings account to each stock](img/sharpe.png)

How to read it:

- **Rocket** grew the most, but you paid for it with a very rough ride.
- **Steady** gave less growth than Rocket, but much more growth for each bump.
  It has the best Sharpe.
- **Sleepy** is calm, but its growth is barely above the savings account.
- **Wild** has a negative Sharpe: a typical year was worse than simply keeping
  the money in savings.

A higher Sharpe is better. A rough guide for these one-year windows: **below 0**
means the savings account did better, **around 1** is decent, and **2 or more** is
a very good ride.

> Textbook Sharpe ratios are usually built from daily or monthly returns. The
> version here uses the same idea, reward over a safe rate divided by
> bumpiness, but applies it to the one-year results from the sliding window.
> The numbers are not directly comparable with Sharpe ratios quoted elsewhere.

---

## 5. Practical notes

- **Weekly prices.** One price per week (the weekly close) is enough, and it
  avoids day-to-day noise.
- **Compare like with like.** When comparing several stocks, use the **same
  weeks** for all of them, and convert prices to **one currency** if they trade
  in different ones. Otherwise you are partly comparing time periods or exchange
  rates instead of the investments.
- **You need enough history.** With just over one year of prices there is only one
  52-week window, which is no better than CAGR. A shorter window gives more
  results, but they still describe just that one year. Two years or more is
  better.
- **Size the window to the history.** Use 1/5 of the history, but no more than 52
  weeks. A window that is too long lets the middle of the period decide the
  result.
- **The windows overlap.** Neighbouring windows share 51 of their 52 weeks, so
  105 windows are not 105 independent opinions. Think of the gmean as a smoothed
  view of the same history rather than as extra evidence.
- **It describes the past.** These numbers summarise how a stock behaved in a
  given period. They are not a forecast.

---

## In one sentence each

- **CAGR**: steady yearly growth from the first price to the last. Simple, but
  blind to the journey and sensitive to the exact dates.
- **Sliding 52-week window**: every "bought a year ago, sold today" result in
  the history, one per week. On less than 5 years of prices, use a shorter
  window (1/5 of the history), so that the middle doesn't count too much.
- **Gmean**: the typical one of those results, computed so that losses count
  properly.
- **Std**: how spread out those results are, i.e. how bumpy the ride was.
- **Sharpe**: (gmean − 4%) / std, the growth beyond a safe 4% for each unit of
  bumpiness. Higher is better.
