# error: configparser.ConfigParser.optionxform is a method: call it, optionxform(...) (methods are not values)
# configparser's optionxform() is a method: assigning another function to it on a parser is a
# compile-time error (define optionxform() in a subclass of the parser instead), where CPython's
# parser then calls the function
import configparser

cp = configparser.ConfigParser()
cp.optionxform = str
cp.read_string("[s]\nKey = 1\n")
print(cp.options('s'))
