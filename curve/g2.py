from field.fp import Fp, p
from field.fp2 import Fp2, ksi
from field.fp6 import gamma
from curve.g1 import b


b2 = Fp2(b, Fp(0)) / ksi
x0 = 4965661367192848881


class G2:
    def __init__(self, x, y, z=Fp2(Fp(1), Fp(0))):
        self.X = x
        self.Y = y
        self.Z = z

    def __eq__(self, other):
        Z1 = self.Z
        Z2 = other.Z

        return self.X * Z2 ** 2 == other.X * Z1 ** 2 and self.Y * Z2 ** 3 == other.Y * Z1 ** 3

    
    def __add__(self, other):
        if self.Z == Fp2(Fp(0), Fp(0)):
            return other
        if other.Z == Fp2(Fp(0), Fp(0)):
            return self

        if self.X == other.X and self.Y == -other.Y:
            return G2(Fp2(Fp(0), Fp(0)), Fp2(Fp(1), Fp(0)), Fp2(Fp(0), Fp(0)))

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
        D = Fp2(Fp(2), Fp(0)) * ((X + B) ** 2 - A - C)
        E = Fp2(Fp(3), Fp(0)) * A
        F = E ** 2
        X3 = F - Fp2(Fp(2), Fp(0)) * D
        Y3 = E * (D - X3) - Fp2(Fp(8), Fp(0)) * C
        Z3 = Fp2(Fp(2), Fp(0)) * Y * Z

        return G2(X3, Y3, Z3)
    
    def _add(self, other):
        X1, Y1, Z1 =  self.X,  self.Y,  self.Z
        X2, Y2, Z2 = other.X, other.Y, other.Z

        U1 = X1 * Z2 ** 2
        U2 = X2 * Z1 ** 2

        S1 = Y1 * Z2 ** 3
        S2 = Y2 * Z1 ** 3

        H = U2 - U1
        R = S2 - S1

        X3 = R ** 2 - H ** 3 - Fp2(Fp(2), Fp(0)) * U1 * H ** 2
        Y3 = R * (U1 * H ** 2 - X3) - S1 * H ** 3
        Z3 = H * Z1 * Z2

        return G2(X3, Y3, Z3)

    def __neg__(self):
        return G2(self.X, -self.Y, self.Z)

    def __repr__(self):
        return f"G2({self.X}, {self.Y}, {self.Z})"
    
    def rescale(self):
        if self.Z == Fp2(Fp(0), Fp(0)):
            return G2(Fp2(Fp(0), Fp(0)), Fp2(Fp(1), Fp(0)), Fp2(Fp(0), Fp(0)))
        z_inv = self.Z ** -1
        self.X *= z_inv ** 2
        self.Y *= z_inv ** 3
        self.Z = Fp2(Fp(1), Fp(0))
    

    def __mul__(self, scalar):
        result = G2(Fp2(Fp(0), Fp(0)), Fp2(Fp(1), Fp(0)), Fp2(Fp(0), Fp(0)))
        addend = self

        while scalar:
            if scalar & 1:
                result += addend
            addend += addend
            scalar >>= 1

        return result
    
    def __rmul__(self, scalar):
        return self * scalar
    
    def is_infinity(self):
        return self.Z == Fp2(Fp(0), Fp(0))
    
    def to_affine(self):
        if self.Z == Fp2(Fp(0), Fp(0)):
            return (Fp2(Fp(0), Fp(0)), Fp2(Fp(1), Fp(0)))
        z_inv = self.Z ** -1
        x = self.X * z_inv ** 2
        y = self.Y * z_inv ** 3
        return (x, y)
    
    @staticmethod
    def from_affine(x, y):
        return G2(x, y, Fp2(Fp(1), Fp(0)))
    
    def on_curve(self):
        if self.Z == Fp2(Fp(0), Fp(0)):
            return True
        x, y = self.to_affine()
        return y ** 2 == x ** 3 + b2
    
    def frobenius(self):
        x, y = self.to_affine()
        x_frob = x.frobenius() * gamma(1, 2)
        y_frob = y.frobenius() * gamma(1, 3)
        return G2.from_affine(x_frob, y_frob)
    
    def in_sub_group(self):
        if self.is_infinity():
            return True
        F = self.frobenius()
        L = (6*x0**2) * self
        return L == F
    

g2 = G2(
    Fp2(
        Fp(10857046999023057135944570762232829481370756359578518086990519993285655852781),
        Fp(11559732032986387107991004021392285783925812861821192530917403151452391805634)
    ),
    Fp2(
        Fp(8495653923123431417604973247489272438418190587263600148770280649306958101930),
        Fp(4082367875863433681332203403145435568316851327593401208105741076214120093531)
    )
)
assert g2.on_curve()
assert g2.in_sub_group()

if __name__ == "__main__":
    # Test frobenius
    g2_frob = g2.frobenius()
    print(f"g2: {g2}")
    print(f"g2_frob: {g2_frob}")
    g2_frob_check = G2(g2.X ** p * gamma(1, 2), g2.Y ** p * gamma(1, 3))
    print(f"g2_frob_check: {g2_frob_check}")
    