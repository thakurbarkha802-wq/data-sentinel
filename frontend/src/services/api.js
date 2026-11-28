/**
 * DataSentinel API service layer.
 * All endpoints proxy through Vite's /api -> http://127.0.0.1:8000.
 */

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
const TOKEN_KEY = 'datasentinel_token';

export function getStoredToken() {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch (_) {
    return null;
  }
}

export function setStoredToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
  } catch (_) {}
}

export function clearStoredToken() {
  try {
    localStorage.removeItem(TOKEN_KEY);
  } catch (_) {}
}

function getAuthHeaders(extra = {}) {
  const token = getStoredToken();
  const headers = { ...extra };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  return headers;
}

async function handleResponse(res) {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    let payload = null;
    try {
      payload = await res.json();
      detail = payload.detail || detail;
    } catch (_) {}
    const err = new Error(detail);
    if (payload && typeof payload === 'object') {
      err.requiresVerification = Boolean(payload.requires_verification);
      err.email = payload.email || null;
    }
    throw err;
  }
  return res.json();
}

/** GET /api/v1/health */
export function getHealth() {
  return fetch(`${API_BASE}/api/v1/health`).then(handleResponse);
}

/** GET /api/v1/demo — auto-loads sample.csv with a default age rule */
export function getDemo() {
  return fetch(`${API_BASE}/api/v1/demo`).then(handleResponse);
}

/**
 * POST /api/v1/profile — uploads a CSV and gets column profiles + suggested rules.
 * @param {File} file
 */
export function profileFile(file) {
  const fd = new FormData();
  fd.append('file', file);
  return fetch(`${API_BASE}/api/v1/profile`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: fd,
  }).then(handleResponse);
}

/**
 * POST /api/v1/audit — audits uploaded CSV with optional rules.
 * Automatically attaches Bearer token if logged in so audit is saved to history.
 * @param {File} file
 * @param {Object|null} rulesJson
 * @param {boolean} autoRules
 */
export function auditFile(file, rulesJson = null, autoRules = false) {
  const fd = new FormData();
  fd.append('file', file);
  if (rulesJson !== null) fd.append('rules_json', JSON.stringify(rulesJson));
  if (autoRules) fd.append('auto_rules', 'true');
  return fetch(`${API_BASE}/api/v1/audit`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: fd,
  }).then(handleResponse);
}

/**
 * POST /api/v1/remediate — splits CSV into clean vs quarantined.
 * @param {File} file
 * @param {Object|null} rulesJson
 * @param {boolean} autoRules
 * @param {boolean} neutralize
 */
export function remediateFile(file, rulesJson = null, autoRules = false, neutralize = true) {
  const fd = new FormData();
  fd.append('file', file);
  if (rulesJson !== null) fd.append('rules_json', JSON.stringify(rulesJson));
  if (autoRules) fd.append('auto_rules', 'true');
  fd.append('neutralize_formulas', neutralize ? 'true' : 'false');
  return fetch(`${API_BASE}/api/v1/remediate`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: fd,
  }).then(handleResponse);
}

/** POST /api/v1/auth/register */
export function registerUser(fullName, email, password) {
  return fetch(`${API_BASE}/api/v1/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ full_name: fullName, email, password }),
  }).then(handleResponse);
}

/** POST /api/v1/auth/login */
export function loginUser(email, password) {
  return fetch(`${API_BASE}/api/v1/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  }).then(handleResponse);
}

/** POST /api/v1/auth/verify-otp */
export function verifyOtp(email, otp) {
  return fetch(`${API_BASE}/api/v1/auth/verify-otp`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, otp }),
  }).then(handleResponse);
}

/** POST /api/v1/auth/resend-otp */
export function resendOtp(email) {
  return fetch(`${API_BASE}/api/v1/auth/resend-otp`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email }),
  }).then(handleResponse);
}

/** GET /api/v1/auth/me */
export function getCurrentUser() {
  return fetch(`${API_BASE}/api/v1/auth/me`, {
    headers: getAuthHeaders(),
  }).then(handleResponse);
}

/** GET /api/v1/history */
export function getAuditHistory() {
  return fetch(`${API_BASE}/api/v1/history`, {
    headers: getAuthHeaders(),
  }).then(handleResponse);
}

/** GET /api/v1/history/:id */
export function getAuditHistoryDetail(auditId) {
  return fetch(`${API_BASE}/api/v1/history/${auditId}`, {
    headers: getAuthHeaders(),
  }).then(handleResponse);
}

/** DELETE /api/v1/history/:id */
export function deleteAuditHistory(auditId) {
  return fetch(`${API_BASE}/api/v1/history/${auditId}`, {
    method: 'DELETE',
    headers: getAuthHeaders(),
  }).then(handleResponse);
}

/**
 * POST /api/v1/anomalies — runs unsupervised IsolationForest anomaly detection.
 * @param {File} file
 * @param {number} contamination  0.001 - 0.5
 */
export function runAnomalyDetection(file, contamination = 0.05) {
  const fd = new FormData();
  fd.append('file', file);
  fd.append('contamination', String(contamination));
  return fetch(`${API_BASE}/api/v1/anomalies`, {
    method: 'POST',
    headers: getAuthHeaders(),
    body: fd,
  }).then(handleResponse);
}
