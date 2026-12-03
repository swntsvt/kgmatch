"""Fast checks that need neither the embedding model nor an LLM."""

from kgmatch import evaluation as ev
from kgmatch.anchors import anchor_candidates, canonical, combine
from kgmatch.ontology import Entity, load_ontology, load_reference, normalise, write_alignment
from kgmatch.phase1_candidates import generate_candidates
from kgmatch.phase2_embeddings import Scored, fuse, verbalise
from kgmatch.phase3_llm import SYSTEM_PROMPT, Tiebreak, _parse, build_prompt, build_tiebreak_prompt
from kgmatch.pipeline import (Thresholds, _best_f1_threshold, apply_tiebreaks, benchmark_scores, contested,
                              gate_anchors, one_to_one, route, split_by_reference)

OWL = """<?xml version="1.0"?>
<rdf:RDF xmlns="http://ex.org/a#" xml:base="http://ex.org/a"
  xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
  xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#"
  xmlns:owl="http://www.w3.org/2002/07/owl#"
  xmlns:oboInOwl="http://www.geneontology.org/formats/oboInOwl#">
  <owl:Class rdf:about="http://ex.org/a#Eye"><rdfs:label>eye</rdfs:label></owl:Class>
  <owl:Class rdf:about="http://ex.org/a#Lid">
    <rdfs:label>Eye_Lid</rdfs:label>
    <rdfs:subClassOf rdf:resource="http://ex.org/a#Eye"/>
    <oboInOwl:hasRelatedSynonym rdf:resource="http://ex.org/a#genid1"/>
    <rdfs:subClassOf><owl:Restriction>
      <owl:onProperty rdf:resource="http://ex.org/a#UNDEFINED_part_of"/>
      <owl:someValuesFrom rdf:resource="http://ex.org/a#Eye"/>
    </owl:Restriction></rdfs:subClassOf>
  </owl:Class>
  <rdf:Description rdf:about="http://ex.org/a#genid1"><rdfs:label>palpebra</rdfs:label></rdf:Description>
  <owl:Class rdf:about="http://www.geneontology.org/formats/oboInOwl#ObsoleteClass"/>
</rdf:RDF>"""

ALIGNMENT = """<?xml version="1.0"?>
<rdf:RDF xmlns="http://knowledgeweb.semanticweb.org/heterogeneity/alignment"
  xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><Alignment>
<map><Cell><entity1 rdf:resource="http://ex.org/a#Eye"/><entity2 rdf:resource="http://ex.org/b#E"/>
<relation>=</relation></Cell></map></Alignment></rdf:RDF>"""


def test_load_ontology_reads_labels_synonyms_parents_and_part_of(tmp_path):
    path = tmp_path / "a.owl"
    path.write_text(OWL)
    entities = load_ontology(path)
    assert set(entities) == {"http://ex.org/a#Eye", "http://ex.org/a#Lid"}  # oboInOwl class dropped
    lid = entities["http://ex.org/a#Lid"]
    assert (lid.label, lid.synonyms, lid.parents, lid.part_of) == ("Eye Lid", ["palpebra"], ["eye"], ["eye"])


def test_load_ontology_can_skip_classes_not_used_in_alignment(tmp_path):
    """Bio-ML 2023+ marks context-only classes use_in_alignment=false: with ``skipped`` they are left
    out (and listed), but still name their subclasses' parents. Without it nothing changes."""
    marked = OWL.replace(
        'xmlns:oboInOwl="http://www.geneontology.org/formats/oboInOwl#">',
        'xmlns:oboInOwl="http://www.geneontology.org/formats/oboInOwl#"\n'
        '  xmlns:ann="http://oaei.ontologymatching.org/bio-ml/ann/">').replace(
        '<owl:Class rdf:about="http://ex.org/a#Eye"><rdfs:label>eye</rdfs:label></owl:Class>',
        '<owl:Class rdf:about="http://ex.org/a#Eye"><rdfs:label>eye</rdfs:label>'
        '<ann:use_in_alignment rdf:datatype="http://www.w3.org/2001/XMLSchema#boolean">false</ann:use_in_alignment>'
        '</owl:Class>')
    path = tmp_path / "marked.owl"
    path.write_text(marked)
    assert set(load_ontology(path)) == {"http://ex.org/a#Eye", "http://ex.org/a#Lid"}
    skipped = set()
    entities = load_ontology(path, skipped=skipped)
    assert set(entities) == {"http://ex.org/a#Lid"} and skipped == {"http://ex.org/a#Eye"}
    assert entities["http://ex.org/a#Lid"].parents == ["eye"]
    plain = tmp_path / "a.owl"
    plain.write_text(OWL)
    skipped = set()
    assert load_ontology(plain, skipped=skipped) == load_ontology(plain) and not skipped


