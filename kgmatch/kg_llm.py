"""Phase 3 for the KG track: LLM prompts for wiki pages, classes and properties.

Instance prompt (measured on 300 close calls of memoryalpha → memorybeta, gemma4:26b:
0.900 accuracy at about 1.07 s per question with 4 parallel requests):

- the rules first, then three solved examples from the pair's validation split, so
  every call of a pair shares the same prefix and the server reuses its cache;
- one question per call (batching several questions per prompt was less accurate);
- a bare ``{"choice": n}`` answer, constrained by a JSON schema (no reason sentence).

The solved examples use validation reference pages only, so the test split stays
unseen. Classes and properties get a shorter prompt without examples.

Nothing in the prompt text is written for a particular dataset. Each wiki is described by
the LLM itself from a random sample of its pages (:func:`profile_prompt`): its name, a
one-line description and its topic. The look-alike examples and the qualifier example are
the same for every pair. ``kgmatch.kg_curated`` keeps the hand-written per-dataset text of
the first full run, only to compare against.
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import urllib.error
import urllib.request

from kgmatch.ontology import Entity, normalise

CHOICE_SCHEMA = {"type": "object", "properties": {"choice": {"type": "integer"}}, "required": ["choice"]}
# the same for every pair
LOOKALIKES = "a work and its adaptation, a person and their family, a vehicle and its model, a place and an event"
QUALIFIER_EXAMPLE = '"Mercury (planet)"'


def system_prompt(cfg: dict) -> str:
    expert = f"an expert in {cfg['franchise']} and knowledge graph matching" if cfg.get("franchise") \
        else "an expert in knowledge graph matching"
    return f"You are {expert}. You decide whether pages from two wikis describe the same entity."


def schema_system_prompt(cfg: dict) -> str:
    expert = f"an expert in {cfg['franchise']} wikis and knowledge graph matching" if cfg.get("franchise") \
        else "an expert in wikis and knowledge graph matching"
    return f"You are {expert}. You decide whether two wiki schema elements mean the same thing."


def _two_wikis(cfg: dict) -> str:
    return f"two {cfg['franchise']} wikis" if cfg.get("franchise") else "two wikis"


def describe_page(entity: Entity, abstract: str) -> str:
    lines = [f"name: {entity.label}"]
    if entity.synonyms:
        lines.append("also called: " + "; ".join(entity.synonyms[:5]))
    if entity.parents:
        lines.append("type: " + "; ".join(entity.parents[:3]))
    if abstract[:300]:
        lines.append("abstract: " + abstract[:300])
    return "\n   ".join(lines)


def instance_rules(cfg: dict) -> str:
    return (
        f"You match pages from {_two_wikis(cfg)}: {cfg['source_desc']} and {cfg['target_desc']}. "
        f"For a {cfg['source_short']} page, decide which candidate {cfg['target_short']} page describes "
        "exactly the same thing.\n"
        "- Pages about different things with the same or a similar name do not match (for example "
        f"{cfg['examples']}).\n"
        f"- A qualifier in parentheses names one specific sense, e.g. {cfg['qual_example']}; a bare title may "
        "be another sense or a disambiguation page.\n"
        "- Ignore differences in spelling, word order and naming conventions between the two wikis.\n"
        + cfg.get("extra_rules", "")
        + "- Answer 0 if no candidate is the same thing.\n"
    )


def question_block(cfg: dict, source: str, candidates: list[str], desc: dict[str, str]) -> str:
    listed = "\n".join(f"[{i}] {desc[t]}" for i, t in enumerate(candidates, 1))
    return (f"{cfg['source_short']} page:\n   {desc[source]}\n"
            f"Candidate {cfg['target_short']} pages:\n{listed}")


def instance_prompt(cfg: dict, demos: list[dict], source: str, candidates: list[str], desc: dict[str, str]) -> str:
    solved = ""
    if demos:
        solved = "Solved examples:\n\n" + "\n\n".join(
            f"{question_block(d.get('cfg', cfg), d['source'], d['candidates'], d.get('desc', desc))}"
            f"\nAnswer: {{\"choice\": {d['answer']}}}"
            for d in demos) + "\n\n"  # an example from another pair carries that pair's names and texts
    return (f"{instance_rules(cfg)}Reply in JSON: {{\"choice\": <candidate number or 0>}}\n\n{solved}"
            f"Question:\n{question_block(cfg, source, candidates, desc)}\nAnswer:")


def pick_demos(items: list[dict], labels: dict[str, str], n: int = 3, any_rank: bool = True) -> list[dict]:
    """Solved examples from validation reference pages routed to the LLM: a qualified sense
    beating a same-name page, a "none" case, an answer whose title shares no word with the
    page's title, and a plain top-1 answer; the first *n* that exist. ``items``: source,
    candidates, answer.

    The no-shared-word example shows that the two wikis may title the same thing quite
    differently. With ``any_rank`` it may be at any rank; the first full run required a rank
    below 1 (``any_rank=False``)."""
    def same_name_wrong(it):
        key = normalise(labels[it["source"]])
        return any(normalise(labels[c]) == key for i, c in enumerate(it["candidates"], 1) if i != it["answer"])

    def no_shared_word(it):
        a = set(normalise(labels[it["source"]]).split())
        return not a & set(normalise(labels[it["candidates"][it["answer"] - 1]]).split())

    rules = [
        lambda it: it["answer"] > 0 and "(" in labels[it["candidates"][it["answer"] - 1]] and same_name_wrong(it),
        lambda it: it["answer"] == 0,
        lambda it: it["answer"] > (0 if any_rank else 1) and no_shared_word(it),
        lambda it: it["answer"] == 1 and "(" not in labels[it["candidates"][0]],
    ]
    order = sorted(items, key=lambda it: random.Random(it["source"]).random())
    picked, used = [], set()
    for rule in rules:
        hit = next((it for it in order if it["source"] not in used and rule(it)), None)
        if hit:
            picked.append(hit)
            used.add(hit["source"])
        if len(picked) == n:
            break
    for it in order:  # too few of the preferred kinds: fill up with any other item
        if len(picked) == n:
            break
        if it["source"] not in used:
            picked.append(it)
            used.add(it["source"])
    return picked


def describe_schema(entity: Entity, examples: list[str], kind: str) -> str:
    lines = [f"name: {entity.label}"]
    if entity.synonyms:
        lines.append("identifier: " + "; ".join(entity.synonyms[:2]))
    if examples:
        lines.append(("pages of this type: " if kind == "class" else "used as: ") + "; ".join(examples[:3]))
    return "\n   ".join(lines)


def schema_prompt(cfg: dict, kind: str, source: str, candidates: list[str], desc: dict[str, str]) -> str:
    what = ("infobox template types (classes)" if kind == "class" else "infobox fields (properties)")
    noun = "class" if kind == "class" else "property"
    listed = "\n".join(f"[{i}] {desc[t]}" for i, t in enumerate(candidates, 1))
    return (
        f"You match the {what} of {_two_wikis(cfg)}: {cfg['source_desc']} and {cfg['target_desc']}. "
        f"For a {noun} of the {cfg['source_short']} wiki, decide which candidate {noun} of the "
        f"{cfg['target_short']} wiki means exactly the same thing.\n"
        "- Ignore differences in spelling, word order, abbreviation and naming conventions.\n"
        f"- A broader, narrower or merely related {noun} is not a match.\n"
        "- Answer 0 if no candidate means the same thing.\n"
        "Reply in JSON: {\"choice\": <candidate number or 0>}\n\n"
        f"Question:\n{cfg['source_short']} {noun}:\n   {desc[source]}\n"
        f"Candidate {cfg['target_short']} {noun}s:\n{listed}\nAnswer:"
    )


PROFILE_SCHEMA = {"type": "object", "required": ["name", "description", "topic"],
                  "properties": {"name": {"type": "string"}, "description": {"type": "string"},
                                 "topic": {"type": "string"}}}
PROFILE_SYSTEM = "You describe wikis briefly and accurately."


def profile_prompt(doc: dict) -> str:
    """Ask the LLM to describe one wiki from a random sample of its pages (``wiki_sample``)."""
    lines = []
    for page in doc["sample"]:
        line = f"- {page['title']}"
        if page["types"]:
            line += f" [{', '.join(page['types'])}]"
        if page["text"]:
            line += f": {page['text']}"
        lines.append(line)
    return (f"Below are {len(doc['sample'])} pages picked at random from one wiki (address: {doc['domain']}, "
            f"{doc['pages']} pages in all), with their infobox types in brackets and the start of their text.\n\n"
            + "\n".join(lines) + "\n\n"
            "Describe this wiki.\n"
            "- name: the wiki's name as its readers would call it.\n"
            "- description: what it covers, in at most 10 words, without repeating the name.\n"
            "- topic: the franchise or subject it is about, in 1 to 4 words, usable before the word "
            "\"wiki\" (as in \"Harry Potter wiki\").\n"
            'Reply in JSON: {"name": "...", "description": "...", "topic": "..."}')


def parse_profile(raw: str, fallback_name: str) -> dict:
    """The LLM's description of a wiki; the name from the address when the answer cannot be read."""
    try:
        got = json.loads(raw)
    except (TypeError, ValueError):
        got = {}
    clean = {k: " ".join(str(got.get(k, "")).split()).strip(" .") for k in ("name", "description", "topic")}
    clean["name"] = clean["name"] or fallback_name
    return clean


