def main():
    xs = [-7, -7, 7]
    xs.append(0.0)
    xs.append(7.0)
    xs.append(-0.5)
    d = {'p': -7, 'q': -7}
    d['r'] = 0.0
    d['p'] += 7.0
    print(xs, d)
    try:
        print(0, xs[3] > xs[3])
    except Exception as e:
        print(0, type(e).__name__, e)
    try:
        print(1, (xs[5] + xs[1]) / -1)
    except Exception as e:
        print(1, type(e).__name__, e)
    try:
        print(2, round(xs[0]))
    except Exception as e:
        print(2, type(e).__name__, e)
    try:
        print(3, (min(xs[1], xs[2]), max(xs[1], xs[2])))
    except Exception as e:
        print(3, type(e).__name__, e)
    try:
        print(4, xs[4] < d['r'])
    except Exception as e:
        print(4, type(e).__name__, e)
    try:
        print(5, xs[3] * xs[0])
    except Exception as e:
        print(5, type(e).__name__, e)
    try:
        print(6, round(d['p']))
    except Exception as e:
        print(6, type(e).__name__, e)
    try:
        print(7, xs[1] * d['p'])
    except Exception as e:
        print(7, type(e).__name__, e)
    try:
        print(8, (min(xs[4], xs[5]), max(xs[4], xs[5])))
    except Exception as e:
        print(8, type(e).__name__, e)
    try:
        print(9, (min(xs[2], d['q']), max(xs[2], d['q'])))
    except Exception as e:
        print(9, type(e).__name__, e)
    try:
        print(10, d['r'] // xs[0])
    except Exception as e:
        print(10, type(e).__name__, e)
    try:
        print(11, d['p'] - d['r'])
    except Exception as e:
        print(11, type(e).__name__, e)
    try:
        print(12, xs[0] // d['r'])
    except Exception as e:
        print(12, type(e).__name__, e)
    try:
        print(13, xs[5] - xs[0])
    except Exception as e:
        print(13, type(e).__name__, e)
    try:
        print(14, (min(d['r'], xs[0]), max(d['r'], xs[0])))
    except Exception as e:
        print(14, type(e).__name__, e)
    try:
        print(15, (abs(xs[3]), -xs[3], int(xs[3]), float(xs[3])))
    except Exception as e:
        print(15, type(e).__name__, e)
    try:
        print(16, xs[2] - d['r'])
    except Exception as e:
        print(16, type(e).__name__, e)
    try:
        print(17, xs[2] / d['q'])
    except Exception as e:
        print(17, type(e).__name__, e)
    try:
        print(18, (xs[2] * xs[4]) - -1)
    except Exception as e:
        print(18, type(e).__name__, e)
    try:
        print(19, (abs(xs[3]), -xs[3], int(xs[3]), float(xs[3])))
    except Exception as e:
        print(19, type(e).__name__, e)
    try:
        print(20, xs[0] * xs[1])
    except Exception as e:
        print(20, type(e).__name__, e)
    try:
        print(21, (min(xs[2], xs[3]), max(xs[2], xs[3])))
    except Exception as e:
        print(21, type(e).__name__, e)
    try:
        print(22, (min(xs[4], xs[3]), max(xs[4], xs[3])))
    except Exception as e:
        print(22, type(e).__name__, e)
    try:
        print(23, (xs[2] - xs[3]) - 2)
    except Exception as e:
        print(23, type(e).__name__, e)
    try:
        print(24, d['q'] / xs[3])
    except Exception as e:
        print(24, type(e).__name__, e)
    try:
        print(25, (abs(d['r']), -d['r'], int(d['r']), float(d['r'])))
    except Exception as e:
        print(25, type(e).__name__, e)
    try:
        print(26, xs[0] + d['q'])
    except Exception as e:
        print(26, type(e).__name__, e)
    try:
        print(27, d['r'] * d['p'])
    except Exception as e:
        print(27, type(e).__name__, e)
    try:
        print(28, d['q'] // xs[2])
    except Exception as e:
        print(28, type(e).__name__, e)
    try:
        print(29, xs[5] - d['p'])
    except Exception as e:
        print(29, type(e).__name__, e)
    try:
        print(30, round(xs[3]))
    except Exception as e:
        print(30, type(e).__name__, e)
    try:
        print(31, xs[5] * d['p'])
    except Exception as e:
        print(31, type(e).__name__, e)
    try:
        print(32, (abs(xs[2]), -xs[2], int(xs[2]), float(xs[2])))
    except Exception as e:
        print(32, type(e).__name__, e)
    try:
        print(33, xs[1] // xs[2])
    except Exception as e:
        print(33, type(e).__name__, e)
    try:
        print(34, (min(xs[5], xs[1]), max(xs[5], xs[1])))
    except Exception as e:
        print(34, type(e).__name__, e)
    try:
        print(35, round(xs[4]))
    except Exception as e:
        print(35, type(e).__name__, e)
    try:
        print(36, (d['q'] / d['q']) / 3)
    except Exception as e:
        print(36, type(e).__name__, e)
    try:
        print(37, d['q'] / d['r'])
    except Exception as e:
        print(37, type(e).__name__, e)
    try:
        print(38, (min(d['r'], xs[2]), max(d['r'], xs[2])))
    except Exception as e:
        print(38, type(e).__name__, e)
    try:
        print(39, xs[2] * xs[3])
    except Exception as e:
        print(39, type(e).__name__, e)
    v = 7 if len(xs) > 7 else -0.5
    w = xs[1] if v else xs[4]
    try:
        print(40, v * xs[4])
    except Exception as e:
        print(40, type(e).__name__, e)
    try:
        print(41, xs[1] >= xs[3])
    except Exception as e:
        print(41, type(e).__name__, e)
    try:
        print(42, (abs(xs[1]), -xs[1], int(xs[1]), float(xs[1])))
    except Exception as e:
        print(42, type(e).__name__, e)
    try:
        print(43, xs[2] + xs[5])
    except Exception as e:
        print(43, type(e).__name__, e)
    try:
        print(44, (min(xs[1], xs[3]), max(xs[1], xs[3])))
    except Exception as e:
        print(44, type(e).__name__, e)
    try:
        print(45, (xs[1] * xs[4]) - 2)
    except Exception as e:
        print(45, type(e).__name__, e)
    try:
        print(46, round(w))
    except Exception as e:
        print(46, type(e).__name__, e)
    try:
        print(47, (xs[0] % xs[5]) - 3)
    except Exception as e:
        print(47, type(e).__name__, e)
    print(sum(xs), sorted(xs), max(xs), min(xs))


main()
