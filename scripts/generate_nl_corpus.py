#!/usr/bin/env python3
"""Generate a private Dutch RedBlue parallel corpus from English.

Output stays under ``.cache/nl/`` (gitignored). Control tokens are protected,
and established English Pokémon terminology is kept.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / ".cache" / "dependencies" / "poke-corpus" / "corpus" / "RedBlue"
DEFAULT_OUTPUT = ROOT / ".cache" / "nl" / "corpus" / "RedBlue" / "nl_msg.raw.txt"
DEFAULT_FINAL = ROOT / ".cache" / "nl" / "corpus" / "RedBlue" / "nl_msg.txt"
CACHE_PATH = ROOT / ".cache" / "nl" / "translation_cache.json"

TOKEN_RE = re.compile(
    r"(?:"
    r"<[^>]+>"
    r"|\{[^}]+\}"
    r"|\\x[0-9A-Fa-f]{2}"
    r"|\\[nrt]"
    r"|#"
    r"|@"
    r"|×"
    r"|……"
    r")"
)
CRITICAL_RE = re.compile(r"(?:<[^>]+>|\{[^}]+\}|\\x[0-9A-Fa-f]{2}|#|@)")
LATIN_RE = re.compile(r"[A-Za-z]")
CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
CTRL_ONLY_RE = re.compile(
    r"^(?:(?:<[^>]+>|\{[^}]+\}|\\x[0-9A-Fa-f]{2}|\\[nrt]|@|\s|#|×|……|\.|…)+)$"
)
TERMINATOR_RE = re.compile(r"(?:@|<DONE>|<PROMPT>|<DEXEND>)$")

KEEP_QID_PREFIXES = (
    "rb.names.MoveNames.",
    "rb.names.MonsterNames.",
    "rb.names.TypeNames.",
    "rb.names.TechnicalPrefix",
    "rb.names.HiddenPrefix",
    "rb.names.DefaultNames",
    "rb.names_list.",
    "rb.name_pointers.",
    "rb.field_move_names.",
    "rb.unused_names.",
    "rb.credits.",
    "rb.credits_text.",
    "rb.trades.",
    "rb.pokemon.PrintStatusCondition",
    "rb.title.CopyrightTextString",
    "rb.title.VersionOnTitleScreenText",
    "rb.title.DebugNewGamePlayerName",
    "rb.title.DebugNewGameRivalName",
    "rb.text.TMCharText",
    "rb.text.TrainerCharText",
    "rb.text.PCCharText",
    "rb.text.RocketCharText",
    "rb.text.PlacePOKeText",
    "rb.text.SixDotsCharText",
    "rb.text.PlacePKMNText",
    "rb.text.EnemyText",
    "rb.text.DoneText",
    "rb.overworld_text.TextScriptEndingText",
    "rb.list_menu.InitialQuantityText",
    "rb.list_menu.SpacesBetweenQuantityAndPriceText",
)

# Map/location labels stay English so signs match dialogue references.
PLACE_NAME_QID_RE = re.compile(
    r"(?:TownName|CityName|IslandName|ForestName|CaveName|Route\d+Name|"
    r"PlateauName|TowerName|MansionName|IslandName|BridgeName|"
    r"HideoutName|TunnelName|PathName|GateName|LabName|"
    r"_Script\.CityName|_Script\.TownName)$"
)

PLACE_GLOSSARY = {
    "PALLET TOWN": "PALLET TOWN",
    "VIRIDIAN CITY": "VIRIDIAN CITY",
    "PEWTER CITY": "PEWTER CITY",
    "CERULEAN CITY": "CERULEAN CITY",
    "LAVENDER TOWN": "LAVENDER TOWN",
    "VERMILION CITY": "VERMILION CITY",
    "CELADON CITY": "CELADON CITY",
    "FUCHSIA CITY": "FUCHSIA CITY",
    "CINNABAR ISLAND": "CINNABAR ISLAND",
    "INDIGO PLATEAU": "INDIGO PLATEAU",
    "SAFFRON CITY": "SAFFRON CITY",
    "VIRIDIAN FOREST": "VIRIDIAN FOREST",
    "MT.MOON": "MT.MOON",
    "ROCK TUNNEL": "ROCK TUNNEL",
    "DIGLETT's CAVE": "DIGLETT's CAVE",
    "DIGLETT’S CAVE": "DIGLETT's CAVE",
    "POKéMON TOWER": "POKéMON TOWER",
    "POKéMON MANSION": "POKéMON MANSION",
    "SAFARI ZONE": "SAFARI ZONE",
    "POWER PLANT": "POWER PLANT",
    "VICTORY ROAD": "VICTORY ROAD",
    "CERULEAN CAVE": "CERULEAN CAVE",
}

MANUAL = {
    "CANCEL@": "ANNULEREN@",
    "CANCEL": "ANNULEREN",
    "FIGHT": "VECHT",
    "ITEM": "ITEM",
    "RUN": "RENNEN",
    "PKMN": "PKMN",
    "YES": "JA",
    "NO": "NEE",
    "MALE": "MAN",
    "FEMALE": "VROUW",
    "SAVE": "OPSLAAN",
    "OPTION": "OPTIE",
    "EXIT": "STOP",
    "QUIT": "STOP",
    "SWITCH": "WISSEL",
    "STATS": "STATS",
    "MOVES": "AANVALLEN",
    "TYPE/": "TYPE/",
    "TYPE1/": "TYPE1/",
    "TYPE2/": "TYPE2/",
    "OT/": "OT/",
    "LEVEL/": "LEVEL/",
    "STATUS/": "STATUS/",
    "HP/": "HP/",
    "ATTACK": "AANVAL",
    "DEFENSE": "VERDEDIGING",
    "SPEED": "SNELHEID",
    "SPECIAL": "SPECIAAL",
    "MONEY": "GELD",
    "TIME": "TIJD",
    "NAME": "NAAM",
    "NEW NAME": "NIEUWE NAAM",
    "NICKNAME": "BIJNAAM",
    "CONTINUE": "DOORGAAN",
    "NEW GAME": "NIEUW SPEL",
    "POKéDEX": "POKéDEX",
    "POKéMON": "POKéMON",
    "BAG": "TAS",
    "PLAYER": "SPELER",
    "RIVAL": "RIVAAL",
    "SEE YA!": "DOEIDOEI!",
    "CHANGE BOX": "WISSEL BOX",
    "WITHDRAW ITEM": "PAK ITEM",
    "DEPOSIT ITEM": "BERG ITEM OP",
    "TOSS ITEM": "GOOI ITEM WEG",
    "THROW ROCK": "GOOI STEEN",
    "BAIT": "AAS",
    "BALL": "BAL",
    "HM": "HM",
    "TM": "TM",
}


# Person and organisation proper nouns must survive machine translation intact,
# otherwise the engine mangles them (OAK->EIK, ROCKET->RAKET, MISTY->MISTIG,
# LANCE->LANS). They are shielded like control tokens during translation.
PROTECT_NAMES = (
    "OAK", "ROCKET", "MISTY", "LANCE", "BROCK", "SURGE", "ERIKA", "KOGA",
    "SABRINA", "BLAINE", "GIOVANNI", "SILPH", "BILL", "DAISY", "FUJI", "GARY",
    "BRUNO", "LORELEI", "AGATHA",
)
NAME_RE = re.compile(r"(?<![A-Za-z])(?:" + "|".join(PROTECT_NAMES) + r")(?![A-Z])")
PROTECT_RE = re.compile(TOKEN_RE.pattern + "|" + NAME_RE.pattern)


def base_qid(qid: str) -> str:
    return qid.split("^", 1)[0]


def keep_english(qid: str, text: str) -> bool:
    if text in {"[NULL]", "FNT"}:
        return True
    if not LATIN_RE.search(text):
        return True
    if CJK_RE.search(text):
        return True
    if CTRL_ONLY_RE.match(text):
        return True
    qid_base = base_qid(qid)
    for prefix in KEEP_QID_PREFIXES:
        if qid_base.startswith(prefix.rstrip(".")) or qid.startswith(prefix):
            return True
    if PLACE_NAME_QID_RE.search(qid_base) or PLACE_NAME_QID_RE.search(qid):
        return True
    # Bare place labels with trailing @ used on signs/maps.
    stripped = text[:-1] if text.endswith("@") else text
    if stripped in PLACE_GLOSSARY:
        return True
    if re.fullmatch(r"(?:\\x[0-9A-Fa-f]{2}|<[^>]+>|\s)+", text):
        return True
    return False


def protect(text: str) -> tuple[str, list[str]]:
    parts: list[str] = []

    def repl(match: re.Match[str]) -> str:
        parts.append(match.group(0))
        return f"⟦{len(parts) - 1}⟧"

    return PROTECT_RE.sub(repl, text), parts


def restore(text: str, parts: list[str]) -> str:
    cleaned = re.sub(r"⟦\s*(\d+)\s*⟧", r"⟦\1⟧", text)
    cleaned = re.sub(r"\[\[\s*(\d+)\s*\]\]", r"⟦\1⟧", cleaned)
    cleaned = re.sub(r"\[\s*(\d+)\s*\]", r"⟦\1⟧", cleaned)

    def repl(match: re.Match[str]) -> str:
        index = int(match.group(1))
        if 0 <= index < len(parts):
            return parts[index]
        return match.group(0)

    return re.sub(r"⟦(\d+)⟧", repl, cleaned)


def apply_manual(text: str) -> str | None:
    if text in MANUAL:
        return MANUAL[text]
    if text.endswith("@") and text[:-1] in MANUAL:
        return MANUAL[text[:-1]] + "@"
    return None


def critical_tokens(text: str) -> Counter:
    return Counter(CRITICAL_RE.findall(text))


def terminator(text: str) -> str | None:
    match = TERMINATOR_RE.search(text)
    return match.group(0) if match else None


def plain_alpha(text: str) -> str:
    return re.sub(r"[^A-Za-z]+", "", TOKEN_RE.sub("", text)).lower()


def is_valid_translation(source: str, target: str) -> bool:
    if critical_tokens(source) != critical_tokens(target):
        return False
    for name in set(NAME_RE.findall(source)):
        if source.count(name) != target.count(name):
            return False
    source_term = terminator(source)
    target_term = terminator(target)
    if source_term != target_term:
        return False
    if source_term and not target.endswith(source_term):
        return False
    # No text may trail the final terminator marker.
    if source_term:
        body = target[: -len(source_term)]
        if terminator(body) is not None:
            # Nested same terminator only ok if source also nests (e.g. @@).
            if source.count(source_term) != target.count(source_term):
                return False
    if plain_alpha(source) and not plain_alpha(target):
        return False
    return True


class Translator:
    def __init__(self, cache: dict[str, str], session: requests.Session | None = None):
        self.cache = cache
        self.session = session or requests.Session()
        self.hits = 0
        self.misses = 0
        self.fallbacks = 0

    def translate(self, text: str) -> str:
        manual = apply_manual(text)
        if manual is not None and is_valid_translation(text, manual):
            return manual

        cached = self.cache.get(text)
        if (
            cached is not None
            and is_valid_translation(text, cached)
            and not (cached == text and plain_alpha(text))
        ):
            self.hits += 1
            return cached

        protected, parts = protect(text)
        if not LATIN_RE.search(protected):
            self.cache[text] = text
            return text

        for attempt in range(2):
            try:
                translated = self._gtx(protected if attempt == 0 else text)
            except RuntimeError:
                break
            restored = restore(translated, parts) if attempt == 0 else translated
            if not is_valid_translation(text, restored):
                continue
            if restored == text and plain_alpha(text) and attempt == 0:
                continue
            self.cache[text] = restored
            self.misses += 1
            return restored

        self.cache[text] = text
        self.fallbacks += 1
        return text

    def _gtx(self, text: str) -> str:
        for attempt in range(8):
            try:
                response = self.session.get(
                    "https://translate.googleapis.com/translate_a/single",
                    params={
                        "client": "gtx",
                        "sl": "en",
                        "tl": "nl",
                        "dt": "t",
                        "q": text,
                    },
                    timeout=30,
                )
                if response.status_code in {429, 503}:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                response.raise_for_status()
                data = response.json()
                return "".join(part[0] for part in data[0] if part and part[0])
            except (requests.RequestException, ValueError, TypeError, IndexError, KeyError) as error:
                if attempt == 7:
                    raise RuntimeError(f"translation failed for {text!r}: {error}") from error
                time.sleep(1.0 * (attempt + 1))
        return text


def load_cache(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return body if isinstance(body, dict) else {}


def save_cache(path: Path, cache: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, ensure_ascii=False) + "\n", encoding="utf-8")


def scrub_cache(cache: dict[str, str]) -> int:
    removed = 0
    for source, target in list(cache.items()):
        if not isinstance(source, str) or not isinstance(target, str):
            del cache[source]
            removed += 1
            continue
        if not is_valid_translation(source, target):
            del cache[source]
            removed += 1
            continue
        corrupted_name = any(
            source.count(name) != target.count(name)
            for name in set(NAME_RE.findall(source))
        )
        if corrupted_name:
            del cache[source]
            removed += 1
            continue
        # Force retry of English echo entries on the next pass.
        if target == source and plain_alpha(source):
            del cache[source]
            removed += 1
    return removed


def generate(source: Path, output: Path, cache_path: Path, limit: int | None = None) -> dict:
    qids = (source / "qid_msg.txt").read_text(encoding="utf-8").splitlines()
    english = (source / "en_msg.txt").read_text(encoding="utf-8").splitlines()
    if len(qids) != len(english):
        raise SystemExit(f"line count mismatch: qid={len(qids)} en={len(english)}")

    cache = load_cache(cache_path)
    removed = scrub_cache(cache)
    translator = Translator(cache)
    dutch: list[str] = []
    kept = 0
    translated = 0
    english_passthrough = 0
    total = len(english) if limit is None else min(limit, len(english))

    for index in range(total):
        qid = qids[index]
        text = english[index]
        if keep_english(qid, text):
            dutch.append(text)
            kept += 1
        else:
            value = translator.translate(text)
            dutch.append(value)
            translated += 1
            if value == text:
                english_passthrough += 1
        if (index + 1) % 50 == 0:
            save_cache(cache_path, translator.cache)
            print(
                f"progress {index + 1}/{total} kept={kept} translated={translated} "
                f"cache_hits={translator.hits} api={translator.misses} "
                f"fallback={translator.fallbacks}",
                flush=True,
            )

    if limit is not None and limit < len(english):
        dutch.extend(english[limit:])

    if len(dutch) != len(english):
        raise SystemExit("internal length error")

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(dutch) + "\n", encoding="utf-8")
    save_cache(cache_path, translator.cache)
    report = {
        "lines": len(english),
        "kept_english": kept,
        "machine_translated": translated,
        "english_passthrough": english_passthrough,
        "cache_hits": translator.hits,
        "cache_misses": translator.misses,
        "fallbacks": translator.fallbacks,
        "cache_scrubbed": removed,
        "output": str(output),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cache", type=Path, default=CACHE_PATH)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)
    if not (args.source / "en_msg.txt").is_file():
        print(f"English corpus missing under {args.source}", file=sys.stderr)
        return 1
    generate(args.source, args.output, args.cache, args.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
