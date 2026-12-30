# The same import cycle run from its other module (#1398): cyf_ob's from-import runs cyf_oa's code,
# whose import of cyf_ob finds it running and goes on, so that C, f and limit are bound where the
# from-import takes them, as in CPython.
import cyf_ob
import cyf_oa

print("main", cyf_oa.C.__name__, cyf_ob.f(), cyf_ob.limit)
