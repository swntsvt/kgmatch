"""Phase 3: LLM adjudication of the cases Phases 1-2 cannot separate.

Only sources whose top Phase 2 candidates score close together (or whose best
score sits in the uncertain band) reach this phase. The LLM sees the source
and its short-listed candidates, each with label, synonyms, superclasses and
part-of wholes, and picks one candidate or none. Runs locally through Ollama
(the Phase 3 plan in `kgsemembed`); answers are cached on disk so re-runs are
free.
"""

from __future__ import annotations

import hashlib
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import requests
from tqdm import tqdm

from kgmatch.ontology import Entity
from kgmatch.phase2_embeddings import Scored

DEFAULT_MODEL = "gemma4:26b"

SYSTEM_PROMPT = (
    "You are an expert in {domain} and biomedical ontology alignment. You decide "
    "whether classes from two ontologies denote the same entity. Be strict: a "
    "broader, narrower, neighbouring or merely related concept is not a match."
)



def system_prompt(domain: str | None, biomedical: bool = True) -> str:
    """The judge's system prompt. With a domain and ``biomedical`` it is exactly
    ``SYSTEM_PROMPT.format(domain=domain)``, the first runs' text."""
    field = "biomedical ontology alignment" if biomedical else "ontology alignment"
    expert = f"an expert in {domain} and {field}" if domain else f"an expert in {field}"
    return (f"You are {expert}. You decide whether classes from two ontologies denote the same entity. "
            "Be strict: a broader, narrower, neighbouring or merely related concept is not a match.")


ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "choice": {"type": "integer"},
    },
    "required": ["reason", "choice"],
}


@dataclass
class Decision:
    source: str
    target: str | None  # None = the LLM judged that no candidate matches
    reason: str
    raw: str


def _describe(entity: Entity, max_items: int = 6) -> str:
    lines = [f"name: {entity.label}"]
    if entity.synonyms:
        lines.append("synonyms: " + "; ".join(entity.synonyms[:max_items]))
    if entity.parents:
        lines.append("is a: " + "; ".join(entity.parents[:max_items]))
    if entity.part_of:
        lines.append("part of: " + "; ".join(entity.part_of[:max_items]))
    return "\n   ".join(lines)


# The "ignore" line of both prompts (--ignore-rule). "fixed" is the first runs' wording, drafted
# while revising the Anatomy prompt; "neutral" drops its species and Latin-naming clauses.
IGNORE_RULES = {
    "fixed": "Ignore differences of species, spelling (grey/gray), word order, abbreviation and "
             "Latin versus English naming.",
    "neutral": "Ignore differences of spelling, word order and abbreviation.",
}


def _question(source: Entity, candidates: list[Entity], source_name: str, target_name: str) -> str:
    listed = "\n".join(f"[{i}] {_describe(c)}" for i, c in enumerate(candidates, 1))
    return (f"Source class from {source_name}:\n   {_describe(source)}\n\n"
            f"Candidate classes from {target_name}:\n{listed}")


def build_prompt(source: Entity, candidates: list[Entity], source_name: str, target_name: str,
                 qualifiers: str = "location, side, layer, number, tissue type",
                 extra_rules: tuple[str, ...] = (), ignore: str = "fixed",
                 demos: list[tuple[Entity, list[Entity], int]] = ()) -> str:
    """The close-call prompt. ``demos`` are solved examples (source, candidates, answer number,
    0 for none) shown before the question; without them the prompt is the first runs' text."""
    solved = ""
    if demos:
        solved = "Solved examples:\n\n" + "\n\n".join(
            _question(s, cs, source_name, target_name) + f'\nAnswer: {{"choice": {answer}}}'
            for s, cs, answer in demos) + "\n\nQuestion:\n"
    return (
        solved + _question(source, candidates, source_name, target_name) + "\n\n"
        "Which candidate denotes exactly the same entity as the source class?\n"
        f"- {IGNORE_RULES[ignore]}\n"
        "- A candidate is NOT a match when it is broader or narrower than the source, "
        f"e.g. when one side carries a qualifier ({qualifiers}) that the other lacks.\n"
        + "".join(f"- {rule}\n" for rule in extra_rules)
        + "- Answer 0 if no candidate is an exact equivalent.\n"
        'Reply in JSON: {"reason": "<one short sentence>", "choice": <candidate number or 0>}'
    )


def build_tiebreak_prompt(target: Entity, claimants: list[Entity], source_name: str,
                          target_name: str, qualifiers: str = "location, side, layer, number, tissue type",
                          extra_rules: tuple[str, ...] = (), ignore: str = "fixed") -> str:
    """Reverse direction: one target class, the source classes that all claim it."""
    listed = "\n".join(f"[{i}] {_describe(c)}" for i, c in enumerate(claimants, 1))
    return (
        f"Target class from {target_name}:\n   {_describe(target)}\n\n"
        f"Each of these classes from {source_name} was matched to the target class, "
        f"but at most one of them can be its exact equivalent:\n{listed}\n\n"
        "Which candidate denotes exactly the same entity as the target class?\n"
        f"- {IGNORE_RULES[ignore]}\n"
        "- A candidate is NOT a match when it is broader or narrower than the target class, "
        f"e.g. when one side carries a qualifier ({qualifiers}) that the other lacks.\n"
        + "".join(f"- {rule}\n" for rule in extra_rules)
        + "- Answer 0 if no candidate is an exact equivalent.\n"
        'Reply in JSON: {"reason": "<one short sentence>", "choice": <candidate number or 0>}'
    )


