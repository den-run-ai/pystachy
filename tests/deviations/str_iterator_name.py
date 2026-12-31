# Documented deviation (#1858): the iterator of any str is a str_ascii_iterator here, whatever
# the str holds. CPython 3.13 makes a non-ASCII str's iterator a str_iterator, so type() of the
# two iterators differs there: it prints "str_iterator False" on the first line. Iteration
# itself gives the same characters
s = "h\u00e9"
print(type(iter(s)).__name__, type(iter(s)) is type(iter("ab")))
print(type(iter("")).__name__, type(iter("ab")).__name__, list(iter(s)))
