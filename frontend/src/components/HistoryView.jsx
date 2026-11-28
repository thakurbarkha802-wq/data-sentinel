import React, { useEffect, useState, useCallback } from 'react';
import { motion } from 'framer-motion';
import {
  History,
  FileSpreadsheet,
  Trash2,
  ExternalLink,
  Lock,
  RefreshCw,
  AlertCircle,
  Clock,
  CheckCircle2,
} from 'lucide-react';
import {
  getAuditHistory,
  getAuditHistoryDetail,
  deleteAuditHistory,
} from '../services/api';

function scoreBadgeClass(score) {
  if (score >= 85) return 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20';
  if (score >= 65) return 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20';
  return 'bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20';
}

function formatTimestamp(isoString) {
  if (!isoString) return '—';
  try {
    const dt = new Date(isoString);
    return dt.toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch (_) {
    return isoString;
  }
}

export default function HistoryView({ user, onOpenAuth, onLoadSavedAudit }) {
  const [items, setItems]         = useState([]);
  const [loading, setLoading]     = useState(false);
  const [openingId, setOpeningId] = useState(null);
  const [deletingId, setDelId]    = useState(null);
  const [error, setError]         = useState(null);

  const fetchHistory = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    setError(null);
    try {
      const list = await getAuditHistory();
      setItems(Array.isArray(list) ? list : []);
    } catch (e) {
      setError(e.message || 'Failed to load audit history.');
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    if (user) {
      fetchHistory();
    } else {
      setItems([]);
    }
  }, [user, fetchHistory]);

  async function handleOpen(auditId) {
    setOpeningId(auditId);
    setError(null);
    try {
      const detail = await getAuditHistoryDetail(auditId);
      onLoadSavedAudit(detail);
    } catch (e) {
      setError(e.message || 'Failed to load saved report.');
    } finally {
      setOpeningId(null);
    }
  }

  async function handleDelete(auditId) {
    setDelId(auditId);
    setError(null);
    try {
      await deleteAuditHistory(auditId);
      setItems(prev => prev.filter(item => item.id !== auditId));
    } catch (e) {
      setError(e.message || 'Failed to delete audit record.');
    } finally {
      setDelId(null);
    }
  }

  if (!user) {
    return (
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className="flex items-center justify-center h-full p-6"
      >
        <div className="glass-card max-w-md w-full p-8 text-center space-y-5 border border-slate-200/80 dark:border-white/10">
          <div className="w-14 h-14 rounded-2xl bg-brand-indigo/10 text-brand-indigo flex items-center justify-center mx-auto shadow-sm">
            <Lock size={26} />
          </div>
          <div className="space-y-1.5">
            <h2 className="text-xl font-bold text-slate-900 dark:text-white">
              Sign In for Audit History
            </h2>
            <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-300 leading-relaxed">
              Create a free account or sign in to automatically persist every uploaded CSV audit and revisit past quality reports anytime.
            </p>
          </div>
          <button
            onClick={onOpenAuth}
            className="glass-btn-primary w-full justify-center py-2.5"
          >
            Sign In / Create Account
          </button>
        </div>
      </motion.div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="p-6 md:p-8 flex flex-col gap-5 h-full overflow-hidden max-w-[1600px] mx-auto w-full"
    >
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <span className="score-label">Persisted SQLite Audit Archive</span>
          <h1 className="text-xl md:text-2xl font-bold tracking-tight text-slate-900 dark:text-white mt-0.5">
            Audit History
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            Saved quality evaluations for <strong className="text-slate-700 dark:text-slate-200">{user.full_name}</strong> ({user.email})
          </p>
        </div>

        <button
          onClick={fetchHistory}
          disabled={loading}
          className="glass-btn self-start sm:self-auto"
        >
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          <span>{loading ? 'Refreshing…' : 'Refresh'}</span>
        </button>
      </div>

      {error && (
        <div className="p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs flex items-center gap-2">
          <AlertCircle size={14} />
          <span>{error}</span>
        </div>
      )}

      {/* History List */}
      <div className="flex-1 overflow-auto glass-card border border-slate-200/80 dark:border-white/10">
        {loading && items.length === 0 ? (
          <div className="flex items-center justify-center h-64 text-xs text-slate-400">
            Loading saved audits…
          </div>
        ) : items.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-64 gap-3 text-slate-400 p-6 text-center">
            <History size={28} className="opacity-50" />
            <div className="text-sm font-semibold text-slate-700 dark:text-slate-300">
              No saved audits yet
            </div>
            <p className="text-xs max-w-sm">
              Upload any CSV file while signed in and DataSentinel will automatically archive its report here.
            </p>
          </div>
        ) : (
          <table className="w-full text-xs sm:text-sm border-collapse">
            <thead className="sticky top-0 bg-slate-100/90 dark:bg-slate-900/90 backdrop-blur-md z-10">
              <tr>
                {['Dataset', 'Audited At', 'Dimensions', 'Overall Score', 'Issues', 'Actions'].map(h => (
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
              {items.map(item => (
                <tr
                  key={item.id}
                  className="border-b border-slate-100 dark:border-white/5 hover:bg-slate-50/80 dark:hover:bg-white/[0.03] transition-colors"
                >
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-2.5">
                      <FileSpreadsheet size={15} className="text-brand-cyan flex-shrink-0" />
                      <span className="font-mono font-semibold text-slate-800 dark:text-white">
                        {item.filename}
                      </span>
                    </div>
                  </td>

                  <td className="px-4 py-3.5 text-slate-500 dark:text-slate-400 whitespace-nowrap text-xs">
                    <div className="flex items-center gap-1.5">
                      <Clock size={12} className="opacity-60" />
                      <span>{formatTimestamp(item.created_at)}</span>
                    </div>
                  </td>

                  <td className="px-4 py-3.5 font-mono text-xs text-slate-600 dark:text-slate-300 whitespace-nowrap">
                    {item.total_rows?.toLocaleString()} × {item.total_columns}
                  </td>

                  <td className="px-4 py-3.5 whitespace-nowrap">
                    <span className={`text-xs px-2.5 py-1 rounded-full font-mono font-bold border inline-flex items-center gap-1.5 ${scoreBadgeClass(item.overall_score)}`}>
                      <CheckCircle2 size={11} />
                      {Number(item.overall_score ?? 0).toFixed(1)}%
                    </span>
                  </td>

                  <td className="px-4 py-3.5 font-mono text-xs">
                    <span className={item.total_issues > 0 ? 'text-rose-500 font-bold' : 'text-emerald-500 font-semibold'}>
                      {item.total_issues?.toLocaleString()}
                    </span>
                  </td>

                  <td className="px-4 py-3.5 whitespace-nowrap">
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => handleOpen(item.id)}
                        disabled={openingId === item.id}
                        className="glass-btn-primary py-1.5 px-3 text-xs"
                      >
                        <ExternalLink size={12} />
                        <span>{openingId === item.id ? 'Opening…' : 'Open Report'}</span>
                      </button>
                      <button
                        onClick={() => handleDelete(item.id)}
                        disabled={deletingId === item.id}
                        className="glass-btn py-1.5 px-2.5 text-xs text-rose-500 hover:bg-rose-500/10 hover:border-rose-500/30"
                        title="Delete audit"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </motion.div>
  );
}
