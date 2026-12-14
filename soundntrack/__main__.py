"""Run from the repository root with python -m soundntrack."""

import argparse
import json
from pathlib import Path

from .dataset import Dataset, read
from .runner import available, evaluate
from .score import score


def parameters(items):
    result = {}
    for kv in items:
        name, sep, value = kv.partition("=")
        if not sep or not name.isidentifier() or name in result:
            raise ValueError(f"Expected unique name=value, got {kv}")
        try:
            result[name] = json.loads(value)
        except json.JSONDecodeError:
            result[name] = value
    return result


def parse():
    parser = argparse.ArgumentParser(
        prog="python -m soundntrack", description="Sound & Track · locate a racing car by ear"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    def dataset(name, help_text, default="data/v2"):
        p = sub.add_parser(name, help=help_text)
        p.add_argument(
            "--data",
            type=Path,
            default=Path(default),
            help=f"dataset directory (default {default})",
        )
        return p

    r = dataset("run", "fit a new method instance per fold and score all held-out clips")
    r.add_argument("--method", choices=["all", *available()], default="all")
    r.add_argument(
        "--param",
        action="append",
        default=[],
        metavar="NAME=VALUE",
        help="repeat for method constructor arguments",
    )
    r.add_argument("--reference-year", type=int, default=2023)
    r.add_argument("--test-year", type=int, default=2024)
    r.add_argument("--out", type=Path, help="run directory (default runs/<dataset>)")
    s = dataset("score", "evaluate a JSONL file without retraining")
    s.add_argument("predictions", type=Path)
    s.add_argument("--year", type=int, help="score just this year (default all years)")
    compare = dataset("compare", "paired change from first to second on the same questions")
    compare.add_argument("first", type=Path)
    compare.add_argument("second", type=Path)
    compare.add_argument("--year", type=int)
    one = dataset(
        "blind", "call an adapter in a fresh directory and process per question", "data/v2"
    )
    one.add_argument("--out", type=Path, required=True)
    one.add_argument("--year", type=int)
    one.add_argument("--timeout", type=int, default=180)
    one.add_argument("--adapter", nargs=argparse.REMAINDER, required=True)
    harbor = sub.add_parser("harbor", help="export or run independent agent tasks")
    actions = harbor.add_subparsers(dest="action", required=True)
    for action in ("export", "run", "score"):
        p = actions.add_parser(action)
        p.add_argument("--data", type=Path, default=Path("data/v2"))
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--year", type=int)
        p.add_argument("--limit", type=int, help="first N selected questions for smoke tests")
        if action == "run":
            p.add_argument("--agent", default="codex", choices=["codex", "oracle"])
            p.add_argument("--model", help="provider/model for Codex")
            p.add_argument("--concurrency", type=int, default=2)
        if action == "score":
            p.add_argument("--job", type=Path, required=True)
    dataset("preview", "create a local self-test page in the dataset directory")
    v = dataset("verify", "validate audio, maps, labels and disjoint splits")
    v.add_argument(
        "--deep", action="store_true", help="also compare against original recordings and telemetry"
    )
    exp = dataset("export", "precompute benchmark features from a WAV/PNG dataset")
    exp.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("collect", help="cache inputs from a source catalog")
    c.add_argument("kind", choices=["maps", "timing", "audio"])
    b = sub.add_parser("build", help="align recordings with telemetry and construct a dataset")
    b.add_argument("--out", type=Path, default=Path("data/rebuilt"))
    for p in [b, c, v]:
        p.add_argument("--sources", type=Path, default=Path("synthesis/example.json"))
        p.add_argument("--raw", type=Path, default=Path("data/raw"))
        p.add_argument("--id", nargs="+", help="select one or more recording IDs")
    return parser.parse_args()


def main():
    args = parse()
    if args.cmd in ("build", "export"):
        if args.out.exists() and any(args.out.iterdir()):
            raise ValueError(f"{args.out} is not empty. Choose a fresh --out for a new dataset.")
    if args.cmd in ("build", "collect") or (args.cmd == "verify" and args.deep):
        from synthesis.collect import catalog, collect

        sources = catalog(args.sources, args.id)
        if args.cmd == "collect":
            collect(args.kind, sources, args.raw)
            return
        if args.cmd == "build":
            from synthesis.build import build

            build(sources, args.raw, args.out)
            return
    data = Dataset(args.data)
    if args.cmd == "harbor":
        from . import harbor

        harbor.main(data, args)
    elif args.cmd == "export":
        from .export import export

        export(data, args.out)
    elif args.cmd == "run":
        if args.method == "all" and args.param:
            raise ValueError("Choose a single --method to use --param")
        for name in available() if args.method == "all" else [args.method]:
            evaluate(
                data,
                name,
                args.out or Path("runs") / args.data.name,
                parameters(args.param),
                args.reference_year,
                args.test_year,
            )
    elif args.cmd == "blind":
        from .blind import blind

        print(json.dumps(blind(data, args.out, args.adapter, args.year, args.timeout), indent=2))
    elif args.cmd == "score":
        print(json.dumps(score(data, read(args.predictions), data.ids(args.year)), indent=2))
    elif args.cmd == "compare":
        from .compare import compare

        result = compare(data, read(args.first), read(args.second), data.ids(args.year))
        print(json.dumps(result, indent=2))
    elif args.cmd == "preview":
        from .preview import preview

        if data.cached:
            raise ValueError("Playback requires WAVs and maps. Use --data data/v2.")
        preview(data)
    elif args.cmd == "verify":
        from .verify import deep, verify

        verify(data)
        if args.deep:
            if data.cached:
                raise ValueError(
                    "Deep verification requires a dataset built from the selected source catalog."
                )
            deep(data, sources, args.raw)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, FileNotFoundError) as e:
        raise SystemExit(str(e)) from e
