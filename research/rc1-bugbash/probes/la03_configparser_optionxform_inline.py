import configparser
cp = configparser.ConfigParser(inline_comment_prefixes=(";",))
cp.optionxform = str
cp.read_string("[S]\nCamelKey = value ; trailing comment\nlower = x\n")
print(cp.options("S"), repr(cp["S"]["CamelKey"]))
