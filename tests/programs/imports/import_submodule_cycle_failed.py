# A submodule whose code raised is no attribute of its package: a read through the package after
# that raises CPython's plain AttributeError, not the circular import's (subcyc.xf, yf)
try:
    import subcyc.xf
except ValueError as e:
    print("import:", e)
import subcyc.yf

try:
    print(subcyc.yf.get())
except AttributeError as e:
    print("read:", e)
