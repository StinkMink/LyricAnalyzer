#!/usr/bin/env python3
"""
Simple GUI for extracting seed words from lyrics files.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pathlib import Path
import re
from collections import Counter
import threading

# Common stop words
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


class LyricsToSeedsApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Lyrics → Seeds Extractor")
        self.geometry("780x620")
        self.minsize(700, 550)

        self.selected_files = []
        self._build_ui()

    def _build_ui(self):
        main = ttk.Frame(self, padding=12)
        main.pack(fill="both", expand=True)

        # --- File selection ---
        file_frame = ttk.LabelFrame(main, text="Lyrics Files", padding=8)
        file_frame.pack(fill="x", pady=(0, 10))

        btn_row = ttk.Frame(file_frame)
        btn_row.pack(fill="x")

        ttk.Button(btn_row, text="Add Files...", command=self.add_files).pack(side="left", padx=(0, 6))
        ttk.Button(btn_row, text="Add All .txt in Folder", command=self.add_folder_txt).pack(side="left", padx=(0, 6))
        ttk.Button(btn_row, text="Clear List", command=self.clear_files).pack(side="left")

        self.files_list = tk.Listbox(file_frame, height=6, selectmode="extended")
        self.files_list.pack(fill="x", pady=(8, 0))

        # --- Options ---
        opts = ttk.LabelFrame(main, text="Options", padding=8)
        opts.pack(fill="x", pady=(0, 10))

        row1 = ttk.Frame(opts)
        row1.pack(fill="x", pady=2)

        ttk.Label(row1, text="Min word length:").pack(side="left")
        self.min_length = tk.IntVar(value=4)
        ttk.Spinbox(row1, from_=2, to=12, width=5, textvariable=self.min_length).pack(side="left", padx=(6, 20))

        ttk.Label(row1, text="Min frequency:").pack(side="left")
        self.min_count = tk.IntVar(value=1)
        ttk.Spinbox(row1, from_=1, to=20, width=5, textvariable=self.min_count).pack(side="left", padx=(6, 20))

        ttk.Label(row1, text="Keep top N (0 = all):").pack(side="left")
        self.top_n = tk.IntVar(value=300)
        ttk.Spinbox(row1, from_=0, to=5000, width=6, textvariable=self.top_n).pack(side="left", padx=(6, 0))

        row2 = ttk.Frame(opts)
        row2.pack(fill="x", pady=(8, 0))

        ttk.Label(row2, text="Output file:").pack(side="left")
        self.output_var = tk.StringVar(value="seeds.txt")
        ttk.Entry(row2, textvariable=self.output_var, width=30).pack(side="left", padx=(6, 8))
        ttk.Button(row2, text="Browse...", command=self.browse_output).pack(side="left")

        # --- Run button ---
        ttk.Button(main, text="Extract Seed Words", command=self.run_extract).pack(pady=(0, 10))

        # --- Log / results ---
        log_frame = ttk.LabelFrame(main, text="Results", padding=6)
        log_frame.pack(fill="both", expand=True)

        self.log = scrolledtext.ScrolledText(log_frame, height=14, wrap="word", font=("Consolas", 10))
        self.log.pack(fill="both", expand=True)

        self.status = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w", padding=4).pack(fill="x", side="bottom")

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

    def run_extract(self):
        if not self.selected_files:
            messagebox.showwarning("No files", "Please add at least one lyrics file.")
            return

        self.log.delete("1.0", "end")
        self.status.set("Working...")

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
                    self.after(0, lambda p=path.name, n=len(words): self.log_msg(f"Processed {p}: {n} candidates"))

                filtered = {w: c for w, c in counter.items() if c >= min_cnt}
                sorted_words = sorted(filtered.items(), key=lambda x: (-x[1], x[0]))

                if top > 0:
                    sorted_words = sorted_words[:top]

                seeds = [w for w, _ in sorted_words]

                Path(output).write_text("\n".join(seeds) + "\n", encoding="utf-8")

                self.after(0, lambda: self.log_msg(f"\nWrote {len(seeds)} seed words → {output}"))
                self.after(0, lambda: self.log_msg("\nTop 20 by frequency:"))
                for word, count in sorted_words[:20]:
                    self.after(0, lambda w=word, c=count: self.log_msg(f"  {c:3d}  {w}"))

                self.after(0, lambda: self.status.set(f"Done – {len(seeds)} seeds written"))
                self.after(0, lambda: messagebox.showinfo("Finished", f"Extracted {len(seeds)} seed words.\nSaved to:\n{output}"))

            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error", str(e)))
                self.after(0, lambda: self.status.set("Failed"))

        threading.Thread(target=worker, daemon=True).start()


if __name__ == "__main__":
    app = LyricsToSeedsApp()
    app.mainloop()
