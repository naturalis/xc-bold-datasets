#!/usr/bin/env python3
"""Build the xc-bold-argentina dataset from unzipped GBIF DwC-A downloads.

    python scripts/build.py --xc <dir> [--xc <dir> ...] --bold <dir> [--bold <dir> ...] \
        --doi <download DOI> [--doi ...] --out <dataset dir>

Downloads must be interpreted with the Catalogue of Life XR checklist (checklistKey 7ddf754f-...), so taxonKey/speciesKey
are COL XR keys. Outputs Parquet tables under <out>/data/ and a build_report.json; make_metadata.py then writes
croissant.json, ro-crate-metadata.json and the datacard.
"""
import argparse
import csv
import glob
import json
import os
import sys
import time
from pathlib import Path

import duckdb

MAX_PAIR_KM = 500          # recording-sequence pairs kept up to this distance (distance stays a number, no cut-off below it)
EVENT_KM = 1.0             # recording-recording "possibly same event": same recordist, same date, within this distance
SPLIT_CELL_DEG = 2.0       # geographic blocks for train/val/test
SITE_CELL_DEG = 1.0        # cells for the site-evidence table


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def norm(h):
    h = h.strip().strip('"').strip("`")
    for sep in ("#", "/"):
        if sep in h:
            h = h.rsplit(sep, 1)[1]
    return h.lower().replace("_", "")


def reader(path):
    p = str(path).replace("'", "''")
    return (f"read_csv('{p}', delim='\\t', header=true, quote='', escape='', all_varchar=true, "
            f"null_padding=true, ignore_errors=true, sample_size=-1)")


def select(path, cols):
    hdr = next(csv.reader(open(path, encoding="utf-8"), delimiter="\t"))
    look = {}
    for h in hdr:
        look.setdefault(norm(h), h)
    parts = []
    for c in cols:
        src = look.get(norm(c)) or (look.get("coreid") if c == "gbifID" else None)
        parts.append(f'"{src}" AS "{c}"' if src else f'NULL::VARCHAR AS "{c}"')
    return f"SELECT {', '.join(parts)} FROM {reader(path)}"


def union(dirs, fname, cols, extra=""):
    qs = []
    for d in dirs:
        for f in sorted(glob.glob(str(Path(d) / fname))):
            qs.append(select(f, cols) + extra)
    return " UNION ALL BY NAME ".join(qs) if qs else "SELECT " + ", ".join(f"NULL::VARCHAR \"{c}\"" for c in cols) + " WHERE false"


OCC = ["gbifID", "datasetKey", "occurrenceID", "catalogNumber", "basisOfRecord", "eventDate", "eventTime", "year",
       "decimalLatitude", "decimalLongitude", "coordinateUncertaintyInMeters", "countryCode", "stateProvince", "locality",
       "taxonKey", "speciesKey", "species", "genus", "family", "scientificName", "taxonRank", "vernacularName",
       "recordedBy", "sex", "lifeStage", "behavior", "associatedTaxa", "dynamicProperties", "license", "issue",
       "institutionCode", "fieldNumber", "associatedSequences", "disposition", "verbatimIdentification"]
