import React, { useState, useMemo } from 'react';
import { motion } from 'framer-motion';
import {
  BrainCircuit,
  Play,
  AlertTriangle,
  Sparkles,
  Upload,
  Rows3,
  Percent,
  Activity,
  Cpu,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts';
import { runAnomalyDetection } from '../services/api';

function AnomalyTooltip({ active, payload }) {
  if (active && payload && payload.length) {
    const item = payload[0].payload;
    return (
      <div className="glass-card px-3.5 py-2.5 text-xs shadow-xl border border-slate-200 dark:border-white/10">
        <div className="font-mono font-bold text-slate-900 dark:text-white mb-1">
          Row #{item.row_number}
        </div>
        <div className="text-rose-500 font-mono">
          Decision Score: <strong>{item.anomaly_score}</strong>
        </div>
        <div className="text-slate-500 dark:text-slate-400 mt-1">
          Top driver: <strong>{item.topDriver}</strong>
        </div>
      </div>
    );
  }
  return null;
}

export default function AnomaliesView({ auditData, currentFile, currentFileName }) {
  const [contaminationPct, setContaminationPct] = useState(5); // 1% to 20%
  const [result, setResult]                     = useState(null);
  const [loading, setLoading]                   = useState(false);
  const [error, setError]                       = useState(null);

  const totalRows = auditData?.report?.total_rows ?? 0;
  const isSmallDemo = !currentFile || totalRows < 10;

  async function handleRunScan() {
    if (!currentFile) return;
    setLoading(true);
    setError(null);
    try {
      const data = await runAnomalyDetection(currentFile, contaminationPct / 100);
      setResult(data);
    } catch (e) {
      setError(e.message || 'Anomaly detection failed.');
    } finally {
      setLoading(false);
    }
  }

  const chartData = useMemo(() => {
    if (!result?.anomalies?.length) return [];
    return result.anomalies.slice(0, 15).map(a => ({
      name: `#${a.row_number}`,
      row_number: a.row_number,
      anomaly_score: a.anomaly_score,
      severity: Number(Math.abs(a.anomaly_score).toFixed(4)),
      topDriver: a.top_contributing_columns?.[0]?.column || '—',
    }));
  }, [result]);

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="p-6 md:p-8 flex flex-col gap-6 h-full overflow-y-auto max-w-[1600px] mx-auto w-full"
    >
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="score-label">Unsupervised Machine Learning</span>
          <h1 className="text-xl md:text-2xl font-bold tracking-tight text-slate-900 dark:text-white mt-0.5 flex items-center gap-2.5">
            <BrainCircuit size={22} className="text-brand-violet" />
            <span>ML Anomaly Detection</span>
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-300 mt-1">
            Multivariate outlier scoring powered by scikit-learn <span className="font-mono text-brand-cyan">IsolationForest</span> across numeric attributes.
          </p>
        </div>

        {/* Sensitivity Controls + Run Button */}
        <div className="glass-card px-4 py-3 flex flex-wrap items-center gap-4 border border-slate-200/80 dark:border-white/10">
          <div className="flex flex-col gap-1 min-w-[180px]">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-600 dark:text-slate-300">Contamination</span>
              <span className="font-mono font-bold text-brand-cyan">{contaminationPct}%</span>
            </div>
            <input
              type="range"
              min={1}
              max={20}
              step={1}
              value={contaminationPct}
              onChange={e => setContaminationPct(Number(e.target.value))}
              className="accent-brand-cyan cursor-pointer"
            />
          </div>

          <button
            onClick={handleRunScan}
            disabled={loading || !currentFile}
            className="glass-btn-primary disabled:opacity-40"
          >
            <Play size={14} />
            <span>{loading ? 'Scanning…' : 'Run IsolationForest Scan'}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs flex items-center gap-2">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      {/* Graceful notice when viewing small demo or no uploaded file */}
      {isSmallDemo && !result && (
        <div className="glass-card p-7 border border-slate-200/80 dark:border-white/10 flex flex-col sm:flex-row items-start sm:items-center gap-5">
          <div className="w-12 h-12 rounded-2xl bg-brand-violet/10 text-brand-violet flex items-center justify-center flex-shrink-0">
            <Upload size={22} />
          </div>
          <div className="space-y-1">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              {!currentFile
                ? `Demo dataset (${currentFileName || 'sample.csv'}) has ${totalRows} rows`
                : `Dataset too small for ML scan (${totalRows} rows)`}
            </h3>
            <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 leading-relaxed">
              Unsupervised <span className="font-mono">IsolationForest</span> requires an uploaded CSV with at least <strong>10 numeric rows</strong> to establish a reliable multivariate baseline. Use <strong>Upload CSV</strong> in the header to scan a larger dataset.
            </p>
          </div>
        </div>
      )}

      {/* Skipped Response Banner */}
      {result && result.status === 'skipped' && (
        <div className="glass-card p-6 border border-amber-500/30 bg-amber-500/5 flex items-start gap-4">
          <AlertTriangle size={20} className="text-amber-500 flex-shrink-0 mt-0.5" />
          <div className="space-y-1">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              ML Scan Skipped
            </h3>
            <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-300">
              {result.reason}
            </p>
          </div>
        </div>
      )}

      {/* Completed ML Scan Results */}
      {result && result.status === 'completed' && (
        <>
          {/* KPI Strip */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="glass-card p-5 border-t-2 border-t-brand-violet">
              <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
                <span className="uppercase font-bold tracking-wider">Model</span>
                <Cpu size={15} className="text-brand-violet" />
              </div>
              <div className="font-mono font-bold text-sm text-slate-900 dark:text-white truncate">
                {result.model}
              </div>
              <div className="text-[11px] text-slate-400 mt-1 truncate">
                Features: {result.numeric_columns_used.join(', ')}
              </div>
            </div>

            <div className="glass-card p-5 border-t-2 border-t-brand-cyan">
              <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
                <span className="uppercase font-bold tracking-wider">Rows Evaluated</span>
                <Rows3 size={15} className="text-brand-cyan" />
              </div>
              <div className="font-mono font-extrabold text-2xl text-slate-900 dark:text-white">
                {result.rows_evaluated.toLocaleString()}
              </div>
              <div className="text-[11px] text-slate-400 mt-1">Valid numeric records</div>
            </div>

            <div className="glass-card p-5 border-t-2 border-t-rose-500">
              <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
                <span className="uppercase font-bold tracking-wider">Anomalies Detected</span>
                <Activity size={15} className="text-rose-500" />
              </div>
              <div className="font-mono font-extrabold text-2xl text-rose-500">
                {result.anomalies_detected.toLocaleString()}
              </div>
              <div className="text-[11px] text-slate-400 mt-1">Flagged as multivariate outliers</div>
            </div>

            <div className="glass-card p-5 border-t-2 border-t-amber-500">
              <div className="flex items-center justify-between text-xs text-slate-400 mb-2">
                <span className="uppercase font-bold tracking-wider">Anomaly Rate</span>
                <Percent size={15} className="text-amber-500" />
              </div>
              <div className="font-mono font-extrabold text-2xl text-amber-500">
                {result.anomaly_rate_pct}%
              </div>
              <div className="text-[11px] text-slate-400 mt-1">Sensitivity: {contaminationPct}%</div>
            </div>
          </div>

          {/* Chart of Top Anomaly Magnitudes */}
          {chartData.length > 0 && (
            <div className="glass-card p-6">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h3 className="font-bold text-sm text-slate-800 dark:text-white">
                    Top Outlier Severity Magnitude
                  </h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Absolute IsolationForest decision boundary distance for the top {chartData.length} anomalies
                  </p>
                </div>
                <span className="text-xs font-mono text-brand-violet flex items-center gap-1">
                  <Sparkles size={13} /> Ranked by extremity
                </span>
              </div>

              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 10, right: 10, left: -15, bottom: 0 }}>
                    <defs>
                      <linearGradient id="anomalyBarGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#F43F5E" stopOpacity={0.95} />
                        <stop offset="100%" stopColor="#7C3AED" stopOpacity={0.7} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(150,150,150,0.1)" />
                    <XAxis
                      dataKey="name"
                      tick={{ fill: '#888888', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fill: '#888888', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip content={<AnomalyTooltip />} cursor={{ fill: 'rgba(255,255,255,0.04)' }} />
                    <Bar dataKey="severity" fill="url(#anomalyBarGrad)" radius={[6, 6, 0, 0]} maxBarSize={42} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Flagged Rows Table */}
          <div className="glass-card overflow-hidden border border-slate-200/80 dark:border-white/10">
            <div className="px-5 py-3.5 border-b border-slate-200 dark:border-white/10 flex items-center justify-between">
              <h3 className="font-bold text-sm text-slate-800 dark:text-white">
                Flagged Anomalous Rows (Top {result.anomalies.length})
              </h3>
              <span className="text-xs text-slate-400 font-mono">
                Sorted by lowest IsolationForest score
              </span>
            </div>

            <div className="overflow-auto max-h-96">
              <table className="w-full text-xs sm:text-sm border-collapse">
                <thead className="sticky top-0 bg-slate-100/90 dark:bg-slate-900/90 backdrop-blur-md z-10">
                  <tr>
                    {['Row #', 'Anomaly Score', 'Top Contributing Columns (Z-Score)', 'Row Preview'].map(h => (
                      <th
                        key={h}
                        className="text-left text-[11px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider px-4 py-3 border-b border-slate-200 dark:border-white/10 whitespace-nowrap"
                      >
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.anomalies.map((item, idx) => (
                    <tr
                      key={idx}
                      className="border-b border-slate-100 dark:border-white/5 hover:bg-slate-50/80 dark:hover:bg-white/[0.03] transition-colors"
                    >
                      <td className="px-4 py-3 font-mono text-brand-cyan font-bold text-xs whitespace-nowrap">
                        #{item.row_number}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        <span className="px-2.5 py-0.5 rounded-full font-mono text-xs font-bold bg-rose-500/10 text-rose-500 border border-rose-500/20">
                          {item.anomaly_score}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap gap-1.5">
                          {(item.top_contributing_columns || []).map((c, cIdx) => (
                            <span
                              key={cIdx}
                              className="text-[11px] px-2 py-0.5 rounded-lg font-mono bg-violet-500/10 text-violet-600 dark:text-violet-300 border border-violet-500/20"
                            >
                              {c.column} ({c.z_score >= 0 ? `+${c.z_score}` : c.z_score}σ)
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="px-4 py-3 font-mono text-[11px] text-slate-500 dark:text-slate-400 max-w-md truncate">
                        {Object.entries(item.row_preview || {})
                          .slice(0, 5)
                          .map(([k, v]) => `${k}=${v}`)
                          .join(', ')}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </motion.div>
  );
}
