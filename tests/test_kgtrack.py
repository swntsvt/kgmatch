"""Fast checks for the KG-track modules (no embedding model, no LLM)."""

import numpy as np

from kgmatch.kg_llm import (describe_page, instance_prompt, parse_choice, parse_profile, pick_demos, profile_prompt,
                            schema_prompt, system_prompt)
from kgmatch.kg_loader import domain_of, kind_of, load_wiki, name_from_domain, wiki_sample
from kgmatch.kg_pairs import (FEATURES, kg_eval, label_free_thresholds, pooled_weight, precision_at, prepare_pair,
                              reject_threshold, route_held_out, route_pairs, split_sources, with_fusion_weight)
from kgmatch.kgtrack import (anchor_tally, build_questions, demo_pool, discover_pairs, oriented_reference, pair_wikis,
                             prompt_config, reference_reversed, shortlists, training_pairs)
from kgmatch.ontology import Entity

R = "http://dbkwik.webdatacommons.org/w.wikia.com/resource/"
WIKI = f"""<?xml version="1.0"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
  xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#" xmlns:skos="http://www.w3.org/2004/02/skos/core#"
  xmlns:dbkwik="http://dbkwik.webdatacommons.org/ontology/"
  xmlns:p="http://dbkwik.webdatacommons.org/w.wikia.com/property/">
  <rdf:Description rdf:about="{R}Kirk">
    <rdfs:label>James  Kirk</rdfs:label><skos:altLabel>Jim Kirk</skos:altLabel>
    <rdf:type rdf:resource="http://dbkwik.webdatacommons.org/w.wikia.com/class/character"/>
    <rdf:type rdf:resource="http://www.w3.org/2002/07/owl#Thing"/>
    <dbkwik:abstract>James Kirk was a captain.</dbkwik:abstract>
    <dbkwik:wikiPageWikiLink rdf:resource="{R}Enterprise"/>
    <dbkwik:wikiPageWikiLink rdf:resource="{R}Category:Humans"/>
    <p:born>2233</p:born>
  </rdf:Description>
  <rdf:Description rdf:about="{R}Enterprise"><rdfs:label>Enterprise</rdfs:label></rdf:Description>
  <rdf:Description rdf:about="{R}Category:Humans"><rdfs:label>Humans</rdfs:label></rdf:Description>
  <rdf:Description rdf:about="http://dbkwik.webdatacommons.org/w.wikia.com/class/character">
    <rdfs:label>character</rdfs:label></rdf:Description>
  <rdf:Description rdf:about="http://dbkwik.webdatacommons.org/w.wikia.com/property/born">
    <rdfs:label>born</rdfs:label></rdf:Description>
</rdf:RDF>"""


def test_load_wiki_keeps_pages_links_types_and_schema(tmp_path):
    path = tmp_path / "w.rdf"
    path.write_text(WIKI)
    w = load_wiki("w", path=path, verbose=False)
    assert set(w.instances) == {R + "Kirk", R + "Enterprise"}  # Category: page dropped
    kirk = w.instances[R + "Kirk"]
    assert (kirk.label, kirk.synonyms, kirk.parents) == ("James Kirk", ["Jim Kirk"], ["character"])
    assert w.pages[R + "Kirk"].out == {R + "Enterprise"}
    assert w.pages[R + "Enterprise"].inl == {R + "Kirk"}
    assert w.pages[R + "Kirk"].abstract == "James Kirk was a captain."
    cls = "http://dbkwik.webdatacommons.org/w.wikia.com/class/character"
    prop = "http://dbkwik.webdatacommons.org/w.wikia.com/property/born"
    assert w.classes[cls].label == "character" and w.examples[cls] == ["James Kirk"]
    assert w.properties[prop].label == "born" and w.examples[prop] == ["James Kirk → 2233"]
    assert kind_of(R + "File:x.png") == "resource:File"
    assert kind_of(R + "W_Wiki:About") == "instance"  # no wiki's own project namespace is special-cased


