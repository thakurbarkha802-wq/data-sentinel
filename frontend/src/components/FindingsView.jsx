import React, { useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { Search, Filter, AlertTriangle, CheckCircle, Hash } from 'lucide-react';

const TYPE_CONFIG = {
  missing_value: { bg: 'bg-rose-500/10 border-rose-500/20 text-rose-500 dark:text-rose-400', label: 'Missing Value' },
  invalid_value: { bg: 'bg-violet-500/10 border-violet-500/20 text-violet-500 dark:text-violet-400', label: 'Invalid Value' },
  duplicate_row: { bg: 'bg-amber-500/10 border-amber-500/20 text-amber-500 dark:text-amber-400', label: 'Duplicate Row' },
};

function formatObservedValue(val) {
  if (val == null) return null;
  if (typeof val === 'object') {
    if (Array.isArray(val)) return val.map(v => String(v)).join(', ');
    return Object.entries(val)
      .map(([k, v]) => `${k}: ${v}`)
      .join(', ');
  }
  return String(val);
}

export default function FindingsView({ auditData }) {
  const [search, setSearch] = useState('');
  const [typeFilter, setType] = useState('all');
  const [colFilter, setCol] = useState('all');

  const issues = useMemo(() => {
    const raw = auditData?.report?.issues;
    return Array.isArray(raw) ? raw : Object.values(raw || {});
  }, [auditData?.report?.issues]);
  const truncated = auditData?.report?.issues_truncated || false;
  const totalCount = auditData?.report?.total_issues_count ?? issues.length;

  const columns = useMemo(() => {
    const s = new Set(issues.map(i => i.column).filter(Boolean));
    return ['all', ...Array.from(s).sort()];
  }, [issues]);

  const filtered = useMemo(() => {
    return issues.filter(iss => {
      if (typeFilter !== 'all' && iss.issue_type !== typeFilter) return false;
      if (colFilter !== 'all' && iss.column !== colFilter) return false;
      if (search) {
        const q = search.toLowerCase();
        const rowNum = iss.row_number ?? iss.row_index ?? '';
        return (
          (iss.message || '').toLowerCase().includes(q) ||
          (iss.column || '').toLowerCase().includes(q) ||
          String(rowNum).includes(q)
        );
      }
      return true;
    });
  }, [issues, typeFilter, colFilter, search]);

  if (!auditData) {
    return (
      <div className="flex items-center justify-center h-full text-slate-400 text-sm">
        Load a dataset to explore findings.
      </div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="p-6 md:p-8 flex flex-col gap-5 h-full overflow-hidden max-w-[1600px] mx-auto w-full"
    >
      {/* View Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <span className="score-label">Defect Audit Registry</span>
          <h1 className="text-xl md:text-2xl font-bold tracking-tight text-slate-900 dark:text-white mt-0.5">
            Findings Explorer
          </h1>
        </div>
        <div className="text-xs text-slate-500 dark:text-slate-400 font-mono">
          Showing <strong className="text-slate-800 dark:text-white">{filtered.length.toLocaleString()}</strong> of <strong className="text-slate-800 dark:text-white">{totalCount.toLocaleString()}</strong> integrity defects
        </div>
      </div>

      {/* Truncation notice */}
      {truncated && (
        <div className="p-3.5 rounded-xl border border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300 flex items-center gap-2.5 text-xs shadow-sm">
          <AlertTriangle size={15} className="text-amber-500 flex-shrink-0" />
          <span>
            Issue list capped for memory safety — showing first <strong>{issues.length.toLocaleString()}</strong> of <strong>{totalCount.toLocaleString()}</strong> detected. Summary metrics are 100% exact.
          </span>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="flex gap-3 flex-wrap items-center">
        {/* Search */}
        <div className="relative flex-1 min-w-[240px]">
          <Search size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Filter message, column name, row #…"
            className="w-full glass-input pl-9 text-xs sm:text-sm"
          />
        </div>

        {/* Type Filter Buttons */}
        <div className="flex items-center gap-1.5 flex-wrap">
          <span className="text-xs text-slate-400 flex items-center gap-1 mr-1">
            <Filter size={12} /> Type:
          </span>
          {['all', 'missing_value', 'invalid_value', 'duplicate_row'].map(t => {
            const isSel = typeFilter === t;
            return (
              <button
                key={t}
                onClick={() => setType(t)}
                className={`text-xs px-3 py-1.5 rounded-xl font-semibold border transition-all ${isSel
                  ? 'bg-brand-cyan/15 text-brand-cyan border-brand-cyan/40 shadow-sm'
                  : 'bg-white dark:bg-white/5 border-slate-200 dark:border-white/10 text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
                  }`}
              >
                {t === 'all' ? 'All Types' : TYPE_CONFIG[t]?.label ?? t}
              </button>
            );
          })}
        </div>

        {/* Column Dropdown */}
        <select
          value={colFilter}
          onChange={e => setCol(e.target.value)}
          className="glass-input text-xs sm:text-sm py-1.5"
        >
          {columns.map(c => (
            <option key={c} value={c} className="bg-white dark:bg-slate-900 text-slate-800 dark:text-white">
              {c === 'all' ? 'All Columns' : `Col: ${c}`}
            </option>
          ))}
        </select>
      </div>

      {/* Interactive Findings Table */}
      <div className="flex-1 overflow-auto glass-card border border-slate-200/80 dark:border-white/10">
        <table className="w-full text-xs sm:text-sm border-collapse">
          <thead className="sticky top-0 bg-slate-100/90 dark:bg-slate-900/90 backdrop-blur-md z-10">
            <tr>
              {['Row', 'Column', 'Issue Type', 'Diagnostic Message', 'Observed Value'].map(h => (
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
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={5} className="text-center py-16 text-slate-400 dark:text-slate-500">
                  <div className="flex flex-col items-center gap-2">
                    <CheckCircle size={24} className="text-brand-emerald opacity-60" />
                    <span className="font-semibold text-slate-700 dark:text-slate-300">
                      {issues.length === 0 ? 'Dataset is 100% clean — zero defects detected!' : 'No findings match current search filters.'}
                    </span>
                  </div>
                </td>
              </tr>
            ) : (
              filtered.map((iss, idx) => {
                const conf = TYPE_CONFIG[iss.issue_type] || { bg: 'bg-slate-100 text-slate-600 border-slate-200', label: iss.issue_type };
                return (
                  <tr
                    key={idx}
                    className="border-b border-slate-100 dark:border-white/5 hover:bg-slate-50/80 dark:hover:bg-white/[0.03] transition-colors"
                  >
                    <td className="px-4 py-3 font-mono text-slate-400 text-xs">
                      {(iss.row_number ?? iss.row_index) != null ? `#${iss.row_number ?? iss.row_index}` : '—'}
                    </td>
                    <td className="px-4 py-3 font-mono text-brand-cyan font-semibold text-xs">
                      {iss.column || '—'}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className={`text-[10px] px-2.5 py-0.5 rounded-full font-mono font-bold uppercase border ${conf.bg}`}>
                        {conf.label}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-700 dark:text-slate-200 font-medium">
                      {iss.message}
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-400 text-xs max-w-xs truncate">
                      {formatObservedValue(iss.value ?? iss.invalid_value) != null ? (
                        <span
                          className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-white/5 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-white/10"
                          title={formatObservedValue(iss.value ?? iss.invalid_value)}
                        >
                          {formatObservedValue(iss.value ?? iss.invalid_value)}
                        </span>
                      ) : '—'}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </motion.div>
  );
}
