> **Draft — pending user review; recommendation not final.**

# Zippto Night Owl — final analysis report

## Executive summary

Night delivery currently loses money after rider, packaging, and full night-store costs are included: average contribution margin is **−INR 25.62 per night order**, compared with **+INR 94.88 per day order**. The free-delivery group placed more night orders, but its night contribution margin per assigned user was lower. The broad offer should not continue without a targeted follow-up test.

## Data and cleaning

The supplied files contain 340,249 raw order rows over 16 weeks. The analysis uses delivered, non-test orders, standardizes cities, converts timestamps to IST, and preserves refunds separately.

| Issue | Raw evidence | Treatment and result |
|---|---:|---|
| Test orders | 917 rows | Excluded from both analysis outputs; 0 remain. |
| Repeated IDs | 3,702 extra rows in raw data | 3,461 repeated delivered rows and 123 repeated refund rows removed after consistency checks; 101 repeated cancelled rows and 17 test duplicates were already excluded by their status/test filters. No repeated IDs remain in either clean output. |
| City spellings | 13 labels; 102,359 rows changed | Aliases and whitespace/case variants mapped to 4 standard city names. |
| UTC timestamps | 102,224 raw rows | UTC-marked values converted to IST; unmarked app values treated as IST. Clean order and refund files carry normalized IST timestamps. |
| Refunds | 10,128 negative-GMV rows | Kept separately; 123 repeated refund records removed; 10,005 unique refunds link to cleaned delivered orders. |
| Cancelled rows | 8,793 raw rows | 8,762 non-test cancelled rows excluded from delivered-order analysis; test rows are counted under test exclusion. |

## Unit economics

The supplied model is goods margin rate × (GMV − discount + linked refund GMV) + delivery fee − rider cost by IST hour − packaging. Night store costs are INR 2,300 per enabled store per night. The cost window is 57 calendar nights, with 16 enabled stores (4 per city): **912 store-nights and INR 2,097,600 total fixed cost**, including 16 store-nights with no orders.

| Period | Orders | Contribution margin per order |
|---|---:|---:|
| Night (00:00–03:59 IST) | 29,343 | −INR 25.62 |
| Day | 144,383 | +INR 94.88 |

Hyderabad has the lowest night contribution margin at **−INR 56.49 per order**. City and hour-band detail is in `outputs/margin_by_city_hour_band.csv`.

## Experiment

The assignment file has 42,000 users assigned on 2026-09-28, with no duplicate assignments. Group sizes are 21,098 free-delivery and 20,902 control. City and signup-month shares are closely balanced (largest gaps 0.50 and 0.55 percentage points).

Free delivery produced 0.7467 night orders per assigned user versus 0.6501 for control: **+14.85%**. The absolute difference is +0.0966 night orders/user (95% CI +0.0670 to +0.1262; p < 0.001). Overall conversion difference is +0.04 percentage points (95% CI −0.55 to +0.63; p = 0.8909). Night conversion difference is +0.35 points (95% CI −0.43 to +1.14; p = 0.3773). Mean buyer-level AOV difference is +INR 2.38 (95% CI −INR 1.01 to +INR 5.76; p = 0.1691). Contribution margin per assigned user is INR 14.59 lower in treatment (95% CI −INR 20.73 to −INR 8.46; p < 0.001); night contribution margin is INR 19.57 lower (95% CI −INR 20.96 to −INR 18.19; p < 0.001).

The night-order advantage fades from about 36.5% in week 1 to essentially zero in week 8. Week 9 is partial and has no night orders. Weekly rates are descriptive; they are not individual weekly significance tests.

## Answers to the 12 business questions

The calculation notes are included in `outputs/answer_table.csv` and the reproducible code is in `notebooks/04_business_answers.ipynb`.

