# configparser's options and mapping methods (CPython's module, adapted: lib/configparser.py):
# defaults, allow_no_value, inline_comment_prefixes, delimiters, default_section, strict and
# empty_lines_in_values; a subclass's optionxform(); read_dict() of non-str values; the parsing
# errors (a missing header, bad lines, duplicates, a continued valueless key); read() and
# read_file() of files; values to typed code; and keys(), values(), items(), update(), pop(),
# popitem(), setdefault(), clear() and == of parsers and proxies, with CPython's results
import configparser
import os
import tempfile

cp = configparser.ConfigParser(defaults={'port': 8080, 'host': 'local'}, allow_no_value=True,
                               inline_comment_prefixes=(';',), delimiters=('=',), default_section='general')
cp.read_string("""
[general]
debug
[web]
url = http://x:%(port)s/ ; the url
skip-innodb
key: value = 3
""")
print(cp.sections(), cp.defaults(), cp.get('web', 'url'), cp.get('web', 'skip-innodb'), cp.options('web'))
print(cp.has_option('web', 'debug'), cp.has_option('', 'port'), cp.has_option('zz', 'port'))


class CaseParser(configparser.ConfigParser):
    def optionxform(self, optionstr):
        return optionstr


cs = CaseParser()
cs.read_dict({'Sect': {'Key': 1, 'other': 2.5}, 'Two': {}})
print(cs.options('Sect'), cs['Sect']['Key'], cs.get('Sect', 'other'), cs.sections())


def show(text: str, strict: bool = True, allow_no_value: bool = False, empty: bool = True) -> None:
    c = configparser.ConfigParser(strict=strict, allow_no_value=allow_no_value, empty_lines_in_values=empty)
    try:
        c.read_string(text, source='src.ini')
        print([(s, c.items(s)) for s in c.sections()])
    except configparser.Error as e:
        print(type(e).__name__, '|', e, '|', isinstance(e, configparser.ParsingError))


show("a = 1\n[s]\n")
show("[s]\n=1\nok = 2\n  [x\n[t]\n= 2\n")
show("[s]\n[s]\n")
show("[s]\na=1\nA=2\n")
show("[s]\na=1\n[s]\na=2\n", strict=False)
show("[s]\nkey\n  more\n", allow_no_value=True)
show("[s]\na = 1\n\n  2\n")
show("[s]\na = 1\n\nb = 2\n\n  3\n", empty=False)

db = configparser.ConfigParser(interpolation=None)
db.read_string("[db]\nhost = example.org\nport = 5432\nratio = 0.5\non = true\n")
host: str = db.get('db', 'host')
port: int = db.getint('db', 'port')
print(host.upper(), port + 1, db.getfloat('db', 'ratio') * 2, not db.getboolean('db', 'on'))
sect = db['db']
print('host' in sect, 'nope' in sect, len(sect), {k: sect[k] for k in sect})
print(list(sect.keys()), list(sect.values()), list(sect.items()), ('port', '5432') in sect.items())
del sect['ratio']
print(sect.get('ratio', 'gone'), sect.getfloat('ratio', 1.5), sect.getboolean('on'))
try:
    sect['bad'] = 1
except TypeError as e:
    print('TypeError', e)
try:
    del sect['nope']
except KeyError as e:
    print('KeyError', e)
try:
    db['nope']
except KeyError as e:
    print('KeyError', e)

d = tempfile.mkdtemp()
path = os.path.join(d, 'out.ini')
with open(path, 'w') as f:
    db.write(f)
again = configparser.ConfigParser(interpolation=None)
with open(path) as f:
    again.read_file(f)
print(again.sections(), again.items('db'), again == db, again.read(path, encoding='utf-8') == [path])
print(again.read([os.path.join(d, 'none.ini'), path], 'utf-8') == [path], again.read(os.path.join(d, 'none.ini')))
os.remove(path)
os.rmdir(d)

f2 = configparser.ConfigParser()
f2.read_file(["[lines]\n", "a = b\n"], source='<list>')
print(f2.items('lines'), f2 == f2, f2 == cs, f2.pop('nope', 'dflt'), f2.setdefault('lines') is f2['lines'])
f2.update({'u': {'k': 'v'}})
print(f2.sections(), list(f2.keys()), [s.name for s in f2.values()], f2.popitem()[0], f2.sections())
print(f2.pop('u').name, f2.sections(), f2['DEFAULT'].setdefault('x', 'y'), f2.defaults())
f2['DEFAULT'].update({'z': '1'})
print(f2['DEFAULT'].pop('x'), f2['DEFAULT'].popitem(), len(f2['DEFAULT']))
f2.read_string("[a]\n[b]\n")
f2.clear()
print(f2.sections(), list(f2), configparser.RawConfigParser.BOOLEAN_STATES['on'])
print(configparser.DEFAULTSECT, configparser.MAX_INTERPOLATION_DEPTH)
