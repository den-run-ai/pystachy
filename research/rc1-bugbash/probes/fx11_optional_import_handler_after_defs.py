def a() -> int:
    return 1

class B:
    pass

try:
    import nonexistent_mod_xyz
    have = True
except ImportError:
    have = False

print(a(), have)
