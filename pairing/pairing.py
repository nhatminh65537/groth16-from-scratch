from pairing.final_exp import final_exp
from pairing.miller import miller_loop

def ate_pairing(Q, P):
    f = miller_loop(P, Q)
    return final_exp(f)


if __name__ == "__main__":
    from curve.g1 import g1
    from curve.g2 import g2
    P = g1 * 123456789
    Q = g2 * 987654321
    e = ate_pairing(Q, P)
    print("e(Q, P) =", e.transform_to_w_basis())
    a = 123456789
    b = 987654321
    e1 = ate_pairing(Q * b, P * a)
    e2 = e ** (a * b)
    assert e1 == e2

    from py_ecc.optimized_bn128 import pairing, G1, G2, multiply
    P_py_ecc = multiply(G1, 123456789)
    Q_py_ecc = multiply(G2, 987654321)
    e_py_ecc = pairing(Q_py_ecc, P_py_ecc)
    print("py_ecc e(Q, P) =", e_py_ecc)