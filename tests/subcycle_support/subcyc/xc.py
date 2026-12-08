# xc reads itself through the package while its own code runs
import subcyc.xc

n = 9
try:
    print(subcyc.xc.n)
except AttributeError as e:
    print("AttributeError:", e)
