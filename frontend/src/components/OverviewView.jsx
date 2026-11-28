import React, { useMemo } from 'react';
import { motion } from 'framer-motion';
import {
  CheckCircle2,
  ShieldCheck,
  Fingerprint,
  AlertTriangle,
  ArrowRight,
  Database,
  Layers,
  Sparkles,
  Download,
  Search,
  CheckCircle,
  XCircle,
  FileSpreadsheet
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
  CartesianGrid,
} from 'recharts';

function getGradeInfo(score) {
  if (score == null) return { grade: 'UNRATED', text: 'Unconstrained', color: 'indigo', pillBg: 'bg-indigo-500/10 text-indigo-400 border-indigo-500/30' };
  if (score >= 85) return { grade: 'EXCELLENT', text: 'Production Ready', color: 'emerald', pillBg: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/30 shadow-[0_0_12px_rgba(16,185,129,0.2)]' };
  if (score >= 65) return { grade: 'ATTENTION', text: 'Needs Attention', color: 'amber', pillBg: 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/30 shadow-[0_0_12px_rgba(245,158,11,0.2)]' };
  return { grade: 'CRITICAL', text: 'Critical Gate Failed', color: 'rose', pillBg: 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/30 shadow-[0_0_12px_rgba(244,63,94,0.2)]' };
}

function CustomTooltip({ active, payload, label }) {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div className="glass-card px-3.5 py-2.5 text-xs shadow-xl border border-slate-200 dark:border-white/10">
        <div className="font-semibold text-slate-800 dark:text-white mb-1">{label}</div>
        <div className="flex items-center gap-2 text-slate-600 dark:text-slate-300">
          <span className="w-2 h-2 rounded-full bg-brand-cyan" />
          <span>Completeness: <strong className="font-mono text-brand-cyan">{data.pct}%</strong></span>
        </div>
        {data.missing > 0 && (
          <div className="text-brand-rose font-mono text-[11px] mt-0.5">
            {data.missing} missing value{data.missing > 1 ? 's' : ''}
          </div>
        )}
      </div>
    );
  }
  return null;
}

export default function OverviewView({ auditData, setView, onExportClean }) {
  if (!auditData) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-4 text-slate-400 dark:text-slate-500 p-8">
        <div className="w-16 h-16 rounded-2xl bg-brand-indigo/10 flex items-center justify-center text-brand-indigo mb-2">
          <Database size={32} />
        </div>
        <div className="text-xl font-bold text-slate-700 dark:text-slate-200">No Dataset Loaded</div>
        <div className="text-sm max-w-sm text-center">
          Click <span className="font-semibold text-brand-cyan">Load Demo</span> in the header or upload a CSV file to inspect data health.
        </div>
      </div>
    );
  }

  const { report, remediation } = auditData;
  const scores = report?.scores || {};
  const overallScore = scores.overall ?? 0;
  const gradeInfo = getGradeInfo(scores.overall);

  // Radial gauge calculations
  const GAUGE_SIZE = 148;
  const STROKE = 10;
  const R = (GAUGE_SIZE - STROKE) / 2;
  const CIRC = 2 * Math.PI * R;
  const overallPct = Math.min(100, Math.max(0, overallScore));
  const gaugeOffset = CIRC - (overallPct / 100) * CIRC;

  // Defect counts
  const missingCount = report?.missing_values_count ?? 0;
  const invalidCount = report?.invalid_values_count ?? 0;
  const duplicateCount = report?.duplicate_rows_count ?? 0;
  const totalFindings = missingCount + invalidCount + duplicateCount;

  // Clean / Quarantine metrics
  const rawTotalRows = report?.total_rows ?? 0;
  const totalRows = rawTotalRows || 1;
  const issuesList = useMemo(() => {
    const raw = report?.issues;
    return Array.isArray(raw) ? raw : Object.values(raw || {});
  }, [report?.issues]);

  const quarantinedCount = useMemo(() => {
    const remQuar = remediation?.quarantined_rows_count ?? remediation?.quarantined_rows;
    if (remQuar != null) {
      return Math.min(rawTotalRows, Math.max(0, remQuar));
    }
    const defectiveRows = new Set(
      issuesList
        .map(iss => iss.row_number ?? iss.row_index)
        .filter(rowNum => rowNum != null)
    );
    const derived = defectiveRows.size > 0 ? defectiveRows.size : totalFindings;
    return Math.min(rawTotalRows, Math.max(0, derived));
  }, [remediation, rawTotalRows, issuesList, totalFindings]);

  const cleanCount = Math.max(0, rawTotalRows - quarantinedCount);
  const cleanPct = rawTotalRows > 0 ? Math.round((cleanCount / rawTotalRows) * 100) : 0;
  const quarPct = rawTotalRows > 0 ? 100 - cleanPct : 0;

  // Chart data: Column completeness
  const colCompleteData = useMemo(() => {
    const issuesList = Array.isArray(report?.issues)
      ? report.issues
      : Object.values(report?.issues || {});
    const missingByCol = {};
    for (const iss of issuesList) {
      if (iss.issue_type === 'missing_value' && iss.column) {
        missingByCol[iss.column] = (missingByCol[iss.column] || 0) + 1;
      }
    }

    const rawCols = report?.columns;
    if (rawCols && typeof rawCols === 'object' && !Array.isArray(rawCols)) {
      const colObjs = Object.values(rawCols);
      if (colObjs.length > 0) {
        return colObjs
          .map(c => ({
            name: c.name,
            pct: Math.round(c.completeness_score ?? Math.max(0, ((totalRows - (c.missing_count ?? 0)) / totalRows) * 100)),
            missing: c.missing_count ?? missingByCol[c.name] ?? 0,
          }))
          .slice(0, 8);
      }
    }

    const colNames = Array.isArray(report?.column_names)
      ? report.column_names
      : Array.isArray(rawCols)
      ? rawCols.map(c => (typeof c === 'string' ? c : c.name))
      : Object.keys(auditData.profiles || {});

    if (!colNames || colNames.length === 0) return [];
    return colNames
      .map(col => {
        const miss = missingByCol[col] || 0;
        const pct = Math.max(0, Math.round(((totalRows - miss) / totalRows) * 100));
        return { name: col, pct, missing: miss };
      })
      .slice(0, 8);
  }, [report, auditData, totalRows]);

  // Top 4 preview issues
  const previewIssues = useMemo(() => {
    const issuesList = Array.isArray(report?.issues)
      ? report.issues
      : Object.values(report?.issues || {});
    return issuesList.slice(0, 4);
  }, [report]);

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: 'easeOut' }}
      className="p-6 md:p-8 space-y-6 overflow-y-auto h-full max-w-[1600px] mx-auto"
    >
      {/* =========================================================================
          ROW 1: BENTO HERO GRID (Overall Spotlight 5 cols + Dimension Stack 7 cols)
          ========================================================================= */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* LEFT: Flagship Overall Data Health Spotlight Card (Span 5 cols) */}
        <div className="lg:col-span-5 glass-card p-6 flex flex-col justify-between relative overflow-hidden group">
          {/* Subtle background glow */}
          <div className="absolute top-0 right-0 w-64 h-64 bg-brand-cyan/10 rounded-full blur-3xl pointer-events-none -mr-16 -mt-16 group-hover:bg-brand-cyan/15 transition-all duration-500" />

          <div>
            {/* Top row: Title + Grade Pill */}
            <div className="flex items-center justify-between mb-4">
              <div>
                <span className="score-label">Executive Health Index</span>
                <h2 className="text-xl font-bold tracking-tight text-slate-800 dark:text-white mt-0.5">
                  Overall Data Quality
                </h2>
              </div>
              <span className={`text-xs px-3 py-1 rounded-full font-bold tracking-wide uppercase border ${gradeInfo.pillBg}`}>
                {gradeInfo.text}
              </span>
            </div>

            {/* Radial Gauge & High-Impact Score Display */}
            <div className="flex items-center gap-6 my-4">
              <div className="relative flex-shrink-0" style={{ width: GAUGE_SIZE, height: GAUGE_SIZE }}>
                <svg width={GAUGE_SIZE} height={GAUGE_SIZE} className="-rotate-90">
                  <defs>
                    <linearGradient id="gaugeGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stopColor="#06B6D4" />
                      <stop offset="50%" stopColor="#4F46E5" />
                      <stop offset="100%" stopColor="#10B981" />
                    </linearGradient>
                    <filter id="gaugeGlow" x="-20%" y="-20%" width="140%" height="140%">
                      <feGaussianBlur stdDeviation="4" result="blur" />
                      <feComposite in="SourceGraphic" in2="blur" operator="over" />
                    </filter>
                  </defs>
                  {/* Background Track */}
                  <circle
                    cx={GAUGE_SIZE / 2}
                    cy={GAUGE_SIZE / 2}
                    r={R}
                    fill="none"
                    stroke="currentColor"
                    className="text-slate-200 dark:text-slate-800"
                    strokeWidth={STROKE}
                  />
                  {/* Glowing Animated Progress Bar */}
                  <circle
                    cx={GAUGE_SIZE / 2}
                    cy={GAUGE_SIZE / 2}
                    r={R}
                    fill="none"
                    stroke="url(#gaugeGradient)"
                    strokeWidth={STROKE}
                    strokeLinecap="round"
                    strokeDasharray={`${CIRC} ${CIRC}`}
                    strokeDashoffset={gaugeOffset}
                    filter="url(#gaugeGlow)"
                    style={{ transition: 'stroke-dashoffset 1s cubic-bezier(0.16, 1, 0.3, 1)' }}
                  />
                </svg>

                {/* Gauge Center Score */}
                <div className="absolute inset-0 flex flex-col items-center justify-center">
                  <span className="font-mono font-extrabold text-3xl tracking-tight text-slate-900 dark:text-white">
                    {overallScore.toFixed(0)}
                  </span>
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                    out of 100
                  </span>
                </div>
              </div>

              {/* Dataset Meta & Health Summary */}
              <div className="space-y-2.5">
                <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-100 dark:bg-white/5 border border-slate-200 dark:border-white/10 text-xs font-mono text-slate-700 dark:text-slate-300">
                  <FileSpreadsheet size={13} className="text-brand-cyan" />
                  <span className="truncate max-w-[140px] font-medium">{report?.file_path || 'dataset.csv'}</span>
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-300">
                  <strong className="text-slate-800 dark:text-white font-mono">{report?.total_rows?.toLocaleString()}</strong> rows analyzed across <strong className="text-slate-800 dark:text-white font-mono">{report?.total_columns}</strong> columns.
                </div>
                <div className="text-[11px] text-slate-500 dark:text-slate-300">
                  Weighted: 35% Completeness • 35% Validity • 30% Uniqueness
                </div>
              </div>
            </div>
          </div>

          {/* Quick Action Buttons */}
          <div className="flex items-center gap-2.5 pt-4 border-t border-slate-100 dark:border-white/5">
            <button
              onClick={() => setView && setView('findings')}
              className="glass-btn flex-1 justify-center py-2 text-xs font-semibold"
            >
              <Search size={13} />
              Inspect Findings ({totalFindings})
            </button>
            <button
              onClick={() => {
                if (onExportClean) onExportClean();
                else if (setView) setView('export');
              }}
              className="glass-btn-emerald flex-1 justify-center py-2 text-xs font-semibold"
            >
              <Download size={13} />
              Export Clean ({cleanCount})
            </button>
          </div>
        </div>

        {/* RIGHT: 3-Card Stack for Dimensions (Span 7 cols) */}
        <div className="lg:col-span-7 grid grid-cols-1 md:grid-cols-3 gap-4">
          {/* Completeness Card (Cyan) */}
          <div className="glass-card p-5 flex flex-col justify-between border-t-2 border-t-brand-cyan group hover:border-slate-300 dark:hover:border-white/20 transition-all">
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="w-9 h-9 rounded-xl bg-cyan-500/10 dark:bg-cyan-500/20 text-brand-cyan flex items-center justify-center shadow-sm">
                  <CheckCircle2 size={18} />
                </div>
                <span className="text-xs font-mono font-bold text-brand-cyan bg-cyan-500/10 px-2 py-0.5 rounded-full">
                  {scores.completeness?.toFixed(0) ?? 100}%
                </span>
              </div>
              <h3 className="font-bold text-sm text-slate-800 dark:text-white">Completeness</h3>
              <p className="text-xs text-slate-500 dark:text-slate-300 mt-0.5">Missing & null detection</p>
            </div>

            <div className="mt-4 pt-3 border-t border-slate-100 dark:border-white/5 space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-500 dark:text-slate-300">Missing cells</span>
                <span className={`font-mono font-bold ${missingCount > 0 ? 'text-brand-rose' : 'text-emerald-500'}`}>
                  {missingCount}
                </span>
              </div>
              {/* Progress bar */}
              <div className="w-full h-1.5 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-cyan-500 to-brand-cyan rounded-full transition-all duration-700"
                  style={{ width: `${scores.completeness ?? 100}%` }}
                />
              </div>
            </div>
          </div>

          {/* Validity Card (Violet) */}
          <div className="glass-card p-5 flex flex-col justify-between border-t-2 border-t-brand-violet group hover:border-slate-300 dark:hover:border-white/20 transition-all">
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="w-9 h-9 rounded-xl bg-violet-500/10 dark:bg-violet-500/20 text-brand-violet flex items-center justify-center shadow-sm">
                  <ShieldCheck size={18} />
                </div>
                <span className="text-xs font-mono font-bold text-brand-violet bg-violet-500/10 px-2 py-0.5 rounded-full">
                  {scores.validity != null ? `${scores.validity.toFixed(0)}%` : 'N/A'}
                </span>
              </div>
              <h3 className="font-bold text-sm text-slate-800 dark:text-white">Validity</h3>
              <p className="text-xs text-slate-500 dark:text-slate-300 mt-0.5">Rule & schema bounds</p>
            </div>

            <div className="mt-4 pt-3 border-t border-slate-100 dark:border-white/5 space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-500 dark:text-slate-300">{scores.validity != null ? 'Invalid values' : 'Active rules'}</span>
                <span className={`font-mono font-bold ${invalidCount > 0 ? 'text-brand-rose' : 'text-slate-600 dark:text-slate-300'}`}>
                  {scores.validity != null ? invalidCount : '0 (unconstrained)'}
                </span>
              </div>
              {/* Progress bar */}
              <div className="w-full h-1.5 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                {scores.validity != null ? (
                  <div
                    className="h-full bg-gradient-to-r from-brand-indigo to-brand-violet rounded-full transition-all duration-700"
                    style={{ width: `${scores.validity}%` }}
                  />
                ) : (
                  <div className="h-full w-full bg-slate-300/40 dark:bg-slate-700/50 dashed" />
                )}
              </div>
            </div>
          </div>

          {/* Uniqueness Card (Emerald) */}
          <div className="glass-card p-5 flex flex-col justify-between border-t-2 border-t-brand-emerald group hover:border-slate-300 dark:hover:border-white/20 transition-all">
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="w-9 h-9 rounded-xl bg-emerald-500/10 dark:bg-emerald-500/20 text-brand-emerald flex items-center justify-center shadow-sm">
                  <Fingerprint size={18} />
                </div>
                <span className="text-xs font-mono font-bold text-brand-emerald bg-emerald-500/10 px-2 py-0.5 rounded-full">
                  {scores.uniqueness?.toFixed(0) ?? 100}%
                </span>
              </div>
              <h3 className="font-bold text-sm text-slate-800 dark:text-white">Uniqueness</h3>
              <p className="text-xs text-slate-500 dark:text-slate-300 mt-0.5">Exact record deduplication</p>
            </div>

            <div className="mt-4 pt-3 border-t border-slate-100 dark:border-white/5 space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-500 dark:text-slate-300">Duplicate rows</span>
                <span className={`font-mono font-bold ${duplicateCount > 0 ? 'text-brand-amber' : 'text-emerald-500'}`}>
                  {duplicateCount}
                </span>
              </div>
              {/* Progress bar */}
              <div className="w-full h-1.5 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-teal-400 to-brand-emerald rounded-full transition-all duration-700"
                  style={{ width: `${scores.uniqueness ?? 100}%` }}
                />
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* =========================================================================
          ROW 2: KPI STRIP + PIPELINE INGESTION HEALTH
          ========================================================================= */}
      <div className="glass-card p-6 relative overflow-hidden">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-brand-emerald animate-pulse" />
              <h3 className="text-sm font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
                Pipeline Ingestion Health & Quarantine Split
              </h3>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-300 mt-0.5">
              Automated deterministic partition separating production-ready records from quarantined defects.
            </p>
          </div>

          {/* Quick Metrics Badge */}
          <div className="flex items-center gap-3 text-xs font-mono">
            <span className="px-3 py-1 rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 font-bold">
              ✓ {cleanPct}% Clean ({cleanCount} rows)
            </span>
            <span className="px-3 py-1 rounded-lg bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20 font-bold">
              ✗ {quarPct}% Quarantined ({quarantinedCount} rows)
            </span>
          </div>
        </div>

        {/* Glowing Segmented Progress Bar */}
        <div className="w-full h-3.5 rounded-full bg-slate-100 dark:bg-slate-800/80 p-0.5 flex overflow-hidden shadow-inner">
          <div
            className="h-full rounded-l-full bg-gradient-to-r from-emerald-500 to-teal-400 shadow-[0_0_12px_rgba(16,185,129,0.35)] transition-all duration-700"
            style={{ width: `${cleanPct}%` }}
          />
          {quarPct > 0 && (
            <div
              className="h-full rounded-r-full bg-gradient-to-r from-rose-500 to-pink-500 shadow-[0_0_12px_rgba(244,63,94,0.35)] transition-all duration-700"
              style={{ width: `${quarPct}%` }}
            />
          )}
        </div>

        {/* Inline KPI Strip */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mt-5 pt-4 border-t border-slate-100 dark:border-white/5">
          <div className="px-3 py-2 rounded-xl bg-slate-50 dark:bg-white/[0.02]">
            <div className="text-[11px] font-semibold text-slate-500 dark:text-slate-300 uppercase">Total Records</div>
            <div className="font-mono font-bold text-base text-slate-800 dark:text-white mt-0.5">
              {rawTotalRows.toLocaleString()}
            </div>
          </div>
          <div className="px-3 py-2 rounded-xl bg-emerald-500/[0.04] border border-emerald-500/10">
            <div className="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400 uppercase">Clean Ready</div>
            <div className="font-mono font-bold text-base text-emerald-600 dark:text-emerald-400 mt-0.5">
              {cleanCount.toLocaleString()}
            </div>
          </div>
          <div className="px-3 py-2 rounded-xl bg-rose-500/[0.04] border border-rose-500/10">
            <div className="text-[11px] font-semibold text-rose-600 dark:text-rose-400 uppercase">Quarantined</div>
            <div className="font-mono font-bold text-base text-rose-600 dark:text-rose-400 mt-0.5">
              {quarantinedCount.toLocaleString()}
            </div>
          </div>
          <div className="px-3 py-2 rounded-xl bg-indigo-500/[0.04] border border-indigo-500/10">
            <div className="text-[11px] font-semibold text-brand-indigo dark:text-indigo-400 uppercase">Total Findings</div>
            <div className="font-mono font-bold text-base text-brand-indigo dark:text-indigo-400 mt-0.5">
              {totalFindings.toLocaleString()}
            </div>
          </div>
        </div>
      </div>

      {/* =========================================================================
          ROW 3: RICH GRADIENT CHARTS + RECENT FINDINGS PREVIEW
          ========================================================================= */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* LEFT: Column Completeness Chart (Span 7 cols) */}
        <div className="lg:col-span-7 glass-card p-6 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="font-bold text-sm text-slate-800 dark:text-white">Column Completeness & Health</h3>
              <p className="text-xs text-slate-500 dark:text-slate-300 mt-0.5">Field fill rates across profiled attributes</p>
            </div>
            <button
              onClick={() => setView && setView('columns')}
              className="text-xs font-semibold text-brand-cyan hover:underline flex items-center gap-1"
            >
              Intelligence View <ArrowRight size={12} />
            </button>
          </div>

          <div className="h-56 w-full">
            {colCompleteData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={colCompleteData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="colBarGradient" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#06B6D4" stopOpacity={0.9} />
                      <stop offset="100%" stopColor="#4F46E5" stopOpacity={0.6} />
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
                    domain={[0, 100]}
                    tick={{ fill: '#888888', fontSize: 11, fontFamily: 'JetBrains Mono' }}
                    axisLine={false}
                    tickLine={false}
                    unit="%"
                  />
                  <Tooltip content={<CustomTooltip />} cursor={{ fill: 'rgba(255,255,255,0.04)' }} />
                  <Bar dataKey="pct" fill="url(#colBarGradient)" radius={[6, 6, 0, 0]} maxBarSize={45} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex items-center justify-center h-full text-xs text-slate-400">
                No column attributes available
              </div>
            )}
          </div>
        </div>

        {/* RIGHT: Top Findings Preview Card (Span 5 cols) */}
        <div className="lg:col-span-5 glass-card p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="font-bold text-sm text-slate-800 dark:text-white">Recent Quality Findings</h3>
                <p className="text-xs text-slate-500 dark:text-slate-300 mt-0.5">Top flagged integrity defects</p>
              </div>
              <button
                onClick={() => setView && setView('findings')}
                className="text-xs font-semibold text-brand-cyan hover:underline flex items-center gap-1"
              >
                View All <ArrowRight size={12} />
              </button>
            </div>

            {/* Findings List */}
            <div className="space-y-2.5">
              {previewIssues.length === 0 ? (
                <div className="py-10 text-center space-y-2">
                  <div className="w-10 h-10 rounded-full bg-emerald-500/10 text-emerald-500 flex items-center justify-center mx-auto">
                    <CheckCircle size={20} />
                  </div>
                  <div className="text-sm font-semibold text-slate-700 dark:text-slate-200">Zero Defects Flagged</div>
                  <p className="text-xs text-slate-400">All evaluated rows passed automated validation rules.</p>
                </div>
              ) : (
                previewIssues.map((iss, idx) => {
                  const isDup = iss.issue_type === 'duplicate_row';
                  const isInv = iss.issue_type === 'invalid_value';
                  const badgeColor = isDup
                    ? 'bg-amber-500/10 text-amber-500 border-amber-500/20'
                    : isInv
                    ? 'bg-violet-500/10 text-violet-400 border-violet-500/20'
                    : 'bg-rose-500/10 text-rose-400 border-rose-500/20';

                  return (
                    <div
                      key={idx}
                      className="p-3 rounded-xl bg-slate-50 dark:bg-white/[0.03] border border-slate-100 dark:border-white/5 hover:border-slate-200 dark:hover:border-white/10 transition-colors flex items-start gap-3 text-xs"
                    >
                      <span className={`text-[10px] px-2 py-0.5 rounded font-mono font-bold uppercase border ${badgeColor} flex-shrink-0 mt-0.5`}>
                        {iss.issue_type?.replace('_', ' ')}
                      </span>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 text-slate-400 font-mono text-[11px] mb-0.5">
                          <span>Row {iss.row_number ?? iss.row_index ?? '—'}</span>
                          {iss.column && <span>• Col: <strong className="text-brand-cyan">{iss.column}</strong></span>}
                        </div>
                        <div className="text-slate-700 dark:text-slate-200 truncate font-medium">
                          {iss.message}
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>

          {previewIssues.length > 0 && (
            <div className="mt-4 pt-3 border-t border-slate-100 dark:border-white/5 flex items-center justify-between text-xs text-slate-400">
              <span>Showing {previewIssues.length} of {totalFindings} findings</span>
              <button
                onClick={() => setView && setView('findings')}
                className="text-brand-cyan hover:underline font-semibold"
              >
                Inspect All in Findings Explorer →
              </button>
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}
