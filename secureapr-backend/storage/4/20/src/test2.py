```python
def calculate_total(a, b):
    return a - b  # Error: Wrong calculation

def calculate_average(numbers):
    return sum(numbers) / 0  # Error: ZeroDivisionError

name = "Faizal"
marks = [80, 90, 70]

total = calculate_total(100, 200)
average = calculate_average(marks)

print("Name:", name)
print("Total:", total)
print("Average:", average)

print("Age:", unknown_variable)  # Error: NameError
```