"""
Static site builder — professional editorial design with options support.

Generates website/index.html with:
  · Options pick cards (Greeks, premium, break-even, IV, leverage)
  · SVG sparkline charts per pick (30-day price + entry/stop/target lines)
  · Auto-generated market narrative from scoreboard data
  · Barron's-style white editorial layout

Run:  python cli.py site build
Open: python cli.py site open
"""

import re
import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

_PROJECT_ROOT   = Path(__file__).resolve().parent.parent
WEBSITE_DIR     = _PROJECT_ROOT / "website"
ENTRIES_DIR     = _PROJECT_ROOT / "entries"
NEWSLETTERS_DIR = _PROJECT_ROOT / "newsletters"

# ── CSS ────────────────────────────────────────────────────────────────────────

CSS = """
:root {
  --bg:           #ffffff;
  --bg-alt:       #f7f7f5;
  --bg-stripe:    #fafaf8;
  --bg-header:    #0d1f35;
  --border:       #e3e3e0;
  --border-mid:   #ccccca;
  --text:         #111111;
  --text-sec:     #3a3a3a;
  --text-muted:   #6b6b6b;
  --text-light:   #aaaaaa;
  --gold:         #b8960c;
  --gold-bg:      #fdf8e8;
  --gold-border:  #e2cb6a;
  --navy:         #0d1f35;
  --gain:         #15803d;
  --gain-bg:      #f0fdf4;
  --gain-border:  #bbf7d0;
  --loss:         #b91c1c;
  --loss-bg:      #fef2f2;
  --loss-border:  #fecaca;
  --blue:         #1d4ed8;
  --blue-bg:      #eff6ff;
  --blue-border:  #bfdbfe;
  --orange:       #c2410c;
  --orange-bg:    #fff7ed;
  --orange-border:#fed7aa;
  --purple:       #7c3aed;
  --purple-bg:    #f5f3ff;
  --purple-border:#ddd6fe;
  --radius:       4px;
  --shadow-sm:    0 1px 4px rgba(0,0,0,0.07);
  --shadow:       0 2px 10px rgba(0,0,0,0.09);
}

* { margin:0; padding:0; box-sizing:border-box; }
html { -webkit-font-smoothing:antialiased; }
body {
  background: var(--bg-alt);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', sans-serif;
  font-size: 14px;
  line-height: 1.65;
}
a { color:var(--gold); text-decoration:none; }
a:hover { text-decoration:underline; }

/* ── Masthead ──────────────────────────────────────────────── */
.masthead { background:var(--bg-header); border-bottom:3px solid var(--gold); }
.masthead-inner {
  max-width:1100px; margin:0 auto; padding:22px 32px;
  display:flex; align-items:flex-end; justify-content:space-between;
  gap:16px; flex-wrap:wrap;
}
.pub-eyebrow { font-size:9.5px; font-weight:800; letter-spacing:.22em;
  text-transform:uppercase; color:var(--gold); margin-bottom:5px; }
.pub-name { font-size:27px; font-weight:800; color:#fff;
  font-family:Georgia,'Times New Roman',serif; letter-spacing:-.3px; }
.pub-tagline { font-size:12px; color:rgba(255,255,255,.45); margin-top:3px; font-style:italic; }
.masthead-right { text-align:right; }
.pub-week { font-size:19px; font-weight:700; color:#fff;
  font-family:Georgia,serif; margin-bottom:3px; }
.pub-date { font-size:12px; color:rgba(255,255,255,.5); }

/* ── Ticker strip ──────────────────────────────────────────── */
.ticker-strip {
  background:#fff; border-bottom:1px solid var(--border);
  overflow:hidden; height:33px; display:flex; align-items:center;
}
.ticker-track { display:flex; animation:scroll-ticker 50s linear infinite; white-space:nowrap; }
@keyframes scroll-ticker { 0%{transform:translateX(0)} 100%{transform:translateX(-50%)} }
.ticker-item {
  display:inline-flex; align-items:center; gap:7px; padding:0 22px;
  font-size:11.5px; font-family:'SF Mono','Fira Code',Consolas,monospace;
  border-right:1px solid var(--border); color:var(--text-muted);
}
.t-sym { font-weight:700; color:var(--text); letter-spacing:.03em; }
.t-val { color:var(--text); }
.t-chg.up   { color:var(--gain); }
.t-chg.down { color:var(--loss); }
.t-chg.flat { color:var(--text-muted); }

/* ── Page wrapper ──────────────────────────────────────────── */
.page-wrap { max-width:1100px; margin:0 auto; padding:36px 24px 90px; }
section { margin-bottom:52px; }
.section-label {
  font-size:9.5px; font-weight:800; letter-spacing:.22em;
  text-transform:uppercase; color:var(--text-muted);
  padding-bottom:9px; border-bottom:2px solid var(--gold); margin-bottom:22px;
}

/* ── Market overview ───────────────────────────────────────── */
.market-overview {
  background:#fff; border:1px solid var(--border);
  border-left:5px solid var(--gold); border-radius:var(--radius);
  padding:26px 30px; margin-bottom:28px; box-shadow:var(--shadow-sm);
}
.overview-kicker { font-size:9.5px; font-weight:800; letter-spacing:.2em;
  text-transform:uppercase; color:var(--gold); margin-bottom:9px; }
.overview-theme { font-size:21px; font-weight:700; color:var(--navy);
  line-height:1.3; margin-bottom:13px; font-family:Georgia,serif; }
.overview-body { font-size:13.5px; color:var(--text-sec); line-height:1.75; }
.overview-body p { margin-bottom:10px; }
.overview-body p:last-child { margin-bottom:0; }

/* ── About panel ───────────────────────────────────────────── */
.about-panel {
  background:var(--bg-header); border-radius:var(--radius);
  padding:20px 28px; margin-bottom:44px;
  display:flex; align-items:center; gap:22px; box-shadow:var(--shadow-sm); flex-wrap:wrap;
}
.about-avatar {
  width:50px; height:50px; background:var(--gold); border-radius:50%;
  display:flex; align-items:center; justify-content:center;
  font-size:20px; font-weight:900; color:var(--bg-header); flex-shrink:0;
  font-family:Georgia,serif;
}
.about-body { flex:1; min-width:200px; }
.about-name { font-size:14px; font-weight:700; color:#fff; margin-bottom:4px; }
.about-desc { font-size:12px; color:rgba(255,255,255,.6); line-height:1.55; }
.about-tags { display:flex; gap:7px; margin-top:10px; flex-wrap:wrap; }
.about-tag { font-size:9.5px; font-weight:700; letter-spacing:.06em;
  text-transform:uppercase; padding:3px 10px;
  border:1px solid rgba(184,150,12,.45); border-radius:20px; color:var(--gold); }

/* ── Track record ──────────────────────────────────────────── */
.stats-row { display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:12px; }
.stat-card { background:#fff; border:1px solid var(--border);
  border-radius:var(--radius); padding:18px 16px; box-shadow:var(--shadow-sm); }
.stat-val { font-size:30px; font-weight:800; line-height:1; margin-bottom:6px;
  font-family:Georgia,serif; }
.stat-val.gain  { color:var(--gain); }
.stat-val.loss  { color:var(--loss); }
.stat-val.navy  { color:var(--navy); }
.stat-val.muted { color:var(--text-muted); }
.stat-val.gold  { color:var(--gold); }
.stat-lbl { font-size:9.5px; font-weight:800; letter-spacing:.14em;
  text-transform:uppercase; color:var(--text-muted); }

/* ── Pick cards ────────────────────────────────────────────── */
.picks-list { display:flex; flex-direction:column; gap:20px; }
.pick-card { background:#fff; border:1px solid var(--border);
  border-radius:var(--radius); box-shadow:var(--shadow-sm); overflow:hidden; }
.pick-card::before { content:''; display:block; height:4px; }
.pick-card.long::before  { background:linear-gradient(90deg,#15803d,#4ade80); }
.pick-card.short::before { background:linear-gradient(90deg,#b91c1c,#f87171); }

.pick-header {
  display:flex; align-items:center; justify-content:space-between;
  padding:16px 22px 14px; border-bottom:1px solid var(--border);
  background:var(--bg-alt); flex-wrap:wrap; gap:10px;
}
.pick-title-group { display:flex; align-items:baseline; gap:12px; }
.pick-ticker { font-size:24px; font-weight:800; color:var(--navy);
  font-family:Georgia,serif; letter-spacing:-.5px; }
.pick-sub { font-size:12px; color:var(--text-muted); }
.pick-badges { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }

.badge { display:inline-block; font-size:9.5px; font-weight:800;
  letter-spacing:.12em; text-transform:uppercase; padding:4px 11px; border-radius:3px; }
.b-long    { background:var(--gain-bg);   color:var(--gain);   border:1px solid var(--gain-border); }
.b-short   { background:var(--loss-bg);   color:var(--loss);   border:1px solid var(--loss-border); }
.b-call    { background:var(--purple-bg); color:var(--purple); border:1px solid var(--purple-border); }
.b-put     { background:var(--loss-bg);   color:var(--loss);   border:1px solid var(--loss-border); }
.b-equity  { background:var(--blue-bg);   color:var(--blue);   border:1px solid var(--blue-border); }
.b-high    { background:var(--navy);      color:#fff; }
.b-above   { background:var(--gain-bg);   color:var(--gain);   border:1px solid var(--gain-border); }
.b-moderate{ background:var(--blue-bg);   color:var(--blue);   border:1px solid var(--blue-border); }
.b-spec    { background:var(--orange-bg); color:var(--orange); border:1px solid var(--orange-border); }
.b-explore { background:var(--bg-alt);    color:var(--text-muted); border:1px solid var(--border); }

.pick-body { padding:18px 22px 20px; }

/* Equity metrics row */
.pick-metrics { display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin-bottom:18px; }
.metric label { display:block; font-size:9px; font-weight:800; letter-spacing:.14em;
  text-transform:uppercase; color:var(--text-muted); margin-bottom:3px; }
.metric-val { font-size:15.5px; font-weight:700;
  font-family:'SF Mono',Consolas,monospace; color:var(--text);
  display:flex; align-items:center; gap:5px; }
.metric-val.gain { color:var(--gain); }
.metric-val.loss { color:var(--loss); }

.pnl-pill { font-size:10.5px; font-weight:700; padding:1px 6px; border-radius:3px;
  font-family:'SF Mono',Consolas,monospace; }
.pnl-pill.gain { background:var(--gain-bg); color:var(--gain); }
.pnl-pill.loss { background:var(--loss-bg); color:var(--loss); }
.pnl-pill.flat { background:var(--bg-alt);  color:var(--text-muted); }

/* Progress bar */
.pick-progress { margin-bottom:16px; }
.progress-row { display:flex; justify-content:space-between;
  font-size:10.5px; font-family:'SF Mono',Consolas,monospace; margin-bottom:5px; color:var(--text-muted); }
.progress-row .p-stop   { color:var(--loss); }
.progress-row .p-rr     { font-weight:700; }
.progress-row .p-target { color:var(--gain); }
.progress-track { height:5px; background:var(--bg-alt); border:1px solid var(--border);
  border-radius:3px; overflow:hidden; }
.progress-fill { height:100%; border-radius:3px; transition:width .5s ease; }
.progress-fill.gain { background:linear-gradient(90deg,#86efac,var(--gain)); }
.progress-fill.loss { background:linear-gradient(90deg,var(--loss),#fca5a5); }
.progress-fill.flat { background:var(--border-mid); }

/* Options block */
.options-block {
  background:var(--purple-bg); border:1px solid var(--purple-border);
  border-radius:var(--radius); padding:14px 18px; margin-bottom:16px;
}
.options-title {
  font-size:9px; font-weight:800; letter-spacing:.18em;
  text-transform:uppercase; color:var(--purple); margin-bottom:12px;
}
.options-row { display:grid; grid-template-columns:repeat(4,1fr); gap:10px; margin-bottom:12px; }
.opt-item label { display:block; font-size:9px; font-weight:700; letter-spacing:.1em;
  text-transform:uppercase; color:rgba(124,58,237,.6); margin-bottom:2px; }
.opt-item .opt-val { font-size:14px; font-weight:700;
  font-family:'SF Mono',Consolas,monospace; color:var(--navy); }
.opt-item .opt-val.purple { color:var(--purple); }
.opt-item .opt-val.loss   { color:var(--loss); }
.opt-item .opt-val.gain   { color:var(--gain); }

/* Greeks table */
.greeks-row { display:flex; gap:0; border:1px solid var(--purple-border);
  border-radius:var(--radius); overflow:hidden; }
.greek-cell { flex:1; padding:8px 10px; border-right:1px solid var(--purple-border);
  background:#fff; text-align:center; }
.greek-cell:last-child { border-right:none; }
.greek-sym { font-size:12px; font-weight:700; color:var(--purple);
  font-family:Georgia,serif; display:block; }
.greek-name { font-size:8.5px; font-weight:600; letter-spacing:.08em;
  text-transform:uppercase; color:rgba(124,58,237,.5); display:block; margin-bottom:3px; }
.greek-val { font-size:12px; font-weight:700;
  font-family:'SF Mono',Consolas,monospace; color:var(--navy); }
.greek-val.neg { color:var(--loss); }
.greek-val.pos { color:var(--gain); }

/* Sizing + meta */
.pick-sizing-row { display:flex; gap:22px; padding:10px 0;
  border-top:1px solid var(--border); border-bottom:1px solid var(--border);
  margin-bottom:14px; font-size:11.5px; color:var(--text-muted); flex-wrap:wrap; }
.pick-sizing-row strong { color:var(--navy); }
.size-pill { background:var(--gold-bg); border:1px solid var(--gold-border);
  color:var(--gold); font-size:10px; font-weight:800; letter-spacing:.06em;
  padding:2px 8px; border-radius:3px; text-transform:uppercase; }

/* Thesis */
.pick-thesis { font-size:13px; color:var(--text-sec); line-height:1.7; }
.pick-catalyst { margin-top:9px; font-size:11.5px; font-weight:600; color:var(--navy); }
.pick-catalyst::before { content:'⚡ '; }

/* Entry timing */
.entry-timing {
  margin-top:14px; padding:12px 16px;
  background:#fffbeb; border:1px solid #fde68a;
  border-left:4px solid #d97706; border-radius:var(--radius);
}
.entry-timing-title {
  font-size:9px; font-weight:800; letter-spacing:.18em; text-transform:uppercase;
  color:#92400e; margin-bottom:5px;
}
.entry-timing-body { font-size:12.5px; color:#78350f; line-height:1.65; }

/* Sparkline chart */
.pick-chart {
  margin-top:16px; padding-top:16px; border-top:1px solid var(--border);
}
.chart-label { font-size:9px; font-weight:800; letter-spacing:.16em;
  text-transform:uppercase; color:var(--text-light); margin-bottom:8px; }
.chart-wrap { position:relative; }
.chart-legend { display:flex; gap:16px; margin-top:6px; font-size:10.5px; }
.legend-item { display:flex; align-items:center; gap:4px; color:var(--text-muted); }
.legend-dot { width:10px; height:2px; border-radius:1px; }

/* ── Tables ────────────────────────────────────────────────── */
.table-wrap { background:#fff; border:1px solid var(--border);
  border-radius:var(--radius); overflow-x:auto; box-shadow:var(--shadow-sm); }
table { width:100%; border-collapse:collapse; }
thead tr { border-bottom:2px solid var(--border-mid); }
thead th { padding:10px 14px; text-align:left; font-size:9px; font-weight:800;
  letter-spacing:.16em; text-transform:uppercase; color:var(--text-muted);
  background:var(--bg-alt); white-space:nowrap; }
thead th.r { text-align:right; }
tbody tr { border-bottom:1px solid var(--border); transition:background .12s; }
tbody tr:last-child { border-bottom:none; }
tbody tr:hover { background:var(--bg-stripe); }
tbody td { padding:9px 14px; font-size:12.5px;
  font-family:'SF Mono',Consolas,monospace; color:var(--text); }
tbody td.nm  { font-family:inherit; font-weight:600; font-size:13px; }
tbody td.mu  { color:var(--text-muted); font-family:inherit; font-size:12px; }
tbody td.r   { text-align:right; }
tbody td.sh  { background:var(--gold-bg); color:var(--gold); font-family:inherit;
  font-size:9px; font-weight:800; letter-spacing:.16em; text-transform:uppercase;
  padding:6px 14px; border-bottom:1px solid var(--gold-border); }
.up   { color:var(--gain); }
.down { color:var(--loss); }
.flat { color:var(--text-muted); }

/* ── Prose ─────────────────────────────────────────────────── */
.prose-card { background:#fff; border:1px solid var(--border);
  border-radius:var(--radius); padding:28px 32px; box-shadow:var(--shadow-sm);
  font-size:14px; line-height:1.82; color:var(--text-sec); }
.prose-card h3 { font-size:9.5px; font-weight:800; letter-spacing:.22em;
  text-transform:uppercase; color:var(--gold); margin:26px 0 10px;
  padding-bottom:7px; border-bottom:1px solid var(--border); }
.prose-card h3:first-child { margin-top:0; }
.prose-card p  { margin-bottom:13px; }
.prose-card em { color:var(--text-muted); font-style:italic; }
.prose-card strong { color:var(--text); font-weight:600; }
.prose-card ul { padding-left:20px; margin-bottom:13px; }
.prose-card li { margin-bottom:4px; }

/* ── Footer ────────────────────────────────────────────────── */
footer { background:var(--bg-header); color:rgba(255,255,255,.38);
  text-align:center; padding:30px 24px; font-size:11px; line-height:1.8; margin-top:50px; }
.footer-inner { max-width:700px; margin:0 auto; }
footer .disclaimer { margin-bottom:10px; }
footer .pub-credit { font-size:10px; color:rgba(255,255,255,.2); letter-spacing:.05em; }

/* ── Live indicator ────────────────────────────────────────── */
#live-indicator { font-size:10.5px; letter-spacing:.07em; }
.live-pulse {
  display:inline-block; width:7px; height:7px; border-radius:50%;
  background:#4ade80; margin-right:5px; vertical-align:middle;
  animation:pulse-green 2s ease-in-out infinite;
}
@keyframes pulse-green {
  0%,100% { opacity:1; transform:scale(1); }
  50%      { opacity:.35; transform:scale(.7); }
}

/* ── Responsive ────────────────────────────────────────────── */
@media (max-width:700px) {
  .masthead-inner  { flex-direction:column; gap:10px; }
  .masthead-right  { text-align:left; }
  .page-wrap       { padding:20px 14px 60px; }
  .pick-metrics    { grid-template-columns:repeat(2,1fr); }
  .options-row     { grid-template-columns:repeat(2,1fr); }
  .about-panel     { flex-direction:column; }
  .stats-row       { grid-template-columns:repeat(2,1fr); }
  .greeks-row      { flex-wrap:wrap; }
  .greek-cell      { flex:1 1 40%; }
}

/* Closed Positions: one line per trade. On phones, drop the Week and
   Outcome columns so Ticker, Structure, Return and Account (the column that
   foots to the realized total) all fit without a sideways scroll. */
.closed-table th, .closed-table td { white-space:nowrap; }
.closed-table .show-sm { display:none; }
@media (max-width:560px) {
  .closed-table .hide-sm, .closed-table .show-lg { display:none; }
  .closed-table .show-sm { display:table-cell; }
  .closed-table thead th, .closed-table tbody td { padding:9px 8px; }
}
"""

