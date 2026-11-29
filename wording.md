# Wording for links

Say exactly what the level supports. When in doubt, use the weaker phrase.

| Level | Say | Don't say |
|---|---|---|
| 1 `same_organism` | "Two BOLD records of the same specimen (same catalogue number, institution and place)" | "confirmed", "the same bird" for anything other than these two sequences |
| 2 `possibly_same_event` | "Recorded by the same person on the same day, *n* m apart" | "the same individual", "the same event" |
| 3 `same_haplotype` | "Identical COI-5P sequence" | "same population", "same individual" |
| 4 `same_bin` | "Same BOLD BIN (BOLD:XXX0000)" | "same species" (BINs and species don't always agree) |
| 5 `same_species_nearby` | "Same species, *n* km away, *n* years apart" | "related lineage", "probable lineage", "the recording's DNA" |

## General rules

- Name the source of every record (xeno-canto, BOLD, eBird, iNaturalist) and link it.
- Give distances in the unit they were measured in, with the unit: "22 m", "366 km". Never a bare number.
- Keep time as a number: "17 years apart", not "recent" or "old".
- For records that sit in different databases and aren't linked, say "these records exist in different databases and are not linked", not that they belong together.
- A GBIF occurrence cluster is "GBIF cluster: same day, 22 m". It is GBIF's grouping, not ours, and not proof of the same individual.
- Physical evidence: a BOLD voucher is a material sample; a recording is not. Say "barcode sampling" for where BOLD sampled.
- Name the checklist for any species-level count: "under COL XR", "under the GBIF backbone".
- QC issues are "flagged for curation", never "errors", until a curator says so.
