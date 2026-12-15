// 📡 Signals → https://194-242-56-10.sslip.io/m/gh
(function () {
  "use strict";
  var replayData = window.rsiReplayData;
  var playButton = document.getElementById("playButton");
  var speedSelect = document.getElementById("speedSelect");
  var yearSelect = document.getElementById("yearSelect");
  var scrubRange = document.getElementById("scrubRange");
  var statusLine = document.getElementById("statusLine");
  var canvas = document.getElementById("replayCanvas");
  var signalList = document.getElementById("signalList");
  if (!replayData || !canvas || !canvas.getContext) {
    statusLine.textContent = "Replay data unavailable. Summary statistics below still apply.";
    return;
  }
  var ctx = canvas.getContext("2d");
  var total = replayData.close.length;
  var cursor = total - 1;
  var rangeStart = 0;
  var rangeEnd = total - 1;
  var playing = false;
  var timer = null;
  var viewWindow = 720;

  function dateText(index) {
    var date = new Date(replayData.epochMinutes[index] * 60000);
    return date.toISOString().slice(0, 10) + " " + date.toISOString().slice(11, 16);
  }
  function yearOf(index) {
    return new Date(replayData.epochMinutes[index] * 60000).getUTCFullYear();
  }
  function signalName(code) {
    return code > 0 ? "SELL_CALL_SPREAD" : "SELL_PUT_SPREAD";
  }
  function visibleSignals() {
    return replayData.signals.filter(function (signal) {
      return signal[0] >= rangeStart && signal[0] <= rangeEnd;
    });
  }
  function renderSignalList() {
    signalList.innerHTML = "";
    visibleSignals().forEach(function (signal) {
      var item = document.createElement("li");
      var button = document.createElement("button");
      button.type = "button";
      button.className = signal[1] > 0 ? "call" : "put";
      button.textContent = dateText(signal[0]) + " " + signalName(signal[1]) +
        " close " + signal[4].toFixed(2) + " RSI " + signal[2].toFixed(2);
      button.addEventListener("click", function () {
        cursor = signal[0];
        scrubRange.value = String(cursor);
        draw();
      });
      item.appendChild(button);
      signalList.appendChild(item);
    });
  }
  var plotLeft = 78;
  var plotRight = 1020;
  function plotX(index, start, end) {
    return plotLeft + (plotRight - plotLeft) * (index - start) / Math.max(1, end - start);
  }
  function drawLine(values, top, height, minValue, maxValue, color, lineWidth, start, end) {
    ctx.beginPath();
    var started = false;
    for (var i = start; i <= end; i += 1) {
      var value = values[i];
      if (value === null || value === undefined) { started = false; continue; }
      var x = plotX(i, start, end);
      var y = top + height - height * (value - minValue) / (maxValue - minValue);
      if (!started) { ctx.moveTo(x, y); started = true; } else { ctx.lineTo(x, y); }
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = lineWidth;
    ctx.stroke();
  }
  function drawAxes(top, height, minValue, maxValue, ticks, yLabel, start, end) {
    ctx.strokeStyle = "rgba(0, 0, 0, 0.3)";
    ctx.lineWidth = 0.6;
    ticks.forEach(function (tick) {
      var y = top + height - height * (tick - minValue) / (maxValue - minValue);
      ctx.beginPath();
      ctx.moveTo(plotLeft, y);
      ctx.lineTo(plotRight, y);
      ctx.stroke();
      ctx.fillStyle = "#000000";
      ctx.font = "11px 'DejaVu Sans', Arial, sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(String(Math.round(tick)), plotLeft - 6, y + 4);
    });
    for (var g = 0; g <= 6; g += 1) {
      var gx = plotLeft + (plotRight - plotLeft) * g / 6;
      ctx.beginPath();
      ctx.moveTo(gx, top);
      ctx.lineTo(gx, top + height);
      ctx.stroke();
      var gi = Math.round(start + (end - start) * g / 6);
      ctx.save();
      ctx.translate(gx, top + height + 8);
      ctx.rotate(-Math.PI / 4);
      ctx.fillStyle = "#000000";
      ctx.font = "11px 'DejaVu Sans', Arial, sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(dateText(gi).slice(0, 7), 0, 0);
      ctx.restore();
    }
    ctx.strokeStyle = "#000000";
    ctx.lineWidth = 1;
    ctx.strokeRect(plotLeft, top, plotRight - plotLeft, height);
    ctx.save();
    ctx.translate(18, top + height / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillStyle = "#000000";
    ctx.font = "13px 'DejaVu Sans', Arial, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(yLabel, 0, 0);
    ctx.restore();
    ctx.textAlign = "left";
  }
  function drawTitle(text, y) {
    ctx.fillStyle = "#000000";
    ctx.font = "bold 16px 'DejaVu Sans', Arial, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(text, canvas.width / 2, y);
    ctx.textAlign = "left";
  }
  function drawLegend(x, y, entries) {
    var rowHeight = 19;
    var width = 196;
    ctx.fillStyle = "rgba(255, 255, 255, 0.85)";
    ctx.fillRect(x, y, width, entries.length * rowHeight + 10);
    ctx.strokeStyle = "#cccccc";
    ctx.lineWidth = 1;
    ctx.strokeRect(x, y, width, entries.length * rowHeight + 10);
    entries.forEach(function (entry, row) {
      var cy = y + 15 + row * rowHeight;
      if (entry.marker) {
        drawMarker(x + 16, cy - 4, entry.color, entry.marker);
      } else {
        ctx.strokeStyle = entry.color;
        ctx.lineWidth = 1.5;
        ctx.setLineDash(entry.dashed ? [6, 4] : []);
        ctx.beginPath();
        ctx.moveTo(x + 8, cy - 4);
        ctx.lineTo(x + 26, cy - 4);
        ctx.stroke();
        ctx.setLineDash([]);
      }
      ctx.fillStyle = "#000000";
      ctx.font = "12px 'DejaVu Sans', Arial, sans-serif";
      ctx.textAlign = "left";
      ctx.fillText(entry.label, x + 34, cy);
    });
  }
  function drawMarker(x, y, color, direction) {
    ctx.fillStyle = color;
    ctx.beginPath();
    if (direction > 0) {
      ctx.moveTo(x - 6, y - 6);
      ctx.lineTo(x + 6, y - 6);
      ctx.lineTo(x, y + 7);
    } else {
      ctx.moveTo(x - 6, y + 6);
      ctx.lineTo(x + 6, y + 6);
      ctx.lineTo(x, y - 7);
    }
    ctx.closePath();
    ctx.fill();
  }
  function draw() {
    var end = Math.min(cursor, rangeEnd);
    var start = Math.max(rangeStart, end - viewWindow + 1);
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    var minClose = Infinity;
    var maxClose = -Infinity;
    for (var i = start; i <= end; i += 1) {
      minClose = Math.min(minClose, replayData.close[i]);
      maxClose = Math.max(maxClose, replayData.close[i]);
    }
    var pad = Math.max(10, (maxClose - minClose) * 0.05);
    var priceMin = minClose - pad;
    var priceMax = maxClose + pad;
    var priceTicks = [];
    for (var t = 0; t <= 4; t += 1) { priceTicks.push(priceMin + (priceMax - priceMin) * t / 4); }
    drawTitle("NIFTY Price with RSI Trading Signals", 24);
    drawAxes(36, 238, priceMin, priceMax, priceTicks, "Price (₹)", start, end);
    drawLine(replayData.close, 36, 238, priceMin, priceMax, "blue", 1, start, end);
    drawTitle("RSI Analysis with Trading Signals", 352);
    drawAxes(364, 238, 0, 100, [0, 20, 40, 60, 80, 100], "RSI Value", start, end);
    drawLine(replayData.rsi, 364, 238, 0, 100, "purple", 1.5, start, end);
    drawLine(replayData.sma, 364, 238, 0, 100, "orange", 1.5, start, end);
    [[67, "red", true], [33, "green", true], [50, "gray", false]].forEach(function (level) {
      var y = 364 + 238 - 238 * level[0] / 100;
      ctx.strokeStyle = level[1];
      ctx.globalAlpha = level[2] ? 0.7 : 0.5;
      ctx.setLineDash(level[2] ? [6, 4] : []);
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(plotLeft, y);
      ctx.lineTo(plotRight, y);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.globalAlpha = 1;
    });
    replayData.signals.forEach(function (signal) {
      if (signal[0] < start || signal[0] > end) { return; }
      var x = plotX(signal[0], start, end);
      var color = signal[1] > 0 ? "red" : "green";
      var priceY = 36 + 238 - 238 * (signal[4] - priceMin) / (priceMax - priceMin);
      var rsiY = 364 + 238 - 238 * signal[2] / 100;
      drawMarker(x, priceY, color, signal[1]);
      drawMarker(x, rsiY, color, signal[1]);
    });
    drawLegend(plotLeft + 8, 44, [
      { label: "NIFTY Close", color: "blue" },
      { label: "SELL CALL SPREAD", color: "red", marker: 1 },
      { label: "SELL PUT SPREAD", color: "green", marker: -1 }
    ]);
    drawLegend(plotLeft + 8, 364 + 238 - 108, [
      { label: "RSI", color: "purple" },
      { label: "RSI SMA", color: "orange" },
      { label: "Overbought (67)", color: "red", dashed: true },
      { label: "Oversold (33)", color: "green", dashed: true },
      { label: "Midline (50)", color: "gray" }
    ]);
    ctx.fillStyle = "#000000";
    ctx.font = "13px 'DejaVu Sans', Arial, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("Date", canvas.width / 2, 668);
    ctx.textAlign = "left";
    var rsiText = replayData.rsi[cursor] === null ? "not defined yet" : replayData.rsi[cursor].toFixed(2);
    var smaText = replayData.sma[cursor] === null ? "not defined yet" : replayData.sma[cursor].toFixed(2);
    var seen = replayData.signals.filter(function (signal) { return signal[0] <= cursor; }).length;
    statusLine.textContent = dateText(cursor) + " candle " + (cursor + 1) + " of " + total +
      ", close " + replayData.close[cursor].toFixed(2) + ", RSI " + rsiText +
      ", SMA " + smaText + ", signals so far " + seen + " of " + replayData.signals.length + ".";
  }
  function stopPlaying() {
    playing = false;
    playButton.textContent = "Play";
    if (timer !== null) { clearInterval(timer); timer = null; }
  }
  function step() {
    cursor += Number(speedSelect.value);
    if (cursor >= rangeEnd) {
      cursor = rangeEnd;
      stopPlaying();
    }
    scrubRange.value = String(cursor);
    draw();
  }
  playButton.addEventListener("click", function () {
    if (playing) { stopPlaying(); return; }
    if (cursor >= rangeEnd) { cursor = rangeStart; }
    playing = true;
    playButton.textContent = "Pause";
    timer = setInterval(step, 50);
  });
  scrubRange.addEventListener("input", function () {
    stopPlaying();
    cursor = Number(scrubRange.value);
    draw();
  });
  speedSelect.addEventListener("change", function () {
    if (playing) { stopPlaying(); playButton.click(); }
  });
  yearSelect.addEventListener("change", function () {
    stopPlaying();
    if (yearSelect.value === "all") {
      rangeStart = 0;
      rangeEnd = total - 1;
    } else {
      var year = Number(yearSelect.value);
      rangeStart = replayData.epochMinutes.findIndex(function (_, index) { return yearOf(index) === year; });
      rangeEnd = rangeStart;
      while (rangeEnd + 1 < total && yearOf(rangeEnd + 1) === year) { rangeEnd += 1; }
    }
    cursor = rangeEnd;
    scrubRange.min = String(rangeStart);
    scrubRange.max = String(rangeEnd);
    scrubRange.value = String(cursor);
    renderSignalList();
    draw();
  });
  var years = [];
  for (var index = 0; index < total; index += 1) {
    var year = yearOf(index);
    if (years.indexOf(year) === -1) { years.push(year); }
  }
  years.forEach(function (year) {
    var option = document.createElement("option");
    option.value = String(year);
    option.textContent = String(year);
    yearSelect.appendChild(option);
  });
  scrubRange.max = String(total - 1);
  scrubRange.value = String(cursor);
  renderSignalList();
  draw();
})();