MEDIA = ["gbifID", "type", "format", "identifier", "license"]
DNA = ["gbifID", "targetgene", "dnasequence"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xc", action="append", required=True)
    ap.add_argument("--bold", action="append", required=True)
    ap.add_argument("--doi", action="append", default=[])
    ap.add_argument("--download-key", action="append", default=[], help="GBIF download keys without a DOI yet")
    ap.add_argument("--out", required=True)
    ap.add_argument("--bold-bbox", default="-60,-80,-17,-48", help="min_lat,min_lon,max_lat,max_lon for BOLD records")
    a = ap.parse_args()
    out = Path(a.out); (out / "data").mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("""CREATE MACRO hv(a, b, c, d) AS 2 * 6371.0088 * asin(sqrt(power(sin(radians(c - a) / 2), 2)
                   + cos(radians(a)) * cos(radians(c)) * power(sin(radians(d - b) / 2), 2)))""")
    con.execute("""CREATE MACRO training_use(l) AS CASE
        WHEN l IS NULL OR l = '' THEN 'unknown'
        WHEN regexp_matches(lower(l), '(by-nc|by_nc)') THEN 'non-commercial research only'
        WHEN regexp_matches(lower(l), '(cc0|zero|publicdomain)') THEN 'allowed'
        WHEN regexp_matches(lower(l), '(licenses/by/|licenses/by-sa/|cc_by_[0-9]|cc_by_sa|cc-by)') THEN 'allowed with attribution'
        WHEN regexp_matches(lower(l), 'copyright') THEN 'not cleared'
        ELSE 'check terms' END""")
    con.execute(f"""CREATE MACRO cell(lat, lon, d) AS
        CASE WHEN lat IS NULL THEN NULL ELSE (floor(lat / d)::INT)::VARCHAR || '_' || (floor(lon / d)::INT)::VARCHAR END""")
    con.execute("""CREATE MACRO split_of(c) AS CASE WHEN c IS NULL THEN 'unassigned'
        WHEN hash(c) % 10 = 0 THEN 'test' WHEN hash(c) % 10 = 1 THEN 'val' ELSE 'train' END""")

    log("loading downloads")
    con.execute(f"CREATE TABLE xo AS {union(a.xc, 'occurrence.txt', OCC)}")
    con.execute(f"CREATE TABLE xm AS {union(a.xc, 'multimedia.txt', MEDIA)}")
    con.execute(f"CREATE TABLE bo_dwca AS {union(a.bold, 'occurrence.txt', OCC)}")
    con.execute(f"CREATE TABLE bv AS {union(a.bold, 'verbatim.txt', ['gbifID', 'taxonID'])}")
    simple = [f for d in a.bold for f in glob.glob(str(Path(d) / '*.csv'))]
    SIMPLE = [c for c in OCC if c not in ("verbatimIdentification", "fieldNumber")] + ["recordNumber", "verbatimScientificName"]
    con.execute("CREATE TABLE bo_simple AS " + (" UNION ALL BY NAME ".join(select(f, SIMPLE) for f in simple) if simple else
                "SELECT " + ", ".join(f"NULL::VARCHAR \"{c}\"" for c in SIMPLE) + " WHERE false"))
    if simple:
        log(f"  SIMPLE_CSV BOLD file(s): {simple} (no sequences, no submitted identification)")
    lat0, lon0, lat1, lon1 = map(float, a.bold_bbox.split(","))
    # merge: DwC-A rows first (they carry sequences and verbatimIdentification), simple-CSV rows fill in the rest
    con.execute(f"""CREATE TABLE bo AS SELECT * FROM (
        SELECT *, 1 AS src_rank, 'dwca' AS bold_source FROM bo_dwca
        UNION ALL BY NAME
        SELECT * EXCLUDE (recordNumber, verbatimScientificName), recordNumber AS fieldNumber, NULL AS verbatimIdentification,
               2 AS src_rank, 'simple_csv' AS bold_source FROM bo_simple)
      WHERE TRY_CAST(decimalLatitude AS DOUBLE) BETWEEN {lat0} AND {lat1} AND TRY_CAST(decimalLongitude AS DOUBLE) BETWEEN {lon0} AND {lon1}
      QUALIFY row_number() OVER (PARTITION BY gbifID ORDER BY src_rank) = 1""")
    dna_files = [d for d in a.bold]
    con.execute("CREATE TABLE bd AS " + " UNION ALL BY NAME ".join(
        [union([d], 'verbatim/dnaderiveddata.txt', DNA) for d in dna_files] + [union([d], 'dnaderiveddata.txt', DNA) for d in dna_files]))
    for t in ("xo", "xm", "bo", "bv", "bd"):
        log(f"  {t}: {con.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
    if con.execute("SELECT count(*) FROM bd").fetchone()[0] == 0:
        log("WARNING: no DNA sequences in the BOLD download(s); sequences will be empty (use a DWCA download)")

    log("recordings")
    con.execute(f"""
    CREATE TABLE recordings AS
    WITH snd AS (SELECT DISTINCT ON (gbifID) gbifID, identifier AS audio_url, format AS audio_format, license AS audio_license
                 FROM xm WHERE type ILIKE '%sound%' OR format ILIKE 'audio%'),
         spg AS (SELECT DISTINCT ON (gbifID) gbifID, identifier AS spectrogram_url FROM xm
                 WHERE (type ILIKE '%image%' OR format ILIKE 'image%') AND identifier ILIKE '%spectrogram%'),
         base AS (
           SELECT DISTINCT ON (o.gbifID) o.*, TRY_CAST(o.decimalLatitude AS DOUBLE) lat, TRY_CAST(o.decimalLongitude AS DOUBLE) lon,
                  CASE WHEN starts_with(coalesce(o.dynamicProperties, ''), '"') THEN replace(o.dynamicProperties[2:-2], '""', '"')
                       ELSE o.dynamicProperties END AS dp
           FROM xo o)
    SELECT 'xc:' || b.catalogNumber AS record_id, b.gbifID AS gbif_id, b.catalogNumber AS catalog_number, b.occurrenceID AS occurrence_id,
           b.datasetKey AS dataset_key, TRY_CAST(left(b.eventDate, 10) AS DATE) AS event_date, b.eventTime AS event_time,
           TRY_CAST(b.year AS INTEGER) AS year, b.lat, b.lon, TRY_CAST(b.coordinateUncertaintyInMeters AS DOUBLE) AS coord_uncertainty_m,
           b.countryCode AS country_code, b.stateProvince AS state_province, b.locality,
           b.taxonKey AS taxon_key, b.speciesKey AS species_key, b.species, b.genus, b.family, b.scientificName AS scientific_name,
           b.taxonRank AS taxon_rank, b.vernacularName AS vernacular_name, b.recordedBy AS recorded_by, b.sex, b.lifeStage AS life_stage,
           b.behavior AS sound_type,
           CASE WHEN json_valid(b.dp) THEN b.dp->>'recordingDevice' END AS recording_device,
           CASE WHEN json_valid(b.dp) THEN b.dp->>'microphone' END AS microphone,
           nullif(trim(regexp_replace(coalesce(b.associatedTaxa, ''), '^has background sounds:\\s*', '')), '') AS background_species,
           s.audio_url, s.audio_format, s.audio_license, g.spectrogram_url, b.license AS record_license,
           training_use(coalesce(s.audio_license, b.license)) AS training_use,
           cell(b.lat, b.lon, {SPLIT_CELL_DEG}) AS split_cell, split_of(cell(b.lat, b.lon, {SPLIT_CELL_DEG})) AS split,
           CASE WHEN b.lat IS NOT NULL AND b.eventDate IS NOT NULL THEN md5(coalesce(b.recordedBy, '') || '|' || left(b.eventDate, 10) || '|'
                || round(b.lat, 2)::VARCHAR || '|' || round(b.lon, 2)::VARCHAR) END AS session_id,
           'https://xeno-canto.org/' || regexp_replace(b.catalogNumber, '^XC', '') AS xc_url,
           'https://www.gbif.org/occurrence/' || b.gbifID AS gbif_url
    FROM base b LEFT JOIN snd s USING (gbifID) LEFT JOIN spg g USING (gbifID)
    """)

    log("sequences")
    con.execute(f"""
    CREATE TABLE sequences AS
    WITH d0 AS (SELECT gbifID, targetgene AS marker,
                 regexp_replace(regexp_replace(upper(dnasequence), '[\\s\\-\\.]', '', 'g'), '^N+|N+$', '', 'g') AS seq
               FROM bd WHERE dnasequence IS NOT NULL AND dnasequence <> ''),
         d AS (SELECT gbifID, marker, seq, n_markers FROM (
                 SELECT *, count(*) OVER (PARTITION BY gbifID) AS n_markers,
                        row_number() OVER (PARTITION BY gbifID ORDER BY (marker = 'COI-5P') DESC NULLS LAST, length(seq) DESC) AS rk
                 FROM d0 WHERE length(seq) > 0) WHERE rk = 1),   -- prefer the COI-5P barcode when a record has several markers
         b AS (SELECT DISTINCT ON (o.gbifID) o.*, v.taxonID AS bin_verbatim, TRY_CAST(o.decimalLatitude AS DOUBLE) lat,
                 TRY_CAST(o.decimalLongitude AS DOUBLE) lon FROM bo o LEFT JOIN bv v USING (gbifID))
    SELECT 'bold:' || b.occurrenceID AS sequence_id, b.gbifID AS gbif_id, b.occurrenceID AS process_id,
           CASE WHEN regexp_matches(coalesce(nullif(b.bin_verbatim, ''), replace(b.taxonKey, 'BOLD.', 'BOLD:')), '^BOLD:[A-Z]{{3}}[0-9]{{4}}$')
                THEN coalesce(nullif(b.bin_verbatim, ''), replace(b.taxonKey, 'BOLD.', 'BOLD:')) END AS bin,
           b.taxonKey AS taxon_key, nullif(b.speciesKey, '') AS species_key, nullif(b.species, '') AS species, b.genus, b.family,
           b.verbatimIdentification AS verbatim_identification,
           nullif(regexp_extract(b.verbatimIdentification, '^([A-Z][a-z]+ [a-z][a-z-]+)', 1), '') AS name_species,
           nullif(b.speciesKey, '') IS NULL AS bin_above_species,
           b.institutionCode AS institution, b.catalogNumber AS catalog_number, b.fieldNumber AS field_number,
           b.basisOfRecord AS basis_of_record, b.disposition, TRY_CAST(left(b.eventDate, 10) AS DATE) AS event_date,
           TRY_CAST(b.year AS INTEGER) AS year, b.lat, b.lon, TRY_CAST(b.coordinateUncertaintyInMeters AS DOUBLE) AS coord_uncertainty_m,
           b.countryCode AS country_code, b.stateProvince AS state_province, b.locality, b.recordedBy AS recorded_by,
           d.marker, d.n_markers, d.seq AS sequence, md5(d.seq) AS seq_md5, length(d.seq) AS seq_len,
           nullif(regexp_extract(coalesce(b.associatedSequences, ''), '([A-Z]{{1,2}}_?[0-9]{{5,8}})', 1), '') AS genbank,
           b.license AS record_license, training_use(b.license) AS training_use,
           cell(b.lat, b.lon, {SPLIT_CELL_DEG}) AS split_cell, split_of(cell(b.lat, b.lon, {SPLIT_CELL_DEG})) AS split,
           'https://portal.boldsystems.org/record/' || b.occurrenceID AS bold_url,
           CASE WHEN regexp_matches(coalesce(nullif(b.bin_verbatim, ''), replace(b.taxonKey, 'BOLD.', 'BOLD:')), '^BOLD:[A-Z]{{3}}[0-9]{{4}}$')
                THEN 'https://portal.boldsystems.org/bin/' || coalesce(nullif(b.bin_verbatim, ''), replace(b.taxonKey, 'BOLD.', 'BOLD:')) END AS bin_url,
           'https://www.gbif.org/occurrence/' || b.gbifID AS gbif_url
    FROM b LEFT JOIN d USING (gbifID)
    """)
    con.execute("ALTER TABLE sequences ADD COLUMN has_sequence BOOLEAN")
    con.execute("UPDATE sequences SET has_sequence = sequence IS NOT NULL")
    con.execute("ALTER TABLE sequences ADD COLUMN bold_source VARCHAR")
    con.execute("UPDATE sequences SET bold_source = (SELECT bold_source FROM bo WHERE bo.gbifID = sequences.gbif_id)")

    log("taxa")
    con.execute("""
    CREATE TABLE taxa AS
    WITH sp AS (
      SELECT species_key, any_value(species) AS name, any_value(genus) AS genus, any_value(family) AS family,
             count(*) AS n_recordings FROM recordings WHERE species_key IS NOT NULL GROUP BY 1),
    sq AS (SELECT species_key, count(*) AS n_sequences, string_agg(DISTINCT bin, '; ') AS bins FROM sequences WHERE species_key IS NOT NULL GROUP BY 1),
    bins AS (
      SELECT bin, any_value(species_key) AS species_key, any_value(coalesce(species, genus)) AS colxr_parent,
             bool_or(bin_above_species) AS above_species, string_agg(DISTINCT name_species, '; ') AS verbatim_names,
             count(*) AS n_sequences, any_value(genus) AS genus, any_value(family) AS family FROM sequences GROUP BY 1)
    SELECT 'species' AS kind, sp.species_key AS taxon_id, sp.name, NULL::VARCHAR AS colxr_parent, sp.genus, sp.family,
           sp.n_recordings, coalesce(sq.n_sequences, 0) AS n_sequences, sq.bins, NULL::BOOLEAN AS bin_above_species, NULL::VARCHAR AS verbatim_names
    FROM sp LEFT JOIN sq USING (species_key)
    UNION ALL
    SELECT 'species', sq.species_key, s.species, NULL, s.genus, s.family, 0, sq.n_sequences, sq.bins, NULL, NULL
    FROM sq JOIN (SELECT DISTINCT species_key, species, genus, family FROM sequences) s USING (species_key)
    WHERE sq.species_key NOT IN (SELECT species_key FROM sp)
    UNION ALL
    SELECT 'bin', bin, bin, colxr_parent, genus, family, 0, n_sequences, NULL, above_species, verbatim_names FROM bins
    """)

    log("pairs")
    con.execute(f"""
    CREATE TABLE p_rs AS   -- recording x sequence, same species (COL XR, or verbatim name when COL XR puts the BIN above species)
    SELECT r.record_id AS a_id, 'recording' AS a_type, s.sequence_id AS b_id, 'sequence' AS b_type,
           5 AS level, 'same_species_nearby' AS level_name, coalesce(s.species_key, r.species_key) AS species_key,
           round(hv(r.lat, r.lon, s.lat, s.lon), 3) AS distance_km, abs(r.year - s.year) AS years_apart,
           abs(datediff('day', r.event_date, s.event_date)) AS days_apart, NULL::BOOLEAN AS same_bin, NULL::BOOLEAN AS same_hash,
           s.species_key IS NULL AS taxonomy_dependent, s.bin AS bin, r.split <> s.split AS cross_split
    FROM recordings r JOIN sequences s
      ON (s.species_key IS NOT NULL AND s.species_key = r.species_key)
      OR (s.species_key IS NULL AND s.name_species IS NOT NULL AND s.name_species = r.species)
    WHERE r.lat IS NOT NULL AND s.lat IS NOT NULL AND hv(r.lat, r.lon, s.lat, s.lon) <= {MAX_PAIR_KM}
    """)
    con.execute("""
    CREATE TABLE p_ss AS   -- sequence x sequence: same specimen (1), same haplotype (3), same BIN (4); one row per pair, strongest level
    WITH c AS (
      SELECT a.sequence_id AS a_id, b.sequence_id AS b_id,
             (regexp_matches(coalesce(a.catalog_number, ''), '[0-9]{2,}') AND a.catalog_number = b.catalog_number
              AND a.institution IS NOT DISTINCT FROM b.institution AND hv(a.lat, a.lon, b.lat, b.lon) <= 1
              AND a.genus IS NOT DISTINCT FROM b.genus) AS same_specimen,
             coalesce(a.seq_md5 = b.seq_md5 AND a.marker IS NOT DISTINCT FROM b.marker, false) AS same_hash, a.bin = b.bin AS same_bin, a.species_key AS sk_a, b.species_key AS sk_b,
             a.lat AS la, a.lon AS lo, b.lat AS lb, b.lon AS lob, a.year ya, b.year yb, a.event_date da, b.event_date db,
             a.split <> b.split AS cross_split, a.bin AS bin
      FROM sequences a JOIN sequences b ON a.sequence_id < b.sequence_id
       AND (a.bin = b.bin OR (a.seq_md5 IS NOT NULL AND a.seq_md5 = b.seq_md5)
            OR (regexp_matches(coalesce(a.catalog_number, ''), '[0-9]{2,}') AND a.catalog_number = b.catalog_number)))
    SELECT a_id, 'sequence' a_type, b_id, 'sequence' b_type,
           CASE WHEN same_specimen THEN 1 WHEN same_hash THEN 3 ELSE 4 END AS level,
           CASE WHEN same_specimen THEN 'same_organism' WHEN same_hash THEN 'same_haplotype' ELSE 'same_bin' END AS level_name,
           coalesce(sk_a, sk_b) AS species_key, round(hv(la, lo, lb, lob), 3) AS distance_km, abs(ya - yb) AS years_apart,
           abs(datediff('day', da, db)) AS days_apart, same_bin, same_hash, (sk_a IS NULL OR sk_b IS NULL) AS taxonomy_dependent,
           bin, cross_split
    FROM c WHERE same_specimen OR same_hash OR same_bin
    """)
    con.execute(f"""
    CREATE TABLE p_rr AS   -- recording x recording, SAME SPECIES: possibly same event (same recordist, same date, within {EVENT_KM} km)
    -- (co-recorded other species are grouped by recordings.session_id instead of pairs)
    SELECT a.record_id a_id, 'recording' a_type, b.record_id b_id, 'recording' b_type, 2 AS level, 'possibly_same_event' AS level_name,
           a.species_key AS species_key,
           round(hv(a.lat, a.lon, b.lat, b.lon), 3) AS distance_km, 0 AS years_apart, 0 AS days_apart,
           NULL::BOOLEAN same_bin, NULL::BOOLEAN same_hash, false AS taxonomy_dependent, NULL::VARCHAR AS bin, a.split <> b.split AS cross_split
    FROM recordings a JOIN recordings b ON a.record_id < b.record_id AND a.event_date = b.event_date AND a.recorded_by = b.recorded_by
      AND a.species_key = b.species_key
    WHERE a.lat IS NOT NULL AND b.lat IS NOT NULL AND hv(a.lat, a.lon, b.lat, b.lon) <= {EVENT_KM}
    """)
    con.execute("CREATE TABLE pairs AS SELECT row_number() OVER () AS pair_id, * FROM (SELECT * FROM p_ss UNION ALL BY NAME SELECT * FROM p_rr UNION ALL BY NAME SELECT * FROM p_rs) ORDER BY level, distance_km")

    log("qc issues")
    con.execute("""
    CREATE TABLE qc_issues AS
    SELECT 'catalog_number_shared_by_different_genera' AS issue, a.sequence_id AS a_id, b.sequence_id AS b_id,
           a.institution, a.catalog_number, a.species AS a_species, b.species AS b_species, a.bin AS a_bin, b.bin AS b_bin
    FROM sequences a JOIN sequences b ON a.sequence_id < b.sequence_id AND a.catalog_number = b.catalog_number
      AND a.institution IS NOT DISTINCT FROM b.institution AND regexp_matches(coalesce(a.catalog_number, ''), '[0-9]{2,}')
      AND a.genus IS DISTINCT FROM b.genus
    UNION ALL
    SELECT 'same_specimen_different_bin', a.sequence_id, b.sequence_id, a.institution, a.catalog_number, a.species, b.species, a.bin, b.bin
    FROM sequences a JOIN sequences b ON a.sequence_id < b.sequence_id AND a.catalog_number = b.catalog_number
      AND a.institution IS NOT DISTINCT FROM b.institution AND regexp_matches(coalesce(a.catalog_number, ''), '[0-9]{2,}')
      AND a.genus IS NOT DISTINCT FROM b.genus AND a.bin IS NOT NULL AND b.bin IS NOT NULL AND a.bin <> b.bin
    UNION ALL
    SELECT 'same_sequence_different_species', a.sequence_id, b.sequence_id, a.institution, a.catalog_number, a.species, b.species, a.bin, b.bin
    FROM sequences a JOIN sequences b ON a.sequence_id < b.sequence_id AND a.seq_md5 = b.seq_md5
      AND a.marker IS NOT DISTINCT FROM b.marker AND a.species_key <> b.species_key
    """)

    log("site evidence")
    con.execute(f"""
    CREATE TABLE site_evidence AS
    WITH r AS (SELECT species_key, any_value(species) sp, cell(lat, lon, {SITE_CELL_DEG}) c, count(*) n, max(year) y FROM recordings
               WHERE species_key IS NOT NULL AND lat IS NOT NULL GROUP BY 1, 3),
         s AS (SELECT coalesce(species_key, name_species) species_key, any_value(coalesce(species, name_species)) sp,
                      cell(lat, lon, {SITE_CELL_DEG}) c, count(*) n, max(year) y FROM sequences WHERE lat IS NOT NULL GROUP BY 1, 3)
    SELECT coalesce(r.species_key, s.species_key) AS species_key, coalesce(r.sp, s.sp) AS species, coalesce(r.c, s.c) AS cell_1deg,
           coalesce(r.n, 0) AS n_recordings, coalesce(s.n, 0) AS n_sequences, r.y AS last_recording_year, s.y AS last_sequence_year,
           CASE WHEN r.n IS NOT NULL AND s.n IS NOT NULL THEN 'both' WHEN r.n IS NOT NULL THEN 'sound_only' ELSE 'dna_only' END AS evidence
    FROM r FULL OUTER JOIN s ON r.species_key = s.species_key AND r.c = s.c
    """)

    log("splits")
    con.execute("""CREATE TABLE splits AS
      SELECT record_id AS id, 'recording' AS type, split_cell, split FROM recordings
      UNION ALL SELECT sequence_id, 'sequence', split_cell, split FROM sequences""")

    for t in ("recordings", "sequences", "taxa", "pairs", "site_evidence", "splits", "qc_issues"):
        p = str(out / "data" / f"{t}.parquet").replace("'", "''")
        con.execute(f"COPY {t} TO '{p}' (FORMAT parquet, COMPRESSION zstd)")
        log(f"  data/{t}.parquet: {con.execute(f'SELECT count(*) FROM {t}').fetchone()[0]} rows")

    rep = {
        "built": time.strftime("%Y-%m-%d %H:%M"), "download_dois": a.doi, "download_keys": a.download_key,
        "inputs": {"xc": a.xc, "bold": a.bold},
        "params": {"max_pair_km": MAX_PAIR_KM, "event_km": EVENT_KM, "split_cell_deg": SPLIT_CELL_DEG, "site_cell_deg": SITE_CELL_DEG},
        "counts": {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("recordings", "sequences", "taxa", "pairs", "site_evidence", "qc_issues")},
        "pairs_by_level": dict(con.execute("SELECT level_name, count(*) FROM pairs GROUP BY 1 ORDER BY min(level)").fetchall()),
        "recordings_with_sequence_pair_within_50km": con.execute(
            "SELECT count(DISTINCT a_id) FROM pairs WHERE level_name='same_species_nearby' AND distance_km <= 50").fetchone()[0],
        "species_with_both": con.execute("SELECT count(DISTINCT species_key) FROM site_evidence WHERE evidence='both'").fetchone()[0],
        "recording_species": con.execute("SELECT count(DISTINCT species_key) FROM recordings").fetchone()[0],
        "sequence_species": con.execute("SELECT count(DISTINCT coalesce(species_key, name_species)) FROM sequences").fetchone()[0],
        "sessions_with_2plus_recordings": con.execute("SELECT count(*) FROM (SELECT session_id FROM recordings WHERE session_id IS NOT NULL GROUP BY 1 HAVING count(*) > 1)").fetchone()[0],
        "sequences_with_dna": con.execute("SELECT count(*) FROM sequences WHERE has_sequence").fetchone()[0],
        "markers": dict(con.execute("SELECT coalesce(marker, 'none'), count(*) FROM sequences GROUP BY 1 ORDER BY 2 DESC").fetchall()),
        "bold_source": dict(con.execute("SELECT bold_source, count(*) FROM sequences GROUP BY 1").fetchall()),
        "bins_above_species": con.execute("SELECT count(DISTINCT bin) FROM sequences WHERE bin_above_species").fetchone()[0],
        "training_use_recordings": dict(con.execute("SELECT training_use, count(*) FROM recordings GROUP BY 1").fetchall()),
        "split_counts": dict(con.execute("SELECT type || ':' || split, count(*) FROM splits GROUP BY 1 ORDER BY 1").fetchall()),
    }
    (out / "build_report.json").write_text(json.dumps(rep, indent=2, default=str))
    log(json.dumps(rep["counts"]) + " " + json.dumps(rep["pairs_by_level"]))


if __name__ == "__main__":
    main()
