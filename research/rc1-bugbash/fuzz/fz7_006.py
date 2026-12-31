def main():
    xs = [2, 0, 7]
    xs.append(0.5)
    xs.append(-2.5)
    xs.append(-0.0)
    d = {'p': 2, 'q': 0}
    d['r'] = 0.5
    d['p'] += -2.5
    print(xs, d)
    try:
        print(0, (xs[1] * d['p']) / 0.5)
    except Exception as e:
        print(0, type(e).__name__, e)
    try:
        print(1, xs[2] // xs[0])
    except Exception as e:
        print(1, type(e).__name__, e)
    try:
        print(2, xs[2] // d['p'])
    except Exception as e:
        print(2, type(e).__name__, e)
    try:
        print(3, xs[5] - d['r'])
    except Exception as e:
        print(3, type(e).__name__, e)
    try:
        print(4, xs[5] // xs[4])
    except Exception as e:
        print(4, type(e).__name__, e)
    try:
        print(5, xs[2] / xs[1])
    except Exception as e:
        print(5, type(e).__name__, e)
    try:
        print(6, d['q'] - xs[3])
    except Exception as e:
        print(6, type(e).__name__, e)
    try:
        print(7, xs[0] < d['q'])
    except Exception as e:
        print(7, type(e).__name__, e)
    try:
        print(8, (d['p'] % xs[1]) - 0.5)
    except Exception as e:
        print(8, type(e).__name__, e)
    try:
        print(9, (abs(d['p']), -d['p'], int(d['p']), float(d['p'])))
    except Exception as e:
        print(9, type(e).__name__, e)
    try:
        print(10, xs[2] / xs[3])
    except Exception as e:
        print(10, type(e).__name__, e)
    try:
        print(11, round(d['r']))
    except Exception as e:
        print(11, type(e).__name__, e)
    try:
        print(12, xs[5] - xs[1])
    except Exception as e:
        print(12, type(e).__name__, e)
    try:
        print(13, (min(xs[3], xs[0]), max(xs[3], xs[0])))
    except Exception as e:
        print(13, type(e).__name__, e)
    try:
        print(14, xs[0] / xs[5])
    except Exception as e:
        print(14, type(e).__name__, e)
    try:
        print(15, d['q'] % d['r'])
    except Exception as e:
        print(15, type(e).__name__, e)
    try:
        print(16, (d['p'] - xs[4]) / -1)
    except Exception as e:
        print(16, type(e).__name__, e)
    try:
        print(17, (min(xs[5], d['q']), max(xs[5], d['q'])))
    except Exception as e:
        print(17, type(e).__name__, e)
    try:
        print(18, d['q'] + xs[2])
    except Exception as e:
        print(18, type(e).__name__, e)
    try:
        print(19, d['q'] / d['q'])
    except Exception as e:
        print(19, type(e).__name__, e)
    try:
        print(20, (abs(d['q']), -d['q'], int(d['q']), float(d['q'])))
    except Exception as e:
        print(20, type(e).__name__, e)
    try:
        print(21, d['p'] - xs[1])
    except Exception as e:
        print(21, type(e).__name__, e)
    try:
        print(22, xs[5] < d['p'])
    except Exception as e:
        print(22, type(e).__name__, e)
    try:
        print(23, (min(d['q'], d['r']), max(d['q'], d['r'])))
    except Exception as e:
        print(23, type(e).__name__, e)
    try:
        print(24, xs[0] + xs[0])
    except Exception as e:
        print(24, type(e).__name__, e)
    try:
        print(25, xs[5] + d['r'])
    except Exception as e:
        print(25, type(e).__name__, e)
    try:
        print(26, d['r'] + d['p'])
    except Exception as e:
        print(26, type(e).__name__, e)
    try:
        print(27, xs[1] - xs[1])
    except Exception as e:
        print(27, type(e).__name__, e)
    try:
        print(28, d['q'] % xs[4])
    except Exception as e:
        print(28, type(e).__name__, e)
    try:
        print(29, xs[3] > xs[1])
    except Exception as e:
        print(29, type(e).__name__, e)
    try:
        print(30, xs[4] > xs[2])
    except Exception as e:
        print(30, type(e).__name__, e)
    try:
        print(31, xs[4] * d['q'])
    except Exception as e:
        print(31, type(e).__name__, e)
    try:
        print(32, d['r'] // d['q'])
    except Exception as e:
        print(32, type(e).__name__, e)
    try:
        print(33, xs[4] * d['r'])
    except Exception as e:
        print(33, type(e).__name__, e)
    try:
        print(34, xs[5] - xs[0])
    except Exception as e:
        print(34, type(e).__name__, e)
    try:
        print(35, d['p'] % xs[2])
    except Exception as e:
        print(35, type(e).__name__, e)
    try:
        print(36, xs[5] * d['p'])
    except Exception as e:
        print(36, type(e).__name__, e)
    try:
        print(37, xs[1] % d['r'])
    except Exception as e:
        print(37, type(e).__name__, e)
    try:
        print(38, (min(xs[5], d['q']), max(xs[5], d['q'])))
    except Exception as e:
        print(38, type(e).__name__, e)
    try:
        print(39, d['r'] // xs[1])
    except Exception as e:
        print(39, type(e).__name__, e)
    v = 7 if len(xs) > 7 else -0.0
    w = xs[1] if v else xs[4]
    try:
        print(40, round(xs[0]))
    except Exception as e:
        print(40, type(e).__name__, e)
    try:
        print(41, xs[0] * xs[5])
    except Exception as e:
        print(41, type(e).__name__, e)
    try:
        print(42, (abs(xs[0]), -xs[0], int(xs[0]), float(xs[0])))
    except Exception as e:
        print(42, type(e).__name__, e)
    try:
        print(43, (w % w) + 3)
    except Exception as e:
        print(43, type(e).__name__, e)
    try:
        print(44, xs[2] % xs[3])
    except Exception as e:
        print(44, type(e).__name__, e)
    try:
        print(45, xs[2] % xs[3])
    except Exception as e:
        print(45, type(e).__name__, e)
    try:
        print(46, v * w)
    except Exception as e:
        print(46, type(e).__name__, e)
    try:
        print(47, round(xs[2]))
    except Exception as e:
        print(47, type(e).__name__, e)
    print(sum(xs), sorted(xs), max(xs), min(xs))


main()
