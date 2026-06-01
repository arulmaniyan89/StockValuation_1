import React, { useState, useCallback, useRef, useEffect } from "react";
import {
  Upload, Trash2, ChevronDown, ChevronUp, Loader2,
  TrendingUp, TrendingDown, Minus, HelpCircle,
  CheckCircle, XCircle, AlertTriangle, Download,
  Play, StopCircle, FileSpreadsheet, Settings2,
} from "lucide-react";
import { toast } from "react-hot-toast";
import clsx from "clsx";

// ─── Constants ────────────────────────────────────────────────────────────────

const EXCHANGES = ["NSE", "BSE", "US"];

const EXCHANGE_SUFFIX = { NSE: ".NS", BSE: ".BO", US: "" };

const CAT_META = {
  valuation:    { label: "Valuation",        icon: "📊", color: "blue",    weight: "30%" },
  fundamentals: { label: "Fundamentals",     icon: "💪", color: "emerald", weight: "35%" },
  risk:         { label: "Risk",             icon: "⚠️", color: "red",     weight: "20%" },
  future:       { label: "Future Potential", icon: "🚀", color: "purple",  weight: "15%" },
};

const STATUS_COLORS = {
  green:  { bg: "bg-emerald-900/30", text: "text-emerald-400", border: "border-emerald-800" },
  yellow: { bg: "bg-yellow-900/30",  text: "text-yellow-400",  border: "border-yellow-800" },
  red:    { bg: "bg-red-900/30",     text: "text-red-400",     border: "border-red-800"    },
  na:     { bg: "bg-gray-800/40",    text: "text-gray-500",    border: "border-gray-700"   },
};

const VERDICT_STYLE = {
  BUY:   { bg: "bg-emerald-600", text: "text-white",    icon: TrendingUp,   label: "BUY"   },
  HOLD:  { bg: "bg-yellow-500",  text: "text-gray-900", icon: Minus,        label: "HOLD"  },
  AVOID: { bg: "bg-red-600",     text: "text-white",    icon: TrendingDown, label: "AVOID" },
  "N/A": { bg: "bg-gray-700",    text: "text-gray-300", icon: HelpCircle,   label: "N/A"   },
};

const SCORE_BAR_COLOR = { blue:"bg-blue-500", emerald:"bg-emerald-500", red:"bg-red-400", purple:"bg-purple-500" };
const BORDER_COLOR    = { blue:"border-blue-800", emerald:"border-emerald-800", red:"border-red-800", purple:"border-purple-800" };
const TEXT_COLOR      = { blue:"text-blue-400", emerald:"text-emerald-400", red:"text-red-400", purple:"text-purple-400" };

// ─── Helper: apply exchange suffix ────────────────────────────────────────────

function applyExchangeSuffix(rawTickers, exchange) {
  const suffix = EXCHANGE_SUFFIX[exchange] ?? "";
  return rawTickers.map(t => (t.includes(".") ? t : t + suffix));
}

// ─── Sub-components ────────────────────────────────────────────────────────────

function StatusIcon({ status }) {
  if (status === "green")  return <CheckCircle   className="w-4 h-4 text-emerald-400 shrink-0" />;
  if (status === "red")    return <XCircle        className="w-4 h-4 text-red-400    shrink-0" />;
  if (status === "yellow") return <AlertTriangle  className="w-4 h-4 text-yellow-400 shrink-0" />;
  return <HelpCircle className="w-4 h-4 text-gray-600 shrink-0" />;
}

function ScoreBar({ score, color = "blue" }) {
  return (
    <div className="flex items-center gap-2 mt-1">
      <div className="flex-1 h-1.5 bg-gray-800 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-700 ${SCORE_BAR_COLOR[color]}`}
          style={{ width: `${Math.min(100, score || 0)}%` }}
        />
      </div>
      <span className="text-xs font-semibold text-white w-7 text-right shrink-0">
        {score != null ? Math.round(score) : "—"}
      </span>
    </div>
  );
}

function PriceTargetBar({ current, low, mid, high }) {
  const vals = [current, low, mid, high].filter(v => v != null && v > 0);
  if (vals.length < 2) return null;
  const mn    = Math.min(...vals) * 0.88;
  const mx    = Math.max(...vals) * 1.12;
  const range = mx - mn;
  if (range <= 0) return null;
  const pct = v => ((v - mn) / range) * 100;

  return (
    <div className="relative h-8 w-full select-none">
      {/* track */}
      <div className="absolute top-1/2 left-0 right-0 h-1 -translate-y-1/2 bg-gray-700 rounded" />
      {/* range band */}
      {low != null && high != null && (
        <div
          className="absolute top-1/2 h-1 -translate-y-1/2 bg-blue-900/70 rounded"
          style={{ left: `${pct(low)}%`, width: `${pct(high) - pct(low)}%` }}
        />
      )}
      {/* mid line */}
      {mid != null && (
        <div
          className="absolute top-0 bottom-0 w-0.5 bg-blue-400"
          style={{ left: `${pct(mid)}%` }}
          title={`Base: ${mid.toFixed(2)}`}
        />
      )}
      {/* current price */}
      {current != null && (
        <div
          className="absolute top-0 bottom-0 w-1 bg-white rounded"
          style={{ left: `${pct(current)}%` }}
          title={`Current: ${current.toFixed(2)}`}
        />
      )}
      <div className="absolute top-full mt-1 flex justify-between w-full text-[10px] text-gray-600">
        <span>◻ current</span><span>▏ base target</span>
      </div>
    </div>
  );
}

