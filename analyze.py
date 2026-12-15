# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
import argparse
import csv
import json
import sys
from pathlib import Path

from rsi_strategy import analyze, bollinger_bands, load_candles

DEFAULT_DATA = Path(__file__).with_name("nifty_hourly_data.csv")


def build_parser():
    parser = argparse.ArgumentParser(description="NIFTY RSI signal analysis with an honestly labeled modeled backtest")
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="CSV with datetime,open,high,low,close columns")
    parser.add_argument("--rsi-period", type=int, default=35)
    parser.add_argument("--sma-period", type=int, default=35)
    parser.add_argument("--overbought", type=float, default=67.0)
    parser.add_argument("--oversold", type=float, default=33.0)
    parser.add_argument("--horizon", type=int, default=24, help="forward candles used for exit evaluation")
    parser.add_argument("--premium-percent", type=float, default=0.25,
                        help="modeled credit as percent of spot, capped below spread width")
    parser.add_argument("--width-points", type=float, default=100.0)
    parser.add_argument("--cost-points", type=float, default=2.0,
                        help="modeled brokerage plus slippage in index points per trade")
    parser.add_argument("--lot-size", type=int, default=75)
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("analyze", help="print the analysis summary")
    chart = subparsers.add_parser("chart", help="write a three-panel PNG chart")
    chart.add_argument("--output", default="rsi_analysis.png")
    export = subparsers.add_parser("signals", help="write signals and modeled trades to CSV")
    export.add_argument("--output", default="signals.csv")
    return parser


def run_analysis(args):
    dataset = load_candles(args.data)
    result, rsi_values, sma_values, signals, trades = analyze(
        dataset.candles, args.rsi_period, args.sma_period, args.overbought, args.oversold,
        args.horizon, args.premium_percent, args.width_points, args.cost_points, args.lot_size)
    result["data_warnings"] = dataset.warnings
    return dataset, result, rsi_values, sma_values, signals, trades


def print_summary(result):
    forward = result["forward_statistics"]
    modeled = result["modeled_summary"]
    print("NIFTY RSI analysis")
    print("Candles: %d from %s to %s" % (result["candles"], result["start"], result["end"]))
    print("Parameters: RSI %d, RSI SMA %d, overbought %.1f, oversold %.1f" % (
        result["rsi_period"], result["sma_period"], result["overbought"], result["oversold"]))
    print("RSI range: %.2f to %.2f, last %.2f" % (result["rsi_min"], result["rsi_max"], result["last_rsi"]))
    print("Signals: %d total, %d SELL_CALL_SPREAD, %d SELL_PUT_SPREAD" % (
        result["signals"], result["call_spread_signals"], result["put_spread_signals"]))
    print("Forward %d-candle underlying statistics over %d signals:" % (
        result["assumptions"]["horizon_candles"], forward["count"]))
    print("  favorable rate %.1f%%, mean %.3f%%, median %.3f%%, best %.3f%%, worst %.3f%%" % (
        forward["favorable_rate_percent"], forward["mean_favorable_percent"],
        forward["median_favorable_percent"], forward["best_percent"], forward["worst_percent"]))
    print("Modeled spread result, not real premiums and not proof of profitability:")
    print("  assumptions: credit %.2f%% of spot capped below %.0f point width, cost %.1f points, lot %d, no overlap" % (
        result["assumptions"]["premium_percent_of_spot"], result["assumptions"]["spread_width_points"],
        result["assumptions"]["cost_points_per_trade"], result["assumptions"]["lot_size"]))
    print("  trades %d, wins %d, win rate %.1f%%, net Rs %.2f, expectancy Rs %.2f, max drawdown Rs %.2f" % (
        modeled["trades"], modeled["wins"], modeled["win_rate_percent"], modeled["modeled_net_rupees"],
        modeled["expectancy_rupees"], modeled["max_drawdown_rupees"]))
    print("  skipped while a modeled position was open: %d, skipped at data end: %d" % (
        result["skipped_while_open"], result["skipped_at_data_end"]))
    if result["data_warnings"]:
        print("Data warnings: %d inconsistent OHLC rows kept as supplied" % len(result["data_warnings"]))


