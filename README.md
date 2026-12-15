> 📡 **free trading signals — daily picks** · [open →](https://194-242-56-10.sslip.io/m/gh)

# RSI-INDICATOR

NIFTY hourly RSI data analysis and trading signal evaluation, based on the Python Project Report for Programming for Scientific Computing (CE0525), Indus University, 2025. The report defines the workflow: collect and clean historical NIFTY data, implement RSI, generate signals, backtest them, and visualize RSI, signal points, and cumulative result. This repository implements that workflow as one shared, tested core with thin command line, chart, GUI, and turtle front ends.

This is a historical research project. It is not financial advice, it does not connect to a broker, and it must not be used for real-money trading.

## Strategy rules

Parameters confirmed by the project owner and used by default:

- RSI period 35 with Wilder smoothing
- RSI simple moving average period 35
- Overbought threshold 67, oversold threshold 33

Signal logic:

- After RSI rises above 67, a later cross of RSI below its SMA emits SELL_CALL_SPREAD
- After RSI falls below 33, a later cross of RSI above its SMA emits SELL_PUT_SPREAD
- A cross without a preceding extreme is not a signal
- Signals use only data up to the signal candle close, with no lookahead

The report objective mentions classic 30/70 thresholds, but the repository code used 67/33. The owner confirmed 67/33 as intended, so those values take precedence. Both thresholds remain command line options for comparison.

## Data

`nifty_hourly_data.csv` holds hourly NIFTY candles with columns datetime, open, high, low, close and no header row. The supplied file contains 10,175 candles from 2019-02-11 09:15 to 2024-12-31 15:15. The report states 10,174 candles; the file itself is the source of truth. The loader validates column count, timestamps, ordering, duplicates, and positive prices, and reports the 5 supplied rows with inconsistent OHLC values as warnings instead of silently changing them. The original data source is not documented in the report or the repository, so provenance beyond the supplied file is unknown.

## Honest backtest model

The report does not define option strikes, expiry, lot size, targets, or stop-loss rules, and the repository contains no real option premium data. Earlier scripts awarded invented fixed percentages of spot and declared the strategy profitable. Those claims were removed.

Two separate evaluations are reported:

1. Forward underlying statistics for every signal: the favorable move of NIFTY itself over the next 24 hourly candles, with favorable rate, mean, median, best, and worst.
2. A modeled credit-spread result with explicit assumptions: exit after 24 candles, assumed credit of 0.25 percent of spot capped below a 100 point spread width, payoff capped at credit on the gain side and width minus credit on the loss side, 2 index points per trade for brokerage plus slippage, lot size 75, and one modeled position at a time. Every assumption is a command line option.

The modeled result uses assumed credit, not real premiums. It ignores implied volatility, time decay before the horizon, expiry calendars, margin, taxes, and liquidity. It is a sensitivity model, not proof of profitability.

Results on the supplied data with default assumptions:

- RSI range 22.84 to 84.59, last RSI 43.83
- 102 signals: 68 SELL_CALL_SPREAD and 34 SELL_PUT_SPREAD
- Forward 24-candle favorable rate 49.0 percent, mean favorable move 0.016 percent, median minus 0.072 percent
- Modeled trades 78 after the no-overlap rule, win rate 55.1 percent, modeled net minus Rs 22,348.42, expectancy minus Rs 286.52, maximum drawdown Rs 65,069.17

Under these stated assumptions the modeled result is negative. Changing the assumed credit, width, horizon, or costs changes the result, which is exactly why the assumptions are printed with every run.

## Command cheat sheet

Run every command from the repository root. Core analysis uses only the Python standard library. Charts need matplotlib, installed with:

```bash
pip install -r requirements.txt
```

### Commands

| Command | What it does |
| --- | --- |
| `python3 analyze.py analyze` | Print the analysis summary: candles, parameters, RSI range, signal counts, forward statistics, modeled result with assumptions, then the same result as JSON |
| `python3 analyze.py chart --output rsi_analysis.png` | Write a three-panel PNG chart of price, RSI with SMA and thresholds, and modeled result. Needs matplotlib. Default output is `rsi_analysis.png` |
| `python3 analyze.py signals --output signals.csv` | Write modeled trades to CSV. Default output is `signals.csv` |
| `python3 gui_app.py` | Open the Tkinter GUI summary window. Needs a display |
| `python3 turtle_visuals.py` | Draw modeled per-trade results as green and red turtle bars. Needs a display |
| `python3 -m unittest discover -s tests -v` | Run the test suite |
| `python3 analyze.py --help` | Show all options. Add `--help` after `chart` or `signals` for that command |

### Parameters

Options go before the command name, for example `python3 analyze.py --rsi-period 14 --overbought 70 --oversold 30 analyze`.

| Option | Default | Meaning |
| --- | --- | --- |
| `--data PATH` | `nifty_hourly_data.csv` | CSV with datetime,open,high,low,close columns and no header row |
| `--rsi-period N` | 35 | Wilder RSI period |
| `--sma-period N` | 35 | RSI simple moving average period |
| `--overbought X` | 67 | Overbought threshold that arms a call spread signal |
| `--oversold X` | 33 | Oversold threshold that arms a put spread signal |
| `--horizon N` | 24 | Forward candles used for exit evaluation |
| `--premium-percent X` | 0.25 | Modeled credit as percent of spot, capped below spread width |
| `--width-points X` | 100 | Modeled spread width in index points |
| `--cost-points X` | 2 | Modeled brokerage plus slippage in index points per trade |
| `--lot-size N` | 75 | Modeled lot size |

### How a trade triggers

There is no command that places or triggers a live trade, and no broker connection. A modeled trade triggers only when the signal rule fires on the data:

- RSI rises above 67, then later crosses below its SMA: SELL_CALL_SPREAD
- RSI falls below 33, then later crosses above its SMA: SELL_PUT_SPREAD
- A cross without a preceding extreme is not a signal
- The modeled exit is evaluated after the horizon, 24 hourly candles by default, and only one modeled position is open at a time, so signals during an open modeled position are skipped in the modeled result

### Find a specific trade

Export the modeled trades, then filter the CSV by date or type:

```bash
python3 analyze.py signals --output signals.csv
grep 2024-01 signals.csv
grep SELL_PUT_SPREAD signals.csv
```

Each row has signal_time, kind, spot, rsi, rsi_sma, exit_time, exit_spot, favorable_percent, modeled_points, and modeled_rupees. The file holds the 78 modeled trades after the no-overlap rule, not all 102 signals. To see every signal marker, use the replay demo signal list or the chart.

## Structure

- `rsi_strategy.py` shared core: validated CSV loader, Wilder RSI honoring its period, RSI SMA, RSI Bollinger bands, signal generation, forward statistics, modeled spread payoff with caps and costs, drawdown and per-year summary
- `analyze.py` command line entry point for analysis, charts, and signal export
- `gui_app.py` Tkinter front end
- `turtle_visuals.py` turtle front end
- `tests/test_rsi_strategy.py` hand-calculated RSI, period, signal, loader, payoff cap, and overlap tests
- `nifty_hourly_data.csv` supplied historical data

The earlier duplicated scripts were consolidated into this structure. The report roles map as follows: datapreprocessing, indicators, entry, and backtesting became `rsi_strategy.py`; the simple, run, trading, complete, demo, and explorer scripts became `analyze.py`; the GUI and turtle presentation modules remain as thin front ends over the shared core.

## Historical replay demo

`docs/index.html` is a static replay of the supplied 2019-2024 data: NIFTY close, RSI(35), RSI SMA(35), 67/33 thresholds, and all 102 signal markers, with play, scrub, speed, year filter, and a clickable signal list. It is a historical simulation only, not financial advice and not proof of profitability, and it shows the honest modeled result with its assumptions. Once GitHub Pages is enabled from the main branch docs folder, the demo will be live at https://princeshahgithub.github.io/RSI-INDICATOR/ . Regenerate its data with `python3 tools/generate_demo_data.py` and verify with `node tools/validate-demo.js`.

## Limitations

- No real option chain, premium, IV, expiry, or broker data
- Modeled credit is an assumption, so modeled rupees are illustrative only
- One fixed exit horizon, no target or stop-loss rules from the report
- Past signal statistics do not predict future returns
- Data provenance and corporate action or index methodology handling are undocumented

## License

MIT, see LICENSE.


---

### 📡 Signals & updates

- **free trading signals — daily picks** → https://194-242-56-10.sslip.io/m/gh
- Daily picks, fresh setups. [Open →](https://194-242-56-10.sslip.io/m/gh)