def test_load_ontology_keeps_labelled_classes_of_a_second_namespace(tmp_path):
    """OMIM's phenotypic series live in a second namespace with labels: they are kept, while
    the unlabelled oboInOwl class is still left out."""
    two = OWL.replace(
        '<owl:Class rdf:about="http://www.geneontology.org/formats/oboInOwl#ObsoleteClass"/>',
        '<owl:Class rdf:about="http://www.geneontology.org/formats/oboInOwl#ObsoleteClass"/>\n'
        '  <owl:Class rdf:about="http://ex.org/series/PS1"><rdfs:label>eye series</rdfs:label></owl:Class>')
    path = tmp_path / "two.owl"
    path.write_text(two)
    entities = load_ontology(path)
    assert set(entities) == {"http://ex.org/a#Eye", "http://ex.org/a#Lid", "http://ex.org/series/PS1"}
    assert entities["http://ex.org/series/PS1"].label == "eye series"


def test_load_ontology_reads_ordo_alternative_terms_as_exact_synonyms(tmp_path):
    """ORDO keeps its synonyms in efo:alternative_term (Bio-ML OMIM -> ORDO)."""
    ordo = OWL.replace(
        'xmlns:oboInOwl="http://www.geneontology.org/formats/oboInOwl#">',
        'xmlns:oboInOwl="http://www.geneontology.org/formats/oboInOwl#"\n'
        '  xmlns:efo="http://www.ebi.ac.uk/efo/">').replace(
        '<owl:Class rdf:about="http://ex.org/a#Eye"><rdfs:label>eye</rdfs:label></owl:Class>',
        '<owl:Class rdf:about="http://ex.org/a#Eye"><rdfs:label>eye</rdfs:label>'
        '<efo:alternative_term xml:lang="en">Oculus</efo:alternative_term></owl:Class>')
    path = tmp_path / "ordo.owl"
    path.write_text(ordo)
    eye = load_ontology(path)["http://ex.org/a#Eye"]
    assert (eye.synonyms, eye.exact_synonyms) == (["Oculus"], ["Oculus"])


def test_load_reference(tmp_path):
    path = tmp_path / "ref.rdf"
    path.write_text(ALIGNMENT)
    assert load_reference(path) == {"http://ex.org/a#Eye": {"http://ex.org/b#E"}}


def test_write_alignment_escapes_uris(tmp_path):
    """URIs with XML special characters round-trip and the file stays well-formed XML."""
    import xml.dom.minidom
    src = "http://dbkwik.webdatacommons.org/memory-alpha.wikia.com/resource/Blood_&_Honor"
    odd = 'http://ex.org/b#A<B>"C"'
    path = tmp_path / "alignment.rdf"
    write_alignment([(src, odd, 1.0), ("http://ex.org/a#Eye", "http://ex.org/b#E", 0.5)], path)
    xml.dom.minidom.parse(str(path))
    assert load_reference(path) == {src: {odd}, "http://ex.org/a#Eye": {"http://ex.org/b#E"}}
    assert "Blood_&amp;_Honor" in path.read_text()


def test_normalise():
    assert normalise("Brachial_Artery") == "brachial artery"
    assert normalise("PlantHeight, value!") == "plant height value"


def test_phase1_uses_synonyms():
    sources = {"s1": Entity("s1", "eyelid", ["palpebra"]), "s2": Entity("s2", "heart")}
    targets = {"t1": Entity("t1", "Palpebra"), "t2": Entity("t2", "Heart"), "t3": Entity("t3", "Eye")}
    cands = generate_candidates(sources, targets, top_k=2)
    target, score = cands["s1"][0]
    assert target == "t1" and abs(score - 1.0) < 1e-6  # synonym "palpebra" matches exactly
    assert cands["s2"][0][0] == "t2"


