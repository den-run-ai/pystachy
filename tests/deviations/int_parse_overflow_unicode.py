# Documented deviation: int() of a string of decimal digits that are not ASCII, whose value needs
# more than 64 bits, raises OverflowError where CPython would return a big int, as for ASCII digits.
print(int("\u0669\u0662\u0662\u0663\u0663\u0667\u0662\u0660\u0663\u0666\u0668\u0665\u0664\u0667\u0667\u0665\u0668\u0660\u0667"), int("-\uff19\uff12\uff12\uff13\uff13\uff17\uff12\uff10\uff13\uff16\uff18\uff15\uff14\uff17\uff17\uff15\uff18\uff10\uff18"))
print(int("\u3000\U0001d7d7\U0001d7d0\U0001d7d0\U0001d7d1\U0001d7d1\U0001d7d5\U0001d7d0\U0001d7ce\U0001d7d1\U0001d7d4\U0001d7d6\U0001d7d3\U0001d7d2\U0001d7d5\U0001d7d5\U0001d7d3\U0001d7d6\U0001d7ce\U0001d7d6"))
