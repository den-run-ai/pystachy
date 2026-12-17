# error: 'P' object has no attribute 'z' (a reflection at tests/errors/inference/field_late_absent.py:13 read it as absent
class P:
    def __init__(self):
        self.a = 1

    def put(self, v):
        self.z = v


p = P()
# hasattr() is compiled before put(), whose parameter is not typed, is compiled for the call
# below: it reads z as absent, which the store put() compiles then contradicts
print(hasattr(p, "z"))
p.put(3)
print(p.z)
