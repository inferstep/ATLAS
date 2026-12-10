"""Show or replace the endpoint client key."""

import argparse
import os
import sys

from atlas import endpoint_key
from atlas.env import checkout_root


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="atlas key", description=__doc__)
    parser.add_argument("--new", action="store_true", help="generate a new client key")
    args = parser.parse_args(argv)
    root = checkout_root(os.getcwd())
    if root is None:
        print("Run `atlas key` from your ATLAS installation.", file=sys.stderr)
        return 1
    path = endpoint_key.key_path(root)
    try:
        if args.new:
            endpoint_key.write_key(path, rotate=True)
        value = endpoint_key.read_key(path)
    except FileNotFoundError:
        print(f"No endpoint key at {path}. Run `atlas init` or `atlas key --new`.", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"atlas key: {exc}", file=sys.stderr)
        return 1
    print(value, end="\n" if sys.stdout.isatty() else "")
    return 0
