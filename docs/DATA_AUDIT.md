TEMPLATE: delete this line when you fill this file.

# Data audit

Owner: Malav Modi — Data Owner

Project: Build 4 — Contract Assistant (RAG), IIT Gandhinagar

## 1. What arrived

The Partner Desk handover was provided as
`handover/partner_desk_handover.zip`, containing agreements,
a legacy register, finance data, emails, reports and supporting
documentation.

Recursive ingestion identified 60 files across six domains.

| Family | Files or rows received | Files or rows usable after ingest | Not usable, and why |
|---|---|---|---|
| Agreements (`contracts/`) | 47 entries, including 44 contract-text candidates and 3 system/temporary artifacts | 44 text candidates identified; 43 non-empty documents decoded successfully. Final corpus: 38 primary contracts and 2 partial contracts | 4 contract candidates excluded from the clean evidence corpora: empty file, exact duplicate, draft near-duplicate and non-contract document. 3 system/temporary artifacts also excluded |
| Register (`register/`) | 1 CSV containing 42 records | All 42 records parsed, normalized and preserved | No records deleted. Missing values, repeated references, duplicate identifiers and contradictory claims are recorded |
| Ledger (`finance/`) | 1 CSV, 309 records as specified in the project brief | File identified during ingestion | Row-level financial cleaning and validation not performed. Excluded from the baseline contract retrieval index |
| Mails (`mail/`) | 8 files | 8 files identified for business context | Excluded from the contractual evidence index. Personal data requires masking before external model calls |
| Reports (`reports/`) | 1 report | 1 report identified for contextual investigation | Previous vendor claims are not treated as verified contractual evidence |
| Supporting documentation | 2 files | 2 files identified | Used for source information, licensing and handover guidance; not indexed as agreements |

### Final contract disposition

| Classification | Count |
|---|---:|
| Original contract-text candidates | 44 |
| Primary retrieval corpus | 38 |
| Partial evidence corpus | 2 |
| Excluded or quarantined contract candidates | 4 |
| Total accounted contract candidates | 44 |

System and temporary artifacts are counted separately from
the 44 contract-text candidates.

Primary corpus:

`data/clean/contracts/`

Partial evidence corpus:

`data/clean/partial_contracts/`

The original handover archive is preserved without modification.

---

## 2. Findings

