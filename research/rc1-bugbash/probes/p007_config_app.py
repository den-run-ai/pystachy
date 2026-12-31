import configparser

TEXT = """
[db]
host = localhost
port = 5432
[cache]
ttl = 30
enabled = false
"""

cp = configparser.ConfigParser()
cp.read_string(TEXT)
settings = {}
for sec in cp.sections():
    for key, val in cp.items(sec):
        settings[f"{sec}.{key}"] = val
print(settings)
print(cp.getint("db", "port") + 1, cp.getboolean("cache", "enabled"), cp.getfloat("cache", "ttl") / 4)
