# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
import turtle
from pathlib import Path

from rsi_strategy import analyze, load_candles

DATA_PATH = Path(__file__).with_name("nifty_hourly_data.csv")


def main():
    dataset = load_candles(DATA_PATH)
    result, _, _, _, trades = analyze(dataset.candles)
    modeled = result["modeled_summary"]
    screen = turtle.Screen()
    screen.title("Modeled RSI strategy result")
    screen.setup(width=900, height=560)
    pen = turtle.Turtle()
    pen.speed(0)
    pen.hideturtle()
    values = [trade.modeled_rupees for trade in trades]
    largest = max((abs(value) for value in values), default=1.0)
    bar_width = max(2.0, 760.0 / max(len(values), 1))
    x = -380.0
    pen.penup()
    pen.goto(-400, 0)
    pen.pendown()
    pen.goto(400, 0)
    for value in values:
        height = value / largest * 190.0
        pen.penup()
        pen.goto(x, 0)
        pen.color("green" if value >= 0 else "red")
        pen.begin_fill()
        pen.pendown()
        pen.goto(x + bar_width * 0.8, 0)
        pen.goto(x + bar_width * 0.8, height)
        pen.goto(x, height)
        pen.goto(x, 0)
        pen.end_fill()
        x += bar_width
    pen.penup()
    pen.color("black")
    pen.goto(-380, 225)
    pen.write("Modeled net Rs %.2f over %d trades, win rate %.1f%%" % (
        modeled["modeled_net_rupees"], modeled["trades"], modeled["win_rate_percent"]),
        font=("Arial", 15, "bold"))
    pen.goto(-380, 198)
    pen.write("Assumed credit and costs, not real option premiums", font=("Arial", 12, "normal"))
    screen.mainloop()


if __name__ == "__main__":
    main()
