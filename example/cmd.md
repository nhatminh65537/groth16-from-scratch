python -m circuit.compiler example/hello_word.zk -o example
python -m protocol.setup example/qap.json -o example
python example/witness_gen.py example/input.json.example example/witness.json example/public.json
python -m protocol.prover --witness example/witness.json --key example/proving_key.json --qap example/qap.json --output example/proof.json
python -m protocol.verifier example/proof.json example/verification_key.json example/public.json
