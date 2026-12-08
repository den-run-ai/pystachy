# yf reads xf through the package, but only when get() is called, after xf's code raised
import subcyc.xf


def get() -> int:
    return subcyc.xf.K
