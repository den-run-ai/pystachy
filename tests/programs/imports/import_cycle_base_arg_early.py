# The type argument is read where the class statement runs, as the base is: a function's
# import that runs the module's code before that class's own statement finds it unbound, as
# CPython does (cyb_t.go, called by cyb_r above its Type)
import cyb_r

print(cyb_r.first)
print(cyb_r.Sub().visit(cyb_r.Type("x")).name)
