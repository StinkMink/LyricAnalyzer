#!/usr/bin/env python3
"""
Lyrics → Seeds Extractor + Datamuse Population GUI
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pathlib import Path
import re
from collections import Counter
import threading
import time
import requests

# ---------------------------------------------------------------------------
# Stop words & cleaning (same as before)
# ---------------------------------------------------------------------------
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
    text = re.sub(r"\[.*?\]", " ", text)
    text = re.sub(r"\(.*?\)", " ", text)
    text = re.sub(r"\d{1,2}:\d{2}(?::\d{2})?", " ", text)
    return text

def extract_words(text: str, min_length: int = 3) -> list:
    text = clean_text(text).lower()
    words = re.findall(r"[a-z]+(?:['-][a-z]+)*", text)
    return [w for w in words if len(w) >= min_length and w not in STOP_WORDS]

def normalize_word(word: str) -> str:
    word = word.lower().strip()
    word = re.sub(r"[^\w'\s-]", "", word)
    return word

# ---------------------------------------------------------------------------
# Datamuse helpers (lightweight version of populate script)
# ---------------------------------------------------------------------------
DATAMUSE_URL = "https://api.datamuse.com/words"
USER_AGENT = "LyricAnalyzer/1.0 (https://github.com/StinkMink/LyricAnalyzer)"
DELAY = 0.35

def fetch_rhymes(word: str, max_results: int = 40) -> list:
    params = {"rel_rhy": word, "max": max_results, "md": "sp"}
    try:
        r = requests.get(DATAMUSE_URL, params=params,
                         headers={"User-Agent": USER_AGENT}, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return []

def fetch_near_rhymes(word: str, max_results: int = 25) -> list:
    params = {"rel_nry": word, "max": max_results}
    try:
        r = requests.get(DATAMUSE_URL, params=params,
                         headers={"User-Agent": USER_AGENT}, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception:
        return []

# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------
class LyricsToSeedsApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Lyrics → Seeds + Datamuse Population")
        self.geometry("820x700")
        self.minsize(740, 600)

        self.selected_files = []
        self.last_seeds_file = None
        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self, padding=12)
        main.pack(fill="both", expand=True)

        # ===== File selection =====
        file_frame = ttk.LabelFrame(main, text="1. Lyrics Files", padding=8)
        file_frame.pack(fill="x", pady=(0, 8))

        btn_row = ttk.Frame(file_frame)
        btn_row.pack(fill="x")

        ttk.Button(btn_row, text="Add Files…", command=self.add_files).pack(side="left", padx=(0, 6))
        ttk.Button(btn_row, text="Add All .txt in Folder", command=self.add_folder_txt).pack(side="left", padx=(0, 6))
        ttk.Button(btn_row, text="Clear List", command=self.clear_files).pack(side="left")

        self.files_list = tk.Listbox(file_frame, height=5, selectmode="extended")
        self.files_list.pack(fill="x", pady=(8, 0))

        # ===== Extraction options =====
        opts = ttk.LabelFrame(main, text="2. Seed Extraction Options", padding=8)
        opts.pack(fill="x", pady=(0, 8))

        row1 = ttk.Frame(opts)
        row1.pack(fill="x", pady=2)

        ttk.Label(row1, text="Min word length:").pack(side="left")
        self.min_length = tk.IntVar(value=4)
        ttk.Spinbox(row1, from_=2, to=12, width=5, textvariable=self.min_length).pack(side="left", padx=(6, 18))

        ttk.Label(row1, text="Min frequency:").pack(side="left")
        self.min_count = tk.IntVar(value=1)
        ttk.Spinbox(row1, from_=1, to=20, width=5, textvariable=self.min_count).pack(side="left", padx=(6, 18))

        ttk.Label(row1, text="Keep top N (0 = all):").pack(side="left")
        self.top_n = tk.IntVar(value=300)
        ttk.Spinbox(row1, from_=0, to=5000, width=6, textvariable=self.top_n).pack(side="left", padx=(6, 0))

        row2 = ttk.Frame(opts)
        row2.pack(fill="x", pady=(8, 0))

        ttk.Label(row2, text="Output seeds file:").pack(side="left")
        self.output_var = tk.StringVar(value="seeds.txt")
        ttk.Entry(row2, textvariable=self.output_var, width=28).pack(side="left", padx=(6, 8))
        ttk.Button(row2, text="Browse…", command=self.browse_output).pack(side="left")

        # ===== Action buttons =====
        action_frame = ttk.Frame(main)
        action_frame.pack(fill="x", pady=(0, 8))

        ttk.Button(action_frame, text="Extract Seed Words", command=self.run_extract).pack(side="left", padx=(0, 10))
        ttk.Button(action_frame, text="Populate Database from Seeds", command=self.run_populate).pack(side="left", padx=(0, 10))
        ttk.Button(action_frame, text="Extract + Populate", command=self.run_both).pack(side="left")

        # ===== Population options =====
        pop_opts = ttk.LabelFrame(main, text="3. Datamuse Population Options", padding=8)
        pop_opts.pack(fill="x", pady=(0, 8))

        prow = ttk.Frame(pop_opts)
        prow.pack(fill="x")

        ttk.Label(prow, text="Max perfect rhymes per word:").pack(side="left")
        self.max_perfect = tk.IntVar(value=40)
        ttk.Spinbox(prow, from_=5, to=100, width=5, textvariable=self.max_perfect).pack(side="left", padx=(6, 18))

        ttk.Label(prow, text="Max slant rhymes per word:").pack(side="left")
        self.max_near = tk.IntVar(value=25)
        ttk.Spinbox(prow, from_=5, to=80, width=5, textvariable=self.max_near).pack(side="left", padx=(6, 0))

        # ===== Log =====
        log_frame = ttk.LabelFrame(main, text="Log", padding=6)
        log_frame.pack(fill="both", expand=True)

        self.log = scrolledtext.ScrolledText(log_frame, height=14, wrap="word", font=("Consolas", 10))
        self.log.pack(fill="both", expand=True)

        self.status = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w", padding=4).pack(fill="x", side="bottom")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def log_msg(self, msg: str):
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.update_idletasks()

    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="Select lyrics files",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        for p in paths:
            if p not in self.selected_files:
                self.selected_files.append(p)
                self.files_list.insert("end", Path(p).name)

    def add_folder_txt(self):
        folder = filedialog.askdirectory(title="Select folder containing .txt lyrics")
        if not folder:
            return
        folder = Path(folder)
        added = 0
        for p in sorted(folder.glob("*.txt")):
            path_str = str(p)
            if path_str not in self.selected_files:
                self.selected_files.append(path_str)
                self.files_list.insert("end", p.name)
                added += 1
        self.status.set(f"Added {added} .txt files from folder")

    def clear_files(self):
        self.selected_files.clear()
        self.files_list.delete(0, "end")
        self.status.set("File list cleared")

    def browse_output(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile=self.output_var.get()
        )
        if path:
            self.output_var.set(path)

    # ------------------------------------------------------------------
    # Extract
    # ------------------------------------------------------------------
    def run_extract(self):
        if not self.selected_files:
            messagebox.showwarning("No files", "Please add at least one lyrics file.")
            return

        self.log.delete("1.0", "end")
        self.status.set("Extracting seeds…")

        def worker():
            try:
                min_len = self.min_length.get()
                min_cnt = self.min_count.get()
                top = self.top_n.get()
                output = self.output_var.get().strip() or "seeds.txt"

                counter = Counter()

                for file_path in self.selected_files:
                    path = Path(file_path)
                    if not path.exists():
                        self.after(0, lambda p=path: self.log_msg(f"Skipping missing: {p}"))
                        continue
                    text = path.read_text(encoding="utf-8", errors="ignore")
                    words = extract_words(text, min_length=min_len)
                    counter.update(words)
                    self.after(0, lambda p=path.name, n=len(words):
                               self.log_msg(f"Processed {p}: {n} candidates"))

                filtered = {w: c for w, c in counter.items() if c >= min_cnt}
                sorted_words = sorted(filtered.items(), key=lambda x: (-x[1], x[0]))

                if top > 0:
                    sorted_words = sorted_words[:top]

                seeds = [w for w, _ in sorted_words]

                Path(output).write_text("\n".join(seeds) + "\n", encoding="utf-8")
                self.last_seeds_file = output

                self.after(0, lambda: self.log_msg(f"\nWrote {len(seeds)} seed words → {output}"))
                self.after(0, lambda: self.log_msg("\nTop 15 by frequency:"))
                for word, count in sorted_words[:15]:
                    self.after(0, lambda w=word, c=count: self.log_msg(f"  {c:3d}  {w}"))

                self.after(0, lambda: self.status.set(f"Extraction done – {len(seeds)} seeds"))
                self.after(0, lambda: messagebox.showinfo(
                    "Extraction finished",
                    f"Extracted {len(seeds)} seed words.\nSaved to:\n{output}"
                ))

            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error", str(e)))
                self.after(0, lambda: self.status.set("Extraction failed"))

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Populate
    # ------------------------------------------------------------------
    def run_populate(self):
        seeds_file = self.last_seeds_file or self.output_var.get().strip() or "seeds.txt"
        seeds_path = Path(seeds_file)

        if not seeds_path.exists():
            messagebox.showwarning(
                "No seeds file",
                f"Could not find '{seeds_file}'.\nRun Extract first or choose an existing seeds file."
            )
            return

        # Confirm
        if not messagebox.askyesno(
            "Populate Database",
            f"Populate the rhyme database using seeds from:\n{seeds_path}\n\n"
            "This will make many requests to Datamuse and may take a while.\nContinue?"
        ):
            return

        self.log.delete("1.0", "end")
        self.status.set("Populating database…")

        def worker():
            try:
                from rhyme_db import RhymeDB   # local import

                seeds = [normalize_word(w) for w in seeds_path.read_text(encoding="utf-8").splitlines()]
                seeds = [w for w in seeds if w]
                # dedupe while preserving order
                seen = set()
                unique = []
                for w in seeds:
                    if w not in seen:
                        seen.add(w)
                        unique.append(w)

                max_p = self.max_perfect.get()
                max_n = self.max_near.get()

                with RhymeDB() as db:
                    before = db.stats()
                    self.after(0, lambda: self.log_msg(f"Before: {before}"))
                    self.after(0, lambda: self.log_msg(f"Processing {len(unique)} seed words…\n"))

                    for i, word in enumerate(unique, 1):
                        self.after(0, lambda i=i, w=word, t=len(unique):
                                   self.log_msg(f"[{i}/{t}] {w}"))
                        self.after(0, lambda i=i, t=len(unique):
                                   self.status.set(f"Populating… {i}/{t}"))

                        # Perfect
                        results = fetch_rhymes(word, max_p)
                        for item in results:
                            rhyme = item.get("word", "").strip()
                            if not rhyme or rhyme == word:
                                continue
                            score = item.get("score", 100) / 1000.0
                            score = min(max(score, 0.3), 1.0)
                            db.add_rhyme(word, rhyme, rhyme_type="perfect",
                                         strength=score, source="datamuse")

                        time.sleep(DELAY)

                        # Slant
                        near = fetch_near_rhymes(word, max_n)
                        for item in near:
                            rhyme = item.get("word", "").strip()
                            if not rhyme or rhyme == word:
                                continue
                            score = item.get("score", 50) / 1000.0
                            score = min(max(score, 0.2), 0.85)
                            db.add_rhyme(word, rhyme, rhyme_type="slant",
                                         strength=score, source="datamuse")

                        time.sleep(DELAY)

                    after = db.stats()
                    self.after(0, lambda: self.log_msg(f"\nAfter: {after}"))
                    added_w = after["words"] - before["words"]
                    added_r = after["rhymes"] - before["rhymes"]
                    self.after(0, lambda: self.log_msg(
                        f"Added roughly {added_w} words and {added_r} rhyme links."
                    ))
                    self.after(0, lambda: self.status.set("Population finished"))
                    self.after(0, lambda: messagebox.showinfo(
                        "Population finished",
                        f"Added ~{added_w} words and ~{added_r} rhyme links.\n\nCurrent totals:\n{after}"
                    ))

            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error", str(e)))
                self.after(0, lambda: self.status.set("Population failed"))

        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Combined
    # ------------------------------------------------------------------
    def run_both(self):
        if not self.selected_files:
            messagebox.showwarning("No files", "Please add at least one lyrics file.")
            return

        # We just chain extract then populate by calling extract and
        # letting the user click Populate, or we can do a simple sequential version.
        # For simplicity and reliability we run extract first, then ask to populate.

        def after_extract():
            # small delay so the extract messagebox can close
            self.after(400, self.run_populate)

        # Temporarily override the success messagebox of extract so we can chain
        original_extract = self.run_extract

        def chained_extract():
            if not self.selected_files:
                messagebox.showwarning("No files", "Please add at least one lyrics file.")
                return

            self.log.delete("1.0", "end")
            self.status.set("Extracting seeds…")

            def worker():
                try:
                    min_len = self.min_length.get()
                    min_cnt = self.min_count.get()
                    top = self.top_n.get()
                    output = self.output_var.get().strip() or "seeds.txt"

                    counter = Counter()
                    for file_path in self.selected_files:
                        path = Path(file_path)
                        if not path.exists():
                            continue
                        text = path.read_text(encoding="utf-8", errors="ignore")
                        words = extract_words(text, min_length=min_len)
                        counter.update(words)
                        self.after(0, lambda p=path.name, n=len(words):
                                   self.log_msg(f"Processed {p}: {n} candidates"))

                    filtered = {w: c for w, c in counter.items() if c >= min_cnt}
                    sorted_words = sorted(filtered.items(), key=lambda x: (-x[1], x[0]))
                    if top > 0:
                        sorted_words = sorted_words[:top]

                    seeds = [w for w, _ in sorted_words]
                    Path(output).write_text("\n".join(seeds) + "\n", encoding="utf-8")
                    self.last_seeds_file = output

                    self.after(0, lambda: self.log_msg(f"\nWrote {len(seeds)} seed words → {output}"))
                    self.after(0, lambda: self.status.set(f"Extraction done – {len(seeds)} seeds"))

                    # Now automatically start population
                    self.after(300, self.run_populate)

                except Exception as e:
                    self.after(0, lambda: messagebox.showerror("Error", str(e)))
                    self.after(0, lambda: self.status.set("Failed"))

            threading.Thread(target=worker, daemon=True).start()

        chained_extract()


if __name__ == "__main__":
    app = LyricsToSeedsApp()
    app.mainloop()
