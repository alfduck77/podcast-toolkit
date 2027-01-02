"""Turn written text into what the voice should say: dates, money, sports records, initials and names.

Only the words sent to the voice change. The written script stays as it is.
Word pronunciations are in pronunciation.json. Rules here depend on context.
"""
import json
import re
from datetime import date
from pathlib import Path

WORD_LIST = Path(__file__).resolve().parent.parent / "pronunciation.json"
SOUNDS = re.compile(r"[AIOWYaeiouæɑɒɔəɛɜɪʊʌᵻᵊbdfhjklmnpstvwzðŋɡɹʃʒθʤʧɾʔˈˌ ]+")

# Said letter by letter. Capitals only.
INITIALS = ("AACC AFC ANT APRs CBA CBT CEO CPI DRS ERA ETFs FAQs FBI FIP GDP IBHE ICCB IPO ISAC ISM KC MLB NFC NFL "
            "OAA OPS RBIs SAP SEC UAW USTR WAR WHIP").split()
LETTERS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", (
    "ˈA bˈi sˈi dˈi ˈi ˈɛf ʤˈi ˈAʧ ˈI ʤˈA kˈA ˈɛl ˈɛm ˈɛn ˈO pˈi kjˈu ˈɑɹ ˈɛs tˈi jˈu vˈi dˈʌbᵊlju ˈɛks wˈI zˈi").split()))
WRITTEN_AS = {"xwOBA": "expected woba", "wOBA": "woba", "wRC+": "W R C plus", "OPEC+": "OPEC plus",
              "vs.": "versus", "Pt Diff": "point differential", "8-K": "8 K filing"}

ORDINALS = ("", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth",
            "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth", "sixteenth", "seventeenth",
            "eighteenth", "nineteenth", "twentieth", "twenty-first", "twenty-second", "twenty-third",
            "twenty-fourth", "twenty-fifth", "twenty-sixth", "twenty-seventh", "twenty-eighth",
            "twenty-ninth", "thirtieth", "thirty-first")
MONTHS = "January February March April May June July August September October November December".split()
MONTH = "|".join(MONTHS + [m[:3] + r"\." for m in MONTHS if m != "May"] + [r"Sept\."])
FRACTIONS = {"1/2": "one half", "1/3": "one third", "2/3": "two thirds", "1/4": "one quarter", "3/4": "three quarters"}
AFTER_JR = (r"(?:Day|Holiday|Boulevard|Avenue|Street|Drive|Way|Park|Center|Memorial|Library|Hospital|Foundation|"
            r"Elementary|Middle|High|School|Award|Classic)\b")  # names such as Martin Luther King Jr. Day
TEAMS = "|".join(
    ["Red Sox", "White Sox", "Blue Jays"] +
    ("Cardinals Falcons Ravens Bills Panthers Bears Bengals Browns Cowboys Broncos Lions Packers Texans Colts "
     "Jaguars Chiefs Raiders Chargers Rams Dolphins Vikings Patriots Saints Giants Jets Eagles Steelers Seahawks "
     "Buccaneers Titans Commanders Royals Yankees Mets Dodgers Cubs Brewers Guardians Tigers Twins Orioles Astros "
     "Rangers Mariners Athletics Angels Phillies Braves Marlins Nationals Pirates Reds Rockies Padres "
     "Diamondbacks 49ers").split())
ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
ROMAN_NUMBER = re.compile(r"M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})")
TIME_OF_DAY = re.compile(r"(?<![\w:])((?:1[0-2]|0?[1-9])(?::[0-5]\d)?)[ \t]*([ap])\.?[ \t]*m(\.)?(?!\w)", re.I)
AFTER_TIME = re.compile(
    r"(?:Eastern|Central|Mountain|Pacific|Atlantic|Alaska|Hawaii|ET|CT|MT|PT|EST|CST|MST|PST|EDT|CDT|MDT|PDT|"
    r"UTC|GMT|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|" + "|".join(MONTHS) + r")\b")


def load_words(path=WORD_LIST):
    """Read the word list, or raise ValueError saying what is wrong with it."""
    words = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(words, dict) or not words:
        raise ValueError("the word list is empty")
    for word, entry in words.items():
        if not word.strip() or re.search(r"[\[\]()/\n]", word):
            raise ValueError(f"bad word {word!r}")
        sounds = entry.get("phonemes") if isinstance(entry, dict) else None
        if not isinstance(sounds, str) or not sounds.strip() or not SOUNDS.fullmatch(sounds):
            raise ValueError(f"bad sounds for {word!r}")
    return words


