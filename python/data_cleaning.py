import csv
import os
import random
from datetime import datetime, timedelta

os.makedirs("../data/cleaned", exist_ok=True)
os.makedirs("../docs", exist_ok=True)


RAW_FILE = "../data/raw_admissions.csv"

with open(RAW_FILE, mode="r", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    raw_rows = list(reader)

raw_row_count = len(raw_rows)

dept_mapping = {
    "Diabetes": "General Medicine",
    "Hypertension": "Cardiology",
    "Asthma": "General Medicine",
    "Arthritis": "Orthopedics",
    "Obesity": "General Medicine",
    "Cancer": "ICU",
}

default_beds = {
    "General Medicine": 120,
    "Cardiology": 45,
    "Orthopedics": 50,
    "Pediatrics": 40,
    "ICU": 25,
    "Neurology": 30,
}

def parse_date(val):
    if not val or not val.strip():
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(val.strip()[:10], fmt).date()
        except ValueError:
            continue
    return None

patient_id_map = {}
next_pat_num = 1001
parsed_records = []
dropped_invalid_dates = 0

for idx, row in enumerate(raw_rows):
    adm_str = row.get("Date of Admission") or row.get("Admission_Date")
    dis_str = row.get("Discharge Date") or row.get("Discharge_Date")
    adm_date = parse_date(adm_str)
    dis_date = parse_date(dis_str)

    if adm_date is None or (dis_date is not None and dis_date < adm_date):
        dropped_invalid_dates += 1
        continue

    raw_name = (row.get("Name") or row.get("Patient_Name") or f"Patient {1001 + idx}").strip().title()
    if raw_name not in patient_id_map:
        patient_id_map[raw_name] = f"PAT-{next_pat_num}"
        next_pat_num += 1
    pat_id = row.get("Patient_ID") or patient_id_map[raw_name]
    adm_id = row.get("Admission_ID") or f"ADM-{10001 + idx}"

    diagnosis = (row.get("Medical Condition") or row.get("Diagnosis") or "General").strip()
    dept = (row.get("Department") or dept_mapping.get(diagnosis, "General Medicine")).strip()

    age_val = row.get("Age", "")
    try:
        age = int(float(age_val))
        if age <= 17:
            age_group = "Pediatric"
        elif age <= 35:
            age_group = "Young Adult"
        elif age <= 60:
            age_group = "Middle-Aged"
        else:
            age_group = "Senior"
    except ValueError:
        age_group = "Unknown"

    parsed_records.append({
        "ADMISSION_ID": adm_id,
        "PATIENT_ID": pat_id,
        "PATIENT_NAME": raw_name,
        "GENDER": (row.get("Gender") or "Unknown").strip(),
        "AGE_GROUP": age_group,
        "DEPARTMENT": dept,
        "ADMISSION_DATE": adm_date,
        "DISCHARGE_DATE": dis_date,
        "DIAGNOSIS": diagnosis,
    })

reporting_cutoff = max(
    max(r["ADMISSION_DATE"] for r in parsed_records),
    max(r["DISCHARGE_DATE"] for r in parsed_records if r["DISCHARGE_DATE"] is not None),
)

same_day_count = 0
missing_discharge_count = 0

for r in parsed_records:
    if r["DISCHARGE_DATE"] is None:
        r["STAY_STATUS"] = "Currently Admitted"
        missing_discharge_count += 1
        eff_dis = reporting_cutoff
    else:
        r["STAY_STATUS"] = "Discharged"
        eff_dis = r["DISCHARGE_DATE"]
        if r["DISCHARGE_DATE"] == r["ADMISSION_DATE"]:
            same_day_count += 1

    diff_days = (eff_dis - r["ADMISSION_DATE"]).days
    r["LOS_DAYS"] = 1.0 if diff_days == 0 else float(diff_days)
    r["EFFECTIVE_DISCHARGE"] = eff_dis

# Sort & check overlapping stays
parsed_records.sort(key=lambda x: (x["PATIENT_ID"], x["ADMISSION_DATE"], x["EFFECTIVE_DISCHARGE"]))
clean_records = []
overlap_records = []
prev_pat = None
prev_eff_dis = None

for r in parsed_records:
    if r["PATIENT_ID"] == prev_pat and r["ADMISSION_DATE"] < prev_eff_dis:
        r["OVERLAP_FLAG"] = "Y"
        overlap_records.append(r)
    else:
        r["OVERLAP_FLAG"] = "N"
        clean_records.append(r)
        prev_pat = r["PATIENT_ID"]
        prev_eff_dis = r["EFFECTIVE_DISCHARGE"]

# Build DIM_DEPARTMENT
unique_depts = sorted({r["DEPARTMENT"] for r in clean_records})
dept_id_map = {d: f"DEPT-{i+1:02d}" for i, d in enumerate(unique_depts)}

with open("../data/cleaned/dim_department.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["DEPT_ID", "DEPARTMENT_NAME", "TOTAL_BEDS", "TARGET_OCCUPANCY_PCT"])
    for d in unique_depts:
        w.writerow([dept_id_map[d], d, default_beds.get(d, 40), 85.00])

# Build DIM_PATIENT
seen_patients = {}
for r in clean_records:
    if r["PATIENT_ID"] not in seen_patients:
        seen_patients[r["PATIENT_ID"]] = [r["PATIENT_ID"], r["PATIENT_NAME"], r["GENDER"], r["AGE_GROUP"]]

with open("../data/cleaned/dim_patient.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["PATIENT_ID", "PATIENT_NAME", "GENDER", "AGE_GROUP"])
    w.writerows(seen_patients.values())

# Build DIM_DATE
min_date = min(r["ADMISSION_DATE"] for r in clean_records)
with open("../data/cleaned/dim_date.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["DATE_KEY", "YEAR_NUM", "QUARTER_NUM", "MONTH_NUM", "MONTH_NAME", "YEAR_MONTH", "DAY_OF_WEEK", "IS_WEEKEND"])
    curr = min_date
    while curr <= reporting_cutoff:
        q = (curr.month - 1) // 3 + 1
        w.writerow([
            curr.strftime("%Y-%m-%d"),
            curr.year,
            q,
            curr.month,
            curr.strftime("%B"),
            curr.strftime("%Y-%m"),
            curr.strftime("%A"),
            "Y" if curr.weekday() >= 5 else "N",
        ])
        curr += timedelta(days=1)

# Build FACT_ADMISSIONS
fact_rows = []
for r in clean_records:
    fact_rows.append([
        r["ADMISSION_ID"],
        r["PATIENT_ID"],
        r["PATIENT_NAME"],
        dept_id_map[r["DEPARTMENT"]],
        r["ADMISSION_DATE"].strftime("%Y-%m-%d"),
        r["DISCHARGE_DATE"].strftime("%Y-%m-%d") if r["DISCHARGE_DATE"] else "",
        r["STAY_STATUS"],
        r["LOS_DAYS"],
        r["DIAGNOSIS"],
        r["OVERLAP_FLAG"],
    ])

fact_headers = [
    "ADMISSION_ID", "PATIENT_ID", "PATIENT_NAME", "DEPT_ID",
    "ADMISSION_DATE", "DISCHARGE_DATE", "STAY_STATUS", "LOS_DAYS",
    "DIAGNOSIS", "OVERLAP_FLAG"
]

with open("../data/cleaned/fact_admissions.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(fact_headers)
    w.writerows(fact_rows)

# Export 20-Patient Verification Sample
random.seed(42)
sample_20 = random.sample(fact_rows, min(20, len(fact_rows)))
with open("docs/manual_verification_20_patients.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(fact_headers)
    w.writerows(sample_20)

print("=== DATA QUALITY & RECONCILIATION SUMMARY ===")
print(f"Raw Records Ingested         : {raw_row_count}")
print(f"Dropped (Invalid Dates)      : {dropped_invalid_dates}")
print(f"Same-Day Discharges (LOS=1.0): {same_day_count}")
print(f"Currently Admitted (Null Dis): {missing_discharge_count}")
print(f"Overlapping Stays Removed    : {len(overlap_records)}")
print(f"Final Clean Fact Records     : {len(fact_rows)}")
print(f"Reporting Cutoff Date        : {reporting_cutoff.strftime('%Y-%m-%d')}")
print("Files exported to data/cleaned/ and docs/ successfully.")