def test_canonical_variants():
    assert canonical("Carcinoma of the Lung") == canonical("lung carcinomas")
    assert canonical("Type II Diabetes Mellitus") == canonical("diabetes mellitus type 2")
    assert canonical("cervical vertebra 4") == canonical("C4 Vertebra")
    assert canonical("Grey Matter") == canonical("gray matter")
    assert canonical("C4 vertebra") != canonical("C5 vertebra")


def test_generic_string_rules_drop_the_hand_written_ones():
    # curated (the default, used by the frozen KG track) keeps the first runs' rules
    assert canonical("cervical vertebra 4", "generic") != canonical("C4 Vertebra", "generic")
    assert canonical("Grey Matter", "generic") != canonical("gray matter", "generic")
    assert canonical("Carcinoma NOS", "generic") == "carcinoma nos"  # "nos" is kept as a word
    assert canonical("Carcinoma NOS") == "carcinoma"
    # the generic, non-lexicon parts stay
    assert canonical("Carcinoma of the Lung", "generic") == canonical("lung carcinomas", "generic")
    assert canonical("Type II Diabetes Mellitus", "generic") == canonical("diabetes mellitus type 2", "generic")


def test_system_prompt_matches_the_first_runs_and_has_a_generic_form():
    from kgmatch.phase3_llm import system_prompt
    assert system_prompt("anatomy") == SYSTEM_PROMPT.format(domain="anatomy")
    generic = system_prompt(None, biomedical=False)
    assert generic.startswith("You are an expert in ontology alignment.") and "biomedical" not in generic


def test_name_from_iris():
    from kgmatch.onto_text import name_from_iris
    assert name_from_iris(["http://mouse.owl#MA_0000001", "http://mouse.owl#MA_0000002"]) == "MA"
    assert name_from_iris(["http://human.owl#NCI_C12219"]) == "NCI"
    assert name_from_iris(["http://ncicb.nci.nih.gov/xml/owl/EVS/Thesaurus.owl#C100051"]) == "Thesaurus"
    assert name_from_iris(["http://purl.obolibrary.org/obo/DOID_0001816"]) == "DOID"
    assert name_from_iris(["http://snomed.info/id/1003406009"]) == "snomed"


def test_prompt_text_styles_carry_no_dataset_words(tmp_path):
    import pytest
    from kgmatch.onto_text import CURATED, GENERIC_QUALIFIERS, prompt_text
    from kgmatch.pipeline import PRESETS, parse_args, set_prompt_text
    S = {"http://mouse.owl#MA_1": Entity("http://mouse.owl#MA_1", "eye", parents=["head"])}
    T = {"http://human.owl#NCI_C1": Entity("http://human.owl#NCI_C1", "Eye")}
    words = ("mouse", "anatomy", "disease", "oncology", "cancer", "neoplasm", "snomed", "thesaurus", "biomedical")
    profiles = {"source": {"name": "Gadget Catalogue", "description": "parts of gadgets", "topic": "gadgets"},
                "target": {"name": "Widget List", "description": "", "topic": "gadgets"}}
    for style in ("placeholder", "names", "generic"):
        text = prompt_text(style, "anatomy", S, T, profiles)
        assert text["qualifiers"] == GENERIC_QUALIFIERS and text["tiebreak_rules"] == () and not text["biomedical"]
        flat = " ".join(str(v) for k, v in text.items() if k != "qualifiers").lower()
        assert not any(w in flat for w in words), (style, flat)
    assert prompt_text("names", None, S, T)["source_name"] == "the MA ontology"
    g = prompt_text("generic", None, S, T, profiles)
    assert g["source_name"] == "the Gadget Catalogue (parts of gadgets)" and g["domain"] == "gadgets"
    assert prompt_text("curated", "ncit-doid", S, T) == {**CURATED["ncit-doid"], "biomedical": True}
    with pytest.raises(ValueError):
        prompt_text("curated", None, S, T)
    # the CLI: placeholder text and generic string rules by default; curated rebuilds the first runs' text
    args = parse_args(["--preset", "ncit-doid", "--no-llm", "--out", str(tmp_path)])
    assert (args.prompt_text, args.string_rules, args.tiebreak_rules) == ("placeholder", "generic", None)
    # step 2's choices (results/ontology_step2): neutral wording, own solved examples, BioLORD everywhere
    assert (args.ignore_rule, args.demos) == ("neutral", "own")
    assert {p["embedding_model"] for p in PRESETS.values()} == {"FremyCompany/BioLORD-2023"}
    set_prompt_text(args, S, T, tmp_path, tmp_path)
    assert (args.source_name, args.domain, args.biomedical) == ("the source ontology", None, False)
    args = parse_args(["--preset", "ncit-doid", "--prompt-text", "curated", "--domain", "x", "--out", str(tmp_path)])
    set_prompt_text(args, S, T, tmp_path, tmp_path)
    assert args.domain == "x" and args.tiebreak_rules == CURATED["ncit-doid"]["tiebreak_rules"]
    assert args.source_name == CURATED["ncit-doid"]["source_name"] and args.biomedical


