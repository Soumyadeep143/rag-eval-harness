"""Command line entry point."""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

from . import __version__
from .corpus import GOLD_PATH, PROBES_PATH, RESULTS_DIR, load_corpus, sentence_index
from .judge import LLMJudge, make_judge
from .report import write as write_report
from .runner import load_questions, run_config, validate_gold
from .scoring import DEFAULT_COVERAGE_THRESHOLD, assess_support, score_record

ALL_STRATEGIES = ("fixed", "sentence", "section")
ALL_POLICIES = ("top1", "source")


def _csv(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def _print_table(results: dict) -> None:
    from .report import table

    print(table(results))


def cmd_run(args: argparse.Namespace) -> int:
    docs = load_corpus()
    sentences = sentence_index(docs)
    questions = load_questions(args.gold)
    if args.limit:
        questions = questions[: args.limit]
    problems = validate_gold(questions, docs)
    if problems:
        print("gold set does not match the corpus:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 2

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    judge, judge_note = make_judge(args.judge, cache_path=out_dir / "judge_cache.json")
    print(judge_note, file=sys.stderr)

    ks = [int(part) for part in _csv(str(args.k))]
    configs = []
    for k in ks:
        for strategy in _csv(args.configs):
            for policy in _csv(args.policies):
                cfg = run_config(
                    strategy,
                    questions,
                    docs,
                    sentences,
                    k=k,
                    policy=policy,
                    max_claims=args.max_claims,
                    threshold=args.threshold,
                    support_fn=judge,
                )
                configs.append(cfg)
                path = out_dir / f"answers_{strategy}_{policy}_k{k}.jsonl"
                with path.open("w", encoding="utf-8") as fh:
                    for row in cfg["per_question"]:
                        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                m = cfg["metrics"]
                print(
                    f"k={k} {strategy:>8} / {policy:<6} "
                    f"recall={m['retrieval_recall']['mean']:.3f} "
                    f"faith={m['faithfulness']['mean']:.3f} "
                    f"cite_acc={m['citation_accuracy']['mean']:.3f}",
                    file=sys.stderr,
                )

    if isinstance(judge, LLMJudge):
        judge.save()
        judge_note += f"; {judge.calls} API calls, {judge.cache_hits} cache hits"

    notes = [
        judge_note,
        "Deterministic heuristic scoring; rerunning gives identical numbers.",
        "Answers come from an extractive baseline, not from an LLM. See README, Limitations.",
    ]
    if args.threshold != DEFAULT_COVERAGE_THRESHOLD:
        notes.append(f"coverage threshold overridden to {args.threshold}")

    results = {
        "meta": {
            "tool_version": __version__,
            "generated_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "documents": len(docs),
            "sentences": sum(len(d.sentences) for d in docs.values()),
            "questions": len(questions),
            "k": ks,
            "policies": _csv(args.policies),
            "max_claims": args.max_claims,
            "threshold": args.threshold,
            "judge": judge_note,
            "notes": notes,
        },
        "configs": configs,
    }
    js, md = write_report(results, out_dir)
    print(f"\nwrote {js}\nwrote {md}")
    print()
    _print_table(results)
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    path = Path(args.input)
    if not path.exists():
        print(f"no such file: {path}", file=sys.stderr)
        return 2
    judge, note = make_judge(args.judge, cache_path=Path(args.out).parent / "judge_cache.json")
    print(note, file=sys.stderr)

    rows = []
    totals: dict[str, list[float]] = {
        "faithfulness": [],
        "citation_accuracy": [],
        "citation_coverage": [],
    }
    with path.open(encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                print(f"{path}:{line_no}: bad JSON: {exc}", file=sys.stderr)
                return 2
            chunks = [c["text"] if isinstance(c, dict) else str(c) for c in rec["chunks"]]
            score = score_record(
                rec.get("question", ""),
                rec["answer"],
                chunks,
                support_fn=judge,
                citation_mode=rec.get("citation_mode", args.citation_mode),
            )
            row = {
                "id": rec.get("id", f"line{line_no}"),
                "question": rec.get("question", ""),
                "answer": rec["answer"],
                "chunk_count": len(chunks),
                **score.to_dict(),
            }
            rows.append(row)
            for key in totals:
                if row[key] is not None:
                    totals[key].append(row[key])

    if isinstance(judge, LLMJudge):
        judge.save()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"\nscored {len(rows)} records")
    for key, values in totals.items():
        if values:
            print(f"  mean {key:<18} {sum(values) / len(values):.3f}  (n={len(values)})")
    print(f"  per-record scores: {out}")
    return 0


def cmd_probes(args: argparse.Namespace) -> int:
    path = Path(args.path)
    probes = json.loads(path.read_text(encoding="utf-8"))
    ok = 0
    print(f"{'probe':<26} {'expected':<9} {'got':<6} {'cov':<6} reason")
    for probe in probes:
        support = assess_support(probe["claim"], probe["chunk"], args.threshold)
        agree = support.supported == probe["expected"]
        ok += 1 if agree else 0
        reason = "; ".join(support.reasons)[:90]
        print(
            f"{probe['id']:<26} {str(probe['expected']):<9} "
            f"{str(support.supported):<6} {support.coverage:<6.2f} {reason}"
        )
    total = len(probes)
    print(f"\nagreement: {ok}/{total} ({ok / total:.0%})")
    return 0 if ok == total else 0


def cmd_gold_check(args: argparse.Namespace) -> int:
    docs = load_corpus()
    questions = load_questions(args.gold)
    problems = validate_gold(questions, docs)
    print(
        f"{len(questions)} questions, {sum(len(d.sentences) for d in docs.values())} "
        f"sentences in {len(docs)} documents"
    )
    if problems:
        print(f"{len(problems)} problems:")
        for problem in problems:
            print(f"  - {problem}")
        return 2
    print("gold set is consistent with the corpus")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    results = json.loads(Path(args.results).read_text(encoding="utf-8"))
    _, md = write_report(results, Path(args.results).parent)
    print(f"wrote {md}")
    _print_table(results)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rag_eval",
        description="Score RAG answers for faithfulness and citation accuracy, and "
        "compare chunking strategies on the same corpus.",
    )
    parser.add_argument("--version", action="version", version=f"rag_eval {__version__}")
    sub = parser.add_subparsers(dest="command")

    run = sub.add_parser("run", help="run the full chunking comparison (default)")
    run.add_argument("--configs", default=",".join(ALL_STRATEGIES))
    run.add_argument("--policies", default=",".join(ALL_POLICIES))
    run.add_argument("--k", default="2,3", help="one k or a comma list, e.g. 2,4")
    run.add_argument("--max-claims", type=int, default=3)
    run.add_argument("--threshold", type=float, default=DEFAULT_COVERAGE_THRESHOLD)
    run.add_argument("--judge", default="auto", choices=["auto", "heuristic", "llm"])
    run.add_argument("--gold", default=str(GOLD_PATH))
    run.add_argument("--out", default=str(RESULTS_DIR))
    run.add_argument("--limit", type=int, default=0, help="use only the first N questions")
    run.set_defaults(func=cmd_run)

    score = sub.add_parser("score", help="score any JSONL of (question, chunks, answer)")
    score.add_argument("--input", required=True)
    score.add_argument("--out", default=str(RESULTS_DIR / "scored.jsonl"))
    score.add_argument("--judge", default="auto", choices=["auto", "heuristic", "llm"])
    score.add_argument("--threshold", type=float, default=DEFAULT_COVERAGE_THRESHOLD)
    score.add_argument("--citation-mode", default="inline", choices=["inline", "all"])
    score.set_defaults(func=cmd_score)

    probes = sub.add_parser("probes", help="check the scorer against hand-labelled probes")
    probes.add_argument("--path", default=str(PROBES_PATH))
    probes.add_argument("--threshold", type=float, default=DEFAULT_COVERAGE_THRESHOLD)
    probes.set_defaults(func=cmd_probes)

    gold = sub.add_parser("gold-check", help="validate the gold set against the corpus")
    gold.add_argument("--gold", default=str(GOLD_PATH))
    gold.set_defaults(func=cmd_gold_check)

    rep = sub.add_parser("report", help="re-render results.md from results.json")
    rep.add_argument("--results", default=str(RESULTS_DIR / "results.json"))
    rep.set_defaults(func=cmd_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        # bare `python -m rag_eval` runs the whole thing end to end
        args = parser.parse_args(["run"])
    result = args.func(args)
    return int(result)