# ── Price updater v5 ──────────────────────────────────────────────────────────
# Uses build-time option premiums (fetched by Python, no CORS) + live delta adjust.
# __PICKS_JSON__ is replaced at build time.
SCRIPT_V5 = r'''(function () {
  var PICKS = __PICKS_JSON__;
  var PRICE_ASOF = '__PRICE_ASOF__';
  var BUILD_TIME = '__BUILD_TIME__';
  var SPY_BASE = __SPY_BASE__;   // SPY dividend-adjusted close at inception, so live/base is total return (0 = alpha disabled)

  // CORS proxies: race for stock price only (option prices come from build time)
  var PROXIES = [
    function (u) { return 'https://api.allorigins.win/raw?url=' + encodeURIComponent(u) + '&_=' + Date.now(); },
    function (u) { return 'https://corsproxy.io/?' + encodeURIComponent(u) + '&_=' + Date.now(); },
    function (u) { return 'https://api.codetabs.com/v1/proxy/?quest=' + encodeURIComponent(u); }
  ];

  // Track-record vs benchmark + freshness state (updated live)
  var spyReturn     = null;  // SPY % return since inception (null until fetched)
  var strategyTotal = 0;     // account-weighted strategy P/L %, set by updateUnrealizedPnl
  var lastOk        = 0;     // ms timestamp of last successful fetch (stale-price guard)

  function via(pfn, url) {
    return fetch(pfn(url), {cache: 'no-store'}).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    });
  }

  function raceProxies(url) {
    return new Promise(function (resolve, reject) {
      var done = false, errs = 0;
      // Hard deadline. A proxy that neither resolves nor rejects would leave
      // this promise pending forever, which stalls the whole price loop and
      // strands the indicator on "Updating prices…".
      var timer = setTimeout(function () { settle(reject, new Error('timeout')); }, 6000);
      function settle(fn, arg) {
        if (done) return;
        done = true;
        clearTimeout(timer);
        fn(arg);
      }
      PROXIES.forEach(function (pfn) {
        via(pfn, url)
          .then(function (d) { settle(resolve, d); })
          .catch(function () {
            errs++;
            if (errs === PROXIES.length) settle(reject, new Error('all failed'));
          });
      });
    });
  }

  // ── Market hours ──────────────────────────────────────────────────────────
  function isMarketOpen() {
    var et  = new Date(new Date().toLocaleString('en-US', {timeZone: 'America/New_York'}));
    var day = et.getDay();
    if (day === 0 || day === 6) return false;
    var m = et.getHours() * 60 + et.getMinutes();
    return m >= 570 && m < 960;
  }

  function etTime(withSecs) {
    return new Date().toLocaleTimeString('en-US', {
      timeZone: 'America/New_York', hour: '2-digit', minute: '2-digit',
      second: withSecs ? '2-digit' : undefined, hour12: true
    });
  }

  // ── Indicator ─────────────────────────────────────────────────────────────
  function setIndicator(state) {
    var el = document.getElementById('live-indicator');
    if (!el) return;
    var map = {
      live:     '<span class="live-pulse"></span><span style="color:#4ade80;font-weight:700">LIVE PRICES</span>',
      fetching: '<span style="color:rgba(255,255,255,.55)">⟳ Updating prices…</span>',
      closed:   '<span style="color:rgba(255,255,255,.32)">⚫ MARKET CLOSED</span>',
      eod:      '<span style="color:rgba(255,255,255,.5)">📊 End of Day Prices</span>',
      stale:    '<span style="color:rgba(255,255,255,.5)">📊 Last Close</span>',
      hourly:   '<span style="color:rgba(255,255,255,.5)">📊 Prices refreshed hourly</span>'
    };
    el.innerHTML = map[state] || map.closed;
  }

  function stampTime(eod) {
    var ts = document.getElementById('live-ts');
    // When the market is closed, the fetched price is the last close, so
    // label it with that session's date rather than the current clock time.
    if (ts) ts.textContent = eod
      ? 'Close ' + (PRICE_ASOF || (etTime(false) + ' ET'))
      : 'Updated ' + etTime(true) + ' ET';
    setIndicator(eod ? 'eod' : 'live');
  }

  // ── Format helpers ────────────────────────────────────────────────────────
  function fmt(n) {
    return '$' + n.toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }

  function fmtContract(n) {
    var sign = n >= 0 ? '+$' : '-$';
    return sign + Math.abs(n).toFixed(0).replace(/\B(?=(\d{3})+(?!\d))/g, ',') + '/contract';
  }

  // ── Option P&L (build-time premium + live delta adjustment) ──────────────
  // At build time Python fetches the real option mid-price and stores it as
  // pick.build_premium.  The stock price at that moment is pick.build_spot.
  //
  // When the browser fetches a live stock price we refine:
  //   est_prem  = build_premium + delta * (live_spot - build_spot)
  //   pnl_dollar = (est_prem - entry_premium) * 100   (100 shares per contract)
  //   pnl_pct    = (est_prem - entry_premium) / entry_premium * 100
  //
  // If build_premium is missing (options fetch failed at build time) we fall
  // back to plain stock-price % for the underlying.
  function computePnl(pick, liveSpot) {
    var isOpt  = pick.instrument && pick.instrument !== 'equity';
    var hasBld = isOpt && pick.build_premium > 0 && pick.entry_premium > 0;

    if (hasBld) {
      var dS       = (liveSpot != null) ? (liveSpot - pick.build_spot) : 0;
      // build_premium is the spread's cost-to-close. Its sensitivity to the
      // stock has the SAME sign as position delta for debit spreads, but the
      // OPPOSITE sign for credit spreads (a bear call's cost-to-close RISES as
      // the stock rises, even though the position delta is negative). Flip the
      // delta for credit spreads so intraday P/L moves the correct direction.
      var costDelta = pick.is_credit ? -pick.delta : pick.delta;
      var estPrem  = pick.build_premium + costDelta * dS;
      if (estPrem < 0.01) estPrem = 0.01;          // floor at $0.01
      var premChg  = estPrem - pick.entry_premium;
      // CREDIT SPREADS: you collected premium at entry; you PAY to close.
      // Higher current "cost to close" = WORSE for the seller → flip sign.
      if (pick.is_credit) {
        premChg = -premChg;
      }
      return {
        pct:    premChg / pick.entry_premium * 100,
        dollar: premChg * 100,
        isOpt:  true,
        estPrem: estPrem
      };
    }

    // Equity or fallback
    var spotRef = liveSpot != null ? liveSpot : pick.entry;
    var pct = pick.direction === 'short'
      ? (pick.entry - spotRef) / pick.entry * 100
      : (spotRef - pick.entry) / pick.entry * 100;
    return { pct: pct, dollar: null, isOpt: false };
  }

  // ── Auto-promote pending → open once market has been open ≥5 min ──────
  // (assumes Carter's GTC limit orders filled at the open)
  function isEffectivelyOpen(pick) {
    if (!pick.pending) return true;
    var et  = new Date(new Date().toLocaleString('en-US', {timeZone: 'America/New_York'}));
    var day = et.getDay();
    if (day === 0 || day === 6) return false;       // weekend = still pending
    var mins = et.getHours() * 60 + et.getMinutes();
    // Treat as live if it's a weekday AND we're past 9:35 AM ET (open + 5 min)
    return mins >= 575 && mins < 960;
  }

  // ── Update one card ───────────────────────────────────────────────────────
  function updateCard(pick, liveSpot) {
    var cpEl   = document.getElementById('cp-'      + pick.id);
    var pnlEl  = document.getElementById('pnl-'     + pick.id);
    var wrapEl = document.getElementById('cp-wrap-' + pick.id);
    var fillEl = document.getElementById('pfill-'   + pick.id);
    if (!cpEl) return;

    // ── Pending picks BEFORE market open: show "PENDING", no P&L ──────
    if (pick.pending && !isEffectivelyOpen(pick)) {
      if (cpEl)  cpEl.textContent  = 'PENDING';
      if (pnlEl) {
        pnlEl.textContent = 'Fills next open';
        pnlEl.className   = 'pnl-pill muted';
      }
      if (wrapEl) wrapEl.className = 'metric-val muted';
      if (fillEl) {
        fillEl.style.width = '0%';
        fillEl.className   = 'progress-fill muted';
      }
      return;
    }
    // Pending picks AFTER market open: fall through and track P&L live

    var pnl  = computePnl(pick, liveSpot);
    var pct  = pnl.pct;
    var cls  = pct > 0.005 ? 'gain' : (pct < -0.005 ? 'loss' : 'flat');
    var sign = pct >= 0 ? '+' : '';

    cpEl.textContent = fmt(liveSpot != null ? liveSpot : pick.entry);

    if (pnlEl) {
      var label = sign + pct.toFixed(1) + '%';
      if (pnl.isOpt && pnl.dollar != null) {
        label += '  (' + fmtContract(pnl.dollar) + ')';
      }
      pnlEl.textContent = label;
      pnlEl.className   = 'pnl-pill ' + cls;
    }
    if (wrapEl) wrapEl.className = 'metric-val ' + cls;
    if (fillEl) {
      // Progress toward the target: for a short the stock has to fall from entry
      // to target (the old formula used the stop, so the bar never moved).
      var total = pick.direction === 'short' ? pick.entry - pick.target : pick.target - pick.entry;
      var ref   = liveSpot != null ? liveSpot : pick.entry;
      var moved = pick.direction === 'short' ? pick.entry - ref : ref - pick.entry;
      var w = total > 0 ? Math.max(0, Math.min(100, moved / total * 100)) : 0;
      fillEl.style.width = w.toFixed(1) + '%';
      fillEl.className   = 'progress-fill ' + cls;
    }
  }

  // ── Aggregate Cumulative P/L (ACCOUNT-WEIGHTED) ───────────────────────────
  // Every position's spread-return % is scaled by the % of the account it
  // risks, so the realized (closed) and unrealized (open) pieces share one
  // basis and add up to the real impact on the account as a % of account
  // value. A naive average/sum of raw spread %s is meaningless because the
  // picks are sized very differently.
  //   CumulP/L = realized (data-realized attr, already account-weighted)
  //            + Σ over open picks of  (risk% / 100) × spread-return%
  var livePrices = {};

  function updateUnrealizedPnl() {
    var el = document.getElementById('unrealized-pnl-val');
    if (!el) return;
    var realized = parseFloat(el.getAttribute('data-realized') || '0') || 0;
    // No open positions: the strategy total is just the realized P/L.
    // (Without this, strategyTotal stayed 0 and Alpha showed 0 minus SPY.)
    if (!PICKS || !PICKS.length) {
      strategyTotal = realized;
      updateAlpha();
      return;
    }

    var liveContrib = 0;
    PICKS.forEach(function (pick) {
      // Pending picks contribute 0 BEFORE market open, but DO contribute
      // once market opens (assumed-filled at the entry premium baseline)
      if (pick.pending && !isEffectivelyOpen(pick)) return;
      var sp  = livePrices[pick.id];
      var pnl = computePnl(pick, sp != null ? sp : null);
      // pnl_weight = capital basis the return % is measured against, as a
      // fraction of account (credit-collected for credit spreads, premium
      // paid for debits). Falls back to account_risk_pct for older data.
      var w   = ((pick.pnl_weight != null ? pick.pnl_weight : pick.account_risk_pct) || 0) / 100;
      liveContrib += pnl.pct * w;
    });
    var total = realized + liveContrib;

    var sign = total >= 0 ? '+' : '';
    var cls  = total > 0.005 ? 'gain' : (total < -0.005 ? 'loss' : 'muted');
    el.textContent = sign + total.toFixed(2) + '%';
    el.className   = 'stat-val ' + cls;

    // Strategy total feeds the Alpha vs SPY stat
    strategyTotal = total;
    updateAlpha();
  }

  // ── Benchmark + Alpha ─────────────────────────────────────────────────────
  // SPY return is fetched live; Alpha = strategy P/L minus SPY return over the
  // same window (since the first pick). Before SPY fetches, we fall back to the
  // build-time SPY return baked into the card's data-spybuild attribute.
  function updateAlpha() {
    var aEl = document.getElementById('alpha-val');
    var sEl = document.getElementById('spy-return-val');
    var spy = (spyReturn != null) ? spyReturn
            : (aEl ? (parseFloat(aEl.getAttribute('data-spybuild') || '0') || 0) : 0);
    if (sEl) {
      var ss = spy >= 0 ? '+' : '';
      sEl.textContent = ss + spy.toFixed(2) + '%';
      sEl.className = 'stat-val ' + (spy > 0.005 ? 'gain' : spy < -0.005 ? 'loss' : 'muted');
    }
    if (aEl) {
      var alpha = strategyTotal - spy;
      var as = alpha >= 0 ? '+' : '';
      aEl.textContent = as + alpha.toFixed(2) + '%';
      aEl.className = 'stat-val ' + (alpha > 0.005 ? 'gain' : alpha < -0.005 ? 'loss' : 'muted');
    }
  }

  function fetchSpy() {
    if (!SPY_BASE) return;
    var url = 'https://query1.finance.yahoo.com/v8/finance/chart/SPY?interval=1m&range=1d&_=' + Date.now();
    raceProxies(url)
      .then(function (d) {
        var sp = d.chart.result[0].meta.regularMarketPrice;
        if (sp) { spyReturn = (sp / SPY_BASE - 1) * 100; updateAlpha(); }
      })
      .catch(function () {});
  }

  // Render initial state from build_premium before any API call
  function initCards() {
    PICKS.forEach(function (pick) {
      // Pre-market-open pending picks show "PENDING" placeholder
      if (pick.pending && !isEffectivelyOpen(pick)) {
        updateCard(pick, null);
        return;
      }
      // Otherwise initialize at entry baseline (will be replaced by live fetch)
      var startSpot = pick.build_spot > 0 ? pick.build_spot : pick.entry;
      updateCard(pick, startSpot);
      livePrices[pick.id] = startSpot;
    });
    updateUnrealizedPnl();
  }

  // ── Fetch live stock prices ────────────────────────────────────────────────
  function fetchPrices(eod) {
    // With no open positions there is nothing to fetch, but we still fall
    // through to finish() so the indicator settles instead of spinning on
    // "Updating prices…" forever.
    // Fetch every ticker at once rather than one after another, so the
    // indicator settles in one proxy round trip (about 6s worst case)
    // instead of one round trip per open position.
    var pending = 0, updated = 0;

    function finish() {
      if (updated > 0) {
        lastOk = Date.now();
        updateUnrealizedPnl();
        stampTime(eod);
      } else if (eod) {
        // Market closed and the live feed is unreachable (the public CORS
        // proxies 403 regularly). The cards already show the build-time
        // closing prices, so label them for what they are instead of
        // leaving the indicator spinning on "Updating prices…" forever.
        var ts = document.getElementById('live-ts');
        if (ts) ts.textContent = PRICE_ASOF ? 'Close ' + PRICE_ASOF : 'Close';
        setIndicator('stale');
      } else {
        // Market open and the browser feed is unreachable. This is the
        // normal case: the public CORS proxies now require API keys. The
        // page is rebuilt by CI every hour through the session, so the
        // prices on screen are hourly closes, not a broken feed. Say that
        // rather than flashing a scary "feed unavailable" warning.
        var ts2 = document.getElementById('live-ts');
        if (ts2) ts2.textContent = BUILD_TIME ? 'Built ' + BUILD_TIME : 'Hourly';
        setIndicator('hourly');
      }
    }

    (PICKS || []).forEach(function (pick) {
      // Skip pending picks ONLY if market hasn't opened yet (still showing PENDING)
      if (pick.pending && !isEffectivelyOpen(pick)) return;
      pending++;
      var yf   = 'https://query1.finance.yahoo.com/v8/finance/chart/'
               + pick.ticker + '?interval=1m&range=1d&_=' + Date.now();

      raceProxies(yf)
        .then(function (d) {
          var sp = d.chart.result[0].meta.regularMarketPrice;
          if (!sp) throw new Error('no price');
          livePrices[pick.id] = sp;
          updateCard(pick, sp);
          updated++;
        })
        .catch(function () {})
        .then(function () { if (--pending === 0) finish(); });
    });
    if (pending === 0) finish();
  }

  // ── Main loop ─────────────────────────────────────────────────────────────
  function start() {
    initCards();   // show build-time P&L immediately

    function tick() {
      if (isMarketOpen()) {
        setIndicator('fetching');
        fetchPrices(false);
        fetchSpy();
        setTimeout(tick, 30000);
      } else {
        setIndicator('fetching');
        fetchPrices(true);
        fetchSpy();
      }
    }
    tick();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();'''

