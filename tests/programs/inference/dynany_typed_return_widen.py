# pystachy: dynamic-any
# A function of a module that compiles Any statically, called with Any arguments, returns an Any
# value where one return gives a typed value and another an Any value, as an opted-in module's
# does: random.vonmisesvariate(mu, kappa) returns a float for a small kappa, else mu's sum.
import random
from typing import Any

import typedret

g = random.Random(5)
args: Any = (3.0, float("inf"))
print(g.vonmisesvariate(*args))
f: Any = g.vonmisesvariate
print(f(3.0, float("inf")), f(1.0, 0.0) < 6.3)
mu: Any = 1.0
kappa: Any = 4.0
print(round(random.Random(7).vonmisesvariate(mu, kappa), 9))
v: Any = 2
s: Any = "ab"
print(typedret.scale(v, False), typedret.scale(v, True), typedret.scale(s, False))
print(typedret.scale(3, False), typedret.scale(1.5, True))
items: Any = [7, "x"]
empty: Any = []
print(typedret.first(items, 0.5), typedret.first(empty, 0.5), typedret.first([1, 2], 9))
for variate, a, expected in [(g.uniform, (10.0, 10.0), 10.0), (g.expovariate, (float("inf"),), 0.0), (g.vonmisesvariate, (3.0, float("inf")), 3.0), (g.gauss, (10.0, 0.0), 10.0), (g.lognormvariate, (0.0, 0.0), 1.0), (g.paretovariate, (float("inf"),), 1.0), (g.weibullvariate, (10.0, float("inf")), 10.0)]:
    print(variate(*a) == expected)
