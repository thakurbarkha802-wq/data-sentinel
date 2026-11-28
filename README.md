# DataSentinel

DataSentinel is a lightweight, reliable, and transparent data quality and observability platform designed to audit tabular CSV datasets before they are ingested into production pipelines, analytical warehouses, or machine learning models.

---

## 1. Current Functionality

- **Dual Interfaces**:
  - **Interactive Streamlit Web Dashboard (`app.py`)**: Drag-and-drop CSV upload, interactive demo dataset (`sample.csv`), live rule configuration, metric score cards, findings explorer with multi-criteria filters, and one-click JSON report download.
  - **Scriptable CLI (`main.py`)**: Terminal auditor with progress indicators, column-level summaries, and human-readable findings.
- **Safe CSV Ingestion**: Loads CSV files using `utf-8-sig` encoding (supporting UTF-8 BOM and non-ASCII text) and normalizes malformed rows (column count mismatches) without crashing.
- **Completeness Auditing**: Detects missing, empty (`""`), and whitespace-only (`"   "`) cells across all columns in any arbitrary CSV.
- **Uniqueness Auditing**: Identifies exact duplicate rows across all fields, reports the specific duplicate CSV line numbers (1-indexed), and references the original row number.
- **Configurable Validation Rules**: Supports modular column rules for type checks (`int`, `float`, `str`), numeric range constraints (`min_value`, `max_value`), and string length constraints (`min_length`, `max_length`) without hardcoding schema details into the engine.
- **Zero-Config Smart Profiling & Auto-Rule Inference**: Automatically profiles tabular columns to infer data types (`int`, `float`, `str`, `empty`) and detect semantic patterns (`email`, `iso_date`, `boolean_flag`, `categorical`) using linear-time, ReDoS-safe pattern matching. Automatically suggests constrained validation rules via the **✨ Auto-Suggest Rules** dashboard button or the `--auto-rules` CLI flag.
- **Actionable Data Remediation (Clean vs. Quarantine Split)**: Partitions datasets into clean records (ready for downstream pipelines) and quarantined records (annotated with row line numbers and semicolon-separated rejection reasons) with spreadsheet formula neutralization (`=`, `+`, `-`, `@`, `\t`, `\r`). Downloadable directly via the **📥 Export Report** tab in the dashboard.
- **CI/CD Quality Gate (`--min-score`)**: Enables automated pipeline gating in the CLI via `--min-score <threshold>`. Exits with code `0` when the overall quality score meets or exceeds the threshold, exit code `2` on quality gate failure, and exit code `1` on invalid arguments or errors.
- **Transparent Dimension Scoring**: Computes objective scores ($0.0$ to $100.0$) for Completeness, Validity, and Uniqueness, aggregated into a weighted overall Data Quality Score.
- **Sanitized Report Export**: Safely exports complete audit results as JSON (`report_to_json`), automatically stripping local disk paths and protecting user confidentiality.
- **Security & DoS Resilience**:
  - **Bounded Issue Retention (SEC-DOS-01)**: Enforces `max_issues` capping (default 1,000) to prevent memory exhaustion and browser freezing on million-row anomaly datasets while keeping aggregate metrics and scores 100% exact.
  - **Safe CSV Parsing Limits (SEC-DOS-02)**: Configures a 10 MB `csv.field_size_limit` and handles `csv.Error` exceptions gracefully without process termination.
  - **Upload Size Boundary (SEC-UPL-01)**: Restricts Streamlit file uploads to 25 MB before memory allocation.
  - **Formula & Markup Neutralization (SEC-INJ-01, SEC-XSS-01)**: Neutralizes spreadsheet formula triggers (`=`, `+`, `-`, `@`, `\t`, `\r`) in findings tables and escapes HTML entities and Markdown formatting in UI elements.
  - **Information Disclosure Prevention (SEC-INF-01)**: Sanitizes local directory paths in CLI outputs to protect operating system privacy.

---

## 2. Project Structure

