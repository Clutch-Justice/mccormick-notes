# Brown Corpus

- Work: Brown Corpus, W. N. Francis and H. Kucera (Brown University); American English texts printed in 1961.
- Copy: NLTK data package, https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/brown.zip.
  The local copy was taken from the Project Zodiac checkout; GitHub runners download it from that address.
- sha256 `9b275f9b3b95d7bd66ccfb7cd259f445a13bbe5d1f4107aba09fd3e8364bafa6`, checked on every load.
- Licence (NLTK index): "May be used for non-commercial purposes." Not redistributed; `corpora/brown_raw/` is git-ignored.
- General reference corpus. Not built from anything about this case, its people or its places.
- Use: source of English for the imitation notes in Phase 2. No language model is trained on it here. Files whose number
  ends in 0 to 3 make the known-answer positives; the others make the decoys, so the two never share a passage.
