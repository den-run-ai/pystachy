import configparser
cp = configparser.ConfigParser()
cp.read_string("[s]\npct = 50%%\nraw = %(x)s\nx = 1\n")
print(cp.get("s", "pct"), cp.get("s", "raw"), cp.get("s", "raw", raw=True))
rp = configparser.RawConfigParser()
rp.read_string("[s]\npct = 50%\n")
print(rp.get("s", "pct"))
