"""Local Streamlit dashboard for the Zippto Night Owl analysis."""

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
IST = timezone(timedelta(hours=5, minutes=30))
LAUNCH_DATE = datetime(2026, 9, 28, tzinfo=IST).date()


def read_csv(file_path):
    """Read a CSV file into a list of row dictionaries."""
    with file_path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def parse_raw_time(text):
    """Convert timestamp text to a timezone-aware IST datetime."""
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        return value.replace(tzinfo=IST)
    return value.astimezone(IST)


@st.cache_data
def load_dashboard_data():
    """Load local case data and prepare one analysis row per delivered order."""
    orders = read_csv(PROCESSED_DIR / "delivered_orders_clean.csv")
    refunds = read_csv(PROCESSED_DIR / "refunds_clean.csv")
    assignments = read_csv(RAW_DIR / "experiment_assignment.csv")
    rider_rows = read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    stores = read_csv(RAW_DIR / "stores.csv")
    with (RAW_DIR / "cost_sheet.json").open("r", encoding="utf-8-sig") as file:
        cost_sheet = json.load(file)

    assignment_by_customer = {}
    for row in assignments:
        assignment_by_customer[row["customer_id"]] = row["experiment_group"]

    refund_by_order = {}
    for row in refunds:
        order_id = row["refund_of_order_id"]
        refund_by_order[order_id] = refund_by_order.get(order_id, 0.0) + float(row["gmv"])

    rider_cost_by_hour = {}
    for row in rider_rows:
        rider_cost_by_hour[int(row["hour"])] = float(row["rider_cost_per_order"])

    # Determine the full store-cost window from the latest local raw date.
    last_date = None
    for row in read_csv(RAW_DIR / "orders.csv"):
        local_date = parse_raw_time(row["created_at"]).date()
        if last_date is None or local_date > last_date:
            last_date = local_date
    night_count = (last_date - LAUNCH_DATE).days + 1

    night_stores_by_city = {}
    for store in stores:
        if store["night_enabled"].strip().lower() == "true":
            city = store["city"].strip()
            night_stores_by_city[city] = night_stores_by_city.get(city, 0) + 1

    # Prepare analysis rows and count night orders per city for fixed-cost allocation.
    dashboard_rows = []
    night_orders_by_city = {}
    for row in orders:
        order_time = datetime.fromisoformat(row["created_at_ist"])
        if order_time.date() < LAUNCH_DATE:
            continue
        city = row["city"]
        is_night = order_time.hour < 4
        if is_night:
            night_orders_by_city[city] = night_orders_by_city.get(city, 0) + 1
        dashboard_rows.append({
            "order_id": row["order_id"],
            "customer_id": row["customer_id"],
            "store_id": row["store_id"],
            "city": city,
            "order_time_ist": order_time,
            "week": (order_time.date() - LAUNCH_DATE).days // 7 + 1,
            "hour": order_time.hour,
            "is_night": is_night,
            "group": assignment_by_customer.get(row["customer_id"], "unassigned"),
            "gmv": float(row["gmv"]),
            "refund_gmv": refund_by_order.get(row["order_id"], 0.0),
            "discount": float(row["discount"] or 0),
            "delivery_fee": float(row["delivery_fee"] or 0),
            "on_time": float(row["delivered_minutes"]) <= float(row["promised_minutes"]),
        })

    # Allocate each city's entire fixed store-night cost across its night orders.
    for row in dashboard_rows:
        if row["hour"] < 4:
            store_cost = night_stores_by_city[row["city"]] * night_count * float(
                cost_sheet["night_store_cost_per_store_per_night_inr"]
            )
            order_count = night_orders_by_city[row["city"]]
            night_store_cost_per_order = store_cost / order_count if order_count else 0.0
        else:
            night_store_cost_per_order = 0.0

        goods_margin = float(cost_sheet["gross_margin_on_goods"]) * (
            row["gmv"] - row["discount"] + row["refund_gmv"]
        )
        rider_cost = rider_cost_by_hour[row["hour"]]
        row["contribution_margin"] = (
            goods_margin + row["delivery_fee"] - rider_cost
            - float(cost_sheet["packaging_cost_per_order"])
            - night_store_cost_per_order
        )
        if row["hour"] < 4:
            row["hour_band"] = "Night (00-03)"
        elif row["hour"] < 12:
            row["hour_band"] = "Morning (04-11)"
        elif row["hour"] < 17:
            row["hour_band"] = "Afternoon (12-16)"
        else:
            row["hour_band"] = "Evening (17-23)"

    return dashboard_rows


