def main():
    xs = [50, 12, -7]
    xs.append(-0.0)
    xs.append(0.001)
    xs.append(0.001)
    d = {'p': 50, 'q': 12}
    d['r'] = -0.0
    d['p'] += 0.001
    print(xs, d)
    try:
        print(0, xs[5] <= xs[2])
    except Exception as e:
        print(0, type(e).__name__, e)
    try:
        print(1, d['q'] - xs[0])
    except Exception as e:
        print(1, type(e).__name__, e)
    try:
        print(2, (xs[1] // xs[1]) / 3)
    except Exception as e:
        print(2, type(e).__name__, e)
    try:
        print(3, d['q'] >= xs[1])
    except Exception as e:
        print(3, type(e).__name__, e)
    try:
        print(4, xs[2] / d['r'])
    except Exception as e:
        print(4, type(e).__name__, e)
    try:
        print(5, d['r'] % xs[5])
    except Exception as e:
        print(5, type(e).__name__, e)
    try:
        print(6, (abs(xs[4]), -xs[4], int(xs[4]), float(xs[4])))
    except Exception as e:
        print(6, type(e).__name__, e)
    try:
        print(7, xs[4] % d['p'])
    except Exception as e:
        print(7, type(e).__name__, e)
    try:
        print(8, d['r'] - xs[3])
    except Exception as e:
        print(8, type(e).__name__, e)
    try:
        print(9, xs[4] >= d['q'])
    except Exception as e:
        print(9, type(e).__name__, e)
    try:
        print(10, d['p'] / xs[1])
    except Exception as e:
        print(10, type(e).__name__, e)
    try:
        print(11, xs[0] + xs[4])
    except Exception as e:
        print(11, type(e).__name__, e)
    try:
        print(12, (abs(xs[1]), -xs[1], int(xs[1]), float(xs[1])))
    except Exception as e:
        print(12, type(e).__name__, e)
    try:
        print(13, xs[2] % xs[5])
    except Exception as e:
        print(13, type(e).__name__, e)
    try:
        print(14, d['p'] // d['q'])
    except Exception as e:
        print(14, type(e).__name__, e)
    try:
        print(15, (abs(xs[2]), -xs[2], int(xs[2]), float(xs[2])))
    except Exception as e:
        print(15, type(e).__name__, e)
    try:
        print(16, xs[2] + xs[4])
    except Exception as e:
        print(16, type(e).__name__, e)
    try:
        print(17, (abs(d['r']), -d['r'], int(d['r']), float(d['r'])))
    except Exception as e:
        print(17, type(e).__name__, e)
    try:
        print(18, (min(xs[2], d['p']), max(xs[2], d['p'])))
    except Exception as e:
        print(18, type(e).__name__, e)
    try:
        print(19, round(xs[0]))
    except Exception as e:
        print(19, type(e).__name__, e)
    try:
        print(20, (min(xs[0], xs[4]), max(xs[0], xs[4])))
    except Exception as e:
        print(20, type(e).__name__, e)
    try:
        print(21, xs[1] / xs[5])
    except Exception as e:
        print(21, type(e).__name__, e)
    try:
        print(22, (abs(xs[3]), -xs[3], int(xs[3]), float(xs[3])))
    except Exception as e:
        print(22, type(e).__name__, e)
    try:
        print(23, (xs[1] % xs[2]) % 3)
    except Exception as e:
        print(23, type(e).__name__, e)
    try:
        print(24, xs[4] * d['r'])
    except Exception as e:
        print(24, type(e).__name__, e)
    try:
        print(25, xs[0] == d['p'])
    except Exception as e:
        print(25, type(e).__name__, e)
    try:
        print(26, (d['r'] % xs[1]) * -1)
    except Exception as e:
        print(26, type(e).__name__, e)
    try:
        print(27, (min(d['p'], d['r']), max(d['p'], d['r'])))
    except Exception as e:
        print(27, type(e).__name__, e)
    try:
        print(28, d['q'] * xs[1])
    except Exception as e:
        print(28, type(e).__name__, e)
    try:
        print(29, (min(xs[1], xs[2]), max(xs[1], xs[2])))
    except Exception as e:
        print(29, type(e).__name__, e)
    try:
        print(30, xs[0] - d['q'])
    except Exception as e:
        print(30, type(e).__name__, e)
    try:
        print(31, xs[0] // xs[5])
    except Exception as e:
        print(31, type(e).__name__, e)
    try:
        print(32, (xs[5] // xs[4]) - 2)
    except Exception as e:
        print(32, type(e).__name__, e)
    try:
        print(33, xs[1] + xs[5])
    except Exception as e:
        print(33, type(e).__name__, e)
    try:
        print(34, d['r'] / d['r'])
    except Exception as e:
        print(34, type(e).__name__, e)
    try:
        print(35, xs[3] + xs[5])
    except Exception as e:
        print(35, type(e).__name__, e)
    try:
        print(36, xs[3] / xs[1])
    except Exception as e:
        print(36, type(e).__name__, e)
    try:
        print(37, (d['p'] * xs[4]) // 3)
    except Exception as e:
        print(37, type(e).__name__, e)
    try:
        print(38, d['r'] + xs[5])
    except Exception as e:
        print(38, type(e).__name__, e)
    try:
        print(39, (abs(d['r']), -d['r'], int(d['r']), float(d['r'])))
    except Exception as e:
        print(39, type(e).__name__, e)
    v = -7 if len(xs) > 4 else 0.001
    w = xs[1] if v else xs[4]
    try:
        print(40, (min(w, xs[3]), max(w, xs[3])))
    except Exception as e:
        print(40, type(e).__name__, e)
    try:
        print(41, xs[1] // v)
    except Exception as e:
        print(41, type(e).__name__, e)
    try:
        print(42, w > v)
    except Exception as e:
        print(42, type(e).__name__, e)
    try:
        print(43, xs[2] - xs[5])
    except Exception as e:
        print(43, type(e).__name__, e)
    try:
        print(44, xs[0] >= w)
    except Exception as e:
        print(44, type(e).__name__, e)
    try:
        print(45, (abs(w), -w, int(w), float(w)))
    except Exception as e:
        print(45, type(e).__name__, e)
    try:
        print(46, xs[2] < w)
    except Exception as e:
        print(46, type(e).__name__, e)
    try:
        print(47, xs[0] * xs[4])
    except Exception as e:
        print(47, type(e).__name__, e)
    print(sum(xs), sorted(xs), max(xs), min(xs))


main()
