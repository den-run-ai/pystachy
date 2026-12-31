import configparser, io
cp = configparser.ConfigParser()
cp["s"] = {"a": "1", "b": "two"}
cp.add_section("t")
cp.set("t", "k", "v")
buf = io.StringIO()
cp.write(buf)
print(buf.getvalue(), end="")
