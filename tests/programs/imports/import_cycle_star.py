# from m import * in an import cycle, while m's code still runs the import that runs this one,
# takes the names m has bound so far, as CPython does (#2285): a name m binds only later stays
# unbound (NameError where it is read), or keeps what the importer bound it to.
import cys_a
import cys_b
import cys_d
import cys_c

print("main", cys_a.Y, cys_b.Y, cys_b.later(), cys_d.Q)