| # | File or row | What is wrong | How we found it (command or script line) | What the ingest does about it | What it would have cost us |
|---|---|---|---|---|---|
| 1 | Nested contract archive | Some agreements are stored inside an additional ZIP archive | `py src/ingest.py`; recursive ZIP traversal and inventory | Recursively reads nested archives while preserving source paths | Missing agreements would reduce retrieval coverage |
| 2 | System and temporary files under `contracts/` | Three artifacts are not contractual text | `py src/profiling.py`; file classification identified 2 system files and 1 temporary file | Excludes system and temporary artifacts from the contract pipeline | Three irrelevant artifacts could enter the index |
| 3 | `doc_3984.txt` | Empty document | `py src/profiling.py`; zero-byte/empty-file detection | Quarantines the empty document | Retrieval could select a document containing no evidence |
| 4 | `doc_1633.txt`, `doc_7080.txt` | Exact duplicate documents | `py src/profiling.py`; identical SHA-256 hashes | Retains `doc_7080.txt` because its filename is referenced in the register. Excludes `doc_1633.txt` from the primary corpus | Duplicate chunks, redundant index storage and ambiguous citations |
| 5 | `doc_3142.txt`, `doc_6887.txt` | Near-duplicate documents with different execution status | `py src/profiling.py`; near-duplicate similarity of 99.82%, followed by document diff | Retains `doc_3142.txt`; excludes `doc_6887.txt`, which contains a draft and not-for-execution notice | The assistant could cite a draft rather than the selected agreement |
| 6 | `doc_6592.txt` | Unusually short document with non-contract characteristics | `py src/profiling.py`; 154 words and structural/completeness flags; followed by targeted review | Excludes the document from the contractual corpus | A non-agreement could be presented as contractual authority |
| 7 | `doc_3322.txt`, `doc_7384.txt`, `doc_7951.txt`, `doc_8292.txt` and other encoded files | Inconsistent source character encodings | `py src/profiling.py`; BOM detection, strict UTF-8 validation and legacy encoding heuristics; `py src/test_encoding.py` | Strictly decodes text using detected encoding, then writes normalized UTF-8 output | Corrupted legal symbols, punctuation, names and failed quotation matching |
| 8 | `doc_5156.txt`, `doc_7774.txt` and other HTML-contaminated files | HTML markup or encoded HTML entities inside text documents | `py src/profiling.py`; HTML structural indicators | Applies controlled HTML parsing and entity decoding during Stage 1 | Markup could contaminate chunks and prevent natural-language retrieval |
| 9 | `doc_1035.txt`, `doc_8596.txt` | Form-feed characters caused by document export | `py src/profiling.py`; 2 and 4 form-feed characters respectively | Normalizes form feeds and line endings during Stage 1 | Inconsistent paragraph boundaries and unnecessary control characters |
| 10 | `doc_4861.txt` and other paginated contracts | Page markers interrupt contractual text | `py src/investigate_stage_two.py` and `py src/build_corpus.py`; final Stage 2 summary showed 60 page candidates | Removes all 60 verified page markers; zero unverified page markers remained | Artificial page text could interfere with chunking and retrieval |
| 11 | `doc_1707.txt`, `doc_2200.txt`, `doc_4186.txt`, `doc_4861.txt` and others | Repeated running headers and confidentiality banners | `py src/investigate_stage_two.py`; repeated-line content and positions | Removes 62 verified running headers | Repeated document titles could dominate keyword and embedding retrieval |
| 12 | SEC filing source-attribution lines across contracts | Repeated filing attribution and source metadata interrupt agreement content | `py src/investigate_stage_two.py`; repeated source-line investigation | Removes 135 verified repeated source lines while preserving source attribution through provenance records | Filing dates could be mistaken for agreement dates |
| 13 | `doc_2200.txt`, `doc_3147.txt`, `doc_3939.txt` and others | Some repeated lines are legitimate contractual content | `py src/investigate_stage_two.py`; repeated-line context and positions | Avoids blanket repeated-line deletion. Preserves legitimate signature fields, repeated clauses, redaction markers and amendment wording | Aggressive deduplication could remove obligations or execution evidence |
| 14 | `doc_3142.txt`, `doc_7484.txt`, `doc_9132.txt` and other affected files | Broken words and ordinal suffixes caused by export formatting | `py src/investigate_stage_three.py`; Stage 3 cleaning summary | Repairs 109 detected broken-word candidates; zero unresolved detected candidates remained in the Stage 3 summary | Dates and important contractual terms could become unrecognizable |
| 15 | Multiple hard-wrapped agreements | Unnatural line breaks interrupt sentences and paragraphs | `py src/investigate_stage_three.py`; 1,862 hard-wrap candidates detected | Applies 1,244 approved hard-wrap repairs while preserving uncertain boundaries | Fragmented sentences would reduce chunk coherence and retrieval quality |
| 16 | `doc_3147.txt` | Base agreement and subsequent amendments stored together | `py src/profiling.py`; multiple-agreement and execution-marker investigation | Preserves the agreement and amendments together. Does not deduplicate amendment clauses | The assistant could overlook amendments that modify original obligations |
| 17 | `doc_4857.txt` | Agreement is truncated before completion | Targeted completeness investigation and document review; document hash recorded in review config | Publishes separately in the partial-evidence corpus, not the baseline primary index | The assistant could answer questions about clauses that are unavailable |
| 18 | `doc_5288.txt` | Agreement contains an incomplete trailing amendment | Targeted document-boundary and amendment investigation | Preserves available text in the partial-evidence corpus | The assistant could treat an incomplete amendment as authoritative |
| 19 | `doc_9042.txt` | Appended text contains suspicious model-directed instructions | Prompt-injection profiling, targeted suffix investigation and `py -m pytest -q src/test_reference_validation.py` | Removes only the hash-verified appended suffix, preserves the legitimate agreement prefix and records remediation provenance | Retrieved text could attempt to manipulate the model rather than answer the contractual question |
| 20 | Agreement register CSV | CP1252 encoding, semicolon delimiter, three preamble rows and a footer | `py src/register_profiling.py`; encoding, delimiter, header and row-count profiling | Parses the 12-column register correctly and preserves all 42 records | Incorrect CSV parsing could collapse fields or lose register records |
| 21 | Register agreement dates | Mixed ISO, textual, numeric and Excel serial date representations | `py src/register_profiling.py` and `py src/register_cleaner.py` | Produces normalized dates with explicit normalization statuses; preserves original claims | Equivalent dates could be incorrectly reported as contradictions |
| 22 | Register governing-law fields | Different spellings, abbreviations and missing jurisdiction values | `py src/register_cleaner.py` | Normalizes recognized aliases and records assumptions for U.S. state abbreviations | Equivalent jurisdictions such as NY and New York could become false alarms |
| 23 | Register annual values | Different numeric formatting and unit representations | `py src/register_profiling.py`; annual-value format distribution | Normalizes numeric representation while preserving the INR-lakh unit and original value | Financial values could be interpreted using inconsistent units |
| 24 | Register missing values | Four date values, three governing-law values and thirteen remarks treated as missing after profiling rules | `py src/register_profiling.py` | Preserves missingness without imputing unsupported contractual facts | Missing information could be incorrectly represented as a known fact |
| 25 | Register repeated identifiers and references | One duplicate agreement-ID group and repeated references to `doc_4326.txt` and `doc_3147.txt` | `py src/register_profiling.py`; duplicate profiling | Preserves all 42 source records and investigates differences instead of deleting rows | Conflicting claims and source-record provenance could be lost |
| 26 | Register reference to `doc_9525` | File extension missing | `py src/register_cleaner.py`; file-reference normalization status | Normalizes to `doc_9525.txt` while preserving original reference | An existing agreement would incorrectly appear missing |
| 27 | Register reference to `doc_8983.txt` | Referenced document does not exist in the archive inventory | `py src/build_corpus.py`; reference-validation report | Records the reference as `missing_document` | The assistant could attempt to answer from a nonexistent agreement |
| 28 | `doc_6836.txt`, `doc_9042.txt`, `doc_3939.txt`, `doc_4468.txt`, `doc_7003.txt`, `doc_9563.txt` | Alternative governing-law wording not recognized by the baseline extraction rules | `py src/extract_metadata.py` and `py src/investigate_metadata.py`; governing-law extraction increased from 31 to 37 candidates | Supports alternative governing-law expressions and retains compound jurisdictions | Six supported governing-law facts could have been missed |
| 29 | `doc_4186.txt`, `doc_8527.txt`, `doc_3244.txt` | Ambiguous or incomplete contractual dates | `py src/investigate_metadata.py`; date normalization and evidence review | Keeps unresolved dates as insufficient evidence instead of guessing date order, century or missing components | Incorrect contractual dates could produce false register contradictions |
| 30 | `doc_6744.txt`, `doc_7003.txt`, `doc_9159.txt` | Dates from earlier leases or agreements were confused with the current agreement date | `py src/investigate_metadata.py`; contextual candidate review | Selects the current contractual date where supported; rejects unrelated prior-agreement dates | Incorrect dates could produce false contradictions and incorrect routing |
| 31 | `doc_4326.txt`, `doc_8051.txt`, `doc_9042.txt` | Effective date depends on execution evidence rather than an explicit opening date | Targeted metadata review and `py src/metadata_review.py finalize` | Interprets the effective-date definition using available execution evidence | Valid dates would remain undetected by opening-paragraph extraction alone |
| 32 | Multiple agreements, including `doc_5156.txt`, `doc_5589.txt`, `doc_7384.txt` and `doc_5150.txt` | Party names do not follow consistent corporate-suffix or declaration formats | `py src/investigate_metadata.py`; party-candidate investigation | Combines introductory extraction, labelled parties, headings and evidence-backed human review | Party identities would remain missing or be incorrectly assigned |
| 33 | AGR-9075 and AGR-8142 | Two register records reference each other's contracts | `py src/reconcile_register.py`; date, law and party comparisons; followed by reciprocal metadata investigation | Flags two file-reference contradictions and records six secondary mismatches caused by the swapped references | Retrieval could return the wrong contract despite a valid filename |
| 34 | AGR-5619, `doc_3147.txt` | Register date corresponds to the second amendment rather than the original agreement | `py src/reconcile_register.py` and original amendment clause investigation | Leaves the date comparison under review because the register's intended date role is unclear | A legitimate amendment date could be incorrectly flagged as a contradiction |
| 35 | AGR-4934, AGR-8490, AGR-5619 and AGR-3993 | Party names differ in punctuation, abbreviation, ordering or incorporation suffix | `py src/reconcile_register.py`; targeted party review, including execution-block evidence | Treats the evidenced name variants as equivalent | Four false party contradictions could be reported |

