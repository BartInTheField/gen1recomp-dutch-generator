#!/usr/bin/env python3
"""ASCII-fold accents, normalize place names, and soft-wrap Dutch text.

Reads a raw MT file (no width wrapping) and writes the final nl_msg.txt so the
pass is idempotent.
"""
from __future__ import annotations

import argparse
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / ".cache" / "dependencies" / "poke-corpus" / "corpus" / "RedBlue"
DEFAULT_RAW = ROOT / ".cache" / "nl" / "corpus" / "RedBlue" / "nl_msg.raw.txt"
DEFAULT_NL = ROOT / ".cache" / "nl" / "corpus" / "RedBlue" / "nl_msg.txt"

TOKEN_RE = re.compile(
    r"(?:"
    r"<[^>]+>"
    r"|\{[^}]+\}"
    r"|\\x[0-9A-Fa-f]{2}"
    r"|\\[nrt]"
    r"|#"
    r"|@"
    r")"
)
CRITICAL_RE = re.compile(r"(?:<[^>]+>|\{[^}]+\}|\\x[0-9A-Fa-f]{2}|#|@)")
SOFT_BREAKS = frozenset({"<LINE>", "<CONT>", "<NEXT>"})
STRUCT_RE = re.compile(
    r"(\{text_start\}|<PARA>|<PAGE>|<DONE>|<PROMPT>|<DEXEND>|<LINE>|<CONT>|<NEXT>|@)"
)
BOX_WIDTH = 18
TERMINATORS = ("@", "<DONE>", "<PROMPT>", "<DEXEND>")

PLACE_REPLACEMENTS = (
    ("ZEEFOAM-EILANDEN", "SEAFOAM ISLANDS"),
    ("ZEEFOAM EILANDEN", "SEAFOAM ISLANDS"),
    ("SEAFOAM EILANDEN", "SEAFOAM ISLANDS"),
    ("VIRIDISCHE STAD", "VIRIDIAN CITY"),
    ("VIRIDIAANSE BOS", "VIRIDIAN FOREST"),
    ("VIRIDIAANS BOS", "VIRIDIAN FOREST"),
    ("VIRIDIAN STAD", "VIRIDIAN CITY"),
    ("DIGLETT'S GROT", "DIGLETT's CAVE"),
    ("DIGLETT’S GROT", "DIGLETT's CAVE"),
    ("OVERWINNINGSWEG", "VICTORY ROAD"),
    ("KRACHTCENTRALE", "POWER PLANT"),
    ("ENERGIECENTRALE", "POWER PLANT"),
    ("LAVENDELSTAD", "LAVENDER TOWN"),
    ("PALLETSTAD", "PALLET TOWN"),
    ("TINNENSTAD", "PEWTER CITY"),
    ("TINNEN STAD", "PEWTER CITY"),
    ("SAFFRAAN STAD", "SAFFRON CITY"),
    ("SAFFRAANSTAD", "SAFFRON CITY"),
    ("VERMILJOEN STAD", "VERMILION CITY"),
    ("VERMILJOENSTAD", "VERMILION CITY"),
    ("CELADON STAD", "CELADON CITY"),
    ("FUCHSIA STAD", "FUCHSIA CITY"),
    ("CERULEAN-STAD", "CERULEAN CITY"),
    ("CERULEAN STAD", "CERULEAN CITY"),
    ("CERULEAN-GROT", "CERULEAN CAVE"),
    ("CERULEAN GROT", "CERULEAN CAVE"),
    ("CINNABAR-EILAND", "CINNABAR ISLAND"),
    ("CINNABAR EILAND", "CINNABAR ISLAND"),
    ("INDIGO-PLATEAU", "INDIGO PLATEAU"),
    ("ROTSTUNNEL", "ROCK TUNNEL"),
    ("ROTS TUNNEL", "ROCK TUNNEL"),
    ("SAFARIZONE", "SAFARI ZONE"),
    ("MT.MAAN", "MT.MOON"),
    ("MT. MAAN", "MT.MOON"),
)


