# The Accuracy Illusion: Measuring What Accuracy Cannot in Communicative Behavior

**Harrison D. Fletcher**
Revision 5.2 for *Behavior Research Methods*, December 2026.

## R1 numbering guide

The renumbered R1 manuscript and reviewer response use the left column. The December 22 manuscript copies, v5.2 replication files and instructions below use the right column. Panel letters stay the same in the supplement.

| R1 | Archived v5.2 | Content |
|---|---|---|
| Table 1 | Table 0 | Design requirements |
| Table 2 | Table 1a | Correlations |
| Table 3 | Previously unnumbered | Agent beta confusion matrix |
| Table 4 | Table 1 | Agent profiles |
| Tables 5–9 | Tables 2a–2e | Power, in order |
| Tables 10–11 | Tables 3a–3b | Primary BCI results and threshold sensitivity |
| Table 12 | Table 4 | Comparison of approaches |
| Tables S1–S7 | Tables S0–S6 | Agent specifications through correlations, in order |
| Table S8 | Table S7 | Power and intervals |
| Table S9 | Table S8 | BCI results. S9e uses `S8e_pooled.csv` |
| Table S10 | Table S9 | Coupling analysis from `s9_grouped.py` and `S9.csv` |
| Figure S1 | Figure S8 | FBCSP-style matrices |
| Figures 1–5 | Figures 1–5 | Main figures |

Supplement S3 contains Tables S1–S10 and Figure S1. Code S1, Data S2, Protocol S4 and participant IDs retain their original labels. For the archived tag, see the [numbering guide on main](https://github.com/harrisondfletcher/accuracy-illusion#r1-numbering-guide).

## Archived v5.2 materials

[Supplementary Tables S0 to S9](release_v5_2/documents/Supplementary_Tables_S0_S9_v5.2.docx) | [Clean manuscript](release_v5_2/documents/The_Accuracy_Illusion_v5.2_CLEAN.docx) | [Marked manuscript](release_v5_2/documents/The_Accuracy_Illusion_v5.2_MARKED.docx)

The [December 22 manuscripts and supplementary tables](release_v5_2/documents/) are on the main branch. The manuscripts include the December 22 citation and data availability corrections. Public copies omit personal contact details. The [v5.2 tag](https://github.com/harrisondfletcher/accuracy-illusion/tree/v5.2) preserves the original replication package.

The [v5.2 replication package](release_v5_2/) includes the pooled BCI comparison in Table S8e and grouped cross-validation and paired bootstrap analyses in Table S9. Download the full repository and follow the [verification instructions](release_v5_2/README.md).

> Archived v4.1 DOI: https://doi.org/10.5281/zenodo.22681002

---

## Version history

| Version | Date | Status |
|---|---|---|
| Original submission (Supplementary Code S1) | March 2026 | Superseded. Its BCI results were **withdrawn** during revision; the original tree is preserved in this repository's git history (commit `73ce0bc`). |
| Revision 4 | September 2026 | Executed replacement BCI analysis (9 subjects, 2 decoders, frozen pre-evaluation design) plus rebuilt simulation/power program. Code in `code_revision4/`. |
| Revision 4.1 | September 2026 | Reporting/proof corrections on top of the frozen Revision-4 results. Package in `release_v4_1/`. |
| **Revision 5.2** | December 2026 | Reproduction scripts, sensitivity analyses and verification records in `release_v5_2/`. |

The withdrawn original figures (including the former "compression" figure) and the
original engine remain available only in git history for provenance; they are not
part of the current release and must not be cited as current results.

## Layout

```
release_v5_2/    Version 5.2 code, predictions, results and verification scripts.
                 The documents/ folder on main contains the updated manuscripts
                 and supplementary tables.
release_v4_1/    The Version 4.1 package: revised manuscript, supplement, response
                 letter (MD + DOCX), figures, reporting scripts, evidence
                 (recovered uncertainty summaries, BCI table exports,
                 TRIGGER_SCHEDULE_AUDIT.json, proof fixtures, diffs), source
                 inputs, release manifest, and the archived Revision-4
                 scientific packages (simulation package + executed BCI run) in
                 release_v4_1/scientific_archives/.
code_revision4/  The executed Revision-4 analysis code: simulation engine and
                 archived simulation results, BCI pipeline (direct local-MAT
                 adapter, explicit organizer artifact masks, six-fold
                 leave-one-source-run-out tuning), recomputing validator,
                 population scripts, tests, pinned requirements, and the audit
                 trail (protocol amendments, design freeze, claim-to-field map).
```

## Reproduce the Version 4.1 reporting revision

```bash
cd release_v4_1
pip install -r scripts/requirements-reporting.txt
python scripts/reproduce_revision.py     # replays core seeds, exports tables, rebuilds documents
python scripts/validate_revision.py      # 59-check validation of the shipped package
```

This does not refit either BCI decoder; the executed results are frozen.

## Reproduce the Revision-4 BCI analysis from raw data

See `code_revision4/` (pinned environment in `requirements-bci.txt`; moabb 1.7.1,
mne 1.12.1, scikit-learn 1.8.0, numpy 2.3.5, scipy 1.17.0, Python 3.12).
Raw EEG is not redistributed here; the 18 official MAT files are available from
[BNCI Horizon 2020](https://bnci-horizon-2020.eu/database/data-sets) under “Four class motor imagery (001-2014)” and are validated by
full parse + schema audit (`code_revision4/tools/acquire_bnci_mat.py`). The
evaluate phase verifies the archived pre-evaluation design fingerprint before
running.

## License

MIT (see LICENSE).
