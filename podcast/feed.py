"""Build a show's website: the podcast feed, its audio files and show notes.

Audio lives only on the show's website, never in a repository. Published episodes are downloaded from
there and used again, so they are never recorded twice or changed. Show notes come from the scripts.
"""
import html
import json
import shutil
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from . import script

ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
ATOM = "{http://www.w3.org/2005/Atom}"
ET.register_namespace("itunes", ITUNES[1:-1])
ET.register_namespace("atom", ATOM[1:-1])


def fetch(address):
    """Download an address, trying again after a dropped connection. Returns None if nothing is there."""
    for attempt in range(4):
        try:
            headers = {"User-Agent": "podcast-toolkit", "Cache-Control": "no-cache"}
            with urlopen(Request(address, headers=headers), timeout=60) as response:
                return response.read()
        except HTTPError as error:
            if error.code == 404:
                return None
            if attempt == 3 or (400 <= error.code < 500 and error.code not in (408, 429)):
                raise
        except (OSError, IncompleteRead):
            if attempt == 3:
                raise
        time.sleep(2 ** attempt)


def live_episodes(show, first_episode=False):
    """Map each published episode's name to its entry in the live feed.

    A missing feed is normal for a new show: one with a single script, or one that isn't online yet.
    """
    # The changing address avoids a saved copy, which could be missing an episode published minutes ago.
    data = fetch(f"{show.address}/feed.xml?fresh={time.time_ns()}")
    if data is None:
        if first_episode or not show.online or len(script.names(show)) == 1:
            print("There is no feed yet, so this is a new show.", flush=True)
            return {}
        raise RuntimeError(f"There is no feed at {show.address}. Stopping so no episodes are lost. "
                           "For a brand-new show, turn on the first-episode option.")
    found = {}
    for item in ET.fromstring(data).iterfind("./channel/item"):
        address = item.find("enclosure").get("url")
        name = address.rsplit("/", 1)[-1].removesuffix(".mp3")
        if address != show.audio_address(name):
            raise ValueError(f"Unexpected audio address in the live feed: {address}")
        show.published(name)
        found[name] = item
    if not found:
        raise RuntimeError("The live feed has no episodes. Stopping so none are lost.")
    return found


def choose(show, live, request=None):
    """The episodes the new feed will hold, newest first."""
    scripts = script.names(show)
    if show.new_episodes == "on request":
        new = [request] if request else []
    else:
        new = [request] if request else scripts
    if request and request not in scripts:
        raise FileNotFoundError(f"There is no script for {request}.")
    chosen = sorted({*live, *new}, key=show.published, reverse=True)[:show.keep]
    if request and request not in chosen:
        raise ValueError(f"{request} is older than every episode in the feed.")
    return chosen


def show_notes(episode):
    parts = [f"<p>{html.escape(episode.summary)}</p>"]
    parts += [f"<p><b>Correction:</b> {html.escape(note)}</p>" for note in episode.corrections]
    for heading, stories in episode.sections:
        lines = []
        for title, links in stories:
            if links:
                sources = "; ".join(f'<a href="{html.escape(link, quote=True)}">{tidy(label)}</a>'
                                    for label, link in links)
                lines.append(f"<li>{tidy(title)} ({sources})</li>")
        if lines:
            tag = "ul" if heading else "ol"
            parts.append((f"<p><b>{tidy(heading)}</b></p>" if heading else "") +
                         f"<{tag}>{''.join(lines)}</{tag}>")
    return "".join(parts)


def tidy(text):
    return html.escape(text.replace(" — ", ": "))


