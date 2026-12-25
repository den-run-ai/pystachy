import re
from codemode import call

logs = call("search_logs", "ERROR")
hosts = re.findall(r"host=(\w+)", logs)
secs = [int(s) for s in re.findall(r"after (\d+)s", logs)]
print(sorted(set(hosts)), sum(secs))