function ChecksSection({ catKey, checks, score }) {
  const [open, setOpen] = useState(true);
  const meta = CAT_META[catKey];
  if (!meta || !checks?.length) return null;
  const green = checks.filter(c => c.status === "green").length;

  return (
    <div className="card overflow-hidden">
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center gap-3 px-4 py-3 hover:bg-gray-800/50 transition text-left"
      >
        <span className="text-lg">{meta.icon}</span>
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <span className={`text-sm font-semibold ${TEXT_COLOR[meta.color]}`}>{meta.label}</span>
            <span className="text-xs text-gray-500">· {meta.weight}</span>
          </div>
          <ScoreBar score={score} color={meta.color} />
        </div>
        <span className="text-xs text-gray-500 mr-2">{green}/{checks.length} ✅</span>
        {open ? <ChevronUp className="w-4 h-4 text-gray-500 shrink-0" />
               : <ChevronDown className="w-4 h-4 text-gray-500 shrink-0" />}
      </button>
      {open && (
        <div className="px-4 pb-4 border-t border-gray-800 pt-3 space-y-1.5">
          {checks.map((c, i) => {
            const sc = STATUS_COLORS[c.status] || STATUS_COLORS.na;
            return (
              <div key={i} className={`flex items-start gap-2.5 px-3 py-2 rounded-lg border ${sc.bg} ${sc.border}`}>
                <StatusIcon status={c.status} />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <span className="text-xs font-semibold text-white">{c.name}</span>
                    {c.value && (
                      <span className={`text-xs font-mono font-bold ${sc.text}`}>{c.value}</span>
                    )}
                  </div>
                  {c.note      && <p className="text-xs text-gray-400 mt-0.5">{c.note}</p>}
                  {c.benchmark && <p className="text-[11px] text-gray-600 mt-0.5">{c.benchmark}</p>}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function StockDetailCard({ result }) {
  const [activeTab, setActiveTab] = useState("overview");
  if (!result) return null;

  const vs = VERDICT_STYLE[result.verdict] || VERDICT_STYLE["N/A"];
  const VIcon = vs.icon;
  const currency = result.currency || "$";
  const upside = result.upside_pct;

  if (result.error && result.verdict === "N/A") {
    return (
      <div className="card p-5 space-y-3">
        <div className="flex items-start gap-3">
          <span className="text-2xl shrink-0">⚠️</span>
          <div>
            <div className="font-semibold text-red-300">Could not evaluate {result.ticker}</div>
            <p className="text-sm text-gray-400 mt-1">{result.error}</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2 pt-2 border-t border-gray-800">
          {[
            { label: "Screener.in",  href: `https://www.screener.in/company/${result.ticker.replace(/\.(NS|BO)$/,"")}/`, icon: "🔍" },
            { label: "NSE India",    href: `https://www.nseindia.com/get-quotes/equity?symbol=${result.ticker.replace(/\.(NS|BO)$/,"")}`, icon: "🏛" },
            { label: "TradingView", href: `https://www.tradingview.com/chart/?symbol=NSE%3A${result.ticker.replace(/\.(NS|BO)$/,"")}`, icon: "📊" },
          ].map(({ label, href, icon }) => (
            <a key={label} href={href} target="_blank" rel="noopener noreferrer"
               className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-800 border border-gray-700
                          text-xs text-gray-400 hover:text-white transition">
              {icon} {label} ↗
            </a>
          ))}
        </div>
      </div>
    );
  }

  const tabs = [
    { key: "overview",      label: "Overview" },
    { key: "valuation",     label: "📊 Valuation" },
    { key: "fundamentals",  label: "💪 Fundamentals" },
    { key: "risk",          label: "⚠️ Risk" },
    { key: "future",        label: "🚀 Future" },
  ];

  return (
    <div className="space-y-4">
      {/* Header card */}
      <div className="card p-5">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <div className="text-xs text-gray-500 uppercase tracking-widest">{result.ticker}</div>
            <h2 className="text-xl font-bold text-white mt-0.5">{result.company_name || result.ticker}</h2>
            <div className="flex flex-wrap gap-2 mt-1.5">
              {result.sector && result.sector !== "Unknown" && (
                <span className="text-xs text-gray-400 bg-gray-800 px-2 py-0.5 rounded">{result.sector}</span>
              )}
              {result.industry && result.industry !== result.sector && result.industry !== "Unknown" && (
                <span className="text-xs text-gray-500">{result.industry}</span>
              )}
            </div>
          </div>
          <div className="flex items-center gap-3 flex-wrap">
            {result.current_price && (
              <div className="text-right">
                <div className="text-2xl font-bold text-white">
                  {currency}{result.current_price.toLocaleString("en-IN", { maximumFractionDigits: 2 })}
                </div>
                {upside != null && (
                  <div className={`text-sm font-semibold ${upside >= 0 ? "text-emerald-400" : "text-red-400"}`}>
                    {upside >= 0 ? "+" : ""}{(upside * 100).toFixed(1)}% upside
                  </div>
                )}
              </div>
            )}
            <div className={`flex items-center gap-2 px-4 py-3 rounded-xl ${vs.bg} ${vs.text}`}>
              <VIcon className="w-5 h-5" />
              <span className="text-lg font-bold">{vs.label}</span>
            </div>
          </div>
        </div>

        {/* Overall score bar */}
        <div className="mt-4">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs text-gray-500">Overall Score</span>
            <span className="text-base font-bold text-white">{result.overall_score}/100</span>
          </div>
          <div className="h-2.5 bg-gray-800 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-700 ${
                result.overall_score >= 70 ? "bg-emerald-500"
                : result.overall_score >= 50 ? "bg-yellow-500" : "bg-red-500"
              }`}
              style={{ width: `${result.overall_score}%` }}
            />
          </div>
          <div className="flex justify-between text-[11px] text-gray-600 mt-0.5">
            <span>0</span><span>AVOID &lt;50</span><span>HOLD 50–70</span><span>BUY ≥70</span><span>100</span>
          </div>
        </div>
      </div>

      {/* Category score cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {Object.entries(CAT_META).map(([key, meta]) => {
          const score = result.category_scores?.[key] ?? null;
          return (
            <div key={key} className={`card border ${BORDER_COLOR[meta.color]} p-3 text-center`}>
              <div className="text-xl mb-1">{meta.icon}</div>
              <div className="text-xs text-gray-400 mb-1">{meta.label}</div>
              <div className="text-2xl font-bold text-white">{score != null ? Math.round(score) : "—"}</div>
              <div className="text-xs text-gray-600">{meta.weight}</div>
            </div>
          );
        })}
      </div>

      {/* Price targets */}
      {result.price_target_mid && (
        <div className="card p-4">
          <div className="text-sm font-semibold text-white mb-3">Price Targets</div>
          <div className="grid grid-cols-3 gap-3 text-center mb-4">
            {[
              { label: "Bear", val: result.price_target_low,  color: "text-red-400"     },
              { label: "Base", val: result.price_target_mid,  color: "text-blue-400"    },
              { label: "Bull", val: result.price_target_high, color: "text-emerald-400" },
            ].map(({ label, val, color }) => (
              <div key={label}>
                <div className="text-xs text-gray-500">{label}</div>
                <div className={`text-base font-bold ${color}`}>
                  {val
                    ? `${currency}${val.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`
                    : "—"}
                </div>
              </div>
            ))}
          </div>
          <PriceTargetBar
            current={result.current_price}
            low={result.price_target_low}
            mid={result.price_target_mid}
            high={result.price_target_high}
          />
          {result.dcf?.intrinsic && (
            <p className="mt-3 text-xs text-gray-500">
              DCF intrinsic ({result.dcf.method}): {currency}{result.dcf.intrinsic.toFixed(2)}
              {result.dcf.growth_rate_used != null &&
                ` · growth rate used: ${(result.dcf.growth_rate_used * 100).toFixed(1)}%`}
            </p>
          )}
        </div>
      )}

      {/* Detailed checks — tabs for each category */}
      <div className="flex gap-1 flex-wrap">
        {tabs.map(t => (
          <button
            key={t.key}
            onClick={() => setActiveTab(t.key)}
            className={clsx(
              "px-3 py-1.5 rounded-lg text-xs font-medium transition",
              activeTab === t.key ? "tab-active" : "tab-inactive"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {activeTab === "overview" && (
        <div className="space-y-3">
          {Object.entries(CAT_META).map(([catKey]) => (
            <ChecksSection
              key={catKey}
              catKey={catKey}
              checks={result.checks?.[catKey]}
              score={result.category_scores?.[catKey]}
            />
          ))}
        </div>
      )}
      {Object.keys(CAT_META).map(catKey => (
        activeTab === catKey && (
          <ChecksSection
            key={catKey}
            catKey={catKey}
            checks={result.checks?.[catKey]}
            score={result.category_scores?.[catKey]}
          />
        )
      ))}

      {/* External links */}
      <div className="card p-4">
        <div className="text-xs text-gray-500 mb-2">Verify on external platforms</div>
        <div className="flex flex-wrap gap-2">
          {[
            { label: "Screener.in",  href: `https://www.screener.in/company/${result.ticker.replace(/\.(NS|BO)$/,"")}/`, icon: "🔍" },
            { label: "NSE India",    href: `https://www.nseindia.com/get-quotes/equity?symbol=${result.ticker.replace(/\.(NS|BO)$/,"")}`, icon: "🏛" },
            { label: "TradingView", href: `https://www.tradingview.com/chart/?symbol=NSE%3A${result.ticker.replace(/\.(NS|BO)$/,"")}`, icon: "📊" },
            { label: "Yahoo Finance",href: `https://finance.yahoo.com/quote/${result.ticker}`, icon: "💹" },
          ].map(({ label, href, icon }) => (
            <a key={label} href={href} target="_blank" rel="noopener noreferrer"
               className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-800 border border-gray-700
                          text-xs text-gray-400 hover:text-white transition">
              {icon} {label} ↗
            </a>
          ))}
        </div>
      </div>
    </div>
  );
}

function SummaryTable({ results, onSelectTicker }) {
  if (!results || Object.keys(results).length === 0) return null;
  const rows = Object.values(results).sort((a, b) => (b.overall_score || 0) - (a.overall_score || 0));

  const verdictDot = v => {
    if (v === "BUY")   return <span className="w-2 h-2 rounded-full bg-emerald-500 inline-block mr-1.5" />;
    if (v === "HOLD")  return <span className="w-2 h-2 rounded-full bg-yellow-500 inline-block mr-1.5" />;
    if (v === "AVOID") return <span className="w-2 h-2 rounded-full bg-red-500    inline-block mr-1.5" />;
    return <span className="w-2 h-2 rounded-full bg-gray-500 inline-block mr-1.5" />;
  };

  // Download as CSV
  const downloadCSV = () => {
    const headers = ["Ticker","Company","Price","Score","Valuation","Fundamentals","Risk","Future","Verdict","Upside%"];
    const lines = rows.map(r => [
      r.ticker,
      r.company_name || "",
      r.current_price?.toFixed(2) || "",
      r.overall_score?.toFixed(1) || "",
      r.category_scores?.valuation?.toFixed(1) || "",
      r.category_scores?.fundamentals?.toFixed(1) || "",
      r.category_scores?.risk?.toFixed(1) || "",
      r.category_scores?.future?.toFixed(1) || "",
      r.verdict || "",
      r.upside_pct != null ? (r.upside_pct * 100).toFixed(1) : "",
    ].join(","));
    const csv = [headers.join(","), ...lines].join("\n");
    const blob = new Blob([csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "evaluation_results.csv"; a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-gray-300">{rows.length} stock(s) analysed</h3>
        <button onClick={downloadCSV} className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-800
          border border-gray-700 text-xs text-gray-400 hover:text-white transition">
          <Download className="w-3.5 h-3.5" /> Download CSV
        </button>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs border-collapse">
          <thead>
            <tr className="border-b border-gray-800 text-gray-500 text-left">
              <th className="py-2 pr-3 font-medium">Ticker</th>
              <th className="py-2 pr-3 font-medium hidden sm:table-cell">Company</th>
              <th className="py-2 pr-3 font-medium text-right">Price</th>
              <th className="py-2 pr-3 font-medium text-right">Score</th>
              <th className="py-2 pr-3 font-medium text-right hidden md:table-cell">Val.</th>
              <th className="py-2 pr-3 font-medium text-right hidden md:table-cell">Fund.</th>
              <th className="py-2 pr-3 font-medium text-right hidden md:table-cell">Risk</th>
              <th className="py-2 pr-3 font-medium text-right hidden md:table-cell">Fut.</th>
              <th className="py-2 pr-3 font-medium">Verdict</th>
              <th className="py-2     font-medium text-right hidden sm:table-cell">Upside</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(r => {
              const vs = VERDICT_STYLE[r.verdict] || VERDICT_STYLE["N/A"];
              const rowBg = r.verdict === "BUY"   ? "bg-emerald-950/20 hover:bg-emerald-950/40"
                          : r.verdict === "HOLD"  ? "bg-yellow-950/20  hover:bg-yellow-950/40"
                          : r.verdict === "AVOID" ? "bg-red-950/20     hover:bg-red-950/40"
                          : "hover:bg-gray-800/40";
              return (
                <tr
                  key={r.ticker}
                  onClick={() => onSelectTicker(r.ticker)}
                  className={`border-b border-gray-800/50 cursor-pointer transition ${rowBg}`}
                >
                  <td className="py-2 pr-3 font-mono font-semibold text-white">{r.ticker}</td>
                  <td className="py-2 pr-3 text-gray-300 hidden sm:table-cell max-w-[150px] truncate">
                    {r.company_name || "—"}
                  </td>
                  <td className="py-2 pr-3 text-right text-gray-200">
                    {r.current_price
                      ? `${r.currency}${r.current_price.toLocaleString("en-IN",{maximumFractionDigits:2})}`
                      : "—"}
                  </td>
                  <td className="py-2 pr-3 text-right">
                    <span className={`font-bold ${
                      r.overall_score >= 70 ? "text-emerald-400"
                      : r.overall_score >= 50 ? "text-yellow-400" : "text-red-400"
                    }`}>
                      {r.overall_score?.toFixed(0) ?? "—"}
                    </span>
                  </td>
                  <td className="py-2 pr-3 text-right text-gray-400 hidden md:table-cell">
                    {r.category_scores?.valuation?.toFixed(0) ?? "—"}
                  </td>
                  <td className="py-2 pr-3 text-right text-gray-400 hidden md:table-cell">
                    {r.category_scores?.fundamentals?.toFixed(0) ?? "—"}
                  </td>
                  <td className="py-2 pr-3 text-right text-gray-400 hidden md:table-cell">
                    {r.category_scores?.risk?.toFixed(0) ?? "—"}
                  </td>
                  <td className="py-2 pr-3 text-right text-gray-400 hidden md:table-cell">
                    {r.category_scores?.future?.toFixed(0) ?? "—"}
                  </td>
                  <td className="py-2 pr-3">
                    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-bold ${vs.bg} ${vs.text}`}>
                      {verdictDot(r.verdict)}{vs.label}
                    </span>
                  </td>
                  <td className="py-2 text-right hidden sm:table-cell">
                    {r.upside_pct != null
                      ? <span className={r.upside_pct >= 0 ? "text-emerald-400" : "text-red-400"}>
                          {r.upside_pct >= 0 ? "+" : ""}{(r.upside_pct * 100).toFixed(1)}%
                        </span>
                      : <span className="text-gray-600">—</span>
                    }
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ─── Landing page ─────────────────────────────────────────────────────────────

function LandingPage() {
  return (
    <div className="max-w-2xl mx-auto py-16 px-4 text-center space-y-8">
      <div>
        <div className="text-5xl mb-4">📈</div>
        <h1 className="text-3xl font-bold text-white mb-2">Stock Evaluation Dashboard</h1>
        <p className="text-gray-400">Upload your stock list, select your exchange, and get a comprehensive BUY / HOLD / AVOID analysis.</p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-left">
        {Object.entries(CAT_META).map(([key, meta]) => (
          <div key={key} className={`card border ${BORDER_COLOR[meta.color]} p-3`}>
            <div className="text-xl mb-1">{meta.icon}</div>
            <div className={`text-xs font-semibold ${TEXT_COLOR[meta.color]}`}>{meta.label}</div>
            <div className="text-[11px] text-gray-600 mt-0.5">{meta.weight} weight</div>
          </div>
        ))}
      </div>

      <div className="card p-5 text-left space-y-3 text-sm text-gray-400">
        <div className="font-semibold text-gray-200 text-base">How to use</div>
        <ol className="space-y-2 list-decimal list-inside">
          <li>Prepare an Excel / CSV with a <span className="text-white font-medium">Ticker</span> column (no suffix needed)</li>
          <li>Upload the file in the sidebar — choose exchange per file (NSE / BSE / US)</li>
          <li>Optionally add tickers manually</li>
          <li>Click <span className="text-white font-medium">Run Analysis</span> and watch results stream in</li>
          <li>Click any stock row to see full detail — all 34 checks explained</li>
        </ol>
      </div>

      <div className="card p-4 text-left">
        <div className="text-xs text-gray-500 mb-2 font-medium">Sample Excel format</div>
        <table className="w-full text-xs">
          <thead><tr className="text-gray-500 border-b border-gray-800"><th className="py-1 pr-4 font-medium">Ticker</th><th className="py-1 font-medium">Notes</th></tr></thead>
          <tbody className="text-gray-300">
            {[["RELIANCE","Select NSE or BSE"],["TCS","Select NSE or BSE"],["HDFCBANK","Select NSE or BSE"],["AAPL","Select US"],["MSFT","Select US"]].map(([t,n]) => (
              <tr key={t} className="border-b border-gray-800/50">
                <td className="py-1.5 pr-4 font-mono text-white">{t}</td>
                <td className="py-1.5 text-gray-500">{n}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ─── Main Dashboard ────────────────────────────────────────────────────────────

export default function Dashboard() {
  // ── File management state ─────────────────────────────────────────────────
  const [fileStore, setFileStore] = useState([]);
  // fileStore: [{id, filename, rawTickers, warnings, exchange, parsing, file}]

  const [manualInput,    setManualInput]    = useState("");
  const [manualExchange, setManualExchange] = useState("NSE");
  const [discountRate,   setDiscountRate]   = useState(10);    // percent
  const [terminalGrowth, setTerminalGrowth] = useState(3);     // percent
  const [dcfOpen,        setDcfOpen]        = useState(false);
  const [dragOver,       setDragOver]       = useState(false);

  // ── Analysis state ────────────────────────────────────────────────────────
  const [running,    setRunning]    = useState(false);
  const [progress,   setProgress]   = useState({ current: 0, total: 0, ticker: "" });
  const [results,    setResults]    = useState({});    // {ticker: resultData}
  const [fileGroups, setFileGroups] = useState([]);    // [{label, tickers}] snapshot
  const abortRef = useRef(null);

  // ── View state ────────────────────────────────────────────────────────────
  const [outerTab,       setOuterTab]       = useState(0);   // 0 = overall, N = group N-1
  const [innerTabs,      setInnerTabs]      = useState({});  // {groupIdx: tabIdx}
  const [selectedTicker, setSelectedTicker] = useState(null);// for drill-down

  // ── Computed ──────────────────────────────────────────────────────────────
  const allTickers = (() => {
    const seen = new Set();
    const out = [];
    for (const f of fileStore) {
      if (!f.rawTickers?.length) continue;
      const withSuffix = applyExchangeSuffix(f.rawTickers, f.exchange);
      for (const t of withSuffix) {
        if (!seen.has(t)) { seen.add(t); out.push(t); }
      }
    }
    if (manualInput.trim()) {
      const raws = manualInput.split(",").map(t => t.trim().toUpperCase()).filter(Boolean);
      const withSuffix = applyExchangeSuffix(raws, manualExchange);
      for (const t of withSuffix) {
        if (!seen.has(t)) { seen.add(t); out.push(t); }
      }
    }
    return out;
  })();

  // Compute live file groups (for sidebar preview)
  const liveFileGroups = (() => {
    const groups = [];
    for (const f of fileStore) {
      if (!f.rawTickers?.length) continue;
      const tickers = applyExchangeSuffix(f.rawTickers, f.exchange);
      groups.push({ label: `📄 ${f.filename} (${f.exchange})`, tickers });
    }
    if (manualInput.trim()) {
      const raws = manualInput.split(",").map(t => t.trim().toUpperCase()).filter(Boolean);
      const tickers = applyExchangeSuffix(raws, manualExchange);
      if (tickers.length) groups.push({ label: `✏️ Manual (${manualExchange})`, tickers });
    }
    return groups;
  })();

  const hasResults = Object.keys(results).length > 0;
  const staleWarning = hasResults && fileStore.length >
    fileGroups.filter(g => !g.label.startsWith("✏️")).length;

  // ── File upload handler ───────────────────────────────────────────────────
  const handleFiles = useCallback(async (fileList) => {
    for (const file of Array.from(fileList)) {
      if (fileStore.some(f => f.filename === file.name)) continue;
      const id = Math.random().toString(36).slice(2, 10);
      const entry = { id, filename: file.name, rawTickers: [], warnings: [], exchange: "NSE", parsing: true, file };
      setFileStore(prev => [...prev, entry]);

      // Parse via API
      try {
        const fd = new FormData();
        fd.append("file", file);
        const res = await fetch("/api/parse-file", { method: "POST", body: fd });
        const data = await res.json();
        setFileStore(prev => prev.map(f =>
          f.id === id
            ? { ...f, rawTickers: data.tickers || [], warnings: data.warnings || [], parsing: false }
            : f
        ));
      } catch (err) {
        setFileStore(prev => prev.map(f =>
          f.id === id
            ? { ...f, rawTickers: [], warnings: [`Parse error: ${err.message}`], parsing: false }
            : f
        ));
      }
    }
  }, [fileStore]);

  const handleDrop = useCallback(e => {
    e.preventDefault();
    setDragOver(false);
    handleFiles(e.dataTransfer.files);
  }, [handleFiles]);

  const handleInputChange = useCallback(e => {
    handleFiles(e.target.files);
    e.target.value = "";
  }, [handleFiles]);

  const removeFile = useCallback(id => {
    setFileStore(prev => prev.filter(f => f.id !== id));
  }, []);

  const setExchange = useCallback((id, exchange) => {
    setFileStore(prev => prev.map(f => f.id === id ? { ...f, exchange } : f));
  }, []);

  // ── Run Analysis ──────────────────────────────────────────────────────────
  const runAnalysis = useCallback(async () => {
    if (!allTickers.length || running) return;

    setRunning(true);
    setResults({});
    setSelectedTicker(null);
    setOuterTab(0);
    setInnerTabs({});
    const snapshot = [...liveFileGroups];
    setFileGroups(snapshot);
    setProgress({ current: 0, total: allTickers.length, ticker: "" });

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const response = await fetch("/api/evaluate/stream", {
        method:  "POST",
        headers: { "Content-Type": "application/json" },
        body:    JSON.stringify({
          tickers:         allTickers,
          discount_rate:   discountRate / 100,
          terminal_growth: terminalGrowth / 100,
        }),
        signal: controller.signal,
      });

      if (!response.ok) {
        throw new Error(`Server error: ${response.status}`);
      }

      const reader  = response.body.getReader();
      const decoder = new TextDecoder();
      let   buffer  = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";     // keep incomplete last line

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          try {
            const event = JSON.parse(line.slice(6));
            if (event.type === "progress") {
              setProgress({ current: event.index + 1, total: event.total, ticker: event.ticker });
            } else if (event.type === "result") {
              setResults(prev => ({ ...prev, [event.ticker]: event.data }));
            } else if (event.type === "complete") {
              toast.success(`Analysis complete — ${allTickers.length} stock(s) evaluated`);
            }
          } catch { /* skip malformed */ }
        }
      }
    } catch (err) {
      if (err.name !== "AbortError") {
        toast.error(`Analysis failed: ${err.message}`);
      }
    } finally {
      setRunning(false);
      abortRef.current = null;
    }
  }, [allTickers, liveFileGroups, running, discountRate, terminalGrowth]);

  const stopAnalysis = useCallback(() => {
    abortRef.current?.abort();
    setRunning(false);
  }, []);

  // ── Results helpers ───────────────────────────────────────────────────────
  const verdictIcon = v =>
    v === "BUY" ? "🟢" : v === "HOLD" ? "🟡" : v === "AVOID" ? "🔴" : "⚪";

  const currentGroup = fileGroups[outerTab - 1];
  const currentGroupResults = currentGroup
    ? Object.fromEntries(currentGroup.tickers.filter(t => results[t]).map(t => [t, results[t]]))
    : null;

  const innerTab = innerTabs[outerTab] ?? 0;
  const setInnerTab = idx => setInnerTabs(prev => ({ ...prev, [outerTab]: idx }));

  // The "current" stock list for the active outer tab
  const activeResults = outerTab === 0 ? results : (currentGroupResults ?? {});

  // Inner tabs for the active outer tab
  const activeTickerList = outerTab === 0
    ? Object.keys(results)
    : (currentGroup?.tickers.filter(t => results[t]) ?? []);

  // ── Sidebar component ─────────────────────────────────────────────────────
  const fileInputRef = useRef(null);

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="flex h-[calc(100vh-3.5rem)]">
      {/* ── SIDEBAR ─────────────────────────────────────────────────────── */}
      <aside className="w-72 shrink-0 flex flex-col border-r border-gray-800 overflow-y-auto">
        <div className="flex-1 p-4 space-y-4">
          <div>
            <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Upload Stock List</div>
            <div className="text-[11px] text-gray-600 mb-2">Columns: Ticker / Symbol / Stock — no suffix needed</div>

            {/* Drop zone */}
            <div
              onDragOver={e => { e.preventDefault(); setDragOver(true); }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={clsx(
                "border-2 border-dashed rounded-xl p-4 text-center cursor-pointer transition",
                dragOver ? "border-blue-500 bg-blue-900/20" : "border-gray-700 hover:border-gray-500"
              )}
            >
              <Upload className="w-5 h-5 mx-auto text-gray-500 mb-1" />
              <div className="text-xs text-gray-500">
                Drop Excel / CSV here<br />
                <span className="text-gray-600">or click to browse</span>
              </div>
            </div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".xlsx,.xls,.csv"
              multiple
              onChange={handleInputChange}
              className="hidden"
            />
          </div>

          {/* Uploaded files */}
          {fileStore.length > 0 && (
            <div className="space-y-2">
              <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Uploaded Files</div>
              {fileStore.map(f => (
                <div key={f.id} className="card p-3 space-y-2">
                  <div className="flex items-start gap-2">
                    <FileSpreadsheet className="w-4 h-4 text-blue-400 shrink-0 mt-0.5" />
                    <div className="flex-1 min-w-0">
                      <div className="text-xs font-semibold text-white truncate">{f.filename}</div>
                      {f.parsing
                        ? <div className="text-[11px] text-gray-500 flex items-center gap-1 mt-0.5">
                            <Loader2 className="w-3 h-3 animate-spin" /> Parsing…
                          </div>
                        : f.rawTickers?.length > 0
                          ? <div className="text-[11px] text-emerald-400 mt-0.5">✅ {f.rawTickers.length} ticker(s)</div>
                          : <div className="text-[11px] text-red-400 mt-0.5">⚠️ 0 tickers</div>
                      }
                    </div>
                    <button onClick={() => removeFile(f.id)} className="shrink-0 text-gray-600 hover:text-red-400 transition">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  {/* Warnings */}
                  {f.warnings?.filter(w => w).map((w, i) => (
                    <div key={i} className={`text-[11px] rounded px-2 py-1 ${
                      f.rawTickers?.length === 0 ? "text-red-300 bg-red-900/20" : "text-gray-500"
                    }`}>
                      {w}
                    </div>
                  ))}

                  {/* Exchange selector */}
                  {f.rawTickers?.length > 0 && (
                    <div className="flex items-center gap-1 bg-gray-800 rounded-lg p-0.5">
                      {EXCHANGES.map(ex => (
                        <button
                          key={ex}
                          onClick={() => setExchange(f.id, ex)}
                          className={clsx(
                            "flex-1 py-1 rounded-md text-[11px] font-semibold transition",
                            f.exchange === ex ? "bg-blue-600 text-white" : "text-gray-500 hover:text-gray-300"
                          )}
                        >
                          {ex}
                        </button>
                      ))}
                    </div>
                  )}

                  {/* Preview */}
                  {f.rawTickers?.length > 0 && (
                    <details className="text-[11px]">
                      <summary className="text-gray-500 cursor-pointer hover:text-gray-300 transition">
                        Preview tickers ({applyExchangeSuffix(f.rawTickers, f.exchange).slice(0,3).join(", ")}{f.rawTickers.length > 3 ? "…" : ""})
                      </summary>
                      <div className="mt-1.5 bg-gray-800 rounded p-2 text-gray-400 max-h-24 overflow-y-auto">
                        {applyExchangeSuffix(f.rawTickers, f.exchange).join(", ")}
                      </div>
                    </details>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Manual input */}
          <div>
            <div className="text-xs font-semibold text-gray-400 uppercase tracking-wider mb-2">Manual Tickers <span className="normal-case font-normal text-gray-600">(optional)</span></div>
            <input
              type="text"
              value={manualInput}
              onChange={e => setManualInput(e.target.value.toUpperCase())}
              placeholder="INFY, AAPL, HDFCBANK"
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-xs
                         text-white placeholder-gray-600 focus:outline-none focus:border-blue-500 transition mb-2"
            />
            <div className="flex items-center gap-1 bg-gray-800 rounded-lg p-0.5">
              {EXCHANGES.map(ex => (
                <button
                  key={ex}
                  onClick={() => setManualExchange(ex)}
                  className={clsx(
                    "flex-1 py-1 rounded-md text-[11px] font-semibold transition",
                    manualExchange === ex ? "bg-blue-600 text-white" : "text-gray-500 hover:text-gray-300"
                  )}
                >
                  {ex}
                </button>
              ))}
            </div>
          </div>

          {/* DCF Settings */}
          <div>
            <button
              onClick={() => setDcfOpen(o => !o)}
              className="flex items-center gap-2 text-xs font-semibold text-gray-400 uppercase tracking-wider hover:text-gray-200 transition w-full"
            >
              <Settings2 className="w-3.5 h-3.5" />
              DCF Settings
              {dcfOpen ? <ChevronUp className="w-3.5 h-3.5 ml-auto" /> : <ChevronDown className="w-3.5 h-3.5 ml-auto" />}
            </button>
            {dcfOpen && (
              <div className="mt-2 space-y-3 card p-3">
                <div>
                  <div className="flex justify-between text-xs text-gray-400 mb-1">
                    <span>Discount Rate</span>
                    <span className="text-white font-semibold">{discountRate}%</span>
                  </div>
                  <input type="range" min="8" max="15" value={discountRate}
                    onChange={e => setDiscountRate(+e.target.value)}
                    className="w-full accent-blue-500" />
                  <div className="flex justify-between text-[10px] text-gray-600"><span>8%</span><span>15%</span></div>
                </div>
                <div>
                  <div className="flex justify-between text-xs text-gray-400 mb-1">
                    <span>Terminal Growth</span>
                    <span className="text-white font-semibold">{terminalGrowth}%</span>
                  </div>
                  <input type="range" min="1" max="5" value={terminalGrowth}
                    onChange={e => setTerminalGrowth(+e.target.value)}
                    className="w-full accent-blue-500" />
                  <div className="flex justify-between text-[10px] text-gray-600"><span>1%</span><span>5%</span></div>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Run button — sticky footer */}
        <div className="p-4 border-t border-gray-800 space-y-2">
          {allTickers.length > 0 && (
            <div className="text-[11px] text-gray-500 text-center">
              {allTickers.length} stock(s) ready
            </div>
          )}
          {running ? (
            <>
              <div className="text-[11px] text-gray-400 text-center">
                <Loader2 className="w-3 h-3 animate-spin inline mr-1" />
                Evaluating {progress.ticker} ({progress.current}/{progress.total})…
              </div>
              <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-blue-500 rounded-full transition-all duration-300"
                  style={{ width: `${progress.total ? (progress.current / progress.total) * 100 : 0}%` }}
                />
              </div>
              <button onClick={stopAnalysis} className="w-full flex items-center justify-center gap-2 px-4 py-2
                rounded-lg border border-red-700 text-red-400 hover:bg-red-900/20 text-sm font-semibold transition">
                <StopCircle className="w-4 h-4" /> Stop
              </button>
            </>
          ) : (
            <button
              onClick={runAnalysis}
              disabled={!allTickers.length}
              className="w-full btn-primary justify-center py-2.5 text-sm"
            >
              <Play className="w-4 h-4" />
              Run Analysis
            </button>
          )}
        </div>
      </aside>

      {/* ── MAIN CONTENT ─────────────────────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto">
        {!hasResults ? (
          <LandingPage />
        ) : (
          <div className="p-4 md:p-6 space-y-4 max-w-screen-xl mx-auto">
            {/* Stale warning */}
            {staleWarning && (
              <div className="bg-yellow-900/30 border border-yellow-700 rounded-lg px-4 py-2.5 text-sm text-yellow-300">
                ⚠️ New files uploaded after last analysis — click <strong>Run Analysis</strong> to include them.
              </div>
            )}

            {/* Outer tabs */}
            <div className="flex gap-1 flex-wrap border-b border-gray-800 pb-2">
              {["📋 Overall Summary", ...fileGroups.map(g => g.label)].map((label, i) => (
                <button
                  key={i}
                  onClick={() => { setOuterTab(i); setSelectedTicker(null); }}
                  className={clsx(
                    "px-3 py-1.5 rounded-lg text-xs font-medium transition",
                    outerTab === i ? "tab-active" : "tab-inactive"
                  )}
                >
                  {label}
                </button>
              ))}
            </div>

            {/* Inner tabs (Summary + per-stock) */}
            {Object.keys(activeResults).length > 0 ? (
              <>
                <div className="flex gap-1 flex-wrap">
                  {["📊 Summary", ...activeTickerList.map(t => {
                    const v = results[t]?.verdict;
                    return `${verdictIcon(v)} ${t}`;
                  })].map((label, i) => (
                    <button
                      key={i}
                      onClick={() => {
                        setInnerTab(i);
                        setSelectedTicker(i === 0 ? null : activeTickerList[i - 1]);
                      }}
                      className={clsx(
                        "px-3 py-1.5 rounded-lg text-xs font-medium transition",
                        innerTab === i ? "tab-active" : "tab-inactive"
                      )}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                <div className="mt-2">
                  {innerTab === 0 ? (
                    <SummaryTable
                      results={activeResults}
                      onSelectTicker={t => {
                        const idx = activeTickerList.indexOf(t);
                        if (idx >= 0) {
                          setInnerTab(idx + 1);
                          setSelectedTicker(t);
                        }
                      }}
                    />
                  ) : (
                    <StockDetailCard result={results[selectedTicker]} />
                  )}
                </div>
              </>
            ) : (
              <div className="text-center py-16 text-gray-600">
                <div className="text-3xl mb-2">📭</div>
                <p className="text-sm">No results for this file group.</p>
                <p className="text-xs mt-1">Click Run Analysis to fetch results.</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