| # | Answer |
|---:|---|
| 1 | 316,981 cleaned delivered orders across all 16 weeks. |
| 2 | Net GMV: Bengaluru INR 32,123,771.74; Mumbai INR 29,164,027.49; Gurugram INR 17,017,372.66; Hyderabad INR 16,815,852.52. |
| 3 | 16.89% of since-launch orders are night orders. |
| 4 | Gross GMV AOV: night INR 475.08; day INR 575.30. |
| 5 | On time: night 80.31%; day 66.58%. |
| 6 | Contribution margin/order: night −INR 25.62; day +INR 94.88. |
| 7 | Hyderabad, −INR 56.49 per night order. |
| 8 | Night repeat rate: 85.72%. |
| 9 | Refunded GMV / gross GMV: night 2.72%; day 1.81%. |
| 10 | 3,702 repeated extra raw rows identified; see the status/test breakdown in Data and cleaning. |
| 11 | 102,224 raw rows have UTC-marked timestamps. |
| 12 | Night orders/user: free delivery 0.7467; control 0.6501; lift +14.85%. |

## Bonus analyses

Among users with a night order, 86.31% also placed a day order and they placed 3.439 day orders per user. Among users with no night order, 86.62% placed a day order and they placed 3.437 day orders per user. This descriptive comparison shows almost no difference and is not causal.

A simple baseline forecast uses the mean night orders from the last four complete launch weeks (weeks 5–8): 3,570 night orders per week, or **14,280 over the next four weeks** if that average continues. It has no trend, weather, promotion, holiday, or uncertainty adjustment.

## Additional bonus questions

Five extra analyses are documented with detailed evidence in `notebooks/07_additional_bonus_questions.ipynb`; the underlying result tables are in `outputs/bonus_decision_questions/`.

1. **Daytime halo from free delivery:** the free-delivery assignment group averaged 3.454 daytime orders per assigned user versus 3.421 for control, a descriptive difference of +0.033. Daytime buyer conversion was nearly identical (86.57% vs 86.53%). These additional daytime outcomes have not been significance-tested here, so the small gap is not evidence of a confirmed halo.
2. **Night break-even volume:** the static break-even estimate is 11,285 night orders in Bengaluru, 11,692 in Gurugram, 11,128 in Hyderabad, and 11,634 in Mumbai, versus observed counts of 10,070, 5,239, 5,061, and 8,973. Gurugram and Hyderabad need about 2.2 times current volume under unchanged unit economics and fixed costs. This is a scenario, not a forecast.
3. **Discount and fee components:** in the supplied accounting model, each rupee of delivery fee contributes one rupee before other cost items; each rupee of discount reduces modeled goods-margin dollars by INR 0.22 because the gross-margin rate is 22%. Night average fee is INR 11.33–11.89 and average discount impact is about INR 2.36–2.44 per order. These are model components, not estimates of demand response to changing fees or discounts.
4. **Basket-size opportunity:** the highest-GMV night-order quartile averages positive contribution after allocated store cost in each city: Bengaluru INR 59.70/order, Gurugram INR 10.12, Hyderabad INR 9.88, Mumbai INR 51.71. Lowest-quartile margins are negative in every city. This association does not show that a basket threshold will cause higher spend without harming conversion or frequency.
5. **Late/refund association with repeat:** customers with at least one late night delivery show a 93.85% 2+ night-order repeat rate, compared with 78.13% for those with none; customers with a night refund show 95.19%, compared with 84.16%. The higher rates are likely affected by order-frequency exposure and timing; they do not mean service failures cause loyalty or are harmless.

## CFO decision and risks

Do not continue blanket free delivery for night orders. Review night operations city by city and test targeted offers only where incremental contribution margin can support them. Review Hyderabad first. Key risks: AOV is conditional on purchase; the weekly novelty view is descriptive; inference uses normal-approximation intervals; refunds reduce goods margin using the supplied 22% rate; and the fixed-cost window includes 57 calendar nights.

## AI judgment

AI helped explain Python concepts and draft code. The first cleaner incorrectly omitted refund rows; this was caught by comparing the output to the brief, corrected by retaining refunds in a separate linked file, and verified by rerunning the audit. All final findings are from rerun outputs.
