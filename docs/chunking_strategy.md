# Chunking the reviewed travel pages

The Phase 2 JSON has 30 source pages about 25 venues. Thirteen are in Vancouver
and seventeen in Miami. Each object includes a destination, a source link, a
description and a formatted text field containing two headings and known facts.
The build verifies the manifest match, date format, required fields, description
and destination heading before creating LangChain Documents. It does not contact
the travel sites. An invalid page stops the build before database changes.

## Boundaries and token accounting

A token is a small unit of text recognized by the model. The custom LangChain
TextSplitter uses the installed MiniLM tokenizer with truncation disabled,
including special tokens and the same newline handling as the embedding adapter.
The loaded model accepts 256 tokens. The target is 200 including headings.

- Keep short pages exactly as written. Never join pages, even for the same attraction.
- For longer Phase 2 records repeat the venue and section heading. Pack complete
  lines, keeping adjacent family, age and admission lines together. Long plain
  prose can split between sentences. An indivisible fact may exceed 200 if it
  fits the model. Oversized indivisible content stops the build for review.
- Within a section carry forward up to 30 tokens of complete trailing units
  if they fit. Repeated headings are separate from this overlap budget.
- IDs combine the stable page ID with a zero-based position, e.g. TS027-000.
  Changing chunk boundaries can change later positions. SHA-256 checks the
  exact chunk text independently of metadata.
- Each JSON item has id, text and metadata. Metadata preserves chunk_id,
  document_id, activity_id, name, destination, country, category, setting,
  source_url, retrieval_date, currency, title, content_hash, token_count
  and overlap_tokens. Editorial setting labels remain separate from source text.

## Measured snapshot

The 30 source pages became 30 chunks. Minimum 37, mean 70.57, maximum 151
tokens. All text matched the Phase 2 text exactly. Actual body overlap was zero
because no page needed a second chunk. No missing required fields, duplicate
chunk IDs, failed documents or truncations were found. A separate check compared
each untruncated sequence of token IDs with the model's input after removing
padding. All 30 matched. See [search results](embedding_strategy.md).
