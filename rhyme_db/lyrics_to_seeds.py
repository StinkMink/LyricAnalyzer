#!/usr/bin/env python3
"""
Extract good seed words from song lyrics for the Datamuse population script.

Usage:
    python lyrics_to_seeds.py song1.txt song2.txt --output seeds.txt
    python lyrics_to_seeds.py *.txt --min-length 4 --min-count 2
"""

import argparse
import re
from pathlib import Path
from collections import Counter

# Common English + rap stop words to ignore
STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "if", "in", "on", "at", "to", "for",
    "of", "as", "by", "with", "from", "up", "down", "out", "over", "under",
    "again", "further", "then", "once", "here", "there", "when", "where",
    "why", "how", "all", "any", "both", "each", "few", "more", "most",
    "other", "some", "such", "no", "nor", "not", "only", "own", "same",
    "so", "than", "too", "very", "can", "will", "just", "don", "should",
    "now", "i", "me", "my", "myself", "we", "our", "ours", "ourselves",
    "you", "your", "yours", "yourself", "yourselves", "he", "him", "his",
    "himself", "she", "her", "hers", "herself", "it", "its", "itself",
    "they", "them", "their", "theirs", "themselves", "what", "which",
    "who", "whom", "this", "that", "these", "those", "am", "is", "are",
    "was", "were", "be", "been", "being", "have", "has", "had", "having",
    "do", "does", "did", "doing", "would", "could", "ought", "i'm", "you're",
    "he's", "she's", "it's", "we're", "they're", "i've", "you've", "we've",
    "they've", "i'd", "you'd", "he'd", "she'd", "we'd", "they'd", "i'll",
    "you'll", "he'll", "she'll", "we'll", "they'll", "isn't", "aren't",
    "wasn't", "weren't", "hasn't", "haven't", "hadn't", "doesn't", "don't",
    "didn't", "won't", "wouldn't", "shan't", "shouldn't", "can't", "cannot",
    "couldn't", "mustn't", "let's", "that's", "who's", "what's", "here's",
    "there's", "when's", "where's", "why's", "how's", "ain't", "gonna",
    "wanna", "gotta", "imma", "y'all", "ya", "yo", "uh", "ah", "oh",
    "yeah", "yea", "nah", "huh", "hmm", "like", "get", "got", "go",
    "come", "see", "know", "think", "say", "said", "tell", "told",
    "make", "made", "let", "put", "take", "took", "back", "one", "two",
    "first", "last", "new", "old", "good", "bad", "big", "little",
    "man", "men", "woman", "women", "people", "thing", "things",
    "way", "day", "time", "life", "world", "right", "left", "still",
    "even", "also", "much", "many", "well", "only", "every", "never",
    "always", "ever", "really", "something", "nothing", "everything",
    "someone", "anyone", "everyone", "somebody", "anybody", "everybody",
    "verse", "chorus", "bridge", "hook", "outro", "intro",
}

def clean_text(text: str) -> str:
    # Remove common section markers and timestamps
    text = re.sub(r"\[.*?\]", " ", text)
    text = re.sub(r"\(.*?\)", " ", text)
    text = re.sub(r"\d{1,2}:\d{2}(?::\d{2})?", " ", text)
    return text

def extract_words(text: str, min_length: int = 3) -> list:
    text = clean_text(text).lower()
    # Keep apostrophes and hyphens inside words
    words = re.findall(r"[a-z]+(?:['-][a-z]+)*", text)
    return [w for w in words if len(w) >= min_length and w not in STOP_WORDS]

def main():
    parser = argparse.ArgumentParser(description="Extract seed words from lyrics files")
    parser.add_argument("files", nargs="+", help="Lyrics .txt files")
    parser.add_argument("--output", "-o", default="seeds.txt", help="Output file")
    parser.add_argument("--min-length", type=int, default=4, help="Minimum word length (default 4)")
    parser.add_argument("--min-count", type=int, default=1,
                        help="Only keep words that appear at least this many times across all files")
    parser.add_argument("--top", type=int, default=0,
                        help="Only keep the N most frequent words (0 = keep all that pass filters)")
    args = parser.parse_args()

    counter = Counter()

    for file_path in args.files:
        path = Path(file_path)
        if not path.exists():
            print(f"Skipping missing file: {path}")
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        words = extract_words(text, min_length=args.min_length)
        counter.update(words)
        print(f"Processed {path.name}: {len(words)} candidate words")

    # Filter by minimum count
    filtered = {w: c for w, c in counter.items() if c >= args.min_count}

    # Sort by frequency (most common first)
    sorted_words = sorted(filtered.items(), key=lambda x: (-x[1], x[0]))

    if args.top > 0:
        sorted_words = sorted_words[:args.top]

    seeds = [w for w, _ in sorted_words]

    output_path = Path(args.output)
    output_path.write_text("\n".join(seeds) + "\n", encoding="utf-8")

    print(f"\nWrote {len(seeds)} seed words to {output_path}")
    print("Top 15 seeds by frequency:")
    for word, count in sorted_words[:15]:
        print(f"  {count:3d}  {word}")

if __name__ == "__main__":
    main()