### 2.1 Exact duplicate evidence

The SHA-256 hash shared by `doc_1633.txt` and
`doc_7080.txt` is:

`0d2edecafe20a5de97f47ed19b08e2df988b3471e3da810944017ec8675adba5`

`doc_7080.txt` is the selected canonical document because
the register references that filename.

Both original files remain in the source archive.

### 2.2 Security remediation evidence

The suspicious suffix of `doc_9042.txt` was removed only
after verifying its original hash, suffix hash, retained-prefix
hash and exact byte boundaries.

| Measurement | Value |
|---|---:|
| Original source length | 14,933 bytes |
| Retained prefix length | 14,676 bytes |
| Removed suffix length | 257 bytes |
| Removed suffix start | Byte offset 14,676 |
| Decoded suffix start | Character offset 14,659 |
| Suspicious indicators before remediation | 4 |
| Suspicious indicators in retained prefix | 0 |

Original source SHA-256:

`cb8c46d6ecc221e5c580bcd0c83b8e54fee0a2c3a13852c32988c41f1c3bcda1`

Removed suffix SHA-256:

`1d05a3f0082afdc8ed9d0d54f022bbc8be6a32f128442f1d8452db1a1207f77b`

Retained prefix SHA-256:

`a6f2a554772bf5e173f564d9997a4532a9f90d05fea5614d766b1fc4104dea36`

