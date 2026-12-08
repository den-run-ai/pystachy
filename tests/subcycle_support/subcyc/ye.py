# pystachy: dynamic-any
import subcyc.xe

try:
    A = subcyc.xe.C
    print(A().n)
except AttributeError as e:
    print("AttributeError:", e)