# ── Helpers ────────────────────────────────────────────────────────────────────

def _pnl_class(val) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return "flat"
    return "gain" if float(val) > 0 else ("loss" if float(val) < 0 else "flat")

def _pnl_str(val, suffix="%") -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return "n/a"
    return f"{float(val):+.1f}{suffix}"

def _chg_class(s: str) -> str:
    s = s.strip()
    if s in ("N/A", "n/a", "—", ""):
        return "flat"
    return "up" if s.startswith("+") else ("down" if s.startswith("-") else "flat")

def _range_pct(entry, current, stop, target, direction="long") -> float:
    try:
        e, c, s, t = float(entry), float(current), float(stop), float(target)
        if direction == "short":
            total, moved = e - s, e - c
        else:
            total, moved = t - e, c - e
        return max(0.0, min(100.0, moved / total * 100)) if total > 0 else 0.0
    except Exception:
        return 0.0

def _risk_reward(entry, stop, target, direction="long") -> tuple[str, float]:
    try:
        e, s, t = float(entry), float(stop), float(target)
        risk   = (e - s) if direction == "long" else (s - e)
        reward = (t - e) if direction == "long" else (e - t)
        if risk <= 0:
            return "R/R n/a", 0.0
        ratio = reward / risk
        return f"R/R {ratio:.1f}:1", ratio
    except Exception:
        return "R/R n/a", 0.0

