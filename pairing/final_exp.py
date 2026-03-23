from field.fp12 import Fp12
from field.fp6 import Fp6
from field.fp2 import Fp2
from field.fp import Fp
from pairing.miller import x0

def _cyc_sq(f: Fp12):
    # g^2 = vh^2 + 1
    g, h = f.g, f.h
    return Fp12(
        Fp6(Fp2(Fp(1))) + (Fp6(Fp2(Fp(2)))*h**2).mul_by_v(),
        Fp6(Fp2(Fp(2)))*g*h
    )

def _pow(f: Fp12, exponent):
    if exponent < 0:
        return _pow(f.conjugate(), - exponent)
    result = Fp12(Fp6(Fp2(Fp(1))), Fp6(Fp2(Fp(0))))
    base = f
    while exponent > 0:
        if exponent & 1:
            result *= base
        base = _cyc_sq(base)
        exponent >>= 1
    return result

def _easy_part(f: Fp12):
    f = f.conjugate() * f.inv()
    return f.frobenius(2) * f

def _hard_part(f: Fp12):
    a0 = f
    a1 = _pow(a0, x0)
    a2 = _pow(a1, x0)
    a3 = _pow(a2, x0)

    a1_p6 = _pow(a1, 6)
    a2_p6 = _pow(a2, 6)
    a2_p18 = _pow(a2_p6, 3)
    a3_m36 = _pow(a3, -36)

    l0 = _pow(a0, -2) * _pow(a1_p6, -3) * _pow(a2_p18, -1) * _pow(a2_p6, -2) * a3_m36
    l1 = a0 * _pow(a1_p6, -2) * _pow(a2_p18, -1) * a3_m36
    l2 = a0 * a2_p6
    l3 = a0

    r0 = l0
    r1 = l1.frobenius(1)
    r2 = l2.frobenius(2)
    r3 = l3.frobenius(3)

    return r0 * r1 * r2 * r3

def final_exp(f: Fp12):

    f = _easy_part(f)
    f = _hard_part(f)

    return f
    

if __name__ == "__main__":
    a = Fp12.transform_to_tower_basis(
        [Fp(1337), Fp(0), Fp(0), Fp(0), Fp(0), Fp(0), Fp(0), Fp(0), Fp(0), Fp(0), Fp(0), Fp(1337)]
    )
    print("final_exp(a) =", final_exp(a).transform_to_w_basis())

    from py_ecc.fields import optimized_bn128_FQ12 as py_ecc_FQ12
    p = 21888242871839275222246405745257275088696311157297823662689037894645226208583
    r = 21888242871839275222246405745257275088548364400416034343698204186575808495617
    a_py_ecc = py_ecc_FQ12([1337, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1337])
    a_pow = a_py_ecc ** ((p ** 12 - 1) // r)
    print("py_ecc final_exp(a) =", a_pow)
