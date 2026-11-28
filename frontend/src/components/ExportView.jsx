import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Download, FileDown, AlertTriangle, FileJson, Terminal, Copy, Check, ShieldCheck } from 'lucide-react';
import { remediateFile } from '../services/api';

function DownloadCard({ icon: Icon, title, description, badge, color, onClick, disabled }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`glass-card p-6 flex flex-col justify-between text-left transition-all duration-300 relative group overflow-hidden border border-slate-200/80 dark:border-white/10 ${
        disabled
          ? 'opacity-40 cursor-not-allowed'
          : 'hover:-translate-y-1 hover:shadow-xl dark:hover:shadow-[0_12px_36px_rgba(0,0,0,0.5)] cursor-pointer'
      }`}
    >
      <div className="flex items-start justify-between w-full mb-4">
        <div
          className="w-12 h-12 rounded-2xl flex items-center justify-center transition-transform duration-300 group-hover:scale-110 shadow-sm"
          style={{ background: `${color}15`, color: color }}
        >
          <Icon size={22} />
        </div>
        {badge && (
          <span
            className="text-[10px] font-mono font-bold uppercase tracking-wider px-2.5 py-1 rounded-full border"
            style={{ background: `${color}10`, color: color, borderColor: `${color}30` }}
          >
            {badge}
          </span>
        )}
      </div>

      <div>
        <h3 className="font-bold text-base text-slate-800 dark:text-white mb-1 group-hover:text-brand-cyan transition-colors">
          {title}
        </h3>
        <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
          {description}
        </p>
      </div>

      <div className="mt-5 pt-3 border-t border-slate-100 dark:border-white/5 flex items-center justify-between text-xs font-semibold" style={{ color: color }}>
        <span>Download Artifact</span>
        <Download size={14} className="group-hover:translate-y-0.5 transition-transform" />
      </div>
    </button>
  );
}