def _conviction_badge(n) -> tuple[str, str]:
    try:
        n = int(n)
    except Exception:
        return "n/a", "b-explore"
    if n >= 5: return "High Conviction", "b-high"
    if n >= 4: return "Strong",          "b-above"
    if n >= 3: return "Moderate",        "b-moderate"
    if n >= 2: return "Speculative",     "b-spec"
    return "Exploratory", "b-explore"

def _safe(v, decimals=2, prefix="$") -> str:
    try:
        return f"{prefix}{float(v):,.{decimals}f}"
    except Exception:
        return "n/a"

def _safe_f(v, decimals=3, fallback="n/a") -> str:
    try:
        return f"{float(v):.{decimals}f}"
    except Exception:
        return fallback



def _et_today() -> date:
    """Today's date in New York. The CI runner is on UTC, so date.today()
    rolls over to tomorrow for any build after 8 PM Eastern."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/New_York")).date()
    except Exception:
        return date.today()


def _px(v) -> str:
    """Chart label: cents under $100 so nearby levels stay distinct (NCLH 15.57 vs 16.50)."""
    try:
        v = float(v)
    except Exception:
        return "n/a"
    return f"${v:,.2f}" if abs(v) < 100 else f"${v:,.0f}"


def _fmt_iv(v, fallback="n/a") -> str:
    """Format implied vol, tolerating both storage conventions in the ledger.

    W22 rows store IV as a decimal fraction (0.3173 = 31.73%); every row from
    W23 onward stores it as a percent (54.0 = 54%). Anything at or below 3 is
    a fraction, since no listed name in the universe trades at 300% IV.
    """
    try:
        iv = float(v)
    except Exception:
        return fallback
    if iv <= 0:
        return fallback
    if iv <= 3:
        iv *= 100
    return f"{iv:.1f}%"

# ── Sparkline chart ────────────────────────────────────────────────────────────

def _build_sparkline(ticker: str, entry: float, stop: float, target: float,
                     is_option: bool = False, credit: bool = False, breakeven: bool = False) -> str:
    """
    Generate an inline SVG price chart from 30-day yfinance history.
    Shows price line + entry (blue), stop (red dashed), target (green dashed) lines.
    """
    try:
        import yfinance as yf
        hist = yf.Ticker(ticker).history(period="30d")["Close"].dropna()
        prices = [float(p) for p in hist.values]
        if len(prices) < 5:
            return ""
    except Exception:
        return ""

    W, H, PX, PY = 560, 120, 14, 12

    # Include stop/target in the Y range so they're always visible
    all_vals  = prices + [stop, target, entry]
    mn = min(all_vals) * 0.995
    mx = max(all_vals) * 1.005
    rng = mx - mn if mx != mn else 1.0

    def tx(i):   return PX + (i / max(len(prices) - 1, 1)) * (W - 2 * PX)
    def ty(p):   return H - PY - ((p - mn) / rng) * (H - 2 * PY)

    entry_y  = ty(entry)
    stop_y   = ty(stop)
    target_y = ty(target)

    # Build polyline points
    pts = " ".join(f"{tx(i):.1f},{ty(p):.1f}" for i, p in enumerate(prices))

    # Gradient fill under curve
    last_x  = tx(len(prices) - 1)
    last_y  = ty(prices[-1])
    fill_pts = f"{tx(0):.1f},{H-PY} {pts} {last_x:.1f},{H-PY}"

    gain_color = "#15803d"
    loss_color = "#b91c1c"
    line_color = "#0d1f35"

    # Credit spreads have no stock-price target, only a defend level.
    target_svg = "" if (credit or breakeven) else (
        f'<line x1="{PX}" y1="{target_y:.1f}" x2="{W-PX}" y2="{target_y:.1f}" '
        f'stroke="{gain_color}" stroke-width="1.2" stroke-dasharray="5,3" opacity="0.7"/>'
        f'<text x="{W-PX+2}" y="{target_y:.1f}" dy="4" font-size="9" fill="{gain_color}" '
        f'font-family="monospace" font-weight="700">{_px(target)}</text>')
    stop_word = "Defend" if credit else ("Break-even" if breakeven else "Stop")
    stop_color = "#6b6b6b" if breakeven else loss_color
    target_legend = "" if (credit or breakeven) else (
        '<span class="legend-item"><span class="legend-dot" style="background:#15803d;height:2px;'
        'border-top:1px dashed #15803d;background:none;border-color:#15803d"></span>'
        f'Target {_px(target)}</span>')

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg"
     viewBox="0 0 {W} {H}" style="width:100%;height:100px;display:block;overflow:visible">
  <defs>
    <linearGradient id="fill-{ticker}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{line_color}" stop-opacity="0.07"/>
      <stop offset="100%" stop-color="{line_color}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <!-- fill under curve -->
  <polygon points="{fill_pts}" fill="url(#fill-{ticker})"/>
  {target_svg}
  <!-- Entry line -->
  <line x1="{PX}" y1="{entry_y:.1f}" x2="{W-PX}" y2="{entry_y:.1f}"
        stroke="#1d4ed8" stroke-width="1" stroke-dasharray="3,3" opacity="0.6"/>
  <text x="{W-PX+2}" y="{entry_y:.1f}" dy="4" font-size="9" fill="#1d4ed8"
        font-family="monospace">{_px(entry)}</text>
  <!-- Stop line -->
  <line x1="{PX}" y1="{stop_y:.1f}" x2="{W-PX}" y2="{stop_y:.1f}"
        stroke="{stop_color}" stroke-width="1.2" stroke-dasharray="5,3" opacity="0.7"/>
  <text x="{W-PX+2}" y="{stop_y:.1f}" dy="4" font-size="9" fill="{stop_color}"
        font-family="monospace">{_px(stop)}</text>
  <!-- Price line -->
  <polyline points="{pts}" fill="none" stroke="{line_color}"
            stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>
  <!-- Last price dot -->
  <circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="3.5" fill="{line_color}"/>
</svg>"""

    return f"""
    <div class="pick-chart">
      <div class="chart-label">30-Day Price · {ticker}</div>
      <div class="chart-wrap">{svg}</div>
      <div class="chart-legend">
        {target_legend}
        <span class="legend-item"><span class="legend-dot" style="border-top:1px dashed #1d4ed8;background:none"></span>Entry {_px(entry)}</span>
        <span class="legend-item"><span class="legend-dot" style="border-top:1px dashed {stop_color};background:none"></span>{stop_word} {_px(stop)}</span>
      </div>
    </div>"""

# ── Auto market narrative ──────────────────────────────────────────────────────

def _auto_narrative(scoreboard_rows: list[dict]) -> str:
    """
    Auto-generate a 2-paragraph market narrative from scoreboard data.
    Voice: direct, sharp — 19-year-old aspiring hedge fund manager.
    Used when the Narrative section hasn't been written in the journal entry yet.
    """
    data = {r['name'].strip('*').strip(): r for r in scoreboard_rows}

    def v(name): return data.get(name, {}).get('close', 'N/A')
    def w(name): return data.get(name, {}).get('chg_1w', 'N/A')
    def y(name): return data.get(name, {}).get('chg_ytd', 'N/A')

    spx_w = w('SPX'); spx_v = v('SPX'); spx_y = y('SPX')
    ndx_w = w('NDX'); ndx_v = v('NDX'); ndx_y = y('NDX')
    rut_w = w('RUT')
    vix_v = v('VIX'); vix_w = w('VIX')
    us10y = v('US10Y'); spread = v('2s10s')
    move  = v('MOVE'); move_w = w('MOVE')
    wti_v = v('WTI');  wti_w = w('WTI'); wti_y = y('WTI')
    gold_v = v('Gold'); gold_w = w('Gold')
    xlf_y = y('XLF');  xlk_y = y('XLK')
    dxy_v = v('DXY');  dxy_w = w('DXY')

    spx_up   = str(spx_w).startswith('+')
    rut_up   = str(rut_w).startswith('+')
    wti_down = str(wti_w).startswith('-')
    gold_dn  = str(gold_w).startswith('-')

    rut_note = (
        f"Russell 2000 ran {rut_w} too. When small caps show up like that it means the rally "
        f"has real breadth, not just a handful of mega caps holding the index up."
        if rut_up else
        f"Russell 2000 was {rut_w}. Small caps are still lagging, which tells me this is a "
        f"narrower rally than the headline numbers suggest."
    )

    oil_note = (
        f"WTI dropped {wti_w} to {wti_v} ({wti_y} YTD). Oil pulling back removes the main "
        f"inflation tail risk the Fed was watching and gives them cover to hold rates. "
        f"That's good for growth and for bank spreads."
        if wti_down else
        f"WTI pushed to {wti_v} ({wti_w} WTD, {wti_y} YTD). Oil creeping higher is worth "
        f"watching. Persistent energy inflation complicates the Fed's path."
    )

    p1 = (
        f"S&P {'had a solid week' if spx_up else 'pulled back'}, closing at {spx_v} "
        f"({spx_w} WTD, {spx_y} YTD). Nasdaq at {ndx_v} ({ndx_w} WTD, {ndx_y} YTD). "
        f"tech is still the engine and I don't see that changing. {rut_note} "
        f"VIX at {vix_v} ({vix_w} WTD), MOVE at {move} ({move_w} WTD). Both quiet. "
        f"That's the ideal setup for holding calls. You get the upside without vol eating your premium. "
        f"10-year sitting at {us10y}, 2s10s at {spread}. "
        f"Curve steepening is real money for JPM's NIM every quarter."
    )

    p2 = (
        f"{oil_note} "
        f"Gold {'eased to' if gold_dn else 'moved to'} {gold_v} ({gold_w} WTD). "
        f"{'nobody rushing to safe havens, fits the risk-on tone.' if gold_dn else 'worth watching if it keeps going.'} "
        f"Dollar at {dxy_v} ({dxy_w} WTD). Flat, no FX headwind baked into earnings. "
        f"The stat I keep coming back to: XLF is {xlf_y} YTD vs XLK at {xlk_y} YTD. "
        f"That spread doesn't stay this wide in a sustained bull market. That's the JPM trade in one line."
    )

    return f"<p>{p1}</p><p>{p2}</p>"


