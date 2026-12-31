def main():
    xs = [7, -7, -1]
    xs.append(0.1)
    xs.append(100.5)
    xs.append(0.0)
    d = {'p': 7, 'q': -7}
    d['r'] = 0.1
    d['p'] += 100.5
    print(xs, d)
    try:
        print(0, round(xs[3]))
    except Exception as e:
        print(0, type(e).__name__, e)
    try:
        print(1, d['r'] // xs[0])
    except Exception as e:
        print(1, type(e).__name__, e)
    try:
        print(2, (abs(xs[5]), -xs[5], int(xs[5]), float(xs[5])))
    except Exception as e:
        print(2, type(e).__name__, e)
    try:
        print(3, xs[1] + xs[1])
    except Exception as e:
        print(3, type(e).__name__, e)
    try:
        print(4, (abs(xs[0]), -xs[0], int(xs[0]), float(xs[0])))
    except Exception as e:
        print(4, type(e).__name__, e)
    try:
        print(5, (xs[1] / xs[3]) + 0.5)
    except Exception as e:
        print(5, type(e).__name__, e)
    try:
        print(6, xs[5] // d['q'])
    except Exception as e:
        print(6, type(e).__name__, e)
    try:
        print(7, round(d['p']))
    except Exception as e:
        print(7, type(e).__name__, e)
    try:
        print(8, xs[0] == xs[2])
    except Exception as e:
        print(8, type(e).__name__, e)
    try:
        print(9, xs[3] - d['r'])
    except Exception as e:
        print(9, type(e).__name__, e)
    try:
        print(10, (min(d['r'], xs[4]), max(d['r'], xs[4])))
    except Exception as e:
        print(10, type(e).__name__, e)
    try:
        print(11, xs[4] != xs[1])
    except Exception as e:
        print(11, type(e).__name__, e)
    try:
        print(12, (min(xs[4], xs[4]), max(xs[4], xs[4])))
    except Exception as e:
        print(12, type(e).__name__, e)
    try:
        print(13, round(d['p']))
    except Exception as e:
        print(13, type(e).__name__, e)
    try:
        print(14, xs[0] - xs[4])
    except Exception as e:
        print(14, type(e).__name__, e)
    try:
        print(15, (min(d['p'], d['p']), max(d['p'], d['p'])))
    except Exception as e:
        print(15, type(e).__name__, e)
    try:
        print(16, xs[4] - xs[4])
    except Exception as e:
        print(16, type(e).__name__, e)
    try:
        print(17, (min(xs[0], xs[3]), max(xs[0], xs[3])))
    except Exception as e:
        print(17, type(e).__name__, e)
    try:
        print(18, (abs(xs[5]), -xs[5], int(xs[5]), float(xs[5])))
    except Exception as e:
        print(18, type(e).__name__, e)
    try:
        print(19, xs[2] <= xs[5])
    except Exception as e:
        print(19, type(e).__name__, e)
    try:
        print(20, d['q'] % d['r'])
    except Exception as e:
        print(20, type(e).__name__, e)
    try:
        print(21, (min(xs[5], xs[0]), max(xs[5], xs[0])))
    except Exception as e:
        print(21, type(e).__name__, e)
    try:
        print(22, (xs[1] * d['p']) + 3)
    except Exception as e:
        print(22, type(e).__name__, e)
    try:
        print(23, xs[3] - d['q'])
    except Exception as e:
        print(23, type(e).__name__, e)
    try:
        print(24, round(xs[3]))
    except Exception as e:
        print(24, type(e).__name__, e)
    try:
        print(25, d['q'] + xs[3])
    except Exception as e:
        print(25, type(e).__name__, e)
    try:
        print(26, xs[2] + d['p'])
    except Exception as e:
        print(26, type(e).__name__, e)
    try:
        print(27, (xs[2] / xs[1]) - 2)
    except Exception as e:
        print(27, type(e).__name__, e)
    try:
        print(28, (abs(d['r']), -d['r'], int(d['r']), float(d['r'])))
    except Exception as e:
        print(28, type(e).__name__, e)
    try:
        print(29, xs[3] // xs[4])
    except Exception as e:
        print(29, type(e).__name__, e)
    try:
        print(30, xs[2] // xs[2])
    except Exception as e:
        print(30, type(e).__name__, e)
    try:
        print(31, xs[1] - d['q'])
    except Exception as e:
        print(31, type(e).__name__, e)
    try:
        print(32, round(xs[1]))
    except Exception as e:
        print(32, type(e).__name__, e)
    try:
        print(33, (abs(xs[3]), -xs[3], int(xs[3]), float(xs[3])))
    except Exception as e:
        print(33, type(e).__name__, e)
    try:
        print(34, d['p'] % xs[2])
    except Exception as e:
        print(34, type(e).__name__, e)
    try:
        print(35, xs[2] / xs[0])
    except Exception as e:
        print(35, type(e).__name__, e)
    try:
        print(36, (xs[4] * xs[3]) % 0.5)
    except Exception as e:
        print(36, type(e).__name__, e)
    try:
        print(37, xs[4] > xs[4])
    except Exception as e:
        print(37, type(e).__name__, e)
    try:
        print(38, xs[3] / xs[2])
    except Exception as e:
        print(38, type(e).__name__, e)
    try:
        print(39, round(xs[0]))
    except Exception as e:
        print(39, type(e).__name__, e)
    v = -1 if len(xs) > 5 else 0.0
    w = xs[1] if v else xs[4]
    try:
        print(40, (min(xs[0], w), max(xs[0], w)))
    except Exception as e:
        print(40, type(e).__name__, e)
    try:
        print(41, (abs(v), -v, int(v), float(v)))
    except Exception as e:
        print(41, type(e).__name__, e)
    try:
        print(42, round(w))
    except Exception as e:
        print(42, type(e).__name__, e)
    try:
        print(43, xs[0] + xs[4])
    except Exception as e:
        print(43, type(e).__name__, e)
    try:
        print(44, xs[0] % v)
    except Exception as e:
        print(44, type(e).__name__, e)
    try:
        print(45, xs[2] * xs[5])
    except Exception as e:
        print(45, type(e).__name__, e)
    try:
        print(46, xs[1] / xs[3])
    except Exception as e:
        print(46, type(e).__name__, e)
    try:
        print(47, (abs(v), -v, int(v), float(v)))
    except Exception as e:
        print(47, type(e).__name__, e)
    print(sum(xs), sorted(xs), max(xs), min(xs))


main()