def normalize_place_names(text: str) -> str:
    for src, dst in PLACE_REPLACEMENTS:
        text = text.replace(src, dst)
        text = text.replace(src.title(), dst)
        text = text.replace(src.lower(), dst)
    return text


def dynamic_tokens(text: str) -> Counter:
    return Counter(
        token for token in CRITICAL_RE.findall(text) if token not in SOFT_BREAKS
    )


def ascii_fold(text: str) -> str:
    parts: list[str] = []
    pos = 0
    for match in TOKEN_RE.finditer(text):
        parts.append(_fold_plain(text[pos:match.start()]))
        parts.append(match.group(0))
        pos = match.end()
    parts.append(_fold_plain(text[pos:]))
    return "".join(parts).replace("\u200b", "")


def _fold_plain(text: str) -> str:
    if not text:
        return text
    decomposed = unicodedata.normalize("NFKD", text)
    out: list[str] = []
    for char in decomposed:
        if unicodedata.combining(char):
            continue
        if char == "′":
            out.append("'")
            continue
        if char == "─":
            out.append("-")
            continue
        if char in {"×", "……", "♂", "♀", "¥"}:
            out.append(char)
            continue
        if ord(char) < 128:
            out.append(char)
            continue
        if "\u3040" <= char <= "\u30ff" or "\u3400" <= char <= "\u9fff" or char == "\u3000":
            out.append(char)
            continue
        out.append(char)
    return "".join(out)


def plain_len(text: str) -> int:
    return len(TOKEN_RE.sub("", text))


def terminator_ok(source: str, target: str) -> bool:
    for marker in TERMINATORS:
        if source.endswith(marker):
            if not target.endswith(marker):
                return False
            if source.count(marker) != target.count(marker):
                return False
            return True
    return True


def _split_words(text: str) -> list[str]:
    return [part for part in re.split(r"(\s+)", text) if part != ""]


def _fit_prefix(text: str, width: int) -> int:
    plain = 0
    index = 0
    while index < len(text):
        match = TOKEN_RE.match(text, index)
        if match:
            index = match.end()
            continue
        plain += 1
        index += 1
        if plain >= width:
            return index
    return index


def wrap_words(text: str, width: int) -> list[str]:
    if plain_len(text) <= width:
        return [text] if text != "" else [""]
    words = _split_words(text)
    lines: list[str] = []
    current = ""
    for word in words:
        if word.isspace():
            candidate = f"{current}{word}"
            if current and plain_len(candidate) > width:
                lines.append(current.rstrip())
                current = ""
            else:
                current = candidate
            continue
        candidate = f"{current}{word}"
        if current and plain_len(candidate) > width:
            lines.append(current.rstrip())
            current = word
            while plain_len(current) > width:
                cut = _fit_prefix(current, width)
                if cut <= 0:
                    break
                lines.append(current[:cut].rstrip())
                current = current[cut:].lstrip()
        else:
            current = candidate
    if current:
        lines.append(current.rstrip())
    return [line for line in lines if line != ""] or [""]


