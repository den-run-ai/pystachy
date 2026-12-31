def main():
    xs = [-40, 1, 0]
    xs.append(0.5)
    xs.append(-12.25)
    xs.append(1.0)
    d = {'p': -40, 'q': 1}
    d['r'] = 0.5
    d['p'] += -12.25
    print(xs, d)
    try:
        print(0, xs[4] - xs[4])
    except Exception as e:
        print(0, type(e).__name__, e)
    try:
        print(1, (min(d['q'], xs[4]), max(d['q'], xs[4])))
    except Exception as e:
        print(1, type(e).__name__, e)
    try:
        print(2, xs[0] - xs[0])
    except Exception as e:
        print(2, type(e).__name__, e)
    try:
        print(3, (min(xs[4], xs[1]), max(xs[4], xs[1])))
    except Exception as e:
        print(3, type(e).__name__, e)
    try:
        print(4, round(d['q']))
    except Exception as e:
        print(4, type(e).__name__, e)
    try:
        print(5, round(d['r']))
    except Exception as e:
        print(5, type(e).__name__, e)
    try:
        print(6, d['q'] * xs[3])
    except Exception as e:
        print(6, type(e).__name__, e)
    try:
        print(7, xs[4] - d['r'])
    except Exception as e:
        print(7, type(e).__name__, e)
    try:
        print(8, xs[4] - d['p'])
    except Exception as e:
        print(8, type(e).__name__, e)
    try:
        print(9, (abs(xs[1]), -xs[1], int(xs[1]), float(xs[1])))
    except Exception as e:
        print(9, type(e).__name__, e)
    try:
        print(10, (min(xs[5], d['q']), max(xs[5], d['q'])))
    except Exception as e:
        print(10, type(e).__name__, e)
    try:
        print(11, (abs(xs[5]), -xs[5], int(xs[5]), float(xs[5])))
    except Exception as e:
        print(11, type(e).__name__, e)
    try:
        print(12, round(xs[0]))
    except Exception as e:
        print(12, type(e).__name__, e)
    try:
        print(13, xs[3] != xs[2])
    except Exception as e:
        print(13, type(e).__name__, e)
    try:
        print(14, (min(d['p'], xs[2]), max(d['p'], xs[2])))
    except Exception as e:
        print(14, type(e).__name__, e)
    try:
        print(15, xs[2] / d['p'])
    except Exception as e:
        print(15, type(e).__name__, e)
    try:
        print(16, d['r'] % xs[3])
    except Exception as e:
        print(16, type(e).__name__, e)
    try:
        print(17, (xs[3] + xs[5]) * 3)
    except Exception as e:
        print(17, type(e).__name__, e)
    try:
        print(18, (abs(xs[5]), -xs[5], int(xs[5]), float(xs[5])))
    except Exception as e:
        print(18, type(e).__name__, e)
    try:
        print(19, (xs[4] // d['p']) - 3)
    except Exception as e:
        print(19, type(e).__name__, e)
    try:
        print(20, d['p'] * xs[0])
    except Exception as e:
        print(20, type(e).__name__, e)
    try:
        print(21, (min(xs[2], d['r']), max(xs[2], d['r'])))
    except Exception as e:
        print(21, type(e).__name__, e)
    try:
        print(22, xs[2] % xs[2])
    except Exception as e:
        print(22, type(e).__name__, e)
    try:
        print(23, (abs(xs[1]), -xs[1], int(xs[1]), float(xs[1])))
    except Exception as e:
        print(23, type(e).__name__, e)
    try:
        print(24, d['p'] + d['p'])
    except Exception as e:
        print(24, type(e).__name__, e)
    try:
        print(25, xs[2] // d['p'])
    except Exception as e:
        print(25, type(e).__name__, e)
    try:
        print(26, xs[2] % xs[5])
    except Exception as e:
        print(26, type(e).__name__, e)
    try:
        print(27, d['p'] - d['p'])
    except Exception as e:
        print(27, type(e).__name__, e)
    try:
        print(28, (xs[1] - xs[2]) - -1)
    except Exception as e:
        print(28, type(e).__name__, e)
    try:
        print(29, (abs(d['r']), -d['r'], int(d['r']), float(d['r'])))
    except Exception as e:
        print(29, type(e).__name__, e)
    try:
        print(30, d['r'] + d['q'])
    except Exception as e:
        print(30, type(e).__name__, e)
    try:
        print(31, xs[3] % d['q'])
    except Exception as e:
        print(31, type(e).__name__, e)
    try:
        print(32, round(xs[1]))
    except Exception as e:
        print(32, type(e).__name__, e)
    try:
        print(33, (xs[3] - xs[4]) // 0.5)
    except Exception as e:
        print(33, type(e).__name__, e)
    try:
        print(34, xs[5] / xs[5])
    except Exception as e:
        print(34, type(e).__name__, e)
    try:
        print(35, xs[1] - xs[2])
    except Exception as e:
        print(35, type(e).__name__, e)
    try:
        print(36, xs[4] + d['r'])
    except Exception as e:
        print(36, type(e).__name__, e)
    try:
        print(37, xs[0] - xs[3])
    except Exception as e:
        print(37, type(e).__name__, e)
    try:
        print(38, xs[1] + xs[4])
    except Exception as e:
        print(38, type(e).__name__, e)
    try:
        print(39, xs[4] * d['q'])
    except Exception as e:
        print(39, type(e).__name__, e)
    v = 0 if len(xs) > 4 else 1.0
    w = xs[1] if v else xs[4]
    try:
        print(40, xs[0] * xs[4])
    except Exception as e:
        print(40, type(e).__name__, e)
    try:
        print(41, w - xs[4])
    except Exception as e:
        print(41, type(e).__name__, e)
    try:
        print(42, v >= v)
    except Exception as e:
        print(42, type(e).__name__, e)
    try:
        print(43, (abs(v), -v, int(v), float(v)))
    except Exception as e:
        print(43, type(e).__name__, e)
    try:
        print(44, v * w)
    except Exception as e:
        print(44, type(e).__name__, e)
    try:
        print(45, round(v))
    except Exception as e:
        print(45, type(e).__name__, e)
    try:
        print(46, round(xs[1]))
    except Exception as e:
        print(46, type(e).__name__, e)
    try:
        print(47, round(w))
    except Exception as e:
        print(47, type(e).__name__, e)
    print(sum(xs), sorted(xs), max(xs), min(xs))


main()
