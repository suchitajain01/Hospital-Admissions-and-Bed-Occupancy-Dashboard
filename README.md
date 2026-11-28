# Hospital Admissions & Bed Occupancy Dashboard

An end-to-end healthcare operations analytics pipeline built with **Python**, **Oracle Database 21c XE**, and **Power BI**. The project cleans raw inpatient admission logs, models them into a Star Schema warehouse, computes daily bed utilization and Average Length of Stay (ALOS) metrics in SQL, and delivers an interactive executive dashboard to flag capacity bottlenecks.

---

## Architecture & Tech Stack

* **ETL & Data Quality (`python/data_cleaning.py`):** Python (`pandas`, `numpy`) pipeline that standardizes schema formatting, imputes/flags open stays (`Currently Admitted`), resolves invalid date sequences, detects overlapping patient admissions (`OVERLAP_FLAG`), and generates normalized Star Schema CSVs.
* **Data Warehouse & Analytical SQL (`sql/`):** Oracle Database 21c XE implementing a Star Schema (`FACT_ADMISSIONS` linked to `DIM_DEPARTMENT`, `DIM_PATIENT`, and `DIM_DATE`) with composite indexing and analytical views using window functions (`RANK()`).
* **Business Intelligence (`powerbi/hospital_occupancy.pbix`):** Interactive Power BI report featuring time-intelligence DAX measures for true daily bed occupancy, KPI cards, department slicers, and an 85% safe-capacity reference threshold.

---

## Star Schema Data Model

![Star Schema Architecture](docs/mermaid-diagram-2026-11-28-115004.png)

* **Fact Table (`FACT_ADMISSIONS`):** Grain is one row per inpatient admission (`ADMISSION_ID`), storing `ADMISSION_DATE`, `DISCHARGE_DATE`, `LOS_DAYS`, `STAY_STATUS`, `DIAGNOSIS`, and `OVERLAP_FLAG`.
* **Dimension Tables:**
  * `DIM_DEPARTMENT`: Department metadata (`DEPT_ID`, `DEPARTMENT_NAME`, `TOTAL_BEDS`, `TARGET_OCCUPANCY_PCT`).
  * `DIM_PATIENT`: Patient demographics (`PATIENT_ID`, `PATIENT_NAME`, `GENDER`, `AGE_GROUP`).
  * `DIM_DATE`: Calendar attributes (`DATE_KEY`, `YEAR_NUM`, `QUARTER_NUM`, `MONTH_NUM`, `MONTH_NAME`, `YEAR_MONTH`, `DAY_OF_WEEK`, `IS_WEEKEND`).

---

## Dashboard Preview

![Hospital Occupancy Dashboard](docs/powerbi_dashboard.png)

### Key DAX Measures & Visuals
* **KPI Cards:** Total Admissions, Average Length of Stay (ALOS), Bed Occupancy %, Currently Admitted, and Discharged Patients.
* **Monthly Admissions & Occupancy Trend:** Dual-axis line and clustered column chart tracking monthly admission volume against bed utilization %.
* **Department Occupancy vs. 85% Threshold:** Clustered bar chart comparing departmental bed occupancy against an 85% safe-capacity target line.
* **ALOS by Department & Peak-Load Days:** Breakdown of average inpatient stay duration by unit and a ranked table of peak occupancy dates.

---

## Repository Structure

```text
hospital-occupancy-dashboard/
├── data/
│   ├── raw_admissions.csv              # Original uncleaned inpatient records
│   └── cleaned/                        # Normalized dimension & fact CSVs
├── python/
│   └── data_cleaning.py                # ETL cleaning, validation & Star Schema export script
├── sql/
│   ├── 01_ddl.sql                      # Oracle 21c table definitions, constraints & indexes
│   ├── 02_load.sql                     # Row-count & referential integrity verification queries
│   └── 03_analysis_views.sql           # Analytical views for ALOS, daily occupancy & peak days
├── powerbi/
│   └── hospital_occupancy.pbix         # Interactive Power BI Desktop dashboard
├── docs/
│   ├── mermaid-diagram-2026-11-28-115004.png
│   ├── powerbi_dashboard.png
│   └── data_quality_and_insights.md    # Row-count reconciliation & operational findings
└── README.md
