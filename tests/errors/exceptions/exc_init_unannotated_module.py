# error: class emods.exc_unannotated.LibErr is not supported: parameter 'code' of method __init__() has no type annotation
# (an imported module's exception class keeps its annotations: constructions in the main module type only its own)
from emods.exc_unannotated import LibErr

try:
    raise LibErr(3)
except LibErr as e:
    print(e.code, e)
