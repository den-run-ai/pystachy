def main():
    xs = [3, -7, -40]
    xs.append(0.5)
    xs.append(0.1)
    xs.append(0.0)
    d = {'p': 3, 'q': -7}
    d['r'] = 0.5
    d['p'] += 0.1
    print(xs, d)
    try:
        print(0, xs[3] <= d['r'])
    except Exception as e:
        print(0, type(e).__name__, e)
    try:
        print(1, (min(d['r'], xs[0]), max(d['r'], xs[0])))
    except Exception as e:
        print(1, type(e).__name__, e)
    try:
        print(2, xs[4] // xs[1])
    except Exception as e:
        print(2, type(e).__name__, e)
    try:
        print(3, xs[5] <= xs[2])
    except Exception as e:
        print(3, type(e).__name__, e)
    try:
        print(4, (min(d['r'], d['r']), max(d['r'], d['r'])))
    except Exception as e:
        print(4, type(e).__name__, e)
    try:
        print(5, (xs[5] - xs[3]) - -1)
    except Exception as e:
        print(5, type(e).__name__, e)
    try:
        print(6, (min(xs[3], xs[3]), max(xs[3], xs[3])))
    except Exception as e:
        print(6, type(e).__name__, e)
    try:
        print(7, d['q'] + xs[5])
    except Exception as e:
        print(7, type(e).__name__, e)
    try:
        print(8, xs[4] - d['q'])
    except Exception as e:
        print(8, type(e).__name__, e)
    try:
        print(9, xs[5] == d['q'])
    except Exception as e:
        print(9, type(e).__name__, e)
    try:
        print(10, xs[1] - xs[3])
    except Exception as e:
        print(10, type(e).__name__, e)
    try:
        print(11, d['q'] <= xs[3])
    except Exception as e:
        print(11, type(e).__name__, e)
    try:
        print(12, (abs(d['q']), -d['q'], int(d['q']), float(d['q'])))
    except Exception as e:
        print(12, type(e).__name__, e)
    try:
        print(13, xs[5] / xs[1])
    except Exception as e:
        print(13, type(e).__name__, e)
    try:
        print(14, xs[3] / d['q'])
    except Exception as e:
        print(14, type(e).__name__, e)
    try:
        print(15, round(xs[5]))
    except Exception as e:
        print(15, type(e).__name__, e)
    try:
        print(16, d['q'] % d['p'])
    except Exception as e:
        print(16, type(e).__name__, e)
    try:
        print(17, xs[2] + xs[2])
    except Exception as e:
        print(17, type(e).__name__, e)
    try:
        print(18, xs[2] // d['q'])
    except Exception as e:
        print(18, type(e).__name__, e)
    try:
        print(19, d['q'] // xs[5])
    except Exception as e:
        print(19, type(e).__name__, e)
    try:
        print(20, d['r'] + xs[2])
    except Exception as e:
        print(20, type(e).__name__, e)
    try:
        print(21, xs[1] / d['r'])
    except Exception as e:
        print(21, type(e).__name__, e)
    try:
        print(22, xs[3] * xs[3])
    except Exception as e:
        print(22, type(e).__name__, e)
    try:
        print(23, (min(xs[3], xs[4]), max(xs[3], xs[4])))
    except Exception as e:
        print(23, type(e).__name__, e)
    try:
        print(24, xs[3] // xs[5])
    except Exception as e:
        print(24, type(e).__name__, e)
    try:
        print(25, d['p'] % xs[2])
    except Exception as e:
        print(25, type(e).__name__, e)
    try:
        print(26, (xs[5] // d['q']) / 0.5)
    except Exception as e:
        print(26, type(e).__name__, e)
    try:
        print(27, (min(d['r'], xs[2]), max(d['r'], xs[2])))
    except Exception as e:
        print(27, type(e).__name__, e)
    try:
        print(28, (abs(d['r']), -d['r'], int(d['r']), float(d['r'])))
    except Exception as e:
        print(28, type(e).__name__, e)
    try:
        print(29, xs[2] - xs[0])
    except Exception as e:
        print(29, type(e).__name__, e)
    try:
        print(30, (xs[2] % d['q']) + 2)
    except Exception as e:
        print(30, type(e).__name__, e)
    try:
        print(31, (min(xs[5], d['r']), max(xs[5], d['r'])))
    except Exception as e:
        print(31, type(e).__name__, e)
    try:
        print(32, d['r'] // d['q'])
    except Exception as e:
        print(32, type(e).__name__, e)
    try:
        print(33, xs[0] * xs[3])
    except Exception as e:
        print(33, type(e).__name__, e)
    try:
        print(34, (min(xs[0], xs[1]), max(xs[0], xs[1])))
    except Exception as e:
        print(34, type(e).__name__, e)
    try:
        print(35, d['q'] + d['r'])
    except Exception as e:
        print(35, type(e).__name__, e)
    try:
        print(36, (d['q'] // xs[5]) // 0.5)
    except Exception as e:
        print(36, type(e).__name__, e)
    try:
        print(37, (min(xs[4], d['q']), max(xs[4], d['q'])))
    except Exception as e:
        print(37, type(e).__name__, e)
    try:
        print(38, (min(d['r'], d['q']), max(d['r'], d['q'])))
    except Exception as e:
        print(38, type(e).__name__, e)
    try:
        print(39, xs[3] // d['r'])
    except Exception as e:
        print(39, type(e).__name__, e)
    v = -40 if len(xs) > 5 else 0.0
    w = xs[1] if v else xs[4]
    try:
        print(40, round(xs[1]))
    except Exception as e:
        print(40, type(e).__name__, e)
    try:
        print(41, (abs(v), -v, int(v), float(v)))
    except Exception as e:
        print(41, type(e).__name__, e)
    try:
        print(42, xs[0] / v)
    except Exception as e:
        print(42, type(e).__name__, e)
    try:
        print(43, v + w)
    except Exception as e:
        print(43, type(e).__name__, e)
    try:
        print(44, w * xs[3])
    except Exception as e:
        print(44, type(e).__name__, e)
    try:
        print(45, w % xs[4])
    except Exception as e:
        print(45, type(e).__name__, e)
    try:
        print(46, (abs(v), -v, int(v), float(v)))
    except Exception as e:
        print(46, type(e).__name__, e)
    try:
        print(47, w % w)
    except Exception as e:
        print(47, type(e).__name__, e)
    print(sum(xs), sorted(xs), max(xs), min(xs))


main()
