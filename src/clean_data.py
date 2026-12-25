"""Clean delivered orders and preserve refund rows for later analysis."""

import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Find the project folders from this script's location.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = PROJECT_ROOT / "data" / "raw" / "orders.csv"
OUTPUT_FOLDER = PROJECT_ROOT / "data" / "processed"
CLEAN_FILE = OUTPUT_FOLDER / "delivered_orders_clean.csv"
REFUND_FILE = OUTPUT_FOLDER / "refunds_clean.csv"
AUDIT_FILE = OUTPUT_FOLDER / "cleaning_audit.csv"

# India Standard Time is five hours and thirty minutes ahead of UTC.
IST = timezone(timedelta(hours=5, minutes=30))

# Map all city spellings found in the raw file to the four standard names.
CITY_NAMES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def convert_to_ist(timestamp_text):
    """Convert a UTC-marked timestamp to IST; unmarked values are already IST."""
    # Convert the common Z suffix to an offset that Python can read.
    if timestamp_text.endswith("Z"):
        timestamp_text = timestamp_text[:-1] + "+00:00"

    timestamp = datetime.fromisoformat(timestamp_text)

    # If the timestamp has no timezone, treat it as local IST time.
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=IST)
    else:
        timestamp = timestamp.astimezone(IST)

    return timestamp.isoformat()


def clean_city(city_text):
    """Trim and standardize a city spelling using the mapping above."""
    city_key = city_text.strip().lower()
    return CITY_NAMES.get(city_key, city_text.strip().title())


def rows_match_after_standardizing(first_row, next_row):
    """Check duplicate rows after ignoring source and raw timestamp format."""
    for column_name in first_row:
        # These fields can differ when the same event came from two systems.
        # Their standardized city and IST timestamp are compared separately.
        if column_name == "source_system" or column_name == "created_at":
            continue
        if first_row[column_name] != next_row[column_name]:
            return False
    return True


