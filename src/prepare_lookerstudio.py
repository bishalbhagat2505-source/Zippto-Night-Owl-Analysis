"""Prepare CSV sources for the Zippto Looker Studio dashboard.

Reads cleaned delivered orders and the original assignment/cost files.
No Power BI export is needed.
"""
import csv
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "processed"
OUT = ROOT / "outputs" / "lookerstudio_data"
IST = timezone(timedelta(hours=5, minutes=30))
LAUNCH_DATE = date(2026, 9, 28)

ORDER_COLUMNS = [
    "order_id", "customer_id", "store_id", "city", "order_time_ist",
    "order_date", "hour_ist", "hour_band", "is_night", "data_week",
    "launch_week", "since_launch", "experiment_group", "gmv", "discount",
    "delivery_fee", "refund_gmv", "net_gmv", "net_revenue", "rider_cost",
    "packaging_cost", "night_store_cost_allocated", "contribution_margin",
    "promised_minutes", "delivered_minutes", "on_time",
]


def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def write_csv(path, columns, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def as_number(value):
    return float(value) if value not in (None, "") else 0.0


def as_ist(value):
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=IST)
    return parsed.astimezone(IST)


def hour_band(hour):
    if hour < 4:
        return "Night (00-03)"
    if hour < 12:
        return "Morning (04-11)"
    if hour < 17:
        return "Afternoon (12-16)"
    return "Evening (17-23)"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    orders = read_csv(CLEAN / "delivered_orders_clean.csv")
    refunds = read_csv(CLEAN / "refunds_clean.csv")
    assignments = read_csv(RAW / "experiment_assignment.csv")
    customers = read_csv(RAW / "customers.csv")
    stores = read_csv(RAW / "stores.csv")
    rider_rows = read_csv(RAW / "cost_rider_by_hour.csv")
    with (RAW / "cost_sheet.json").open("r", encoding="utf-8-sig") as file:
        costs = json.load(file)

    rider_by_hour = {int(row["hour"]): as_number(row["rider_cost_per_order"]) for row in rider_rows}
    group_by_user = {row["customer_id"]: row["experiment_group"] for row in assignments}
    city_by_user = {row["customer_id"]: row["city"] for row in customers}

    refund_by_order = {}
    for row in refunds:
        order_id = row["refund_of_order_id"]
        refund_by_order[order_id] = refund_by_order.get(order_id, 0.0) + as_number(row["gmv"])

    # Find the end of the fixed night-store cost window from all raw timestamps.
    last_date = None
    with (RAW / "orders.csv").open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            local_date = as_ist(row["created_at"]).date()
            if last_date is None or local_date > last_date:
                last_date = local_date
    if last_date is None:
        raise ValueError("No dates were found in data/raw/orders.csv")
    calendar_nights = (last_date - LAUNCH_DATE).days + 1

    night_stores_by_city = {}
    for row in stores:
        if row["night_enabled"].strip().lower() == "true":
            city = row["city"].strip()
            night_stores_by_city[city] = night_stores_by_city.get(city, 0) + 1

    parsed_orders = []
    first_date = None
    night_orders_by_city = {}
    for row in orders:
        order_time = as_ist(row["created_at_ist"])
        local_date = order_time.date()
        parsed_orders.append((row, order_time))
        if first_date is None or local_date < first_date:
            first_date = local_date
        if local_date >= LAUNCH_DATE and order_time.hour < 4:
            city = row["city"]
            night_orders_by_city[city] = night_orders_by_city.get(city, 0) + 1
    if first_date is None:
        raise ValueError("The cleaned delivered order file is empty")

    # Build the main table: one row per cleaned delivered order.
    order_output = []
    for row, order_time in parsed_orders:
        local_date = order_time.date()
        hour = order_time.hour
        night = hour < 4
        since_launch = local_date >= LAUNCH_DATE
        city = row["city"]
        gmv = as_number(row["gmv"])
        discount = as_number(row["discount"])
        fee = as_number(row["delivery_fee"])
        refund = refund_by_order.get(row["order_id"], 0.0)
        rider = rider_by_hour[hour]
        if night and since_launch:
            city_cost = night_stores_by_city.get(city, 0) * calendar_nights * as_number(costs["night_store_cost_per_store_per_night_inr"])
            city_orders = night_orders_by_city.get(city, 0)
            store_cost = city_cost / city_orders if city_orders else 0.0
        else:
            store_cost = 0.0
        net_revenue = as_number(costs["gross_margin_on_goods"]) * (gmv - discount + refund) + fee
        margin = net_revenue - rider - as_number(costs["packaging_cost_per_order"]) - store_cost
        promised = as_number(row["promised_minutes"])
        delivered = as_number(row["delivered_minutes"])
        order_output.append({
            "order_id": row["order_id"],
            "customer_id": row["customer_id"],
            "store_id": row["store_id"],
            "city": city,
            "order_time_ist": order_time.isoformat(),
            "order_date": local_date.isoformat(),
            "hour_ist": hour,
            "hour_band": hour_band(hour),
            "is_night": night,
            "data_week": (local_date - first_date).days // 7 + 1,
            "launch_week": (local_date - LAUNCH_DATE).days // 7 + 1 if since_launch else "",
            "since_launch": since_launch,
            "experiment_group": group_by_user.get(row["customer_id"], "unassigned"),
            "gmv": round(gmv, 2),
            "discount": round(discount, 2),
            "delivery_fee": round(fee, 2),
            "refund_gmv": round(refund, 2),
            "net_gmv": round(gmv + refund, 2),
            "net_revenue": net_revenue,
            "rider_cost": round(rider, 2),
            "packaging_cost": round(as_number(costs["packaging_cost_per_order"]), 2),
            "night_store_cost_allocated": store_cost,
            "contribution_margin": margin,
            "promised_minutes": round(promised, 2),
            "delivered_minutes": round(delivered, 2),
            "on_time": delivered <= promised,
        })
    write_csv(OUT / "Orders.csv", ORDER_COLUMNS, order_output)

    # Keep every assigned user, including users who placed no orders.
    users = {}
    group_sizes = {}
    for row in assignments:
        user_id = row["customer_id"]
        group = row["experiment_group"]
        group_sizes[group] = group_sizes.get(group, 0) + 1
        users[user_id] = {
            "customer_id": user_id,
            "city": city_by_user.get(user_id, "Unknown"),
            "experiment_group": group,
            "assigned_at": row["assigned_at"],
            "delivered_orders": 0,
            "night_orders": 0,
            "day_orders": 0,
            "gmv_inr": 0.0,
            "net_gmv_inr": 0.0,
            "contribution_margin_inr": 0.0,
        }

    weekly = {}
    for row in order_output:
        if not row["since_launch"] or row["experiment_group"] not in ("free_delivery", "control"):
            continue
        user = users.get(row["customer_id"])
        if user is not None:
            user["delivered_orders"] += 1
            user["night_orders"] += int(row["is_night"])
            user["day_orders"] += int(not row["is_night"])
            user["gmv_inr"] += row["gmv"]
            user["net_gmv_inr"] += row["net_gmv"]
            user["contribution_margin_inr"] += row["contribution_margin"]

        key = (row["experiment_group"], int(row["launch_week"]))
        if key not in weekly:
            weekly[key] = {"orders": 0, "buyers": set(), "night_orders": 0, "gmv": 0.0, "net_gmv": 0.0, "margin": 0.0}
        item = weekly[key]
        item["orders"] += 1
        item["buyers"].add(row["customer_id"])
        item["night_orders"] += int(row["is_night"])
        item["gmv"] += row["gmv"]
        item["net_gmv"] += row["net_gmv"]
        item["margin"] += row["contribution_margin"]

    user_output = []
    for user in users.values():
        count = user["delivered_orders"]
        for field in ("gmv_inr", "net_gmv_inr", "contribution_margin_inr"):
            user[field] = round(user[field], 2)
        user["buyer_flag"] = int(count > 0)
        user["repeat_flag"] = int(count >= 2)
        user["night_repeat_flag"] = int(user["night_orders"] >= 2)
        user["aov_inr"] = round(user["gmv_inr"] / count, 2) if count else 0.0
        user_output.append(user)
    user_columns = list(user_output[0].keys())
    write_csv(OUT / "ExperimentUsers.csv", user_columns, user_output)

    # Weekly metrics show how the randomized-group difference changes over time.
    week_count = (last_date - LAUNCH_DATE).days // 7 + 1
    weekly_output = []
    for group in ("free_delivery", "control"):
        for week in range(1, week_count + 1):
            item = weekly.get((group, week), {"orders": 0, "buyers": set(), "night_orders": 0, "gmv": 0.0, "net_gmv": 0.0, "margin": 0.0})
            assigned = group_sizes.get(group, 0)
            count = item["orders"]
            buyer_count = len(item["buyers"])
            weekly_output.append({
                "experiment_group": group,
                "launch_week": week,
                "assigned_users": assigned,
                "delivered_orders": count,
                "buyers": buyer_count,
                "night_orders": item["night_orders"],
                "night_orders_per_assigned_user": round(item["night_orders"] / assigned, 6) if assigned else 0,
                "buyer_conversion_rate": round(buyer_count / assigned, 6) if assigned else 0,
                "gross_gmv_inr": round(item["gmv"], 2),
                "net_gmv_inr": round(item["net_gmv"], 2),
                "aov_inr": round(item["gmv"] / count, 2) if count else 0,
                "contribution_margin_inr": round(item["margin"], 2),
                "margin_per_assigned_user_inr": round(item["margin"] / assigned, 2) if assigned else 0,
            })
    write_csv(OUT / "ExperimentWeekly.csv", list(weekly_output[0].keys()), weekly_output)

    print("Created Looker Studio CSV files in:", OUT)
    print("Orders:", len(order_output), "rows")
    print("Experiment users:", len(user_output), "rows, including users with zero orders")
    print("Experiment weekly summaries:", len(weekly_output), "rows")


if __name__ == "__main__":
    main()
