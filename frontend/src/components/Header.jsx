import React, { useRef } from 'react';
import { Upload, Zap, Database, Moon, Sun, FileSpreadsheet, LogIn, LogOut, Menu } from 'lucide-react';

const MAX_UPLOAD_BYTES = 15 * 1024 * 1024; // 15 MB client-side guard

function getInitials(name) {
  if (!name) return 'U';
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map(part => part[0]?.toUpperCase() || '')
    .join('') || 'U';
}

export default function Header({
  datasetName,
  onLoadDemo,
  onUpload,
  theme,
  setTheme,
  loading,
  user,
  onOpenAuth,
  onLogout,
  onToggleMobileNav,
  onUploadError,
}) {
  const fileRef = useRef(null);

  function handleFileChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    const isCsv = file.name.toLowerCase().endsWith('.csv');
    if (!isCsv || file.size > MAX_UPLOAD_BYTES) {
      if (onUploadError) {
        onUploadError('Please upload a valid .csv file (max 15 MB).');
      }
      e.target.value = '';
      return;
    }
    onUpload(file);
    e.target.value = '';
  }

  return (
    <header className="h-16 flex items-center justify-between px-4 md:px-8 border-b border-slate-200/80 dark:border-white/10 bg-white dark:bg-slate-900/95 md:bg-white/70 md:dark:bg-slate-900/40 backdrop-blur-none md:backdrop-blur-xl flex-shrink-0 z-10 transition-colors gap-2">
      {/* Mobile Menu Toggle + Dataset Pill */}
      <div className="flex items-center gap-2.5 min-w-0">
        <button
          onClick={onToggleMobileNav}
          className="md:hidden glass-btn p-2 rounded-xl flex-shrink-0"
          aria-label="Open navigation menu"
        >
          <Menu size={18} />
        </button>

        {datasetName ? (
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-100/90 dark:bg-white/5 border border-slate-200 dark:border-white/10 shadow-sm min-w-0">
            <span className="relative flex h-2 w-2 flex-shrink-0">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-brand-emerald" />
            </span>
            <FileSpreadsheet size={14} className="text-brand-cyan flex-shrink-0" />
            <span className="text-xs font-mono font-semibold text-slate-800 dark:text-slate-200 tracking-tight truncate max-w-[110px] sm:max-w-none">
              {datasetName}
            </span>
          </div>
        ) : (
          <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-100/60 dark:bg-white/[0.02] border border-dashed border-slate-300 dark:border-white/10 text-xs text-slate-400">
            <Database size={13} className="text-slate-400" />
            <span>No dataset active</span>
          </div>
        )}
      </div>

      {/* Actions Strip */}
      <div className="flex items-center gap-2 sm:gap-2.5 flex-shrink-0">
        {/* Load Demo Button */}
        <button
          onClick={onLoadDemo}
          disabled={loading}
          className="glass-btn-primary px-3 sm:px-4 disabled:opacity-40"
          title="Audit included sample.csv demo dataset"
        >
          <Zap size={14} className="text-brand-cyan fill-brand-cyan/20" />
          <span className="hidden sm:inline">{loading ? 'Auditing…' : 'Load Demo'}</span>
        </button>

        {/* Upload CSV Button */}
        <button
          onClick={() => fileRef.current?.click()}
          disabled={loading}
          className="glass-btn px-3 sm:px-3.5 disabled:opacity-40"
          title="Upload local CSV file (max 15 MB)"
        >
          <Upload size={14} className="text-slate-500 dark:text-slate-300" />
          <span className="hidden sm:inline">Upload CSV</span>
        </button>
        <input
          ref={fileRef}
          type="file"
          accept=".csv,text/csv,text/plain"
          onChange={handleFileChange}
          className="hidden"
        />

        {/* Fluid Theme Toggle */}
        <button
          onClick={() => setTheme(t => (t === 'dark' ? 'light' : 'dark'))}
          className="glass-btn p-2.5 rounded-xl text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white"
          aria-label="Toggle theme mode"
          title={`Switch to ${theme === 'dark' ? 'Light (DashStack)' : 'Dark (Midnight Aurora)'} mode`}
        >
          {theme === 'dark' ? (
            <Sun size={15} className="text-amber-400 transition-transform duration-300 rotate-0 hover:rotate-45" />
          ) : (
            <Moon size={15} className="text-indigo-600 transition-transform duration-300 -rotate-12 hover:rotate-0" />
          )}
        </button>

        {/* User Auth Status */}
        <div className="h-5 w-px bg-slate-200 dark:bg-white/10 mx-0.5 hidden sm:block" />
        {user ? (
          <div className="flex items-center gap-2">
            <div className="hidden md:flex items-center gap-2 px-2.5 py-1 rounded-xl bg-slate-100/90 dark:bg-white/5 border border-slate-200 dark:border-white/10">
              <div className="w-6 h-6 rounded-lg bg-gradient-to-tr from-brand-indigo to-brand-cyan text-white text-[10px] font-bold flex items-center justify-center">
                {getInitials(user.full_name)}
              </div>
              <span className="text-xs font-semibold text-slate-700 dark:text-slate-200 max-w-[120px] truncate">
                {user.full_name}
              </span>
            </div>
            <button
              onClick={onLogout}
              className="glass-btn px-2.5 py-2 text-xs text-slate-600 dark:text-slate-300 hover:text-rose-500 dark:hover:text-rose-400"
              title="Sign Out"
            >
              <LogOut size={14} />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        ) : (
          <button
            onClick={onOpenAuth}
            className="glass-btn px-3 py-2 text-xs font-semibold text-brand-indigo dark:text-brand-cyan border-brand-indigo/20 dark:border-brand-cyan/30"
          >
            <LogIn size={14} />
            <span>Sign In</span>
          </button>
        )}
      </div>
    </header>
  );
}
