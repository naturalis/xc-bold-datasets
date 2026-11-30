#!/usr/bin/env python3
"""Write croissant.json, ro-crate-metadata.json for the built dataset (run after build.py).

    python scripts/make_metadata.py --dataset .
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import pyarrow.parquet as pq

VERSION = "0.1.0"
NAME = "xc-bold-argentina"
TITLE = "xeno-canto x BOLD, Argentina: linked bird sound and DNA-barcode records (v0.1)"
DESC = ("Integration dataset linking xeno-canto bird sound recordings from Argentina with BOLD DNA-barcode records "
        "(via GBIF) of the same species, BIN, haplotype or specimen. Tables of recordings, BOLD records (with COI "
        "sequences where available), taxa (with BIN placement under the Catalogue of Life XR), typed pairs with alignment "
        "levels and continuous distance/time, site-level evidence, geographic splits and QC issues. Audio is referenced by "
        "URL; embeddings (Perch v2 for audio, DNABERT-S for DNA) are produced by the included scripts.")
LICENSE = "https://creativecommons.org/licenses/by-nc/4.0/"

TABLE_DESC = {
    "recordings": "xeno-canto recordings in Argentina (one row per recording); audio and spectrogram by URL.",
    "sequences": "BOLD records near Argentina (one row per BOLD process ID); one sequence per record (COI-5P preferred) where the download carried it (has_sequence).",
    "taxa": "Species (COL XR keys) and BINs with their COL XR placement; bin_above_species marks BINs that COL XR places at genus level or higher.",
    "pairs": "Typed links between records. level 1 same_organism, 2 possibly_same_event (same-species recordings, same recordist/date, <=1 km), "
             "3 same_haplotype, 4 same_bin, 5 same_species_nearby (recording x BOLD record, <=500 km). distance_km, years_apart, days_apart kept as numbers.",
    "site_evidence": "Species x 1-degree cell: number of recordings and BOLD records, last year of each, evidence = both | sound_only | dna_only.",
    "splits": "Geographic block split (2-degree cells, hashed 80/10/10) for recordings and BOLD records; use to avoid spatial leakage.",
    "qc_issues": "Data-quality conflicts found while linking (e.g. one catalogue number used for different genera).",
}
COL_DESC = {
    "record_id": "Stable id 'xc:<catalogNumber>'.", "sequence_id": "Stable id 'bold:<processid>'.",
    "gbif_id": "GBIF occurrence key.", "gbif_url": "GBIF occurrence page.", "audio_url": "xeno-canto audio file URL.",
    "spectrogram_url": "xeno-canto spectrogram image URL.", "species_key": "Catalogue of Life XR species key (as interpreted by GBIF).",
    "taxon_key": "Most specific COL XR key (a BIN key 'BOLD.XXX0000' for BOLD records).", "bin": "BOLD BIN (BOLD:XXX0000).",
    "bin_above_species": "True when COL XR places this BIN above species level (species_key is null).",
    "sequence": "Cleaned COI sequence: upper-case, gaps/whitespace removed, end Ns trimmed.",
    "seq_md5": "MD5 of the cleaned sequence (reproduces GBIF nucleotideSequenceID).", "has_sequence": "Whether a sequence is present.", "marker": "Marker of the selected sequence (COI-5P preferred when a record carries several).", "n_markers": "Number of marker sequences the record carries in the download.",
    "training_use": "Derived from the licence: allowed | allowed with attribution | non-commercial research only | not cleared | check terms.",
    "split": "train | val | test | unassigned (no coordinates).", "split_cell": "2-degree cell id used for the split.",
    "session_id": "Hash of recordist + date + ~1 km cell: recordings made together.",
    "background_species": "Other species audible in the recording (xeno-canto 'also' field), semicolon/comma separated.",
    "sound_type": "xeno-canto sound type (song, call, ...).", "level": "Alignment level 1 (strongest) .. 5.",
    "level_name": "same_organism | possibly_same_event | same_haplotype | same_bin | same_species_nearby.",
    "distance_km": "Great-circle distance between the two records.", "years_apart": "Absolute difference in collection/recording year.",
    "days_apart": "Absolute difference in dates (days).", "taxonomy_dependent": "True when the link relies on a BIN that COL XR places above species.",
    "cross_split": "True when the two records fall in different splits (drop for leakage-free evaluation).",
}
DTYPE = {"string": "sc:Text", "large_string": "sc:Text", "double": "sc:Float", "float": "sc:Float", "int32": "sc:Integer",
         "int64": "sc:Integer", "bool": "sc:Boolean", "date32[day]": "sc:Date"}

CONTEXT = {"@language": "en", "@vocab": "https://schema.org/", "citeAs": "cr:citeAs", "column": "cr:column",
           "conformsTo": "dct:conformsTo", "cr": "http://mlcommons.org/croissant/", "rai": "http://mlcommons.org/croissant/RAI/",
           "data": {"@id": "cr:data", "@type": "@json"}, "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
           "dct": "http://purl.org/dc/terms/", "examples": {"@id": "cr:examples", "@type": "@json"}, "extract": "cr:extract",
           "field": "cr:field", "fileProperty": "cr:fileProperty", "fileObject": "cr:fileObject", "fileSet": "cr:fileSet",
           "format": "cr:format", "includes": "cr:includes", "isLiveDataset": "cr:isLiveDataset", "jsonPath": "cr:jsonPath",
           "key": "cr:key", "md5": "cr:md5", "parentField": "cr:parentField", "path": "cr:path", "recordSet": "cr:recordSet",
           "references": "cr:references", "regex": "cr:regex", "repeated": "cr:repeated", "replace": "cr:replace",
           "sc": "https://schema.org/", "separator": "cr:separator", "source": "cr:source", "subField": "cr:subField",
           "transform": "cr:transform", "samplingRate": "cr:samplingRate", "equivalentProperty": "cr:equivalentProperty"}


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=".")
    ds = Path(ap.parse_args().dataset)
    rep = json.loads((ds / "build_report.json").read_text())
    tables = [t for t in TABLE_DESC if (ds / "data" / f"{t}.parquet").exists()]

    # ---------------- Croissant
    dist, rsets = [], []
    for t in tables:
        p = ds / "data" / f"{t}.parquet"
        dist.append({"@type": "cr:FileObject", "@id": f"{t}-file", "name": f"{t}.parquet", "contentUrl": f"data/{t}.parquet",
                     "encodingFormat": "application/x-parquet", "sha256": sha256(p), "contentSize": f"{p.stat().st_size} B"})
        fields = []
        for f in pq.read_schema(p):
            dt = "sc:URL" if f.name.endswith("_url") else DTYPE.get(str(f.type), "sc:Text")
            fd = {"@type": "cr:Field", "@id": f"{t}/{f.name}", "name": f.name, "dataType": dt,
                  "source": {"fileObject": {"@id": f"{t}-file"}, "extract": {"column": f.name}}}
            if f.name in COL_DESC:
                fd["description"] = COL_DESC[f.name]
            fields.append(fd)
        rs = {"@type": "cr:RecordSet", "@id": t, "name": t, "description": TABLE_DESC[t], "field": fields}
        key = {"recordings": "record_id", "sequences": "sequence_id", "pairs": "pair_id"}.get(t)
        if key:
            rs["key"] = {"@id": f"{t}/{key}"}
        rsets.append(rs)
    dois = rep.get("download_dois", [])
    croissant = {
        "@context": CONTEXT, "@type": "sc:Dataset", "conformsTo": "http://mlcommons.org/croissant/1.0",
        "name": NAME, "alternateName": TITLE, "description": DESC, "version": VERSION, "license": LICENSE,
        "url": "https://www.gbif.org/", "datePublished": time.strftime("%Y-%m-%d"),
        "creator": {"@type": "Organization", "name": "Naturalis Biodiversity Center"},
        "keywords": ["bioacoustics", "DNA barcoding", "BOLD", "xeno-canto", "GBIF", "multimodal", "record linkage", "birds", "Argentina"],
        "citeAs": "Built from GBIF downloads " + ", ".join(f"https://doi.org/{d}" for d in dois)
                  + "; source datasets xeno-canto (https://doi.org/10.15468/qv0ksn) and iBOL (https://doi.org/10.15468/inygc6).",
        "isBasedOn": [f"https://doi.org/{d}" for d in dois],
        "distribution": dist, "recordSet": rsets,
    }
    (ds / "croissant.json").write_text(json.dumps(croissant, indent=2, ensure_ascii=False))

    # ---------------- RO-Crate
    files = [{"@id": f"data/{t}.parquet", "@type": "File", "name": f"{t}.parquet", "description": TABLE_DESC[t],
              "encodingFormat": "application/x-parquet", "contentSize": str((ds / 'data' / f'{t}.parquet').stat().st_size)} for t in tables]
    scripts = [{"@id": f"scripts/{s}", "@type": ["File", "SoftwareSourceCode"], "name": s, "programmingLanguage": "Python", "description": d}
               for s, d in [("build.py", "Builds all tables from unzipped GBIF downloads (DuckDB)."),
                            ("make_metadata.py", "Writes croissant.json and this RO-Crate."),
                            ("qc_report.py", "Writes QC_ISSUES.md from data/qc_issues.parquet."),
                            ("embed_audio.py", "Perch v2 / BirdNET audio embeddings via perch-hoplite (run by the user)."),
                            ("embed_dna.py", "DNABERT-S embeddings of COI sequences (zhihan1996/DNABERT-S; run by the user).")]]
    inputs = [{"@id": f"https://doi.org/{d}", "@type": "Dataset", "name": f"GBIF occurrence download {d}", "identifier": f"https://doi.org/{d}"}
              for d in dois]
    for k in rep.get("download_keys", []):
        inputs.append({"@id": f"https://www.gbif.org/occurrence/download/{k}", "@type": "Dataset",
                       "name": f"GBIF occurrence download {k} (Darwin Core Archive with DNA-derived data; DOI to be added)"})
    graph = [
        {"@id": "ro-crate-metadata.json", "@type": "CreativeWork", "conformsTo": {"@id": "https://w3id.org/ro/crate/1.1"}, "about": {"@id": "./"}},
        {"@id": "./", "@type": "Dataset", "name": TITLE, "description": DESC, "version": VERSION, "datePublished": time.strftime("%Y-%m-%d"),
         "license": {"@id": LICENSE}, "keywords": croissant["keywords"],
         "hasPart": [{"@id": f["@id"]} for f in files] + [{"@id": "croissant.json"}, {"@id": "README.md"}, {"@id": "QC_ISSUES.md"}, {"@id": "build_report.json"}]
                    + [{"@id": s["@id"]} for s in scripts],
         "isBasedOn": [{"@id": i["@id"]} for i in inputs], "mentions": [{"@id": "#build"}]},
        {"@id": "croissant.json", "@type": "File", "name": "Croissant metadata", "encodingFormat": "application/ld+json",
         "conformsTo": {"@id": "http://mlcommons.org/croissant/1.0"}},
        {"@id": "README.md", "@type": "File", "name": "Datacard", "encodingFormat": "text/markdown"},
        {"@id": "QC_ISSUES.md", "@type": "File", "name": "QC issues with notes and links (from data/qc_issues.parquet)", "encodingFormat": "text/markdown"},
        {"@id": "build_report.json", "@type": "File", "name": "Build report (counts, parameters)", "encodingFormat": "application/json"},
        {"@id": "#build", "@type": "CreateAction", "name": "Build xc-bold-argentina", "endTime": rep.get("built"),
         "instrument": [{"@id": "scripts/build.py"}, {"@id": "#colxr"}], "object": [{"@id": i["@id"]} for i in inputs],
         "result": [{"@id": f["@id"]} for f in files]},
        {"@id": "#colxr", "@type": "Dataset", "name": "Catalogue of Life Extended Release (as used by GBIF, checklistKey 7ddf754f-d193-4cc9-b351-99906754a03b)"},
        {"@id": LICENSE, "@type": "CreativeWork", "name": "CC BY-NC 4.0 (most restrictive licence of the source records; per-record licences in the tables)"},
    ] + files + scripts + inputs
    (ds / "ro-crate-metadata.json").write_text(json.dumps({"@context": "https://w3id.org/ro/crate/1.1/context", "@graph": graph}, indent=2))
    print(f"wrote croissant.json ({len(rsets)} record sets) and ro-crate-metadata.json ({len(graph)} entities)")


if __name__ == "__main__":
    main()
