# DataSentinel

**Live Demo:** [Launch DataSentinel](https://datasentinel-app.vercel.app)

> *Note: The backend is hosted on Render's free tier and may take 30–50s to cold-start after 15 minutes of inactivity.*

**Enterprise-grade Data Quality Auditing, Automated Remediation & ML Anomaly Detection Platform.**

DataSentinel combines a **zero-dependency Python standard-library core engine** with a **FastAPI REST backend**, **SQLite-backed JWT authentication**, **unsupervised ML anomaly detection**, and a **React + Vite + Tailwind CSS dashboard**.

---

## Key Capabilities

- **Zero-Dependency `core/` Quality Engine**
  - Evaluates **Completeness**, **Validity**, and **Uniqueness** with transparent `35% / 35% / 30%` weighted scoring and automatic `35% / 30%` dynamic reweighting when validity is unconstrained (`None`).
  - Zero-config smart profiling infers column types (`int`, `float`, `str`), semantic patterns (`email`, `iso_date`, `boolean_flag`, `categorical`), and ReDoS-safe validation rules.
  - Bounded `IssueCollector` (`DEFAULT_MAX_ISSUES = 1000`) and `10 MB` CSV field limits prevent memory exhaustion.
- **Automated Quarantine & Remediation**
  - Deterministic row-level split into **Clean CSV** (production-ready) and **Quarantine CSV** (annotated with `_quarantine_reasons`).
  - Neutralizes CSV formula/macro injection payloads (`=`, `+`, `-`, `@`, tab, CR) across exports.
- **Unsupervised ML Anomaly Detection (`IsolationForest`)**
  - Detects multivariate outliers across numeric columns via `scikit-learn` `IsolationForest (n_estimators=100)` with median imputation, `StandardScaler`, configurable contamination sensitivity (`0.1%`–`50%`), and per-feature z-score attribution.
- **JWT Authentication & Per-User SQLite Audit History**
  - `bcrypt` password hashing and `PyJWT` (`HS256`, 24h expiry) access tokens.
  - Authenticated `/api/v1/audit` requests automatically persist full reports and column profiles in SQLite (`users` & `audit_history` tables), while anonymous API requests remain supported without auth.
- **Production Scale & Security Hardening**
  - **15 MB Chunked Upload Guard & `.csv` Validation**: Validates `.csv` extension on both client and server (`HTTP 400`) and streams uploads in `1 MB` chunks, aborting immediately with `HTTP 413` if exceeded.
  - **Per-IP Sliding-Window Rate Limiter**: Thread-safe stdlib limiter protecting compute-heavy POST endpoints (`HTTP 429` + `Retry-After`).
  - **Security Response Headers**: Attaches `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`.

---

## Architecture

```mermaid
flowchart LR
    UI["React + Vite + Tailwind UI\n(Port 5173)"] -->|/api/v1/*| API["FastAPI REST Layer\nAuth • Rate Limiter • 15MB Guard"]
    API --> CORE["Zero-Dependency core/\nAnalyzer • Profiler • Remediator"]
    API --> ML["ML Anomaly Detector\nIsolationForest + StandardScaler"]
    API --> DB[("SQLite Database\nusers & audit_history")]
    CLI["CLI Quality Gate\nmain.py --min-score"] --> CORE
```

---

## 50,000-Row Benchmark Results

Measured with `python benchmarks/run_benchmark.py` on an in-memory 50,000-row realistic e-commerce CSV dataset (`order_id`, `customer_age`, `order_amount`, `discount_pct`, `country`, `email`):

| Metric | Result |
| :--- | :--- |
| **Dataset Size** | `2.67 MB` (`50,000 rows`) |
| **Core Audit Throughput** | `30,989 rows/sec` |
| **Core Audit Latency** | `1.613 s` |
| **Remediation Split Latency** | `2.240 s` |
| **ML IsolationForest Latency** | `5.993 s` |
| **Peak Traced Memory** | `71.29 MB` |

---

## Quick Start

### 1. Start the FastAPI Backend (Port `8000`)

```powershell
python -m pip install -r requirements-api.txt
uvicorn api.main:app --reload --port 8000
```

### 2. Start the React + Vite Frontend (Port `5173`)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite automatically proxies `/api` requests to `http://127.0.0.1:8000`.

### 3. CLI Quality Gate (CI/CD)

```powershell
python main.py sample.csv --min-score 85.0
```

---

## Production Safeguards & Testing

- **Dual Client/Server Upload Validation**: Both the React frontend and FastAPI backend strictly enforce `.csv`-only uploads (`HTTP 400` on unsupported extensions) and a **15 MB** file size cap.
- **1 MB Chunked Streaming (`HTTP 413 Payload Too Large`)**: Uploaded files are read in `1 MB` chunks rather than buffered all at once, aborting oversized payloads immediately to prevent OOM crashes on a 512 MB RAM tier.
- **Automated Test Suite**: **150 / 150** unit, API, auth/history, ML anomaly, and scale/security tests passing (`python -m unittest discover -v`).

---

## Scaling Beyond 15 MB (Design Trade-offs)

- **Out-of-Core Execution**: Replace in-memory Python list/NumPy buffering with streaming SQL/columnar engines (**DuckDB** or **Polars** lazy frames) to compute completeness, uniqueness, and rule checks in bounded memory.
- **Direct-to-Object-Storage + Async Workers**: Upload large CSVs directly from the browser to **S3 / Cloudflare R2** via pre-signed URLs and process audits asynchronously in background workers (Celery / ARQ / Cloud Tasks) instead of blocking HTTP request threads.
- **Stratified Sampling for ML Anomaly Detection**: Fit `IsolationForest` on a bounded stratified or reservoir sample (e.g., 50k–100k rows) and score the full dataset in streaming batches so training memory and latency stay predictable.

---

## Verification

- **Automated Test Suite**: **150 / 150** unit & integration tests passing:
  ```powershell
  python -m unittest discover -v
  ```
- **50,000-Row Benchmark**:
  ```powershell
  python benchmarks/run_benchmark.py
  ```
- **Frontend Production Build**:
  ```powershell
  cd frontend
  npm run build
  ```