# ── Parsers ────────────────────────────────────────────────────────────────────

def _parse_scoreboard(entry_text: str) -> list[dict]:
    pattern = r'## 1\. Cross-Asset Scoreboard.*?\n(.*?)(?=\n---|\Z)'
    match   = re.search(pattern, entry_text, re.DOTALL)
    if not match:
        return []
    rows = []
    for line in match.group(1).split('\n'):
        if not line.startswith('|'):
            continue
        cols = [c.strip() for c in line.split('|')[1:-1]]
        if not cols or cols[0].startswith('---') or cols[0].startswith('Instrument'):
            continue
        if len(cols) >= 4:
            rows.append({'name': cols[0], 'close': cols[1] if len(cols)>1 else '',
                         'chg_1w': cols[2] if len(cols)>2 else '',
                         'chg_ytd': cols[3] if len(cols)>3 else ''})
    return rows

def _read_section(text: str, keyword: str) -> str:
    pattern = rf'##[^#\n]*{re.escape(keyword)}[^\n]*\n\n(.*?)(?=\n---|\Z)'
    match   = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
    if not match:
        return ""
    body = match.group(1).strip()
    if body.startswith("*") and ("fill" in body.lower() or "not yet" in body.lower()):
        return ""
    return body

def _md_to_html(md: str) -> str:
    lines  = md.split('\n')
    output = []
    for line in lines:
        line = line.rstrip()
        line = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', line)
        line = re.sub(r'\*(.+?)\*',     r'<em>\1</em>', line)
        line = re.sub(r'`(.+?)`',       r'<code>\1</code>', line)
        if line.startswith('- '):
            output.append(f'<li>{line[2:]}</li>')
        elif line == '':
            output.append('')
        else:
            output.append(line)
    html = '\n'.join(output)
    html = re.sub(r'(<li>.*?</li>\n)+', lambda m: f'<ul>{m.group()}</ul>', html, flags=re.DOTALL)
    result = []
    for para in html.split('\n\n'):
        para = para.strip()
        if not para:
            continue
        result.append(para if para.startswith('<') else f'<p>{para}</p>')
    return '\n'.join(result)

# ── Ticker bar ─────────────────────────────────────────────────────────────────

_TICKER_KEYS = ["SPX","NDX","VIX","US10Y","DXY","Gold","WTI","NVDA","AMZN","META","JPM"]

def _build_ticker_html(rows: list[dict]) -> str:
    lookup = {r['name'].strip('*').strip(): r for r in rows}
    items  = []
    for label in _TICKER_KEYS:
        row = lookup.get(label)
        if not row:
            continue
        close = row.get('close','n/a')
        chg   = row.get('chg_1w','')
        cls   = _chg_class(chg)
        items.append(
            f'<div class="ticker-item">'
            f'<span class="t-sym">{label}</span>'
            f'<span class="t-val">{close}</span>'
            f'<span class="t-chg {cls}">{chg}</span>'
            f'</div>'
        )
    content = ''.join(items)
    return (f'<div class="ticker-strip">'
            f'<div class="ticker-track">{content}{content}</div>'
            f'</div>')

# ── Section builders ───────────────────────────────────────────────────────────

def _build_stats_html(stats: dict) -> str:
    total   = stats.get("total_picks",   0)
    open_n  = stats.get("open_picks",    0)
    closed  = stats.get("closed_picks",  0)
    pending = stats.get("pending_picks", 0)

    # Cumulative P/L = account-weighted REALIZED P&L from closed picks +
    #                  (account-weighted live unrealized from open picks, JS).
    # We seed the static value with realized only; JS adds the live component.
    realized_pnl = stats.get("cumulative_pnl_pct")
    if realized_pnl is None:
        realized_pnl = 0.0
    pnl_val = f"{realized_pnl:+.2f}%"
    pnl_cls = ("gain" if realized_pnl > 0.005
               else "loss" if realized_pnl < -0.005
               else "muted")

    html = '<div class="stats-row">'
    # Static cards (no live update needed)
    cards = [(str(total),   "Total Picks", "navy"),
             (str(open_n),  "Open",        "gold"),
             (str(closed),  "Closed",      "muted")]
    if pending:
        cards.append((str(pending), "Pending",   "navy"))
    for val, label, cls in cards:
        html += (f'<div class="stat-card">'
                 f'<div class="stat-val {cls}">{val}</div>'
                 f'<div class="stat-lbl">{label}</div>'
                 f'</div>')
    # Cumulative P/L — id lets the JS add the live unrealized component
    html += (f'<div class="stat-card">'
             f'<div class="stat-val {pnl_cls}" id="unrealized-pnl-val" '
             f'data-realized="{realized_pnl:.4f}">{pnl_val}</div>'
             f'<div class="stat-lbl">Cumulative P/L</div>'
             f'</div>')

    # Benchmark (SPY) + Alpha — only if we have a baseline. SPY return is the
    # market over the same window; Alpha = strategy minus SPY (the number that
    # actually matters). Both refreshed live by the JS; seeded from build time.
    spy_ret  = stats.get("spy_return_build")
    spy_base = stats.get("spy_base_price")
    if spy_base and spy_ret is not None:
        spy_cls = ("gain" if spy_ret > 0.005 else "loss" if spy_ret < -0.005 else "muted")
        spy_val = f"{spy_ret:+.2f}%"
        alpha_seed = realized_pnl - spy_ret
        a_cls = ("gain" if alpha_seed > 0.005 else "loss" if alpha_seed < -0.005 else "muted")
        a_val = f"{alpha_seed:+.2f}%"
        html += (f'<div class="stat-card">'
                 f'<div class="stat-val {spy_cls}" id="spy-return-val">{spy_val}</div>'
                 f'<div class="stat-lbl">S&amp;P 500</div>'
                 f'</div>')
        html += (f'<div class="stat-card">'
                 f'<div class="stat-val {a_cls}" id="alpha-val" '
                 f'data-spybuild="{spy_ret:.4f}">{a_val}</div>'
                 f'<div class="stat-lbl">Alpha vs SPY</div>'
                 f'</div>')

    html += '</div>'
    return html


def _build_options_block(row) -> str:
    """Render the purple options block with Greeks for call/put picks."""
    opt_type = str(row.get('instrument_type','')).lower()
    if opt_type not in ('call','put'):
        return ''

    strike      = _safe(row.get('strike',''))
    # Two-leg spreads show both strikes: the leg this row is keyed on, then the other leg.
    try:
        spread_w = abs(float(row.get('short_strike')) - float(row.get('strike')))
    except (TypeError, ValueError):
        spread_w = 0.0
    if spread_w != spread_w:   # NaN when the short_strike cell is blank
        spread_w = 0.0
    strike_label = 'Strike'
    if spread_w > 0:
        # Whole-dollar strikes drop the cents so both legs fit on one line on a phone.
        def _k(v):
            v = float(v)
            return f"${v:,.0f}" if v.is_integer() else f"${v:,.2f}"
        strike       = f"{_k(row.get('strike'))} / {_k(row.get('short_strike'))}"
        strike_label = 'Strikes'
    expiry      = str(row.get('expiry',''))[:10]
    premium     = _safe(row.get('premium_paid',''))
    break_even  = _safe(row.get('break_even',''))
    leverage    = _safe_f(row.get('leverage',''), 1, 'n/a')
    delta       = _safe_f(row.get('delta',''), 3, 'n/a')
    gamma       = _safe_f(row.get('gamma',''), 4, 'n/a')
    theta       = _safe_f(row.get('theta_daily',''), 3, 'n/a')
    vega        = _safe_f(row.get('vega_1pct',''), 3, 'n/a')
    # iv_used is stored as a decimal fraction (0.3173) in W22 rows and as a
    # percent (54.0) from W23 onward. Normalise: <= 3 means it is a fraction.
    iv_pct      = _fmt_iv(row.get('iv_used',''))

    # Credit spreads store premium_paid as a negative number. You collect that
    # premium rather than paying it, and the max loss is the distance between
    # the strikes less the credit, not the premium itself.
    try:
        prem_val = float(row.get('premium_paid', 0) or 0)
    except Exception:
        prem_val = 0.0
    is_credit = prem_val < 0
    if is_credit:
        prem_label = 'Credit Collected'
        premium    = f"${abs(prem_val):.2f}"
        try:
            width    = abs(float(row.get('short_strike','')) - float(row.get('strike','')))
            max_loss = f"${width - abs(prem_val):.2f}"
        except Exception:
            max_loss = 'n/a'
        loss_title = 'Max Loss = Strike Width less Credit'
    else:
        prem_label = 'Premium Paid'
        max_loss   = premium
        loss_title = 'Max Loss = Premium Paid'

    vega_cls = 'neg' if str(vega).startswith('-') else 'pos'
    vega_disp = vega if str(vega).startswith('-') else f"+{vega}"
    if is_credit:
        lev_label, lev_val = "Max Gain", f"{premium}/share"
    elif spread_w > prem_val > 0:
        # Debit spread: the most it can make is the strike width less the debit.
        lev_label, lev_val = "Max Gain", f"${spread_w - prem_val:.2f}/share"
    else:
        lev_label, lev_val = "Leverage", f"{leverage}×"

    try:
        theta_val = float(row.get('theta_daily',0))
        theta_cls = 'neg' if theta_val < 0 else 'pos'
    except Exception:
        theta_cls = ''

    try:
        delta_val = float(row.get('delta',0))
        delta_cls = 'pos' if delta_val > 0 else 'neg'
    except Exception:
        delta_cls = ''

    type_label = opt_type.upper()

    return f"""
    <div class="options-block">
      <div class="options-title">{type_label} Option Details · {loss_title}</div>
      <div class="options-row">
        <div class="opt-item">
          <label>{strike_label}</label>
          <div class="opt-val purple">{strike}</div>
        </div>
        <div class="opt-item">
          <label>Expiry</label>
          <div class="opt-val">{expiry}</div>
        </div>
        <div class="opt-item">
          <label>{prem_label}</label>
          <div class="opt-val purple">{premium}/share</div>
        </div>
        <div class="opt-item">
          <label>Break-Even at Expiry</label>
          <div class="opt-val">{break_even}</div>
        </div>
      </div>
      <div class="options-row" style="margin-bottom:12px">
        <div class="opt-item">
          <label>IV Used</label>
          <div class="opt-val">{iv_pct}</div>
        </div>
        <div class="opt-item">
          <label>{lev_label}</label>
          <div class="opt-val purple">{lev_val}</div>
        </div>
        <div class="opt-item">
          <label>Max Loss</label>
          <div class="opt-val loss">{max_loss}/share</div>
        </div>
        <div class="opt-item">
          <label>Contract = 100 shares</label>
          <div class="opt-val">×100</div>
        </div>
      </div>
      <div class="greeks-row">
        <div class="greek-cell">
          <span class="greek-name">Delta</span>
          <span class="greek-sym">Δ</span>
          <div class="greek-val {delta_cls}">{delta}</div>
        </div>
        <div class="greek-cell">
          <span class="greek-name">Gamma</span>
          <span class="greek-sym">Γ</span>
          <div class="greek-val">{gamma}</div>
        </div>
        <div class="greek-cell">
          <span class="greek-name">Theta / day</span>
          <span class="greek-sym">Θ</span>
          <div class="greek-val {theta_cls}">{theta}</div>
        </div>
        <div class="greek-cell">
          <span class="greek-name">Vega / 1% IV</span>
          <span class="greek-sym">ν</span>
          <div class="greek-val {vega_cls}">{vega_disp}</div>
        </div>
      </div>
    </div>"""


