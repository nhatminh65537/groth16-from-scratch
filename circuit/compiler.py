from .dsl.lexer import Lexer
from .dsl.parser import Parser
from .dsl.ast import ComponentDef
from .layout import WitnessLayout, build as build_layout
from .r1cs import R1CS, build as build_r1cs
from .qap import QAP, build as build_qap
from .witness import generate
from .flatten import Pipeline
import json
import sys
import os
import argparse

def test():
    code = """
    component MyComp(a[2], b[3]) {
        x <== (a[0] + b[1]);
        y <== (a[1]) * (b[2]);
        z <== (x + y);
        z === (b[0]);
        return z;
    }
    export MyComp(a, b);
    """
    tokens = Lexer(code).tokenize()
    ast = Parser(tokens).parse_program()
    flatten_ast = Pipeline.default().run(ast)
    layout = build_layout(flatten_ast.components[0], flatten_ast.export)

    r1cs = build_r1cs(flatten_ast.components[0], layout)
    witness_code = generate(flatten_ast.components[0], layout)

    qap = build_qap(r1cs)

if __name__ == "__main__":
    # Build terminal interface with argparse
    parser = argparse.ArgumentParser(description="Compile a circuit from DSL to QAP.")
    parser.add_argument("input", help="Path to input .zk file")
    parser.add_argument("--output", "-o", help="Path to output directory", default="./output")

    args = parser.parse_args()
    input_path = args.input
    output_dir = args.output

    # Read input code
    with open(input_path, "r") as f:
        code = f.read()
    # Compile
    tokens = Lexer(code).tokenize()
    ast = Parser(tokens).parse_program()
    flatten_ast = Pipeline.default().run(ast)
    layout = build_layout(flatten_ast.components[0], flatten_ast.export)
    r1cs = build_r1cs(flatten_ast.components[0], layout)
    qap = build_qap(r1cs)
    witness_code = generate(flatten_ast.components[0], layout)

    # Export these file: input.json.example, layout.json, qap.json, witness_gen.py
    os.makedirs(output_dir, exist_ok=True)
    layout.to_json(os.path.join(output_dir, "layout.json"))
    r1cs.to_json(os.path.join(output_dir, "r1cs.json"))
    with open(os.path.join(output_dir, "witness_gen.py"), "w") as f:
        f.write(witness_code)
    qap.to_json(os.path.join(output_dir, "qap.json"))
    example_input = layout.example_input()
    json.dump(example_input, open(os.path.join(output_dir, "input.json.example"), "w"), indent=2)

    print(f"Compilation successful! Output files written to {output_dir}")