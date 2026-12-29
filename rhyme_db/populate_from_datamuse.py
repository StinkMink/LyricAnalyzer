#!/usr/bin/env python3
"""
Populate the local rhyme database using the free Datamuse API.

Usage examples:
    python populate_from_datamuse.py --seed-words orange love fire money
    python populate_from_datamuse.py --from-file seed_words.txt
    python populate_from_datamuse.py --common          # uses a built-in common word list
"""

import argparse
import time
import requests
from pathlib import Path
from rhyme_db import RhymeDB, normalize_word

DATAMUSE_URL = "https://api.datamuse.com/words"
USER_AGENT = "LyricAnalyzer/1.0 (https://github.com/StinkMink/LyricAnalyzer)"
DELAY = 0.35          # be polite

# Small starter list of useful words for rap / songwriting
COMMON_SEEDS = [
    "love", "hate", "fire", "desire", "pain", "rain", "game", "fame",
    "money", "honey", "time", "mind", "life", "knife", "death", "breath",
    "heart", "dark", "light", "night", "dream", "team", "real", "feel",
    "world", "girl", "boy", "joy", "power", "hour", "street", "beat",
    "flow", "go", "know", "show", "rhymes", "times", "bars", "stars",
    "mic", "like", "fight", "right", "wrong", "strong", "long", "song",
    "orange", "door", "hinge", "purple", "circle", "silver", "mirror",
    "angel", "danger", "stranger", "change", "range", "pain", "gain",
    "brain", "train", "chain", "game", "same", "name", "fame", "blame",
]


def fetch_rhymes(word: str, max_results: int = 40) -> list:
    """Query Datamuse for rhymes of a word."""
    params = {
        "rel_rhy": word,          # perfect + near rhymes
        "max": max_results,
        "md": "sp",               # include syllables + pronunciation if available
    }
    try:
        r = requests.get(
            DATAMUSE_URL,
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=10,
        )
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"  Error fetching '{word}': {e}")
        return []


def fetch_near_rhymes(word: str, max_results: int = 30) -> list:
    """Query Datamuse specifically for near/slant rhymes."""
    params = {
        "rel_nry": word,          # near rhymes
        "max": max_results,
    }
    try:
        r = requests.get(
            DATAMUSE_URL,
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=10,
        )
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"  Error fetching near rhymes for '{word}': {e}")
        return []


def populate_word(db: RhymeDB, word: str, max_perfect: int = 40, max_near: int = 25):
    """Fetch and store rhymes for a single seed word."""
    word = normalize_word(word)
    if not word:
        return

    print(f"Processing: {word}")

    # Perfect / strong rhymes
    results = fetch_rhymes(word, max_perfect)
    for item in results:
        rhyme = item.get("word", "").strip()
        if not rhyme or rhyme == word:
            continue
        score = item.get("score", 100) / 1000.0   # rough normalization
        score = min(max(score, 0.3), 1.0)
        db.add_rhyme(
            word, rhyme,
            rhyme_type="perfect",
            strength=score,
            source="datamuse",
        )

    time.sleep(DELAY)

    # Near / slant rhymes
    near = fetch_near_rhymes(word, max_near)
    for item in near:
        rhyme = item.get("word", "").strip()
        if not rhyme or rhyme == word:
            continue
        score = item.get("score", 50) / 1000.0
        score = min(max(score, 0.2), 0.85)
        db.add_rhyme(
            word, rhyme,
            rhyme_type="slant",
            strength=score,
            source="datamuse",
        )

    time.sleep(DELAY)


def main():
    parser = argparse.ArgumentParser(description="Populate rhyme DB from Datamuse")
    parser.add_argument("--seed-words", nargs="+", help="Words to start from")
    parser.add_argument("--from-file", type=str, help="Text file with one word per line")
    parser.add_argument("--common", action="store_true", help="Use built-in common seed list")
    parser.add_argument("--max-perfect", type=int, default=40)
    parser.add_argument("--max-near", type=int, default=25)
    args = parser.parse_args()

    seeds = []
    if args.seed_words:
        seeds.extend(args.seed_words)
    if args.from_file:
        path = Path(args.from_file)
        if path.exists():
            seeds.extend(path.read_text(encoding="utf-8").splitlines())
    if args.common or not seeds:
        seeds.extend(COMMON_SEEDS)

    # deduplicate while preserving order
    seen = set()
    unique_seeds = []
    for w in seeds:
        w = normalize_word(w)
        if w and w not in seen:
            seen.add(w)
            unique_seeds.append(w)

    print(f"Starting population with {len(unique_seeds)} seed words...")

    with RhymeDB() as db:
        before = db.stats()
        print("Before:", before)

        for i, word in enumerate(unique_seeds, 1):
            print(f"[{i}/{len(unique_seeds)}] ", end="")
            populate_word(db, word, args.max_perfect, args.max_near)

        after = db.stats()
        print("\nFinished.")
        print("After:", after)
        print(f"Added roughly {after['words'] - before['words']} words and "
              f"{after['rhymes'] - before['rhymes']} rhyme links.")


if __name__ == "__main__":
    main()
