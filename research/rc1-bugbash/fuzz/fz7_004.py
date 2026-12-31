def main():
    xs = [-1, 10, 2]
    xs.append(-0.5)
    xs.append(-0.0)
    xs.append(0.5)
    d = {'p': -1, 'q': 10}
    d['r'] = -0.5
    d['p'] += -0.0
    print(xs, d)
    try:
        print(0, xs[5] * d['r'])
    except Exception as e:
        print(0, type(e).__name__, e)
    try:
        print(1, xs[3] // xs[5])
    except Exception as e:
        print(1, type(e).__name__, e)
    try:
        print(2, round(xs[3]))
    except Exception as e:
        print(2, type(e).__name__, e)
    try:
        print(3, (min(d['p'], d['p']), max(d['p'], d['p'])))
    except Exception as e:
        print(3, type(e).__name__, e)
    try:
        print(4, xs[3] * d['p'])
    except Exception as e:
        print(4, type(e).__name__, e)
    try:
        print(5, xs[0] // d['q'])
    except Exception as e:
        print(5, type(e).__name__, e)
    try:
        print(6, (min(xs[5], xs[2]), max(xs[5], xs[2])))
    except Exception as e:
        print(6, type(e).__name__, e)
    try:
        print(7, d['r'] * xs[3])
    except Exception as e:
        print(7, type(e).__name__, e)
    try:
        print(8, round(xs[3]))
    except Exception as e:
        print(8, type(e).__name__, e)
    try:
        print(9, d['q'] + d['p'])
    except Exception as e:
        print(9, type(e).__name__, e)
    try:
        print(10, round(xs[2]))
    except Exception as e:
        print(10, type(e).__name__, e)
    try:
        print(11, d['q'] + d['q'])
    except Exception as e:
        print(11, type(e).__name__, e)
    try:
        print(12, (abs(d['p']), -d['p'], int(d['p']), float(d['p'])))
    except Exception as e:
        print(12, type(e).__name__, e)
    try:
        print(13, d['q'] - xs[3])
    except Exception as e:
        print(13, type(e).__name__, e)
    try:
        print(14, (min(xs[2], xs[2]), max(xs[2], xs[2])))
    except Exception as e:
        print(14, type(e).__name__, e)
    try:
        print(15, xs[1] // d['q'])
    except Exception as e:
        print(15, type(e).__name__, e)
    try:
        print(16, xs[0] - xs[0])
    except Exception as e:
        print(16, type(e).__name__, e)
    try:
        print(17, xs[0] % xs[4])
    except Exception as e:
        print(17, type(e).__name__, e)
    try:
        print(18, round(xs[4]))
    except Exception as e:
        print(18, type(e).__name__, e)
    try:
        print(19, xs[1] * xs[1])
    except Exception as e:
        print(19, type(e).__name__, e)
    try:
        print(20, round(d['r']))
    except Exception as e:
        print(20, type(e).__name__, e)
    try:
        print(21, (xs[4] + xs[3]) + 3)
    except Exception as e:
        print(21, type(e).__name__, e)
    try:
        print(22, d['q'] >= xs[4])
    except Exception as e:
        print(22, type(e).__name__, e)
    try:
        print(23, (min(xs[3], d['q']), max(xs[3], d['q'])))
    except Exception as e:
        print(23, type(e).__name__, e)
    try:
        print(24, xs[3] + d['r'])
    except Exception as e:
        print(24, type(e).__name__, e)
    try:
        print(25, d['p'] + xs[4])
    except Exception as e:
        print(25, type(e).__name__, e)
    try:
        print(26, round(xs[3]))
    except Exception as e:
        print(26, type(e).__name__, e)
    try:
        print(27, xs[1] % xs[4])
    except Exception as e:
        print(27, type(e).__name__, e)
    try:
        print(28, d['p'] / xs[5])
    except Exception as e:
        print(28, type(e).__name__, e)
    try:
        print(29, round(xs[0]))
    except Exception as e:
        print(29, type(e).__name__, e)
    try:
        print(30, xs[5] + d['p'])
    except Exception as e:
        print(30, type(e).__name__, e)
    try:
        print(31, xs[4] - d['r'])
    except Exception as e:
        print(31, type(e).__name__, e)
    try:
        print(32, d['q'] - xs[3])
    except Exception as e:
        print(32, type(e).__name__, e)
    try:
        print(33, xs[3] * d['q'])
    except Exception as e:
        print(33, type(e).__name__, e)
    try:
        print(34, (xs[4] / xs[1]) // 0.5)
    except Exception as e:
        print(34, type(e).__name__, e)
    try:
        print(35, round(xs[3]))
    except Exception as e:
        print(35, type(e).__name__, e)
    try:
        print(36, round(xs[0]))
    except Exception as e:
        print(36, type(e).__name__, e)
    try:
        print(37, xs[0] // xs[3])
    except Exception as e:
        print(37, type(e).__name__, e)
    try:
        print(38, xs[2] % d['p'])
    except Exception as e:
        print(38, type(e).__name__, e)
    try:
        print(39, round(xs[0]))
    except Exception as e:
        print(39, type(e).__name__, e)
    v = 2 if len(xs) > 7 else 0.5
    w = xs[1] if v else xs[4]
    try:
        print(40, xs[0] - v)
    except Exception as e:
        print(40, type(e).__name__, e)
    try:
        print(41, xs[0] % w)
    except Exception as e:
        print(41, type(e).__name__, e)
    try:
        print(42, xs[2] * xs[4])
    except Exception as e:
        print(42, type(e).__name__, e)
    try:
        print(43, xs[1] != xs[3])
    except Exception as e:
        print(43, type(e).__name__, e)
    try:
        print(44, w + v)
    except Exception as e:
        print(44, type(e).__name__, e)
    try:
        print(45, xs[0] != v)
    except Exception as e:
        print(45, type(e).__name__, e)
    try:
        print(46, v / xs[5])
    except Exception as e:
        print(46, type(e).__name__, e)
    try:
        print(47, round(xs[0]))
    except Exception as e:
        print(47, type(e).__name__, e)
    print(sum(xs), sorted(xs), max(xs), min(xs))


main()
