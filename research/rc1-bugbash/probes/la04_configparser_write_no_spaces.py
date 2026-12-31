import configparser, io
cp = configparser.ConfigParser()
cp["main"] = {"k": "v", "n": "2"}
buf = io.StringIO()
cp.write(buf, space_around_delimiters=False)
print(repr(buf.getvalue()))
