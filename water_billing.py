"""Reproducible NYCHA billing diagnostics. Python standard library only."""
import argparse
import csv
from collections import Counter
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "data/south_jamaica_ii.csv"
SOURCE = "https://data.cityofnewyork.us/d/66be-66yr"
MONTH = re.compile(r"\d{4}-(?:0[1-9]|1[0-2])\Z")
REQUIRED = (
    "development_name", "tds", "revenue_month", "umis_bill_id",
    "meter_number", "current_charges", "consumption_hcf", "days",
    "estimated", "rate_class",
)

def decimal(value):
    try:
        number = Decimal(value)
        return number if number.is_finite() else None
    except (InvalidOperation, TypeError):
        return None

def real(value):
    number = decimal(value)
    return float(number) if number is not None else None

def cents(value):
    number = decimal(value)
    if number is None or number * 100 != (number * 100).to_integral_value():
        return None
    return int(number * 100)

def normalize_name(s):
    return " ".join(s.upper().split())

def import_csv(path):
    cx = sqlite3.connect(":memory:")
    cx.row_factory = sqlite3.Row
    cx.execute("""CREATE TABLE bills (
        development TEXT, tds TEXT, revenue_month TEXT, bill_id TEXT,
        meter TEXT, sewer INTEGER, charge_cents INTEGER, hcf REAL,
        days REAL, estimated TEXT, rate_class TEXT
    )""")
    cx.execute("CREATE INDEX bill_lookup ON bills (tds, revenue_month)")
    audit = Counter()
    seen = set()
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = set(REQUIRED) - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"Missing NYC API columns: {', '.join(sorted(missing))}")
        for raw in reader:
            audit["input_rows"] += 1
            full_row = tuple(raw.get(k) for k in reader.fieldnames)
            if full_row in seen:
                audit["exact_duplicates_removed"] += 1
                continue
            seen.add(full_row)
            name, tds, month, bill, meter, charge, hcf, days, est, rate = (
                (raw.get(k) or "").strip() for k in REQUIRED
            )
            meter = meter.upper()
            sewer = meter.endswith("-SEWER")
            meter = meter.removesuffix("-SEWER")
            if not (name and tds and MONTH.fullmatch(month) and bill and meter):
                audit["unkeyed_rows_skipped"] += 1
                continue
            cx.execute("INSERT INTO bills VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
                normalize_name(name), tds, month, bill, meter, sewer,
                cents(charge), real(hcf),
                real(days),
                est.upper(), rate,
            ))
            audit["loaded_rows"] += 1
    cx.commit()
    if not audit["loaded_rows"]:
        raise ValueError("CSV contained no usable billing rows.")
    return cx, dict(audit)

def resolve(cx, name):
    value = normalize_name(name)
    hits = cx.execute(
        "SELECT DISTINCT tds, development FROM bills WHERE tds = ? OR development = ? ORDER BY tds, development",
        (name.strip(), value),
    ).fetchall()
    if not hits:
        raise ValueError(f"No development matches {name!r} in this snapshot.")
    if len({row["tds"] for row in hits}) != 1:
        ids = ", ".join(sorted({row["tds"] for row in hits}))
        raise ValueError(f"Ambiguous development {name!r}; specify a TDS ID: {ids}.")
    return hits[0]["tds"], hits[0]["development"]

def months_between(start, end):
    if not (MONTH.fullmatch(start) and MONTH.fullmatch(end)):
        raise ValueError("Use YYYY-MM dates.")
    number = lambda x: int(x[:4]) * 12 + int(x[5:]) - 1
    lo, hi = number(start), number(end)
    if not 0 <= hi - lo < 24:
        raise ValueError("Choose an ordered range of at most 24 months.")
    return [f"{i//12:04d}-{i%12+1:02d}" for i in range(lo, hi+1)]

