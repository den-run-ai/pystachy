# calendar (CPython's module, adapted: lib/calendar.py): the module's functions (isleap, leapdays,
# weekday, also of years outside 1..9999, monthrange, monthcalendar, month, calendar, prmonth,
# prcal, weekheader, setfirstweekday and firstweekday, timegm, format and formatstring), the
# Month and Day enums and their global names, the names of months and days (len(), indexing and
# iteration), Calendar's iterators and matrices, TextCalendar and HTMLCalendar (also a subclass's
# overrides and CSS classes), formatyearpage() in two encodings, and IllegalMonthError (a
# ValueError and an IndexError) and IllegalWeekdayError, with CPython's messages
import calendar
from calendar import Calendar, HTMLCalendar, TextCalendar

print(calendar.isleap(2000), calendar.isleap(1900), calendar.isleap(2024), calendar.isleap(2023))
print(calendar.leapdays(2010, 2010), calendar.leapdays(2010, 2011), calendar.leapdays(2012, 2013),
      calendar.leapdays(1997, 2020), calendar.leapdays(-400, 400))
print(calendar.weekday(2024, 2, 29), calendar.weekday(1, 1, 1), calendar.weekday(9999, 12, 31),
      calendar.weekday(10000, 1, 1), calendar.weekday(0, 1, 1), calendar.weekday(-1, 12, 31))
print(repr(calendar.weekday(2004, 1, 1)), calendar.weekday(2004, 1, 1) == calendar.THURSDAY)
for year, month in ((2004, 1), (2004, 2), (2010, 2), (2004, 12), (2023, 4)):
    print(calendar.monthrange(year, month), calendar.monthcalendar(year, month)[0])
for bad in (0, 13, -1):
    try:
        calendar.monthrange(2004, bad)
    except calendar.IllegalMonthError as e:
        print("IllegalMonthError", e, e.month, isinstance(e, ValueError), isinstance(e, IndexError))
try:
    TextCalendar().formatmonth(2017, 13)
except IndexError as e:
    print("IndexError", e)
try:
    HTMLCalendar().formatmonthname(2017, 0)
except ValueError as e:
    print("ValueError", e)
print(issubclass(calendar.IllegalMonthError, ValueError), issubclass(calendar.IllegalMonthError, IndexError))

# the first weekday: the module's calendar and its error
print(calendar.firstweekday())
for bad in (-1, 7, 123):
    try:
        calendar.setfirstweekday(bad)
    except calendar.IllegalWeekdayError as e:
        print("IllegalWeekdayError", e, e.weekday, isinstance(e, ValueError))
calendar.setfirstweekday(calendar.SUNDAY)
print(calendar.firstweekday(), calendar.weekheader(2), calendar.weekheader(9))
print(calendar.month(2024, 3))
calendar.setfirstweekday(calendar.MONDAY)
print(calendar.firstweekday(), calendar.week([(1, 0), (2, 1), (3, 2), (4, 3), (5, 4), (6, 5), (7, 6)], 3))

# the enums and the names of months and days
print(calendar.JANUARY, calendar.DECEMBER, repr(calendar.MARCH), calendar.Month(5).name, len(calendar.Month))
print(calendar.MONDAY, calendar.SUNDAY, repr(calendar.FRIDAY), calendar.Day(2).name, [d.name for d in calendar.Day])
print(list(calendar.month_name), list(calendar.month_abbr))
print(list(calendar.day_name), list(calendar.day_abbr))
print(len(calendar.month_name), len(calendar.day_abbr), calendar.month_name[0] == "", calendar.day_name[-1],
      calendar.month_abbr[12], len(set(calendar.day_name)), list(reversed(list(calendar.day_abbr))))
for names in (calendar.day_abbr, calendar.day_name):
    try:
        print(names[10])
    except IndexError as e:
        print("IndexError", e)

# Calendar's iterators and matrices
c = Calendar()
print(c.getfirstweekday(), c.firstweekday, list(c.iterweekdays()), list(Calendar(3).iterweekdays()))
print(list(c.itermonthdays(2004, 2)), list(Calendar(6).itermonthdays(2004, 2)))
print(list(c.itermonthdays2(2004, 2))[:9])
print(list(c.itermonthdays3(2004, 2))[:3], list(c.itermonthdays3(1, 1))[:2], list(c.itermonthdays3(9999, 12))[-2:])
print(list(c.itermonthdays4(2004, 2))[:3])
print(list(c.itermonthdates(2004, 2))[:2], c.monthdatescalendar(2004, 2)[-1][-1])
print(c.monthdays2calendar(2010, 2), c.monthdayscalendar(2010, 2))
print(c.yeardayscalendar(2004)[0][1], len(c.yeardays2calendar(2004, 4)), len(c.yeardatescalendar(2004, 2)))
c.setfirstweekday(6)
print(c.firstweekday, c.monthdayscalendar(2004, 2))
c.firstweekday = 9
print(c.firstweekday, c.getfirstweekday(), list(c.iterweekdays()))