```
datasentinel/
├── .gitignore               # Ignored caches, virtual environments, reports, and secrets
├── README.md                # Project documentation and scoring specification
├── requirements.txt         # Minimal runtime dependencies (Streamlit)
├── sample.csv               # Existing test dataset (preserved)
├── main.py                  # CLI entry point and terminal report renderer
├── app.py                   # Streamlit interactive web dashboard
├── core/                    # Core Data Quality Engine
│   ├── __init__.py          # Public package API exports
│   ├── models.py            # Dataclasses: QualityReport, QualityIssue, DimensionScores, ColumnSummary
│   ├── rules.py             # Configurable column validation rules (type, range, & length checks)
│   ├── profiler.py          # Smart data profiler, type inference, & auto-rule generator
│   ├── remediator.py        # Actionable data remediation (Clean vs. Quarantine CSV partitioner)
│   ├── loader.py            # Safe CSV reader (UTF-8 BOM, malformed rows, file errors)
│   ├── analyzer.py          # Analysis pipeline and transparent scoring engine
│   ├── dashboard_helpers.py # Streamlit UI state management and header extraction helpers
│   └── export.py            # Sanitized report serialization and JSON export helpers
└── tests/                   # Automated Test Suite (Unittest & Pytest compatible)
    ├── __init__.py
    ├── test_dashboard_helpers.py # Tests for UI helpers, widget isolation, and in-memory audit
    ├── test_loader.py       # Tests for empty files, BOM, malformed rows, missing files
    ├── test_rules.py        # Tests for type validation, range bounds, length bounds, unconfigured rules
    ├── test_scoring.py      # Tests for dimension scores, empty datasets, duplicate counts
    ├── test_export.py       # Tests for path sanitization, dict serialization, and JSON exports
    ├── test_profiler.py     # Tests for data profiling, semantic detection, and auto-rules
    ├── test_remediator.py   # Tests for clean/quarantine partitioning, formula neutralization, and exports
    └── test_analyzer.py     # End-to-end integration tests on sample and synthetic datasets
```

---

## 3. Scoring Methodology & Mathematical Model

> [!NOTE]
> DataSentinel's scoring model is an explicit heuristic evaluation framework designed to provide transparent, explainable metrics for data engineers. It is not an arbitrary or universal industry standard.

### Quality Dimension Formulas

#### 1. Completeness ($S_c$) — Default Weight: 35%
Measures the proportion of expected data cells that contain valid, non-blank values.
- **Grid Total ($T$)**: $\text{Total Rows } (R) \times \text{Total Columns } (C)$
- **Missing Cells ($M$)**: Any cell where value is empty string `""` or whitespace-only `"   "`.
- **Formula**:
  $$S_c = \frac{T - M}{T} \times 100$$
- **Empty Dataset Rule**: If $R = 0$ or $C = 0$, $S_c = 0.0\%$.

#### 2. Validity ($S_v$) — Default Weight: 35% (when evaluated)
Measures the proportion of rule-evaluated values that satisfy their configured constraints (data type, numeric boundaries, and string lengths).
- **Evaluated Cells ($T_{eval}$)**: Count of non-blank cells belonging to columns with an active, constrained `ColumnRule`.
  - For numeric rules (`int`, `float`), data type and range bounds are enforced.
  - For string rules (`str`), length constraints (`min_length`, `max_length`) are enforced.
- **Invalid Cells ($I$)**: Count of cells failing type parsing, exceeding numeric boundaries, or violating string length limits.
- **Formula**:
  $$S_v = \frac{T_{eval} - I}{T_{eval}} \times 100 \quad (\text{if } T_{eval} > 0)$$
- **Unconstrained Datasets ($T_{eval} = 0$)**: When no constrained validation rules are configured (e.g. no rules, unconstrained custom rules, or plain `data_type="str"` rules with no length constraints or `min_length=0` alone), validity is reported as **`N/A`** (`None`) rather than an arbitrary default score. This prevents awarding unearned points to unvalidated datasets.
- **Empty Dataset Rule**: If $R = 0$, $S_v$ is `N/A`.

#### 3. Uniqueness ($S_u$) — Default Weight: 30%
Measures the proportion of distinct records in the dataset.
- **Total Rows ($R$)**: Total data rows (excluding the header row).
- **Duplicate Rows ($D$)**: Number of rows whose complete column tuple matches an earlier row. The first instance is retained as unique; only subsequent identical rows increment $D$.
- **Formula**:
  $$S_u = \frac{R - D}{R} \times 100$$
- **Empty Dataset Rule**: If $R = 0$, $S_u = 0.0\%$.