def summarize(month, rows):
    if not rows:
        return {"month": month, "status": "missing", "issues": ["no published rows"]}
    water = [r for r in rows if r["water_lines"]]
    repeated = {m for m,n in Counter(r["meter"] for r in water).items() if n > 1}
    issues = []
    if repeated or any(r["water_lines"] > 1 for r in rows):
        issues.append("multiple water lines for at least one meter-month; review source bills")
    if any(r["sewer_lines"] > 1 for r in rows):
        issues.append("multiple sewer lines for at least one bill-meter; review source bills")
    if not water or any(r["invalid_reads"] for r in water):
        issues.append("missing or invalid water usage/billing days")
    if any(r["priced_lines"] != r["lines"] for r in rows):
        issues.append("missing or invalid charge")
    if any(not r["water_lines"] or not r["sewer_lines"] for r in rows):
        issues.append("unpaired water/sewer line; review billing structure before comparing")
    evidence = [{"bill_id":r["bill_id"],"meter":r["meter"],"water_lines":r["water_lines"],
                 "sewer_lines":r["sewer_lines"],"hcf":r["hcf"],"days":r["days"],
                 "estimated":r["estimated"],"charge_cents":r["charge_cents"]} for r in rows]
    metrics = None if issues else {
        "billed_charge_cents": sum(r["charge_cents"] for r in rows),
        "billed_usage_hcf": round(sum(r["hcf"] for r in water), 4),
        "sum_of_meter_daily_hcf": round(sum(r["hcf"]/r["days"] for r in water), 6),
    }
    return {"month":month,"status":"review" if issues else "comparable_candidate",
            "lines":sum(r["lines"] for r in rows),"metrics":metrics,
            "estimated_water_reads":sum(r["estimated"] in {"Y","YES"} for r in water),
            "unknown_read_status":sum(r["estimated"] not in {"N","NO","Y","YES"} for r in water),
            "billing_days":sorted({r["days"] for r in water if r["days"] is not None}),
            "water_meters":sorted({r["meter"] for r in water}),
            "water_rate_classes":sorted({r["water_rate_class"] or "(missing)" for r in water}),
            "issues":issues,"evidence":evidence}

def analyze(cx, development, start, end):
    months = months_between(start,end)
    tds, name = resolve(cx,development)
    rows = cx.execute((ROOT/"sql/monthly.sql").read_text(),
                      {"tds":tds,"start":start,"end":end}).fetchall()
    grouped = {m:[] for m in months}
    for row in rows: grouped[row["month"]].append(row)
    summaries = [summarize(m,grouped[m]) for m in months]
    result = {"source":SOURCE,"development":name,"tds":tds,"months":summaries}
    if len(summaries)==2:
        a,b = summaries
        reason = None
        if not a.get("metrics") or not b.get("metrics"):
            reason = "At least one month lacks comparable readings or charges."
        elif a["water_meters"] != b["water_meters"]:
            reason = "Water meter coverage changed. Review the overlapping meters before comparing."
        if reason:
            result["comparison"] = {"status":"withheld","reason":reason}
        else:
            am,bm = a["metrics"],b["metrics"]
            result["comparison"] = {"status":"reported_billing_comparison",
                "billed_charge_change_cents":bm["billed_charge_cents"]-am["billed_charge_cents"],
                "billed_usage_change_hcf":round(bm["billed_usage_hcf"]-am["billed_usage_hcf"],4),
                "daily_usage_change_hcf":round(bm["sum_of_meter_daily_hcf"]-am["sum_of_meter_daily_hcf"],6),
                "water_rate_class_labels_changed":a["water_rate_classes"]!=b["water_rate_classes"],
                "limitations":["Revenue months label bills; service windows can cross calendar months.",
                               "Estimated reads can be revised.",
                               "These rows do not establish underlying tariff changes, physical water savings, or causality."]}
    return result

def report(result):
    line = [f"{result['development']} (NYCHA TDS {result['tds']})",
            "Revenue month | Billed charges | Billed HCF | Sum of meter daily HCF | Billing days | Estimated reads"]
    for m in result["months"]:
        p = m.get("metrics")
        if not p:
            line.append(f"{m['month']}: {m['status']} ({'; '.join(m['issues'])})")
        else:
            days="/".join(str(int(d)) if d.is_integer() else str(d) for d in m["billing_days"])
            line.append(f"{m['month']} | ${p['billed_charge_cents']/100:,.2f} | {p['billed_usage_hcf']:,.2f} | {p['sum_of_meter_daily_hcf']:,.2f} | {days} | {m['estimated_water_reads']}/{len(m['water_meters'])}")
    comp=result.get("comparison",{})
    if comp.get("status")=="reported_billing_comparison":
        line.append(f"Change: billed charges {comp['billed_charge_change_cents']/100:+,.2f} USD; billed HCF {comp['billed_usage_change_hcf']:+,.2f}; daily HCF {comp['daily_usage_change_hcf']:+,.2f}.")
        line.extend(comp["limitations"])
    elif comp.get("reason"): line.append(comp["reason"])
    line.append("Source: "+result["source"])
    return "\n".join(line)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--csv",type=Path,default=SAMPLE)
    p.add_argument("--development",default="SOUTH JAMAICA II")
    p.add_argument("--start",default="2025-04")
    p.add_argument("--end",default="2025-05")
    p.add_argument("--json",action="store_true",help="Include bill-level evidence and import checks")
    args=p.parse_args()
    try:
        cx,audit=import_csv(args.csv)
        result=analyze(cx,args.development,args.start,args.end)
    except (ValueError,OSError,sqlite3.Error) as exc:
        p.error(str(exc))
    result["import_audit"]=audit
    print(json.dumps(result,indent=2) if args.json else report(result))

if __name__=="__main__":
    main()