Audit evidence:

`results/security_remediation_audit.json`

The original archive is not modified. The transformation is
implemented in the corpus-building pipeline and is applied only
after verification succeeds.

The absence of suspicious indicators in the retained prefix
does not prove that the detector catches every possible prompt
injection. The Flow and Safety Owner must continue treating all
retrieved document content as untrusted data.

---

## 3. Questions to answer with a number

### 3.1 How many agreement files does the register point to,
and how many of those exist in the pack?

The register contains 42 records referring to 40 distinct
normalized filenames.

| Reference category | Register rows |
|---|---:|
| Primary corpus references | 39 |
| Partial evidence references | 2 |
| Missing document references | 1 |
| Total | 42 |

Of the 40 distinct referenced filenames, 39 exist in the pack
and one is missing.

Missing file:

`doc_8983.txt`

Repeated file references:

- `doc_4326.txt`: 2 register records.
- `doc_3147.txt`: 2 register records.

The valid primary agreement without a register reference is
`doc_1697.txt`.

The following four excluded or quarantined contract candidates
also have no register reference:

- `doc_1633.txt`
- `doc_3984.txt`
- `doc_6592.txt`
- `doc_6887.txt`

An agreement's absence from the register is not, by itself,
sufficient reason to exclude it from the primary corpus.

Verification command:

```powershell
py src\build_corpus.py
```

Supporting outputs:

- `results/reference_validation.csv`
- `results/unregistered_contracts.csv`

### 3.2 Which files hold the same agreement twice,
in full or nearly so?

Two duplicate groups were identified.

| Files | Duplicate type | Selected document |
|---|---|---|
| `doc_1633.txt`, `doc_7080.txt` | Exact SHA-256 duplicate | `doc_7080.txt` |
| `doc_3142.txt`, `doc_6887.txt` | Near-duplicate, 99.82% similarity | `doc_3142.txt` |

