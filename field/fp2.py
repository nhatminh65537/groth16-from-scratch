from .fp import Fp, p

class Fp2:
    def __init__(self, a=Fp(), b=Fp()):
        self.a : Fp = a
        self.b : Fp = b

    def __add__(self, other):
        return Fp2(self.a + other.a, self.b + other.b)
    
    def __sub__(self, other):
        return Fp2(self.a - other.a, self.b - other.b)
    
    def __mul__(self, other):
        if self == other:
            return Fp2((self.a + self.b) * (self.a - self.b), Fp(2) * self.a * self.b)
        p1 = self.a * other.a
        p2 = self.b * other.b
        p3 = (self.a + self.b) * (other.a + other.b)
        return Fp2(p1 - p2, p3 - p1 - p2)

    def frobenius(self, e=1):
        return Fp2(self.a, Fp((-1) ** e) * self.b)
    
    def inv(self):
        denominator = self.a * self.a + self.b * self.b
        return Fp2(self.a / denominator, - self.b / denominator)
    
    def __pow__(self, exponent):
        if exponent < 0:
            return self.inv() ** (- exponent)
        result = Fp2(Fp(1), Fp(0))
        base = self
        while exponent > 0:
            if exponent & 1:
                result *= base
            base *= base
            exponent >>= 1

        return result
    
    def __truediv__(self, other):
        return self * other.inv()
    
    def __neg__(self):
        return Fp2(- self.a, - self.b)
    
    def __eq__(self, other):
        return self.a == other.a and self.b == other.b
    
    def __repr__(self):
        return f"Fp2({self.a}, {self.b})"
    
    def mul_by_ksi(self):
        return Fp2(Fp(9) * self.a - self.b, Fp(9) * self.b + self.a)


ksi = Fp2(Fp(9), Fp(1))

if __name__ == "__main__":
    a = Fp2(Fp(int("1")), Fp(int("2")))
    b = Fp2(Fp(int("3")), Fp(int("4")))
    print(f"{a = }")
    print(f"{b = }")
    print(f"{a + b = }")
    print(f"{a - b = }")
    print(f"{a * b = }")
    print(f"{a ** 3 = }")
    print(f"{a.inv() = }")
    print(f"{a.mul_by_ksi() = }")
    print(f"{a / b = }")

    print(f"{a.frobenius() = }")
    print(f"{a ** p = }")

    from py_ecc.fields import optimized_bn128_FQ2 as py_ecc_FQ2
    a_py_ecc = py_ecc_FQ2([a.a.value, a.b.value])
    b_py_ecc = py_ecc_FQ2([b.a.value, b.b.value])
    print(f"{a_py_ecc + b_py_ecc = }")
    print(f"{a_py_ecc - b_py_ecc = }")
    print(f"{a_py_ecc * b_py_ecc = }")
    print(f"{a_py_ecc ** 3 = }")
    print(f"{a_py_ecc.inv() = }")