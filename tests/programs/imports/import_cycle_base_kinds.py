# ... whatever kind of class the base is: an exception class, a dataclass, a class template
# (cyb_kind_a, cyb_kind_b)
import cyb_kind_a
import cyb_kind_b

try:
    raise cyb_kind_b.SubErr("x")
except cyb_kind_a.MyErr as e:
    print("caught", e, type(e).__name__)
q = cyb_kind_b.Q(1, 2)
print(q, q == cyb_kind_b.Q(1, 2), isinstance(q, cyb_kind_a.P))
t = cyb_kind_b.Tagged(3)
u = cyb_kind_b.Tagged("s")
print(t.get(), t.tag(), u.get(), isinstance(t, cyb_kind_a.Box))
