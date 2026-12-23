# Agentic Document Intelligence

**Evidence first. Extract, verify, and route uncertain fields for review.**

A self-contained, independent prototype of a staged document workflow for HTML, born-digital PDF and text. Includes a legal document fidelity experiment comparing normalized source records, paragraph order, dates, citations and footnotes.

## What it demonstrates

```
Document -> Ingest (text + provenance) -> Classify -> Extract candidates
                                               -> Verify evidence -> Review queue
```

- Detect invoice, agreement and judgment document families using transparent heuristics.
- Preserve verbatim evidence and PDF page/bounding-box provenance.
- Refuse ambiguous or unsupported fields rather than silently choosing a value.
- Record a stage trace and source hash for reproducibility.
- Audit normalized judgment text, record order and footnote links.
- No paid APIs, credentials or employer material.

## Try it

Open the [live public evidence-review demo](https://vikash219.github.io/agentic-document-intelligence/) or [the sample dashboard](index.html) after downloading the repository.

```bash
python -m venv .venv
# Activate the virtual environment for your operating system
python -m pip install -r requirements.txt
python -m unittest -v
python document_intelligence.py source.html source.pdf invoice.html agreement.txt --output report.json
python fidelity.py
```

The CLI accepts local PDF, HTML and TXT inputs (20 MB and 100 PDF pages maximum). Output contains extracted spans, evidence, review reasons and stage traces.

## Public real-data benchmark

[CUAD clause evidence retrieval](BENCHMARK.md): official expert-annotated test split, 102 commercial contracts, 4,182 queries, 1,244 answerable queries and 2,643 validated gold spans. Compare two deterministic retrievers with transparent coverage metrics. **BM25 query any-span hit@10: 69.13%; full individual gold-span recall@10: 44.00%.** These are retrieval metrics, not PDF conversion accuracy.

**Real court PDF audit:** two public GovInfo court opinions (14 pages), 8/8 selected first-page anchors found; mean page token multiset F1 vs independent Poppler extraction 99.51%. This is cross-parser agreement, not gold full-text accuracy. See [page-level evidence](court_pdf_report.json).

## Reproducible fixture evaluation

| Fixture | Expected outcome |
|---|---|
| Fictional judgment HTML and PDF | Verified fields and source fidelity |
| Fictional invoice HTML | Verified number, date and total |
| Fictional agreement text | Review: competing notice periods |
| Deliberately corrupted judgment records | Review: changed date, dropped footnote and unresolved reference |

See `report.json` and `audit.json`. Expected judgment records are in `expected.json`. All fixtures are fictional. No benchmark claims beyond the supplied fixtures.

## Design decisions

This version uses deterministic stage orchestration, not a trained LLM or autonomous multi-agent system. Its evidence validation confirms literal support, not legal accuracy or factual entailment. The classifier and PDF reading order are intentionally narrow. Scanned pages are flagged for OCR; complex layouts, tables, larger gold-annotated real-world legal corpora, reviewer persistence and measured model evaluation remain follow-up work. A future model-assisted extraction stage should emit evidence references for independent verification, never rewrite the source silently.

## Repository files

- `document_intelligence.py`: reusable ingestion, classification, extraction, verification and CLI
- `fidelity.py`: controlled case-law conversion and independent expected-record audit
- `test_document_intelligence.py`: nine regression and error-path tests
- `source.html / source.pdf / invoice.html / agreement.txt`: synthetic fixtures
- `report.json / audit.json / cleaned.html`: reproducible output artifacts
- `index.html`: interactive static report viewer

Independent portfolio project; not a Thomson Reuters or client system. See LICENSE.

## Reproducible local LLM pilot

[Benchmark v2 — public data, model hash, runnable code, and actual results](benchmark_v2/README.md). 6 inference cases: LLM 0.00% exact match; 33.93% mean token F1. Experimental evidence only; existing benchmark results and application behavior are unchanged.

### Second local model

Qwen2.5-1.5B-Instruct: 6 matched public-data pilot cases, exact match 16.67%, mean token F1 40.18%. Source reconstruction verified; a larger-scale shadow evaluation is reported below. [Results and reproducibility instructions](benchmark_v2/README.md).

## Verified larger-scale Qwen shadow benchmark (2026-12-23)

The [GitHub Actions run](https://github.com/vikash219/agentic-document-intelligence/actions/runs/51347546462) completed successfully. The 2 logs contained compressed report blocks; their uncompressed bytes matched the SHA-256 values printed by CI. The combined evaluation contains 734 distinct row IDs (no overlap between shards). Metrics were pooled across rows, not averaged across shard-level macro F1 values. The Qwen2.5-1.5B-Instruct model SHA-256 is `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`. This is a separate experimental shadow evaluation, not a change to the application default or a production certification.

| Metric | Qwen 1.5B |
|---|---:|
| Exact match | 5.59% |
| Mean token F1 | 19.44% |
| Literal source rate | 30.65% |
| Gated exact match | 5.45% |
| Gated mean token F1 | 15.03% |
| Gold context hit rate | 100.00% |

CUAD selected 734 answerable contract extraction cases with gold context, not the complete 4,182-query retrieval benchmark. Model exact match was low even with gold context; a literal gate is not a correctness guarantee.

### Report integrity

| GitHub job | Uncompressed report SHA-256 |
|---|---|
| [158634408301](https://github.com/vikash219/agentic-document-intelligence/actions/runs/51347546462/job/158634408301) | `804fd7f044aaf92450a0865c74cbe868ca2b1f8829dbfed438dab24e48851941` |
| [158634408969](https://github.com/vikash219/agentic-document-intelligence/actions/runs/51347546462/job/158634408969) | `ce06c4bd1cb70a14658e741521213348ef68a4169fead9f358fdf5234c6a95fb` |
