"""50,000-Row Realistic E-Commerce Benchmark Suite for DataSentinel.

Measures end-to-end latency, throughput (rows/sec), and peak memory (MB)
across core auditing, remediation partitioning, and ML IsolationForest scanning.
"""

import io
from pathlib import Path
import random
import sys
import time
import tracemalloc

# Ensure project root is on sys.path when executed directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from api.ml_anomaly import detect_anomalies_from_csv_bytes
from core.analyzer import DataSentinel
from core.dashboard_helpers import generate_remediation_exports
from core.rules import ColumnRule

NUM_ROWS = 50_000


def generate_ecommerce_csv_bytes(num_rows: int = NUM_ROWS) -> bytes:
    """Generates an in-memory realistic e-commerce transaction CSV with injected defects."""
    rng = random.Random(42)
    countries = ["US", "CA", "UK", "DE", "FR", "IN", "AU", "JP"]

    buf = io.StringIO()
    buf.write("order_id,customer_age,order_amount,discount_pct,country,email\n")

    duplicate_template = None
    for i in range(1, num_rows + 1):
        age = rng.randint(18, 75)
        amount = round(rng.uniform(12.50, 480.00), 2)
        discount = round(rng.uniform(0.0, 25.0), 2)
        country = rng.choice(countries)
        email = f"customer{i}@shopmail.com"

        # Inject realistic defects
        if i % 500 == 0:
            # Missing value
            email = ""
        elif i % 750 == 0:
            # Out-of-range age
            age = -15
        elif i % 1000 == 0:
            # Multivariate ML outlier (extreme amount + extreme discount)
            amount = round(rng.uniform(18_000.0, 45_000.0), 2)
            discount = 92.5

        row_str = f"ORD-{100000 + i},{age},{amount},{discount},{country},{email}\n"

        # Inject exact duplicate rows periodically
        if i == 100:
            duplicate_template = row_str
        if duplicate_template is not None and i % 2500 == 0:
            row_str = duplicate_template

        buf.write(row_str)

    return buf.getvalue().encode("utf-8")


def main() -> None:
    print(f"Generating {NUM_ROWS:,}-row e-commerce CSV dataset in memory...")
    csv_bytes = generate_ecommerce_csv_bytes(NUM_ROWS)
    csv_text = csv_bytes.decode("utf-8")
    size_mb = len(csv_bytes) / (1024 * 1024)

    rules = {
        "customer_age": ColumnRule(column="customer_age", data_type="int", min_value=18, max_value=110),
        "order_amount": ColumnRule(column="order_amount", data_type="float", min_value=0.0, max_value=50000.0),
        "discount_pct": ColumnRule(column="discount_pct", data_type="float", min_value=0.0, max_value=100.0),
    }

    tracemalloc.start()

    # 1. Core Audit Benchmark
    t0 = time.perf_counter()
    analyzer = DataSentinel(rules=rules)
    report = analyzer.analyze_stream(io.StringIO(csv_text), file_path="benchmark_50k.csv")
    audit_latency = time.perf_counter() - t0
    audit_throughput = NUM_ROWS / audit_latency if audit_latency > 0 else 0.0

    # 2. Remediation Split Benchmark
    t1 = time.perf_counter()
    remediation = generate_remediation_exports(csv_bytes, rules=rules, neutralize_formulas=True)
    remediation_latency = time.perf_counter() - t1

    # 3. ML IsolationForest Anomaly Detection Benchmark
    t2 = time.perf_counter()
    ml_result = detect_anomalies_from_csv_bytes(csv_bytes, contamination=0.02, max_anomalies=50)
    ml_latency = time.perf_counter() - t2

    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    peak_mb = peak_bytes / (1024 * 1024)

    print("\n" + "=" * 68)
    print("         DATASENTINEL 50,000-ROW BENCHMARK REPORT")
    print("=" * 68)
    print(f"{'Dataset Size':<32} | {size_mb:>10.2f} MB ({NUM_ROWS:,} rows)")
    print(f"{'Core Audit Latency':<32} | {audit_latency:>10.3f} s")
    print(f"{'Core Audit Throughput':<32} | {audit_throughput:>10,.0f} rows/sec")
    print(f"{'Remediation Split Latency':<32} | {remediation_latency:>10.3f} s")
    print(f"{'ML IsolationForest Latency':<32} | {ml_latency:>10.3f} s")
    print(f"{'Peak Traced Memory':<32} | {peak_mb:>10.2f} MB")
    print("-" * 68)
    print(
        f"Audit Score: {report.scores.overall:.1f}/100 | "
        f"Clean: {remediation.clean_rows_count:,} | "
        f"Quarantined: {remediation.quarantined_rows_count:,} | "
        f"ML Outliers: {ml_result['anomalies_detected']:,}"
    )
    print("=" * 68)


if __name__ == "__main__":
    main()
