import configparser
cp = configparser.ConfigParser()
cp.read_string("""
[server]
host = example.org
port = 8080
debug = yes

[client]
retries = 3
""")
print(cp.sections(), cp["server"]["host"], cp.getint("server", "port"), cp.getboolean("server", "debug"))
print(cp.get("client", "retries"), cp.has_option("client", "x"), cp.get("client", "x", fallback="none"))