#### 4. Overall Data Quality Score ($S_{overall}$)
- **When all three dimensions are measured ($T_{eval} > 0$)**:
  Weighted linear combination using standard 35/35/30 weights:
  $$S_{overall} = (0.35 \times S_c) + (0.35 \times S_v) + (0.30 \times S_u)$$
- **When Validity is unevaluated ($T_{eval} = 0$)**:
  The score dynamically normalizes across the two measured dimensions ($S_c$ and $S_u$):
  $$S_{overall} = \frac{(0.35 \times S_c) + (0.30 \times S_u)}{0.65}$$
  *(Normalized weights: $53.85\%$ Completeness and $46.15\%$ Uniqueness).*
- Bounded between $0.0$ and $100.0$, rounded to 2 decimal places. If $R = 0$, $S_{overall} = 0.0$.

---

## 4. Installation & Setup

### Supported Python Version
- **Python 3.9+** (tested and verified up through **Python 3.13**).
- The core data quality engine (`core/`), CLI (`main.py`), and test suite (`tests/`) rely exclusively on the Python standard library (`dataclasses`, `csv`, `pathlib`, `typing`, `math`).
- The interactive web dashboard (`app.py`) requires `streamlit>=1.28.0`.

### Step 1: Clone and Enter the Repository

```bash
git clone https://github.com/thakurbarkha802-wq/data-sentinel.git
cd data-sentinel
```

### Step 2: Create and Activate a Virtual Environment

- **On Windows (Command Prompt / PowerShell)**:
  ```powershell
  python -m venv .venv
  .venv\Scripts\activate
  ```

- **On macOS / Linux**:
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  ```

### Step 3: Install Dependencies

Install the minimal runtime dependencies:
```bash
python -m pip install -r requirements.txt
```

---

## 5. Run & Test Instructions

### Running the Terminal CLI

Audit the default `sample.csv` dataset:
```bash
python main.py
```

Audit an arbitrary CSV file:
```bash
python main.py path/to/your_dataset.csv
```

Audit with zero-config auto-inferred validation rules:
```bash
python main.py path/to/your_dataset.csv --auto-rules
```

Enforce automated CI/CD Quality Gate (exits with code 0 on pass, 2 on failure):
```bash
python main.py path/to/your_dataset.csv --min-score 85.0
```

### Running the Interactive Web Dashboard

Launch the Streamlit web application:
```bash
python -m streamlit run app.py
```
Open your browser at `http://localhost:8501`.

### Exporting Results & Remediation

- **From the Interactive Web Dashboard**:
  1. Upload a CSV file or load the sample dataset.
  2. Configure any optional column validation rules or click **✨ Auto-Suggest Rules**.
  3. Navigate to the **📥 Export Report** tab in the main view.
  4. Optionally inspect the sanitized JSON payload in the **Preview JSON Export** expander and click **⬇️ Download Quality Report (JSON)** to save `datasentinel_report_<dataset_name>.json`.
  5. In the **🧹 Data Remediation** section, download partitioned CSV datasets:
     - **Clean CSV** (`datasentinel_clean_<dataset_name>.csv`): Pristine rows passing all checks, safe for production ingestion.
     - **Quarantine CSV** (`datasentinel_quarantine_<dataset_name>.csv`): Rejected rows annotated with `_quarantine_line` and semicolon-separated `_quarantine_reasons`.
     *(Spreadsheet formula characters `=, +, -, @, \t, \r` are automatically neutralized).*

- **From the Terminal CLI**:
  Redirect standard output to persist the terminal audit report:
  ```bash
  python main.py sample.csv > audit_report.txt
  ```

### Running the Automated Test Suite

- **Primary Test Runner (Built-in `unittest`)**:
  Zero external test dependencies required. Runs all 127 unit and integration tests:
  ```bash
  python -m unittest discover -s tests -v
  ```

- **Alternative Runner (`pytest`)**:
  If `pytest` is installed in your development environment:
  ```bash
  pytest tests/ -v
  ```

---

## 6. Current Limitations

1. **File Format**: Only tabular `.csv` files are currently parsed (Excel `.xlsx`, Parquet, and SQL connections are not yet supported).
2. **Rule Persistence**: Interactive rules in the dashboard persist within the current session, but cannot yet be imported from or saved to external YAML/JSON configuration files.
3. **Non-Destructive Remediation**: DataSentinel partitions data into clean and quarantined CSVs with failure annotations, while preserving original source files in place without destructive mutations.