def speakable(text, words):
    """The full conversion for one paragraph."""
    for written, spoken in WRITTEN_AS.items():
        text = text.replace(written, spoken)
    text = re.sub(r"\bNo\. (?=\d)", "number ", text)
    text = re.sub(r"\br/(?=[A-Z])", "the R slash ", text)
    text = dates_and_times(text)
    text = sports(text)
    text = numerals_and_names(text)
    text = re.sub(r"\b401\s*\(\s*k\s*\)(s\b)?", lambda m: "four-oh-one " + initials("K" + (m[1] or "")), text, flags=re.I)
    text = re.sub(r"(?<=\d)\s*°\s*F\b", " degrees Fahrenheit", text, flags=re.I)
    text = re.sub(r"(?<=\d)\s*mph\b", " miles per hour", text, flags=re.I)
    text = re.sub(r"(?<=\d)\s*%", " percent", text)
    text = money(text)
    text = re.sub(r"(\d+)\.00\b", r"\1", text)
    text = re.sub(r"(?<![\d.])\.(\d)(\d\d)\b", batting_average, text)
    text = slashes(text)
    text = re.sub(r"\b(\d{4})-(\d{2})\b", r"\1 to \2", text)
    text = re.sub(r"(\d+\.\d*?)0+ percent", lambda m: m[1].rstrip(".") + " percent", text)
    text = re.sub(r"(?<![\w\[])(" + "|".join(INITIALS) + r")(['’]s)?\b", lambda m: initials(m[1], m[2] or ""), text)
    text = re.sub(r"(\d+)-(\d+)-(\d+)", r"\1 \2 \3", text)
    return ai(pronounce(text, words))


def initials(letters, ending=""):
    """Mark initials with the sound of each letter. Typed out as "E R A.", the voice software takes the last
    letter for a middle initial, drops the period and runs two sentences together."""
    sounds = " ".join(LETTERS[letter] for letter in letters.rstrip("s"))
    if letters.endswith("s") or ending:
        sounds = add_s(sounds)
    return f"[{letters}{ending}](/{sounds}/)"


def add_s(sounds):
    """Add a plural or possessive s, as in cats, buses and dogs."""
    return sounds + ("s" if sounds[-1] in "ptkfθ" else "ᵻz" if sounds[-1] in "szʃʒʧʤ" else "z")


def plural(number, unit):
    return f"{number} {unit}" + ("" if str(number) == "1" else "es" if unit.endswith("s") else "s")


def batting_average(m):
    """Say .249 as "two forty-nine", .305 as "three oh five" and .500 as "five hundred"."""
    if m[2] == "00":
        return m[1] + " hundred"
    return f"{m[1]} oh {m[2][1]}" if m[2][0] == "0" else f"{m[1]} {m[2]}"


def dates_and_times(text):
    def full_date(m):
        try:
            day = date.fromisoformat(m[0])
        except ValueError:
            return m[0]
        return f"{day:%B} {ORDINALS[day.day]}, {day.year}"

    def time_of_day(m):
        """Say p.m. as letters, keeping the last period only when it also ends the sentence."""
        after = text[m.end():].lstrip(" \t")
        ends = not after or after.startswith("\n") or \
            (re.match(r"[A-Z]", after) and not AFTER_TIME.match(after)) or \
            (after[0] in "\"”'’" and after[1:2] in ("", " ", "\n"))
        return f"{m[1]} {initials(m[2].upper() + 'M')}" + ("." if m[3] and ends else "")

    def slash_date(m):
        month, day = int(m[1]), int(m[2])
        return f"{MONTHS[month - 1]} {ORDINALS[day]}, {m[3]}" if 1 <= month <= 12 and 1 <= day <= 31 else m[0]

    def month_days(m):
        first, last = int(m[2]), int(m[3])
        return f"{m[1]} {first} to {ORDINALS[last]}" if 1 <= first < last <= 31 else m[0]

    def month_day(m):
        month = next(name for name in MONTHS if name.lower().startswith(m[1].rstrip(".").lower()))
        return f"{month} {ORDINALS[int(m[2])]}" if 1 <= int(m[2]) <= 31 else m[0]

    text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", full_date, text)
    text = re.sub(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4})(?![\d/])", slash_date, text)
    text = TIME_OF_DAY.sub(time_of_day, text)
    text = re.sub(r"\b(" + MONTH + r")\s+(\d{1,2})[-–](\d{1,2})(?![\w–-])", month_days, text)
    return re.sub(r"\b(" + MONTH + r")\s+([0-9]{1,2})(?:st|nd|rd|th)?(?!\w)", month_day, text)


def slashes(text):
    """Say 3/4 as "three quarters". Other slashes between numbers, as in 24/7 or .249/.305, become a pause."""
    text = re.sub(r"(?<![\d/.])(\d+ )?(" + "|".join(FRACTIONS) + r")(?![\d/])",
                  lambda m: (m[1] + "and " if m[1] else "") + FRACTIONS[m[2]], text)
    return re.sub(r"(\d)/(?=\d)", r"\1, ", text)


