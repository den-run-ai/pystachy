students = [
    {"name": "Ann", "score": 91},
    {"name": "Bob", "score": 78},
    {"name": "Cid", "score": 85},
]

def grade(score):
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    return "C"

for s in sorted(students, key=lambda s: s["score"], reverse=True):
    print(f"{s['name']}: {s['score']} ({grade(s['score'])})")
avg = sum(s["score"] for s in students) / len(students)
print(f"Average: {avg:.2f}")
