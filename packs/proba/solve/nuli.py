import math

digits = str(math.factorial(100))
print(len(digits) - len(digits.rstrip("0")))