def sports(text):
    def clock(m):
        units = [(int(m[1]), "minute"), (int(m[2]), "second")]
        return " and ".join(plural(n, unit) for n, unit in units if n) or "0 seconds"
    text = re.sub(r"(?<![\d:])(\d{1,3}):([0-5]\d)(?=\s+(?:remaining|left|to go|on the (?:game|shot) clock)\b)",
                  clock, text, flags=re.I)
    text = re.sub(r"\b(\d+)-(\d+)(?:-(\d+))?(\s+(?:overall\s+)?record\b)",
                  lambda m: f"record of {plural(m[1], 'win')} and {plural(m[2], 'loss')}" +
                  (f" and {plural(m[3], 'tie')}" if m[3] else ""),
                  text, flags=re.I)
    return re.sub(r"\b(\d{1,3})[-–](\d{1,3})(?:[-–](\d{1,3}))?(?=\s+(?:" + TEAMS + r")\b)",  # records, not scores
                  lambda m: " and ".join(filter(None, m.groups())), text)


def roman(value):
    if not value or not ROMAN_NUMBER.fullmatch(value):
        return None
    digits = [ROMAN[letter] for letter in value]
    return sum(-d if d < after else d for d, after in zip(digits, digits[1:] + [0]))


def numerals_and_names(text):
    def title(m):
        return m[1] + str(roman(m[2]) or m[2])

    def person(m):
        number = roman(m[2])
        return f"{m[1]}the {ORDINALS[number]}" if number and number <= 31 else m[0]

    def junior(m):
        ends = m[3] and re.match(r"\s*(?!" + AFTER_JR + r")(?:$|[A-Z\"'”’])", text[m.end():])
        return m[1] + {"Jr": "Junior", "Sr": "Senior"}[m[2]] + ("." if ends else "")

    text = re.sub(r"\b(Super Bowl\s+)([IVXLCDM]+)\b", title, text)
    text = re.sub(r"\b((?:World War|Division|Title|Chapter|Article|Section|Act|Part|Phase|Type|Level|Volume|Book|Class|"
                  r"Category|Grand Theft Auto)\s+)([IVX]+)\b", title, text)  # not Class C or Medicare Part D
    text = re.sub(r"\b((?:King|Queen|Pope|Prince|Emperor)\s+[A-Z][a-z]+\s+)([IVX]{1,6})\b", person, text)
    text = re.sub(r"\b([A-Z][a-z]+\s+[A-Z][a-z]+\s+)(II|III|IV)\b", person, text)  # not X the company, or "I"
    text = re.sub(r"(?<=[A-Za-z])(,?\s+)(Jr|Sr)\b(\.)?", junior, text)
    return re.sub(r"\b((?:a|an|the|his|her|their|its|our|your|my|strong|impressive|weak|tournament|playoff)\s+)"
                  r"resume\b", r"\1résumé", text, flags=re.I)  # the noun only; "play will resume" is left alone


def money(text):
    scales = {"k": "thousand", "m": "million", "b": "billion", "t": "trillion"}

    def say(m):
        amount, scale = m[1], m[2] or m[3]
        if scale:
            return f"{amount} {scales.get(scale.lower(), scale.lower())} dollars"
        dollars, _, cents = amount.partition(".")
        cents = int((cents + "0")[:2]) if cents else 0  # $3.5 is 50 cents, not 5
        return plural(dollars, "dollar") + (f" and {plural(cents, 'cent')}" if cents else "")
    text = re.sub(r"(?<![\w$])\$(\d+(?:,\d{3})*(?:\.\d+)?)(?:(?:\s*|-)(thousand|million|billion|trillion)\b|([kmbt])n?\b)?"
                  r"(?!\w|[.,]\d)", say, text, flags=re.I)  # anything else attached, as in $20s, is left as written
    return re.sub(r"dollars (deal|floor|cap|contract|extension|salary|t-shirts?)\b", r"dollar \1", text)


def pronounce(text, words):
    """Mark listed words as [word](/sounds/). Whole words match in any capitalization, except that words of
    three letters or fewer must match exactly. A possessive 's is added to the sounds automatically."""
    gap = r"[ \-‑–]"  # a space in a listed name also matches a hyphen, and the other way around
    lookup = {re.sub(gap, " ", word.casefold()): (word, entry["phonemes"]) for word, entry in words.items()}
    names = "|".join(gap.join(map(re.escape, re.split(gap, word))) for word in sorted(words, key=len, reverse=True))

    def mark(m):
        word, sounds = lookup[re.sub(gap, " ", m[1].casefold())]
        if len(word) <= 3 and m[1] != word:
            return m[0]
        return f"[{m[0]}](/{add_s(sounds) if m[2] else sounds}/)"
    return re.sub(r"(?<![\w\[])(" + names + r")(['’]s)?(?![\w\]]|['’]\w)", mark, text, flags=re.I) if words else text


def ai(text):
    """Say AI as two letters. Written as "A I", the voice can read the first letter as the word "a"."""
    return re.sub(r"(?<![\w\[])AI((?:['’])?s)?(?![\w\]])",
                  lambda m: f"[{m[0]}](/ˌAˈI{'z' if m[1] else ''}/)", text)


def count(text):
    """Words that will be heard, leaving out the sound spellings."""
    return len(re.sub(r"\[([^\]]+)\]\(/[^)]*/\)", r"\1", text).split())
