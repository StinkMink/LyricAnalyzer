-- LyricAnalyzer Rhyme Dictionary Schema
-- SQLite

-- Core word table
CREATE TABLE IF NOT EXISTS words (
    id              INTEGER PRIMARY KEY,
    word            TEXT NOT NULL UNIQUE COLLATE NOCASE,
    normalized      TEXT NOT NULL,
    phones          TEXT,
    syllable_count  INTEGER,
    stress_pattern  TEXT,
    is_multi_word   BOOLEAN DEFAULT 0,
    frequency       REAL DEFAULT 0,
    source          TEXT,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Rhyme relationships
CREATE TABLE IF NOT EXISTS rhymes (
    id                INTEGER PRIMARY KEY,
    word_id           INTEGER NOT NULL,
    rhyme_word_id     INTEGER NOT NULL,
    rhyme_type        TEXT NOT NULL,          -- 'perfect', 'slant', 'multi', 'assonance'
    strength          REAL DEFAULT 1.0,       -- 0.0 to 1.0
    syllables_matched INTEGER,
    source            TEXT,
    FOREIGN KEY (word_id) REFERENCES words(id),
    FOREIGN KEY (rhyme_word_id) REFERENCES words(id),
    UNIQUE(word_id, rhyme_word_id, rhyme_type)
);

-- Indexes for fast lookups
CREATE INDEX IF NOT EXISTS idx_words_normalized ON words(normalized);
CREATE INDEX IF NOT EXISTS idx_words_phones ON words(phones);
CREATE INDEX IF NOT EXISTS idx_rhymes_word ON rhymes(word_id);
CREATE INDEX IF NOT EXISTS idx_rhymes_type ON rhymes(rhyme_type);
CREATE INDEX IF NOT EXISTS idx_rhymes_strength ON rhymes(strength DESC);
