# A class whose base a module of an import cycle declared before the import that runs the class's
# module: CPython has made that base by then (cyb_a's Base, for cyb_b's Mid), and the classes
# that derive from it in either module follow (Mid2, Sub, Sub2)
import cyb_a
import cyb_b

print(cyb_a.run())
objs: list[cyb_a.Base] = [cyb_a.Base("b"), cyb_b.Mid("m"), cyb_b.Mid2("n"), cyb_a.Sub("s"), cyb_a.Sub2("t")]
for o in objs:
    print(o.visit(), isinstance(o, cyb_b.Mid), isinstance(o, cyb_a.Sub), type(o).__name__)
m = cyb_b.Mid2("x")
print(m.tag, m.depth, isinstance(m, cyb_a.Base))
