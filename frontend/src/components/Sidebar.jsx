import React, { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  AlertCircle,
  Columns3,
  SlidersHorizontal,
  Download,
  History,
  BrainCircuit,
  Shield,
  Activity,
  X,
} from 'lucide-react';
import { getHealth } from '../services/api';

const NAV_ITEMS = [
  { id: 'overview',   label: 'Overview',           icon: LayoutDashboard, badge: null },
  { id: 'findings',   label: 'Findings Explorer',  icon: AlertCircle,     badge: null },
  { id: 'columns',    label: 'Column Intelligence', icon: Columns3,       badge: 'AI' },
  { id: 'anomalies',  label: 'ML Anomalies',       icon: BrainCircuit,    badge: 'ML' },
  { id: 'rules',      label: 'Rule Studio',         icon: SlidersHorizontal, badge: null },
  { id: 'export',     label: 'Quarantine & Export', icon: Download,        badge: null },
  { id: 'history',    label: 'Audit History',       icon: History,         badge: null },
];

export default function Sidebar({ view, setView, mobileOpen = false, onCloseMobile }) {
  const [health, setHealth] = useState(null);

  useEffect(() => {
    let isMounted = true;
    getHealth()
      .then(h => { if (isMounted) setHealth(h); })
      .catch(() => { if (isMounted) setHealth({ status: 'error' }); });
    return () => { isMounted = false; };
  }, []);

  const isOnline = health?.status === 'ok';

  function handleSelectView(id) {
    setView(id);
    if (onCloseMobile) onCloseMobile();
  }

  const sidebarBody = (isMobileDrawer = false) => (
    <>
      {/* Brand Header with Glowing Icon */}
      <div className="px-5 py-5 border-b border-slate-200/70 dark:border-white/5 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="relative">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-brand-indigo via-indigo-500 to-brand-cyan flex items-center justify-center shadow-[0_0_18px_rgba(79,70,229,0.45)]">
              <Shield size={18} className="text-white drop-shadow" />
            </div>
            <div className="absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full bg-brand-cyan border-2 border-white dark:border-slate-900" />
          </div>
          <div>
            <div className="font-extrabold text-sm tracking-tight text-slate-900 dark:text-white flex items-center gap-1.5">
              <span>DataSentinel</span>
              <span className="text-[10px] px-1.5 py-0.2 rounded bg-brand-indigo/10 text-brand-indigo dark:text-indigo-300 font-mono font-semibold">
                v1.0
              </span>
            </div>
            <div className="text-[11px] text-slate-400 dark:text-slate-500 font-medium">
              Enterprise Data Gate
            </div>
          </div>
        </div>

        {isMobileDrawer && (
          <button
            onClick={onCloseMobile}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-white/10 transition-colors"
            aria-label="Close navigation menu"
          >
            <X size={18} />
          </button>
        )}
      </div>

      {/* Navigation list */}
      <nav className="flex-1 px-3 py-4 space-y-1.5 overflow-y-auto">
        <div className="px-3 pb-2 text-[10px] font-bold uppercase tracking-wider text-slate-400 dark:text-slate-500">
          Navigation
        </div>
        {NAV_ITEMS.map(({ id, label, icon: Icon, badge }) => {
          const isActive = view === id;
          return (
            <button
              key={id}
              onClick={() => handleSelectView(id)}
              className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-xs sm:text-sm font-semibold transition-all duration-200 group relative ${
                isActive
                  ? 'bg-brand-cyan/10 text-brand-cyan dark:text-brand-cyan shadow-[0_0_20px_rgba(6,182,212,0.15)] border-l-2 border-l-brand-cyan'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100/80 dark:hover:bg-white/5'
              }`}
            >
              <div className="flex items-center gap-3">
                <Icon
                  size={17}
                  className={`transition-transform duration-200 group-hover:scale-110 ${
                    isActive ? 'text-brand-cyan' : 'text-slate-400 dark:text-slate-500 group-hover:text-slate-700 dark:group-hover:text-slate-300'
                  }`}
                />
                <span className="tracking-tight">{label}</span>
              </div>

              {badge && (
                <span className="text-[10px] px-1.5 py-0.5 rounded-full font-mono font-bold bg-brand-violet/10 text-brand-violet border border-brand-violet/20">
                  {badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* Live Pulsing API Status Footer */}
      <div className="p-4 border-t border-slate-200/70 dark:border-white/5">
        <div className="p-3 rounded-xl bg-slate-50 dark:bg-white/[0.03] border border-slate-200/60 dark:border-white/5 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            {health === null ? (
              <span className="w-2.5 h-2.5 rounded-full bg-slate-300 dark:bg-slate-600 animate-pulse" />
            ) : isOnline ? (
              <span className="relative flex h-2.5 w-2.5">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-brand-emerald" />
              </span>
            ) : (
              <span className="w-2.5 h-2.5 rounded-full bg-brand-rose" />
            )}
            <div>
              <div className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                {health === null ? 'Checking API…' : isOnline ? 'FastAPI Online' : 'Backend Offline'}
              </div>
              <div className="text-[10px] text-slate-400 font-mono">
                {isOnline ? `DataSentinel Engine v${health.version || '1.0'}` : 'Check port 8000'}
              </div>
            </div>
          </div>

          <Activity size={14} className={isOnline ? 'text-brand-emerald' : 'text-slate-400'} />
        </div>
      </div>
    </>
  );

  return (
    <>
      {/* Desktop Sidebar (hidden below md) */}
      <aside className="hidden md:flex w-64 flex-shrink-0 h-screen flex-col border-r border-slate-200/80 dark:border-white/10 bg-white/90 dark:bg-slate-900/60 backdrop-blur-2xl transition-colors z-20">
        {sidebarBody(false)}
      </aside>

      {/* Mobile Slide-Over Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative w-64 max-w-[80vw] h-full flex flex-col border-r border-slate-200/80 dark:border-white/10 bg-white/95 dark:bg-slate-900/95 backdrop-blur-2xl shadow-2xl z-10">
            {sidebarBody(true)}
          </aside>
        </div>
      )}
    </>
  );
}