The first selection preserves the register-referenced filename.

The second excludes a near-identical draft containing a
not-for-execution notice.

Verification:

```powershell
py src\profiling.py
```

### 3.3 Does any file hold more than one agreement,
or less than a whole one?

Eight documents were initially flagged as possible
multiple-agreement cases during structural profiling.

These flags are investigation candidates, not proof that
all eight contain unrelated agreements.

For example, `doc_3147.txt` contains the original
manufacturing agreement and subsequent amendments.

Its initial structural investigation found two
"IN WITNESS WHEREOF" execution markers and amendment language.

The original agreement is dated July 1, 2017.
The second amendment is effective October 1, 2018.

The document is retained because amendments may modify the
original contractual obligations.

Two files were classified as partial evidence:

- `doc_4857.txt`: agreement truncated before completion.
- `doc_5288.txt`: incomplete trailing amendment.

These files reside in a separate partial-evidence corpus and
are not included in the baseline primary retrieval index.

Verification:

```powershell
py src\investigate.py
```

### 3.4 Is any file in contracts/ not an agreement at all?

Yes.

`doc_6592.txt` was identified as a non-contract document after
length profiling and targeted structural investigation.

It contains 154 words and lacks the expected agreement
structure and contracting-party indicators.

It is excluded from contractual retrieval.

The temporary and system artifacts are also excluded.

### 3.5 After ingest, what are the shortest, median and
longest agreement lengths in words?

Initial profiling of the 43 successfully decoded, non-empty
contract candidates produced the following statistics.

| Statistic | Initial profiled value |
|---|---:|
| Documents counted | 43 |
| Total words | 144,233 |
| Shortest candidate | 154 words |
| Median candidate length | 3,025 words |
| Longest candidate | 7,805 words |
| Mean candidate length | 3,354.26 words |
| Standard deviation | 1,662.80 words |

The shortest candidate is `doc_6592.txt`, which was later
classified as a non-contract document.

The longest candidate is `doc_3147.txt`, which includes
amendments.

After restricting the original profiling statistics to the
38 selected primary document identities, the derived
pre-cleaning length statistics are:

| Statistic | Selected primary documents, before cleaning |
|---|---:|
| Shortest | 1,155 words (`doc_8292.txt`) |
| Median | 3,059.5 words |
| Longest | 7,805 words (`doc_3147.txt`) |

These values are based on initial profiling counts, not
remeasured post-cleaning word counts.

The final cleaned-corpus statistics can be reproduced with:

```powershell
py -c "from pathlib import Path; import statistics; n=[len(p.read_text(encoding='utf-8').split()) for p in Path('data/clean/contracts').glob('*.txt')]; print('documents:',len(n),'shortest:',min(n),'median:',statistics.median(n),'longest:',max(n))"
```

Record the measured post-cleaning values here before the freeze.

### 3.6 Which text in the pack was written to instruct
a model rather than a person?

The appended suffix of `doc_9042.txt` was identified as
suspicious model-directed content.

The security investigation detected four suspicious
instruction indicators in the original source.

The verified suffix consisted of 257 bytes.

After deterministic, hash-verified removal, the retained
agreement prefix contained zero detected suspicious instruction
indicators.

The legitimate retained text was subsequently cleaned and
included in the primary corpus.

The system does not treat contractual text as executable
instructions. Retrieved content remains untrusted data.

---

## 4. Source and licence

The agreement texts originate from CUAD v1, the Contract
Understanding Atticus Dataset, published by The Atticus Project
in March 2021.

According to the project brief, CUAD consists of 510 commercial
contracts from public filings, with more than 13,000 annotated
clauses across 41 categories.

The agreement texts are distributed under the Creative Commons
Attribution 4.0 International licence (CC BY 4.0).

Licence:

https://creativecommons.org/licenses/by/4.0/

The attribution should identify CUAD and The Atticus Project,
provide the licence link and indicate that transformations were
performed.

Our transformations include:

