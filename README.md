# LyricAnalyzer

GUI tool to download song lyrics from [lrclib.net](https://lrclib.net/), analyze rhyme structure (with expansive but controlled slant-rhyme support), collect artist corpora, and generate simple style-mimicking lines.

## Features

- Search and download lyrics via the public LRCLIB API
- End-rhyme scheme detection (A/B/C… style)
- Perfect + expansive slant rhyme families (vowel families + coda matching)
- Multi-syllable tails considered
- Realistic pair counts (no combinatorial explosion)
- Collect multi-song corpora for an artist
- Simple Markov-style line generator from the corpus
- Save/load corpus as JSON

## Requirements

```bash
pip install requests pronouncing
```

(`tkinter` is included with standard Python)

## Run

```bash
python lyric_generator_gui.py
```

## Notes

- Always identify your client with a proper User-Agent (already set).
- Be polite with the free LRCLIB API (built-in delay between requests).
- Rhyme analysis is English-centric (CMU Pronouncing Dictionary).
- The generator is intentionally simple — a starting point for more advanced style transfer.

## License

MIT (or whatever you prefer — feel free to change).
