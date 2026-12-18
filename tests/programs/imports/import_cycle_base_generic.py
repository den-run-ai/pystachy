# ... where the base derives from a generic visitor class, as mypy's ExpandTypeVisitor does
# through types.py's translators: only the classes that wait are requested (cyb_m, cyb_n)
import cyb_m

v = cyb_m.Last()
print(v.visit_int(3), v.visit_str("s"))
e = cyb_m.cyb_n.Expand()
print(e.visit_int(4), e.visit_str("t"), isinstance(v, cyb_m.Translator), isinstance(e, cyb_m.Last))