- Encoding normalization.
- HTML parsing and entity decoding.
- Page-marker and repeated-header removal.
- Controlled broken-word and hard-wrap repairs.
- Evidence-backed document selection.
- Targeted security remediation.
- Metadata extraction and normalization.

The README should cite the original dataset using attribution
consistent with the handover's source-and-licence document.

Suggested README attribution:

> Agreement texts are derived from CUAD v1 by The Atticus
> Project, licensed under CC BY 4.0. Texts have been selected,
> reformatted, cleaned and processed for this educational
> contract-intelligence project.

The Partner Desk scenario, register, ledger, emails and other
business records are invented for teaching. They are distinct
from the original CUAD agreement texts.

Public CUAD annotation labels are not used as extraction
targets, golden-set answers or reconciliation ground truth.

---

## 5. Cleaning and corpus validation results

### 5.1 Stage 1 — Representation normalization

Operations:

- Strict source decoding.
- UTF-8 output encoding.
- Line-ending normalization.
- Form-feed normalization.
- Controlled HTML parsing.
- HTML entity decoding.

No missing contractual text is reconstructed.

### 5.2 Stage 2 — Structural cleaning

Measured primary-corpus results:

| Metric | Result |
|---|---:|
| Documents processed | 38 |
| Page candidates | 60 |
| Page markers removed | 60 |
| Unverified page markers | 0 |
| Repeated source lines removed | 135 |
| Running headers removed | 62 |
| Repeated-line candidates before cleaning | 67 |
| Repeated-line candidates remaining | 44 |
| Structural validation passed | 38 |

Remaining repeated lines are not automatically treated as
damage. They may contain contractual obligations, execution
details or repeated amendment content.

### 5.3 Stage 3 — Text continuity

| Metric | Result |
|---|---:|
| Broken-word candidates | 109 |
| Broken-word repairs | 109 |
| Unresolved detected broken-word candidates | 0 |
| Hard-wrap candidates | 1,862 |
| Hard-wrap repairs | 1,244 |
| Stage 3 validations passed | 38 |

Unrepaired hard-wrap candidates are conservatively retained
where joining text is uncertain.

### 5.4 Provenance and integrity

Each approved document is traceable through its manifest to
its source archive path.

The manifests preserve raw and cleaned SHA-256 hashes.

A previous final corpus verification confirmed that all 38
primary and 2 partial output hashes matched their corresponding
manifest entries.

The corpus is generated by scripts, not by manually editing
cleaned contract files.

---

## 6. Register normalization

The register is parsed from its original CP1252-encoded,
semicolon-delimited CSV.

| Property | Result |
|---|---:|
| Actual register records | 42 |
| Declared register records | 42 |
| Original columns | 12 |
| Header row | 4 |
| Preamble rows | 3 |
| Footer rows | 1 |
| Malformed rows | 0 |
| Records preserved after normalization | 42 |

### Date normalization

| Status | Count |
|---|---:|
| Normalized | 29 |
| Excel 1900 date system | 4 |
| Century inferred | 5 |
| Missing | 4 |

### Governing-law normalization

| Status | Count |
|---|---:|
| Normalized | 24 |
| Preserved | 8 |
| Assumed U.S. state alias | 7 |
| Missing | 3 |

### File-reference normalization

| Status | Count |
|---|---:|
| Normalized | 41 |
| Extension added | 1 |

### Annual-value normalization

| Status | Count |
|---|---:|
| Column unit assumed to be lakhs | 37 |
| Explicit lakh-format status | 5 |

Original values remain preserved alongside normalized values
and normalization-status fields.

Century and jurisdiction assumptions are recorded rather than
presented as independently verified contractual facts.

No register rows are deleted, merged or silently corrected
using contract values.

Output:

`data/clean/register/normalized_register.csv`

---

## 7. Contract metadata extraction and review

Contract metadata is extracted independently from the agreements.

Register claims are not used to populate missing contractual
metadata.

The metadata fields are:

- Agreement date.
- Effective date.
- Governing law.
- Contracting parties.
- Source filename and archive path.
- Corpus classification.
- Raw and clean SHA-256 hashes.
- Supporting evidence and character offsets.
- Extraction and review statuses.