def _build_entry_timing(row) -> str:
    """Render the amber entry-timing callout box if entry_note is present."""
    note = str(row.get("entry_note", "")).strip()
    if not note:
        return ""
    return f"""
    <div class="entry-timing">
      <div class="entry-timing-title">📅 When to Buy · Entry Timing &amp; Disclaimer</div>
      <div class="entry-timing-body">{note}</div>
    </div>"""


def _build_picks_html(picks_df: pd.DataFrame) -> str:
    if picks_df.empty:
        return '<p style="color:var(--text-muted);font-style:italic">No open positions.</p>'

    html = '<div class="picks-list">'
    for _, row in picks_df.iterrows():
        direction   = str(row.get("direction","long")).lower()
        instrument  = str(row.get("instrument_type","equity")).lower()
        pnl         = row.get("live_pnl_pct")
        pnl_cls     = _pnl_class(pnl)
        pnl_disp    = _pnl_str(pnl)
        days        = int(row["days_held"]) if pd.notna(row.get("days_held")) else 0
        conv_label, conv_cls = _conviction_badge(row.get("conviction", 3))
        rr_str, _   = _risk_reward(row["entry_price"], row["stop_price"], row["target_price"], direction)
        pct         = _range_pct(row["entry_price"], row["current_price"],
                                 row["stop_price"],  row["target_price"], direction)
        thesis      = str(row.get("thesis","")).strip()
        catalyst    = str(row.get("catalyst","")).strip()
        sector      = str(row.get("sector","")).strip()
        horizon     = {"short": "Short-term", "medium": "Medium-term", "long": "Long-term"}.get(
                          str(row.get("time_horizon","")).strip().lower(),
                          str(row.get("time_horizon","")).title())
        # Credit spreads: no stock target, so no R/R. Show the buyback target,
        # the defend level (the short strike) and max gain vs max loss instead.
        try:
            _prem = float(row.get("premium_paid", 0) or 0)
        except Exception:
            _prem = 0.0
        is_credit = _prem < 0
        if is_credit:
            conv_label, conv_cls = "Income", "b-moderate"
            _cr = abs(_prem)
            try:
                _w = abs(float(row.get("short_strike")) - float(row.get("strike")))
            except Exception:
                _w = 0.0
            m3_label, m3_val, m3_cls = "Buyback Target", f"${_cr/2:.2f}", "gain"
            m4_label, m4_val, m4_cls = "Defend At", _safe(row.get("strike")), "loss"
            # The entry note records the size as "Net credit $0.14 x 5"; default to one spread.
            _n_m = re.search(r"\$[\d.]+ x (\d+)", str(row.get("entry_note", "")))
            _n = int(_n_m.group(1)) if _n_m else 1
            _per = "per spread" if _n == 1 else f"on {_n} spreads"
            progress_html = (f'<div class="pick-progress"><div class="progress-row" style="justify-content:center">'
                             f'<span class="p-rr">Max gain ${_cr*100*_n:,.0f} · Max loss ${(_w-_cr)*100*_n:,.0f} {_per}</span>'
                             f'</div></div>')
        elif instrument in ("call", "put") and _prem > 0:
            # Real exit rules are on the option price: stop at -50% of the debit,
            # take profit at 2x for an outright option or 75% of max for a spread.
            try:
                _w = abs(float(row.get("short_strike")) - float(row.get("strike")))
            except Exception:
                _w = 0.0
            _tp   = _prem + 0.75 * (_w - _prem) if _w > _prem else 2 * _prem
            _stop = _prem / 2
            try:
                _cur = _prem * (1 + float(pnl) / 100)
            except Exception:
                _cur = _prem
            _rr  = (_tp - _prem) / (_prem - _stop)
            _bar = max(0.0, min(100.0, (_cur - _stop) / (_tp - _stop) * 100))
            m3_label, m3_val, m3_cls = "Take Profit (Option)", f"${_tp:.2f}", "gain"
            m4_label, m4_val, m4_cls = "Stop (Option)", f"${_stop:.2f}", "loss"
            progress_html = f"""<div class="pick-progress">
              <div class="progress-row">
                <span class="p-stop">${_stop:.2f} stop</span>
                <span class="p-rr">R/R {_rr:.1f}:1</span>
                <span class="p-target">${_tp:.2f} take profit</span>
              </div>
              <div class="progress-track">
                <div class="progress-fill {pnl_cls}" style="width:{_bar:.1f}%"></div>
              </div>
            </div>"""
        else:
            m3_label, m3_val, m3_cls = "Target", _safe(row['target_price']), "gain"
            m4_label, m4_val, m4_cls = "Stop", _safe(row['stop_price']), "loss"
            progress_html = None
        ticker      = str(row.get("ticker",""))
        pick_id     = str(row.get("pick_id","")).replace("-","")  # safe CSS id

        # Entered-date logic — hide "When to Buy" once position is open
        try:
            added_dt      = date.fromisoformat(str(row.get("date_added","")).strip())
            already_in    = added_dt <= _et_today()
            entered_label = added_dt.strftime("%b %d, %Y")
        except Exception:
            already_in    = False
            entered_label = ""

        # Risk display
        risk_pct = row.get("account_risk_pct","")
        try:
            risk_display = f'<span class="size-pill">{float(risk_pct):.1f}% of account</span>'
        except (ValueError, TypeError):
            risk_display = '<span style="color:var(--text-light);font-size:11px">n/a</span>'

        # Instrument badge
        if instrument == 'call':
            inst_badge = '<span class="badge b-call">CALL</span>'
        elif instrument == 'put':
            inst_badge = '<span class="badge b-put">PUT</span>'
        else:
            inst_badge = '<span class="badge b-equity">EQUITY</span>'

        # Options block
        options_html = _build_options_block(row)

        # Sparkline chart
        entry  = float(row['entry_price'])
        stop   = float(row['stop_price'])
        target = float(row['target_price'])
        if is_credit:
            try:
                _defend = float(row.get("strike"))
            except Exception:
                _defend = stop
            chart_html = _build_sparkline(ticker, entry, _defend, _defend,
                                           is_option=True, credit=True)
        elif instrument in ("call", "put") and _prem > 0:
            try:
                _be = float(row.get("break_even"))
            except Exception:
                _be = entry
            chart_html = _build_sparkline(ticker, entry, _be, _be, is_option=True, breakeven=True)
        else:
            chart_html = _build_sparkline(ticker, entry, stop, target,
                                           is_option=(instrument in ('call','put')))
        if progress_html is None:
            progress_html = f"""<div class="pick-progress">
              <div class="progress-row">
                <span class="p-stop">{_safe(row['stop_price'])} stop</span>
                <span class="p-rr">{rr_str}</span>
                <span class="p-target">{_safe(row['target_price'])} target</span>
              </div>
              <div class="progress-track">
                <div id="pfill-{pick_id}" class="progress-fill {pnl_cls}" style="width:{pct:.1f}%"></div>
              </div>
            </div>"""

        html += f"""
        <div class="pick-card {direction}">
          <div class="pick-header">
            <div class="pick-title-group">
              <div class="pick-ticker">{ticker}</div>
              <div class="pick-sub">{sector} · {horizon}</div>
            </div>
            <div class="pick-badges">
              <span class="badge b-{direction}">{direction.upper()}</span>
              {inst_badge}
              <span class="badge {conv_cls}">{conv_label}</span>
            </div>
          </div>
          <div class="pick-body">
            <div class="pick-metrics">
              <div class="metric">
                <label>Entry (Underlying)</label>
                <div class="metric-val">{_safe(row['entry_price'])}</div>
              </div>
              <div class="metric">
                <label>Current &amp; P&amp;L</label>
                <div id="cp-wrap-{pick_id}" class="metric-val {pnl_cls}">
                  <span id="cp-{pick_id}">{_safe(row['current_price'])}</span>
                  <span id="pnl-{pick_id}" class="pnl-pill {pnl_cls}">{pnl_disp}</span>
                </div>
              </div>
              <div class="metric">
                <label>{m3_label}</label>
                <div class="metric-val {m3_cls}">{m3_val}</div>
              </div>
              <div class="metric">
                <label>{m4_label}</label>
                <div class="metric-val {m4_cls}">{m4_val}</div>
              </div>
            </div>

            {progress_html}

            {options_html}

            <div class="pick-sizing-row">
              <span><strong>Position size:</strong> {risk_display}</span>
              <span><strong>Days held:</strong> {days}d</span>
              <span><strong>Instrument:</strong> {instrument.title()}</span>
              {'<span><strong>Entered:</strong> ' + entered_label + '</span>' if already_in else ''}
            </div>

            {'<div class="pick-thesis">' + thesis + '</div>' if thesis else ''}
            {'<div class="pick-catalyst">' + catalyst + '</div>' if catalyst else ''}

            {'' if already_in else _build_entry_timing(row)}

            {chart_html}
          </div>
        </div>
        """
    html += '</div>'
    return html


def _build_closed_html(df) -> str:
    """Table of every closed pick: the honest record behind the Track Record stat.

    Account impact uses the same pnl_weight basis as the Cumulative P/L stat,
    so the column sums to the realized number shown above it. For credit
    spreads the return is measured against the credit collected, not the
    max loss, which is why their weight is smaller than the position size.
    """
    if df is None or df.empty:
        return "<p style='color:var(--text-muted)'>No closed positions yet.</p>"

    rows = df.to_dict("records")
    rows.sort(key=lambda r: str(r.get("date_closed") or ""), reverse=True)

    html = ('<div class="table-wrap closed-table"><table>'
            '<thead><tr><th>Ticker</th><th class="hide-sm">Week</th><th>Structure</th>'
            '<th class="r">Return</th><th class="r">Account</th>'
            '<th class="hide-sm">Outcome</th></tr></thead><tbody>')
    total = 0.0
    for r in rows:
        try:    ret = float(r.get("realized_pnl_pct") or 0)
        except Exception: ret = 0.0
        try:    risk = float(r.get("account_risk_pct") or 0)
        except Exception: risk = 0.0
        try:    prem = float(r.get("premium_paid") or 0)
        except Exception: prem = 0.0
        wt = risk
        if prem < 0:
            try:
                credit = abs(prem)
                width  = abs(float(r.get("short_strike")) - float(r.get("strike")))
                if width > credit > 0:
                    wt = risk * credit / (width - credit)
            except Exception:
                pass
        acct = ret * wt / 100.0
        total += acct

        cls  = "gain" if ret > 0 else ("loss" if ret < 0 else "")
        # pandas turns blank CSV cells into NaN, which is truthy, so an
        # "or" chain would print "nan" for the pre-spread rows.
        def _first(*vals):
            for v in vals:
                sv = str(v).strip()
                if sv and sv.lower() != "nan":
                    return sv
            return "equity"
        kind = _first(r.get("spread_kind"), r.get("instrument_type")).replace("_", " ")
        if kind in ("call", "put"):
            kind = "long " + kind
        status = str(r.get("status") or "")
        outcome = ("Target hit"     if "target" in status else
                   "Stopped out"    if "stop"   in status else
                   "21-day close"   if "force"  in status else
                   "Earnings exit"  if "earnings" in status else
                   "Closed by hand" if "hand"   in status else "Closed")
        html += (f'<tr><td class="nm">{r.get("ticker","")}</td>'
                 f'<td class="hide-sm">{str(r.get("week_added","")).replace("2026-","")}</td>'
                 f'<td>{kind}</td>'
                 f'<td class="r {cls}">{ret:+.1f}%</td>'
                 f'<td class="r {cls}">{acct:+.2f}%</td>'
                 f'<td class="hide-sm">{outcome}</td></tr>')
    tcls = "gain" if total > 0 else ("loss" if total < 0 else "")
    html += (f'<tr><td class="sh show-lg" colspan="4">Realized total</td>'
             f'<td class="sh show-sm" colspan="3">Realized total</td>'
             f'<td class="r sh {tcls}">{total:+.2f}%</td><td class="sh hide-sm"></td></tr>')
    html += '</tbody></table></div>'
    html += ('<p style="color:var(--text-muted);font-size:9pt;font-style:italic;'
             'margin:8px 0 0 0;line-height:1.45">'
             'Exits are marked at each trade\u2019s rule level: the stop or take-profit when it '
             'was reached, the defend price when a stock crossed it, or otherwise the 21-day '
             'force-close or the day-before-earnings exit. Trades I closed by hand before any rule, and the four first-week '
             'trades from before the rules, keep their actual fills. Marks were standardized on '
             'October 18, 2026. Defend and earnings-exit prices are model estimates. This is a '
             'rules-based record, not a brokerage statement, so my actual fills can differ.</p>')
    return html


