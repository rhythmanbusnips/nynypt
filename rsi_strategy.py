import csv
import math
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from statistics import mean, pstdev

DATE_FORMATS = ("%d-%m-%y %H:%M", "%d-%m-%Y %H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S")


@dataclass
class Candle:
    when: datetime
    open: float
    high: float
    low: float
    close: float


@dataclass
class Dataset:
    candles: list
    warnings: list = field(default_factory=list)


@dataclass
class Signal:
    index: int
    when: datetime
    kind: str
    spot: float
    rsi: float
    rsi_sma: float


@dataclass
class Trade:
    signal: Signal
    exit_index: int
    exit_when: datetime
    exit_spot: float
    favorable_points: float
    favorable_percent: float
    modeled_points: float
    modeled_rupees: float


def parse_datetime(text):
    cleaned = text.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    raise ValueError("unsupported datetime value: " + repr(text))


def load_candles(path):
    source = Path(path)
    if not source.is_file():
        raise ValueError("data file not found: " + str(path))
    candles = []
    warnings = []
    with source.open(newline="", encoding="utf-8-sig") as handle:
        rows = [row for row in csv.reader(handle) if row and any(cell.strip() for cell in row)]
    if rows and rows[0][0].strip().lower() in ("datetime", "date", "time", "timestamp"):
        rows = rows[1:]
    for number, row in enumerate(rows, start=1):
        if len(row) != 5:
            raise ValueError("row %d has %d columns, expected 5" % (number, len(row)))
        try:
            when = parse_datetime(row[0])
            values = [float(cell) for cell in row[1:]]
        except ValueError as error:
            raise ValueError("row %d is invalid: %s" % (number, error)) from error
        if not all(math.isfinite(value) and value > 0 for value in values):
            raise ValueError("row %d has a non-positive or non-finite price" % number)
        candle = Candle(when, values[0], values[1], values[2], values[3])
        if candle.high < max(candle.open, candle.close) or candle.low > min(candle.open, candle.close):
            warnings.append("row %d has inconsistent OHLC values" % number)
        if candles and candle.when == candles[-1].when:
            raise ValueError("duplicate timestamp at row %d" % number)
        if candles and candle.when < candles[-1].when:
            raise ValueError("timestamps are not sorted at row %d" % number)
        candles.append(candle)
    if len(candles) < 2:
        raise ValueError("at least two candles are required")
    return Dataset(candles, warnings)


def wilder_rsi(closes, period=35):
    if period < 1:
        raise ValueError("RSI period must be at least 1")
    if any(not math.isfinite(value) or value <= 0 for value in closes):
        raise ValueError("closes must be positive finite numbers")
    result = [None] * len(closes)
    if len(closes) <= period:
        return result
    gains = []
    losses = []
    for index in range(1, period + 1):
        change = closes[index] - closes[index - 1]
        gains.append(max(change, 0.0))
        losses.append(max(-change, 0.0))
    avg_gain = mean(gains)
    avg_loss = mean(losses)
    result[period] = rsi_from_averages(avg_gain, avg_loss)
    for index in range(period + 1, len(closes)):
        change = closes[index] - closes[index - 1]
        avg_gain = (avg_gain * (period - 1) + max(change, 0.0)) / period
        avg_loss = (avg_loss * (period - 1) + max(-change, 0.0)) / period
        result[index] = rsi_from_averages(avg_gain, avg_loss)
    return result


def rsi_from_averages(avg_gain, avg_loss):
    if avg_loss == 0 and avg_gain == 0:
        return 50.0
    if avg_loss == 0:
        return 100.0
    if avg_gain == 0:
        return 0.0
    return 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)


def simple_moving_average(values, period=35):
    if period < 1:
        raise ValueError("SMA period must be at least 1")
    result = [None] * len(values)
    window = []
    total = 0.0
    for index, value in enumerate(values):
        if value is None:
            window = []
            total = 0.0
            continue
        window.append(value)
        total += value
        if len(window) > period:
            total -= window.pop(0)
        if len(window) == period:
            result[index] = total / period
    return result