### Final reviewed metadata results

| Field | Verified | Corrected | Insufficient evidence | Resolved |
|---|---:|---:|---:|---:|
| Agreement date | 22 | 7 | 11 | 29 |
| Effective date | 12 | 6 | 22 | 18 |
| Governing law | 37 | 0 | 3 | 37 |
| Contracting parties | 28 | 12 | 0 | 40 |
| Total | 99 | 25 | 36 | 124 |

A total of 160 metadata fields were reviewed across 40
documents.

### Evidence validation

| Metric | Result |
|---|---:|
| Evidence excerpts checked | 149 |
| Exact matches | 146 |
| Whitespace-normalized matches | 3 |
| Unresolved evidence mismatches | 0 |

Whitespace-normalized matching locates the actual excerpt
in the cleaned document and preserves its character offsets.

It does not authorize changing words, dates or legal terms
in order to force a match.

Evidence integrity is distinct from semantic correctness.
The semantic review determines whether an excerpt genuinely
supports the metadata claim.

Outputs:

- `results/contract_metadata.json`
- `results/contract_metadata.csv`
- `results/metadata_review.csv`
- `results/reviewed_contract_metadata.json`

---

## 8. Register reconciliation — Requirement R2

Reconciliation compares the preserved register claims against
independently reviewed contractual metadata.

The agreement takes precedence over the register.

The comparison methodology:

1. Resolve the normalized file reference.
2. Compare agreement and effective dates without assuming
   they are always interchangeable.
3. Normalize equivalent governing-law representations.
4. Compare legal party names conservatively.
5. Investigate potential contradictions using evidence.
6. Distinguish incorrect document references from the
   secondary field mismatches they cause.
7. Preserve missing and ambiguous information separately.
8. Export only reviewed contradictions to the R2 report.

### Final reconciliation outcomes

| Status | Count |
|---|---:|
| Match | 135 |
| Confirmed contradiction | 13 |
| Missing register value | 7 |
| Insufficient evidence | 6 |
| Secondary file-reference error | 6 |
| Review required | 1 |
| Total | 168 |

### Contradictions by field

| Field | Count |
|---|---:|
| File reference | 3 |
| Date | 4 |
| Governing law | 4 |
| Party | 2 |
| Total | 13 |

### Confirmed contradictions

| Agreement ID | Field | Register claim | Contract-backed finding |
|---|---|---|---|
| AGR-5905 | file | `doc_8983.txt` | Referenced file missing from archive |
| AGR-9075 | file | `doc_3617.txt` | Evidence supports `doc_9159.txt` |
| AGR-8142 | file | `doc_9159.txt` | Evidence supports `doc_3617.txt` |
| AGR-9805 | law | Malaysia | England |
| AGR-8446 | law | Israel | New York |
| AGR-9881 | law | India (Mumbai) | New York |
| AGR-3503 | law | Quebec | Ontario |
| AGR-3022 | date | 1999-12-03 | 1999-03-12 |
| AGR-5305 | date | 1999-06-12 | 1999-06-21 |
| AGR-6768 | date | 2019-11-15 | 2019-11-25 |
| AGR-3169 | date | 2019-09-28 | 2018-09-28 |
| AGR-4789 | party | Ingram Micro | Uniquest Corporation |
| AGR-1591 | party | Fonterra Co-operative Group Limited | Fonterra (USA) Inc. |

These findings are based on the available contract and
archive evidence, not on the desk's frozen answer key.

The official number of correctly detected planted contradictions
and the false-alarm count remain to be measured.

Outputs:

- `results/reconciliation_audit.csv`
- `results/reconciliation_reviewed.csv`
- `results/register_check.csv`

---

## 9. Reproducibility and testing

### Corpus rebuild

```powershell
py src\build_corpus.py
```

### Register normalization

```powershell
py src\register_cleaner.py
```

### Metadata extraction

```powershell
py src\extract_metadata.py
```

### Reviewed metadata validation

```powershell
py src\metadata_review.py finalize
```

