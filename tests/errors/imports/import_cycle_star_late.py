# error: 'from cys_n import *' while module cys_n is still being imported (a circular import) copies its variable 'RESULT' where that module has bound it by then, which is not supported where its code binds it later, to a value other than a constant (NAME = literal)
# The star import copies only what cys_n has bound so far (CPython prints ['EARLY']), but the type
# of RESULT, which cys_n binds after the import, is not known where cys_o's code is compiled.
import cys_n

print(cys_n.RESULT)
