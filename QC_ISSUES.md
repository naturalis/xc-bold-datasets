# QC issues

16 conflicts found while building the pairs (`data/qc_issues.parquet`). They are flags for curation, not verdicts: the build can't tell which record is wrong.

## `catalog_number_shared_by_different_genera` (8)

Two BOLD records give the same institution and catalogue number but are identified to different genera. They can't both be the same specimen. Possible causes: a typo in the catalogue number, a tissue or field number reused, or a misidentification. These pairs are excluded from `same_organism`.

| Record A | Species A | BIN A | Catalogue A | Record B | Species B | BIN B | Catalogue B |
|---|---|---|---|---|---|---|---|
| [KAARG156-07](https://portal.boldsystems.org/record/KAARG156-07) | *Aramides ypecaha* | BOLD:AAE6362 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 70211 | [KPARG356-08](https://portal.boldsystems.org/record/KPARG356-08) | — | BOLD:AAC4142 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 70211 |
| [KBARG237-07](https://portal.boldsystems.org/record/KBARG237-07) | *Cinclodes patagonicus* | BOLD:AAE9174 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 70646 | [KPARG117-08](https://portal.boldsystems.org/record/KPARG117-08) | *Milvago chimachima* | BOLD:AAE0679 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 70646 |
| [KBAR105-06](https://portal.boldsystems.org/record/KBAR105-06) | *Contopus fumigatus* | BOLD:AAS0091 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 69099 | [PTYRN001-11](https://portal.boldsystems.org/record/PTYRN001-11) | *Empidonax traillii* | BOLD:AAE9500 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 69099 |
| [KAARG416-07](https://portal.boldsystems.org/record/KAARG416-07) | *Emberizoides ypiranganus* | BOLD:AAF5480 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 68470 | [KPARG006-08](https://portal.boldsystems.org/record/KPARG006-08) | *Sicalis luteola* | BOLD:AAC8711 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 68470 |
| [AWCB096-09](https://portal.boldsystems.org/record/AWCB096-09) | *Lepidocolaptes angustirostris* | BOLD:AAB3149 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 69334 | [KBAR825-06](https://portal.boldsystems.org/record/KBAR825-06) | *Polioptila dumicola* | BOLD:AAC9150 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 69334 |
| [KPARG212-08](https://portal.boldsystems.org/record/KPARG212-08) | *Nothoprocta ornata* | BOLD:AAE1945 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 71120 | [KPARG296-08](https://portal.boldsystems.org/record/KPARG296-08) | *Lochmias nematura* | BOLD:AAF6265 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 71120 |
| [KAARG157-07](https://portal.boldsystems.org/record/KAARG157-07) | *Podiceps major* | BOLD:AAF2604 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 70212 | [KPARG357-08](https://portal.boldsystems.org/record/KPARG357-08) | — | BOLD:AAC4142 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 70212 |
| [KBARG079-07](https://portal.boldsystems.org/record/KBARG079-07) | *Serpophaga subcristata* | BOLD:ACF5450 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 69983 | [KPARG080-08](https://portal.boldsystems.org/record/KPARG080-08) | — | BOLD:AAB5891 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 69983 |

## `same_sequence_different_species` (8)

Two BOLD records have an identical cleaned sequence (same marker) but are identified to different species. Possible causes: misidentification, a sample mix-up or contamination, or genuinely shared haplotypes between close species. Pairs still appear as `same_haplotype` in `pairs`; check before using them as labels.

Records that recur across rows: [LBARG050-10](https://portal.boldsystems.org/record/LBARG050-10), [LBARG393-10](https://portal.boldsystems.org/record/LBARG393-10).

| Record A | Species A | BIN A | Catalogue A | Record B | Species B | BIN B | Catalogue B |
|---|---|---|---|---|---|---|---|
| [BARGN032-13](https://portal.boldsystems.org/record/BARGN032-13) | *Cranioleuca pyrrhophia* | BOLD:ACE3126 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 72329 | [LBARG050-10](https://portal.boldsystems.org/record/LBARG050-10) | *Microspingus torquatus* | no BIN | Bernardino Rivadavia Natural Sciences Museum 71505 |
| [BARGN402-16](https://portal.boldsystems.org/record/BARGN402-16) | *Cranioleuca pyrrhophia* | BOLD:ACE3126 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 72861 | [LBARG050-10](https://portal.boldsystems.org/record/LBARG050-10) | *Microspingus torquatus* | no BIN | Bernardino Rivadavia Natural Sciences Museum 71505 |
| [LBARG048-10](https://portal.boldsystems.org/record/LBARG048-10) | *Cranioleuca pyrrhophia* | BOLD:ACE3126 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 71503 | [LBARG050-10](https://portal.boldsystems.org/record/LBARG050-10) | *Microspingus torquatus* | no BIN | Bernardino Rivadavia Natural Sciences Museum 71505 |
| [LBARG050-10](https://portal.boldsystems.org/record/LBARG050-10) | *Microspingus torquatus* | no BIN | Bernardino Rivadavia Natural Sciences Museum 71505 | [LBARG058-10](https://portal.boldsystems.org/record/LBARG058-10) | *Cranioleuca pyrrhophia* | BOLD:ACE3126 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 71514 |
| [BBOL008-16](https://portal.boldsystems.org/record/BBOL008-16) | *Synallaxis azarae* | BOLD:AAD5529 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 72795 | [LBARG393-10](https://portal.boldsystems.org/record/LBARG393-10) | *Synallaxis scutata* | no BIN | Bernardino Rivadavia Natural Sciences Museum |
| [KBAR072-06](https://portal.boldsystems.org/record/KBAR072-06) | *Synallaxis azarae* | BOLD:AAD5529 | Bernardino Rivadavia Natural Sciences Museum MACN-Or 69077 | [LBARG393-10](https://portal.boldsystems.org/record/LBARG393-10) | *Synallaxis scutata* | no BIN | Bernardino Rivadavia Natural Sciences Museum |
| [KBAR073-06](https://portal.boldsystems.org/record/KBAR073-06) | *Synallaxis azarae* | BOLD:AAD5529 | University of Kansas, Natural History Museum KUNHM 97224 | [LBARG393-10](https://portal.boldsystems.org/record/LBARG393-10) | *Synallaxis scutata* | no BIN | Bernardino Rivadavia Natural Sciences Museum |
| [KBAR074-06](https://portal.boldsystems.org/record/KBAR074-06) | *Synallaxis azarae* | BOLD:AAD5529 | Cornell University, Museum of Vertebrates | [LBARG393-10](https://portal.boldsystems.org/record/LBARG393-10) | *Synallaxis scutata* | no BIN | Bernardino Rivadavia Natural Sciences Museum |
