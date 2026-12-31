import configparser
cp = configparser.ConfigParser()
cp.read_dict({"a": {"x": "1", "y": "2"}, "b": {"z": "3"}})
print(cp.sections(), len(cp), "a" in cp, list(cp))
cp.remove_option("a", "x")
cp.remove_section("b")
print(cp.sections(), cp.options("a"), cp.has_section("b"))