def rewrap_gen1(text: str, width: int = BOX_WIDTH) -> str:
    pieces = STRUCT_RE.split(text)
    out: list[str] = []
    line_in_box = 0
    mode = "dialogue"

    for piece in pieces:
        if piece == "":
            continue
        if piece == "{text_start}":
            out.append(piece)
            line_in_box = 0
            mode = "dialogue"
            continue
        if piece in {"<PARA>", "<PAGE>"}:
            out.append(piece)
            line_in_box = 0
            mode = "dialogue"
            continue
        if piece in {"<DONE>", "<PROMPT>", "<DEXEND>", "@"}:
            out.append(piece)
            continue
        if piece == "<NEXT>":
            out.append(piece)
            mode = "dex"
            line_in_box = 0
            continue
        if piece == "<LINE>":
            if line_in_box == 0:
                out.append("<LINE>")
                line_in_box = 1
            else:
                out.append("<CONT>")
                line_in_box = 1
            continue
        if piece == "<CONT>":
            out.append("<CONT>")
            line_in_box = 1
            continue

        lines = wrap_words(piece, width)
        if mode == "dex":
            for index, line in enumerate(lines):
                if index:
                    out.append("<NEXT>")
                out.append(line)
            continue

        for index, line in enumerate(lines):
            if index == 0:
                out.append(line)
                continue
            if line_in_box == 0:
                out.append("<LINE>")
                line_in_box = 1
            else:
                out.append("<CONT>")
                line_in_box = 1
            out.append(line)
        if len(lines) >= 2:
            line_in_box = 1

    return "".join(out)


def postprocess(en_line: str, nl_line: str, width: int) -> str:
    folded = normalize_place_names(ascii_fold(nl_line))
    # Soft-break counts may differ after wrapping; only dynamic tokens matter.
    if dynamic_tokens(en_line) != dynamic_tokens(folded) or not terminator_ok(en_line, folded):
        return ascii_fold(en_line)
    wrapped = rewrap_gen1(folded, width)
    if dynamic_tokens(en_line) != dynamic_tokens(wrapped) or not terminator_ok(en_line, wrapped):
        return ascii_fold(en_line)
    return wrapped


def box_overflows(text: str, width: int) -> int:
    parts = re.split(r"<LINE>|<CONT>|<NEXT>|<PARA>|<PAGE>", text)
    return sum(1 for part in parts if plain_len(part) > width)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--nl", type=Path, default=DEFAULT_NL)
    parser.add_argument("--width", type=int, default=BOX_WIDTH)
    args = parser.parse_args()

    english = (args.source / "en_msg.txt").read_text(encoding="utf-8").splitlines()
    raw_path = args.raw if args.raw.is_file() else args.nl
    dutch = raw_path.read_text(encoding="utf-8").splitlines()
    if len(english) != len(dutch):
        raise SystemExit(f"line mismatch en={len(english)} nl={len(dutch)} from {raw_path}")

    fixed = [postprocess(en, nl, args.width) for en, nl in zip(english, dutch)]
    args.nl.parent.mkdir(parents=True, exist_ok=True)
    args.nl.write_text("\n".join(fixed) + "\n", encoding="utf-8")

    dyn_bad = sum(
        1 for en, nl in zip(english, fixed) if dynamic_tokens(en) != dynamic_tokens(nl)
    )
    term_bad = sum(1 for en, nl in zip(english, fixed) if not terminator_ok(en, nl))
    long_segments = sum(box_overflows(line, args.width) for line in fixed)
    illegal_line_runs = sum(
        1 for line in fixed if re.search(r"(?:<LINE>[^<]*){2,}<LINE>", line)
    )
    remaining_places = sorted(
        {
            match.group(0)
            for line in fixed
            for match in re.finditer(
                r"PALLETSTAD|VIRIDISCHE STAD|VIRIDIAANS BOS|TINNENSTAD|LAVENDELSTAD|"
                r"ROTSTUNNEL|OVERWINNINGSWEG|KRACHTCENTRALE|SAFARIZONE|ZEEFOAM-EILANDEN|"
                r"DIGLETT'S GROT|MT\.MAAN",
                line,
            )
        }
    )
    translated = sum(1 for en, nl in zip(english, fixed) if en != nl)
    print(
        {
            "lines": len(fixed),
            "raw_source": str(raw_path),
            "translated_rows": translated,
            "dynamic_token_rows_bad": dyn_bad,
            "terminator_rows_bad": term_bad,
            "segments_over_width": long_segments,
            "illegal_triple_line_runs": illegal_line_runs,
            "remaining_place_variants": remaining_places,
            "output": str(args.nl),
        }
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
