"""Write QC_ISSUES.md: a readable list of data/qc_issues.parquet with links.

Usage: python scripts/qc_report.py --dataset .
"""
import argparse
from pathlib import Path

import duckdb

NOTES = {
    "catalog_number_shared_by_different_genera":
        "Two BOLD records give the same institution and catalogue number but are identified to different genera. "
        "They can't both be the same specimen. Possible causes: a typo in the catalogue number, a tissue or field "
        "number reused, or a misidentification. These pairs are excluded from `same_organism`.",
    "same_sequence_different_species":
        "Two BOLD records have an identical cleaned sequence (same marker) but are identified to different species. "
        "Possible causes: misidentification, a sample mix-up or contamination, or genuinely shared haplotypes "
        "between close species. Pairs still appear as `same_haplotype` in `pairs`; check before using them as labels.",
}


def bold(pid):
    return f"[{pid}](https://portal.boldsystems.org/record/{pid})" if pid else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=".")
    a = ap.parse_args()
    d = Path(a.dataset)
    con = duckdb.connect()
    q = con.execute(f"""
        SELECT q.issue, replace(q.a_id, 'bold:', '') a, replace(q.b_id, 'bold:', '') b,
               q.a_species, q.b_species, q.a_bin, q.b_bin,
               sa.institution a_inst, sa.catalog_number a_cat, sb.institution b_inst, sb.catalog_number b_cat,
               sa.gbif_url a_gbif, sb.gbif_url b_gbif
        FROM '{d}/data/qc_issues.parquet' q
        LEFT JOIN '{d}/data/sequences.parquet' sa ON sa.sequence_id = q.a_id
        LEFT JOIN '{d}/data/sequences.parquet' sb ON sb.sequence_id = q.b_id
        ORDER BY q.issue, q.a_species, q.a_id""").fetchall()
    cols = [c[0] for c in con.description]
    rows = [dict(zip(cols, r)) for r in q]

    out = ["# QC issues", "",
           f"{len(rows)} conflicts found while building the pairs (`data/qc_issues.parquet`). "
           "They are flags for curation, not verdicts: the build can't tell which record is wrong.", ""]
    for issue in NOTES:
        sel = [r for r in rows if r["issue"] == issue]
        if not sel:
            continue
        out += [f"## `{issue}` ({len(sel)})", "", NOTES[issue], ""]
        if issue == "same_sequence_different_species":
            # show which record recurs, since one odd record can produce several rows
            from collections import Counter
            c = Counter([r["a"] for r in sel] + [r["b"] for r in sel])
            hubs = [k for k, n in c.items() if n > 1]
            if hubs:
                out += ["Records that recur across rows: " + ", ".join(bold(h) for h in hubs) + ".", ""]
        out += ["| Record A | Species A | BIN A | Catalogue A | Record B | Species B | BIN B | Catalogue B |",
                "|---|---|---|---|---|---|---|---|"]
        for r in sel:
            out.append("| " + " | ".join([
                bold(r["a"]), f"*{r['a_species']}*" if r["a_species"] else "—", r["a_bin"] or "no BIN",
                f"{r['a_inst'] or ''} {r['a_cat'] or ''}".strip() or "—",
                bold(r["b"]), f"*{r['b_species']}*" if r["b_species"] else "—", r["b_bin"] or "no BIN",
                f"{r['b_inst'] or ''} {r['b_cat'] or ''}".strip() or "—"]) + " |")
        out.append("")
    (d / "QC_ISSUES.md").write_text("\n".join(out))
    print(f"wrote QC_ISSUES.md ({len(rows)} issues)")


if __name__ == "__main__":
    main()
