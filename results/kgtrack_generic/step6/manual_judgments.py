"""Step 6 error analysis, part 3b: one reader's judgments of the 90 sampled split-run errors.

Judged by Claude from the page titles, types and abstracts printed by sample_cases.py (30 per
group, seed 0). These are not independent annotations and should be checked by a person before
they are cited. Writes step6/manual_judgments.csv and prints the tallies.

Verdicts:
  kgmatch wrong        the reference's target is the right page and kgmatch's is not
  reference convention both name the same entity; the reference follows a page convention of
                       the target wiki (e.g. a "/Legends" subpage, or the comics name for an
                       MCU character) that kgmatch did not
  duplicate page       kgmatch's match is right, but the source wiki has a second page for the
                       entity and the reference lists only that one
  both disambiguation  the reference and kgmatch both point at disambiguation pages
  reference doubtful   kgmatch's answer (or "none") is as good or better than the reference's
  both defensible      either target is a fair reading
  unclear              too little text to judge

For the 30 unjudged predictions (sample_unjudged.py: source outside the reference and target not
a reference target), the verdict is the prediction's own correctness:
  correct              the two pages describe the same entity
  plausible            a near match of the kind the reference itself accepts (e.g. a game item
                       mapped to the thing it depicts)
  wrong                a different entity (often a disambiguation or homonym page)
"""
import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
J = {
    "anchor": {
        0: ("kgmatch wrong", "TV series page vs a disambiguation page"),
        1: ("both disambiguation", ""), 2: ("kgmatch wrong", "race page vs disambiguation"),
        3: ("both disambiguation", ""), 4: ("kgmatch wrong", "state page vs disambiguation"),
        5: ("both disambiguation", ""), 6: ("kgmatch wrong", "episode page vs disambiguation"),
        7: ("kgmatch wrong", "state page vs disambiguation"), 8: ("both disambiguation", ""),
        9: ("reference doubtful", "source is the generic title; kgmatch's page is the generic title too"),
        10: ("both defensible", "field vs battlefield commission"),
        11: ("kgmatch wrong", "ship page vs disambiguation"), 12: ("kgmatch wrong", "homonym: a different Helen"),
        13: ("kgmatch wrong", "homonym: a different McKenna"), 14: ("kgmatch wrong", "homonym: a different Mika"),
        15: ("unclear", "source page has no text"),
        16: ("reference doubtful", "source is the generic title; reference picks the Romulan office"),
        17: ("reference doubtful", "same novel series; reference picks its spin-off"),
        18: ("both defensible", "two list pages for the same crew"),
        19: ("reference doubtful", "source is the shuttle type; reference picks one shuttle of that type"),
        20: ("kgmatch wrong", "homonym: a stormtrooper unit"),
        21: ("reference convention", "Legends subpage"),
        22: ("reference doubtful", "reference target is an empty page titled 'Legends'"),
        23: ("reference convention", "Legends subpage"),
        24: ("kgmatch wrong", "ship page vs disambiguation"), 25: ("kgmatch wrong", "homonym: Galactic Empire's navy"),
        26: ("kgmatch wrong", "homonym: a Zygerrian title"), 27: ("kgmatch wrong", "character page vs disambiguation"),
        28: ("kgmatch wrong", "the Korriban academy vs the general page"), 29: ("kgmatch wrong", "homonym: a moon"),
    },
    "llm": {
        0: ("kgmatch wrong", "LLM said none"), 1: ("kgmatch wrong", "episode not shortlisted"),
        2: ("kgmatch wrong", "LLM said none to the episode page"),
        3: ("reference convention", "reference: comics name (disambiguation); kgmatch: the MCU page"),
        4: ("reference convention", "reference: a comics armour; kgmatch: the MCU armour page"),
        5: ("reference convention", "reference: comics name (disambiguation)"),
        6: ("kgmatch wrong", "episode not shortlisted"), 7: ("kgmatch wrong", "not shortlisted"),
        8: ("kgmatch wrong", "not shortlisted"), 9: ("kgmatch wrong", "LLM said none"),
        10: ("kgmatch wrong", "LLM said none"), 11: ("kgmatch wrong", "not shortlisted"),
        12: ("reference convention", "reference: comics name (disambiguation)"),
        13: ("both defensible", "targeting sensor vs exographic sensor"),
        14: ("kgmatch wrong", "LLM said none"), 15: ("reference doubtful", "a labour camp mapped to its planet"),
        16: ("kgmatch wrong", "not shortlisted"), 17: ("reference doubtful", "classification mapped to 'Planet'"),
        18: ("kgmatch wrong", "LLM said none"), 19: ("kgmatch wrong", "LLM said none"),
        20: ("kgmatch wrong", "not shortlisted"), 21: ("reference doubtful", "prefix IRW mapped to prefix PWB"),
        22: ("reference doubtful", "a collectible mask mapped to an ore"),
        23: ("both defensible", "a collectible geode vs geodes"),
        24: ("reference doubtful", "a painting item; kgmatch picked the painting"),
        25: ("reference convention", "Legends subpage"), 26: ("both defensible", "a specific rifle vs the weapon class"),
        27: ("reference convention", "Legends subpage"), 28: ("kgmatch wrong", "not shortlisted"),
        29: ("reference doubtful", "a quest mapped to a character"),
    },
    "outside": {
        0: ("reference doubtful", "reference maps another page to 'Retreat'"),
        1: ("kgmatch wrong", "real-world person mapped to the in-universe character"),
        2: ("kgmatch wrong", "real-world person mapped to the in-universe character"),
        3: ("kgmatch wrong", "disambiguation source"), 4: ("kgmatch wrong", "the old homeworld mapped to the new one"),
        5: ("kgmatch wrong", "disambiguation source mapped to the episode"), 6: ("kgmatch wrong", "homonym"),
        7: ("kgmatch wrong", "mapped to the novel"), 8: ("kgmatch wrong", "mother mapped to daughter"),
        9: ("kgmatch wrong", "concept mapped to the episode"), 10: ("kgmatch wrong", "the women mapped to the episode"),
        11: ("kgmatch wrong", "concept mapped to the episode"), 12: ("kgmatch wrong", "a specific rifle mapped to the class"),
        13: ("kgmatch wrong", "concept mapped to the episode"), 14: ("kgmatch wrong", "real-world person mapped to a character"),
        15: ("kgmatch wrong", "real-world person mapped to a character"),
        16: ("reference doubtful", "kgmatch: the same dish; reference maps 'Creole food' to it"),
        17: ("kgmatch wrong", "concept mapped to the episode"), 18: ("kgmatch wrong", "prison colony mapped to the star system"),
        19: ("kgmatch wrong", "prop book mapped to the episode"), 20: ("kgmatch wrong", "disambiguation source"),
        21: ("duplicate page", "two source pages for the ship"), 22: ("both defensible", "neither is exact"),
        23: ("duplicate page", "two source pages for the ship"), 24: ("duplicate page", "two source pages for the ship"),
        25: ("duplicate page", "two source pages for the ship"), 26: ("kgmatch wrong", "an item list mapped to the camp"),
        27: ("duplicate page", "hover chair = power chair"), 28: ("duplicate page", "two source pages for the armour"),
        29: ("duplicate page", "Force Leap = Force Jump"),
    },
    "unjudged": {
        0: ("correct", "actor page"), 1: ("plausible", "MCU gallery mapped to the Earth-616 gallery"),
        2: ("wrong", "disambiguation page"), 3: ("wrong", "a promo comic mapped to a comic series"),
        4: ("correct", ""), 5: ("correct", ""), 6: ("correct", ""), 7: ("correct", ""), 8: ("correct", ""),
        9: ("wrong", "disambiguation page"), 10: ("wrong", "concept mapped to a lifeform"), 11: ("correct", ""),
        12: ("wrong", "disambiguation page"), 13: ("wrong", "disambiguation page"),
        14: ("wrong", "shipyard mapped to its planet"), 15: ("correct", ""), 16: ("correct", ""),
        17: ("correct", ""), 18: ("wrong", "homonym"), 19: ("plausible", "blueprints item mapped to the jetpack"),
        20: ("correct", ""), 21: ("plausible", "game item mapped to Sith artifacts"),
        22: ("plausible", "game item mapped to pillows"), 23: ("correct", ""), 24: ("correct", ""),
        25: ("correct", ""), 26: ("correct", ""), 27: ("plausible", "game class mapped to the term"),
        28: ("correct", ""), 29: ("correct", ""),
    },
}
rows = []
for group, verdicts in J.items():
    for c in map(json.loads, (HERE / f"sample_{group}.jsonl").open()):
        v, note = verdicts[c["id"]]
        rows.append({"group": group, "id": c["id"], "pair": c["pair"], "cause": c.get("cause", "unjudged prediction (" + c.get("route", "") + ")"), "pattern": c.get("pattern"),
                     "source": c["source"], "reference": c.get("gold") or "", "predicted": c["predicted"] or "",
                     "verdict": v, "note": note})
with (HERE / "manual_judgments.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
for group in J:
    print(group, dict(Counter(r["verdict"] for r in rows if r["group"] == group).most_common()))