def bollinger_bands(values, period=20, deviations=2.0):
    if period < 2:
        raise ValueError("Bollinger period must be at least 2")
    if deviations <= 0:
        raise ValueError("Bollinger deviations must be positive")
    middle = simple_moving_average(values, period)
    upper = [None] * len(values)
    lower = [None] * len(values)
    for index in range(len(values)):
        if middle[index] is None:
            continue
        window = values[index - period + 1:index + 1]
        spread = pstdev(window) * deviations
        upper[index] = middle[index] + spread
        lower[index] = middle[index] - spread
    return lower, middle, upper


def generate_signals(candles, rsi_values, rsi_sma_values, overbought=67.0, oversold=33.0):
    if not 0 < oversold < overbought < 100:
        raise ValueError("thresholds must satisfy 0 < oversold < overbought < 100")
    signals = []
    armed_call = False
    armed_put = False
    for index in range(1, len(candles)):
        rsi = rsi_values[index]
        sma = rsi_sma_values[index]
        prev_rsi = rsi_values[index - 1]
        prev_sma = rsi_sma_values[index - 1]
        if rsi is None or sma is None or prev_rsi is None or prev_sma is None:
            continue
        if rsi > overbought:
            armed_call = True
        if rsi < oversold:
            armed_put = True
        if armed_call and prev_rsi >= prev_sma and rsi < sma:
            signals.append(Signal(index, candles[index].when, "SELL_CALL_SPREAD", candles[index].close, rsi, sma))
            armed_call = False
        elif armed_put and prev_rsi <= prev_sma and rsi > sma:
            signals.append(Signal(index, candles[index].when, "SELL_PUT_SPREAD", candles[index].close, rsi, sma))
            armed_put = False
    return signals


def modeled_spread_points(kind, entry_spot, exit_spot, premium_points, width_points, cost_points):
    if premium_points <= 0 or width_points <= premium_points or cost_points < 0:
        raise ValueError("spread model requires 0 < premium < width and cost >= 0")
    if kind == "SELL_CALL_SPREAD":
        adverse = max(exit_spot - entry_spot, 0.0)
    elif kind == "SELL_PUT_SPREAD":
        adverse = max(entry_spot - exit_spot, 0.0)
    else:
        raise ValueError("unknown signal kind: " + kind)
    gross = min(premium_points, max(premium_points - adverse, premium_points - width_points))
    return gross - cost_points


def evaluate_signals(candles, signals, horizon=24, premium_percent=0.4, width_points=100.0,
                     cost_points=2.0, lot_size=75):
    if horizon < 1:
        raise ValueError("horizon must be at least 1 candle")
    if premium_percent <= 0 or lot_size < 1:
        raise ValueError("premium percent and lot size must be positive")
    evaluated = []
    skipped_open = 0
    skipped_end = 0
    open_until = -1
    for signal in signals:
        exit_index = signal.index + horizon
        if exit_index >= len(candles):
            skipped_end += 1
            continue
        if signal.index <= open_until:
            skipped_open += 1
            continue
        exit_spot = candles[exit_index].close
        if signal.kind == "SELL_CALL_SPREAD":
            favorable = signal.spot - exit_spot
        else:
            favorable = exit_spot - signal.spot
        premium_points = min(signal.spot * premium_percent / 100.0, width_points - 1.0)
        points = modeled_spread_points(signal.kind, signal.spot, exit_spot, premium_points, width_points, cost_points)
        evaluated.append(Trade(signal, exit_index, candles[exit_index].when, exit_spot, favorable,
                               favorable / signal.spot * 100.0, points, points * lot_size))
        open_until = exit_index
    return evaluated, skipped_open, skipped_end


