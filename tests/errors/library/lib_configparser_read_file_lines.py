# error: type list[str] has no attribute 'name'
# configparser's read_file() takes the source's name from the file's name: an iterable of lines
# without one, such as a list, needs source= (a compile-time error without it), where CPython
# names the source '<???>'
import configparser

cp = configparser.ConfigParser()
cp.read_file(["[s]\n", "a = 1\n"])
print(cp.sections())