st.set_page_config(page_title="Zippto Night Owl", layout="wide")
st.title("Zippto Night Owl — unit economics and experiment")
st.caption("All timestamps are IST. The dashboard uses cleaned, delivered orders since 2026-09-28.")

try:
    all_rows = load_dashboard_data()
except FileNotFoundError as error:
    st.error("Required local data file is missing: " + str(error))
    st.info("Place the supplied files in data/raw/ and run all cells in notebooks/clean_data.ipynb first.")
    st.stop()

cities = sorted(set(row["city"] for row in all_rows))
bands = ["Night (00-03)", "Morning (04-11)", "Afternoon (12-16)", "Evening (17-23)"]
weeks = sorted(set(row["week"] for row in all_rows))
groups = sorted(set(row["group"] for row in all_rows))

st.sidebar.header("Filters")
selected_cities = st.sidebar.multiselect("City", cities, default=cities)
selected_bands = st.sidebar.multiselect("Hour band", bands, default=bands)
selected_weeks = st.sidebar.multiselect("Week since launch", weeks, default=weeks)
selected_groups = st.sidebar.multiselect("Experiment group", groups, default=groups)

filtered_rows = []
for row in all_rows:
    if row["city"] not in selected_cities:
        continue
    if row["hour_band"] not in selected_bands:
        continue
    if row["week"] not in selected_weeks:
        continue
    if row["group"] not in selected_groups:
        continue
    filtered_rows.append(row)

if not filtered_rows:
    st.warning("No orders match these filters.")
    st.stop()

summary_tab, drilldown_tab, ask_tab = st.tabs(["Summary", "Drill-down", "Ask the data"])

