# A compiled class reads its base where its class statement runs (#2155): cyf_q's call of cyf_h.go()
# imports cyf_m2 before cyf_q's class Base2 has run, and class X(cyf_q.Base2) raises AttributeError,
# as in CPython. The import below runs cyf_m2's code again, which finds Base2 bound.
import cyf_q
import cyf_m2

print(cyf_q.first, cyf_m2.X().who())