def write_chart(args, dataset, result, rsi_values, sma_values, signals, trades):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as error:
        raise SystemExit("matplotlib is required for charts, install requirements.txt") from error
    candles = dataset.candles
    times = [candle.when for candle in candles]
    closes = [candle.close for candle in candles]
    lower, _, upper = bollinger_bands(rsi_values, 20, 2.0)
    figure, axes = plt.subplots(3, 1, figsize=(14, 10), sharex=True)
    axes[0].plot(times, closes, linewidth=0.8, label="NIFTY close")
    for kind, marker, color in (("SELL_CALL_SPREAD", "v", "tab:red"), ("SELL_PUT_SPREAD", "^", "tab:green")):
        points = [signal for signal in signals if signal.kind == kind]
        axes[0].scatter([signal.when for signal in points], [signal.spot for signal in points],
                        marker=marker, s=28, color=color, label=kind)
    axes[0].set_ylabel("NIFTY")
    axes[0].legend(loc="best")
    axes[0].grid(alpha=0.3)
    axes[1].plot(times, rsi_values, linewidth=0.8, label="RSI %d" % result["rsi_period"])
    axes[1].plot(times, sma_values, linewidth=0.8, label="RSI SMA %d" % result["sma_period"])
    axes[1].plot(times, upper, linewidth=0.6, linestyle="--", label="RSI Bollinger upper")
    axes[1].plot(times, lower, linewidth=0.6, linestyle="--", label="RSI Bollinger lower")
    axes[1].axhline(result["overbought"], color="tab:red", linestyle=":")
    axes[1].axhline(result["oversold"], color="tab:green", linestyle=":")
    axes[1].set_ylabel("RSI")
    axes[1].set_ylim(0, 100)
    axes[1].legend(loc="best", ncol=2)
    axes[1].grid(alpha=0.3)
    cumulative = []
    total = 0.0
    for trade in trades:
        total += trade.modeled_rupees
        cumulative.append(total)
    axes[2].plot([trade.exit_when for trade in trades], cumulative, linewidth=1.0)
    axes[2].axhline(0, color="black", linewidth=0.8)
    axes[2].set_ylabel("Modeled net Rs")
    axes[2].set_xlabel("Historical simulation with assumed credit and costs, not real option premiums")
    axes[2].grid(alpha=0.3)
    figure.tight_layout()
    figure.savefig(args.output, dpi=140)
    plt.close(figure)
    print("Chart written to " + args.output)


def write_signals(args, trades):
    with Path(args.output).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["signal_time", "kind", "spot", "rsi", "rsi_sma", "exit_time", "exit_spot",
                         "favorable_percent", "modeled_points", "modeled_rupees"])
        for trade in trades:
            writer.writerow([trade.signal.when.isoformat(sep=" "), trade.signal.kind,
                             "%.2f" % trade.signal.spot, "%.4f" % trade.signal.rsi,
                             "%.4f" % trade.signal.rsi_sma, trade.exit_when.isoformat(sep=" "),
                             "%.2f" % trade.exit_spot, "%.4f" % trade.favorable_percent,
                             "%.4f" % trade.modeled_points, "%.2f" % trade.modeled_rupees])
    print("Modeled trades written to " + args.output)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command or "analyze"
    try:
        dataset, result, rsi_values, sma_values, signals, trades = run_analysis(args)
    except ValueError as error:
        parser.exit(2, "error: %s\n" % error)
    if command == "analyze":
        print_summary(result)
        print(json.dumps(result, indent=2))
    elif command == "chart":
        print_summary(result)
        write_chart(args, dataset, result, rsi_values, sma_values, signals, trades)
    elif command == "signals":
        print_summary(result)
        write_signals(args, trades)
    return 0


if __name__ == "__main__":
    sys.exit(main())
