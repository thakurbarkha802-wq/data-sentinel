import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Plus, Trash2, Zap, SlidersHorizontal, ArrowRight, Check, AlertCircle } from 'lucide-react';
import { auditFile } from '../services/api';

const DATA_TYPES = ['int', 'float', 'str'];

function RulePill({ col, rule, onRemove }) {
  return (
    <div className="flex items-center gap-2 bg-indigo-500/10 dark:bg-indigo-500/15 border border-indigo-500/20 px-3.5 py-2 rounded-xl shadow-sm">
      <span className="font-mono text-xs font-bold text-indigo-600 dark:text-indigo-300">{col}</span>
      <span className="text-slate-500 dark:text-slate-400 text-xs font-mono">
        {rule.data_type}
        {rule.min_value != null && ` ≥${rule.min_value}`}
        {rule.max_value != null && ` ≤${rule.max_value}`}
        {rule.min_length != null && ` len≥${rule.min_length}`}
        {rule.max_length != null && ` len≤${rule.max_length}`}
      </span>
      <button
        onClick={() => onRemove(col)}
        className="text-rose-400 hover:text-rose-600 dark:hover:text-rose-300 transition-colors ml-1 p-0.5"
        title="Remove rule"
      >
        <Trash2 size={12} />
      </button>
    </div>
  );
}

