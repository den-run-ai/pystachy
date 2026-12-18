# error: class cyb_i.Early is not supported: unsupported base class
# A base that its module declares below the import that runs the class's module is no class yet
# where the class statement runs (CPython raises AttributeError there)
import cyb_g

print(cyb_g.cyb_i.Early().visit())
