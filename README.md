# Gen1Recomp Dutch generator

Dutch-only fork of the Gen1Recomp translation mod generator.

## Release

Download the ready-to-import mod from the GitHub release:

https://github.com/BartInTheField/gen1recomp-dutch-generator/releases/tag/v0.0.1

Asset: `translation-nl-0.0.1.zip`

Coverage for this build:

- ROM catalog: **3106/3106 (100%)**
- RBY-related engine strings: **287/383 (74.93%)**
- All engine strings: **292/533 (54.78%)**

Untranslated engine/UI strings fall back to English at runtime.

## v0.0.1 notes

- Machine-translated Dutch from the English Red/Blue corpus (token-safe).
- Species, moves, types, credits, trade nicknames, and map place names stay English.
- About **200** dialogue rows fell back to English when MT failed validation.
- Localized-font extraction is skipped (no Dutch donor ROM); accents are ASCII-folded.
- No official Gen1 Dutch ROM/corpus exists.

## Rebuild

Needs Python 3.11+, Git, LuaJIT, Pillow, and your own US Red/Blue ROMs.

```sh
python build_translation.py
```

Optional corpus refresh:

```sh
python scripts/generate_nl_corpus.py
python scripts/postprocess_nl_corpus.py
python build_translation.py
```

US Red SHA-1: `ea9bcae617fdf159b045185467ae58b2e4a48b9a`  
US Blue SHA-1: `d7037c83e1ae5b39bde3c30787637ba1d4c48ce2`

ROMs, corpus extracts, and worksheets stay in ignored `.cache/` and are never committed.
