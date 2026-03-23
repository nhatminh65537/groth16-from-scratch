from sympy import beta

from curve.g1 import G1, g1
from curve.g2 import G2, g2
from field.fr import Fr
from circuit.qap import poly_scale, poly_add, Poly, poly_eval
from os import urandom

from pairing.pairing import ate_pairing

def setup(
        n: int, # number of constraints
        p: int, # number of public inputs
        t: list[int],
        u: dict[int, list[int]], 
        v: dict[int, list[int]], 
        w: dict[int, list[int]],
        verbose: bool = False
    ) -> tuple[list[G1], list[G2]]:

    tau   = Fr.sample()
    alpha = Fr.sample()
    beta  = Fr.sample()
    gamma = Fr.sample()
    while True:
        delta = Fr.sample()
        if delta != gamma:
            break

    if verbose:
        print("Generating [alpha]_1, [beta]_2, [gamma]_2, [delta]_2, [delta]_1, [beta]_1 ...")
    alpha_1 = alpha.value * g1
    beta_2  = beta.value * g2
    gamma_2 = gamma.value * g2
    delta_2 = delta.value * g2
    delta_1 = delta.value * g1
    beta_1 = beta.value * g1
    
    if verbose:
        print("Generating [tau^i]_1 ...")
    tau_1 = {0: g1}
    for i in range(1, n):
        tau_1[i] = tau_1[i-1] * tau.value

    if verbose:
        print("Generating [tau^i]_2 ...")
    tau_2 = {0: g2}
    for i in range(1, n):
        tau_2[i] = tau_2[i-1] * tau.value

    if verbose:
        print("Generating [u_i]_1 ...")
    u_1 = {i: poly_eval(u_i, tau).value * g1 for i, u_i in u.items()}
    if verbose:
        print("Generating [v_i]_1 ...")
    v_1  = {i: poly_eval(v_i, tau).value * g1 for i, v_i in v.items()}
    if verbose:
        print("Generating [v_i]_2 ...")
    v_2  = {i: poly_eval(v_i, tau).value * g2 for i, v_i in v.items()}

    buavwt_gamma_1 = {}
    buavwt_delta_1 = {}

    if verbose:
        print("Generating [(beta*u_i * alpha*v_i + w_i)/gamma]_1 ...")
        print("           [(beta*u_i * alpha*v_i + w_i)/delta]_1 ...")
    for i in range(len(u)):
        u_i = poly_eval(u[i], tau)
        v_i = poly_eval(v[i], tau)
        w_i = poly_eval(w[i], tau)
        if i < p:
            buavwt_gamma_1[i] = ((beta*u_i + alpha*v_i + w_i) / gamma).value * g1
        else:
            buavwt_delta_1[i] = ((beta*u_i + alpha*v_i + w_i) / delta).value * g1
    
    if verbose:
        print("Generating [t(tau)*tau^i/delta]_1, ...")
    tau_t_1 = {0: (poly_eval(t, tau) / delta).value * g1}
    for i in range(1, n - 1):
        tau_t_1[i] = tau_t_1[i-1] * tau.value

    proving_key = {
        'tau_1': tau_1,
        'tau_2': tau_2,
        'u_1': u_1,
        'v_1': v_1,
        'v_2': v_2,
        'buavwt_delta_1': buavwt_delta_1,
        'tau_t_1': tau_t_1,
        'delta_1': delta_1,
        'delta_2': delta_2,
        'alpha_1': alpha_1,
        'beta_1': beta_1,
        'beta_2': beta_2,
    }

    verification_key = {
        'alpha_1': alpha_1,
        'beta_2': beta_2,
        'gamma_2': gamma_2,
        'delta_2': delta_2,
        'tau_2': tau_2[1],
        'buavwt_gamma_1': buavwt_gamma_1
    }

    return proving_key, verification_key

if __name__ == "__main__":
    import argparse
    import json
    import os

    parser = argparse.ArgumentParser(description='Generate zk-SNARK setup parameters.')
    parser.add_argument('qap', help='Path to the QAP JSON file')
    parser.add_argument('--output', '-o', help='Path to output directory', default="./setup")

    args = parser.parse_args()
    with open(args.qap, 'r') as f:
        qap_data = json.load(f)

    p = qap_data['num_public']
    n = qap_data['num_constraints']

    def int_to_fr(poly: list[int]) -> list[Fr]:
        return [Fr(c) for c in poly]
    
    t = int_to_fr(qap_data['target'])
    u = {int(k): int_to_fr(v) for k, v in qap_data['u'].items()}
    v = {int(k): int_to_fr(v) for k, v in qap_data['v'].items()}
    w = {int(k): int_to_fr(v) for k, v in qap_data['w'].items()}

    proving_key, verification_key = setup(n, p, t, u, v, w, True)

    os.makedirs(args.output, exist_ok=True)
    with open(os.path.join(args.output, 'proving_key.json'), 'w') as f:
        json.dump(proving_key, f, default=str, indent=2)
    with open(os.path.join(args.output, 'verification_key.json'), 'w') as f:
        json.dump(verification_key, f, default=str, indent=2)