def test_wiki_sample_and_names(tmp_path):
    path = tmp_path / "w.rdf"
    path.write_text(WIKI)
    w = load_wiki("w", path=path, verbose=False)
    doc = wiki_sample(w, n=5, seed=0)
    assert doc == wiki_sample(w, n=5, seed=0) and doc["domain"] == "w.wikia.com" and doc["pages"] == 2
    kirk = next(x for x in doc["sample"] if x["title"] == "James Kirk")
    assert kirk == {"title": "James Kirk", "types": ["character"], "text": "James Kirk was a captain."}
    assert domain_of(R + "Kirk") == "w.wikia.com" and domain_of("http://x.org/a/b") == "x.org"
    assert name_from_domain("memory-alpha.wikia.com") == "Memory Alpha" and name_from_domain("swg.wikia.com") == "Swg"
    prompt = profile_prompt(doc)
    assert "address: w.wikia.com, 2 pages in all" in prompt and "- James Kirk [character]: James Kirk was" in prompt
    assert parse_profile('{"name": "W Wiki", "description": "a wiki. ", "topic": "Space"}', "W") == \
        {"name": "W Wiki", "description": "a wiki", "topic": "Space"}
    assert parse_profile("not json", "W")["name"] == "W"


def test_thresholds():
    assert precision_at([0.9, 0.8, 0.7, 0.6], [1, 1, 1, 0], 0.99, min_n=2) == 0.7
    assert precision_at([0.9, 0.8], [0, 1], 0.99, min_n=1) is None
    assert reject_threshold([0.1, 0.2, 0.3, 0.4], 100, 0.02) == 0.3  # 2 of 100 may fall below
    assert reject_threshold([0.1, 0.2], 10, 0.02) == -np.inf  # budget rounds down to 0 sources


def test_kg_eval_partial_reference_rule():
    gold = {"s1": {"t1"}, "s2": {"t2"}}
    pred = {"s1": "t1", "s2": "t9", "s3": "t2", "s4": "t7"}  # s3 hits a reference target, s4 is unjudged
    r = kg_eval(pred, gold, {"t1", "t2"}, {"s1", "s2", "s3", "s4"})
    assert (r["tp"], r["fp"], r["reference"]) == (1, 2, 2)


def test_split_is_seeded_and_covers_sources():
    sources = [f"s{i}" for i in range(50)]
    gold = {f"s{i}": {"t"} for i in range(10)}
    val, test = split_sources(sources, gold, 13)
    assert val | test == set(sources) and not val & test
    assert len(val & set(gold)) == 2 and len(val) == 10
    assert split_sources(sources, gold, 13) == (val, test)


def test_pairs_discovered_and_direction_read_from_the_reference(tmp_path):
    (tmp_path / "references").mkdir()
    (tmp_path / "ontologies").mkdir()
    for name in ("a", "b", "c"):
        (tmp_path / "ontologies" / f"{name}.rdf").write_text("")
    (tmp_path / "references" / "a-b.rdf").write_text(
        '<?xml version="1.0"?><rdf:RDF xmlns="http://knowledgeweb.semanticweb.org/heterogeneity/alignment" '
        'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><Alignment><map><Cell>'
        '<entity1 rdf:resource="http://a/x"/><entity2 rdf:resource="http://b/y"/><relation>=</relation>'
        '</Cell></map></Alignment></rdf:RDF>')
    assert discover_pairs(tmp_path) == ["a-b"] and pair_wikis("a-b", tmp_path) == ("a", "b")
    ref = {"http://a/x": {"http://b/y"}}
    assert reference_reversed(ref, {"http://b/y"}, {"http://a/x"})      # queries come from wiki b
    assert not reference_reversed(ref, {"http://a/x"}, {"http://b/y"})
    assert oriented_reference("a-b", True, tmp_path) == {"http://b/y": {"http://a/x"}}


DATASET_WORDS = ("Marvel", "Star Trek", "Star Wars", "Memory", "Wookieepedia", "Bound", "Season")


