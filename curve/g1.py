from field.fp import Fp


class G1:
    def __init__(self, x, y, z=Fp(1)):
        self.X : Fp = x
        self.Y : Fp = y
        self.Z : Fp = z

    def __eq__(self, other):
        Z1 = self.Z
        Z2 = other.Z

        return self.X * Z2 ** 2 == other.X * Z1 ** 2 and self.Y * Z2 ** 3 == other.Y * Z1 ** 3

    
    def __add__(self, other):
        if self.Z == Fp(0):
            return other
        if other.Z == Fp(0):
            return self
    
        if self.X == other.X and self.Y == - other.Y:
            return G1(Fp(0), Fp(1), Fp(0))

        if self == other:
            return self._double()
        return self._add(other)
    
    def _double(self):
        X = self.X
        Y = self.Y
        Z = self.Z

        A = X ** 2
        B = Y ** 2
        C = B ** 2
        D = Fp(2) * ((X + B) ** 2 - A - C)
        E = Fp(3) * A
        F = E ** 2
        X3 = F - Fp(2) * D
        Y3 = E * (D - X3) - Fp(8) * C
        Z3 = Fp(2) * Y * Z

        return G1(X3, Y3, Z3)
    
    def _add(self, other):
        X1, Y1, Z1 =  self.X,  self.Y,  self.Z
        X2, Y2, Z2 = other.X, other.Y, other.Z

        U1 = X1 * Z2 ** 2
        U2 = X2 * Z1 ** 2

        S1 = Y1 * Z2 ** 3
        S2 = Y2 * Z1 ** 3

        H = U2 - U1
        R = S2 - S1

        X3 = R ** 2 - H ** 3 - Fp(2) * U1 * H ** 2
        Y3 = R * (U1 * H ** 2 - X3) - S1 * H ** 3
        Z3 = H * Z1 * Z2

        return G1(X3, Y3, Z3)
    
    def __neg__(self):
        return G1(self.X, -self.Y, self.Z)

    def __repr__(self):
        return f"G1({self.X}, {self.Y}, {self.Z})"
    
    def rescale(self):
        if self.Z == Fp(0):
            return G1(Fp(0), Fp(1), Fp(0))
        z_inv = self.Z ** -1
        self.X *= z_inv ** 2
        self.Y *= z_inv ** 3
        self.Z = Fp(1)
    

    def __mul__(self, scalar):
        result = G1(Fp(0), Fp(1), Fp(0))
        addend = self

        while scalar:
            if scalar & 1:
                result += addend
            addend += addend
            scalar >>= 1

        return result
    
    def __sub__(self, other):
        return self + (-other)
    
    def __rmul__(self, scalar):
        return self * scalar
    

    def is_infinity(self):
        return self.Z == Fp(0)
    
    def to_affine(self):
        if self.Z == Fp(0):
            return (Fp(0), Fp(1))
        z_inv = self.Z ** -1
        x = self.X * z_inv ** 2
        y = self.Y * z_inv ** 3
        return (x, y)
    
    @staticmethod
    def from_affine(x, y):
        return G1(x, y, Fp(1))
    
    def on_curve(self):
        if self.Z == Fp(0):
            return True
        x, y = self.to_affine()
        return y ** 2 == x ** 3 + b
    

r = 21888242871839275222246405745257275088548364400416034343698204186575808495617
b = Fp(3)
g1 = G1(Fp(1), Fp(2))
assert g1.on_curve()
assert (r * g1).is_infinity()


if __name__ == "__main__":
    import random
    P = g1 * random.randint(1, 1000)
    Q = g1 * random.randint(1, 1000)
    R = P + Q
    D = P + P
    T = P * 137
    R.rescale()
    D.rescale()
    T.rescale()
    print(R)
    print(D)
    print(T)

    from field.fp import p
    from sage.all import GF, EllipticCurve
    Fp_sage = GF(p)
    E = EllipticCurve(Fp_sage, [0, 3])
    P.rescale()
    Q.rescale()
    P_sage = E(P.X.value, P.Y.value)
    Q_sage = E(Q.X.value, Q.Y.value)
    R_sage = P_sage + Q_sage
    D_sage = P_sage + P_sage
    T_sage = P_sage * 137
    print(R_sage)
    print(D_sage)
    print(T_sage)