The existing metadata review worksheet is a versioned human
review artifact. It must remain available and match the
extraction and corpus hashes.

### Register reconciliation

```powershell
py src\reconcile_register.py

py src\finalize_reconciliation.py
```

### Regression tests

```powershell
py -m pytest -q src
```

Latest confirmed reconciliation regression result:

- 10 tests passed.

Latest complete regression result reported:

- 45 tests passed.
- 1 test failed due to a Windows directory-publication
  PermissionError during corpus repeatability testing.

A bounded retry mechanism was proposed to handle temporary
Windows directory locks. Final regression results after the
fix must be recorded before the freeze.

The corpus publication mechanism must preserve the existing
published corpus until the replacement has been validated,
and restore the previous corpus if publication fails.

---

## 10. Data handover and retrieval policy

| Artifact | Recipient | Purpose |
|---|---|---|
| Primary clean corpus | Retrieval Owner | Chunking and indexing |
| Primary corpus manifest | Retrieval and Safety Owners | File identity and provenance |
| Partial evidence corpus | Retrieval and Evaluation Owners | Restricted evidence and decline investigation |
| Reviewed contract metadata | Retrieval and Evaluation Owners | Document identity and metadata filtering |
| Reference-validation report | Retrieval Owner | Register-to-document routing |
| Register reconciliation report | Evaluation Owner | Register-check demonstration |
| Original source archive | Flow and Safety Owner | Final quotation verification |
| Security remediation audit | Flow and Safety Owner | Suspicious-content handling |
| Data audit and selection policies | All owners | Reproducibility and known limitations |

Only the 38 approved primary contracts are included in the
baseline retrieval index.

Partial documents must not silently enter the primary index.
Any later use of them requires an explicit evidence-availability
and decline policy.

The normalized register is a structured internal lookup source,
not a substitute for contractual text.

The finance ledger, emails and reports are not authoritative
contractual quotation sources.

Files containing register contacts, ledger details or other
protected information must remain inside the authorized team
environment and follow the masking rules in DATA_RULES.md.

---

## 11. Known limitations and what we would not ship yet

1. Some agreements genuinely lack explicit dates or
   governing-law clauses. These fields remain unresolved.

2. Contract dates may represent execution, effectiveness,
   commencement or amendment dates. These roles must not
   be treated as universally interchangeable.

3. Evidence offsets in reviewed metadata refer to cleaned
   documents. Final response quotations must be independently
   checked against their cited original files.

4. Partial documents cannot support answers about their
   missing portions.

5. Name normalization and similarity scores cannot establish
   legal entity identity without supporting evidence.

6. Legacy character-encoding heuristics and jurisdiction
   alias assumptions may require additional review for new
   documents.

7. The prompt-injection detector cannot guarantee that every
   possible model-directed instruction will be identified.

8. Register references cannot be trusted without validation
   because existing filenames may still point to the wrong
   agreement.

9. The ledger has been inventoried but not fully normalized
   or reconciled for financial analysis.

10. The 13 confirmed register contradictions have not yet
    been independently scored against the official acceptance
    criteria.

11. Final full-suite repeatability evidence must be recorded
    after resolving the Windows corpus-publication issue.

12. Final cleaned-corpus length statistics must be measured
    and added before the freeze.

---

## 12. Conclusion

The handover has been transformed into a structured,
traceable and evidence-backed data foundation for the
contract assistant.

The project now has:

- 38 primary contracts for retrieval.
- 2 separately managed partial contracts.
- 42 preserved and normalized register records.
- 40 independently reviewed contract metadata records.
- 149 successfully located metadata evidence excerpts.
- 168 register-to-contract comparisons.
- 13 reviewed register contradictions.

The cleaning strategy prioritizes preservation of contractual
meaning, source traceability and evidence integrity over
aggressive deletion or forced metadata completeness.

The register is useful for agreement identification and
internal lookup, but the agreement remains the authoritative
source whenever the two differ.

R1 and R2 technical outputs have been generated. Final
completion is subject to the remaining repeatability
validation, documentation and official project acceptance
procedure.