from field.fr import Fr
from field.fp import Fp
from field.fp2 import Fp2
from curve.g1 import G1
from curve.g2 import G2
from pairing.pairing import ate_pairing


def verify(
        proof: tuple[G1, G2, G1],
        public_inputs: list[int],
        alpha_1: G1,
        beta_2: G2,
        gamma_2: G2,
        delta_2: G2,
        buavwt_gamma_1: dict[int, G1],
    ) -> bool:
    A_1, B_2, C_1 = proof

    if A_1.is_infinity() or B_2.is_infinity() or C_1.is_infinity():
        return False

    pub = G1(Fr(0), Fr(1), Fr(0))
    assert pub.is_infinity()
    for k, v in buavwt_gamma_1.items():
        pub += v * public_inputs[k]
    
    left = ate_pairing(B_2, A_1)
    right = ate_pairing(beta_2, alpha_1) * ate_pairing(gamma_2, pub) * ate_pairing(delta_2, C_1)
    print(f"Left: {left}")
    print(f"Right: {right}")

    e_AB    = ate_pairing(B_2, A_1)
    e_ab    = ate_pairing(beta_2, alpha_1)
    e_pub   = ate_pairing(gamma_2, pub)
    e_C     = ate_pairing(delta_2, C_1)

    return left == right

if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Verify a Groth16 proof")
    parser.add_argument("proof", help="Path to the proof file (JSON)")
    parser.add_argument("vk", help="Path to the verification key file (JSON)")
    parser.add_argument("public_inputs", help="Path to the public inputs file (JSON)")
    args = parser.parse_args()

    with open(args.proof, "r") as f:
        proof_data = json.load(f)
    with open(args.vk, "r") as f:
        vk_data = json.load(f)
    with open(args.public_inputs, "r") as f:
        public_inputs_data = json.load(f)
    
    A_1 = eval(proof_data['A_1'])
    B_2 = eval(proof_data['B_2'])
    C_1 = eval(proof_data['C_1'])
    alpha_1 = eval(vk_data['alpha_1'])
    beta_2 = eval(vk_data['beta_2'])
    gamma_2 = eval(vk_data['gamma_2'])
    delta_2 = eval(vk_data['delta_2'])
    buavwt_gamma_1 = {int(k): eval(v) for k, v in vk_data['buavwt_gamma_1'].items()}

    public_inputs = public_inputs_data['public_inputs']
    is_valid = verify(
        proof=(A_1, B_2, C_1),
        public_inputs=public_inputs,
        alpha_1=alpha_1,
        beta_2=beta_2,
        gamma_2=gamma_2,
        delta_2=delta_2,
        buavwt_gamma_1=buavwt_gamma_1
    )
    if is_valid:
        print("============ VALID PROOF ============")
    else:
        print("============ INVALID PROOF ============")