def parse_choice(raw: str, n: int) -> int | None:
    """1-based choice, 0 for none, None when the answer cannot be read."""
    m = re.search(r'"choice"\s*:\s*(-?\d+)', raw or "")
    if not m:
        return None
    choice = int(m.group(1))
    return choice if 0 <= choice <= n else 0


class OllamaClient:
    """Cached, parallel, retrying calls to a local Ollama chat endpoint (temperature 0)."""

    def __init__(self, model: str, host: str = "http://localhost:11434", cache_path: str | Path | None = None,
                 workers: int = 4, num_ctx: int = 8192, timeout: float = 600, retries: int = 6) -> None:
        self.model, self.host, self.workers = model, host.rstrip("/"), workers
        self.num_ctx, self.timeout, self.retries = num_ctx, timeout, retries
        self.cache_path = Path(cache_path) if cache_path else None
        self._cache: dict[str, str] = {}
        self._lock = threading.Lock()
        self.calls = 0       # answered by the server in this process
        self.cached = 0      # answered from the cache
        self.think = False
        if self.cache_path and self.cache_path.exists():
            for line in self.cache_path.read_text().splitlines():
                if line.strip():
                    item = json.loads(line)
                    self._cache[item["key"]] = item["answer"]

    def _post(self, path: str, body: dict | None, timeout: float) -> dict:
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(f"{self.host}{path}", data, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())

    def check(self) -> None:
        try:
            tags = self._post("/api/tags", None, 10)
        except (urllib.error.URLError, OSError) as exc:
            raise RuntimeError(f"Ollama is not reachable at {self.host}; start it with `ollama serve`.") from exc
        names = {m["name"] for m in tags.get("models", [])}
        if self.model not in names and f"{self.model}:latest" not in names:
            raise RuntimeError(f"Ollama model {self.model!r} not found; pull it with `ollama pull {self.model}`.")
        show = self._post("/api/show", {"model": self.model}, 30)
        self.think = "thinking" in show.get("capabilities", [])

    def key(self, system: str, prompt: str) -> str:
        return hashlib.sha256(f"{self.model}\x00{system}\x00{prompt}".encode()).hexdigest()

    def ask(self, system: str, prompt: str, schema: dict = CHOICE_SCHEMA) -> str:
        key = self.key(system, prompt)
        with self._lock:
            if key in self._cache:
                self.cached += 1
                return self._cache[key]
        body = {"model": self.model, "stream": False, "format": schema,
                "options": {"temperature": 0, "seed": 0, "num_ctx": self.num_ctx},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        if self.think:
            body["think"] = False
        delay = 5.0
        for attempt in range(self.retries + 1):
            try:
                answer = self._post("/api/chat", body, self.timeout)["message"]["content"]
                break
            except (urllib.error.URLError, OSError, KeyError, ValueError):
                if attempt == self.retries:
                    raise
                time.sleep(delay)
                delay = min(delay * 2, 120)
        with self._lock:
            self._cache[key] = answer
            self.calls += 1
            if self.cache_path:
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                with self.cache_path.open("a") as fh:
                    fh.write(json.dumps({"key": key, "answer": answer}) + "\n")
        return answer

    def ask_all(self, jobs: list[tuple[str, str]], label: str = "LLM", log=print, every: int = 250) -> list[str]:
        """Answer (system, prompt) jobs in parallel, logging progress and an ETA."""
        if not jobs:
            return []
        tick, done = time.perf_counter(), 0
        lock = threading.Lock()

        def one(job):
            nonlocal done
            out = self.ask(*job)
            with lock:
                done += 1
                if done % every == 0 or done == len(jobs):
                    spent = time.perf_counter() - tick
                    rate = done / max(spent, 1e-9)
                    log(f"  {label}: {done}/{len(jobs)} answered, {spent / 60:.1f} min, "
                        f"{1 / rate:.2f} s per question, ETA {(len(jobs) - done) / rate / 60:.0f} min")
            return out

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            return list(pool.map(one, jobs))
