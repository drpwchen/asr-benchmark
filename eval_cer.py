#!/usr/bin/env python3
"""eval_cer.py - character error rate (CER) against a human reference, FLEURS-style.

This is the OTHER kind of ruler in this repo. eval_asr.py needs no reference transcript; this one
does. Use it only where you really have a human-checked reference (e.g. the public FLEURS test
set). Do NOT feed it another model's output as the "reference": that measures agreement, not error.

Normalisation (applied identically to reference and hypothesis):
  1. OpenCC t2s  - Traditional -> Simplified, so a Traditional hypothesis is not punished for
                   script when the reference is Simplified (FLEURS cmn_hans_cn is Simplified);
  2. lowercase   - Latin letters;
  3. drop every character that is not a letter or a digit (punctuation, symbols, spaces).

Overall CER = total character errors / total reference characters (micro average, so long
sentences weigh more). Per-sentence CER is reported as mean and median. Errors come from
jiwer's character alignment (substitutions + deletions + insertions).

Input: one TSV per system, columns  id <TAB> reference <TAB> hypothesis  (no header; extra
columns ignored). With two or more files the sentence ids must match, and a head-to-head
table (who has fewer errors on each sentence) is printed too.

    python eval_cer.py breeze.tsv cohere.tsv
    python eval_cer.py --json out.json breeze.tsv cohere.tsv

Needs:  pip install jiwer opencc-python-reimplemented
"""
import argparse
import json
import statistics
import sys
import unicodedata

_CC = None


def _t2s(text):
    global _CC
    if _CC is None:
        from opencc import OpenCC
        _CC = OpenCC("t2s")
    return _CC.convert(text)


def normalize(text):
    """Traditional -> Simplified, lowercase, keep only letters/digits (marks kept so that
    accented Latin letters survive). Spaces and punctuation vanish, so spacing never counts."""
    text = _t2s(text).lower()
    return "".join(c for c in text if unicodedata.category(c)[0] in "LNM")


def char_errors(ref, hyp):
    """Return (substitutions, deletions, insertions, ref_len) for two ALREADY-normalised strings."""
    import jiwer
    if len(ref) == 0:
        return 0, 0, len(hyp), 0
    if len(hyp) == 0:
        return 0, len(ref), 0, len(ref)
    o = jiwer.process_characters(ref, hyp)
    return o.substitutions, o.deletions, o.insertions, len(ref)


def score_pair(ref, hyp):
    s, d, i, n = char_errors(normalize(ref), normalize(hyp))
    return {"S": s, "D": d, "I": i, "errors": s + d + i, "ref_chars": n}


def score_pairs(pairs):
    """pairs: list of (id, ref, hyp). Returns a summary dict plus the per-sentence rows."""
    rows = []
    for sid, ref, hyp in pairs:
        r = score_pair(ref, hyp)
        r["id"] = sid
        r["cer"] = (r["errors"] / r["ref_chars"]) if r["ref_chars"] else None
        rows.append(r)
    scored = [r["cer"] for r in rows if r["cer"] is not None]
    tot_err = sum(r["errors"] for r in rows)
    tot_ref = sum(r["ref_chars"] for r in rows)
    return {
        "n": len(rows),
        "errors": tot_err,
        "S": sum(r["S"] for r in rows),
        "D": sum(r["D"] for r in rows),
        "I": sum(r["I"] for r in rows),
        "ref_chars": tot_ref,
        "cer": tot_err / tot_ref if tot_ref else None,
        "mean_sentence_cer": statistics.mean(scored) if scored else None,
        "median_sentence_cer": statistics.median(scored) if scored else None,
        "rows": rows,
    }


def head_to_head(a_rows, b_rows):
    """Per-sentence comparison by error count. Returns (a_better, b_better, tied)."""
    if [r["id"] for r in a_rows] != [r["id"] for r in b_rows]:
        raise ValueError("the two systems do not cover the same sentence ids in the same order")
    a = sum(1 for x, y in zip(a_rows, b_rows) if x["errors"] < y["errors"])
    b = sum(1 for x, y in zip(a_rows, b_rows) if y["errors"] < x["errors"])
    return a, b, len(a_rows) - a - b


def read_tsv(path):
    pairs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            cols = line.split("\t")
            if len(cols) < 3:
                cols += [""] * (3 - len(cols))  # an empty hypothesis is a legitimate (all-deleted) row
            pairs.append((cols[0], cols[1], cols[2]))
    return pairs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tsv", nargs="+", help="id<TAB>reference<TAB>hypothesis, one file per system")
    ap.add_argument("--json", help="write the full summary (with per-sentence rows) here")
    a = ap.parse_args(argv)

    results = {p: score_pairs(read_tsv(p)) for p in a.tsv}
    print(f"{'system':<32}{'n':>5}{'errors':>8}{'ref chars':>11}{'CER':>9}{'mean':>9}{'median':>9}   S/D/I")
    for p, r in results.items():
        print(f"{p:<32}{r['n']:>5}{r['errors']:>8}{r['ref_chars']:>11}{r['cer']:>9.2%}"
              f"{r['mean_sentence_cer']:>9.2%}{r['median_sentence_cer']:>9.2%}   {r['S']}/{r['D']}/{r['I']}")
    names = list(results)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            ab, bb, tie = head_to_head(results[names[i]]["rows"], results[names[j]]["rows"])
            print(f"head-to-head  {names[i]} better: {ab}   {names[j]} better: {bb}   tied: {tie}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
