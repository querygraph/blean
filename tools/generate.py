"""A standalone, scalable Lean source workload for the Blood frontend."""
import argparse

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("groups", type=int, nargs="?", default=10000)
args = parser.parse_args()
for i in range(args.groups):
    print(f"""def wrap{i} (P : Prop) : Prop := P
theorem intro{i} (P : Prop) (p : P) : wrap{i} P := p
theorem elim{i} (P : Prop) (p : wrap{i} P) : P := p
theorem pair{i} (P : Prop) (p : P) : P := elim{i} P (intro{i} P p)
""")