def _build_scoreboard_html(rows: list[dict]) -> str:
    if not rows:
        return "<p style='color:var(--text-muted)'>No scoreboard data.</p>"
    html = ('<div class="table-wrap"><table>'
            '<thead><tr><th>Instrument</th><th class="r">Close</th>'
            '<th class="r">1W Chg</th><th class="r">YTD Chg</th>'
            '</tr></thead><tbody>')
    for row in rows:
        name = row['name'].strip('*').strip()
        if row.get('close','') == '' and row.get('chg_1w','') == '':
            label = re.sub(r'\*+','',name).strip()
            label = re.sub(r'\s*\(.*?\)','',label).strip()
            html += f'<tr><td class="sh" colspan="4">{label}</td></tr>'
            continue
        c1 = _chg_class(row.get('chg_1w',''))
        c2 = _chg_class(row.get('chg_ytd',''))
        html += (f'<tr><td class="nm">{name}</td>'
                 f'<td class="r">{row.get("close","n/a")}</td>'
                 f'<td class="r {c1}">{row.get("chg_1w","n/a")}</td>'
                 f'<td class="r {c2}">{row.get("chg_ytd","n/a")}</td></tr>')
    html += '</tbody></table></div>'
    return html

# ── Main build ─────────────────────────────────────────────────────────────────

def _current_week_str() -> str:
    """
    Return the best available ISO week string.

    Priority:
      1. NEXT week if its entry file exists (forward-looking — Sunday picks
         posted ahead of Monday's trading week should display that week's view).
      2. Current week if its file exists.
      3. Most recent past week with an entry file.
      4. Today's ISO week as last-resort fallback.
    """
    today = _et_today()
    iso   = today.isocalendar()
    # 1) Check NEXT week first (Sunday picks → trade Monday)
    next_week = today + timedelta(days=7)
    ni = next_week.isocalendar()
    nw = f"{ni.year}-W{ni.week:02d}"
    if (ENTRIES_DIR / f"{nw}.md").exists():
        return nw
    # 2-3) Walk back up to 8 weeks
    for offset in range(8):
        check_date = today - timedelta(days=7 * offset)
        ci = check_date.isocalendar()
        w  = f"{ci.year}-W{ci.week:02d}"
        if (ENTRIES_DIR / f"{w}.md").exists():
            return w
    # 4) Absolute fallback
    return f"{iso.year}-W{iso.week:02d}"


def _spy_baseline():
    """Baseline for the S&P 500 and Alpha vs SPY stats.

    Returns (inception_date_str, spy_base_price, spy_return_pct):
      - inception_date = earliest date_added across all picks (track start)
      - spy_base_price = SPY's dividend-adjusted close on the last trading day
        on or before that date. The first picks were priced off that close, so
        both sides of the comparison start from the same moment.
      - spy_return_pct = (current SPY / base - 1) * 100, a total return

    Yahoo's adjusted closes are scaled to today's price, so current price over
    adjusted base is SPY's total return with dividends reinvested. The scaling
    changes after every ex-dividend date, so the base is refetched each build.
    A failed fetch falls back to the cached base and last-known return instead
    of dropping the cards. Returns (None, None, None) only if there is no data
    AND no cache.
    """
    import json as _json
    cache_path = _PROJECT_ROOT / "data" / "spy_baseline.json"
    METHOD = "total_return_from_prior_close"

    def _load_cache():
        try:
            return _json.loads(cache_path.read_text())
        except Exception:
            return {}

    cache = _load_cache()
    try:
        from scripts.picks import _load_ledger
        df = _load_ledger()
        dates = [str(d).strip() for d in df["date_added"].tolist() if str(d).strip()]
        incept = min(dates) if dates else cache.get("inception")
    except Exception:
        incept = cache.get("inception")
    if not incept:
        return (None, None, None)

    # Cached values only count if they were computed the same way for the same start.
    cache_ok = cache.get("inception") == incept and cache.get("method") == METHOD
    base, base_date = None, None
    ret = cache.get("last_return") if cache_ok else None
    try:
        import yfinance as yf
        start = date.fromisoformat(incept) - timedelta(days=10)
        hist = yf.Ticker("SPY").history(start=start.isoformat(), auto_adjust=False)
        if hist is not None and not hist.empty:
            idx = [d.date() for d in hist.index]
            prior = [i for i, d in enumerate(idx) if d <= date.fromisoformat(incept)]
            if prior:
                base      = float(hist["Adj Close"].iloc[prior[-1]])
                base_date = idx[prior[-1]].isoformat()
                ret       = (float(hist["Close"].iloc[-1]) / base - 1) * 100
        cur = float(yf.Ticker("SPY").fast_info.last_price or 0)
        if cur and base:
            ret = (cur / base - 1) * 100
    except Exception:
        pass
    if base is None and cache_ok:
        base, base_date = cache.get("base"), cache.get("base_date")
    if base is None:
        return (incept, None, None)        # no base and no cache: omit cards

    try:
        cache_path.write_text(_json.dumps({
            "inception": incept, "method": METHOD, "base_date": base_date,
            "base": round(base, 4),
            "last_return": round(ret, 4) if ret is not None else None,
        }))
    except Exception:
        pass
    return (incept, round(base, 4), round(ret, 4) if ret is not None else None)


