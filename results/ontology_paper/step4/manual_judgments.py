"""Ontology step 4: the verdicts on the 120 sampled cases, written to manual_judgments.csv.

One reader (Claude) judged each case from the class labels, synonyms and named parents in the
sample files (and the LLM's reason), with no other source. The verdicts need checking by a
person before they are cited.

Verdicts by sample:
  outside_*  (a prediction for a class without a reference target)
             equivalent | target broader | target narrower | wrong | unclear
  wrong      (a wrong target for a class the reference maps)
             kgmatch wrong | reference doubtful | both defensible
  none       (the LLM answered none with a reference target shown)
             LLM too strict | both defensible | reference doubtful

usage: manual_judgments.py    -> manual_judgments.csv and printed counts
"""
import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLES = ("outside_neoplas", "outside_ncit", "wrong", "none")

V = {
    # neoplasms: predictions for SNOMED classes without a reference target
    "outside_neoplas-01": ("target broader", "carcinoma is broader than adenocarcinoma"),
    "outside_neoplas-02": ("target broader", "malignant neoplasm is broader than renal cell carcinoma"),
    "outside_neoplas-03": ("equivalent", "glioblastoma is a CNS tumour"),
    "outside_neoplas-04": ("equivalent", "ALCL is a T-cell lymphoma"),
    "outside_neoplas-05": ("target narrower", "the target is grade 1 only; low grade covers G1 and G2"),
    "outside_neoplas-06": ("equivalent", ""),
    "outside_neoplas-07": ("equivalent", "the target's synonym is Lung Mucinous Cystadenocarcinoma"),
    "outside_neoplas-08": ("equivalent", "connective tissue and soft tissue used alike"),
    "outside_neoplas-09": ("equivalent", "SNOMED's 'primary' qualifier; NCIt's lip SCC is primary"),
    "outside_neoplas-10": ("equivalent", ""),
    "outside_neoplas-11": ("unclear", "the target is an AJCC v7 stage class whose synonym equals the source"),
    "outside_neoplas-12": ("target broader", "NCIt's malignant neoplasm covers primary and metastatic"),
    "outside_neoplas-13": ("equivalent", "pancreatic SCC is exocrine"),
    "outside_neoplas-14": ("equivalent", "the target's synonym equals the source"),
    "outside_neoplas-15": ("equivalent", ""),
    "outside_neoplas-16": ("equivalent", ""),
    "outside_neoplas-17": ("equivalent", "SNOMED's 'primary' qualifier"),
    "outside_neoplas-18": ("target broader", "secondary (metastatic) against any malignant neoplasm"),
    "outside_neoplas-19": ("equivalent", ""),
    "outside_neoplas-20": ("target broader", "high grade only against BilIN of any grade"),
    "outside_neoplas-21": ("target broader", "secondary (metastatic) against any malignant neoplasm"),
    "outside_neoplas-22": ("target narrower", "uterine corpus is part of the uterus; near-equivalent"),
    "outside_neoplas-23": ("equivalent", ""),
    "outside_neoplas-24": ("wrong", "labial (lip) mucosa is not buccal (cheek) mucosa"),
    "outside_neoplas-25": ("equivalent", "the target's synonym equals the source"),
    "outside_neoplas-26": ("equivalent", ""),
    "outside_neoplas-27": ("equivalent", "the target's synonym is Familial Cutaneous Melanoma"),
    "outside_neoplas-28": ("target broader", "cerebral meninges against all meninges"),
    "outside_neoplas-29": ("target narrower", "carcinoma is narrower than malignant tumour"),
    "outside_neoplas-30": ("equivalent", ""),
    # NCIt -> DOID: predictions for NCIt classes without a reference target
    "outside_ncit-01": ("equivalent", "DOID synonym soft tissue benign neoplasm"),
    "outside_ncit-02": ("equivalent", "DOID synonym extrahepatic bile duct neoplasm (its label is broader)"),
    "outside_ncit-03": ("target broader", "GACI type 1 against GACI in general"),
    "outside_ncit-04": ("equivalent", "DOID synonym vulvar neoplasm (its label says cancer)"),
    "outside_ncit-05": ("equivalent", ""),
    "outside_ncit-06": ("equivalent", ""),
    "outside_ncit-07": ("equivalent", "DOID synonym Cushing syndrome due to ectopic ACTH secretion"),
    "outside_ncit-08": ("target narrower", "DOID places it under breast carcinoma; NCIt's is any site"),
    "outside_ncit-09": ("equivalent", ""),
    "outside_ncit-10": ("equivalent", "NCIt synonym Mixed Epithelial Carcinoma of Ovary"),
    "outside_ncit-11": ("equivalent", "tumor against adenoma, under DOID's functioning pituitary adenoma"),
    "outside_ncit-12": ("equivalent", "NCIt synonym Acute T Cell Leukemia"),
    "outside_ncit-13": ("equivalent", "DOID synonym equals the source"),
    "outside_ncit-14": ("equivalent", ""),
    "outside_ncit-15": ("equivalent", "DOID synonym Schistosoma mansoni infectious disease"),
    "outside_ncit-16": ("unclear", "DOID's gangliosidosis carries the synonym mucolipidosis type IV"),
    "outside_ncit-17": ("equivalent", ""),
    "outside_ncit-18": ("equivalent", ""),
    "outside_ncit-19": ("equivalent", ""),
    "outside_ncit-20": ("equivalent", ""),
    "outside_ncit-21": ("equivalent", ""),
    "outside_ncit-22": ("wrong", "encephalocele is not parietal foramina; a shared 'cranium bifidum' synonym"),
    "outside_ncit-23": ("equivalent", ""),
    "outside_ncit-24": ("target narrower", "cancer (malignant) against any neoplasm"),
    "outside_ncit-25": ("equivalent", ""),
    "outside_ncit-26": ("equivalent", "DOID synonym growth hormone producing pituitary tumor"),
    "outside_ncit-27": ("target broader", "cancer against carcinoma"),
    "outside_ncit-28": ("equivalent", ""),
    "outside_ncit-29": ("equivalent", "DOID synonym desmoplastic melanoma"),
    "outside_ncit-30": ("equivalent", "DOID synonym fallopian tube neoplasm"),
    # wrong targets for mapped classes
    "wrong-01": ("reference doubtful", "MUTYH-associated polyposis is not familial adenomatous polyposis"),
    "wrong-02": ("both defensible", "SNOMED lists 'Granulosa cell tumor' as a synonym; kgmatch took the adult type"),
    "wrong-03": ("reference doubtful", "achondrogenesis type II is not Grebe acromesomelic dysplasia"),
    "wrong-04": ("kgmatch wrong", "the reference's Acute Leukemia fits the source's synonym"),
    "wrong-05": ("reference doubtful", "kgmatch's target has the same name; reticulosarcoma is another entity"),
    "wrong-06": ("both defensible", "the source's synonyms cover both the variant and the combined class"),
    "wrong-07": ("both defensible", "malignant teratoma and immature teratoma share an ICD-O code"),
    "wrong-08": ("kgmatch wrong", "picked the combined leukemia/lymphoma class over T-ALL"),
    "wrong-09": ("both defensible", "metastatic against stage 4 neuroblastoma; kgmatch's has the same name"),
    "wrong-10": ("reference doubtful", "kgmatch's target has the synonym Lymphomatous Meningitis"),
    "wrong-11": ("both defensible", "AJCC v7 against v6 stage 0 class"),
    "wrong-12": ("kgmatch wrong", "the reference target has the synonym Neoplasm of Pineal Gland"),
    "wrong-13": ("reference doubtful", "kgmatch's mixed-cell lymphoma fits better than lymphosarcoma or lymphoma"),
    "wrong-14": ("both defensible", "both targets carry a synonym equal to a source name"),
    "wrong-15": ("both defensible", "the source's synonym is Ossifying fibroma, kgmatch's target"),
    "wrong-16": ("reference doubtful", "kgmatch's target is the null cell adenoma; the reference is broader"),
    "wrong-17": ("reference doubtful", "the reference follows an odd SNOMED synonym (lymphomatous polyposis)"),
    "wrong-18": ("kgmatch wrong", "epidemic typhus is the specific class; DOID's typhus carries its synonym"),
    "wrong-19": ("kgmatch wrong", "NCIt's neuroendocrine tumor is a subset of neuroendocrine neoplasm"),
    "wrong-20": ("reference doubtful", "kgmatch's metastatic class matches the label; Krukenberg is a subtype"),
    "wrong-21": ("both defensible", "each target drops a different part of the source"),
    "wrong-22": ("reference doubtful", "kgmatch's CIN 1 is the exact class; the reference is low-grade CIN"),
    "wrong-23": ("both defensible", "uncertain behaviour against uncertain malignant potential"),
    "wrong-24": ("kgmatch wrong", "the reference target has the synonym Atypical Mole Syndrome"),
    "wrong-25": ("kgmatch wrong", "auto-accepted the broader amelanotic melanoma over the cutaneous one"),
    "wrong-26": ("kgmatch wrong", "cervix carcinoma is the exact class; cervical cancer is broader"),
    "wrong-27": ("reference doubtful", "kgmatch's high-grade ESS is the same name; undifferentiated sarcoma differs"),
    "wrong-28": ("kgmatch wrong", "islet cell neoplasm is the broader neuroendocrine neoplasm"),
    "wrong-29": ("both defensible", "DOID has two near-identical sex cord-stromal classes"),
    "wrong-30": ("reference doubtful", "nodular is not micronodular basal cell carcinoma"),
    # the LLM answered none with a reference target shown
    "none-01": ("LLM too strict", "the target's synonyms include Islet Cell Cancer"),
    "none-02": ("both defensible", "the target covers eccrine and apocrine mixed tumours"),
    "none-03": ("LLM too strict", "DOID synonym infectious disease"),
    "none-04": ("both defensible", "DOID's label says cancer; NCIt's class is any functioning neoplasm"),
    "none-05": ("LLM too strict", "the target's synonym equals the source; TAM occurs with Down syndrome"),
    "none-06": ("LLM too strict", "the target's synonym is Dermoid"),
    "none-07": ("LLM too strict", "the target's synonym is Fibrous Hamartoma"),
    "none-08": ("reference doubtful", "the reference target is the benign subset"),
    "none-09": ("LLM too strict", "the target's synonym is Buschke-Lowenstein Tumor"),
    "none-10": ("both defensible", "the target's synonym IPSID is the enteric form"),
    "none-11": ("LLM too strict", "an ectopic meningioma is primary"),
    "none-12": ("both defensible", "the target adds BCR-ABL1 positive; its synonym is Ph Negative CML"),
    "none-13": ("LLM too strict", "DOID synonym tumor of the pineal region"),
    "none-14": ("LLM too strict", "near-identical terms"),
    "none-15": ("LLM too strict", "a spelling variant"),
    "none-16": ("LLM too strict", "the source's synonym is Acidophil Adenoma"),
    "none-17": ("LLM too strict", "lethal midline granuloma is by definition sinonasal"),
    "none-18": ("both defensible", "uterine polyp against polyp of the corpus"),
    "none-19": ("LLM too strict", "the source's synonym is Refractory Testicular Cancer"),
    "none-20": ("both defensible", "syndrome against insufficiency"),
    "none-21": ("LLM too strict", "the source's synonym is Basophilic Adenoma"),
    "none-22": ("LLM too strict", "ESRD and end stage renal failure"),
    "none-23": ("LLM too strict", "the target's synonym equals the source"),
    "none-24": ("LLM too strict", "monomorphic adenoma is a salivary gland term"),
    "none-25": ("both defensible", "the source adds malabsorption"),
    "none-26": ("LLM too strict", "the target's synonym is Fibroadenoma"),
    "none-27": ("LLM too strict", "the target's synonym equals the source"),
    "none-28": ("reference doubtful", "sexual disorder does not cover gender identity disorders"),
    "none-29": ("LLM too strict", "external ear cancer"),
    "none-30": ("LLM too strict", "the target's synonym equals the source (a second SNOMED class)"),
}

rows, summary = [], {}
for sample in SAMPLES:
    counts = Counter()
    for line in open(HERE / f"sample_{sample}.jsonl"):
        c = json.loads(line)
        verdict, note = V[c["id"]]
        counts[verdict] += 1
        rows.append({"id": c["id"], "task": c["task"], "cause": c["cause"], "source": c["source"]["label"],
                     "predicted": c["predicted"]["label"] if c["predicted"] else "",
                     "reference": " | ".join(g["label"] for g in c["gold"]), "verdict": verdict, "note": note})
    summary[sample] = dict(counts.most_common())
assert len(rows) == len(V) == 120
with open(HERE / "manual_judgments.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
for sample, counts in summary.items():
    print(f"{sample}: {counts}")
