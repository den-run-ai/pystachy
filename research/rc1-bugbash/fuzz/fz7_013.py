def main():
    xs = [12, -40, 12]
    xs.append(-0.5)
    xs.append(7.0)
    xs.append(-2.5)
    d = {'p': 12, 'q': -40}
    d['r'] = -0.5
    d['p'] += 7.0
    print(xs, d)
    try:
        print(0, xs[3] != d['r'])
    except Exception as e:
        print(0, type(e).__name__, e)
    try:
        print(1, (d['r'] / xs[4]) / 3)
    except Exception as e:
        print(1, type(e).__name__, e)
    try:
        print(2, xs[0] <= xs[3])
    except Exception as e:
        print(2, type(e).__name__, e)
    try:
        print(3, (min(xs[3], d['r']), max(xs[3], d['r'])))
    except Exception as e:
        print(3, type(e).__name__, e)
    try:
        print(4, d['p'] * d['p'])
    except Exception as e:
        print(4, type(e).__name__, e)
    try:
        print(5, xs[2] > xs[3])
    except Exception as e:
        print(5, type(e).__name__, e)
    try:
        print(6, xs[5] * d['q'])
    except Exception as e:
        print(6, type(e).__name__, e)
    try:
        print(7, xs[3] + xs[4])
    except Exception as e:
        print(7, type(e).__name__, e)
    try:
        print(8, xs[2] // d['r'])
    except Exception as e:
        print(8, type(e).__name__, e)
    try:
        print(9, xs[5] // d['q'])
    except Exception as e:
        print(9, type(e).__name__, e)
    try:
        print(10, d['p'] >= d['q'])
    except Exception as e:
        print(10, type(e).__name__, e)
    try:
        print(11, xs[1] % d['r'])
    except Exception as e:
        print(11, type(e).__name__, e)
    try:
        print(12, xs[2] >= d['p'])
    except Exception as e:
        print(12, type(e).__name__, e)
    try:
        print(13, xs[5] // xs[2])
    except Exception as e:
        print(13, type(e).__name__, e)
    try:
        print(14, xs[4] % d['r'])
    except Exception as e:
        print(14, type(e).__name__, e)
    try:
        print(15, d['q'] / xs[4])
    except Exception as e:
        print(15, type(e).__name__, e)
    try:
        print(16, round(xs[1]))
    except Exception as e:
        print(16, type(e).__name__, e)
    try:
        print(17, (abs(d['r']), -d['r'], int(d['r']), float(d['r'])))
    except Exception as e:
        print(17, type(e).__name__, e)
    try:
        print(18, round(d['p']))
    except Exception as e:
        print(18, type(e).__name__, e)
    try:
        print(19, round(xs[4]))
    except Exception as e:
        print(19, type(e).__name__, e)
    try:
        print(20, d['q'] % d['q'])
    except Exception as e:
        print(20, type(e).__name__, e)
    try:
        print(21, xs[5] != xs[4])
    except Exception as e:
        print(21, type(e).__name__, e)
    try:
        print(22, (d['r'] / d['r']) % 3)
    except Exception as e:
        print(22, type(e).__name__, e)
    try:
        print(23, round(xs[0]))
    except Exception as e:
        print(23, type(e).__name__, e)
    try:
        print(24, d['q'] // xs[4])
    except Exception as e:
        print(24, type(e).__name__, e)
    try:
        print(25, round(xs[4]))
    except Exception as e:
        print(25, type(e).__name__, e)
    try:
        print(26, d['p'] * xs[3])
    except Exception as e:
        print(26, type(e).__name__, e)
    try:
        print(27, xs[5] <= xs[3])
    except Exception as e:
        print(27, type(e).__name__, e)
    try:
        print(28, d['p'] + xs[0])
    except Exception as e:
        print(28, type(e).__name__, e)
    try:
        print(29, xs[4] // d['q'])
    except Exception as e:
        print(29, type(e).__name__, e)
    try:
        print(30, (xs[4] / d['r']) // -1)
    except Exception as e:
        print(30, type(e).__name__, e)
    try:
        print(31, d['p'] < d['q'])
    except Exception as e:
        print(31, type(e).__name__, e)
    try:
        print(32, xs[5] % d['q'])
    except Exception as e:
        print(32, type(e).__name__, e)
    try:
        print(33, xs[1] + d['r'])
    except Exception as e:
        print(33, type(e).__name__, e)
    try:
        print(34, (min(d['p'], xs[5]), max(d['p'], xs[5])))
    except Exception as e:
        print(34, type(e).__name__, e)
    try:
        print(35, (d['p'] - d['r']) - -1)
    except Exception as e:
        print(35, type(e).__name__, e)
    try:
        print(36, (abs(d['q']), -d['q'], int(d['q']), float(d['q'])))
    except Exception as e:
        print(36, type(e).__name__, e)
    try:
        print(37, xs[5] - d['r'])
    except Exception as e:
        print(37, type(e).__name__, e)
    try:
        print(38, xs[5] < xs[5])
    except Exception as e:
        print(38, type(e).__name__, e)
    try:
        print(39, xs[4] + d['r'])
    except Exception as e:
        print(39, type(e).__name__, e)
    v = 12 if len(xs) > 6 else -2.5
    w = xs[1] if v else xs[4]
    try:
        print(40, round(xs[0]))
    except Exception as e:
        print(40, type(e).__name__, e)
    try:
        print(41, w // xs[5])
    except Exception as e:
        print(41, type(e).__name__, e)
    try:
        print(42, w / xs[5])
    except Exception as e:
        print(42, type(e).__name__, e)
    try:
        print(43, (w // v) + 3)
    except Exception as e:
        print(43, type(e).__name__, e)
    try:
        print(44, round(xs[2]))
    except Exception as e:
        print(44, type(e).__name__, e)
    try:
        print(45, v % v)
    except Exception as e:
        print(45, type(e).__name__, e)
    try:
        print(46, xs[2] / v)
    except Exception as e:
        print(46, type(e).__name__, e)
    try:
        print(47, v % xs[5])
    except Exception as e:
        print(47, type(e).__name__, e)
    print(sum(xs), sorted(xs), max(xs), min(xs))


main()
