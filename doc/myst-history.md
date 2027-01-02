# MyST historical records

## January 2027 cleanup

The [file inventory](archive/myst-files-20270102.csv) records the repository, revision, path, byte count and SHA-256 of every archived file. In the corresponding clone, use `git show COMMIT:PATH > /tmp/recovered-file` and compare `sha256sum /tmp/recovered-file` with the inventory.

- [Open Music Theory graphics](https://github.com/QuadriviumPress/musicTheory/tree/fe257dd8665cbeca7d8a6a8b09547659826ab45b/assets/graphics) include 60 unreferenced PNG and PDF files, including handouts and alternate formats. Retain the original attribution when reusing them.
- [Engineering Thermodynamics artwork](https://github.com/QuadriviumPress/thermodynamics/tree/d922fbdbc21904fa9a072f16a9cfbbebd0a12718/images) includes the cover, heat and work symbols, and chapter map from PDF pages 1, 3 and 5. The imported introduction starts on page 8.
- The [Beginning Statistics validation](https://github.com/QuadriviumPress/beginningStatistics/blob/20bd25265ec2a414ef42b53446c0641620401785/QA-REPORT.md) and [General, Organic, and Biological Chemistry validation](https://github.com/QuadriviumPress/generalOrganicBiologicalChemistry/blob/8d902388d77735339c0dd12250203ade79f40cbc/QA-REPORT.md) document the November 2026 import with MyST 1.12.0.

## December 2026 cleanup

The links below pin the edition preceding the December 2026 cleanup. In a full local clone, use `git show COMMIT:PATH` to recover a file. The local reference bundles also contain these commits.

## modernPhysics

- [reviews/visual-audit-2026-12-28.md](https://github.com/QuadriviumPress/modernPhysics/blob/d94e5400406afcd235fa26d8c74b99dd4f1b7988/reviews/visual-audit-2026-12-28.md)
- [reviews/visual-opportunities-ch01-06.md](https://github.com/QuadriviumPress/modernPhysics/blob/d94e5400406afcd235fa26d8c74b99dd4f1b7988/reviews/visual-opportunities-ch01-06.md)

## modernPhysicsLab

- [reviews/editorial-review.md](https://github.com/QuadriviumPress/modernPhysicsLab/blob/c34dbf69cfc2acc83766074641fec46534d379cc/reviews/editorial-review.md)

## quantumComputingForTheQuantumCurious

- [reviews/editorial-review.md](https://github.com/QuadriviumPress/quantumComputingForTheQuantumCurious/blob/13ed6aecbf2e0ffed7214abc4a8b4e8867ca44ca/reviews/editorial-review.md)

## opticsTextbook

- [reviews/editorial-review.md](https://github.com/QuadriviumPress/opticsTextbook/blob/1d2cbee4b5615f56195b16e55364fb012e1f37bf/reviews/editorial-review.md)
- [doc/LATEX_TO_TYPST_MIGRATION.md](https://github.com/QuadriviumPress/opticsTextbook/blob/1d2cbee4b5615f56195b16e55364fb012e1f37bf/doc/LATEX_TO_TYPST_MIGRATION.md)
- [doc/MyST_Comprehensive_Reference.md](https://github.com/QuadriviumPress/opticsTextbook/blob/1d2cbee4b5615f56195b16e55364fb012e1f37bf/doc/MyST_Comprehensive_Reference.md)
- [doc/scripts/README.md](https://github.com/QuadriviumPress/opticsTextbook/blob/1d2cbee4b5615f56195b16e55364fb012e1f37bf/doc/scripts/README.md)

## dynamicsTextbook

- [source/CONVERSION_PLAN.md](https://github.com/QuadriviumPress/dynamicsTextbook/blob/c9579ca2d42ebfc1af1543072a779be7d0e13c2b/source/CONVERSION_PLAN.md)
- [tex/phys206_f23_textbook.pdf](https://github.com/QuadriviumPress/dynamicsTextbook/blob/c9579ca2d42ebfc1af1543072a779be7d0e13c2b/tex/phys206_f23_textbook.pdf)
- [tex/phys206_f24_textbook.pdf](https://github.com/QuadriviumPress/dynamicsTextbook/blob/c9579ca2d42ebfc1af1543072a779be7d0e13c2b/tex/phys206_f24_textbook.pdf)

## Follow-up

- Keep the Quantum Computing image provenance review open before retiring any source images. Its PDF is a local build product.
- The laboratory review suggests a printable handout. Preserve the separation of instructor material and student activities.
- Recheck any remaining Modern Physics visual proposals against the current chapter before treating them as completed.