@dataclass
class Tiebreak:
    target: str
    claimants: list[str]  # source URIs in the order shown to the LLM
    winner: str | None    # None = the LLM judged that no claimant matches
    reason: str
    raw: str


def _parse(raw: str, n: int) -> tuple[int, str]:
    """Return (1-based choice or 0, reason)."""
    try:
        parsed = json.loads(raw)
        choice, reason = int(parsed.get("choice", 0)), str(parsed.get("reason", ""))
    except (ValueError, TypeError, AttributeError, json.JSONDecodeError):
        return 0, "unparseable answer"
    return (choice if 1 <= choice <= n else 0), reason


class OllamaJudge:
    """Ask a local Ollama model to pick the matching candidate."""

    def __init__(self, model: str = DEFAULT_MODEL, host: str = "http://localhost:11434",
                 cache_path: str | Path | None = None, workers: int = 4,
                 source_name: str = "the source ontology",
                 target_name: str = "the target ontology", timeout: float = 300,
                 num_ctx: int = 4096, domain: str | None = "anatomy",
                 qualifiers: str = "location, side, layer, number, tissue type",
                 extra_rules: tuple[str, ...] = (), tiebreak_rules: tuple[str, ...] = (),
                 biomedical: bool = True, ignore: str = "fixed",
                 demos: list[tuple[Entity, list[Entity], int]] = ()) -> None:
        self.model, self.host, self.workers, self.timeout = model, host.rstrip("/"), workers, timeout
        self.num_ctx, self.qualifiers, self.extra_rules = num_ctx, qualifiers, tuple(extra_rules)
        self.tiebreak_rules = tuple(tiebreak_rules)  # extra rules for the tiebreak prompt only
        self.ignore, self.demos = ignore, list(demos)    # tiebreak prompts get no solved examples
        self.system_prompt = system_prompt(domain, biomedical)
        self.source_name, self.target_name = source_name, target_name
        self.cache_path = Path(cache_path) if cache_path else None
        self._cache: dict[str, str] = {}
        self._lock = threading.Lock()
        if self.cache_path and self.cache_path.exists():
            for line in self.cache_path.read_text().splitlines():
                if line.strip():
                    item = json.loads(line)
                    self._cache[item["key"]] = item["answer"]

    def check(self) -> None:
        """Fail early with a clear message when the server or model is missing."""
        try:
            tags = requests.get(f"{self.host}/api/tags", timeout=10).json()
        except requests.RequestException as exc:
            raise RuntimeError(f"Ollama is not reachable at {self.host}; start it with `ollama serve`.") from exc
        names = {m["name"] for m in tags.get("models", [])}
        if self.model not in names and f"{self.model}:latest" not in names:
            raise RuntimeError(f"Ollama model {self.model!r} not found; pull it with `ollama pull {self.model}`.")

    def _ask(self, prompt: str) -> str:
        key = hashlib.sha256(f"{self.model}\x00{self.system_prompt}\x00{prompt}".encode()).hexdigest()
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        response = requests.post(
            f"{self.host}/api/chat",
            json={
                "model": self.model,
                "stream": False,
                "think": False,
                "format": ANSWER_SCHEMA,
                "options": {"temperature": 0, "seed": 0, "num_ctx": self.num_ctx},
                "messages": [
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        answer = response.json()["message"]["content"]
        with self._lock:
            self._cache[key] = answer
            if self.cache_path:
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                with self.cache_path.open("a") as fh:
                    fh.write(json.dumps({"key": key, "answer": answer}) + "\n")
        return answer

    def decide(self, source: Entity, shortlist: list[Scored], targets: dict[str, Entity]) -> Decision:
        prompt = build_prompt(source, [targets[c.target] for c in shortlist],
                              self.source_name, self.target_name, self.qualifiers, self.extra_rules,
                              self.ignore, self.demos)
        raw = self._ask(prompt)
        choice, reason = _parse(raw, len(shortlist))
        target = shortlist[choice - 1].target if choice else None
        return Decision(source.uri, target, reason, raw)

    def decide_all(self, jobs: list[tuple[Entity, list[Scored]]],
                   targets: dict[str, Entity]) -> dict[str, Decision]:
        def run(job):
            return self.decide(job[0], job[1], targets)

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            results = list(tqdm(pool.map(run, jobs), total=len(jobs), desc="Phase 3 LLM"))
        return {d.source: d for d in results}

    def tiebreak(self, target: Entity, claimants: list[Entity]) -> Tiebreak:
        prompt = build_tiebreak_prompt(target, claimants, self.source_name, self.target_name,
                                       self.qualifiers, self.extra_rules + self.tiebreak_rules, self.ignore)
        raw = self._ask(prompt)
        choice, reason = _parse(raw, len(claimants))
        return Tiebreak(target.uri, [c.uri for c in claimants],
                        claimants[choice - 1].uri if choice else None, reason, raw)

    def tiebreak_all(self, jobs: list[tuple[Entity, list[Entity]]]) -> dict[str, Tiebreak]:
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            results = list(tqdm(pool.map(lambda job: self.tiebreak(*job), jobs), total=len(jobs),
                                desc="Phase 3 tiebreak"))
        return {t.target: t for t in results}
