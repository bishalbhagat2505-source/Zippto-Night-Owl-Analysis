# Zippto Night Owl analysis

A beginner-friendly analysis of Zippto's midnight delivery economics and free-delivery experiment.

## Project layout

- `data/raw/`: supplied case files, stored locally and ignored by Git.
- `data/processed/`: cleaned datasets, stored locally and ignored by Git.
- `notebooks/`: step-by-step data quality and analysis walkthrough.
- `src/`: reusable Python scripts for profiling and cleaning.
- `outputs/`: generated tables and charts.
- `reports/`: final report and walkthrough materials.

## Get the data

Download the case dataset from the link provided in the project brief and extract the supplied files into `data/raw/`. Do not commit the raw or processed CSV files to this public repository.

The notebook and scripts expect the source files, including `orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_sheet.json`, and `cost_rider_by_hour.csv`, to be in `data/raw/`.

## Current workflow

1. Open `notebooks/01_data_quality.ipynb` from this project folder.
2. Run notebook cells from top to bottom to inspect data issues and counts.
3. Run `python src/profile_data.py` for the initial command-line profile.
4. Run all cells in `notebooks/clean_data.ipynb` to create cleaned delivered orders, refunds, and a cleaning audit in `data/processed/`.

Raw files are treated as read-only. Cleaning outputs are reproducible from the source data and code.

## Run the analysis notebook and dashboard

Install the visualization/dashboard packages in the Python environment used by Jupyter:

```powershell
python -m pip install -r requirements.txt
```

Open `notebooks/05_case_solution.ipynb` for the consolidated case story and charts. The dashboard uses the same local source and processed data files:

```powershell
streamlit run app/dashboard.py
```

Run all cells in `notebooks/clean_data.ipynb` first if the processed files are missing.

The dashboard has three tabs: **Summary**, **Drill-down**, and **Ask the data**. The Drill-down tab follows the hierarchy **City → Hour band → Week → Order detail**; the City, hour-band, week, and experiment-group sidebar filters apply throughout. The Ask the data tab answers supported questions about filtered KPIs, city night margins, the free-delivery experiment, daytime-order comparisons, the four-week baseline forecast, basket quartiles, break-even volume, and late/refund repeat associations. It uses local project result tables and simple rule-based responses; it does not call an external AI service. The daytime comparison and four-week forecast are also explained in `notebooks/06_bonus_analysis.ipynb`.


## Prepare Looker Studio data

After running all cells in `notebooks/clean_data.ipynb`, run:

```powershell
python src/prepare_lookerstudio.py
```

This creates three local CSV sources in `outputs/lookerstudio_data/`:

- `Orders.csv`: one cleaned delivered order per row, with GMV, refunds, costs, contribution margin, IST time fields, and dashboard dimensions.
- `ExperimentUsers.csv`: all 42,000 assigned users, including users with zero orders, for experiment denominators and user-level metrics.
- `ExperimentWeekly.csv`: free-delivery and control results by launch week for the novelty-effect view.

Use `since_launch = True` as the default dashboard filter. These generated data exports are kept local and ignored by Git.
