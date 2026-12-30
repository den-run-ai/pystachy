# Documented deviation: configparser's parsers raise NotImplementedError for a dict_type= other
# than dict (their mappings are dicts), for converters= (a parser's get*() methods are its class's,
# where CPython adds getNAME() methods to the parser and its section proxies) and for
# allow_unnamed_section=True (a section's name is a str, where CPython names the unnamed section
# UNNAMED_SECTION, an object). CPython makes the three parsers and prints 'x', 'xyz' and the
# options of the unnamed section
import configparser


class Sections(dict[str, str]):
    pass


def attempt(n: int) -> None:
    try:
        if n == 0:
            c = configparser.ConfigParser(dict_type=Sections)
            c.read_string("[s]\na = x\n")
            print(c.get('s', 'a'))
        elif n == 1:
            c = configparser.ConfigParser(converters={'len': len})
            c.read_string("[s]\na = xyz\n")
            print(c.get('s', 'a'))
        else:
            c = configparser.ConfigParser(allow_unnamed_section=True)
            c.read_string("a = 1\n")
            print(c.options(configparser.UNNAMED_SECTION))
    except NotImplementedError as e:
        print('NotImplementedError:', e)


for n in range(3):
    attempt(n)
