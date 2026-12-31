scores = {"ann": 90, "bob": 75, "cy": 90, "di": 60}
ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
print(ranked)
print({k: v for k, v in ranked if v >= 75})
