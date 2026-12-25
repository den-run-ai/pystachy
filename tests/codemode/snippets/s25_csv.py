import csv
import io
from codemode import call

rows = list(csv.DictReader(io.StringIO(call("sales_csv", "q4"))))
revenue = {}
for r in rows:
    revenue[r["region"]] = revenue.get(r["region"], 0.0) + int(r["units"]) * float(r["price"])
for region in sorted(revenue):
    print(f"{region}: {revenue[region]:.2f}")
