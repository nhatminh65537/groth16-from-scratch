from curve.g1 import G1
from curve.g2 import G2
from field.fp import Fp
from field.fp2 import Fp2
from field.fp6 import Fp6
from field.fp12 import Fp12


def _sparse_mul(f: Fp12, l: Fp12):
    f0, f1 = f.g, f.h
    c0, c1, c3 = l.g.a, l.h.a, l.h.b

    A = Fp6(c0 * f0.a, c0 * f0.b, c0 * f0.c)

    aa = c1 * f1.a
    bb = c3 * f1.b
    B = Fp6(aa + (c3 * f1.c).mul_by_ksi(), (f1.a + f1.b) * (c1 + c3) - aa - bb, f1.c * c1 + bb) 

    h0 = A + B.mul_by_v()
    h1 = (f0 + f1) * (Fp6(c0, Fp2(Fp(0), Fp(0)), Fp2(Fp(0), Fp(0))) + Fp6(c1, c3, Fp2(Fp(0), Fp(0)))) - A - B

    return Fp12(h0, h1)

def _double(R, P):
    X1, Y1, Z1 = R.X, R.Y, R.Z
    Xp, Yp = Fp2(P.X, Fp(0)), Fp2(P.Y, Fp(0))

    A = X1 ** 2
    B = Y1 ** 2
    C = B  ** 2
    D = Fp2(Fp(2), Fp(0)) * ((X1 + B) ** 2 - A - C)
    E = Fp2(Fp(3), Fp(0)) * A
    F = E ** 2
    X = F - Fp2(Fp(2), Fp(0)) * D
    Y = E * (D - X) - Fp2(Fp(8), Fp(0)) * C
    Z = Fp2(Fp(2), Fp(0)) * Y1 * Z1

    ZZ = Z1 ** 2
    C0 = Z * ZZ * Yp
    C1 = - E * ZZ * Xp
    C3 = E * X1 - Fp2(Fp(2), Fp(0)) * B

    R = G2(X, Y, Z)
    l = Fp12(
        Fp6(C0, Fp2(Fp(0), Fp(0)), Fp2(Fp(0), Fp(0))),
        Fp6(C1, C3, Fp2(Fp(0), Fp(0)))
    )
    return R, l


def _add(R, Q, P):
    X1, Y1, Z1 = R.X, R.Y, R.Z
    X2, Y2 = Q.X, Q.Y
    Xp, Yp = Fp2(P.X, Fp(0)), Fp2(P.Y, Fp(0))

    H = X2 * Z1 ** 2 - X1 
    R = Y2 * Z1 ** 3 - Y1
    HH = H ** 2
    HHH = H * HH
    U = X1 * HH
    S = Y1 * HHH
    X = R ** 2 - HHH - Fp2(Fp(2), Fp(0)) * U
    Y = R * (U - X) - S
    Z = H * Z1

    C0 = H * Z1 ** 3 * Yp
    C1 = - R * Z1 ** 2 * Xp
    C3 = R * X1 - Y1 * H
    R = G2(X, Y, Z)
    l = Fp12(
        Fp6(C0, Fp2(Fp(0), Fp(0)), Fp2(Fp(0), Fp(0))),
        Fp6(C1, C3, Fp2(Fp(0), Fp(0)))
    )
    return R, l


x0 = 4965661367192848881
# n  = 6*x0 + 2
# def signed_naf(n):
#     naf = []
#     while n > 0:
#         if n % 2 == 1:
#             ki = 2 - (n % 4)
#             n -= ki
#         else:
#             ki = 0
#         naf.append(ki)
#         n //= 2
#     return naf[::-1]
naf_n = [1, 0, -1, 0, 1, 0, 0, 0, -1, 0, -1, 0, 0, 0, -1, 0, 1, 0, -1, 0, 0, -1, 0, 0, 0, 0, 0, 1, 0, 0, -1, 0, 1, 0, 0, -1, 0, 0, 0, 0, -1, 0, 1, 0, 0, 0, -1, 0, -1, 0, 0, 1, 0, 0, 0, -1, 0, 0, -1, 0, 1, 0, 1, 0, 0, 0]


def miller_loop(P, Q):
    assert isinstance(P, G1)
    assert isinstance(Q, G2)
    assert Q.in_sub_group()
    P.rescale()
    Q.rescale()

    R = Q
    f = Fp12(Fp6(Fp2(Fp(1))))
    for i in naf_n[1:]:
        R, l = _double(R, P)
        f = _sparse_mul(f*f, l)
        if i == 1:
            R, l = _add(R, Q, P)
            f = _sparse_mul(f, l)
        elif i == -1:
            R, l = _add(R, -Q, P)
            f = _sparse_mul(f, l)

    Qp = Q.frobenius()
    R, l = _add(R, Qp, P)
    f = _sparse_mul(f, l)

    Qpp = - Qp.frobenius()
    R, l = _add(R, Qpp, P)
    f = _sparse_mul(f, l)
    
    return f


if __name__ == "__main__":
    # Test with random points
    from curve.g1 import g1
    from curve.g2 import g2
    P = g1 * 123456789
    Q = g2 * 987654321
    result = miller_loop(P, Q)
    print(result)