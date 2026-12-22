# Real-data evaluation: CUAD v1 clause evidence retrieval

## Dataset and provenance

The [Contract Understanding Atticus Dataset (CUAD)](https://www.atticusprojectai.org/cuad/) is an expert-annotated commercial contract benchmark by Dan Hendrycks, Collin Burns, Anya Chen and Spencer Ball (NeurIPS 2021). The dataset is distributed under CC BY 4.0. Source: [official repository](https://github.com/The-Atticus-Project/cuad).

We evaluated the official `test.json` from `data.zip`: **102 contracts, 4,182 questions**, of which 1,244 have at least one annotated answer. 2,938 empty-answer questions were excluded from retrieval recall; **there is no abstention performance claim**. The answers contain 2,643 distinct, valid character spans after exact source offset validation. No train split was used, no model was fitted, and no test-driven threshold was tuned.

## Protocol

Within each known contract, rank fixed 120-token windows (60-token stride) by unique query-term overlap or BM25. A query-level hit means *at least one* annotated answer span has at least 50% character coverage in one retrieved window. Span-level recall counts individual labeled spans. Full coverage requires every character in a span to be contained in one window. Deterministic tie-breaking uses source order.

| Metric | Token overlap | BM25 |
|---|---:|---:|
| Query any-span hit@1 | 30.79% (383/1,244) | 32.48% (404/1,244) |
| Query any-span hit@5 | 55.87% (695/1,244) | 56.43% (702/1,244) |
| Query any-span hit@10 | 68.89% (857/1,244) | 69.13% (860/1,244) |
| Gold span half-coverage recall@10 | 52.74% (1,394/2,643) | 52.25% (1,381/2,643) |
| Gold span full-coverage recall@10 | 44.99% (1,189/2,643) | 44.00% (1,163/2,643) |

BM25 slightly improves query-level hits but misses more individual annotated spans at k=10. We do not describe it as universally superior. Low complete coverage motivates passage boundary and retrieval improvements.

## Reproduce

```bash
curl -fL https://raw.githubusercontent.com/The-Atticus-Project/cuad/main/data.zip -o cuad-data.zip
python benchmark_cuad.py cuad-data.zip --output cuad_report.json
```

SHA-256 of the exact `test.json`: `007b6a40b0c65247f881627375c3d2e9b6aeeb5dfa89957494feed0765a1a073`.

[cuad_report.json](cuad_report.json) retains per-query counts and aggregate metrics; [cuad_summary.json](cuad_summary.json) contains the aggregate view. The script validates annotation offsets and independently reconciles aggregate numerators with per-query counts.

## Scope

CUAD evaluates **clause evidence retrieval from prepared contract text**. It does not measure legal judgment HTML/PDF conversion, OCR fidelity, precision, field extraction on arbitrary contracts, LLM accuracy, or legal correctness. The separate synthetic fixture tests in this repository assess document ingestion and review gating. Future work should evaluate raw public judgments, a gold-annotated PDF/HTML corpus, scanned layouts, and a learned model. Do not use benchmark scores as production accuracy claims.

Dataset attribution: Hendrycks, D., Burns, C., Chen, A., Ball, S. (2021), *CUAD: An Expert-Annotated NLP Dataset for Legal Contract Review*. [Paper](https://arxiv.org/abs/2103.06268). The dataset license governs dataset records and derived reports separately from this repository's code license.

## Independent real court PDF extraction audit

Additional smoke test: two born-digital civil court opinions from the U.S. Government Publishing Office's [United States Courts Opinions collection](https://www.govinfo.gov/app/collection/USCOURTS/), 14 pages total. The pipeline's page text was compared with independently extracted Poppler `pdftotext` output using normalized token multiset F1 and sequence similarity. Eight manually selected first-page metadata/heading anchors were checked against the pipeline output.

| Coverage / agreement | Result |
|---|---:|
| Documents / pages processed | 2 / 14 |
| Selected page-1 anchors found | 8 / 8 |
| Mean per-page token multiset F1 vs Poppler | 99.51% |
| Mean per-page sequence similarity vs Poppler | 98.84% |

These are concordance and smoke-test measurements, not independently annotated full-text accuracy. Both extraction engines may share errors; this small purposive sample is not representative of all courts or scanned PDFs. No claim is made about complete citation or footnote preservation. Exact source URLs and file hashes, page-level scores and anchor checks are in [court_pdf_report.json](court_pdf_report.json).

Reproduce with PyMuPDF from requirements.txt and Poppler installed:

```bash
mkdir -p court-pdfs
curl -fL https://www.govinfo.gov/content/pkg/USCOURTS-njd-2_14-cv-06997/pdf/USCOURTS-njd-2_14-cv-06997-2.pdf -o court-pdfs/order-njd.pdf
curl -fL https://www.govinfo.gov/content/pkg/USCOURTS-dcd-1_02-cv-02271/pdf/USCOURTS-dcd-1_02-cv-02271-1.pdf -o court-pdfs/order-dcd.pdf
python benchmark_court_pdf.py court-pdfs
```
