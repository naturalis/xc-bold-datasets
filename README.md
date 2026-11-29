# xc-bold-datasets
# xc-bold-argentina (v0.1.0): linked bird sound and DNA-barcode records

Prepared with Claude. 

An integration dataset that links **xeno-canto bird recordings from Argentina** with **BOLD DNA-barcode records** (both via GBIF) of the same species, BIN, haplotype or specimen. It's built for exploring sound–DNA integration and multimodal embeddings, so it ships tables, typed pairs and scripts. It doesn't ship audio files or precomputed embeddings: audio is referenced by URL, and the embedding scripts produce the vectors.

- **Format:** Parquet tables + `croissant.json` (MLCommons Croissant 1.0, validated with `mlcroissant`) + `ro-crate-metadata.json` (RO-Crate 1.1 provenance).
- **Taxonomy:** Catalogue of Life Extended Release, as interpreted by GBIF (`checklistKey 7ddf754f-…`).
- **Context:** a practical test of the data-integration problem in Gardiner, Cerbone et al., *Towards ecologically meaningful foundation models* (2026). A call, a barcode and a photo of the same organism should be connected, but they sit in different databases.

## At a glance

| | |
|---|---|
| Recordings (xeno-canto, Argentina) | 11,541 · 829 species |
| BOLD records (latitude −60 to −17, longitude −80 to −48) | 4,440 · 625 species (COL XR) · 704 BINs · **4,430 with a sequence** (4,407 COI-5P) |
| Species with both sound and DNA in the same 1° cell | 254 |
| Recordings with a same-species BOLD record ≤ 50 km | 1,927 |
| Pairs | 74,137 (see levels below) |
| BINs that COL XR places above species | 65 |
| QC issues | 16 (8 catalogue numbers shared by different genera, 8 identical sequences under different species) |

## Tables (`data/`)

| Table | One row per | Key columns |
|---|---|---|
| `recordings` | xeno-canto recording | `record_id`, `audio_url`, `spectrogram_url`, `species_key`, `species`, `scientific_name` (incl. subspecies), `lat`, `lon`, `coord_uncertainty_m`, `event_date`, `recorded_by`, `sound_type`, `sex`, `life_stage`, `recording_device`, `microphone`, `background_species`, `session_id`, `audio_license`, `training_use`, `split` |
| `sequences` | BOLD record (process ID) | `sequence_id`, `bin`, `species_key` (null if COL XR puts the BIN above species), `bin_above_species`, `sequence`, `seq_md5`, `has_sequence`, `marker`, `n_markers`, `genbank`, `institution`, `catalog_number`, `lat`, `lon`, `event_date`, `bold_source`, `training_use`, `split` |
| `taxa` | species or BIN | `kind`, `taxon_id`, `name`, `colxr_parent` (for BINs), `bin_above_species`, `n_recordings`, `n_sequences`, `bins` |
| `pairs` | link between two records | `a_id`, `b_id`, `level`, `level_name`, `distance_km`, `years_apart`, `days_apart`, `same_bin`, `same_hash`, `taxonomy_dependent`, `bin`, `cross_split` |
| `site_evidence` | species × 1° cell | `n_recordings`, `n_sequences`, `last_recording_year`, `last_sequence_year`, `evidence` (`both`, `sound_only`, `dna_only`) |
| `splits` | record | `id`, `type`, `split_cell`, `split` |
| `qc_issues` | conflict | `issue`, `a_id`, `b_id`, `institution`, `catalog_number`, species and BINs of both (listed in `QC_ISSUES.md`) |

Every row has a GBIF link (`gbif_url`). Recordings also link to xeno-canto (`xc_url`), and BOLD records to the BOLD portal (`bold_url`, `bin_url`).

## Alignment levels (`pairs.level`)

Most links are **"same species, nearby", not "same organism"**. The level says how strongly two records belong together. Distance and time stay as numbers, so models can weigh them instead of relying on a cut-off.

| Level | Name | Rule | Pairs |
|---|---|---|---|
| 1 | `same_organism` | Two BOLD records with the same catalogue number (with digits), same institution, same genus, ≤ 1 km apart | 11 |
| 2 | `possibly_same_event` | Two recordings of the same species, same recordist, same date, ≤ 1 km | 6,095 |
| 3 | `same_haplotype` | Identical cleaned sequence of the same marker (same `seq_md5`) | 3,010 |
| 4 | `same_bin` | Same BOLD BIN | 27,258 |
| 5 | `same_species_nearby` | Recording × BOLD record of the same species, ≤ 500 km | 37,763 |