# TextCalendar
t = TextCalendar()
print(t.formatweekheader(2), "|", t.formatweekheader(9), "|", t.formatweekheader(1))
print(t.formatmonthname(2004, 1, 20), "|", t.formatmonthname(2004, 1, 20, False), "|")
print(t.formatday(0, 0, 3) + "|" + t.formatday(5, 0, 3) + "|" + t.formatweek([(1, 0), (2, 1)], 2) + "|")
print(t.formatmonth(2004, 1))
print(t.formatmonth(0, 2))
print(t.formatmonth(2024, 2, 3, 2))
print(TextCalendar(6).formatmonth(2024, 2))
print(calendar.calendar(2004))
print(t.formatyear(2009, 3, 2, 4, 4))
print(t.formatyear(1, m=6))
t.prweek([(1, 0), (2, 1), (3, 2), (4, 3), (5, 4), (6, 5), (7, 6)], 1)
print("|")
t.prmonth(2004, 1)
calendar.prmonth(1999, 12, 3)
calendar.prcal(2023, w=2, l=1, c=4, m=4)
calendar.format(["1", "2", "3"], colwidth=3, spacing=1)
print(calendar.formatstring(["a", "bb", "ccc"], 5, 2) + "|")


class MyText(TextCalendar):
    def formatday(self, day: int, weekday: int, width: int) -> str:
        return ("*" if weekday >= 5 and day else "") + super().formatday(day, weekday, width)


print(MyText().formatmonth(2024, 6))

# HTMLCalendar
h = HTMLCalendar()
print(h.formatday(0, 0), h.formatday(3, 6), h.formatweek([(0, 0), (1, 1)]), h.formatweekday(2))
print(h.formatweekheader())
print(h.formatmonthname(2004, 1), h.formatmonthname(2004, 1, withyear=False))
print(h.formatmonth(2004, 2))
print(h.formatmonth(2004, 2, withyear=False))
print(h.formatyear(2004, 4))
page = h.formatyearpage(2004)
print(len(page), page[:160])
print(h.formatyearpage(2004, encoding="ascii")[:60], h.formatyearpage(2004, 2, None, "utf-8") == h.formatyearpage(2004, 2, None))
print(h.formatyearpage(2010, width=6, css="other.css")[-200:])
print(HTMLCalendar.cssclasses, HTMLCalendar.cssclasses_weekday_head, h.cssclass_noday, h.cssclass_year)


class CustomHTML(HTMLCalendar):
    cssclasses = ["day"] * 7
    cssclass_month_head = "text-center month-head"
    cssclass_month = "text-center month"
    cssclass_year = "text-italic"
    cssclass_year_head = "lead"


custom = CustomHTML()
print(custom.formatmonthname(2017, 5), custom.formatday(5, 2))
print(custom.formatmonth(2017, 5)[:80], custom.formatyear(2017)[:120])

# timegm
print(calendar.timegm((2024, 2, 29, 12, 30, 15)), calendar.timegm((1970, 1, 1, 0, 0, 0, 3, 1, 0)),
      calendar.timegm((1969, 12, 31, 23, 59, 59)), calendar.timegm((2004, 1, 1, 0, 0, 0, 0, 0, -1)))
print(calendar.EPOCH, calendar.mdays, calendar.error is ValueError)

# members of Month and Day as arguments
print(calendar.monthrange(2024, calendar.FEBRUARY), calendar.monthcalendar(2024, calendar.MARCH)[0],
      calendar.weekday(2024, calendar.JULY, 4))
print(TextCalendar(calendar.SUNDAY).formatmonth(2024, calendar.MAY))
print(Calendar(firstweekday=calendar.WEDNESDAY).firstweekday, list(Calendar(calendar.FRIDAY).iterweekdays()))
t2 = TextCalendar()
t2.setfirstweekday(calendar.SATURDAY)
print(t2.firstweekday, t2.formatweekheader(3), t2.monthdayscalendar(2024, calendar.SEPTEMBER)[0])
print(HTMLCalendar().formatmonthname(2020, calendar.JUNE), HTMLCalendar().formatweekday(calendar.TUESDAY))