def test_generic_prompt_text_has_nothing_dataset_specific():
    cfg = {"pair": "x-y", "source": "x", "target": "y"}
    wikis = {"x": {"name": "Ash Wiki", "description": "trees of the north", "topic": "Forestry", "domain": "ash.org"},
             "y": {"name": "Oak Wiki", "description": "", "topic": "forestry", "domain": "oak.org"}}
    pcfg = prompt_config(cfg, "generic", wikis)
    desc = {"s": describe_page(Entity("s", "Elm", [], ["tree"]), ""), "a": describe_page(Entity("a", "Elm", [], []), "")}
    p = system_prompt(pcfg) + instance_prompt(pcfg, [], "s", ["a"], desc) + schema_prompt(pcfg, "class", "s", ["a"], desc)
    assert p.startswith("You are an expert in Forestry and knowledge graph matching.")
    assert "two Forestry wikis: Ash Wiki (trees of the north) and the Oak Wiki. For a Ash Wiki page" in p
    assert '"Mercury (planet)"' in p and not any(w in p for w in DATASET_WORDS)
    plain = prompt_config(cfg, "names", {k: {**v, "description": "", "topic": ""} for k, v in wikis.items()})
    assert system_prompt(plain).startswith("You are an expert in knowledge graph matching.")
    assert instance_prompt(plain, [], "s", ["a"], desc).startswith("You match pages from two wikis: the Ash Wiki and")
    same = prompt_config(cfg, "names", {"x": wikis["x"], "y": {**wikis["x"], "domain": "ash2.org"}})
    assert same["source_short"] == "Ash Wiki (ash.org)" and same["target_short"] == "Ash Wiki (ash2.org)"


def test_curated_prompt_text_is_the_first_runs():
    cfg = prompt_config({"pair": "memoryalpha-memorybeta", "source": "memoryalpha", "target": "memorybeta"}, "curated")
    desc = {"s": describe_page(Entity("s", "Bound", [], ["episode"]), "An episode."),
            "a": describe_page(Entity("a", "Bound (episode)", [], ["episode"]), ""),
            "b": describe_page(Entity("b", "Bound", ["Bound (novel)"], ["book"]), "A novel." * 100)}
    demo = {"source": "s", "candidates": ["b", "a"], "answer": 2}
    p = instance_prompt(cfg, [demo], "s", ["a", "b"], desc)
    assert p.startswith("You match pages from two Star Trek wikis: Memory Alpha (the canon wiki) and Memory Beta")
    assert system_prompt(cfg).startswith("You are an expert in Star Trek and knowledge graph matching.")
    assert p.index("Solved examples:") < p.index("Question:") and p.endswith("Answer:")
    assert 'Answer: {"choice": 2}' in p and "[2] name: Bound\n   also called: Bound (novel)" in p
    assert len(desc["b"].split("abstract: ")[1]) == 300
    assert parse_choice('{"choice": 2}', 5) == 2 and parse_choice('{"choice": 7}', 5) == 0
    assert parse_choice("nonsense", 5) is None
    marvel = instance_prompt(prompt_config({"pair": "marvelcinematicuniverse-marvel", "source": "marvelcinematicuniverse",
                                            "target": "marvel"}, "curated"), [], "s", ["a"], desc)
    assert "Season <n> <episode>" in marvel and marvel.index("Season <n>") < marvel.index("Answer 0 if")
    sp = schema_prompt(cfg, "property", "s", ["a"], desc)
    assert "infobox fields (properties)" in sp and sp.endswith("Answer:")


def test_pick_demos_prefers_the_measured_kinds():
    labels = {"s1": "Bound", "c1": "Bound", "c2": "Bound (episode)", "s2": "Kirk", "c3": "Spock",
              "s3": "Odo", "c4": "Odo", "s4": "Gul Macet", "c5": "Akellen", "c6": "Akellen Macet"}
    items = [{"source": "s1", "candidates": ["c1", "c2"], "answer": 2},
             {"source": "s2", "candidates": ["c3"], "answer": 0},
             {"source": "s3", "candidates": ["c4"], "answer": 1},
             {"source": "s4", "candidates": ["c5", "c6"], "answer": 2}]
    assert [d["source"] for d in pick_demos(items, labels)] == ["s1", "s2", "s3"]
    # a top-ranked answer titled with no shared word counts too, unless the first run's rule is asked for
    labels.update({"s5": "Mean Right Hook", "c7": "Hook (season 1, episode 2)", "c8": "Cage (season 1, episode 2)"})
    items.append({"source": "s5", "candidates": ["c8"], "answer": 1})
    assert [d["source"] for d in pick_demos(items, labels)] == ["s1", "s2", "s5"]
    assert [d["source"] for d in pick_demos(items, labels, any_rank=False)] == ["s1", "s2", "s3"]


def _toy_wiki(prefix, labels, links):
    from kgmatch.kg_loader import Page, Wiki
    inst = {f"{prefix}{i}": Entity(f"{prefix}{i}", lab, [], ["thing"]) for i, lab in enumerate(labels)}
    pages = {u: Page("", set(), set(), {f"{prefix}class"}) for u in inst}
    for a, b in links:
        pages[f"{prefix}{a}"].out.add(f"{prefix}{b}")
        pages[f"{prefix}{b}"].inl.add(f"{prefix}{a}")
    return Wiki(prefix, inst, pages, {}, {}, {})


