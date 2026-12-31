from datetime import datetime
for s, f in [("Mon, 05 Feb 2024", "%a, %d %b %Y"), ("2024 07 1", "%Y %W %w"), ("24/02/29", "%y/%m/%d"), ("2024-02-29T23:59:59", "%Y-%m-%dT%H:%M:%S")]:
    d = datetime.strptime(s, f)
    print(d, d.strftime("%j %A"))
