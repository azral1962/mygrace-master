# LSEB v0.2 — Provenance, Rights, and Independence Boundaries

## Provenance & Rights
- **Origin:** 100% deterministically generated synthetic Indonesian autobiographical records (`generate.py`, default `--seed 2026 --n 120`).
- **Human data:** None. No real participant biographies, clinical records, or personally identifiable information are included.
- **Third-party copyright:** None. All sentence templates and domains were freshly authored for this repository (`rights: synthetic_generated_no_third_party_copyright_no_human_records`).
- **License status:** Inherits root repository status (no public open-source license assigned pending rights-holder decision; see `README.md` and `docs/github.md`).

## Split Independence (Addressing LSEB v0.1 Limitations)
LSEB v0.1 shared identical sentence templates and domains across `train`, `dev`, and `test`, preventing claims of generalization across phrasing families. LSEB v0.2 enforces three strict disjointness invariants verified by `test_lseb_v02.py`:
1. **Person-disjoint split:** 60 `train`, 30 `dev`, 30 `test` synthetic individuals (180 / 90 / 90 journeys).
2. **Domain-disjoint split:**
   - `train` (`family_A_train`): `pendidikan`, `lingkungan`, `seni_musik`
   - `dev` (`family_B_dev`): `kuliner_tradisional`, `kerajinan_kayu`, `olahraga_jalan`
   - `test` (`family_C_test_heldout`): `arsip_keluarga`, `bahasa_daerah`, `relawan_kesehatan`
3. **Template-disjoint split:** Zero assertion text overlap across `train`, `dev`, and `test`.

## Explicit Limits
- `lseb_v02` is a **synthetic template-disjoint benchmark preparation** for v0.10.0 Study A; it is not naturally authored human autobiography.
- Reference role annotations in `reference.jsonl` are generator labels, not independent human gold labels; they must never be passed to any narrative generator (`authorized.jsonl` is the sole permitted generator input).
- Confirmatory `test` partition (90 journeys, 30 persons) must remain held out during prompt/heuristic development and used only after preregistering Study A model digests, prompts, and the frozen annotation rubric (`research/paper01/study_a/annotation_rubric_v1.md`).
