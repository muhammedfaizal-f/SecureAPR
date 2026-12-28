```python
# SecureAPR Combined Error Test

def test():
    print(10 / 0)                 # ZeroDivisionError

def test2():
    print("Faizal" + 20)          # TypeError

def test3():
    print(unknown_variable)       # NameError

def test4():
    print([10, 20][5])            # IndexError

def test5():
    print(int("hello"))           # ValueError

def test6():
    data = {"name": "Faizal"}
    print(data["age"])            # KeyError

def test7():
    assert 10 == 20, "Wrong result"  # AssertionError

tests = [test, test2, test3, test4, test5, test6, test7]

for function in tests:
    try:
        function()
    except Exception as e:
        print(type(e).__name__, ":", e)
```