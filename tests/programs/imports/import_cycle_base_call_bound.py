# Control for #2155: the base's class statement runs before the call whose import runs the class's
# module, which then finds the base bound, as in CPython.
import cyf_bq
import cyf_bm

print(cyf_bq.first, cyf_bm.Y().who())
