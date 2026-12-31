def main():
    xs = [12, 1, 1]
    xs.append(0.001)
    xs.append(-12.25)
    xs.append(3.75)
    d = {'p': 12, 'q': 1}
    d['r'] = 0.001
    d['p'] += -12.25
    print(xs, d)
    try:
        print(0, xs[4] - xs[2])
    except Exception as e:
        print(0, type(e).__name__, e)
    try:
        print(1, xs[3] + xs[4])
    except Exception as e:
        print(1, type(e).__name__, e)
    try:
        print(2, round(xs[1]))
    except Exception as e:
        print(2, type(e).__name__, e)
    try:
        print(3, xs[0] == d['r'])
    except Exception as e:
        print(3, type(e).__name__, e)
    try:
        print(4, xs[4] + d['q'])
    except Exception as e:
        print(4, type(e).__name__, e)
    try:
        print(5, d['p'] % d['q'])
    except Exception as e:
        print(5, type(e).__name__, e)
    try:
        print(6, xs[4] // xs[3])
    except Exception as e:
        print(6, type(e).__name__, e)
    try:
        print(7, xs[5] % xs[0])
    except Exception as e:
        print(7, type(e).__name__, e)
    try:
        print(8, xs[5] > xs[0])
    except Exception as e:
        print(8, type(e).__name__, e)
    try:
        print(9, d['q'] + d['r'])
    except Exception as e:
        print(9, type(e).__name__, e)
    try:
        print(10, xs[5] >= xs[3])
    except Exception as e:
        print(10, type(e).__name__, e)
    try:
        print(11, d['p'] + xs[0])
    except Exception as e:
        print(11, type(e).__name__, e)
    try:
        print(12, (min(d['q'], d['q']), max(d['q'], d['q'])))
    except Exception as e:
        print(12, type(e).__name__, e)
    try:
        print(13, (min(xs[0], d['r']), max(xs[0], d['r'])))
    except Exception as e:
        print(13, type(e).__name__, e)
    try:
        print(14, xs[2] + xs[0])
    except Exception as e:
        print(14, type(e).__name__, e)
    try:
        print(15, xs[3] + xs[2])
    except Exception as e:
        print(15, type(e).__name__, e)
    try:
        print(16, (min(xs[4], xs[4]), max(xs[4], xs[4])))
    except Exception as e:
        print(16, type(e).__name__, e)
    try:
        print(17, xs[0] % xs[0])
    except Exception as e:
        print(17, type(e).__name__, e)
    try:
        print(18, xs[3] // xs[4])
    except Exception as e:
        print(18, type(e).__name__, e)
    try:
        print(19, d['q'] % d['r'])
    except Exception as e:
        print(19, type(e).__name__, e)
    try:
        print(20, d['q'] < xs[1])
    except Exception as e:
        print(20, type(e).__name__, e)
    try:
        print(21, xs[2] + xs[0])
    except Exception as e:
        print(21, type(e).__name__, e)
    try:
        print(22, (d['q'] // d['q']) * 2)
    except Exception as e:
        print(22, type(e).__name__, e)
    try:
        print(23, round(xs[1]))
    except Exception as e:
        print(23, type(e).__name__, e)
    try:
        print(24, (xs[2] - d['r']) - 0.5)
    except Exception as e:
        print(24, type(e).__name__, e)
    try:
        print(25, d['q'] + d['p'])
    except Exception as e:
        print(25, type(e).__name__, e)
    try:
        print(26, (d['p'] // d['p']) // 2)
    except Exception as e:
        print(26, type(e).__name__, e)
    try:
        print(27, d['p'] == xs[0])
    except Exception as e:
        print(27, type(e).__name__, e)
    try:
        print(28, d['p'] >= xs[3])
    except Exception as e:
        print(28, type(e).__name__, e)
    try:
        print(29, round(d['p']))
    except Exception as e:
        print(29, type(e).__name__, e)
    try:
        print(30, d['r'] > xs[0])
    except Exception as e:
        print(30, type(e).__name__, e)
    try:
        print(31, xs[2] / xs[5])
    except Exception as e:
        print(31, type(e).__name__, e)
    try:
        print(32, xs[0] // xs[5])
    except Exception as e:
        print(32, type(e).__name__, e)
    try:
        print(33, xs[2] != xs[1])
    except Exception as e:
        print(33, type(e).__name__, e)
    try:
        print(34, xs[3] - d['r'])
    except Exception as e:
        print(34, type(e).__name__, e)
    try:
        print(35, round(xs[2]))
    except Exception as e:
        print(35, type(e).__name__, e)
    try:
        print(36, d['q'] + xs[0])
    except Exception as e:
        print(36, type(e).__name__, e)
    try:
        print(37, (min(xs[4], xs[4]), max(xs[4], xs[4])))
    except Exception as e:
        print(37, type(e).__name__, e)
    try:
        print(38, xs[0] + xs[1])
    except Exception as e:
        print(38, type(e).__name__, e)
    try:
        print(39, round(d['r']))
    except Exception as e:
        print(39, type(e).__name__, e)
    v = 1 if len(xs) > 5 else 3.75
    w = xs[1] if v else xs[4]
    try:
        print(40, v * xs[3])
    except Exception as e:
        print(40, type(e).__name__, e)
    try:
        print(41, xs[0] + w)
    except Exception as e:
        print(41, type(e).__name__, e)
    try:
        print(42, xs[2] + xs[5])
    except Exception as e:
        print(42, type(e).__name__, e)
    try:
        print(43, (min(xs[1], xs[5]), max(xs[1], xs[5])))
    except Exception as e:
        print(43, type(e).__name__, e)
    try:
        print(44, w // xs[4])
    except Exception as e:
        print(44, type(e).__name__, e)
    try:
        print(45, round(w))
    except Exception as e:
        print(45, type(e).__name__, e)
    try:
        print(46, xs[2] - xs[3])
    except Exception as e:
        print(46, type(e).__name__, e)
    try:
        print(47, v / xs[5])
    except Exception as e:
        print(47, type(e).__name__, e)
    print(sum(xs), sorted(xs), max(xs), min(xs))


main()
