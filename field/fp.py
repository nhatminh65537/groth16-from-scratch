p = 21888242871839275222246405745257275088696311157297823662689037894645226208583

class Fp:
    def __init__(self, value=0):
        self.value = value % p

    def __add__(self, other):
        return Fp(self.value + other.value)
    
    def __sub__(self, other):
        return Fp(self.value - other.value)
    
    def __mul__(self, other):
        return Fp(self.value * other.value)
    
    def __pow__(self, exponent):
        return Fp(pow(self.value, exponent, p))
    
    def __truediv__(self, other):
        return self * other ** -1
    
    def __neg__(self):
        return Fp(- self.value)
    
    def __eq__(self, other):
        return self.value == other.value
        
    def __repr__(self):
        return f"Fp({self.value})"

if __name__ == "__main__":
    a = Fp(int("1"))
    b = Fp(int("2"))
    print(f"{a = }")
    print(f"{b = }")
    print(f"{a + b = }")
    print(f"{a - b = }")
    print(f"{a * b = }")
    print(f"{a ** 3 = }")
    print(f"{a / b = }")

    from py_ecc.fields import optimized_bn128_FQ as py_ecc_FQ
    a_py_ecc = py_ecc_FQ(a.value)
    b_py_ecc = py_ecc_FQ(b.value)
    print(f"{a_py_ecc + b_py_ecc = }")
    print(f"{a_py_ecc - b_py_ecc = }")
    print(f"{a_py_ecc * b_py_ecc = }")
    print(f"{a_py_ecc ** 3 = }")
    print(f"{a_py_ecc / b_py_ecc = }")