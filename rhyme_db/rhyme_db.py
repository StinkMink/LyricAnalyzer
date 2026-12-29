#!/usr/bin/env python3
"""
Rhyme Dictionary Helper
Simple SQLite-backed rhyme database for LyricAnalyzer.
"""

import sqlite3
import re
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import pronouncing

DB_PATH = Path(__file__).parent / "rhyme_dictionary.db"
SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def normalize_word(word: str) -> str:
    """Clean word for consistent matching."""
    word = word.lower().strip()
    word = re.sub(r"[^\w'\s-]", "", word)
    return word


def get_phones_str(word: str) -> Optional[str]:
    phones = pronouncing.phones_for_word(normalize_word(word).replace(" ", ""))
    if phones:
        return phones[0]
    return None


def get_syllable_count(word: str) -> int:
    phones = pronouncing.phones_for_word(normalize_word(word).replace(" ", ""))
    if phones:
        return pronouncing.syllable_count(phones[0])
    return 0


def get_stress_pattern(word: str) -> str:
    phones = pronouncing.phones_for_word(normalize_word(word).replace(" ", ""))
    if phones:
        return pronouncing.stresses(phones[0])
    return ""


class RhymeDB:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self.conn = None
        self._ensure_db()

    def _ensure_db(self):
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            self.conn.executescript(f.read())
        self.conn.commit()

    def close(self):
        if self.conn:
            self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    # ------------------------------------------------------------------
    # Word management
    # ------------------------------------------------------------------
    def add_word(self, word: str, source: str = "manual",
                 phones: str = None, frequency: float = 0.0) -> int:
        """Insert a word if it doesn't exist. Returns word id."""
        norm = normalize_word(word)
        is_multi = 1 if " " in norm or "-" in norm else 0

        if phones is None:
            phones = get_phones_str(norm)

        syl = get_syllable_count(norm) if phones else 0
        stress = get_stress_pattern(norm) if phones else ""

        cur = self.conn.execute(
            """INSERT OR IGNORE INTO words
               (word, normalized, phones, syllable_count, stress_pattern,
                is_multi_word, frequency, source)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (word, norm, phones, syl, stress, is_multi, frequency, source)
        )
        self.conn.commit()

        if cur.lastrowid:
            return cur.lastrowid

        # already existed
        row = self.conn.execute(
            "SELECT id FROM words WHERE normalized = ?", (norm,)
        ).fetchone()
        return row["id"]

    def get_word_id(self, word: str) -> Optional[int]:
        norm = normalize_word(word)
        row = self.conn.execute(
            "SELECT id FROM words WHERE normalized = ?", (norm,)
        ).fetchone()
        return row["id"] if row else None

    def get_word(self, word: str) -> Optional[Dict]:
        norm = normalize_word(word)
        row = self.conn.execute(
            "SELECT * FROM words WHERE normalized = ?", (norm,)
        ).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------------
    # Rhyme management
    # ------------------------------------------------------------------
    def add_rhyme(self, word: str, rhyme_word: str,
                  rhyme_type: str = "perfect",
                  strength: float = 1.0,
                  syllables_matched: int = None,
                  source: str = "manual") -> bool:
        """Add a rhyme relationship (both directions optional)."""
        wid = self.add_word(word, source=source)
        rid = self.add_word(rhyme_word, source=source)

        if syllables_matched is None:
            syllables_matched = 1

        try:
            self.conn.execute(
                """INSERT OR IGNORE INTO rhymes
                   (word_id, rhyme_word_id, rhyme_type, strength,
                    syllables_matched, source)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (wid, rid, rhyme_type, strength, syllables_matched, source)
            )
            self.conn.commit()
            return True
        except Exception:
            return False

    def get_rhymes(self, word: str,
                   rhyme_types: List[str] = None,
                   min_strength: float = 0.0,
                   limit: int = 50) -> List[Dict]:
        """
        Return list of rhymes for a word.
        Each item: {word, rhyme_type, strength, syllables_matched, phones, ...}
        """
        wid = self.get_word_id(word)
        if not wid:
            return []

        query = """
            SELECT w.word, w.phones, w.syllable_count, w.stress_pattern,
                   r.rhyme_type, r.strength, r.syllables_matched, r.source
            FROM rhymes r
            JOIN words w ON w.id = r.rhyme_word_id
            WHERE r.word_id = ? AND r.strength >= ?
        """
        params = [wid, min_strength]

        if rhyme_types:
            placeholders = ",".join("?" * len(rhyme_types))
            query += f" AND r.rhyme_type IN ({placeholders})"
            params.extend(rhyme_types)

        query += " ORDER BY r.strength DESC, r.syllables_matched DESC LIMIT ?"
        params.append(limit)

        rows = self.conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def count_words(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]

    def count_rhymes(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM rhymes").fetchone()[0]

    def stats(self) -> Dict:
        return {
            "words": self.count_words(),
            "rhymes": self.count_rhymes(),
            "perfect": self.conn.execute(
                "SELECT COUNT(*) FROM rhymes WHERE rhyme_type='perfect'"
            ).fetchone()[0],
            "slant": self.conn.execute(
                "SELECT COUNT(*) FROM rhymes WHERE rhyme_type='slant'"
            ).fetchone()[0],
            "multi": self.conn.execute(
                "SELECT COUNT(*) FROM rhymes WHERE rhyme_type='multi'"
            ).fetchone()[0],
        }


if __name__ == "__main__":
    with RhymeDB() as db:
        print("Database ready.")
        print("Current stats:", db.stats())
