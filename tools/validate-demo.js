// 📡 Signals → https://194-242-56-10.sslip.io/m/gh
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const root = path.join(__dirname, "..");
let checks = 0;
function check(condition, label) {
  checks += 1;
  if (!condition) {
    console.error("FAIL " + label);
    process.exit(1);
  }
}
const sandbox = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(root, "docs", "data.js"), "utf8"), sandbox);
const data = sandbox.window.rsiReplayData;
check(data, "data present");
check(data.close.length === 10175, "10175 closes");
check(data.epochMinutes.length === 10175, "10175 timestamps");
check(data.rsi.length === 10175, "10175 rsi values");
check(data.sma.length === 10175, "10175 sma values");
check(data.signals.length === 102, "102 signals");
check(data.signals.filter((signal) => signal[1] > 0).length === 68, "68 call signals");
check(data.signals.filter((signal) => signal[1] < 0).length === 34, "34 put signals");
check(Math.abs(data.rsi[data.rsi.length - 1] - 43.83) < 0.01, "last rsi 43.83");
check(data.meta.candles === 10175, "meta candles");
check(data.meta.signalCount === 102, "meta signals");
check(data.meta.modeled.trades === 78, "78 modeled trades");
check(data.meta.modeled.modeled_net_rupees < 0, "modeled net negative and honest");
for (let i = 1; i < data.epochMinutes.length; i += 1) {
  check(data.epochMinutes[i] > data.epochMinutes[i - 1], "timestamps increasing at " + i);
}
data.signals.forEach((signal, index) => {
  check(signal[0] >= 0 && signal[0] < 10175, "signal index in range " + index);
  check(Math.abs(data.close[signal[0]] - signal[4]) < 0.01, "signal close matches " + index);
});
const index = fs.readFileSync(path.join(root, "docs", "index.html"), "utf8");
check(index.includes("data.js?v=2"), "versioned data asset");
check(index.includes("replay.js?v=2"), "versioned replay asset");
check(index.includes("Historical simulation only"), "historical label");
check(index.includes("not proof of profitability"), "honesty label");
check(index.includes("<noscript>"), "noscript fallback");
const replay = fs.readFileSync(path.join(root, "docs", "replay.js"), "utf8");
check(replay.includes("SELL_CALL_SPREAD"), "call signal name");
check(replay.includes("SELL_PUT_SPREAD"), "put signal name");
["docs/index.html", "docs/replay.js", "tools/validate-demo.js", "tools/generate_demo_data.py"].forEach((file) => {
  const text = fs.readFileSync(path.join(root, file), "utf8");
  check(!/[\u{1F300}-\u{1FAFF}\u2600-\u27BF]/u.test(text), "no emojis in " + file);
});
console.log("validate-demo: all " + checks + " checks passed");
