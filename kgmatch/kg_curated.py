"""Hand-written per-dataset prompt text of the first full KG-track run (2026-11-29).

Kept **only as a comparison point** for the generic prompt (``--prompt-text curated``); it
is never the default. Everything here was written for the five OAEI KG-track pairs: a
description of each wiki, the franchise of each pair, look-alike examples per franchise, a
Star Trek qualifier example and one rule for the Marvel pair. With it, the prompts are
byte-identical to those of the first run, so its cached LLM answers are reused.
"""

from __future__ import annotations

WIKIS = {  # (description in the prompt, short name)
    "marvelcinematicuniverse": ("the Marvel Cinematic Universe wiki (films and TV series)",
                                "Marvel Cinematic Universe wiki"),
    "marvel": ("the Marvel Database (comics, films, TV and games)", "Marvel Database"),
    "memoryalpha": ("Memory Alpha (the canon wiki)", "Memory Alpha"),
    "memorybeta": ("Memory Beta (the wiki of licensed books, comics and games)", "Memory Beta"),
    "stexpanded": ("Star Trek Expanded Universe (the fan-fiction wiki)", "Star Trek Expanded Universe"),
    "starwars": ("Wookieepedia (the main Star Wars wiki)", "Wookieepedia"),
    "swg": ("the Star Wars Galaxies wiki (an online game)", "Star Wars Galaxies wiki"),
    "swtor": ("the Star Wars: The Old Republic wiki (an online game)", "Star Wars: The Old Republic wiki"),
}
EXAMPLES = {
    "Star Trek": "an episode and a novel, a ship and a ship class, a person and a family",
    "Star Wars": "a character and a species, a ship and a ship class, a planet and a city on it",
    "Marvel": "a film and a comic book, a character and a team, an episode and a season",
}
FRANCHISE = {
    "marvelcinematicuniverse-marvel": "Marvel",
    "memoryalpha-memorybeta": "Star Trek",
    "memoryalpha-stexpanded": "Star Trek",
    "starwars-swg": "Star Wars",
    "starwars-swtor": "Star Wars",
}
EXTRA_RULES = {
    "marvelcinematicuniverse-marvel": "- The Marvel Database names TV episodes \"<series> Season <n> <episode>\", "
                                      "e.g. \"Marvel's Agent Carter Season 1 1\".\n",
}
QUALIFIER_EXAMPLE = '"Bound (episode)"'


def curated_text(pair: str, source: str, target: str) -> dict:
    """The prompt fields of the first run for one pair (KeyError for any other dataset)."""
    franchise = FRANCHISE[pair]
    return {"franchise": franchise, "source_desc": WIKIS[source][0], "source_short": WIKIS[source][1],
            "target_desc": WIKIS[target][0], "target_short": WIKIS[target][1], "examples": EXAMPLES[franchise],
            "qual_example": QUALIFIER_EXAMPLE, "extra_rules": EXTRA_RULES.get(pair, "")}
