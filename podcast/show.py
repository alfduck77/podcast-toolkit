"""Read a show's settings from show.json in its repository."""
import json
import re
from dataclasses import dataclass, field, fields
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

CENTRAL = ZoneInfo("America/Chicago")
EPISODE = re.compile(r"(\d{4}-\d{2}-\d{2})(?:-v([2-9]))?")


@dataclass
class Show:
    folder: Path
    name: str
    description: str
    address: str                        # the show's web address; changing it breaks subscriptions
    voice: str                          # any American English Kokoro voice, such as am_michael
    words_per_minute: int | None = None  # the show's measured pace; set it once an episode sounds right
    usual_minutes: int | None = None    # warn (but still publish) when more than 3 minutes off
    online: bool = True                 # false while trying out a new show: it records, but nothing goes online
    publish_time: str = "07:00"         # Central time shown in podcast apps
    new_episodes: str = "every script"  # or "on request", named in publish-request.json
    keep: int = 8                       # episodes in the feed
    episode_id: str = "{address}/episodes/{episode}.mp3"  # never change this for an existing show
    episode_title: str = "{date}"       # used when the script has no title of its own
    opening: str = ""                   # spoken in place of a text script's title line
    closing: str = ""                   # spoken at the end of a text script
    pauses: dict = field(default_factory=dict)  # seconds: paragraph, story, section
    host_voice: str | None = None       # optional second voice for host turns in JSON scripts

    def __post_init__(self):
        self.pauses = {"paragraph": 0.8, "story": 0.6, "section": 1.2, **self.pauses}
        if "[" in self.name + self.description + self.address:
            raise ValueError("show.json still has blanks in [brackets] to fill in")
        if not re.fullmatch(r"https://[A-Za-z0-9.-]+/[A-Za-z0-9._-]+", self.address):
            raise ValueError("address must look like https://name.github.io/show, with no slash at the end")
        voices = (self.voice,) if self.host_voice is None else (self.voice, self.host_voice)
        for name in voices:
            if not isinstance(name, str) or not re.fullmatch(r"a[fm]_[a-z]+", name):
                raise ValueError(f"{name!r} is not an American English Kokoro voice")
        if self.host_voice == self.voice:
            raise ValueError("host_voice must be different from voice")
        if not isinstance(self.online, bool):
            raise ValueError("online must be true or false")
        if self.new_episodes not in ("every script", "on request"):
            raise ValueError('new_episodes must be "every script" or "on request"')
        time.fromisoformat(self.publish_time)

    def published(self, episode):
        """When an episode came out. Each later version that day is one minute after the last."""
        match = EPISODE.fullmatch(episode)
        if not match:
            raise ValueError(f"Episode name {episode!r} must be YYYY-MM-DD, or YYYY-MM-DD-v2 for another that day.")
        start = datetime.combine(date.fromisoformat(match[1]), time.fromisoformat(self.publish_time), CENTRAL)
        return start + timedelta(minutes=int(match[2] or 1) - 1)

    def fill(self, text, episode):
        """Put the date, address or episode name into a setting such as "Daily News Briefing: {date}"."""
        day = self.published(episode)
        return (text.replace("{date}", f"{day:%A, %B} {day.day}, {day.year}")
                .replace("{address}", self.address).replace("{episode}", episode))

    def audio_address(self, episode):
        return f"{self.address}/episodes/{episode}.mp3"


def load(folder):
    folder = Path(folder)
    settings = json.loads((folder / "show.json").read_text(encoding="utf-8"))
    unknown = set(settings) - {f.name for f in fields(Show)} | {"folder"} & set(settings)
    if unknown:
        raise ValueError(f"show.json has settings the toolkit doesn't know: {', '.join(sorted(unknown))}")
    return Show(folder=folder, **settings)
