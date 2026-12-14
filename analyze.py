"""Audit delivered order promises using Olist's public marketplace dataset."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import sqlite3
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
SOURCE = "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"
TABLES = {
    "orders": ("order_id TEXT PRIMARY KEY, customer_id TEXT, status TEXT, purchased TEXT, delivered TEXT, estimated TEXT",
               ("order_id","customer_id","order_status","order_purchase_timestamp","order_delivered_customer_date","order_estimated_delivery_date")),
    "customers": ("customer_id TEXT PRIMARY KEY, state TEXT",("customer_id","customer_state")),
    "sellers": ("seller_id TEXT PRIMARY KEY, state TEXT",("seller_id","seller_state")),
    "items": ("order_id TEXT, seller_id TEXT",("order_id","seller_id")),
    "reviews": ("review_id TEXT, order_id TEXT, score INTEGER, created TEXT, answered TEXT",
                ("review_id","order_id","review_score","review_creation_date","review_answer_timestamp")),
}
FILENAMES = {t:f"olist_{'order_' if t in {'items','reviews'} else ''}{t}_dataset.csv" for t in TABLES}

def load(archive):
    cx = sqlite3.connect(":memory:")
    cx.row_factory=sqlite3.Row
    audit={}
    with ZipFile(archive) as z:
        for table,(schema,fields) in TABLES.items():
            cx.execute(f"CREATE TABLE {table} ({schema})")
            with z.open(FILENAMES[table]) as raw, io.TextIOWrapper(raw,encoding="utf-8-sig",newline="") as f:
                reader=csv.DictReader(f)
                missing=set(fields)-set(reader.fieldnames or [])
                if missing:
                    raise ValueError(f"{table}: missing columns {', '.join(sorted(missing))}")
                def records():
                    for r in reader:
                        yield tuple((r.get(k) or "").strip() or None for k in fields)
                cx.executemany(f"INSERT INTO {table} VALUES ({','.join(['?']*len(fields))})",records())
            audit[table]=cx.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    cx.execute("CREATE TEMP TABLE eligible AS "+(ROOT/"sql/eligible.sql").read_text().strip().rstrip(";"))
    cx.execute("CREATE UNIQUE INDEX order_grain ON eligible(order_id)")
    return cx,audit

def pct(n,d):
    return round(100*n/d,2) if d else None

def compare(cx, min_lane=200):
    summary=[]
    for r in cx.execute("""SELECT late,COUNT(*) AS orders, COUNT(score) AS reviewed,
                           COALESCE(SUM(score<=2),0) AS low_reviews
                           FROM eligible GROUP BY late ORDER BY late"""):
        d=dict(r)
        d["late"]=bool(d["late"])
        d["review_coverage_pct"]=pct(d["reviewed"],d["orders"])
        d["low_review_pct_among_reviewed"]=pct(d["low_reviews"],d["reviewed"])
        summary.append(d)
    lanes = []
    for r in cx.execute("""SELECT seller_state, customer_state, COUNT(*) AS orders, SUM(late) AS late_orders,
                           SUM(CASE WHEN days_vs_promise >= 7 THEN 1 ELSE 0 END) AS late_7d
                           FROM eligible WHERE seller_count=1 AND seller_state IS NOT NULL AND customer_state IS NOT NULL
                           GROUP BY seller_state,customer_state HAVING COUNT(*)>=?
                           ORDER BY SUM(late) DESC, COUNT(*) DESC, seller_state, customer_state LIMIT 10""",(min_lane,)):
        d=dict(r); d["late_pct"]=pct(d["late_orders"],d["orders"]); lanes.append(d)
    n=cx.execute("SELECT COUNT(*) FROM eligible").fetchone()[0]
    statuses={r[0]:r[1] for r in cx.execute("SELECT status, COUNT(*) FROM orders GROUP BY status")}
    lane_eligible=cx.execute("""SELECT COUNT(*) FROM eligible WHERE seller_count=1
                                  AND seller_state IS NOT NULL AND customer_state IS NOT NULL""").fetchone()[0]
    return {"source":SOURCE,"eligible_delivered_orders":n,"recorded_order_status_counts":statuses,
            "delivered_excluded_missing_or_invalid_dates":statuses.get("delivered",0)-n,
            "orders_eligible_for_lane_grouping":lane_eligible,
            "by_lateness":summary,"lanes_ranked_by_late_volume":lanes,"minimum_lane_orders":min_lane,
            "notes":["Delivery later than the promised calendar date counts as late.",
                     "Reviews use the latest rating per order; low = 1 or 2 stars.",
                     "Lane ranking includes single-seller orders only and is descriptive, not causal.",
                     "Seller state is a registration/location proxy, not a verified carrier origin."]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset_zip",type=Path)
    parser.add_argument("--min-lane-orders",type=int,default=200)
    args=parser.parse_args()
    if args.min_lane_orders < 1:
        parser.error("Minimum lane size must be positive.")
    try:
        cx,audit=load(args.dataset_zip)
        result=compare(cx,args.min_lane_orders)
    except (ValueError, KeyError, sqlite3.Error, OSError) as e:
        parser.error(str(e))
    result["import_counts"]=audit
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
