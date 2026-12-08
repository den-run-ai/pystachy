# A submodule read as its package's attribute while its code runs, as in a circular import, raises
# AttributeError: CPython's import attaches it to the package only once its code has ended. After
# that the read finds it, and a from-import finds it while it runs (subcyc.xa, ya, xb, yb, xc)
import subcyc.xa
import subcyc.ya
import subcyc.xb
import subcyc.xc

print(subcyc.ya.later(), subcyc.xa.n, subcyc.xb.n, subcyc.xc.n)