def test_prompt_wording_and_solved_examples():
    from kgmatch.phase2_embeddings import Scored
    from kgmatch.pipeline import pick_demos
    src, cands = Entity("s", "eye"), [Entity("t1", "Eye"), Entity("t2", "Ear")]
    plain = build_prompt(src, cands, "A", "B")
    assert plain.startswith("Source class from A:") and "species" in plain and "Solved" not in plain
    assert "species" not in build_prompt(src, cands, "A", "B", ignore="neutral")
    demo = build_prompt(src, cands, "A", "B", demos=[(Entity("d", "nose"), [Entity("n", "Nose")], 1)])
    assert demo.startswith("Solved examples:") and 'Answer: {"choice": 1}' in demo
    assert demo.endswith(plain.split("\n\nWhich candidate")[1]) and "Question:\nSource class from A:" in demo
    # one demo of each kind, from validation close calls with a reference target
    sl = lambda *ts: [Scored(t, 0, 0, 0.5) for t in ts]  # noqa: E731
    shortlist = {"a": sl("x", "y"), "b": sl("y", "x"), "c": sl("y", "z"), "d": sl("x"), "e": sl("x")}
    gold = {"a": {"x"}, "b": {"x"}, "c": {"x"}, "e": {"x"}}
    routes = {"a": "llm", "b": "llm", "c": "llm", "d": "llm", "e": "anchor"}
    ents = {k: Entity(k, k) for k in "abcdexyz"}
    picked = pick_demos({"a", "b", "c", "d", "e"}, gold, routes, shortlist, ents, ents, 13)
    assert [(d[0].uri, d[2]) for d in picked] == [("a", 1), ("b", 2), ("c", 0)]


def test_anchor_tiers_and_combine():
    sources = {"s1": Entity("s1", "heart"), "s2": Entity("s2", "lung carcinomas"),
               "s3": Entity("s3", "liver", exact_synonyms=["hepar"]),
               "s4": Entity("s4", "kidney"), "s5": Entity("s5", "Kidneys")}
    targets = {"t1": Entity("t1", "Heart"), "t2": Entity("t2", "Carcinoma of Lung"),
               "t3": Entity("t3", "Hepar"), "t4": Entity("t4", "kidney")}
    tiers = anchor_candidates(sources, targets)
    assert tiers["exact label"] == {"s1": "t1", "s4": "t4"}
    assert tiers["label variant"] == {"s1": "t1", "s2": "t2"}  # s4/s5 collide: not unique
    assert tiers["exact synonym"]["s3"] == "t3"
    anchors = combine(tiers, ["exact label", "exact synonym"])
    assert anchors == {"s1": ("t1", "exact label"), "s4": ("t4", "exact label"),
                       "s3": ("t3", "exact synonym")}


