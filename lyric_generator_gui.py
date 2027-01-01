#!/usr/bin/env python3
"""
Lyric Generator & Advanced Rhyme Analyzer (GUI) v1.8

- Internal + end rhyme coloring
- Smarter generator (rhyme-aware)
- Rhyme Lookup tab (Datamuse DB + phonetic)
- Polish / cleanup
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import requests
import re
import json
import time
import threading
import random
from collections import defaultdict
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Set
import pronouncing
from string import ascii_uppercase

# ---------------------------------------------------------------------------
# RhymeDB import
# ---------------------------------------------------------------------------
try:
    from rhyme_db.rhyme_db import RhymeDB
    HAS_RHYME_DB = True
except ImportError:
    HAS_RHYME_DB = False
    RhymeDB = None

USER_AGENT = "LyricGeneratorGUI/1.8 (https://github.com/StinkMink/LyricAnalyzer)"
BASE_URL = "https://lrclib.net"
HEADERS = {"User-Agent": USER_AGENT, "Accept": "application/json"}
REQUEST_DELAY = 0.4

RHYME_COLORS = [
    "#ff79c6",  # pink
    "#8be9fd",  # cyan
    "#50fa7b",  # green
    "#f1fa8c",  # yellow
    "#ffb86c",  # orange
    "#bd93f9",  # purple
    "#ff5555",  # red
    "#f8f8f2",  # white
    "#ff79c6",
    "#8be9fd",
    "#50fa7b",
    "#f1fa8c",
]

VOWEL_FAMILIES = {
    "IY": "high_front", "IH": "high_front",
    "EY": "mid_front", "EH": "mid_front", "AE": "mid_front",
    "UW": "high_back", "UH": "high_back",
    "OW": "mid_back", "AO": "mid_back", "AA": "mid_back",
    "AH": "central", "ER": "central", "AW": "central", "AY": "central", "OY": "central",
}

CONSONANT_CLASSES = {
    "P": "stop", "B": "stop", "T": "stop", "D": "stop", "K": "stop", "G": "stop",
    "F": "fric", "V": "fric", "TH": "fric", "DH": "fric", "S": "fric", "Z": "fric",
    "SH": "fric", "ZH": "fric", "CH": "affric", "JH": "affric",
    "M": "nasal", "N": "nasal", "NG": "nasal",
    "L": "liquid", "R": "liquid", "W": "glide", "Y": "glide",
}

def get_phones(word: str) -> Optional[List[str]]:
    word = re.sub(r"[^\w']", "", word.lower())
    if not word:
        return None
    phones_list = pronouncing.phones_for_word(word)
    if not phones_list:
        return None
    return phones_list[0].split()

def get_vowel_nucleus(phones: List[str]) -> Optional[str]:
    for p in reversed(phones):
        if p[-1].isdigit():
            return p[:-1]
    return None

def rhyming_tail(phones: List[str], syllables: int = 1) -> str:
    if not phones:
        return ""
    stress_pos = [i for i, p in enumerate(phones) if p[-1] in "12"]
    if not stress_pos:
        for i in range(len(phones) - 1, -1, -1):
            if phones[i][-1].isdigit():
                stress_pos = [i]
                break
    if not stress_pos:
        return " ".join(phones[-3:])
    start = stress_pos[-min(syllables, len(stress_pos))]
    return " ".join(phones[start:])

def get_coda(phones: List[str]) -> List[str]:
    return [p for p in phones if not p[-1].isdigit()]

def coda_similar(coda_a: List[str], coda_b: List[str]) -> bool:
    if not coda_a or not coda_b:
        return False
    if coda_a[-1] == coda_b[-1]:
        return True
    ca = CONSONANT_CLASSES.get(coda_a[-1], coda_a[-1])
    cb = CONSONANT_CLASSES.get(coda_b[-1], coda_b[-1])
    return ca == cb

def is_expansive_slant(tail_a: str, tail_b: str) -> bool:
    if not tail_a or not tail_b:
        return False
    pa = tail_a.split()
    pb = tail_b.split()
    va = get_vowel_nucleus(pa)
    vb = get_vowel_nucleus(pb)
    if not va or not vb:
        return False
    if va == vb:
        return True
    if VOWEL_FAMILIES.get(va) == VOWEL_FAMILIES.get(vb):
        if coda_similar(get_coda(pa), get_coda(pb)):
            return True
    return False

def phones_rhyme(phones_a: List[str], phones_b: List[str]) -> bool:
    if not phones_a or not phones_b:
        return False
    t1a = rhyming_tail(phones_a, 1)
    t1b = rhyming_tail(phones_b, 1)
    t2a = rhyming_tail(phones_a, 2)
    t2b = rhyming_tail(phones_b, 2)
    if t1a and t1a == t1b:
        return True
    return is_expansive_slant(t1a, t1b) or is_expansive_slant(t2a, t2b) or is_expansive_slant(t1a, t2b)

def _next_scheme_letter(n: int) -> str:
    if n < 26:
        return ascii_uppercase[n]
    result = ""
    while n >= 0:
        result = ascii_uppercase[n % 26] + result
        n = n // 26 - 1
    return result


def analyze_rhymes(lines: List[str], rhyme_db: Optional["RhymeDB"] = None) -> Dict:
    """
    End-rhyme families + internal rhyme expansion.
    Words that match a family (phonetically or via DB) get the same color,
    even if they are not the final word of the line.
    """
    tokenized = []
    for line in lines:
        words = re.findall(r"\b[\w']+\b", line)
        tokenized.append([(w, get_phones(w)) for w in words])

    # End-of-line candidates
    end_candidates = []
    for line_idx, tokens in enumerate(tokenized):
        if not tokens:
            continue
        word, phones = tokens[-1]
        if not phones:
            continue
        tail1 = rhyming_tail(phones, 1)
        tail2 = rhyming_tail(phones, 2)
        end_candidates.append({
            "line": line_idx,
            "word": word,
            "tail1": tail1,
            "tail2": tail2,
            "phones": phones,
        })

    # DB cache for end words
    db_rhyme_map: Dict[str, Set[str]] = {}
    if rhyme_db is not None:
        for c in end_candidates:
            w = c["word"].lower()
            if w in db_rhyme_map:
                continue
            try:
                hits = rhyme_db.get_rhymes(w, limit=80)
                db_rhyme_map[w] = {h["word"].lower() for h in hits}
            except Exception:
                db_rhyme_map[w] = set()

    def db_says_rhyme(w1: str, w2: str) -> bool:
        a, b = w1.lower(), w2.lower()
        return b in db_rhyme_map.get(a, set()) or a in db_rhyme_map.get(b, set())

    # Perfect groups
    perfect_groups = defaultdict(list)
    for c in end_candidates:
        if c["tail1"]:
            perfect_groups[c["tail1"]].append(c)

    families = {}
    family_id = 0
    used_lines = set()

    for tail, items in perfect_groups.items():
        if len(items) < 2:
            continue
        key = f"P{family_id}"
        families[key] = {
            "type": "perfect",
            "tail": tail,
            "words": sorted(set(i["word"] for i in items)),
            "lines": [i["line"] for i in items],
            "color_idx": family_id % len(RHYME_COLORS),
            "source": "phonetic",
            "rep_phones": items[0]["phones"],
        }
        for i in items:
            used_lines.add(i["line"])
        family_id += 1

    remaining = [c for c in end_candidates if c["line"] not in used_lines]

    # Slant / DB clusters
    slant_clusters = []
    assigned = set()
    for i, a in enumerate(remaining):
        if a["line"] in assigned:
            continue
        cluster = [a]
        assigned.add(a["line"])
        for b in remaining[i + 1:]:
            if b["line"] in assigned:
                continue
            phonetic_match = (
                is_expansive_slant(a["tail1"], b["tail1"]) or
                is_expansive_slant(a["tail2"], b["tail2"]) or
                is_expansive_slant(a["tail1"], b["tail2"])
            )
            db_match = db_says_rhyme(a["word"], b["word"])
            if phonetic_match or db_match:
                cluster.append(b)
                assigned.add(b["line"])
        if len(cluster) >= 2:
            slant_clusters.append(cluster)

    for cluster in slant_clusters:
        has_db = any(db_says_rhyme(cluster[0]["word"], c["word"]) for c in cluster[1:])
        key = f"S{family_id}"
        families[key] = {
            "type": "slant",
            "tail": " ~ ".join(sorted(set(c["tail1"] for c in cluster if c["tail1"]))),
            "words": sorted(set(c["word"] for c in cluster)),
            "lines": [c["line"] for c in cluster],
            "color_idx": family_id % len(RHYME_COLORS),
            "source": "db+phonetic" if has_db else "phonetic",
            "rep_phones": cluster[0]["phones"],
        }
        family_id += 1

    # ---- Internal / non-end expansion ----
    # Any word in the song whose phones rhyme with a family representative
    # gets the same color. This catches internal rhymes.
    word_color: Dict[str, int] = {}
    for key, fam in families.items():
        color_idx = fam["color_idx"]
        for w in fam["words"]:
            word_color[w.lower()] = color_idx

    # Expand: scan all tokens
    for tokens in tokenized:
        for word, phones in tokens:
            if not phones:
                continue
            lower = word.lower()
            if lower in word_color:
                continue
            for fam in families.values():
                rep = fam.get("rep_phones")
                if rep and phones_rhyme(phones, rep):
                    word_color[lower] = fam["color_idx"]
                    # also add to family words for legend
                    if word not in fam["words"]:
                        fam["words"].append(word)
                    break

    total_pairs = 0
    for f in families.values():
        n = len(f["lines"])
        total_pairs += n * (n - 1) // 2

    end_scheme = []
    letter_map = {}
    next_idx = 0
    for c in end_candidates:
        tail = c["tail1"]
        if not tail:
            end_scheme.append("X")
            continue
        if tail not in letter_map:
            letter_map[tail] = _next_scheme_letter(next_idx)
            next_idx += 1
        end_scheme.append(letter_map[tail])
    while len(end_scheme) < len(lines):
        end_scheme.append("X")

    return {
        "scheme": "".join(end_scheme),
        "families": families,
        "stats": {
            "unique_rhyme_families": len(families),
            "approx_rhyme_pairs": total_pairs,
            "perfect_families": sum(1 for f in families.values() if f["type"] == "perfect"),
            "slant_families": sum(1 for f in families.values() if f["type"] == "slant"),
            "total_lines": len(lines),
            "db_assisted": sum(1 for f in families.values() if f.get("source") == "db+phonetic"),
            "colored_words": len(word_color),
        },
        "end_scheme": end_scheme,
        "word_color": word_color,
        "tokenized": tokenized,
    }


def search_lyrics(q: str = None, track_name: str = None,
                  artist_name: str = None, album_name: str = None) -> List[Dict]:
    params = {}
    if q:
        params["q"] = q
    if track_name:
        params["track_name"] = track_name
    if artist_name:
        params["artist_name"] = artist_name
    if album_name:
        params["album_name"] = album_name
    if not params:
        return []
    r = requests.get(f"{BASE_URL}/api/search", params=params, headers=HEADERS, timeout=15)
    r.raise_for_status()
    return r.json()


def get_lyrics_by_id(lrclib_id: int) -> Optional[Dict]:
    r = requests.get(f"{BASE_URL}/api/get/{lrclib_id}", headers=HEADERS, timeout=15)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def clean_lyrics(text: str) -> List[str]:
    if not text:
        return []
    lines = []
    for line in text.splitlines():
        line = re.sub(r"^\[\d{2}:\d{2}(?:\.\d{2,3})?\]\s*", "", line).strip()
        if not line or re.match(r"^\[?(verse|chorus|bridge|outro|intro|hook).*\]?$", line, re.I):
            continue
        lines.append(line)
    return lines


def collect_artist_corpus(artist: str, max_songs: int = 12, progress_callback=None) -> List[Dict]:
    results = search_lyrics(artist_name=artist) or search_lyrics(q=artist)
    corpus = []
    seen = set()
    for item in results:
        if len(corpus) >= max_songs:
            break
        if item["id"] in seen or item.get("instrumental"):
            continue
        seen.add(item["id"])
        try:
            full = get_lyrics_by_id(item["id"])
            time.sleep(REQUEST_DELAY)
            if not full or not full.get("plainLyrics"):
                continue
            lines = clean_lyrics(full["plainLyrics"])
            if len(lines) < 4:
                continue
            analysis = analyze_rhymes(lines)
            corpus.append({
                "id": full["id"],
                "track": full["trackName"],
                "artist": full["artistName"],
                "album": full.get("albumName"),
                "lines": lines,
                "analysis": analysis,
                "plain": full["plainLyrics"],
            })
            if progress_callback:
                progress_callback(f"Added: {full['trackName']}")
        except Exception:
            continue
    return corpus


def build_generator(corpus: List[Dict], rhyme_db: Optional["RhymeDB"] = None):
    """
    Bigram generator with optional rhyme targeting.
    When generating consecutive lines, prefers ending words that rhyme
    with the previous line's ending word (via DB or phonetic).
    """
    transitions = defaultdict(list)
    end_words = []  # all end-of-line words seen in corpus

    for song in corpus:
        for line in song["lines"]:
            words = re.findall(r"\b[\w']+\b", line.lower())
            if not words:
                continue
            end_words.append(words[-1])
            for i in range(len(words) - 1):
                transitions[words[i]].append(words[i + 1])

    # Cache of known rhymes for end words
    rhyme_cache: Dict[str, Set[str]] = {}

    def get_rhyming_ends(target: str) -> Set[str]:
        t = target.lower()
        if t in rhyme_cache:
            return rhyme_cache[t]
        results = set()
        # DB
        if rhyme_db is not None:
            try:
                hits = rhyme_db.get_rhymes(t, limit=60)
                results.update(h["word"].lower() for h in hits)
            except Exception:
                pass
        # Phonetic against known end words
        target_phones = get_phones(t)
        if target_phones:
            for ew in end_words:
                ep = get_phones(ew)
                if ep and phones_rhyme(target_phones, ep):
                    results.add(ew)
        rhyme_cache[t] = results
        return results

    def generate_line(prev_end: Optional[str] = None, max_words: int = 9) -> Tuple[str, str]:
        if not transitions:
            return "Collect a larger corpus first.", ""

        # Prefer starting from a word that can lead to a rhyme if we have a target
        start = random.choice(list(transitions.keys()))
        line = [start]

        for _ in range(max_words - 1):
            nexts = transitions.get(line[-1], [])
            if not nexts:
                break

            # If we have a previous end-word, bias toward rhyming endings
            if prev_end and len(line) >= max_words - 2:
                targets = get_rhyming_ends(prev_end)
                rhyming_nexts = [w for w in nexts if w in targets]
                if rhyming_nexts:
                    line.append(random.choice(rhyming_nexts))
                    continue

            line.append(random.choice(nexts))

        text = " ".join(line).capitalize()
        return text, line[-1] if line else ""

    def generate_block(n_lines: int = 5) -> List[str]:
        results = []
        prev_end = None
        for _ in range(n_lines):
            text, end = generate_line(prev_end=prev_end)
            results.append(text)
            prev_end = end
        return results

    return generate_block


class LyricApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Lyric Generator & Advanced Rhyme Analyzer v1.8")
        self.geometry("1180x800")
        self.minsize(980, 700)

        self.corpus = []
        self.generator = None
        self._search_results = []
        self.rhyme_db = None

        self._init_rhyme_db()
        self._build_ui()
        self._apply_style()

    def _init_rhyme_db(self):
        if not HAS_RHYME_DB:
            return
        try:
            db_path = Path(__file__).parent / "rhyme_db" / "rhyme_dictionary.db"
            self.rhyme_db = RhymeDB(db_path=db_path)
            print(f"RhymeDB loaded: {self.rhyme_db.stats()}")
        except Exception as e:
            print(f"Could not open RhymeDB: {e}")
            self.rhyme_db = None

    def _apply_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        self.configure(bg="#1e1e2e")
        style.configure("TFrame", background="#1e1e2e")
        style.configure("TLabel", background="#1e1e2e", foreground="#cdd6f4")
        style.configure("TButton", padding=6)
        style.configure("Header.TLabel", font=("Segoe UI", 13, "bold"), foreground="#89b4fa")
        style.configure("TLabelframe", background="#1e1e2e", foreground="#cdd6f4")
        style.configure("TLabelframe.Label", background="#1e1e2e", foreground="#89b4fa")

    def _ensure_tags(self):
        for i, color in enumerate(RHYME_COLORS):
            tag = f"rhyme_{i}"
            self.lyrics_text.tag_configure(
                tag,
                foreground=color,
                background="#44475a",
                font=("Consolas", 11, "bold"),
            )
        self.lyrics_text.tag_configure("scheme", foreground="#6272a4", font=("Consolas", 10))
        self.lyrics_text.tag_configure("header", foreground="#8be9fd", font=("Consolas", 11, "bold"))
        self.lyrics_text.tag_configure("family_label", foreground="#6272a4", font=("Consolas", 10))

    def _build_ui(self):
        # Top search bar
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")

        ttk.Label(top, text="Search:", style="Header.TLabel").pack(side="left", padx=(0, 6))
        self.query_var = tk.StringVar()
        entry = ttk.Entry(top, textvariable=self.query_var, width=38)
        entry.pack(side="left", padx=4)
        entry.bind("<Return>", lambda e: self.do_search())
        ttk.Button(top, text="Search", command=self.do_search).pack(side="left", padx=4)

        ttk.Label(top, text="   Artist:").pack(side="left", padx=(12, 4))
        self.artist_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.artist_var, width=20).pack(side="left", padx=4)
        ttk.Button(top, text="Collect Corpus", command=self.do_collect_corpus).pack(side="left", padx=8)

        # Main area
        main = ttk.Frame(self)
        main.pack(fill="both", expand=True, padx=10, pady=5)

        left = ttk.Frame(main, width=340)
        left.pack(side="left", fill="y", padx=(0, 8))

        ttk.Label(left, text="Search Results", style="Header.TLabel").pack(anchor="w")
        self.results_list = tk.Listbox(
            left, width=44, height=30,
            bg="#282a36", fg="#f8f8f2",
            selectbackground="#bd93f9", selectforeground="#282a36",
            font=("Consolas", 10),
        )
        self.results_list.pack(fill="both", expand=True, pady=4)
        self.results_list.bind("<<ListboxSelect>>", self.on_result_select)

        right = ttk.Frame(main)
        right.pack(side="left", fill="both", expand=True)

        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill="both", expand=True)

        # ---- Tab 1: Lyrics & Analysis ----
        tab1 = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab1, text="Lyrics & Analysis")

        self.lyrics_text = scrolledtext.ScrolledText(
            tab1, wrap="word", font=("Consolas", 11),
            bg="#282a36", fg="#f8f8f2", insertbackground="#f8f8f2",
        )
        self.lyrics_text.pack(fill="both", expand=True)

        # ---- Tab 2: Corpus & Generator ----
        tab2 = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab2, text="Corpus & Generator")

        corpus_top = ttk.Frame(tab2)
        corpus_top.pack(fill="x", pady=(0, 6))
        ttk.Label(corpus_top, text="Collected songs:").pack(side="left")
        self.corpus_count_var = tk.StringVar(value="0")
        ttk.Label(corpus_top, textvariable=self.corpus_count_var, foreground="#50fa7b").pack(side="left", padx=6)
        ttk.Button(corpus_top, text="Save Corpus", command=self.save_corpus).pack(side="right", padx=4)
        ttk.Button(corpus_top, text="Clear Corpus", command=self.clear_corpus).pack(side="right", padx=4)

        self.corpus_list = tk.Listbox(
            tab2, height=8, bg="#282a36", fg="#f8f8f2",
            selectbackground="#bd93f9", font=("Consolas", 10),
        )
        self.corpus_list.pack(fill="x", pady=4)

        gen_frame = ttk.LabelFrame(tab2, text="Rhyme-Aware Generator", padding=8)
        gen_frame.pack(fill="both", expand=True, pady=8)

        gen_btn_row = ttk.Frame(gen_frame)
        gen_btn_row.pack(fill="x", pady=(0, 6))
        ttk.Button(gen_btn_row, text="Generate 5 Lines", command=self.do_generate).pack(side="left")
        ttk.Button(gen_btn_row, text="Generate 8 Lines", command=lambda: self.do_generate(8)).pack(side="left", padx=8)

        self.gen_output = scrolledtext.ScrolledText(
            gen_frame, height=14, wrap="word",
            font=("Consolas", 11), bg="#282a36", fg="#f8f8f2",
        )
        self.gen_output.pack(fill="both", expand=True, pady=4)

        # ---- Tab 3: Rhyme Lookup ----
        tab3 = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab3, text="Rhyme Lookup")

        lookup_top = ttk.Frame(tab3)
        lookup_top.pack(fill="x", pady=(0, 8))

        ttk.Label(lookup_top, text="Word:").pack(side="left")
        self.lookup_var = tk.StringVar()
        lookup_entry = ttk.Entry(lookup_top, textvariable=self.lookup_var, width=28)
        lookup_entry.pack(side="left", padx=6)
        lookup_entry.bind("<Return>", lambda e: self.do_lookup())
        ttk.Button(lookup_top, text="Find Rhymes", command=self.do_lookup).pack(side="left", padx=4)

        self.lookup_result = scrolledtext.ScrolledText(
            tab3, wrap="word", font=("Consolas", 11),
            bg="#282a36", fg="#f8f8f2", insertbackground="#f8f8f2",
        )
        self.lookup_result.pack(fill="both", expand=True)

        # Status bar
        status_frame = ttk.Frame(self)
        status_frame.pack(fill="x", side="bottom")

        self.status_var = tk.StringVar(value="Ready – v1.8")
        ttk.Label(status_frame, textvariable=self.status_var, relief="sunken",
                  anchor="w", padding=5).pack(side="left", fill="x", expand=True)

        self.db_status_var = tk.StringVar()
        self._update_db_status()
        ttk.Label(status_frame, textvariable=self.db_status_var, relief="sunken",
                  anchor="e", padding=5, foreground="#50fa7b").pack(side="right")

    def _update_db_status(self):
        if self.rhyme_db is None:
            self.db_status_var.set("RhymeDB: not loaded")
        else:
            try:
                s = self.rhyme_db.stats()
                self.db_status_var.set(f"RhymeDB: {s['words']} words · {s['rhymes']} links")
            except Exception:
                self.db_status_var.set("RhymeDB: error")

    def set_status(self, text: str):
        self.status_var.set(text)
        self.update_idletasks()

    # ------------------------------------------------------------------
    # Search / Load
    # ------------------------------------------------------------------
    def do_search(self):
        query = self.query_var.get().strip()
        artist = self.artist_var.get().strip()
        if not query and not artist:
            messagebox.showwarning("Input needed", "Enter a search query or artist name.")
            return
        self.set_status("Searching…")
        self.results_list.delete(0, tk.END)

        def worker():
            try:
                results = search_lyrics(q=query) if query else search_lyrics(artist_name=artist)
                self.after(0, lambda: self._show_results(results))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Search Error", str(e)))
                self.after(0, lambda: self.set_status("Search failed"))
        threading.Thread(target=worker, daemon=True).start()

    def _show_results(self, results):
        self._search_results = results
        self.results_list.delete(0, tk.END)
        for item in results:
            self.results_list.insert(tk.END, f"{item.get('artistName', '?')} – {item.get('trackName', '?')}")
        self.set_status(f"Found {len(results)} results")

    def on_result_select(self, event):
        sel = self.results_list.curselection()
        if not sel:
            return
        item = self._search_results[sel[0]]
        self.set_status(f"Loading {item.get('trackName')}…")

        def worker():
            try:
                full = get_lyrics_by_id(item["id"])
                self.after(0, lambda: self._display_lyrics(full))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Load Error", str(e)))
        threading.Thread(target=worker, daemon=True).start()

    def _display_lyrics(self, data):
        self.lyrics_text.delete("1.0", tk.END)
        self._ensure_tags()

        if not data or not data.get("plainLyrics"):
            self.lyrics_text.insert(tk.END, "No lyrics available.")
            self.set_status("No lyrics found")
            return

        try:
            lines = clean_lyrics(data["plainLyrics"])
            analysis = analyze_rhymes(lines, rhyme_db=self.rhyme_db)

            header = (
                f"{data['artistName']} – {data['trackName']}\n"
                f"Album: {data.get('albumName', '—')}\n\n"
                f"Rhyme scheme (end): {analysis['scheme']}\n"
                f"Stats: {analysis['stats']}\n"
                + "─" * 70 + "\n\n"
            )
            self.lyrics_text.insert(tk.END, header, "header")

            word_color = analysis.get("word_color", {})

            for i, line in enumerate(lines):
                letter = analysis["end_scheme"][i] if i < len(analysis["end_scheme"]) else "?"
                self.lyrics_text.insert(tk.END, f"{letter:>4}  ", "scheme")

                parts = re.split(r"(\b[\w']+\b)", line)
                for part in parts:
                    if not part:
                        continue
                    lower = part.lower()
                    if lower in word_color:
                        tag = f"rhyme_{word_color[lower]}"
                        self.lyrics_text.insert(tk.END, part, tag)
                    else:
                        self.lyrics_text.insert(tk.END, part)
                self.lyrics_text.insert(tk.END, "\n")

            self.lyrics_text.insert(tk.END, "\n\n── Rhyme Families ──\n", "header")
            for key, fam in analysis["families"].items():
                typ = fam["type"].upper()
                src = fam.get("source", "")
                color_idx = fam.get("color_idx", 0)
                tag = f"rhyme_{color_idx}"
                words = ", ".join(sorted(set(fam["words"]))[:16])
                if len(fam["words"]) > 16:
                    words += " …"
                label = f"[{typ}]"
                if src == "db+phonetic":
                    label = f"[{typ}+DB]"
                self.lyrics_text.insert(tk.END, f"{label} ", "family_label")
                self.lyrics_text.insert(tk.END, words + "\n", tag)

            db_note = ""
            if analysis["stats"].get("db_assisted", 0):
                db_note = f"  |  {analysis['stats']['db_assisted']} DB-assisted"
            colored = analysis["stats"].get("colored_words", 0)

            self.set_status(
                f"Loaded: {data['trackName']}  |  "
                f"{analysis['stats']['unique_rhyme_families']} families  |  "
                f"~{analysis['stats']['approx_rhyme_pairs']} pairs  |  "
                f"{colored} colored words{db_note}"
            )
            self._update_db_status()

        except Exception as e:
            import traceback
            self.lyrics_text.insert(tk.END, f"Analysis error:\n{e}\n\n{traceback.format_exc()}")
            self.set_status("Analysis failed")

    # ------------------------------------------------------------------
    # Corpus
    # ------------------------------------------------------------------
    def do_collect_corpus(self):
        artist = self.artist_var.get().strip()
        if not artist:
            messagebox.showwarning("Artist needed", "Type an artist name first.")
            return
        self.set_status(f"Collecting songs by “{artist}”…")
        self.corpus_list.delete(0, tk.END)

        def progress(msg):
            self.after(0, lambda: self.set_status(msg))

        def worker():
            try:
                corpus = collect_artist_corpus(artist, max_songs=10, progress_callback=progress)
                self.after(0, lambda: self._finish_corpus(corpus))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Corpus Error", str(e)))
                self.after(0, lambda: self.set_status("Corpus collection failed"))
        threading.Thread(target=worker, daemon=True).start()

    def _finish_corpus(self, corpus):
        self.corpus = corpus
        self.generator = build_generator(corpus, rhyme_db=self.rhyme_db)
        self.corpus_list.delete(0, tk.END)
        for song in corpus:
            self.corpus_list.insert(tk.END, f"{song['artist']} – {song['track']}")
        self.corpus_count_var.set(str(len(corpus)))
        self.set_status(f"Corpus ready: {len(corpus)} songs (rhyme-aware generator active)")

    def clear_corpus(self):
        self.corpus = []
        self.generator = None
        self.corpus_list.delete(0, tk.END)
        self.corpus_count_var.set("0")
        self.set_status("Corpus cleared")

    def save_corpus(self):
        if not self.corpus:
            messagebox.showinfo("Empty", "No corpus to save.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if not path:
            return
        data = []
        for s in self.corpus:
            data.append({
                "id": s["id"],
                "track": s["track"],
                "artist": s["artist"],
                "album": s.get("album"),
                "lines": s["lines"],
                "plain": s.get("plain"),
            })
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        self.set_status(f"Corpus saved → {path}")

    def do_generate(self, n_lines: int = 5):
        if not self.generator:
            messagebox.showinfo("No corpus", "Collect a corpus first.")
            return
        self.gen_output.delete("1.0", tk.END)
        lines = self.generator(n_lines)
        for line in lines:
            self.gen_output.insert(tk.END, line + "\n")

    # ------------------------------------------------------------------
    # Rhyme Lookup
    # ------------------------------------------------------------------
    def do_lookup(self):
        word = self.lookup_var.get().strip()
        if not word:
            messagebox.showwarning("Input needed", "Type a word to look up.")
            return

        self.lookup_result.delete("1.0", tk.END)
        self.lookup_result.insert(tk.END, f"Looking up rhymes for: {word}\n")
        self.lookup_result.insert(tk.END, "─" * 50 + "\n\n")

        # 1) Database results
        db_hits = []
        if self.rhyme_db is not None:
            try:
                db_hits = self.rhyme_db.get_rhymes(word, limit=40)
            except Exception as e:
                self.lookup_result.insert(tk.END, f"DB error: {e}\n")

        if db_hits:
            self.lookup_result.insert(tk.END, "From RhymeDB (Datamuse-backed):\n")
            perfect = [h for h in db_hits if h["rhyme_type"] == "perfect"]
            slant = [h for h in db_hits if h["rhyme_type"] == "slant"]
            other = [h for h in db_hits if h["rhyme_type"] not in ("perfect", "slant")]

            if perfect:
                self.lookup_result.insert(tk.END, "  Perfect:\n    ")
                self.lookup_result.insert(tk.END, ", ".join(h["word"] for h in perfect[:25]) + "\n")
            if slant:
                self.lookup_result.insert(tk.END, "  Near / Slant:\n    ")
                self.lookup_result.insert(tk.END, ", ".join(h["word"] for h in slant[:25]) + "\n")
            if other:
                self.lookup_result.insert(tk.END, "  Other:\n    ")
                self.lookup_result.insert(tk.END, ", ".join(h["word"] for h in other[:15]) + "\n")
            self.lookup_result.insert(tk.END, "\n")
        else:
            self.lookup_result.insert(tk.END, "No entries in RhymeDB for this word.\n\n")

        # 2) Phonetic suggestions via pronouncing
        self.lookup_result.insert(tk.END, "Phonetic (CMUdict) perfect rhymes:\n")
        try:
            phones_list = pronouncing.phones_for_word(word.lower())
            if phones_list:
                rhymes = pronouncing.rhymes(word.lower())
                if rhymes:
                    # limit and clean
                    show = sorted(set(rhymes))[:40]
                    self.lookup_result.insert(tk.END, "  " + ", ".join(show) + "\n")
                else:
                    self.lookup_result.insert(tk.END, "  (none found)\n")
            else:
                self.lookup_result.insert(tk.END, "  Word not in CMUdict.\n")
        except Exception as e:
            self.lookup_result.insert(tk.END, f"  Error: {e}\n")

        self.set_status(f"Lookup finished for “{word}”")

    def on_close(self):
        if self.rhyme_db:
            try:
                self.rhyme_db.close()
            except Exception:
                pass
        self.destroy()


if __name__ == "__main__":
    app = LyricApp()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()
