# xf imports yf, then raises: CPython's import never attaches xf to the package
import subcyc.yf

K = 1
raise ValueError("xf failed")