def test_gate_anchors_uses_validation_precision():
    tiers = {"exact label": {f"s{i}": "t" for i in range(20)}, "label variant": {"a": "x"},
             "exact synonym": {f"u{i}": f"g{i}" for i in range(12)}, "synonym variant": {}}
    gold = {**{f"s{i}": {"t"} for i in range(18)}, **{f"u{i}": {f"g{i}"} for i in range(12)}}
    val = set(tiers["exact label"]) | {"a"} | set(tiers["exact synonym"])
    stats = gate_anchors(tiers, gold, val, min_precision=0.95)
    assert not stats["exact label"]["enabled"]      # 18/20 = 0.90
    assert not stats["label variant"]["enabled"]    # too few matches
    assert stats["exact synonym"]["enabled"]        # 12/12


def test_split_by_reference():
    uris = [f"s{i}" for i in range(10)]
    test_gold, val_gold = {"s0": {"t"}, "s1": {"t"}}, {"s2": {"t"}, "s1": {"u"}}
    val, test = split_by_reference(uris, test_gold, val_gold, seed=1)
    assert "s2" in val and {"s0", "s1"} <= test and val | test == set(uris) and not val & test
    assert len(val) == 1 + round(7 * 1 / 3)  # the training share of the unmatched sources


def test_prompts_keep_the_anatomy_wording():
    assert SYSTEM_PROMPT.format(domain="anatomy").startswith("You are an expert in anatomy and")
    prompt = build_prompt(Entity("s", "eye"), [Entity("t", "Eye")], "A", "B")
    assert "qualifier (location, side, layer, number, tissue type)" in prompt


def test_fuse_and_route():
    scored = {"s": [Scored("a", 0.9, 0.5), Scored("b", 0.5, 0.95)]}
    assert [c.target for c in fuse(scored, 0.2)["s"]] == ["b", "a"]
    th = Thresholds({}, 0.5, accept=0.9, margin=0.1, reject=0.5, phase1_only=0.8, phase2_only=0.8)
    assert route("x", [Scored("a", 1, 1, 0.95), Scored("b", 1, 1, 0.80)], {}, th) == "accept"
    assert route("x", [Scored("a", 1, 1, 0.95), Scored("b", 1, 1, 0.90)], {}, th) == "llm"
    assert route("x", [Scored("a", 1, 1, 0.40)], {}, th) == "reject"
    assert route("x", [], {"x": ("t", "exact label")}, th) == "anchor"


def test_one_to_one_keeps_most_confident():
    pred = {"s1": ("t", 0.9, "x"), "s2": ("t", 0.8, "x"), "s3": ("u", 0.5, "x")}
    assert set(one_to_one(pred)) == {"s1", "s3"}


def test_contested_and_tiebreaks():
    pred = {"s1": ("t", 0.9, "phase3-llm"), "s2": ("t", 0.95, "phase3-llm"),
            "s3": ("u", 0.5, "phase3-llm"), "s4": ("v", 0.7, "x"), "s5": ("v", 0.6, "x")}
    assert contested(pred) == {"t": ["s2", "s1"], "v": ["s4", "s5"]}  # most confident first
    settled = apply_tiebreaks(pred, {"t": Tiebreak("t", ["s2", "s1"], "s1", "", ""),
                                     "v": Tiebreak("v", ["s4", "s5"], None, "", "")})
    assert settled == {"s1": ("t", 0.9, "phase3-llm+tiebreak"), "s3": ("u", 0.5, "phase3-llm")}
    assert set(one_to_one(pred)) == {"s2", "s3", "s4"}  # greedy keeps s2, the LLM s1


def test_tiebreak_prompt_and_parse():
    prompt = build_tiebreak_prompt(Entity("t", "lung cancer"), [Entity("a", "Lung Neoplasm"),
                                   Entity("b", "Malignant Lung Neoplasm")], "A", "B",
                                   extra_rules=("Cancer means any malignant neoplasm.",))
    assert prompt.startswith("Target class from B:\n   name: lung cancer")
    assert "[2] name: Malignant Lung Neoplasm" in prompt and "- Cancer means any malignant neoplasm.\n" in prompt
    assert _parse('{"reason": "r", "choice": 2}', 2) == (2, "r")
    assert _parse('{"reason": "r", "choice": 3}', 2)[0] == 0  # out of range means none
    assert _parse("not json", 2) == (0, "unparseable answer")


