# groth16-from-scratch

A from-scratch implementation of the **Groth16** zk-SNARK in pure Python, with a small circuit language and compiler. Curve, pairing and field arithmetic are implemented by hand (no cryptographic libraries).

> Educational code: not optimized, not constant-time, not audited. The trusted setup is generated locally and is insecure.

## Pipeline

```
.zk circuit ──compiler──► R1CS ──► QAP ──setup──► proving / verification keys
input.json ──witness_gen──► witness ──prover──► proof ──verifier──► VALID / INVALID
```

| Directory | Contents |
|---|---|
| `circuit/dsl/` | Lexer, parser, AST and EBNF grammar (`dsl.ebnf`) of a small Circom-like language: components, signals, arrays, `for` loops, `<==` constraints |
| `circuit/` | Compiler: flattening, R1CS, QAP, wire layout, and generation of a witness-generator script |
| `field/`, `curve/`, `pairing/` | $\mathbb{F}_p$, $\mathbb{F}_r$, $\mathbb{F}_{p^2} \to \mathbb{F}_{p^6} \to \mathbb{F}_{p^{12}}$, BN254 groups, optimal Ate pairing |
| `protocol/` | Trusted setup, prover, verifier |
| `example/` | `hello_word.zk` (element-wise product of two $2\times 2$ matrices, then a sum) and generated artifacts |

## Run the example

```bash
python -m circuit.compiler example/hello_word.zk -o example
python -m protocol.setup example/qap.json -o example
python example/witness_gen.py example/input.json.example example/witness.json example/public.json
python -m protocol.prover --witness example/witness.json --key example/proving_key.json --qap example/qap.json --output example/proof.json
python -m protocol.verifier example/proof.json example/verification_key.json example/public.json
```

The last command prints `VALID PROOF` when the pairing check holds.

## Reference

- J. Groth, *On the Size of Pairing-based Non-interactive Arguments*, EUROCRYPT 2016.
