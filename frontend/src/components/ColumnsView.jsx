import React from 'react';
import { motion } from 'framer-motion';
import { TrendingUp, Sparkles, Database, CheckCircle2 } from 'lucide-react';

const TYPE_BADGE = {
  int:   { bg: 'bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border-cyan-500/20',   label: 'INTEGER' },
  float: { bg: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/20', label: 'FLOAT' },
  str:   { bg: 'bg-violet-500/10 text-violet-600 dark:text-violet-400 border-violet-500/20', label: 'STRING' },
  empty: { bg: 'bg-slate-500/10 text-slate-500 border-slate-500/20', label: 'EMPTY' },
};

const PATTERN_BADGE = {
  email:        { bg: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20', label: 'Email' },
  iso_date:     { bg: 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20', label: 'ISO Date' },
  boolean_flag: { bg: 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/20', label: 'Boolean Flag' },
  categorical:  { bg: 'bg-violet-500/10 text-violet-600 dark:text-violet-400 border-violet-500/20', label: 'Categorical' },
};

function ConfidenceMeter({ value }) {
  const pct = Math.min(100, Math.max(0, value ?? 0));
  const colorClass = pct >= 80 ? 'bg-emerald-500' : pct >= 60 ? 'bg-amber-500' : 'bg-rose-500';
  const textClass = pct >= 80 ? 'text-emerald-500' : pct >= 60 ? 'text-amber-500' : 'text-rose-500';

  return (
    <div className="flex items-center gap-2.5">
      <div className="flex-1 h-1.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden w-20">
        <div
          className={`h-full rounded-full transition-all duration-700 ${colorClass}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className={`font-mono text-xs font-bold ${textClass}`}>{pct.toFixed(0)}%</span>
    </div>
  );
}

export default function ColumnsView({ auditData }) {
  if (!auditData) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400 text-sm">
        Load a dataset to inspect column intelligence.
      </div>
    );
  }

  const rawProfiles = auditData.profiles || {};
  const profiles = Array.isArray(rawProfiles)
    ? Object.fromEntries(rawProfiles.map(p => [p.column, p]))
    : rawProfiles;
  const activeRules = auditData.active_rules || {};
  const report = auditData.report || {};
  const totalRows = report.total_rows || 1;
  const issuesList = Array.isArray(report.issues)
    ? report.issues
    : Object.values(report.issues || {});

  // Count missing by column from issues
  const missingByCol = {};
  const invalidByCol = {};
  for (const iss of issuesList) {
    if (iss.issue_type === 'missing_value') missingByCol[iss.column] = (missingByCol[iss.column] || 0) + 1;
    if (iss.issue_type === 'invalid_value') invalidByCol[iss.column] = (invalidByCol[iss.column] || 0) + 1;
  }

  const cols = Object.keys(profiles);

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="p-6 md:p-8 flex flex-col gap-5 h-full overflow-hidden max-w-[1600px] mx-auto w-full"
    >
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <span className="score-label">Automated Schema & Semantic Profiler</span>
          <h1 className="text-xl md:text-2xl font-bold tracking-tight text-slate-900 dark:text-white mt-0.5">
            Column Intelligence
          </h1>
        </div>
        <div className="flex items-center gap-2 text-xs font-mono text-slate-500 dark:text-slate-400">
          <Sparkles size={13} className="text-brand-violet" />
          <span>{cols.length} attributes profiled with ReDoS-safe heuristics</span>
        </div>
      </div>

      {/* Main Table */}
      <div className="flex-1 overflow-auto glass-card border border-slate-200/80 dark:border-white/10">
        <table className="w-full text-xs sm:text-sm border-collapse">
          <thead className="sticky top-0 bg-slate-100/90 dark:bg-slate-900/90 backdrop-blur-md z-10">
            <tr>
              {['Column Name', 'Inferred Type', 'Semantic Pattern', 'Inference Confidence', 'Distinct Values', 'Completeness', 'Defects', 'Active Validation Rule'].map(h => (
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
            {cols.length === 0 ? (
              <tr>
                <td colSpan={8} className="text-center py-16 text-slate-400">
                  No column profiles available for this dataset.
                </td>
              </tr>
            ) : (
              cols.map(col => {
                const p = profiles[col];
                const typeBadge = TYPE_BADGE[p.inferred_type] || TYPE_BADGE.empty;
                const patBadge = p.semantic_pattern ? PATTERN_BADGE[p.semantic_pattern] : null;
                const missing = missingByCol[col] || 0;
                const completePct = Math.round(((totalRows - missing) / totalRows) * 100);
                const rule = activeRules[col];

                return (
                  <tr
                    key={col}
                    className="border-b border-slate-100 dark:border-white/5 hover:bg-slate-50/80 dark:hover:bg-white/[0.03] transition-colors"
                  >
                    {/* Column */}
                    <td className="px-4 py-3 font-mono text-brand-cyan font-bold text-xs">
                      {col}
                    </td>

                    {/* Inferred Type */}
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className={`text-[10px] px-2.5 py-0.5 rounded-full font-mono font-bold uppercase border ${typeBadge.bg}`}>
                        {typeBadge.label}
                      </span>
                    </td>

                    {/* Semantic Pattern */}
                    <td className="px-4 py-3 whitespace-nowrap">
                      {patBadge ? (
                        <span className={`text-[10px] px-2.5 py-0.5 rounded-full font-mono font-bold border ${patBadge.bg}`}>
                          {patBadge.label}
                        </span>
                      ) : (
                        <span className="text-slate-400 dark:text-slate-600 text-xs">—</span>
                      )}
                    </td>

                    {/* Confidence Meter */}
                    <td className="px-4 py-3 whitespace-nowrap">
                      <ConfidenceMeter value={p.confidence} />
                    </td>

                    {/* Distinct */}
                    <td className="px-4 py-3 font-mono text-slate-600 dark:text-slate-300 text-xs">
                      {p.distinct_count?.toLocaleString() ?? '—'}
                    </td>

                    {/* Complete % */}
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className={`font-mono text-xs font-bold ${
                        completePct === 100 ? 'text-emerald-500' : completePct >= 80 ? 'text-amber-500' : 'text-rose-500'
                      }`}>
                        {completePct}%
                      </span>
                    </td>

                    {/* Invalid / Missing Defects */}
                    <td className="px-4 py-3 font-mono text-xs whitespace-nowrap">
                      {(invalidByCol[col] || 0) > 0 ? (
                        <span className="px-2 py-0.5 rounded bg-rose-500/10 text-rose-500 font-bold border border-rose-500/20">
                          {invalidByCol[col]} invalid
                        </span>
                      ) : (
                        <span className="text-emerald-500 font-medium">0</span>
                      )}
                    </td>

                    {/* Active rule */}
                    <td className="px-4 py-3 text-xs">
                      {rule ? (
                        <span className="font-mono bg-indigo-500/10 text-indigo-600 dark:text-indigo-300 px-2.5 py-1 rounded-lg border border-indigo-500/20 text-[11px] inline-flex items-center gap-1">
                          <strong>{rule.data_type}</strong>
                          {rule.min_value != null && <span>≥{rule.min_value}</span>}
                          {rule.max_value != null && <span>≤{rule.max_value}</span>}
                          {rule.min_length != null && <span>len≥{rule.min_length}</span>}
                          {rule.max_length != null && <span>len≤{rule.max_length}</span>}
                        </span>
                      ) : (
                        <span className="text-slate-400 dark:text-slate-600 italic">None</span>
                      )}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Footer Insight */}
      <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
        <TrendingUp size={13} className="text-brand-cyan" />
        <span>
          Numeric bounds, string lengths, and semantic formats are automatically inferred from sampled non-blank records.
        </span>
      </div>
    </motion.div>
  );
}