function triggerBrowserDownload(content, filename, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function ExportView({ auditData, currentFile, currentFileName }) {
  const [remediation, setRemediation] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [copied, setCopied] = useState(false);

  const report = auditData?.report;
  const hasData = !!auditData;
  const baseName = (currentFileName || report?.file_path || 'dataset').replace(/\.csv$/i, '');

  const remData = auditData?.remediation || remediation;

  async function ensureRemediation() {
    if (remData) return remData;
    if (!currentFile) {
      setError(
        'Original CSV file is not attached (for example, when opening a saved report from Audit History). Please re-upload the CSV to generate Clean/Quarantine CSV exports.'
      );
      return null;
    }
    setLoading(true);
    setError(null);
    try {
      const activeRules =
        auditData?.active_rules && Object.keys(auditData.active_rules).length > 0
          ? auditData.active_rules
          : null;
      const result = await remediateFile(currentFile, activeRules, false, true);
      setRemediation(result);
      return result;
    } catch (e) {
      setError(e.message || 'Failed to generate remediation split.');
      return null;
    } finally {
      setLoading(false);
    }
  }

  async function handleClean() {
    const data = await ensureRemediation();
    if (data?.clean_csv != null) {
      triggerBrowserDownload(data.clean_csv, `${baseName}_clean.csv`, 'text/csv;charset=utf-8;');
    }
  }

  async function handleQuarantine() {
    const data = await ensureRemediation();
    if (data?.quarantine_csv != null) {
      triggerBrowserDownload(data.quarantine_csv, `${baseName}_quarantine.csv`, 'text/csv;charset=utf-8;');
    }
  }

  function handleJson() {
    if (!auditData) return;
    triggerBrowserDownload(
      JSON.stringify(auditData, null, 2),
      `${baseName}_audit.json`,
      'application/json;charset=utf-8;'
    );
  }

  const cliCmd = `python main.py "${baseName}.csv" --min-score 85.0`;

  function copyCmd() {
    navigator.clipboard.writeText(cliCmd);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="p-6 md:p-8 flex flex-col gap-6 h-full overflow-y-auto max-w-[1600px] mx-auto w-full"
    >
      {/* Header */}
      <div>
        <span className="score-label">Automated Remediation & Downstream Export</span>
        <h1 className="text-xl md:text-2xl font-bold tracking-tight text-slate-900 dark:text-white mt-0.5">
          Quarantine & Export
        </h1>
        <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
          Export verified clean production data, inspect quarantined defect records, or automate CI/CD gates via CLI.
        </p>
      </div>

      {/* Summary KPI Cards */}
      {remData && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="glass-card p-5 border-l-4 border-l-brand-cyan">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Total Rows</span>
            <div className="font-mono font-extrabold text-2xl text-slate-900 dark:text-white mt-1">
              {remData.total_rows?.toLocaleString()}
            </div>
            <div className="text-xs text-slate-400 mt-0.5">Evaluated in pipeline</div>
          </div>
          <div className="glass-card p-5 border-l-4 border-l-emerald-500">
            <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">Clean Ready</span>
            <div className="font-mono font-extrabold text-2xl text-emerald-600 dark:text-emerald-400 mt-1">
              {remData.clean_rows_count?.toLocaleString()}
            </div>
            <div className="text-xs text-slate-400 mt-0.5">Passed all quality checks</div>
          </div>
          <div className="glass-card p-5 border-l-4 border-l-rose-500">
            <span className="text-[11px] font-bold uppercase tracking-wider text-rose-600 dark:text-rose-400">Quarantined</span>
            <div className="font-mono font-extrabold text-2xl text-rose-600 dark:text-rose-400 mt-1">
              {remData.quarantined_rows_count?.toLocaleString()}
            </div>
            <div className="text-xs text-slate-400 mt-0.5">Contains integrity defects</div>
          </div>
        </div>
      )}

      {error && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs flex items-center gap-2">
          <AlertTriangle size={15} /> {error}
        </div>
      )}

      {/* 3 Elevated Download Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <DownloadCard
          icon={FileDown}
          title="Clean Dataset (CSV)"
          badge="Verified"
          description={remData
            ? `${remData.clean_rows_count} records safe for production ingest with sanitized formulas.`
            : 'Click to partition and export production-ready records.'}
          color="#10B981"
          onClick={handleClean}
          disabled={!hasData || loading}
        />
        <DownloadCard
          icon={AlertTriangle}
          title="Quarantine Dataset (CSV)"
          badge="Audit Trail"
          description={remData
            ? `${remData.quarantined_rows_count} defect records annotated with exact failure reasons.`
            : 'Click to export defective rows for engineering review.'}
          color="#F43F5E"
          onClick={handleQuarantine}
          disabled={!hasData || loading}
        />
        <DownloadCard
          icon={FileJson}
          title="Audit Report (JSON)"
          badge="Metadata"
          description="Complete machine-readable JSON containing metrics, column profiles, and active rules."
          color="#6366F1"
          onClick={handleJson}
          disabled={!hasData}
        />
      </div>

      {loading && (
        <div className="p-4 rounded-xl bg-cyan-500/10 border border-cyan-500/20 text-cyan-600 dark:text-cyan-400 text-xs flex items-center gap-3">
          <div className="w-4 h-4 rounded-full border-2 border-brand-cyan/40 border-t-brand-cyan animate-spin" />
          <span>Generating deterministic remediation split…</span>
        </div>
      )}

      {/* CLI Quality Gate Command Box */}
      <div className="glass-card p-6 space-y-4 border border-slate-200/80 dark:border-white/10">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-xl bg-brand-indigo/10 text-brand-indigo flex items-center justify-center">
            <Terminal size={16} />
          </div>
          <div>
            <h3 className="font-bold text-sm text-slate-800 dark:text-white">CI/CD Pipeline Quality Gate</h3>
            <p className="text-xs text-slate-400">Automate dataset gating in GitHub Actions, GitLab CI, or Airflow</p>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-slate-900 text-slate-200 font-mono text-xs sm:text-sm flex items-center justify-between gap-4 border border-slate-800 shadow-inner">
          <span className="text-brand-cyan truncate select-all">{cliCmd}</span>
          <button
            onClick={copyCmd}
            className="p-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-slate-300 transition-colors flex items-center gap-1.5 flex-shrink-0"
            title="Copy command"
          >
            {copied ? (
              <>
                <Check size={13} className="text-emerald-400" />
                <span className="text-[11px] text-emerald-400 font-sans font-bold">Copied!</span>
              </>
            ) : (
              <>
                <Copy size={13} />
                <span className="text-[11px] font-sans">Copy</span>
              </>
            )}
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs text-slate-500 dark:text-slate-400 pt-1">
          <div className="flex items-center gap-2">
            <span className="font-mono font-bold text-emerald-500 bg-emerald-500/10 px-1.5 py-0.5 rounded">Exit 0</span>
            <span>Passed threshold (≥ 85%)</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="font-mono font-bold text-rose-500 bg-rose-500/10 px-1.5 py-0.5 rounded">Exit 2</span>
            <span>Failed threshold (&lt; 85%)</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="font-mono font-bold text-amber-500 bg-amber-500/10 px-1.5 py-0.5 rounded">Exit 1</span>
            <span>File or execution error</span>
          </div>
        </div>
      </div>
    </motion.div>
  );
}
