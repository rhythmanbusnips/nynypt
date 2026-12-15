# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
import json
import sys
from datetime import timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rsi_strategy import analyze, load_candles


def rounded(value):
    return None if value is None else round(value, 2)


def main():
    root = Path(__file__).resolve().parent.parent
    dataset = load_candles(root / "nifty_hourly_data.csv")
    summary, rsi_values, sma_values, signals, trades = analyze(
        dataset.candles, premium_percent=0.25)
    payload = {
        "meta": {
            "source": "nifty_hourly_data.csv supplied in this repository",
            "provenance": "Original data source not documented in the report or repository",
            "candles": summary["candles"],
            "start": summary["start"],
            "end": summary["end"],
            "rsiPeriod": summary["rsi_period"],
            "smaPeriod": summary["sma_period"],
            "overbought": summary["overbought"],
            "oversold": summary["oversold"],
            "rsiMin": rounded(summary["rsi_min"]),
            "rsiMax": rounded(summary["rsi_max"]),
            "lastRsi": rounded(summary["last_rsi"]),
            "signalCount": summary["signals"],
            "callSignals": summary["call_spread_signals"],
            "putSignals": summary["put_spread_signals"],
            "forward": summary["forward_statistics"],
            "modeled": summary["modeled_summary"],
            "assumptions": summary["assumptions"],
            "warnings": len(dataset.warnings),
        },
        "epochMinutes": [
            int(candle.when.replace(tzinfo=timezone.utc).timestamp() // 60)
            for candle in dataset.candles
        ],
        "close": [round(candle.close, 2) for candle in dataset.candles],
        "rsi": [rounded(value) for value in rsi_values],
        "sma": [rounded(value) for value in sma_values],
        "signals": [
            [signal.index, 1 if signal.kind == "SELL_CALL_SPREAD" else -1,
             rounded(signal.rsi), rounded(signal.rsi_sma), round(signal.spot, 2)]
            for signal in signals
        ],
    }
    target = root / "docs" / "data.js"
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        "window.rsiReplayData = " + json.dumps(payload, separators=(",", ":")) + ";\n",
        encoding="utf-8")
    print("wrote", target, "candles", summary["candles"], "signals", summary["signals"])


if __name__ == "__main__":
    main()
