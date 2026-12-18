# error: math_object_float_nonfloat.py:9: error: Count.__float__ returned non-float (type int)
# A math function checks the type of what o.__float__() returns, as float(o) does: CPython raises this TypeError at the call.
import math
class Count:
    def __float__(self) -> int:
        return 7


print(math.sqrt(Count()))
