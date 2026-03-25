values = []
pattern = [28.1]*10 + [28.2]*10 + [28.3]*10 + [28.4]*10 + [28.5]*10
while len(values) < 360:
    values.extend(pattern)

values = values[:360]
print(len(values))   # MUST print 360
print(values)
