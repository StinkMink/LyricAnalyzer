# Rhyme Database

Local SQLite rhyme dictionary for LyricAnalyzer.

## Files

- `schema.sql` – database structure
- `rhyme_db.py` – helper class (`RhymeDB`)
- `populate_from_datamuse.py` – script to fill the database using the free Datamuse API
- `rhyme_dictionary.db` – created automatically on first run

## Quick start

```bash
cd rhyme_db

# Initialize empty database
python rhyme_db.py

# Populate with common seeds + Datamuse
python populate_from_datamuse.py --common

# Or give your own words
python populate_from_datamuse.py --seed-words orange fire money love pain
```

## Using the helper in code

```python
from rhyme_db.rhyme_db import RhymeDB

with RhymeDB() as db:
    rhymes = db.get_rhymes("orange", rhyme_types=["perfect", "slant"], limit=20)
    for r in rhymes:
        print(r["word"], r["rhyme_type"], r["strength"])
```

## Notes

- Datamuse is free and does not require an API key for reasonable use.
- Be polite (the script already includes a small delay).
- You can re-run the population script safely – it uses `INSERT OR IGNORE`.