def write_csv(file_path, rows, columns):
    """Write a list of dictionaries to a CSV file with chosen columns."""
    with file_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

    # Read the source file. We never write into data/raw/.
    with RAW_FILE.open("r", encoding="utf-8-sig", newline="") as file:
        raw_rows = list(csv.DictReader(file))

    # Count the raw rows for each status and the repeated IDs across all rows.
    status_counts = {}
    order_id_counts = {}
    status_order_id_counts = {}
    city_labels_before = set()
    city_rows_changed = 0
    utc_timestamp_rows = 0
    negative_gmv_rows = 0

    for row in raw_rows:
        status = row["status"].strip().upper()
        status_counts[status] = status_counts.get(status, 0) + 1

        order_id = row["order_id"]
        order_id_counts[order_id] = order_id_counts.get(order_id, 0) + 1
        if status not in status_order_id_counts:
            status_order_id_counts[status] = {}
        status_order_id_counts[status][order_id] = status_order_id_counts[status].get(order_id, 0) + 1

        city_labels_before.add(row["city"])
        if clean_city(row["city"]) != row["city"]:
            city_rows_changed += 1

        if row["created_at"].endswith("Z") or "+00:00" in row["created_at"]:
            utc_timestamp_rows += 1

        if float(row["gmv"] or 0) < 0:
            negative_gmv_rows += 1

    repeated_rows_all_statuses = 0
    for order_id in order_id_counts:
        if order_id_counts[order_id] > 1:
            repeated_rows_all_statuses += order_id_counts[order_id] - 1

    duplicate_extras_by_status = {}
    for status in status_order_id_counts:
        extra_rows = 0
        for order_id in status_order_id_counts[status]:
            count = status_order_id_counts[status][order_id]
            if count > 1:
                extra_rows += count - 1
        duplicate_extras_by_status[status] = extra_rows

    # Separate delivered orders and refund rows. Test rows are excluded from both.
    test_rows_removed = 0
    delivered_rows = []
    refund_rows = []
    cancelled_rows = 0
    other_non_delivered_rows = 0

    for row in raw_rows:
        status = row["status"].strip().upper()
        is_test = row["is_test"].strip().lower() == "true"

        if is_test:
            test_rows_removed += 1
            continue

        # Keep only positive delivered orders in the main order table.
        if status == "DELIVERED":
            if float(row["gmv"] or 0) <= 0:
                raise ValueError("A delivered order has zero or negative GMV; review this row.")
            delivered_rows.append(row)

        # Keep negative refund rows separately instead of dropping them.
        elif status == "REFUNDED":
            if float(row["gmv"] or 0) >= 0:
                raise ValueError("A refunded row has non-negative GMV; review this row.")
            refund_rows.append(row)

        elif status == "CANCELLED":
            cancelled_rows += 1
        else:
            other_non_delivered_rows += 1

    # Standardize city and timestamp fields before duplicate comparison.
    for row in delivered_rows:
        row["city"] = clean_city(row["city"])
        row["created_at_ist"] = convert_to_ist(row["created_at"])

    for row in refund_rows:
        row["city"] = clean_city(row["city"])
        row["created_at_ist"] = convert_to_ist(row["created_at"])
        # Refund IDs end in -R; remove that suffix to link to the original order.
        if row["order_id"].endswith("-R"):
            row["refund_of_order_id"] = row["order_id"][:-2]
        else:
            raise ValueError("A refund ID did not end in -R; review the refund link.")

    # Keep one delivered row per ID, after checking repeated rows agree.
    clean_orders = []
    first_order_by_id = {}
    duplicate_delivered_rows_removed = 0

    for row in delivered_rows:
        order_id = row["order_id"]
        if order_id not in first_order_by_id:
            first_order_by_id[order_id] = row
            clean_orders.append(row)
        else:
            if not rows_match_after_standardizing(first_order_by_id[order_id], row):
                raise ValueError("Conflicting delivered rows found for order " + order_id)
            duplicate_delivered_rows_removed += 1

    # Keep one refund row per refund ID, after the same consistency check.
    clean_refunds = []
    first_refund_by_id = {}
    duplicate_refund_rows_removed = 0

    for row in refund_rows:
        refund_id = row["order_id"]
        if refund_id not in first_refund_by_id:
            first_refund_by_id[refund_id] = row
            clean_refunds.append(row)
        else:
            if not rows_match_after_standardizing(first_refund_by_id[refund_id], row):
                raise ValueError("Conflicting refund rows found for refund " + refund_id)
            duplicate_refund_rows_removed += 1

    # Confirm every refund points to a retained delivered order.
    delivered_ids = set()
    for row in clean_orders:
        delivered_ids.add(row["order_id"])

    linked_refunds = 0
    unlinked_refunds = 0
    for row in clean_refunds:
        if row["refund_of_order_id"] in delivered_ids:
            linked_refunds += 1
        else:
            unlinked_refunds += 1

    if unlinked_refunds > 0:
        raise ValueError("Some refund rows do not match a cleaned delivered order.")

    # Count UTC-marked timestamps that remain in each analysis file.
    delivered_utc_rows = 0
    for row in clean_orders:
        if row["created_at"].endswith("Z") or "+00:00" in row["created_at"]:
            delivered_utc_rows += 1

    refund_utc_rows = 0
    for row in clean_refunds:
        if row["created_at"].endswith("Z") or "+00:00" in row["created_at"]:
            refund_utc_rows += 1

    # Write the clean delivered-order table and the separate refund table.
    order_columns = list(clean_orders[0].keys())
    refund_columns = list(clean_refunds[0].keys())
    write_csv(CLEAN_FILE, clean_orders, order_columns)
    write_csv(REFUND_FILE, clean_refunds, refund_columns)

    # Create an audit table with before/after counts and the applied fixes.
    audit_rows = [
        {"metric": "raw_order_rows", "value": len(raw_rows), "meaning": "Rows before any filtering"},
        {"metric": "delivered_rows_before_test_filter", "value": status_counts.get("DELIVERED", 0), "meaning": "Raw rows with DELIVERED status"},
        {"metric": "refund_rows_before_test_filter", "value": status_counts.get("REFUNDED", 0), "meaning": "Raw rows with REFUNDED status and expected negative GMV"},
        {"metric": "cancelled_rows_before_test_filter", "value": status_counts.get("CANCELLED", 0), "meaning": "Raw rows with CANCELLED status"},
        {"metric": "test_rows_removed", "value": test_rows_removed, "meaning": "Rows marked is_test=True; excluded from analysis"},
        {"metric": "raw_repeated_id_rows_all_statuses", "value": repeated_rows_all_statuses, "meaning": "Extra raw rows sharing an ID within their status group"},
        {"metric": "utc_timestamp_rows_raw", "value": utc_timestamp_rows, "meaning": "Raw rows with Z or +00:00 timestamp markers"},
        {"metric": "utc_timestamps_in_clean_delivered_orders", "value": delivered_utc_rows, "meaning": "UTC-marked delivered-order timestamps converted to IST"},
        {"metric": "utc_timestamps_in_clean_refunds", "value": refund_utc_rows, "meaning": "UTC-marked refund timestamps converted to IST"},
        {"metric": "distinct_city_labels_before", "value": len(city_labels_before), "meaning": "Different spellings/case/whitespace values in raw city column"},
        {"metric": "standard_city_labels_after", "value": len(set(CITY_NAMES.values())), "meaning": "Canonical city names used after standardization"},
        {"metric": "city_rows_standardized", "value": city_rows_changed, "meaning": "Raw rows whose city text changed to a canonical spelling"},
        {"metric": "negative_gmv_rows_raw", "value": negative_gmv_rows, "meaning": "Rows with GMV below zero; retained as refund records unless test"},
        {"metric": "cancelled_rows_excluded", "value": cancelled_rows, "meaning": "Non-test cancelled rows excluded from order/refund outputs"},
        {"metric": "other_non_delivered_rows_excluded", "value": other_non_delivered_rows, "meaning": "Non-test rows with another status excluded"},
        {"metric": "duplicate_delivered_rows_removed", "value": duplicate_delivered_rows_removed, "meaning": "Consistent repeated delivered rows removed after first per order ID"},
        {"metric": "clean_delivered_orders", "value": len(clean_orders), "meaning": "Rows written to delivered_orders_clean.csv"},
        {"metric": "duplicate_refund_rows_removed", "value": duplicate_refund_rows_removed, "meaning": "Consistent repeated refund records removed after first per refund ID"},
        {"metric": "duplicate_cancelled_rows_excluded", "value": duplicate_extras_by_status.get("CANCELLED", 0), "meaning": "Repeated cancelled rows; excluded because they were cancelled, not deduplicated into analysis outputs"},
        {"metric": "duplicate_test_rows_excluded", "value": repeated_rows_all_statuses - duplicate_extras_by_status.get("DELIVERED", 0) - duplicate_extras_by_status.get("REFUNDED", 0) - duplicate_extras_by_status.get("CANCELLED", 0), "meaning": "Repeated rows already excluded because their test flag was True"},
        {"metric": "duplicate_rows_deduplicated_in_outputs", "value": duplicate_delivered_rows_removed + duplicate_refund_rows_removed, "meaning": "Repeated delivered and refund rows explicitly deduplicated"},
        {"metric": "clean_refund_rows", "value": len(clean_refunds), "meaning": "Rows written to refunds_clean.csv"},
        {"metric": "refunds_linked_to_clean_orders", "value": linked_refunds, "meaning": "Refund rows whose base ID matched a cleaned delivered order"},
        {"metric": "refunds_unlinked", "value": unlinked_refunds, "meaning": "Refund rows with no matching cleaned delivered order; expected zero"},
    ]

    write_csv(AUDIT_FILE, audit_rows, ["metric", "value", "meaning"])

    print("Clean delivered orders:", len(clean_orders))
    print("Clean refund rows:", len(clean_refunds))
    print("Duplicate delivered rows removed:", duplicate_delivered_rows_removed)
    print("Duplicate refund rows removed:", duplicate_refund_rows_removed)
    print("Refunds linked to cleaned orders:", linked_refunds)
    print("City rows standardized:", city_rows_changed)
    print("UTC-stamped raw rows:", utc_timestamp_rows)
    print("Saved order file:", CLEAN_FILE)
    print("Saved refund file:", REFUND_FILE)
    print("Saved audit:", AUDIT_FILE)


if __name__ == "__main__":
    main()