with summary_tab:
    order_count = len(filtered_rows)
    gmv_total = sum(row["gmv"] for row in filtered_rows)
    margin_total = sum(row["contribution_margin"] for row in filtered_rows)
    buyers = {}
    for row in filtered_rows:
        buyers[row["customer_id"]] = buyers.get(row["customer_id"], 0) + 1
    repeat_rate = sum(1 for count in buyers.values() if count >= 2) / len(buyers) * 100
    on_time_rate = sum(1 for row in filtered_rows if row["on_time"]) / order_count * 100

    # Keep the currency values complete and give each card enough width to show them.
    st.markdown(
        """
        <style>
        div[data-testid="stMetricValue"] { font-size: 1.8rem !important; }
        div[data-testid="stMetricValue"] > div {
            white-space: normal !important;
            text-overflow: clip !important;
            overflow: visible !important;
            overflow-wrap: anywhere !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    first_metric_row = st.columns(3)
    first_metric_row[0].metric("Delivered orders", f"{order_count:,}")
    first_metric_row[1].metric("GMV (INR)", f"{gmv_total:,.2f}")
    first_metric_row[2].metric("AOV (INR)", f"{gmv_total / order_count:,.2f}")

    second_metric_row = st.columns(3)
    second_metric_row[0].metric("Margin / order (INR)", f"{margin_total / order_count:,.2f}")
    second_metric_row[1].metric("Repeat rate", f"{repeat_rate:.1f}%")
    second_metric_row[2].metric("On-time delivery", f"{on_time_rate:.1f}%")

    city_totals = {}
    band_totals = {}
    for row in filtered_rows:
        city_totals[row["city"]] = city_totals.get(row["city"], 0.0) + row["gmv"] + row["refund_gmv"]
        band_totals[row["hour_band"]] = band_totals.get(row["hour_band"], 0) + 1

    left, right = st.columns(2)
    with left:
        st.subheader("Net GMV by city")
        chart_rows = [{"city": city, "net_gmv_inr": value} for city, value in sorted(city_totals.items())]
        st.bar_chart(chart_rows, x="city", y="net_gmv_inr")
    with right:
        st.subheader("Orders by hour band")
        chart_rows = [{"hour_band": band, "orders": band_totals.get(band, 0)} for band in bands]
        st.bar_chart(chart_rows, x="hour_band", y="orders")

with drilldown_tab:
    st.subheader("Explore the hierarchy")
    st.caption("Follow City → Hour band → Week → Order detail. Choose a parent level to reveal the next level, with the current dashboard filters applied.")

    drill_metric = st.selectbox(
        "Measure to explore",
        ["Delivered orders", "Net GMV", "AOV", "Margin per order", "On-time %"],
        key="drill_measure",
    )

    def build_level_summary(rows, group_field, group_order=None):
        """Calculate weighted totals for one level of the drill hierarchy."""
        groups_at_level = {}
        for row in rows:
            group_name = row[group_field]
            if group_name not in groups_at_level:
                groups_at_level[group_name] = {
                    "orders": 0,
                    "gmv": 0.0,
                    "net_gmv": 0.0,
                    "margin": 0.0,
                    "on_time_orders": 0,
                }
            totals = groups_at_level[group_name]
            totals["orders"] += 1
            totals["gmv"] += row["gmv"]
            totals["net_gmv"] += row["gmv"] + row["refund_gmv"]
            totals["margin"] += row["contribution_margin"]
            totals["on_time_orders"] += int(row["on_time"])

        group_names = list(groups_at_level)
        if group_order is not None:
            order_lookup = {value: position for position, value in enumerate(group_order)}
            group_names.sort(key=lambda value: order_lookup.get(value, len(order_lookup)))
        else:
            group_names.sort(key=lambda value: str(value))

        metric_field = {
            "Delivered orders": "orders",
            "Net GMV": "net_gmv",
            "AOV": "aov",
            "Margin per order": "margin_per_order",
            "On-time %": "on_time_pct",
        }[drill_metric]

        chart_rows = []
        for group_name in group_names:
            totals = groups_at_level[group_name]
            if metric_field == "orders":
                metric_value = totals["orders"]
            elif metric_field == "net_gmv":
                metric_value = totals["net_gmv"]
            elif metric_field == "aov":
                metric_value = totals["gmv"] / totals["orders"]
            elif metric_field == "margin_per_order":
                metric_value = totals["margin"] / totals["orders"]
            else:
                metric_value = totals["on_time_orders"] / totals["orders"] * 100
            chart_rows.append({str(group_field): str(group_name), metric_field: metric_value})
        return chart_rows, metric_field

    available_cities = sorted({row["city"] for row in filtered_rows})
    selected_city = st.selectbox(
        "City level",
        ["All cities"] + available_cities,
        key="drill_city",
    )

    if selected_city == "All cities":
        chart_rows, metric_field = build_level_summary(filtered_rows, "city")
        st.markdown("**Current level: City** · Choose a city above to drill into its hour bands.")
        st.bar_chart(chart_rows, x="city", y=metric_field)
    else:
        city_rows = [row for row in filtered_rows if row["city"] == selected_city]
        st.markdown(f"**Path:** All cities → **{selected_city}**")
        chart_rows, metric_field = build_level_summary(city_rows, "hour_band", bands)
        st.markdown("**Current level: Hour band** · Choose an hour band to drill into weeks.")
        st.bar_chart(chart_rows, x="hour_band", y=metric_field)

        available_bands = [band for band in bands if any(row["hour_band"] == band for row in city_rows)]
        selected_band = st.selectbox(
            "Hour-band level",
            ["All hour bands"] + available_bands,
            key="drill_band",
        )
        if selected_band != "All hour bands":
            band_rows = [row for row in city_rows if row["hour_band"] == selected_band]
            available_weeks = sorted({row["week"] for row in band_rows})
            chart_rows, metric_field = build_level_summary(band_rows, "week", available_weeks)
            st.markdown(f"**Path:** All cities → {selected_city} → **{selected_band}**")
            st.markdown("**Current level: Week** · Choose a week to see its orders.")
            st.bar_chart(chart_rows, x="week", y=metric_field)

            selected_week = st.selectbox(
                "Week level",
                ["All weeks"] + available_weeks,
                format_func=lambda value: value if isinstance(value, str) else f"Week {value}",
                key="drill_week",
            )
            if selected_week != "All weeks":
                detail_rows = [row for row in band_rows if row["week"] == selected_week]
                st.markdown(f"**Path:** All cities → {selected_city} → {selected_band} → **Week {selected_week}**")
                st.markdown("**Order detail**")
                st.caption("This is the final drill-through detail after selecting City, Hour band, and Week.")
                st.dataframe(
                    [
                        {
                            "order_id": row["order_id"],
                            "customer_id": row["customer_id"],
                            "store_id": row["store_id"],
                            "order_time_ist": row["order_time_ist"].isoformat(),
                            "experiment_group": row["group"],
                            "gmv_inr": row["gmv"],
                            "refund_gmv_inr": row["refund_gmv"],
                            "margin_inr": round(row["contribution_margin"], 2),
                            "on_time": row["on_time"],
                        }
                        for row in detail_rows
                    ],
                    use_container_width=True,
                )

# The chat answers a small set of supported business questions from project outputs.
# It is intentionally rule-based so it works without an API key or external service.
def read_optional_result(relative_path):
    """Read an analysis result table from outputs/ when it is available."""
    file_path = PROJECT_ROOT / "outputs" / relative_path
    if not file_path.exists():
        return []
    return read_csv(file_path)


def answer_data_question(question, rows):
    """Return a plain-language answer using the current dashboard slice or saved results."""
    query = question.lower().strip()

    # This comparison is descriptive: night users are defined by whether they placed
    # at least one night order during the launch period.
    if ("night user" in query or "night users" in query) and ("day" in query or "daytime" in query):
        summary = read_optional_result("bonus_night_analysis_summary.csv")
        metrics = {row["metric"]: row["value"] for row in summary}
        return (
            "Descriptively, night users did not order more during the day: they placed "
            f"{metrics.get('night_users_day_orders_per_user', 'N/A')} day orders per user, "
            f"versus {metrics.get('no_night_users_day_orders_per_user', 'N/A')} for users with no night order. "
            f"Day-order buyer share was {metrics.get('night_users_day_order_share_percent', 'N/A')}% vs "
            f"{metrics.get('no_night_users_day_order_share_percent', 'N/A')}%. This is observational, not causal."
        )

    if "forecast" in query or ("next" in query and "week" in query):
        summary = read_optional_result("bonus_night_analysis_summary.csv")
        metrics = {row["metric"]: row["value"] for row in summary}
        return (
            f"The simple baseline forecast is {metrics.get('night_orders_forecast_per_week', 'N/A')} night orders per week, "
            f"or {metrics.get('night_orders_forecast_next_4_weeks', 'N/A')} over four weeks. "
            "It repeats the average from launch weeks 5–8; it does not model trend, seasonality, promotions, or uncertainty."
        )

    if ("free delivery" in query or "experiment" in query or "treatment" in query or "control" in query) and "daytime" not in query and "halo" not in query:
        answers = read_optional_result("answer_table.csv")
        experiment = next((row for row in answers if row.get("question") == "12"), None)
        if experiment:
            return (
                f"The main experiment result is {experiment['answer']} night orders per assigned user, "
                "with a +14.85% lift for free delivery. The experiment notebook reports the confidence interval and p-value. "
                "Ask specifically about daytime outcomes for the separate descriptive daytime comparison."
            )
        return "Open notebooks/03_experiment_readout.ipynb for the randomized free-delivery comparison and uncertainty estimates."

    if "daytime" in query or ("day" in query and ("free" in query or "halo" in query)):
        result = read_optional_result("bonus_decision_questions/q1_day_effect.csv")
        if len(result) == 2:
            free = next(row for row in result if row["group"] == "free_delivery")
            control = next(row for row in result if row["group"] == "control")
            delta = float(free["day_orders_per_assigned_user"]) - float(control["day_orders_per_assigned_user"])
            return (
                f"For the randomized assignment groups, daytime orders per assigned user were "
                f"{float(free['day_orders_per_assigned_user']):.3f} (free delivery) vs "
                f"{float(control['day_orders_per_assigned_user']):.3f} (control), a difference of {delta:+.3f}. "
                "This daytime difference has not been significance-tested in the bonus analysis."
            )

    if "basket" in query or "larger order" in query or "larger basket" in query:
        result = read_optional_result("bonus_decision_questions/q4_night_basket_quartiles.csv")
        if result:
            top = [row for row in result if "highest" in row["basket_quartile"]]
            detail = "; ".join(
                f"{row['city']} INR {float(row['margin_per_order_after_store_cost_inr']):.2f}/order"
                for row in top
            )
            return "Highest-GMV night quartile contribution after allocated store cost: " + detail + ". This is an association, not a tested threshold effect."

    if "late" in query or "refund" in query or "repeat" in query and "service" in query:
        result = read_optional_result("bonus_decision_questions/q5_quality_repeat_association.csv")
        if result:
            detail = "; ".join(
                f"{row['exposure']}, {row['group'].lower()}: {row['night_repeat_rate_pct']}%"
                for row in result
            )
            return "Observed night repeat rates: " + detail + ". These are not causal; frequent customers have more opportunity to experience a late order or refund."

    if "break even" in query or "breakeven" in query:
        result = read_optional_result("bonus_decision_questions/q2_city_breakeven.csv")
        if result:
            detail = "; ".join(
                f"{row['city']}: {int(row['night_orders_observed']):,} observed vs {int(row['breakeven_orders_estimate']):,} estimated needed"
                for row in result
            )
            return "Static night volume comparison: " + detail + ". This assumes unit contribution and fixed costs stay unchanged; it is not a forecast."

    if "city" in query or "worst" in query or "profit" in query or "margin" in query:
        city_totals = {}
        for row in rows:
            if row["is_night"]:
                city = row["city"]
                city_totals.setdefault(city, []).append(row["contribution_margin"])
        if city_totals:
            averages = {city: sum(values) / len(values) for city, values in city_totals.items()}
            worst_city = min(averages, key=averages.get)
            detail = "; ".join(f"{city}: INR {value:.2f}/night order" for city, value in sorted(averages.items()))
            return f"Night contribution margin for the current dashboard filters — {detail}. Lowest is {worst_city}."

    if any(word in query for word in ["orders", "gmv", "aov", "on-time", "ontime", "repeat rate"]):
        order_count = len(rows)
        if not order_count:
            return "There are no orders in the current dashboard filter selection."
        gmv = sum(row["gmv"] for row in rows)
        margin = sum(row["contribution_margin"] for row in rows)
        return (
            f"For the current dashboard filters: {order_count:,} delivered orders, GMV INR {gmv:,.2f}, "
            f"AOV INR {gmv / order_count:,.2f}, and contribution margin INR {margin / order_count:,.2f} per order."
        )

    return (
        "I can answer questions about current filtered KPIs, night margin by city, the free-delivery experiment, "
        "daytime-order comparisons, the four-week forecast, basket quartiles, break-even volume, and late/refund repeat rates."
    )


with ask_tab:
    st.subheader("Ask the data")
    st.caption("Rule-based answers from the project analysis tables; no external AI service or API key is used. KPI answers use the dashboard filters above.")

    if "zippto_chat" not in st.session_state:
        st.session_state.zippto_chat = [{
            "role": "assistant",
            "content": "Ask about the dashboard metrics or bonus analyses. For example: ‘Do night users order more during the day?’ or ‘What is the four-week forecast?’"
        }]

    user_question = st.chat_input("Ask a question about the Zippto analysis")
    if user_question:
        st.session_state.zippto_chat.append({"role": "user", "content": user_question})
        answer = answer_data_question(user_question, filtered_rows)
        st.session_state.zippto_chat.append({"role": "assistant", "content": answer})

    for message in st.session_state.zippto_chat:
        with st.chat_message(message["role"]):
            st.write(message["content"])
