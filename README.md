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
4. Run `python src/clean_data.py` to create local cleaned delivered orders and a cleaning audit in `data/processed/`.

Raw files are treated as read-only. Cleaning outputs are reproducible from the source data and code.
