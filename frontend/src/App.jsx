import React, { useState, useEffect, useCallback } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import OverviewView from './components/OverviewView';
import FindingsView from './components/FindingsView';
import ColumnsView from './components/ColumnsView';
import RuleStudioView from './components/RuleStudioView';
import ExportView from './components/ExportView';
import HistoryView from './components/HistoryView';
import AnomaliesView from './components/AnomaliesView';
import AuthModal from './components/AuthModal';
import {
  getDemo,
  auditFile,
  getCurrentUser,
  getStoredToken,
  clearStoredToken,
} from './services/api';

const MAX_UPLOAD_BYTES = 15 * 1024 * 1024;

export default function App() {
  const [view, setView] = useState('overview');
  const [theme, setTheme] = useState('dark');
  const [auditData, setAuditData] = useState(null);
  const [currentFile, setCurrentFile] = useState(null);
  const [currentFileName, setCFN] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [user, setUser] = useState(null);
  const [authModalOpen, setAuthModal] = useState(false);
  const [mobileNavOpen, setMobileNav] = useState(false);

  // Apply theme class to documentElement
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark');
  }, [theme]);

  // Restore session from stored JWT if present, and load demo on mount
  useEffect(() => {
    const token = getStoredToken();
    if (token) {
      getCurrentUser()
        .then(u => setUser(u))
        .catch(() => clearStoredToken());
    }
    loadDemo();
  }, []);

  const loadDemo = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getDemo();
      setAuditData({
        report: data.report,
        profiles: data.profiles,
        suggested_rules: data.suggested_rules,
        active_rules: {},
        remediation: data.remediation,
      });
      setCurrentFile(null);
      setCFN('sample.csv');
    } catch (e) {
      setError(`Failed to load demo: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }, []);

  const handleUpload = useCallback(async (file) => {
    const isCsv = file?.name?.toLowerCase().endsWith('.csv');
    if (!file || !isCsv || file.size > MAX_UPLOAD_BYTES) {
      setError('Please upload a valid .csv file (max 15 MB).');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await auditFile(file, null, true);
      setCurrentFile(file);
      setCFN(file.name);
      setAuditData({
        report: data.report,
        profiles: data.profiles,
        suggested_rules: data.suggested_rules || {},
        active_rules: data.active_rules || {},
        remediation: null,
      });
    } catch (e) {
      setError(`Upload failed: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }, []);

  const handleAuditComplete = useCallback((data) => {
    setAuditData(prev => ({
      ...prev,
      report: data.report,
      profiles: data.profiles ?? prev?.profiles,
      suggested_rules: data.suggested_rules ?? prev?.suggested_rules,
      active_rules: data.active_rules ?? prev?.active_rules,
      remediation: null,
    }));
  }, []);

  const handleExportClean = useCallback(() => {
    if (auditData?.remediation?.clean_csv) {
      const blob = new Blob([auditData.remediation.clean_csv], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${(currentFileName || 'dataset').replace(/\.csv$/i, '')}_clean.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } else {
      setView('export');
    }
  }, [auditData, currentFileName]);

  const handleLogout = useCallback(() => {
    clearStoredToken();
    setUser(null);
  }, []);

  const handleLoadSavedAudit = useCallback((detail) => {
    setAuditData({
      report: detail.report,
      profiles: detail.profiles || {},
      suggested_rules: {},
      active_rules: detail.active_rules || {},
      remediation: null,
    });
    setCurrentFile(null);
    setCFN(detail.filename);
    setView('overview');
  }, []);

  const datasetName = currentFileName;

  function renderView() {
    switch (view) {
      case 'overview':
        return (
          <OverviewView
            auditData={auditData}
            setView={setView}
            onExportClean={handleExportClean}
          />
        );
      case 'findings':
        return <FindingsView auditData={auditData} />;
      case 'columns':
        return <ColumnsView auditData={auditData} />;
      case 'anomalies':
        return (
          <AnomaliesView
            auditData={auditData}
            currentFile={currentFile}
            currentFileName={currentFileName}
          />
        );
      case 'rules':
        return (
          <RuleStudioView
            auditData={auditData}
            currentFile={currentFile}
            onAuditComplete={handleAuditComplete}
          />
        );
      case 'export':
        return (
          <ExportView
            auditData={auditData}
            currentFile={currentFile}
            currentFileName={currentFileName}
          />
        );
      case 'history':
        return (
          <HistoryView
            user={user}
            onOpenAuth={() => setAuthModal(true)}
            onLoadSavedAudit={handleLoadSavedAudit}
          />
        );
      default:
        return (
          <OverviewView
            auditData={auditData}
            setView={setView}
            onExportClean={handleExportClean}
          />
        );
    }
  }

  return (
    <div className={`flex h-screen overflow-hidden ${theme === 'dark' ? 'dark bg-[#050816]' : 'bg-[#F4F7FE]'} relative transition-colors duration-300`}>
      {/* Aurora Ambient Backdrop Orbs (Dark Mode Only) */}
      {theme === 'dark' && (
        <div className="aurora-bg">
          <div className="aurora-orb-1" />
          <div className="aurora-orb-2" />
          <div className="aurora-orb-3" />
        </div>
      )}

      {/* Frosted Sidebar */}
      <Sidebar
        view={view}
        setView={setView}
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNav(false)}
      />

      {/* Main Viewport Container */}
      <div className="flex-1 flex flex-col min-w-0 relative z-10 overflow-hidden">
        <Header
          datasetName={datasetName}
          onLoadDemo={loadDemo}
          onUpload={handleUpload}
          theme={theme}
          setTheme={setTheme}
          loading={loading}
          user={user}
          onOpenAuth={() => setAuthModal(true)}
          onLogout={handleLogout}
          onToggleMobileNav={() => setMobileNav(prev => !prev)}
          onUploadError={setError}
        />

        {/* Dynamic Error Notification */}
        {error && (
          <div className="bg-rose-500/10 border-b border-rose-500/20 px-6 py-2.5 text-xs sm:text-sm text-rose-500 flex items-center justify-between">
            <span>{error}</span>
            <button
              onClick={() => setError(null)}
              className="text-rose-400 hover:text-rose-600 ml-4 font-bold"
            >
              ✕
            </button>
          </div>
        )}

        {/* Global Loading Overlay */}
        {loading && (
          <div className="absolute inset-0 z-50 bg-slate-900/40 backdrop-blur-sm flex items-center justify-center">
            <div className="glass-card px-8 py-6 flex flex-col items-center gap-4 shadow-2xl">
              <div className="w-10 h-10 rounded-full border-2 border-brand-cyan/20 border-t-brand-cyan animate-spin" />
              <div className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                Auditing & Partitioning Dataset…
              </div>
            </div>
          </div>
        )}

        {/* Active View Container */}
        <main className="flex-1 overflow-hidden relative">
          {renderView()}
        </main>
      </div>

      {/* Authentication Modal */}
      <AuthModal
        isOpen={authModalOpen}
        onClose={() => setAuthModal(false)}
        onAuthSuccess={setUser}
      />
    </div>
  );
}
