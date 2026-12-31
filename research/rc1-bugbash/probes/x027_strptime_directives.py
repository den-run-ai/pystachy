from datetime import datetime
cases = [("15/Mar/2024 01:05PM", "%d/%b/%Y %I:%M%p"), ("2024-075", "%Y-%j"), ("12:30:45.123", "%H:%M:%S.%f"), ("Friday 1 March 2024", "%A %d %B %Y")]
for s, f in cases:
    d = datetime.strptime(s, f)
    print(d.isoformat())
