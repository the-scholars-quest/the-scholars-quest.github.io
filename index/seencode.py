import json
import os
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INDEX_DIR = os.path.join(BASE_DIR, "index")
OUT_PATH = os.path.join(INDEX_DIR, "media_data.json")

MEDIA_FILES = [
    ("books", "Books", "books.html"),
    ("movies", "Movies", "movies.html"),
    ("shows", "Shows", "shows.html"),
    ("games", "Games", "games.html"),
    ("comics", "Comics", "comics.html"),
]


class MediaTableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_tr = False
        self.in_cell = False
        self.cell_tag = None
        self.cur_row = []
        self.cur_text = []
        self.cur_title = ""
        self.headers = []
        self.rows = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs_dict = dict(attrs)
        if tag == "tr":
            self.in_tr = True
            self.cur_row = []
        elif self.in_tr and tag in ("td", "th"):
            self.in_cell = True
            self.cell_tag = tag
            self.cur_text = []
            self.cur_title = (attrs_dict.get("title") or "").strip()

    def handle_data(self, data):
        if self.in_cell:
            self.cur_text.append(data)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if self.in_cell and tag == self.cell_tag:
            text = " ".join("".join(self.cur_text).split())
            self.cur_row.append((self.cell_tag, text, self.cur_title))
            self.in_cell = False
            self.cell_tag = None
        elif tag == "tr" and self.in_tr:
            self.in_tr = False
            if not self.cur_row:
                return
            if all(c[0] == "th" for c in self.cur_row):
                if not self.headers:
                    self.headers = [c[1].lower() for c in self.cur_row]
            else:
                self.rows.append(self.cur_row)


def parse_score(raw):
    raw = raw.strip()
    if not raw or raw.lower() in ("???", "?", "n/a", "-", "tbd"):
        return None
    try:
        num = float(raw)
        return int(num) if num.is_integer() else num
    except ValueError:
        return raw


def parse_file(cat_id, filepath, start_counter):
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        html_text = f.read()

    parser = MediaTableParser()
    parser.feed(html_text)

    headers = parser.headers
    items = []
    counter = start_counter

    for row in parser.rows:
        cells = [c[1] for c in row]
        notes = [c[2] for c in row if c[2]]
        note = " | ".join(dict.fromkeys(notes))

        if not any(cells):
            continue

        name = ""
        date = ""
        score_raw = ""
        extra_parts = []

        if headers and len(headers) == len(cells):
            for h, val in zip(headers, cells):
                if not val:
                    continue
                if h in ("index", "#", "rank", "no", "no."):
                    continue
                elif any(k in h for k in ("name", "title")):
                    name = val
                elif any(k in h for k in ("date", "year", "time")):
                    date = val
                elif any(k in h for k in ("score", "rating")):
                    score_raw = val
                else:
                    extra_parts.append(val)
        else:
            # Fallback if a table has no <th> headers
            if len(cells) >= 4:
                name, date, score_raw = cells[1], cells[2], cells[3]
                extra_parts = [c for c in cells[4:] if c]
            elif len(cells) == 3:
                name, date, score_raw = cells[0], cells[1], cells[2]
            elif len(cells) == 2:
                name, score_raw = cells[0], cells[1]
            else:
                name = cells[0]

        if not name:
            continue

        counter += 1
        entry = {
            "id": f"m_{counter}",
            "c": cat_id,
            "n": name,
            "d": date,
            "s": parse_score(score_raw),
        }
        if extra_parts:
            entry["by"] = " • ".join(extra_parts)
        if note:
            entry["note"] = note
        items.append(entry)

    return items, counter


def main():
    if not os.path.isdir(INDEX_DIR):
        print("Error: Run this from the root of the-scholars-quest.github.io (next to index/).")
        sys.exit(1)

    types = [{"id": cid, "name": label} for cid, label, _ in MEDIA_FILES]
    all_items = []
    counter = 0

    for cid, label, fname in MEDIA_FILES:
        path = os.path.join(INDEX_DIR, fname)
        if not os.path.exists(path):
            print(f"Skipping missing file: {fname}")
            continue
        parsed, counter = parse_file(cid, path, counter)
        all_items.extend(parsed)
        print(f"Parsed {fname:12s} -> {len(parsed):4d} entries")

    payload = {
        "version": 1,
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "types": types,
        "items": all_items,
    }

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    size_kb = os.path.getsize(OUT_PATH) / 1024
    print(f"\nDone! Compiled {len(all_items)} total entries into {OUT_PATH} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()