export default function RuleStudioView({ auditData, currentFile, onAuditComplete }) {
  const profiles = auditData?.profiles || {};
  const suggestedRules = auditData?.suggested_rules || {};
  const colNames = Object.keys(profiles);

  const [rules, setRules] = useState({});
  const [editing, setEditing] = useState({
    column: colNames[0] || '',
    data_type: 'str',
    min_value: '',
    max_value: '',
    min_length: '',
    max_length: '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [auditSuccess, setAuditSuccess] = useState(false);

  // Populate rules from active_rules on first load
  useEffect(() => {
    if (auditData?.active_rules) {
      setRules({ ...auditData.active_rules });
    }
  }, [auditData?.active_rules]);

  // Update column dropdown when profiles change
  useEffect(() => {
    if (colNames.length && !editing.column) {
      setEditing(e => ({ ...e, column: colNames[0] }));
    }
  }, [colNames.join(',')]);

  function addRule() {
    const col = editing.column.trim();
    if (!col) return;
    const rule = {
      column: col,
      data_type: editing.data_type,
    };
    if (editing.data_type !== 'str') {
      if (editing.min_value !== '') rule.min_value = Number(editing.min_value);
      if (editing.max_value !== '') rule.max_value = Number(editing.max_value);
    } else {
      if (editing.min_length !== '') rule.min_length = parseInt(editing.min_length, 10);
      if (editing.max_length !== '') rule.max_length = parseInt(editing.max_length, 10);
    }
    setRules(r => ({ ...r, [col]: rule }));
  }

  function removeRule(col) {
    setRules(r => { const n = { ...r }; delete n[col]; return n; });
  }

  function applySuggested() {
    setRules(r => ({ ...r, ...suggestedRules }));
  }

  async function reAudit() {
    if (!currentFile && !auditData) return;
    setLoading(true);
    setError(null);
    setAuditSuccess(false);
    try {
      const result = await auditFile(currentFile, Object.values(rules).length > 0 ? rules : null, false);
      onAuditComplete(result);
      setAuditSuccess(true);
      setTimeout(() => setAuditSuccess(false), 3000);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  const isStr = editing.data_type === 'str';

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="p-6 md:p-8 flex flex-col gap-6 h-full overflow-y-auto max-w-[1600px] mx-auto w-full"
    >
      {/* Header */}
      <div>
        <span className="score-label">Constraint Configuration Studio</span>
        <h1 className="text-xl md:text-2xl font-bold tracking-tight text-slate-900 dark:text-white mt-0.5">
          Rule Studio
        </h1>
        <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-300 mt-1">
          Define custom integrity bounds or leverage auto-inferred recommendations to evaluate dataset validity.
        </p>
      </div>

      {/* Rule Builder Panel */}
      <div className="glass-card p-6 space-y-5 border border-slate-200/80 dark:border-white/10">
        <div className="flex items-center justify-between border-b border-slate-100 dark:border-white/5 pb-3">
          <div className="flex items-center gap-2">
            <SlidersHorizontal size={16} className="text-brand-cyan" />
            <h3 className="text-sm font-bold text-slate-800 dark:text-white">Configure Column Constraint</h3>
          </div>
          <span className="text-xs text-slate-400">Strict standard bounds</span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {/* Column select */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Target Column</label>
            <select
              value={editing.column}
              onChange={e => setEditing(ed => ({ ...ed, column: e.target.value }))}
              className="w-full glass-input text-xs sm:text-sm"
            >
              {colNames.map(c => (
                <option key={c} value={c} className="bg-white dark:bg-slate-900 text-slate-800 dark:text-white">
                  {c}
                </option>
              ))}
              <option value="" className="bg-white dark:bg-slate-900 text-slate-800 dark:text-white">
                — Custom Column Name —
              </option>
            </select>
          </div>

          {/* Data type */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Required Type</label>
            <select
              value={editing.data_type}
              onChange={e => setEditing(ed => ({ ...ed, data_type: e.target.value }))}
              className="w-full glass-input text-xs sm:text-sm"
            >
              {DATA_TYPES.map(t => (
                <option key={t} value={t} className="bg-white dark:bg-slate-900 text-slate-800 dark:text-white">
                  {t.toUpperCase()}
                </option>
              ))}
            </select>
          </div>

          {/* Min Constraint */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">
              {isStr ? 'Min Length (chars)' : 'Min Value (numeric)'}
            </label>
            <input
              type="number"
              value={isStr ? editing.min_length : editing.min_value}
              onChange={e => setEditing(ed => isStr
                ? { ...ed, min_length: e.target.value }
                : { ...ed, min_value: e.target.value })}
              placeholder="e.g. 0"
              className="w-full glass-input text-xs sm:text-sm"
            />
          </div>

          {/* Max Constraint */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">
              {isStr ? 'Max Length (chars)' : 'Max Value (numeric)'}
            </label>
            <input
              type="number"
              value={isStr ? editing.max_length : editing.max_value}
              onChange={e => setEditing(ed => isStr
                ? { ...ed, max_length: e.target.value }
                : { ...ed, max_value: e.target.value })}
              placeholder="e.g. 120"
              className="w-full glass-input text-xs sm:text-sm"
            />
          </div>
        </div>

        {/* Buttons */}
        <div className="flex items-center gap-3 flex-wrap pt-2">
          <button onClick={addRule} className="glass-btn-primary">
            <Plus size={14} /> Add Constraint
          </button>
          <button
            onClick={applySuggested}
            disabled={!Object.keys(suggestedRules).length}
            className="glass-btn disabled:opacity-40"
          >
            <Zap size={14} className="text-amber-500" />
            Apply Auto-Recommendations ({Object.keys(suggestedRules).length})
          </button>
          <button
            onClick={reAudit}
            disabled={loading || !currentFile}
            className="glass-btn ml-auto disabled:opacity-40"
          >
            {loading ? 'Re-auditing…' : 'Re-Run Audit with Active Rules'}
          </button>
        </div>

        {auditSuccess && (
          <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-xs flex items-center gap-2">
            <Check size={14} /> Dataset successfully re-audited with active constraints!
          </div>
        )}

        {error && (
          <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs flex items-center gap-2">
            <AlertCircle size={14} /> {error}
          </div>
        )}

        {!currentFile && (
          <div className="text-xs text-slate-400 italic">
            Note: You are currently viewing demo data. Upload your own CSV file to dynamically re-audit with custom constraints.
          </div>
        )}
      </div>

      {/* Active Rules Registry */}
      <div className="glass-card p-6 space-y-3.5 border border-slate-200/80 dark:border-white/10">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-800 dark:text-white flex items-center gap-2">
            <span>Active Constraint Rules</span>
            <span className="text-xs px-2 py-0.5 rounded-full bg-brand-cyan/10 text-brand-cyan font-mono font-bold">
              {Object.keys(rules).length} active
            </span>
          </h3>
          {Object.keys(rules).length > 0 && (
            <button
              onClick={() => setRules({})}
              className="text-xs text-rose-500 hover:underline font-semibold"
            >
              Clear All Rules
            </button>
          )}
        </div>

        {Object.keys(rules).length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-400">
            No active constraint rules. Validity dimension is currently unconstrained.
          </div>
        ) : (
          <div className="flex flex-wrap gap-2.5 pt-1">
            {Object.entries(rules).map(([col, rule]) => (
              <RulePill key={col} col={col} rule={rule} onRemove={removeRule} />
            ))}
          </div>
        )}
      </div>

      {/* Suggested Recommendations Panel */}
      {Object.keys(suggestedRules).length > 0 && (
        <div className="glass-card p-6 space-y-3.5 border border-slate-200/80 dark:border-white/10">
          <div className="flex items-center gap-2">
            <Zap size={15} className="text-amber-500" />
            <h3 className="text-sm font-bold text-slate-800 dark:text-white">Auto-Inferred Recommendations</h3>
          </div>
          <div className="space-y-2">
            {Object.entries(suggestedRules).map(([col, r]) => (
              <div
                key={col}
                className="flex items-center justify-between p-3 rounded-xl bg-slate-50 dark:bg-white/[0.02] border border-slate-100 dark:border-white/5 text-xs"
              >
                <div className="flex items-center gap-3">
                  <span className="font-mono font-bold text-brand-cyan">{col}</span>
                  <span className="font-mono text-slate-500 dark:text-slate-400">
                    type: {r.data_type}
                    {r.min_value != null && ` • min: ${r.min_value}`}
                    {r.max_value != null && ` • max: ${r.max_value}`}
                    {r.min_length != null && ` • min_len: ${r.min_length}`}
                    {r.max_length != null && ` • max_len: ${r.max_length}`}
                  </span>
                </div>
                <button
                  onClick={() => setRules(rv => ({ ...rv, [col]: r }))}
                  className="text-xs font-semibold text-brand-indigo hover:text-brand-cyan transition-colors"
                >
                  + Add to Active
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </motion.div>
  );
}
