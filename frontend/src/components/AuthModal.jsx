import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  Shield,
  Mail,
  Lock,
  User,
  AlertCircle,
  ArrowRight,
  KeyRound,
  RefreshCw,
  CheckCircle2,
  ArrowLeft,
} from 'lucide-react';
import {
  loginUser,
  registerUser,
  verifyOtp,
  resendOtp,
  setStoredToken,
} from '../services/api';

const EMAIL_REGEX = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$/;

function isValidEmail(val) {
  if (!val || val.length > 254 || val.includes('..')) return false;
  if (!EMAIL_REGEX.test(val)) return false;
  const [local, domain] = val.split('@');
  if (!local || local.length > 64 || local.startsWith('.') || local.endsWith('.')) return false;
  const labels = domain.split('.');
  if (labels[labels.length - 1].length < 2) return false;
  return labels.every(lbl => lbl.length > 0 && !lbl.startsWith('-') && !lbl.endsWith('-'));
}

export default function AuthModal({ isOpen, onClose, onAuthSuccess, initialMode = 'login' }) {
  const [mode, setMode]                 = useState(initialMode);
  const [fullName, setFullName]         = useState('');
  const [email, setEmail]               = useState('');
  const [password, setPassword]         = useState('');
  const [otpStep, setOtpStep]           = useState(false);
  const [pendingEmail, setPendingEmail] = useState('');
  const [otpCode, setOtpCode]           = useState('');
  const [cooldown, setCooldown]         = useState(0);
  const [loading, setLoading]           = useState(false);
  const [resending, setResending]       = useState(false);
  const [error, setError]               = useState(null);
  const [infoMsg, setInfoMsg]           = useState(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setInterval(() => {
      setCooldown(prev => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [cooldown]);

  if (!isOpen) return null;

  function resetAllAndClose() {
    setFullName('');
    setEmail('');
    setPassword('');
    setOtpStep(false);
    setPendingEmail('');
    setOtpCode('');
    setCooldown(0);
    setError(null);
    setInfoMsg(null);
    onClose();
  }

  function switchMode(nextMode) {
    setMode(nextMode);
    setOtpStep(false);
    setOtpCode('');
    setError(null);
    setInfoMsg(null);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setInfoMsg(null);

    const normalizedEmail = email.trim().toLowerCase();
    if (!isValidEmail(normalizedEmail)) {
      setError('Please enter a valid email address.');
      return;
    }

    if (mode === 'register') {
      if (!fullName.trim()) {
        setError('Please enter your full name.');
        return;
      }
      if (password.length < 6) {
        setError('Password must be at least 6 characters.');
        return;
      }
    } else if (!password) {
      setError('Please enter your password.');
      return;
    }

    setLoading(true);
    try {
      const data = mode === 'register'
        ? await registerUser(fullName.trim(), normalizedEmail, password)
        : await loginUser(normalizedEmail, password);

      if (data.requires_verification) {
        setPendingEmail(data.email || normalizedEmail);
        setOtpStep(true);
        setOtpCode('');
        setCooldown(60);
        setInfoMsg(data.message || 'Enter the 6-digit code sent to your email.');
        return;
      }

      setStoredToken(data.access_token);
      onAuthSuccess(data.user);
      resetAllAndClose();
    } catch (err) {
      if (err.requiresVerification) {
        setPendingEmail(err.email || normalizedEmail);
        setOtpStep(true);
        setOtpCode('');
        setError(err.message);
      } else {
        setError(err.message || 'Authentication failed.');
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleVerifyOtp(e) {
    e.preventDefault();
    setError(null);
    setInfoMsg(null);

    const cleanOtp = otpCode.trim();
    if (!/^\d{6}$/.test(cleanOtp)) {
      setError('Please enter the 6-digit numeric verification code.');
      return;
    }

    setLoading(true);
    try {
      const data = await verifyOtp(pendingEmail, cleanOtp);
      setStoredToken(data.access_token);
      onAuthSuccess(data.user);
      resetAllAndClose();
    } catch (err) {
      setError(err.message || 'Verification failed.');
    } finally {
      setLoading(false);
    }
  }

  async function handleResendOtp() {
    if (cooldown > 0 || resending || !pendingEmail) return;
    setError(null);
    setInfoMsg(null);
    setResending(true);
    try {
      const data = await resendOtp(pendingEmail);
      setCooldown(data.cooldown_seconds || 60);
      setInfoMsg(data.message || 'A new verification code has been sent.');
    } catch (err) {
      setError(err.message || 'Unable to resend verification code.');
    } finally {
      setResending(false);
    }
  }

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/75 backdrop-blur-md">
        <motion.div
          initial={{ opacity: 0, scale: 0.95, y: 12 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.95, y: 12 }}
          transition={{ duration: 0.2 }}
          className="glass-card w-full max-w-md p-6 md:p-7 relative border border-slate-200 dark:border-white/15 shadow-2xl"
        >
          {/* Close button */}
          <button
            onClick={resetAllAndClose}
            className="absolute top-4 right-4 p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-white/10 transition-colors"
            aria-label="Close authentication modal"
          >
            <X size={16} />
          </button>

          {/* Brand Header */}
          <div className="flex items-center gap-3 mb-5">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-brand-indigo via-indigo-500 to-brand-cyan flex items-center justify-center shadow-[0_0_18px_rgba(79,70,229,0.45)]">
              {otpStep ? <KeyRound size={20} className="text-white" /> : <Shield size={20} className="text-white" />}
            </div>
            <div>
              <h2 className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
                {otpStep
                  ? 'Verify Your Email'
                  : mode === 'login'
                  ? 'Welcome Back'
                  : 'Create Account'}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-300">
                {otpStep
                  ? `Enter the 6-digit code sent to ${pendingEmail}`
                  : mode === 'login'
                  ? 'Sign in to access your persisted audit history'
                  : 'Save every CSV audit report automatically'}
              </p>
            </div>
          </div>

          {/* Mode Tabs (hidden during OTP step) */}
          {!otpStep && (
            <div className="grid grid-cols-2 gap-1.5 p-1 rounded-xl bg-slate-100 dark:bg-white/5 border border-slate-200/70 dark:border-white/10 mb-5">
              <button
                type="button"
                onClick={() => switchMode('login')}
                className={`py-2 rounded-lg text-xs font-semibold transition-all ${
                  mode === 'login'
                    ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white shadow-sm'
                    : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-white'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => switchMode('register')}
                className={`py-2 rounded-lg text-xs font-semibold transition-all ${
                  mode === 'register'
                    ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-white shadow-sm'
                    : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-white'
                }`}
              >
                Create Account
              </button>
            </div>
          )}

          {/* Info Banner */}
          {infoMsg && (
            <div className="mb-4 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-600 dark:text-emerald-400 text-xs flex items-center gap-2">
              <CheckCircle2 size={14} className="flex-shrink-0" />
              <span>{infoMsg}</span>
            </div>
          )}

          {/* Error Banner */}
          {error && (
            <div className="mb-4 p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-600 dark:text-rose-400 text-xs flex items-center gap-2">
              <AlertCircle size={14} className="flex-shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {otpStep ? (
            <form onSubmit={handleVerifyOtp} noValidate className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                  6-Digit Verification Code
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  value={otpCode}
                  onChange={e => setOtpCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
                  placeholder="000000"
                  className="w-full glass-input text-center font-mono text-2xl tracking-[0.5em] py-3"
                  autoFocus
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full glass-btn-primary justify-center py-2.5 disabled:opacity-50"
              >
                <span>{loading ? 'Verifying…' : 'Verify Code'}</span>
                {!loading && <ArrowRight size={14} />}
              </button>

              <div className="flex items-center justify-between pt-2 text-xs">
                <button
                  type="button"
                  onClick={() => switchMode('login')}
                  className="text-slate-500 dark:text-slate-300 hover:text-slate-800 dark:hover:text-white flex items-center gap-1"
                >
                  <ArrowLeft size={12} />
                  <span>Back to Sign In</span>
                </button>

                <button
                  type="button"
                  onClick={handleResendOtp}
                  disabled={cooldown > 0 || resending}
                  className="text-brand-indigo dark:text-brand-cyan font-semibold hover:underline disabled:opacity-50 disabled:no-underline flex items-center gap-1"
                >
                  <RefreshCw size={12} className={resending ? 'animate-spin' : ''} />
                  <span>
                    {resending
                      ? 'Sending…'
                      : cooldown > 0
                      ? `Resend Code (${cooldown}s)`
                      : 'Resend Code'}
                  </span>
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={handleSubmit} noValidate className="space-y-4">
              {mode === 'register' && (
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Full Name
                  </label>
                  <div className="relative">
                    <User size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
                    <input
                      type="text"
                      value={fullName}
                      onChange={e => setFullName(e.target.value)}
                      placeholder="Alex Mercer"
                      className="w-full glass-input pl-9"
                      autoComplete="name"
                    />
                  </div>
                </div>
              )}

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Email Address
                </label>
                <div className="relative">
                  <Mail size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input
                    type="email"
                    value={email}
                    onChange={e => setEmail(e.target.value)}
                    placeholder="you@company.com"
                    className="w-full glass-input pl-9"
                    autoComplete="email"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                  Password
                </label>
                <div className="relative">
                  <Lock size={14} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input
                    type="password"
                    value={password}
                    onChange={e => setPassword(e.target.value)}
                    placeholder={mode === 'register' ? 'At least 6 characters' : 'Enter your password'}
                    className="w-full glass-input pl-9"
                    autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full glass-btn-primary justify-center py-2.5 mt-2 disabled:opacity-50"
              >
                <span>{loading ? 'Please wait…' : mode === 'login' ? 'Sign In' : 'Create Account'}</span>
                {!loading && <ArrowRight size={14} />}
              </button>
            </form>
          )}
        </motion.div>
      </div>
    </AnimatePresence>
  );
}
