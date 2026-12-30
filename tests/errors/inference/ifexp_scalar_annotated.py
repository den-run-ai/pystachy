# error: ifexp_scalar_annotated.py:5: error: expected int, got float
# where a type is expected (an annotation, a parameter), each arm must have it: no union
import sys

x: int = 1 if len(sys.argv) > 5 else 2.5
print(x)
