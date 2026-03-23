from curve.g1 import G1
from curve.g2 import G2
from field.fr import Fr
from field.fp import Fp
from field.fp2 import Fp2
from circuit.qap import poly_add, poly_scale, poly_mul, poly_eval, poly_divmod, poly_sub
from os import urandom

def prove(
        witness: list[Fr],
        u_1: dict[int, G1],
        v_1: dict[int, G1],
        v_2: dict[int, G2],
        delta_1: G1,
        delta_2: G2,
        alpha_1: G1,
        beta_1: G1,
        beta_2: G2,
        buavwt_delta_1: dict[int, G1],
        tau_t_1: dict[int, G1],
        u = dict[int, list[Fr]],
        v = dict[int, list[Fr]],
        w = dict[int, list[Fr]],
        t = list[Fr],
        verbose: bool = False,
    ) -> tuple[G1, G1, G1]:
    r = Fr.sample()
    s = Fr.sample()

    while s == Fr(0):
        s = Fr.sample()
    while r == Fr(0):
        r = Fr.sample()

    A_1 = alpha_1 + delta_1 * r.value
    B_1 =  beta_1 + delta_1 * s.value
    B_2 =  beta_2 + delta_2 * s.value

    for i, w_i in enumerate(witness):
        A_1 += u_1[i] * w_i.value
        B_1 += v_1[i] * w_i.value
        B_2 += v_2[i] * w_i.value

    U = [Fr(0)]
    for i, u_i in u.items():
        U_i = poly_scale(u_i, witness[i])
        U   = poly_add(U, U_i)

    V = [Fr(0)]
    for i, v_i in v.items():
        V_i = poly_scale(v_i, witness[i])
        V   = poly_add(V, V_i)
    
    W = [Fr(0)]
    for i, w_i in w.items():
        W_i = poly_scale(w_i, witness[i])
        W   = poly_add(W, W_i)

    P = poly_mul(U, V)
    P = poly_sub(P, W)


    assert poly_eval(P, Fr(1)) == poly_eval(t, Fr(1)), "P(1) must equal t(1)"

    H, R = poly_divmod(P, t)
    if verbose:
        print(f"H: {H}")
        print(f"R: {R}")
    assert R == [], "R must be zero"

    C_1 = s.value * A_1 + r.value * B_1 - r.value*s.value*delta_1
    for i, buavwt in buavwt_delta_1.items():
        C_1 += buavwt * witness[i].value
    
    for i, tau_t_i in tau_t_1.items():
        C_1 += tau_t_i * H[i].value

    return A_1, B_2, C_1


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description="Generate a proof for a given witness and proving key.")
    parser.add_argument("--witness", help="Path to witness file (JSON)")
    parser.add_argument("--key", help="Path to proving key file (JSON)")
    parser.add_argument("--qap", help="Path to QAP file (JSON)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose output")
    parser.add_argument("--output", "-o", help="Path to output file (JSON)", default="./proof.json")
    args = parser.parse_args()
    with open(args.witness, "r") as f:
        witness = json.load(f)
    with open(args.key, "r") as f:
        proving_key = json.load(f)
    with open(args.qap, "r") as f:
        qap = json.load(f)

    def int_to_fr(poly: list[int]) -> list[Fr]:
        return [Fr(c) for c in poly]

    witness = witness['witness']
    witness = int_to_fr(witness)

    u_1 = {int(k): eval(v) for k, v in proving_key['u_1'].items()}
    v_1 = {int(k): eval(v) for k, v in proving_key['v_1'].items()}
    v_2 = {int(k): eval(v) for k, v in proving_key['v_2'].items()}
    delta_1 = eval(proving_key['delta_1'])
    delta_2 = eval(proving_key['delta_2'])
    alpha_1 = eval(proving_key['alpha_1'])
    beta_1 = eval(proving_key['beta_1'])
    beta_2 = eval(proving_key['beta_2'])
    buavwt_delta_1 = {int(k): eval(v) for k, v in proving_key['buavwt_delta_1'].items()}
    tau_t_1 = {int(k): eval(v) for k, v in proving_key['tau_t_1'].items()}

    p = qap['num_public']
    n = qap['num_constraints']
    
    t = int_to_fr(qap['target'])
    u = {int(k): int_to_fr(v) for k, v in qap['u'].items()}
    v = {int(k): int_to_fr(v) for k, v in qap['v'].items()}
    w = {int(k): int_to_fr(v) for k, v in qap['w'].items()}

    A_1, B_2, C_1 = prove(
        witness=witness,
        u_1=u_1,
        v_1=v_1,
        v_2=v_2,
        delta_1=delta_1,
        delta_2=delta_2,
        alpha_1=alpha_1,
        beta_1=beta_1,
        beta_2=beta_2,
        buavwt_delta_1=buavwt_delta_1,
        tau_t_1=tau_t_1,
        u=u,
        v=v,
        w=w,
        t=t,
        verbose=True,
    )
    print("Proof:")
    print(f"A_1: {A_1}")
    print(f"B_2: {B_2}")
    print(f"C_1: {C_1}")

    with open(args.output, "w") as f:
        json.dump({
            "A_1": str(A_1),
            "B_2": str(B_2),
            "C_1": str(C_1),
        }, f, indent=2)
    print(f"Proof written to {args.output}")

    