def test_prepare_and_route_end_to_end_on_toy_wikis():
    words = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet"]
    names = [f"{a} {b}" for a in words for b in words][:90]
    S = _toy_wiki("s", names, [(i, (i + 1) % 90) for i in range(90)])
    T = _toy_wiki("t", [n + " x" if i % 3 else n for i, n in enumerate(names)], [(i, (i + 1) % 90) for i in range(90)])
    gold = {f"s{i}": {f"t{i}"} for i in range(90)}
    state = prepare_pair(S, T, gold, None, seed=1, log=lambda *a: None)
    assert state["X"].shape[1] == len(state["names"]) and len(state["anchors"]) == 30
    assert np.isnan(state["X"][:, state["names"].index("dense")]).all()
    states = {p: state for p in ("p1", "p2")}
    routing = route_pairs(states, accept_precision=0.9, budget=0.02, log=lambda *a: None)
    r = routing["p1"]
    assert set(r["accepted"]) | set(r["llm"]) <= set(state["val"] | state["test"]) - set(state["anchors"])
    assert all(len(c) <= 5 for c in shortlists(state, r).values())
    empty = {"candidates": {}, "exact": {}, "desc": {}}
    extra = {"desc": {u: f"name: {u}" for u in list(S.instances) + list(T.instances)},
             "labels": {u: e.label for u, e in {**S.instances, **T.instances}.items()},
             "schema": {"class": empty, "property": empty}}
    state["cfg"] = {"pair": "s-t", "source": "s", "target": "t"}
    wikis = {w: {"name": w.upper(), "description": "", "topic": "", "domain": f"{w}.org"} for w in "st"}
    q = build_questions(state, extra, r, prompt_config(state["cfg"], "names", wikis))
    assert len(q["page_prompts"]) == len(q["inst_jobs"]) + len(q["anchor_jobs"]) and not q["schema_prompts"]
    assert all(sys.startswith("You are an expert in knowledge graph matching.") for sys, _ in q["page_prompts"])


def _toy_pair(tag, seed, flip=0):
    words = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet"]
    names = [f"{a} {b}" for a in words for b in words][seed:seed + 90]
    S = _toy_wiki(f"{tag}s", names, [(i, (i + 1) % 90) for i in range(90)])
    T = _toy_wiki(f"{tag}t", [n + " x" if i % 3 else n for i, n in enumerate(names)],
                  [(i, (i + 1) % 90) for i in range(90)])
    gold = {f"{tag}s{i}": {f"{tag}t{(i + flip) % 90}"} for i in range(90)}
    state = prepare_pair(S, T, gold, None, seed=1, log=lambda *a: None)
    state["cfg"] = {"pair": tag, "source": f"{tag}s", "target": f"{tag}t"}
    extra = {"desc": {u: f"name: {e.label}" for u, e in {**S.instances, **T.instances}.items()},
             "labels": {u: e.label for u, e in {**S.instances, **T.instances}.items()}}
    return state, extra


def test_held_out_routing_never_reads_the_held_out_pairs_labels():
    states, extras = {}, {}
    for tag, seed in (("p", 0), ("q", 3), ("r", 6)):
        states[tag], extras[tag] = _toy_pair(tag, seed)
    assert "rec_sources" in states["p"] and states["p"]["n_rec_all"] == len(states["p"]["rec_sources"] & states["p"]["val"])
    fold = route_held_out(states, "p", ["q", "r"], accept_precision=0.9, log=lambda *a: None)
    assert fold["p"]["train_pairs"] == ["q", "r"] and fold["p"]["fusion_weight"] == 1.0
    wrong, _ = _toy_pair("p", 0, flip=7)  # the same pages with a different (wrong) reference
    again = route_held_out({**states, "p": wrong}, "p", ["q", "r"], accept_precision=0.9, log=lambda *a: None)
    for key in ("accept_threshold", "reject_threshold", "router", "mass", "accepted", "llm", "ranked"):
        assert fold["p"][key] == again["p"][key], key
    everything = route_held_out(states, "p", ["q", "r"], accept_precision=1.01, budget=0.0, log=lambda *a: None)
    assert not everything["p"]["accepted"] and everything["p"]["rejected"] == 0  # every open page to the LLM
    pool = demo_pool(states, extras, everything, ["q", "r"])
    for kind in ("any_rank", "first_run"):
        assert pool[kind] and all(d["pair"] in ("q", "r") for d in pool[kind])
        assert all(set(d["desc"]) == {d["source"], *d["candidates"]} for d in pool[kind])
    d = pool["any_rank"][0]
    cfg = prompt_config(d["wikis"], "names", {w: {"name": w.upper(), "description": "", "topic": "",
                                                  "domain": f"{w}.org"} for w in (d["wikis"]["source"],
                                                                                   d["wikis"]["target"])})
    p_cfg = prompt_config(states["p"]["cfg"], "names", {w: {"name": w.upper(), "description": "", "topic": "",
                                                           "domain": f"{w}.org"} for w in ("ps", "pt")})
    prompt = instance_prompt(p_cfg, [{**d, "cfg": cfg}], next(iter(extras["p"]["desc"])), [], extras["p"]["desc"])
    assert f"{cfg['source_short']} page:" in prompt.split("Question:")[0]  # the example keeps its own wiki names


