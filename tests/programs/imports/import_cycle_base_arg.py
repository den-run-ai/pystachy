# ... and a class whose generic base takes that class as its type argument, as mypy's
# TypeTranslator(TypeVisitor[Type]) does, with the classes that derive from it (cyb_p, cyb_q)
import cyb_p
import cyb_q

t = cyb_p.Type("x")
print(t.accept(cyb_p.Namer()))
print(t.accept(cyb_q.Translator()).name)
print(t.accept(cyb_p.Primer()).name)
b = t.accept(cyb_q.Both())
print(b.name, b.left.name, b.right.name)
s = t.accept(cyb_p.Swapper())
print(s.name, isinstance(s, cyb_p.Type), isinstance(cyb_p.Swapper(), cyb_q.Both))
print(cyb_q.Same().swap(t).name, isinstance(cyb_p.Primer(), cyb_q.Translator))
