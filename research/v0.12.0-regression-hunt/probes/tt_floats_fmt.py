import tomllib

import math
xs = [0.1 * i for i in range(5)]
print(xs, round(sum(xs), 3), math.fsum(xs), f"{xs[3]:.3f}", "%.2e" % xs[4], math.isclose(sum(xs), 1.0))
print(math.inf > 1e308, -math.inf, math.floor(-2.5), math.ceil(2.1), divmod(7.5, 2), 7 // -2, -7 % 3)
print(str(xs), str(1e300), str(0.1))