def build_site(week_str: str | None = None) -> Path:
    """Generate website/index.html. Returns output path."""
    from scripts.picks import get_open_picks, compute_track_record

    if week_str is None:
        week_str = _current_week_str()

    entry_path      = ENTRIES_DIR     / f"{week_str}.md"
    newsletter_path = NEWSLETTERS_DIR / f"{week_str}.md"
    entry_text = entry_path.read_text(encoding="utf-8")      if entry_path.exists()      else ""
    nl_text    = newsletter_path.read_text(encoding="utf-8") if newsletter_path.exists() else entry_text

    scoreboard_rows = _parse_scoreboard(entry_text)

    try:
        open_picks = get_open_picks()
    except Exception:
        open_picks = pd.DataFrame()

    # Every non-open row in the ledger, for the Closed Positions table.
    try:
        _all = pd.read_csv(_PROJECT_ROOT / "data" / "picks_ledger.csv")
        closed_picks = _all[~_all["status"].astype(str).str.startswith("open")].copy()
    except Exception:
        closed_picks = pd.DataFrame()

    try:
        stats = compute_track_record()
    except Exception:
        stats = {"total_picks":0,"open_picks":0,"closed_picks":0,
                 "win_rate":None,"avg_winner":None,"avg_loser":None}

    # Benchmark baseline (SPY) for the Alpha vs SPY stat
    try:
        _inc, _spybase, _spyret = _spy_baseline()
        stats["inception_date"]   = _inc or ""
        stats["spy_base_price"]   = _spybase
        stats["spy_return_build"] = _spyret
    except Exception:
        pass

    # Build picks JSON — include build-time option premiums so the browser
    # can compute accurate P&L = (current_premium - entry_premium) * 100
    # without needing CORS access to the options chain.
    # Picks also carry build_spot so the JS can delta-adjust for intraday moves.
    def _sfloat(val, default=0.0):
        """Safe float: converts NaN/None/invalid → default."""
        try:
            v = float(val)
            return default if (v != v) else v
        except (TypeError, ValueError):
            return default

    def _fetch_build_premium(ticker, expiry_str, strike, instrument):
        """Fetch current option mid-price at build time (Python has direct Yahoo access).
        Finds nearest available expiry if stored date is a holiday/weekend.
        Returns (mid_price, stock_price) or (None, None) on failure."""
        try:
            import yfinance as yf
            t = yf.Ticker(ticker)
            available = t.options
            if not available:
                return None, None
            from datetime import datetime as _dt
            target_dt = _dt.strptime(expiry_str[:10], "%Y-%m-%d")
            best_exp  = min(available, key=lambda e: abs((_dt.strptime(e, "%Y-%m-%d") - target_dt).days))
            chain = t.option_chain(best_exp)
            contracts = chain.calls if instrument.lower() == "call" else chain.puts
            row = contracts[abs(contracts["strike"] - float(strike)) < 0.01]
            if row.empty:
                row = contracts.iloc[(contracts["strike"] - float(strike)).abs().argsort()[:1]]
            r    = row.iloc[0]
            bid  = float(r.get("bid") or 0)
            ask  = float(r.get("ask") or 0)
            mid  = (bid + ask) / 2 if bid > 0 and ask > 0 else float(r.get("lastPrice") or 0)
            spot = float(t.fast_info.last_price or 0)
            return (mid if mid > 0 else None), (spot if spot > 0 else None)
        except Exception:
            return None, None

    def _fetch_spread_net(ticker, expiry_str, long_strike, short_strike, kind, spread_kind):
        """For a vertical spread, fetch BOTH legs and return the actual net debit
        (or credit equivalent for premium-sell spreads). Returns (net_mid, spot)
        or (None, None) on failure.
        kind = 'call' or 'put' (the option type — both legs same type for vertical).
        spread_kind = 'bull_call' / 'bear_put' (debit) or 'bear_call' / 'bull_put' (credit).
        """
        try:
            import yfinance as yf
            t = yf.Ticker(ticker)
            available = t.options
            if not available:
                return None, None
            from datetime import datetime as _dt
            target_dt = _dt.strptime(expiry_str[:10], "%Y-%m-%d")
            best_exp  = min(available, key=lambda e: abs((_dt.strptime(e, "%Y-%m-%d") - target_dt).days))
            chain = t.option_chain(best_exp)
            contracts = chain.calls if kind == "call" else chain.puts

            def _leg(strike):
                row = contracts[abs(contracts["strike"] - float(strike)) < 0.01]
                if row.empty:
                    row = contracts.iloc[(contracts["strike"] - float(strike)).abs().argsort()[:1]]
                r = row.iloc[0]
                bid = float(r.get("bid") or 0); ask = float(r.get("ask") or 0)
                return (bid + ask) / 2 if bid > 0 and ask > 0 else float(r.get("lastPrice") or 0)

            long_mid  = _leg(long_strike)
            short_mid = _leg(short_strike)
            spot = float(t.fast_info.last_price or 0)

            # DEBIT spreads (bull_call, bear_put): net = long - short (positive = cost)
            # CREDIT spreads (bear_call, bull_put): net = long - short (negative = collected)
            # The JS computes (current_value - entry_premium) so we just need consistent sign.
            net = long_mid - short_mid
            return (net if net != 0 else None), (spot if spot > 0 else None)
        except Exception:
            return None, None

    _picks_js_list = []
    if not open_picks.empty:
        for _, _pr in open_picks.iterrows():
            try:
                _instr  = str(_pr.get("instrument_type", "equity")).lower()
                _is_opt = _instr in ("call", "put")
                _is_pending = str(_pr.get("status","")).lower() == "pending"
                _p = {
                    "id":            str(_pr.get("pick_id", "")).replace("-", ""),
                    "ticker":        str(_pr.get("ticker", "")),
                    "entry":         _sfloat(_pr.get("entry_price"),  0.0),
                    "direction":     str(_pr.get("direction", "long")).lower(),
                    "stop":          _sfloat(_pr.get("stop_price"),   0.0),
                    "target":        _sfloat(_pr.get("target_price"), 0.0),
                    "instrument":    _instr,
                    "entry_premium": _sfloat(_pr.get("premium_paid"), 0.0),
                    "premium":       _sfloat(_pr.get("premium_paid"), 0.0),  # kept for compat
                    "delta":         _sfloat(_pr.get("delta"),  1.0 if not _is_opt else 0.5),
                    "gamma":         _sfloat(_pr.get("gamma"),  0.0),
                    "build_premium": 0.0,   # filled below for options
                    "build_spot":    0.0,   # filled below
                    "pending":       _is_pending,    # if True, JS skips live P&L
                    # % of account this pick risks — used to account-weight
                    # its contribution to the headline Cumulative P/L stat.
                    "account_risk_pct": _sfloat(_pr.get("account_risk_pct"), 0.0),
                }
                if _is_opt:
                    _p["strike"] = _sfloat(_pr.get("strike"), 0.0)
                    _exp = str(_pr.get("expiry", "")).strip()
                    _short_strike = _sfloat(_pr.get("short_strike"), 0.0)
                    _spread_kind  = str(_pr.get("spread_kind", "")).strip()

                    if _exp and len(_exp) >= 10:
                        _p["expiry"] = _exp[:10]

                        if _is_pending:
                            # Pending picks: not placed yet, so seed at the entry
                            # premium as cost basis (0% P/L until live). Still set
                            # spread metadata + normalize the credit sign so the
                            # math is correct the moment it promotes to open.
                            if _short_strike > 0:
                                _p["is_credit"]    = _spread_kind in ("bear_call", "bull_put")
                                _p["short_strike"] = _short_strike
                                _p["spread_kind"]  = _spread_kind
                            if _p["entry_premium"] < 0:
                                _p["entry_premium"] = abs(_p["entry_premium"])
                                _p["premium"]       = _p["entry_premium"]
                            _p["build_premium"] = abs(_p["entry_premium"]) or 0.01
                            _p["build_spot"]    = _p["entry"]
                        elif _short_strike > 0:
                            # Vertical SPREAD position: fetch both legs, compute net
                            _is_credit = _spread_kind in ("bear_call", "bull_put")
                            _p["is_credit"]   = _is_credit
                            _p["short_strike"] = _short_strike
                            _p["spread_kind"]  = _spread_kind

                            _bprem, _bspot = _fetch_spread_net(
                                _p["ticker"], _exp,
                                _p["strike"], _short_strike, _instr, _spread_kind
                            )
                            if _bprem is not None:
                                # Always store positive "current cost to close" semantically.
                                # For debit spread → cost to close = current spread mid
                                # For credit spread → cost to close = what you'd PAY to buy back
                                _p["build_premium"] = round(abs(_bprem), 4)
                            if _bspot is not None:
                                _p["build_spot"] = round(_bspot, 4)
                            # Normalize entry_premium to POSITIVE = absolute cost basis
                            if _p["entry_premium"] < 0:
                                _p["entry_premium"] = abs(_p["entry_premium"])
                                _p["premium"]       = _p["entry_premium"]
                        else:
                            # Single-leg option (not a spread)
                            _bprem, _bspot = _fetch_build_premium(
                                _p["ticker"], _exp, _p["strike"], _instr
                            )
                            if _bprem is not None:
                                _p["build_premium"] = round(_bprem, 4)
                            if _bspot is not None:
                                _p["build_spot"] = round(_bspot, 4)
                else:
                    # For equities, build_spot = live spot (used as delta-adj anchor)
                    try:
                        import yfinance as _yf
                        _bspot = float(_yf.Ticker(_p["ticker"]).fast_info.last_price or 0)
                        _p["build_spot"] = round(_bspot, 4)
                    except Exception:
                        _p["build_spot"] = _p["entry"]
                # Account-weight basis for the Cumulative P/L stat: credit
                # collected for credit spreads, premium paid otherwise. Mixing
                # a "% of credit" return with a max-loss weight overstates P/L.
                _risk = _p["account_risk_pct"]
                if _p.get("is_credit"):
                    _credit = abs(_p.get("entry_premium", 0.0))
                    _width  = abs(_p.get("short_strike", 0.0) - _p.get("strike", 0.0))
                    _p["pnl_weight"] = (round(_risk * _credit / (_width - _credit), 4)
                                        if _width > _credit > 0 else _risk)
                else:
                    _p["pnl_weight"] = _risk
                _picks_js_list.append(_p)
            except Exception:
                pass
    picks_json  = json.dumps(_picks_js_list)
    try:
        import yfinance as _yf
        _bar = _yf.Ticker('SPY').history(period='5d').index[-1]
        _asof = _bar.strftime('%b %d, %Y')
    except Exception:
        _asof = datetime.now().strftime('%b %d, %Y')
    try:
        from zoneinfo import ZoneInfo
        _btime = datetime.now(ZoneInfo("America/New_York")).strftime('%b %d, %-I:%M %p ET')
    except Exception:
        _btime = datetime.now().strftime('%b %d, %H:%M')
    script_html = (SCRIPT_V5.replace('__PICKS_JSON__', picks_json)
                            .replace('__PRICE_ASOF__', _asof)
                            .replace('__BUILD_TIME__', _btime))
    script_html = script_html.replace('__SPY_BASE__', json.dumps(stats.get("spy_base_price") or 0))

    # Prose — fall back to auto-generated narrative if not written yet
    written_narrative = _read_section(nl_text, "Narrative")
    if written_narrative:
        narrative_html = _md_to_html(written_narrative)
        narrative_src  = "analyst"
    else:
        narrative_html = _auto_narrative(scoreboard_rows)
        narrative_src  = "auto"

    written_view = _read_section(nl_text, "My View")
    my_view_html = _md_to_html(written_view) if written_view else (
        "<em>My View section not yet written. Fill it in the journal entry.</em>"
    )

    # Header metadata
    hm       = re.search(r'# (.+?) · (.+)', entry_text)
    week_lbl = hm.group(1).strip() if hm else week_str
    date_rng = hm.group(2).strip() if hm else ""
    tm       = re.search(r'\*\*Theme:\*\*\s*(.*)', entry_text)
    raw_theme = tm.group(1).strip() if tm else "Theme not yet set. Fill it in the journal entry."
    theme = raw_theme.strip('*').strip()

    # Add avg unrealized P&L to stats dict so _build_stats_html can render it
    if not open_picks.empty and 'live_pnl_pct' in open_picks.columns:
        vals = open_picks['live_pnl_pct'].dropna()
        if len(vals):
            stats['avg_unrealized_pnl'] = float(vals.mean())

    # Build components
    ticker_html     = _build_ticker_html(scoreboard_rows)
    stats_html      = _build_stats_html(stats)
    picks_html      = _build_picks_html(open_picks)
    closed_html     = _build_closed_html(closed_picks)
    scoreboard_html = _build_scoreboard_html(scoreboard_rows)

    auto_note = (
        ' <span style="font-size:9px;color:var(--text-light);'
        'font-style:italic;font-weight:400">(auto-generated from scoreboard data — '
        'write section 6 in your journal to override)</span>'
        if narrative_src == "auto" else ""
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
  <meta http-equiv="Pragma" content="no-cache">
  <meta http-equiv="Expires" content="0">
  <title>The Reins Report · {week_lbl}</title>
  <style>{CSS}</style>
  <script>
  {script_html}
  </script>
</head>
<body>

<header class="masthead">
  <div class="masthead-inner">
    <div style="display:flex;align-items:center;gap:16px">
      <svg viewBox="0 0 44 44" xmlns="http://www.w3.org/2000/svg"
           style="width:44px;height:44px;flex-shrink:0;border-radius:8px">
        <rect width="44" height="44" rx="8" fill="#b8960c"/>
        <rect x="2.5" y="2.5" width="39" height="39" rx="6" fill="#0d1f35"/>
        <text x="22" y="31" text-anchor="middle"
              font-family="Georgia,'Times New Roman',serif"
              font-size="19" font-weight="900" fill="#b8960c" letter-spacing="-1">RR</text>
      </svg>
      <div>
        <div class="pub-eyebrow">Independent Research · Carter Reins</div>
        <div class="pub-name">The Reins Report</div>
        <div class="pub-tagline">Equity &amp; options research · not financial advice</div>
      </div>
    </div>
    <div class="masthead-right">
      <div class="pub-week">{week_lbl}</div>
      <div class="pub-date">{date_rng} · Updated {_et_today().strftime('%b %d, %Y')}</div>
      <div style="margin-top:6px;display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <div id="live-indicator" style="color:rgba(255,255,255,.4)">⚫ MARKET CLOSED</div>
        <div id="live-ts" style="font-size:9.5px;color:rgba(255,255,255,.28);letter-spacing:.05em"></div>
      </div>
    </div>
  </div>
</header>

{ticker_html}

<div class="page-wrap">

  <div class="market-overview">
    <div class="overview-kicker">Market Structure · {week_lbl}</div>
    <div class="overview-theme">{theme}</div>
    <div class="overview-body">{narrative_html}</div>
  </div>

  <div class="about-panel">
    <div class="about-avatar">CR</div>
    <div class="about-body">
      <div class="about-name">Carter Reins, Aspiring Trader</div>
      <div class="about-desc">
        Finance student and full time market obsessive. I run a systematic long/short options
        strategy: a model ranks the S&amp;P 500 on eight factors, a volatility read picks the
        structure, and conviction sets the size. Every trade is defined risk with a hard max loss
        and a mechanical exit. Some weeks that is three ideas, some weeks one, some weeks none.
        I grade every call against the S&amp;P 500. That's the whole game.
      </div>
      <div class="about-tags">
        <span class="about-tag">Trading Since High School</span>
        <span class="about-tag">Systematic L/S</span>
        <span class="about-tag">Defined Risk Options</span>
        <span class="about-tag">Conviction Sizing</span>
        <span class="about-tag">S&amp;P 500 Benchmarked</span>
      </div>
    </div>
  </div>

  <section>
    <div class="section-label">📊 Track Record</div>
    {stats_html}
  </section>

  <section>
    <div class="section-label">📈 Open Positions</div>
    {picks_html}
  </section>

  <section>
    <div class="section-label">🗂 Closed Positions</div>
    {closed_html}
  </section>

  <section>
    <div class="section-label">🌐 Cross-Asset Scoreboard</div>
    {scoreboard_html}
  </section>

</div>

<footer>
  <div class="footer-inner">
    <div class="disclaimer">
      All content reflects personal research and opinion only. Nothing on this page
      constitutes financial advice, a recommendation to buy or sell any security, or
      a solicitation of any kind. Past performance does not guarantee future results.
      Options involve significant risk and are not suitable for all investors.
    </div>
    <div class="pub-credit">The Reins Report · {_et_today().year} · Independent Research</div>
  </div>
</footer>

</body>
</html>"""

    WEBSITE_DIR.mkdir(parents=True, exist_ok=True)
    out = WEBSITE_DIR / "index.html"
    out.write_text(html, encoding="utf-8")
    return out