Notes:
- **Taxonomy-dependent links.** `taxonomy_dependent = true` means the link relies on a BIN that COL XR places above species. For example, BOLD:AAA4164 (House Wren in Córdoba, Buenos Aires and elsewhere) sits under genus *Troglodytes*. Those records fall back to the submitted name for species-level pairing. 11,007 pairs are taxonomy-dependent, 4,065 of them at level 5.
- **Recordings made together:** `recordings.session_id` groups co-recorded species (same recordist, date and ~1 km cell) without exploding them into pairs.
- **Same specimen, different sequence:** of the 11 same-specimen pairs, 4 have identical sequences and 7 differ (e.g. BARGN254-15 / BARGN755-17). Re-sequencing doesn't always give an identical barcode.
- **One sequence per record:** where a record carries several markers, `sequence` holds the COI-5P one (`n_markers` says how many there were). Haplotype pairs require the same marker. Markers: COI-5P 4,407, COI-3P 22, 18S-5P 1, none 10.
- **Identical sequence, different species** (`qc_issues`, listed with links in `QC_ISSUES.md`): the 8 rows come from two records, LBARG393-10 (*Synallaxis scutata*, matching four *S. azarae*) and LBARG050-10 (*Microspingus torquatus*, matching four *Cranioleuca pyrrhophia*). Neither has a BIN. The second pair is in different families, so a misidentification or sample mix-up is the likelier explanation, but the build can't tell which.

## Suggested tasks

- **Cross-modal retrieval:** given a recording's audio embedding, retrieve BOLD records (DNA embeddings) of the same species or BIN, and the reverse. Use the levels as graded relevance.
- **BIN prediction from audio (weak labels):** for recordings near vouchers of one BIN. Always compare against a geography-only baseline, because lineages and dialects are both spatially structured.
- **Gap detection:** where `site_evidence.evidence` is `sound_only` or `dna_only`, which tells you where to sample or record next.
- **Data quality:** `qc_issues` and the taxonomy-dependent links are curation targets.

## Splits

Records are assigned to train, val or test by **2° geographic cell** (hashed, about 80/10/10), so neighbouring records don't leak across splits. Drop pairs with `cross_split = true` for leakage-free evaluation. Records without coordinates are `unassigned`.

Current sizes: recordings 9,035 / 651 / 1,855; BOLD records 3,524 / 307 / 609. The sizes are uneven because whole cells are hashed.

## Embeddings (run these yourself)

```bash
# DNA: DNABERT-S (zhihan1996/DNABERT-S), mean-pooled 768-d, identical sequences embedded once
pip install torch transformers einops pyarrow
python scripts/embed_dna.py --dataset .            # -> embeddings/sequences_dnabert_s.parquet

# Audio: Perch v2 via perch-hoplite (install it first: it pins librosa < 0.12)
pip install perch-hoplite tensorflow pyarrow soundfile
python scripts/embed_audio.py --dataset . --limit 500   # trial run; drop --limit for all
                                                        # -> embeddings/recordings_perch_v2_cpu.parquet
```

Audio is downloaded once into `cache/audio/` at one request per second. Embedding every recording means about 11.5k downloads; start with `--limit` or `--split test`.

## Known gaps

- **DNA embeddings aren't precomputed.** Run `embed_dna.py` (it embeds COI-5P only by default; `--marker ''` for all).
- **BOLD records are clipped to a box around Argentina,** so recordings near the borders can pair with records in Chile, Uruguay, Paraguay, Bolivia and southern Brazil.
- **Probable BINs for recordings aren't asserted** anywhere: a recording has no BIN. Pairs only describe nearby vouchers.
- **Birds are the best-documented group;** don't generalise results to other taxa without care.

## Licences

The source records carry their own licences, which are kept per row. Recordings are mostly **CC BY-NC-SA / CC BY-NC** (11,435 of 11,541 are `non-commercial research only`). BOLD records via GBIF are mostly CC BY. Treat the dataset as **CC BY-NC 4.0** overall and filter on `training_use` for anything beyond non-commercial research.

## Provenance and reproduction

Built from these GBIF downloads (interpreted with COL XR):
- xeno-canto, Argentina, 11,541 records: https://doi.org/10.15468/dl.nwn6uw
- BOLD (iBOL dataset), Aves (COL XR), with coordinates and no geospatial issues, DwC-A with the DNA-derived-data extension, 39,927 records, clipped to 4,440: https://doi.org/10.15468/dl.m2gawa (download `0021196-261118162104854`)

Source datasets: xeno-canto (https://doi.org/10.15468/qv0ksn) and iBOL (https://doi.org/10.15468/inygc6).

```bash
python scripts/build.py --xc <xeno-canto dir> --bold <BOLD dwca dir> \
  --doi 10.15468/dl.nwn6uw --doi 10.15468/dl.m2gawa --out .
python scripts/make_metadata.py --dataset .
python scripts/qc_report.py --dataset .     # -> QC_ISSUES.md
mlcroissant validate --jsonld croissant.json
```

Parameters (in `build.py`): pairs ≤ 500 km; same event ≤ 1 km; splits on 2° cells; site evidence on 1° cells. Counts and parameters for this build are in `build_report.json`.