def test_benchmark_scores_ignore_null_pairs():
    pred = {"s1": ("t1", 1.0, "x"), "s2": ("t9", 1.0, "x"), "s3": ("t3", 1.0, "x"), "s4": ("t4", 1.0, "x")}
    ref, null = {("s1", "t1"), ("s2", "t2")}, {("s3", "t3")}  # s3 is a training mapping, s4 unmatched
    b = benchmark_scores(pred, ref, null)
    assert b["all_predictions"]["tp"] == 1 and b["all_predictions"]["predicted"] == 3  # s3 ignored
    assert b["reference_sources_only"]["predicted"] == 2  # s4 is not a reference source


def test_best_f1_threshold():
    # Two right answers above two wrong ones: cut after the second.
    assert _best_f1_threshold([(0.9, True), (0.8, True), (0.7, False), (0.6, False)], 2) == 0.8


def test_metrics():
    gold = {"s1": {"t1"}, "s2": {"t2"}}
    ranked = {"s1": ["t1", "x"], "s2": ["x", "t2"]}
    assert ev.recall_at_k(ranked, gold, gold, 1) == 0.5
    assert ev.mrr(ranked, gold, gold) == 0.75
    r = ev.precision_recall_f1({"s1": "t1", "s3": "t9"}, gold, ["s1", "s2", "s3"])
    assert (r["precision"], r["recall"]) == (0.5, 0.5)


def test_verbalise():
    e = Entity("u", "eyelid", ["palpebra"], ["eye part"], ["eye"])
    assert verbalise(e) == ("eyelid. Also called palpebra. eyelid is a kind of eye part. "
                            "eyelid is part of eye.")


def test_bioml_2024_presets_mirror_2022():
    """The 2024 presets keep the 2022 settings and swap only the edition folder."""
    from pathlib import Path

    from kgmatch.pipeline import PRESETS
    for task in ("ncit-doid", "neoplas"):
        old, new = PRESETS[task], PRESETS[f"{task}-2024"]
        assert new.keys() == old.keys() and new["embedding_model"] == old["embedding_model"]
        for key in ("source", "target", "reference", "validation_reference"):
            assert Path(new[key]).parts[-3:] == ("2024", *Path(old[key]).parts[-2:])
            assert Path(old[key]).parts[-3] == "2022"


def test_bioml_zenodo_converter(tmp_path):
    """Zenodo's OWL + TSV task folders become source/target/reference/input .rdf, unchanged."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "bioml_zenodo_to_melt", Path(__file__).resolve().parents[1] / "scripts" / "bioml_zenodo_to_melt.py")
    conv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conv)
    zen = tmp_path / "zenodo"
    head = "SrcEntity\tTgtEntity\tScore\n"
    for zdir, (_, src, tgt) in conv.TASKS.items():
        (zen / zdir / "refs_equiv").mkdir(parents=True)
        (zen / zdir / src).write_text(OWL)
        (zen / zdir / tgt).write_text(OWL)
        (zen / zdir / "refs_equiv" / "test.tsv").write_text(head + "http://ex.org/a#Eye\thttp://ex.org/a#Lid\t1.0\n")
        (zen / zdir / "refs_equiv" / "train.tsv").write_text(head + "http://ex.org/a#Lid\thttp://ex.org/a#Eye\t1.0\n")
    assert set(conv.convert(zen, tmp_path / "some", ["omim-ordo"])) == {"omim-ordo"}  # only the named tasks
    report = conv.convert(zen, tmp_path / "out")
    assert set(report) == {"ncit-doid", "snomed.neoplas-ncit.neoplas", "omim-ordo", "snomed.body-fma.body",
                           "snomed.pharm-ncit.pharm"}
    out = tmp_path / "out" / "ncit-doid"
    assert load_reference(out / "reference.rdf") == {"http://ex.org/a#Eye": {"http://ex.org/a#Lid"}}
    assert load_reference(out / "input.rdf") == {"http://ex.org/a#Lid": {"http://ex.org/a#Eye"}}
    assert (out / "source.rdf").read_text() == OWL and report["ncit-doid"]["source_classes"] == 2