def test_training_pairs_weights_and_anchor_tally():
    cfg = lambda s, t: {"cfg": {"source": s, "target": t}}
    states = {"ab": cfg("a", "b"), "ac": cfg("c", "a"), "de": cfg("d", "e")}
    assert training_pairs(states, "ab", "other-pairs") == ["ac", "de"]
    assert training_pairs(states, "ab", "unrelated-pairs") == ["de"]  # ac shares wiki a
    grids = [{"weight_hits": {0.0: (0, 0, 5, 10), 1.0: (0, 0, 6, 10)}},
             {"weight_hits": {0.0: (0, 0, 9, 10), 1.0: (0, 0, 2, 10)}}]
    assert pooled_weight(grids) == 0.0 and pooled_weight([{"weight_hits": {}}]) == 1.0
    X = np.array([[0.2, 0.6, 0.0] + [0.0] * (len(FEATURES) - 3), [0.4, np.nan, 0.0] + [0.0] * (len(FEATURES) - 3)])
    st = with_fusion_weight({"X": X, "weight": 1.0, "dense": True}, 0.5)
    assert np.allclose(st["X"][:, FEATURES.index("fused")], [0.4, 0.4]) and X[0, 2] == 0.0
    state = {"gold": {"s1": {"t1b"}, "s2": {"t2"}, "s3": {"t3"}}, "anchors": {"s1": "t1", "s2": "t2", "s3": "t3"}}
    alts = {"s1": ["t1", "t1b"], "s2": ["t2", "t2b"], "s3": ["t3", "t3b"]}
    answers = {"s1": (2, ""), "s2": (2, ""), "s3": (0, "")}  # fixes s1, breaks s2, keeps s3
    assert anchor_tally(state, alts, answers, {"s1", "s2", "s3"}) == (1, 1)
    assert anchor_tally(state, alts, answers, {"s1"}) == (1, 0)


def test_label_free_thresholds_use_only_the_pairs_own_scores():
    pages = [f"s{i:02d}" for i in range(40)]
    router = {s: (0.999 if i < 20 else 0.9) for i, s in enumerate(pages)}
    router["s20"] = 0.95  # top 22: mean 0.9923 >= 0.99; top 23: 0.9883 < 0.99
    mass = {s: (0.01 if i >= 36 else 0.8) for i, s in enumerate(pages)}
    routing = {"router": router, "mass": mass, "ranked": {s: [(f"t{s}", 0.5)] for s in pages}}
    state = {"anchors": {f"a{i}": f"b{i}" for i in range(10)}}
    r = label_free_thresholds(state, routing, accept_target=0.99, budget=0.02)
    assert set(r["accepted"]) == {f"s{i:02d}" for i in range(22)} and r["accept_threshold"] == 0.9
    # expected matches: 36 * 0.8 + 4 * 0.01 + 10 anchors = 38.84; 2% allows 0.78 -> the four 0.01 pages go
    assert r["reject_threshold"] > 0.01 and set(r["llm"]) == {f"s{i:02d}" for i in range(22, 36)}
    assert r["rejected"] == 4 and r["thresholds"] == "label-free"
    assert label_free_thresholds(state, routing, accept_target=0.9999)["accepted"] == {}

