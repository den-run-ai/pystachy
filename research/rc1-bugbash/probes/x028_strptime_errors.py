from datetime import datetime
for s, f in [("2024-02-30", "%Y-%m-%d"), ("abc", "%Y"), ("2024-01-01 extra", "%Y-%m-%d")]:
    try:
        print(datetime.strptime(s, f))
    except ValueError as e:
        print("ValueError", e)
