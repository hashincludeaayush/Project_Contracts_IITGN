# Data

Nothing in this folder is supplied. The approved staging corpus is exported to
`data/staging/contracts/`; this is decoded text without substantive cleaning.
Stage 1 cleaning then produces `data/clean/contracts/`. It is limited to line
ending/form-feed normalization, safe HTML parsing, and HTML entity decoding.
Header/footer removal and other substantive cleaning are not applied.

Build the reviewed staging corpus from the original handover archive:

```powershell
py -3 src/create_review.py
py -3 src/filter.py
py -3 src/build_corpus.py
```

The current verified filtering distribution is: 13 other-domain files,
5 excluded files, 4 quarantined files, 1 exact-duplicate alias, and
37 ready-for-cleaning files across 60 ingested files. There are no unresolved
review decisions. Repeat builds replace staging output atomically and produce
the same 37 document hashes.