def build(show, output, live, chosen, record, download=True):
    """Write the website to a folder. record(episode, file) makes new audio and returns its length."""
    output = Path(output)
    media = output / "episodes"
    media.mkdir(parents=True)
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")

    def add(parent, tag, text=None, **attributes):
        ET.SubElement(parent, tag, attributes).text = text
    add(channel, "title", show.name)
    add(channel, "link", show.address + "/")
    add(channel, "language", "en-us")
    add(channel, "description", show.description)
    add(channel, ITUNES + "author", show.name)
    add(channel, ITUNES + "explicit", "false")
    add(channel, ITUNES + "block", "Yes")       # keeps the show out of public podcast directories
    add(channel, "lastBuildDate", format_datetime(datetime.now(timezone.utc)))
    cover = show.folder / "cover.jpg"
    if cover.exists():
        shutil.copyfile(cover, output / "cover.jpg")
        add(channel, ITUNES + "image", href=show.address + "/cover.jpg")
    add(channel, ATOM + "link", href=show.address + "/feed.xml", rel="self", type="application/rss+xml")

    scripts = script.names(show)
    for name in chosen:
        audio = media / f"{name}.mp3"
        published = live.get(name)
        episode = script.read(show, name) if name in scripts else None
        if published is not None:
            size = int(published.find("enclosure").get("length"))
            seconds = int(published.findtext(ITUNES + "duration"))
            if download:
                audio.write_bytes(fetch(show.audio_address(name)) or b"")
                if audio.stat().st_size != size:
                    raise RuntimeError(f"{name}.mp3 didn't download completely from the live site.")
            if episode is None:
                channel.append(published)       # no script in the repository, so keep its entry as it was
                continue
        else:
            print(f"Recording {name} with {show.voice}.", flush=True)
            seconds = record(episode, audio)
            size = audio.stat().st_size
        identity = show.fill(show.episode_id, name)
        item = ET.SubElement(channel, "item")
        add(item, "title", episode.title)
        add(item, "description", show_notes(episode))
        add(item, "enclosure", url=show.audio_address(name), length=str(size), type="audio/mpeg")
        add(item, "guid", identity, isPermaLink="true" if identity.startswith("https://") else "false")
        add(item, "pubDate", format_datetime(show.published(name)))
        add(item, ITUNES + "duration", str(seconds))
        print(f"{name}: {'already published' if published is not None else 'new'}, {seconds // 60}:{seconds % 60:02d}",
              flush=True)
    ET.indent(rss)
    ET.ElementTree(rss).write(output / "feed.xml", encoding="utf-8", xml_declaration=True)
    (output / ".nojekyll").touch()
    (output / "robots.txt").write_text("User-agent: *\nDisallow: /\n")
    (output / "index.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="robots" content="noindex,nofollow">'
        f'<title>{html.escape(show.name)}</title><h1>{html.escape(show.name)}</h1>'
        '<p><a href="feed.xml">Podcast feed</a></p></html>\n', encoding="utf-8")


def differences(show, output, live):
    """List anything a podcast app would notice between the live feed and a rebuilt one."""
    new = {item.find("enclosure").get("url"): item
           for item in ET.parse(Path(output) / "feed.xml").iterfind("./channel/item")}
    problems, notes = [], []
    for name, old in live.items():
        item = new.get(show.audio_address(name))
        if item is None:
            problems.append(f"{name} is missing")
            continue
        for tag in ("title", "guid", "pubDate", ITUNES + "duration"):
            if old.findtext(tag) != item.findtext(tag):
                problems.append(f"{name}: {tag.split('}')[-1]} was {old.findtext(tag)!r}, now {item.findtext(tag)!r}")
        if old.find("enclosure").attrib != item.find("enclosure").attrib:
            problems.append(f"{name}: the audio details changed")
        if old.findtext("description") != item.findtext("description"):
            notes.append(name)
    return problems, notes


def request(show):
    """The episode named in publish-request.json, for shows that publish on request."""
    file = show.folder / "publish-request.json"
    if show.new_episodes == "on request" and file.exists():
        data = json.loads(file.read_text(encoding="utf-8"))
        return data["episode"], data.get("first_episode") is True
    return None, False
