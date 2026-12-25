"""Profile supplied Zippto files without changing the raw source data."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

# Find the project folder from this script's location. The script is in src/,
# so parents[1] means "go up one folder" to the project root.
ROOT = Path(__file__).resolve().parents[1]
# Path's / operator joins folder and file names into a cross-platform path.
RAW = ROOT / "data" / "raw"


def profile_csv(filename: str) -> dict[str, object]:
    """Return basic counts and examples for one raw CSV file."""
    # Type hints: filename is text; returned dictionary keys are text and its
    # values may be different types (integers, lists, and dictionaries).
    path = RAW / filename

    # utf-8-sig accepts normal UTF-8 and UTF-8 files with a byte-order mark.
    # newline="" lets Python's CSV reader handle line endings correctly.
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        # DictReader makes each CSV row a dictionary keyed by its header names.
        reader = csv.DictReader(handle)
        # Save the column headers; use [] if the file has no header row.
        columns = reader.fieldnames or []
        # Read the data records into a list so we can count and inspect them.
        rows = list(reader)

    # Start a dictionary for this file's results: row count and column names.
    result: dict[str, object] = {"rows": len(rows), "columns": columns}

    # These extra checks apply specifically to the orders file.
    if filename == "orders.csv":
        # Counter counts the appearances of each value in the named column.
        result["status_counts"] = dict(Counter(row["status"] for row in rows))
        result["test_flag_counts"] = dict(Counter(row["is_test"] for row in rows))
        result["source_system_counts"] = dict(Counter(row["source_system"] for row in rows))
        result["city_counts"] = dict(Counter(row["city"] for row in rows))

        # Count extra rows beyond the first row for each order_id.
        result["duplicate_order_id_rows"] = len(rows) - len({row["order_id"] for row in rows})

        # In this dataset, a timestamp ending in Z or containing +00:00 is UTC.
        # sum() counts True as 1 and False as 0, giving the number of UTC rows.
        result["utc_timestamp_rows"] = sum(
            row["created_at"].endswith("Z") or "+00:00" in row["created_at"]
            for row in rows
        )

        # Look at the first 1,000 rows, keep distinct timestamp strings in their
        # original order, then show at most eight examples for format inspection.
        result["timestamp_examples"] = list(
            dict.fromkeys(row["created_at"] for row in rows[:1000])
        )[:8]

        # Count rows with negative GMV. Empty GMV is treated as zero; float()
        # converts CSV text to a number before we compare it with zero.
        result["refund_rows"] = sum(float(row["gmv"] or 0) < 0 for row in rows)

    return result


def main() -> None:
    # Profile the order table and the supporting customer, store, rider,
    # and experiment-assignment tables.
    for filename in (
        "orders.csv",
        "customers.csv",
        "stores.csv",
        "riders.csv",
        "experiment_assignment.csv",
    ):
        print(f"\n## {filename}")
        # Print each result using its name followed by its value.
        for key, value in profile_csv(filename).items():
            print(f"{key}: {value}")


# Run main() only when this file is executed directly, not when imported elsewhere.
if __name__ == "__main__":
    main()