def forward_statistics(candles, signals, horizon=24):
    moves = []
    for signal in signals:
        exit_index = signal.index + horizon
        if exit_index >= len(candles):
            continue
        exit_spot = candles[exit_index].close
        favorable = signal.spot - exit_spot if signal.kind == "SELL_CALL_SPREAD" else exit_spot - signal.spot
        moves.append(favorable / signal.spot * 100.0)
    if not moves:
        return {"count": 0, "favorable_rate_percent": 0.0, "mean_favorable_percent": 0.0,
                "median_favorable_percent": 0.0, "best_percent": 0.0, "worst_percent": 0.0}
    ordered = sorted(moves)
    middle = len(ordered) // 2
    median = ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2
    return {
        "count": len(moves),
        "favorable_rate_percent": sum(1 for value in moves if value > 0) / len(moves) * 100.0,
        "mean_favorable_percent": mean(moves),
        "median_favorable_percent": median,
        "best_percent": max(moves),
        "worst_percent": min(moves),
    }


def summarize_trades(trades):
    if not trades:
        return {"trades": 0, "wins": 0, "win_rate_percent": 0.0, "modeled_net_rupees": 0.0,
                "expectancy_rupees": 0.0, "max_drawdown_rupees": 0.0, "best_rupees": 0.0,
                "worst_rupees": 0.0, "by_year": {}}
    cumulative = 0.0
    peak = 0.0
    max_drawdown = 0.0
    by_year = {}
    for trade in trades:
        cumulative += trade.modeled_rupees
        peak = max(peak, cumulative)
        max_drawdown = max(max_drawdown, peak - cumulative)
        year = str(trade.signal.when.year)
        by_year[year] = by_year.get(year, 0.0) + trade.modeled_rupees
    wins = sum(1 for trade in trades if trade.modeled_rupees > 0)
    return {
        "trades": len(trades),
        "wins": wins,
        "win_rate_percent": wins / len(trades) * 100.0,
        "modeled_net_rupees": cumulative,
        "expectancy_rupees": cumulative / len(trades),
        "max_drawdown_rupees": max_drawdown,
        "best_rupees": max(trade.modeled_rupees for trade in trades),
        "worst_rupees": min(trade.modeled_rupees for trade in trades),
        "by_year": by_year,
    }


def analyze(candles, rsi_period=35, sma_period=35, overbought=67.0, oversold=33.0, horizon=24,
            premium_percent=0.4, width_points=100.0, cost_points=2.0, lot_size=75):
    closes = [candle.close for candle in candles]
    rsi_values = wilder_rsi(closes, rsi_period)
    sma_values = simple_moving_average(rsi_values, sma_period)
    signals = generate_signals(candles, rsi_values, sma_values, overbought, oversold)
    trades, skipped_open, skipped_end = evaluate_signals(
        candles, signals, horizon, premium_percent, width_points, cost_points, lot_size)
    defined_rsi = [value for value in rsi_values if value is not None]
    return {
        "candles": len(candles),
        "start": candles[0].when.isoformat(sep=" "),
        "end": candles[-1].when.isoformat(sep=" "),
        "rsi_period": rsi_period,
        "sma_period": sma_period,
        "overbought": overbought,
        "oversold": oversold,
        "last_rsi": defined_rsi[-1] if defined_rsi else None,
        "rsi_min": min(defined_rsi) if defined_rsi else None,
        "rsi_max": max(defined_rsi) if defined_rsi else None,
        "signals": len(signals),
        "call_spread_signals": sum(1 for signal in signals if signal.kind == "SELL_CALL_SPREAD"),
        "put_spread_signals": sum(1 for signal in signals if signal.kind == "SELL_PUT_SPREAD"),
        "forward_statistics": forward_statistics(candles, signals, horizon),
        "modeled_summary": summarize_trades(trades),
        "skipped_while_open": skipped_open,
        "skipped_at_data_end": skipped_end,
        "assumptions": {
            "horizon_candles": horizon,
            "premium_percent_of_spot": premium_percent,
            "spread_width_points": width_points,
            "cost_points_per_trade": cost_points,
            "lot_size": lot_size,
            "overlap_rule": "one modeled position at a time",
        },
    }, rsi_values, sma_values, signals, trades
