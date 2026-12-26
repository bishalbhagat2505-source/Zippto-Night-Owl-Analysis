"""Create compact CSV tables for the Zippto Data Studio report.

The main orders file keeps one row per cleaned delivered order. Two small
experiment files keep assigned users with zero orders in the denominator.
"""

import csv
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_DIR = PROJECT_ROOT / "outputs" / "powerbi_data"
OUTPUT_DIR = PROJECT_ROOT / "outputs" / "lookerstudio_data"

ORDER_COLUMNS = [
    "order_id", "customer_id", "store_id", "city", "order_time_ist",
    "order_date", "hour_ist", "hour_band", "is_night", "data_week",
    "launch_week", "since_launch", "experiment_group", "gmv", "discount",
    "delivery_fee", "refund_gmv", "net_gmv", "net_revenue", "rider_cost",
    "packaging_cost", "night_store_cost_allocated", "contribution_margin",
    "promised_minutes", "delivered_minutes", "on_time",
]


def read_csv(path):
    """Read a CSV file into a list of dictionaries."""
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def write_csv(path, fieldnames, rows):
    """Write dictionaries to a CSV file with a fixed column order."""
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def blank_user(customer):
    """Start a user record, including users who never ordered."""
    return {
        "customer_id": customer["customer_id"],
        "city": customer["city"],
        "experiment_group": customer["experiment_group"],
        "assigned_at": customer["assigned_at"],
        "delivered_orders": 0,
        "night_orders": 0,
        "day_orders": 0,
        "gmv_inr": 0.0,
        "net_gmv_inr": 0.0,
        "contribution_margin_inr": 0.0,
    }


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Keep the order detail table compact while retaining every dashboard field.
    orders_path = INPUT_DIR / "FactOrders.csv"
    order_rows = read_csv(orders_path)
    compact_orders = [{column: row[column] for column in ORDER_COLUMNS} for row in order_rows]
    write_csv(OUTPUT_DIR / "Orders.csv", ORDER_COLUMNS, compact_orders)

    # Start from the full assignment list so zero-order users remain included.
    assigned_users = read_csv(INPUT_DIR / "DimUsers.csv")
    users = {row["customer_id"]: blank_user(row) for row in assigned_users}
    assignment_count = {}
    weekly = {}
    for user in assigned_users:
        group = user["experiment_group"]
        assignment_count[group] = assignment_count.get(group, 0) + 1

    # Add since-launch order outcomes to the matching user and group/week.
    for order in order_rows:
        if order["since_launch"].lower() != "true":
            continue
        group = order["experiment_group"]
        if group not in ("free_delivery", "control"):
            continue

        user = users.get(order["customer_id"])
        if user is None:
            continue

        is_night = order["is_night"].lower() == "true"
        gmv = float(order["gmv"] or 0)
        net_gmv = float(order["net_gmv"] or 0)
        margin = float(order["contribution_margin"] or 0)

        user["delivered_orders"] += 1
        user["night_orders"] += int(is_night)
        user["day_orders"] += int(not is_night)
        user["gmv_inr"] += gmv
        user["net_gmv_inr"] += net_gmv
        user["contribution_margin_inr"] += margin

        week = int(order["launch_week"])
        key = (group, week)
        if key not in weekly:
            weekly[key] = {
                "experiment_group": group,
                "launch_week": week,
                "assigned_users": assignment_count[group],
                "delivered_orders": 0,
                "buyers": set(),
                "night_orders": 0,
                "gross_gmv_inr": 0.0,
                "contribution_margin_inr": 0.0,
            }
        summary = weekly[key]
        summary["delivered_orders"] += 1
        summary["buyers"].add(order["customer_id"])
        summary["night_orders"] += int(is_night)
        summary["gross_gmv_inr"] += gmv
        summary["contribution_margin_inr"] += margin

    # Round currency amounts and add readable per-assigned-user metrics.
    user_rows = []
    for user in users.values():
        user["gmv_inr"] = round(user["gmv_inr"], 2)
        user["net_gmv_inr"] = round(user["net_gmv_inr"], 2)
        user["contribution_margin_inr"] = round(user["contribution_margin_inr"], 2)
        user["buyer_flag"] = int(user["delivered_orders"] > 0)
        user["aov_inr"] = round(user["gmv_inr"] / user["delivered_orders"], 2) if user["delivered_orders"] else 0
        user_rows.append(user)

    user_columns = list(user_rows[0].keys())
    write_csv(OUTPUT_DIR / "ExperimentUsers.csv", user_columns, user_rows)

    weekly_rows = []
    for summary in weekly.values():
        buyers = len(summary["buyers"])
        order_count = summary["delivered_orders"]
        assigned = summary["assigned_users"]
        weekly_rows.append({
            "experiment_group": summary["experiment_group"],
            "launch_week": summary["launch_week"],
            "assigned_users": assigned,
            "delivered_orders": order_count,
            "buyers": buyers,
            "night_orders": summary["night_orders"],
            "night_orders_per_assigned_user": round(summary["night_orders"] / assigned, 6) if assigned else 0,
            "buyer_conversion_rate": round(buyers / assigned, 6) if assigned else 0,
            "gross_gmv_inr": round(summary["gross_gmv_inr"], 2),
            "aov_inr": round(summary["gross_gmv_inr"] / order_count, 2) if order_count else 0,
            "contribution_margin_inr": round(summary["contribution_margin_inr"], 2),
            "margin_per_assigned_user_inr": round(summary["contribution_margin_inr"] / assigned, 2) if assigned else 0,
        })

    weekly_columns = list(weekly_rows[0].keys())
    write_csv(OUTPUT_DIR / "ExperimentWeekly.csv", weekly_columns, weekly_rows)

    print("Data Studio files created in:", OUTPUT_DIR)
    print("Orders:", len(compact_orders), "rows")
    print("Experiment users:", len(user_rows), "rows (including users with zero orders)")
    print("Experiment weekly summaries:", len(weekly_rows), "rows")


if __name__ == "__main__":
    main()
