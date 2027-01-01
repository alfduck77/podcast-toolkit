"""Read an episode's script. Two formats work: text (YYYY-MM-DD.md) and JSON (YYYY-MM-DD.json).

Text scripts use "# title", "## section" and "### story" headings, with source links on their own line.
An optional YYYY-MM-DD.txt holds the summary, .title a title and .corrections any corrections.
JSON scripts hold title, summary, intro, stories (title, narration, sources) and outro.
"""
import json
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .show import EPISODE

LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
SOURCE_LINE = re.compile(r"(?:\*{0,2}(?:Sources?|Links?):?\*{0,2}\s*)?(?:\[[^\]]+\]\([^)]+\)\s*[|,·]?\s*)+")
TABLE_LABELS = {"w-l-t": "record", "w-l": "record", "pct": None, "pt diff": "point differential",
                "div": "division record", "record": "record", "seed": "seed"}


@dataclass
class Episode:
    name: str
    title: str
    summary: str
    spoken: list                 # (pause before it, text) for each paragraph
    sections: list               # (heading, [(story, [(label, link)])]) for the show notes
    corrections: list = field(default_factory=list)
    minutes: int | None = None   # a target length for this episode only


def names(show):
    """Every episode with a script, newest first."""
    found = {f.stem for f in (show.folder / "episodes").iterdir()
             if f.suffix in (".md", ".json") and EPISODE.fullmatch(f.stem)}
    return sorted(found, key=show.published, reverse=True)


def read(show, name):
    def text(suffix):
        file = show.folder / "episodes" / (name + suffix)
        return file.read_text(encoding="utf-8").strip() if file.exists() else ""
    show.published(name)  # checks the name
    if text(".json"):
        episode = from_json(name, json.loads(text(".json")))
    elif text(".md"):
        episode = from_text(show, name, text(".md"), text(".txt"), text(".title"))
    else:
        raise FileNotFoundError(f"There is no script for {name}.")
    episode.corrections = [p.strip() for p in re.split(r"\n\s*\n", text(".corrections")) if p.strip()]
    return episode


def from_json(name, data):
    for key in ("title", "summary", "intro", "outro"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"The script has no {key}.")
    if not data.get("stories"):
        raise ValueError("The script has no stories.")
    stories, spoken, titles = [], [], set()

    def add(block, pause):
        for paragraph in re.split(r"\n+", block):
            if paragraph.strip():
                spoken.append((pause, paragraph.strip()))
                pause = ""
    add(data["intro"], "")
    for story in data["stories"]:
        title = story["title"].strip()
        if not title or title.casefold() in titles:
            raise ValueError(f"Story titles must be filled in and different: {title!r}")
        titles.add(title.casefold())
        if not story["narration"].strip() or not story["sources"]:
            raise ValueError(f"Add narration and sources to {title!r}.")
        links = [(source["label"].strip(), source["url"]) for source in story["sources"]]
        for label, link in links:
            parts = urlsplit(link)
            if not label or parts.scheme != "https" or not parts.hostname or parts.username:
                raise ValueError(f"{title!r} has a source that isn't a public https link: {link}")
        add(story["narration"], "story")
        stories.append((title, links))
    add(data["outro"], "story")
    minutes = data.get("target_minutes")
    if minutes is not None and (type(minutes) is not int or not 1 <= minutes <= 120):
        raise ValueError("target_minutes must be a whole number of minutes.")
    return Episode(name, data["title"], data["summary"], spoken, [("", stories)], minutes=minutes)


def from_text(show, name, text, summary, title):
    spoken, sections, table = [], [], None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("|"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if table is None:
                table = cells
            elif not all(re.fullmatch(r":?-+:?", cell) for cell in cells) and table[0].lower() != "index":
                spoken.append(("", table_row(table, cells)))  # the prose already covers market index tables
            continue
        table = None
        if sections and sections[-1][1] and not line.startswith("#"):
            links = sections[-1][1][-1][1]
            links += [link for link in LINK.findall(line) if link not in links]
        if not line or line == "---" or SOURCE_LINE.fullmatch(line):
            continue
        if line.startswith("### "):
            heading = line[4:].strip().rstrip(":")
            if not sections:
                sections.append(("", []))
            sections[-1][1].append((heading, []))
            spoken.append(("story", sentence(heading)))
        elif line.startswith("## "):
            heading = re.sub(r"^\d+\.\s*", "", line[3:]).strip()
            sections.append((heading, []))
            spoken.append(("section", sentence(heading.replace("&", "and"))))
        elif line.startswith("# "):
            spoken.append(("", show.fill(show.opening, name) or sentence(line[2:].strip())))
        else:
            plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
            spoken.append(("", re.sub(r"[*_`]", "", plain)))
    if show.closing and (not spoken or not spoken[-1][1].endswith(show.closing)):
        spoken.append(("", show.closing))
    if not summary:
        paragraphs = (p.strip() for p in re.split(r"\n\s*\n", text))
        summary = next((p for p in paragraphs if p and not p.startswith(("#", "|", "---"))), "")
    return Episode(name, title or show.fill(show.episode_title, name), summary, spoken, sections)


def sentence(heading):
    return heading if heading.endswith((".", "?", "!")) else heading + "."


def table_row(header, cells):
    """Read one row of a table as a sentence: "Denver, record 11 and 4, division record 4 and 1." """
    parts = [cells[0]]
    for head, cell in zip(header[1:], cells[1:]):
        label = TABLE_LABELS.get(head.lower(), head)
        if label is None or not cell:
            continue
        cell = re.sub(r"^(\d+)-(\d+)-0$", r"\1 and \2", cell)
        cell = re.sub(r"^(\d+)-(\d+)-(\d+)$", r"\1 and \2 and \3 ties", cell)
        cell = re.sub(r"^(\d+)-(\d+)$", r"\1 and \2", cell)
        cell = re.sub(r"^\+(\d)", r"plus \1", cell)
        cell = re.sub(r"^-(\d)", r"minus \1", cell)
        parts.append(f"{label} {cell}")
    return ", ".join(parts) + "."
