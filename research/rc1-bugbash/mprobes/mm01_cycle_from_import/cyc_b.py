try:
    from cyc_a import LATER
except ImportError as e:
    print("ImportError caught")
from cyc_a import VALUE
def f() -> int:
    return VALUE * 10
