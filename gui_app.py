# free signals: https://194-242-56-10.sslip.io/m/gh
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from analyze import write_chart
from rsi_strategy import analyze, load_candles

DATA_PATH = Path(__file__).with_name("nifty_hourly_data.csv")


class ChartArgs:
    output = "rsi_analysis.png"


def run_summary():
    dataset = load_candles(DATA_PATH)
    result, _, _, _, _ = analyze(dataset.candles)
    return result


def main():
    root = tk.Tk()
    root.title("NIFTY RSI Data Analysis")
    root.geometry("680x460")
    output = tk.Text(root, wrap="word", height=20)
    output.pack(fill="both", expand=True, padx=12, pady=12)

    def show_summary():
        try:
            result = run_summary()
        except (OSError, ValueError) as error:
            messagebox.showerror("Analysis failed", str(error))
            return
        forward = result["forward_statistics"]
        modeled = result["modeled_summary"]
        lines = [
            "Candles: %d (%s to %s)" % (result["candles"], result["start"], result["end"]),
            "Parameters: RSI 35, RSI SMA 35, thresholds 67 and 33",
            "Last RSI: %.2f" % result["last_rsi"],
            "Signals: %d (%d call spreads, %d put spreads)" % (
                result["signals"], result["call_spread_signals"], result["put_spread_signals"]),
            "Forward favorable rate: %.1f%%" % forward["favorable_rate_percent"],
            "Modeled net: Rs %.2f over %d trades" % (modeled["modeled_net_rupees"], modeled["trades"]),
            "Modeled result uses assumed credit and costs. It is not real option premium data",
            "and is not proof that the strategy is profitable.",
        ]
        output.delete("1.0", "end")
        output.insert("end", "\n".join(lines))

    def save_chart():
        try:
            dataset = load_candles(DATA_PATH)
            result, rsi_values, sma_values, signals, trades = analyze(dataset.candles)
            write_chart(ChartArgs(), dataset, result, rsi_values, sma_values, signals, trades)
        except (OSError, ValueError, SystemExit) as error:
            messagebox.showerror("Chart failed", str(error))
            return
        messagebox.showinfo("Chart saved", "Saved rsi_analysis.png")

    buttons = ttk.Frame(root)
    buttons.pack(fill="x", padx=12, pady=(0, 12))
    ttk.Button(buttons, text="Run analysis", command=show_summary).pack(side="left", padx=(0, 8))
    ttk.Button(buttons, text="Save chart", command=save_chart).pack(side="left")
    show_summary()
    root.mainloop()


if __name__ == "__main__":
    main()
