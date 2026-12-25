from codemode import call

logs = call("search_logs", "ERROR")
errors = []
for line in logs.splitlines():
    parts = line.split(" ", 3)
    if parts[2] == "ERROR":
        errors.append(parts[3].strip())
print(len(errors))
print(" | ".join(errors))
