---
name: evidence-linking
description: Link biodiversity records from different sources (xeno-canto sound, BOLD DNA barcodes, via GBIF) into typed evidence pairs, and describe those links without overclaiming. Use when building, checking, querying or explaining an evidence graph or the pairs table of an xc-bold dataset.
---

# Evidence linking

Records about the same organisms sit in different databases and are not linked to each other. This skill links them into **typed pairs**, where the type says how strongly two records belong together. It also covers how to talk about those links honestly.

Most links are "same species, nearby". Very few are "same organism". Everything here protects that difference.

## When to use

- Building or rebuilding the `pairs` table (`scripts/build.py` in the dataset repo).
- Answering a question such as "what DNA evidence is there for this recording?" or "how is XC415856 related to BOLD?"
- Writing captions, datacards, slides or agent replies about links.
- Reviewing a change to the linking rules.

## The five levels

One row per pair, at the **strongest** level that applies. Distance (`distance_km`) and time (`years_apart`, `days_apart`) are kept as numbers, never turned into yes/no. Users and models decide how much they count.

| Level | `level_name` | Between | Rule (all conditions) |
|---|---|---|---|
| 1 | `same_organism` | sequence × sequence | Same catalogue number containing ≥ 2 digits, same institution, same genus, ≤ 1 km apart |
| 2 | `possibly_same_event` | recording × recording | Same species, same recordist, same date, ≤ 1 km |
| 3 | `same_haplotype` | sequence × sequence | Identical cleaned sequence (`seq_md5`) **and** same marker |
| 4 | `same_bin` | sequence × sequence | Same BOLD BIN |
| 5 | `same_species_nearby` | recording × sequence | Same species (COL XR), ≤ 500 km |

Details that matter:

- **Cleaned sequence:** upper case, gaps (`-`, `.`, whitespace) removed, end Ns trimmed. Its MD5 reproduces GBIF's `nucleotideSequenceID`. BOLD's own hash is not sequence-only, so don't use it.
- **One sequence per record:** where a record carries several markers, keep the COI-5P one; take marker and sequence from the same row.
- **BIN values** must match `^BOLD:[A-Z]{3}[0-9]{4}$`. A GBIF `taxonKey` that isn't a BIN is not a BIN.
- **Catalogue numbers** like "MACN-Or" or "CBF" without digits never make a level-1 link.
- **Co-recorded species** (different species, same recordist, date and place) are grouped by `recordings.session_id`, not paired. Pairing them explodes the table.

## Taxonomy dependence

Species matching uses Catalogue of Life Extended Release (COL XR), as interpreted by GBIF. COL XR places some BINs **above species** (e.g. BOLD:AAA4164, House Wren, sits under genus *Troglodytes*). For those records:

- `sequences.species_key` is null and `bin_above_species` is true;
- level-5 pairs fall back to the submitted name and carry `taxonomy_dependent = true`;
- the counts change with the checklist. In the wren example, 42 links under the GBIF backbone become 23 under COL XR, and the Iguazú mixed-BIN zone disappears.

Always say which checklist a count comes from, and keep `taxonomy_dependent` visible.

## Conflicts are flags, not links

Write conflicts to `qc_issues` instead of resolving them silently:

- `catalog_number_shared_by_different_genera`: can't be the same specimen; excluded from level 1.
- `same_specimen_different_bin`.
- `same_sequence_different_species`: still a level-3 pair, but don't use it as a label. Look for the record that recurs across rows (one odd record often explains several rows).

The build can't tell which record is wrong. Say "flagged", not "error".

## Never assert

- A BIN, lineage or haplotype for a recording. A recording has no BIN; pairs only describe nearby vouchers.
- "Same individual" or "same event" between a recording and a barcode.
- That an absence is real. "No barcode within 300 km" is a statement about the databases, not the birds.

## Procedure

1. Build: `python scripts/build.py --xc <dir> --bold <dwca dir> --doi <doi> ... --out .`
2. Check the rules: `python <skill>/scripts/check_pairs.py --dataset .` (exits 1 on any broken rule).
3. Regenerate the QC list: `python scripts/qc_report.py --dataset .`
4. Report counts per level from `build_report.json`, with the checklist named.
5. When describing a link, use the wording in [references/wording.md](references/wording.md).

## Answering "how are these records related?"

1. Find all pairs for the record (`a_id` or `b_id`).
2. Lead with the strongest level, then give distance and time as numbers.
3. Say what is missing as well as what exists (e.g. "no recordings within 50 km").
4. Link every record (GBIF, xeno-canto, BOLD portal, BIN page).
5. If the link is taxonomy-dependent or touches a QC issue, say so in the same sentence.

Example: "XC415856 (*Rhopospina fruticeti*, Chubut) has no DNA evidence of the same organism. The nearest barcodes of the same species are 489 km away (BARGN1103-22) and 544 km away (KBAR307-06, KBAR644-06)."
