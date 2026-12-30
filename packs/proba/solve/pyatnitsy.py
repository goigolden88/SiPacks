import datetime

print(sum(datetime.date(2026, month, 13).weekday() == 4 for month in range(1, 13)))
