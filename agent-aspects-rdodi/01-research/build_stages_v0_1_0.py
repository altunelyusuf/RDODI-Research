#!/usr/bin/env python3
"""Makes the files of the four stages from the content that is written once.

    python3 build_stages_v0_1_0.py            writes 01-research/*.ttl, 02-domain/*.ttl, 03-document/*.ttl, the draft and figures, 04-interactive-page/*.ttl
    python3 build_stages_v0_1_0.py --check    makes them again in memory and names every file that differs (figures are left out)

The draft (04-interactive-page/agent_aspects_draft_v0_1_0.md) is what CME's chapter render turns into the page and the Word document.
Needs rdflib for nothing: the files are written as text; matplotlib for the figures."""
import os, re, subprocess, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); PKG = os.path.dirname(HERE); sys.path.insert(0, HERE)
import aspects_content_v0_1_0 as C
V, U, DAY = "0.1.0", "0_1_0", "2026-12-31"
q = lambda t: '"' + t.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
SEC = {s["id"]: s for s in C.SECTIONS}; TOP = [s for s in C.SECTIONS if not s["parent"]]; KIDS = {t["id"]: [s for s in C.SECTIONS if s["parent"] == t["id"]] for t in TOP}
CITE = {v[0][1:-1]: k for k, v in C.SRC.items()}
def cited(text):
    out = []
    for g in re.findall(r"\(([^()]*\b(?:19|20)\d\d[^()]*)\)", text):
        for part in g.split(";"):
            k = CITE.get(part.strip())
            if not k: raise SystemExit("no source is called (" + part.strip() + ")")
            if k not in out: out.append(k)
    return out
SRCOF = {s["id"]: cited(" ".join(s["text"])) for s in C.SECTIONS}
for s in C.SECTIONS:
    if not SRCOF[s["id"]]: SRCOF[s["id"]] = [k for c in KIDS.get(s["id"], []) for k in SRCOF[c["id"]]][:4]
def first(i): return SRCOF[i][0]
INV = {s["id"]: "Inv_%03d" % (n + 1) for n, s in enumerate(C.SECTIONS)}
NUM = {}
for a, t in enumerate(TOP, 1):
    NUM[t["id"]] = str(a)
    for b, k in enumerate(KIDS[t["id"]], 1): NUM[k["id"]] = "%d.%d" % (a, b)
PFX = """@prefix as: <http://example.org/rdodi/agent-aspects/domain#> .
@prefix asi: <http://example.org/rdodi/agent-aspects/domain/individuals#> .
@prefix asd: <http://example.org/rdodi/agent-aspects/document#> .
@prefix asp: <http://example.org/rdodi/agent-aspects/page#> .
@prefix ex: <http://example.org/agent-aspects-research#> .
@prefix res: <http://example.org/rdodi/research-ontology#> .
@prefix rdodi-domain: <http://example.org/rdodi/domain-ontology#> .
@prefix doc: <http://example.org/rdodi/document-ontology#> .
@prefix ipo: <http://example.org/rdodi/interactive-page-ontology#> .
@prefix wp: <http://example.org/widget-primitives#> .
@prefix ds: <http://example.org/rdodi/discourse-selection#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix prov: <http://www.w3.org/ns/prov#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""
def pfx(body):
    return "".join(l + "\n" for l in PFX.strip().split("\n") if re.search(r"(?<![\w/#])" + re.escape(l.split()[1]) + r"[A-Za-z_]", body)) + "\n"
def header(iri, title, name, desc, note="0.1.0 (2026-12-31): first version."):
    A = "<http://example.org/rdodi/agent/YusufAltunel>"
    return f"""<{iri}> a owl:Ontology ;
    rdfs:label {q(title + " v" + V)}@en ;
    dcterms:title {q(title + " v" + V)}@en ;
    dcterms:created "{DAY}"^^xsd:date ;
    dcterms:creator {A} ;
    dcterms:description {q(desc)}@en ;
    dcterms:identifier "{name}" ;
    dcterms:license <https://creativecommons.org/licenses/by/4.0/> ;
    dcterms:modified "{DAY}"^^xsd:date ;
    dcterms:publisher {A} ;
    dcterms:rights "Copyright (c) 2026 Yusuf Altunel. Licensed CC BY 4.0."@en ;
    dcterms:rightsHolder {A} ;
    rdfs:comment {q(note)}@en ;
    owl:versionIRI <{iri}/{V}> ;
    owl:versionInfo "{V}" ;
    prov:wasAttributedTo {A} ;
    prov:wasGeneratedBy <http://example.org/rdodi/activity/AgentAspectsRDODIRun_v0_1_0> .
"""
OUT = {}
def put(path, body):
    body = re.sub(r"Pub_([a-z0-9_]+)", lambda m: "Pub_%s_%s" % (m.group(1), C.SRC[m.group(1)][3]), body)      # the year in the name of a source, by which the citation gate finds it
    OUT[path] = pfx(body) + body

# ---------------------------------------------------------------- stage 1
LEV = {1: ("Level_1_Definitive", "definitive"), 2: ("Level_2_High", "high"), 3: ("Level_3_Moderate", "moderate"), 4: ("Level_4_Low", "low")}
b = header("http://example.org/agent-aspects-research", "Aspects of agents, agentic systems and federations: research stage", "agent_aspects_research_v" + U,
    "RDODI stage 1 research file: the sources with their authority levels, five public datasets among them, the concept inventory and the findings on size, complexity, session length, language model, cost, reliability and federation of agents.",
    "0.1.0 (2026-12-31): first version, on the Owner's request of 2026-12-31, 11:15 Istanbul (ruling AS-31 of the agentic-systems package). A research input, not a ruling: it changes no ontology and no tool.")
b += "\n# The four authority levels, restated from the source authority scale 1.1.0 (the gates read the level from this file).\n"
for n, (i, w) in LEV.items(): b += f'res:{i} a res:AuthorityLevel , owl:NamedIndividual ; rdfs:label "level {n}: {w}"@en ; res:levelRank {n} ; skos:notation "{w}" ; dcterms:source "copied from the source authority scale 1.1.0 of the RDODI ecosystem"@en .\n'
b += "\n# ---- the sources ----\n"
for k, (cit, title, who, year, pub, addr, lev, mech, evid, read) in C.SRC.items():
    if mech == C.DATA: mech = "primary source of the research project itself"
    b += f"""ex:Pub_{k} a res:Publication , owl:NamedIndividual ; rdfs:label {q(title)}@en ;
    skos:notation {q(cit)} ; dcterms:date "{year}" ; dcterms:creator {q(who)} ; dcterms:publisher {q(pub)} ; dcterms:source {q(addr)} ;
    res:hasAuthorityLevel res:{LEV[lev][0]} ; res:hasCredentialingMechanism {q(mech)} ; res:hasAuthorityEvidence {q(evid)} ;
    rdfs:comment {q("What the source says, as read: " + read)}@en ;
    res:hasAuthorContext {q(who)} ; res:publicationYear "{year}-01-01T00:00:00Z"^^xsd:dateTime ; res:hasVerificationStatus res:Status_Verified .
"""
b += "\n# ---- the concept inventory: the aspects this research grounds, one for each section; selection rule on the project below ----\n"
for s in C.SECTIONS: b += f'ex:{INV[s["id"]]} a res:InventoryConcept , owl:NamedIndividual ; rdfs:label {q(s["concept"])}@en ; skos:definition {q(s["definition"].split(": ", 1)[1][0].upper() + s["definition"].split(": ", 1)[1][1:])}@en ; res:namedBySource ' + " , ".join("ex:Pub_" + k for k in SRCOF[s["id"]]) + " .\n"
key = lambda t: re.sub(r"\(([^()]*\b20\d\d[^()]*)\)", lambda m: "".join("[%s]" % CITE[p.strip()] for p in m.group(1).split(";")), t)
b += f"""
ex:ResearchProject_AgentAspects a res:ResearchProject , owl:NamedIndividual ; rdfs:label {q(C.TITLE)}@en ;
    dcterms:abstract "Research for the Owner's request of 2026-12-31: there are different aspects of agents, agentic systems and federations, such as size, complexity, session length and the language models used; what do available sources and public datasets say about each of them and about how they act together. The sources are papers of 2024 to 2026, one company report, the four trials of the agentic-systems package, and five public datasets, on which a program of this package answers fixed questions with intervals over tasks."@en ;
    rdfs:comment "Methodology: the web was searched on 2026-12-31 for controlled studies of the number and structure of agents, for studies of long sessions, reliability, mixtures of models and federations, and for public datasets with single runs. A paper is cited only for what was read at its own address; how much was read is on the source. A dataset is used when single runs, their outcome or their length are open without an account; one dataset on federations that asks for access was left out. The questions put to the data are in the program beside this file. Papers that test a system of their own authors are marked as such. Several papers are cited for one point each; no claim of completeness is made."@en ;
    rdfs:comment "Selection rule of the inventory: a concept is listed when it is an aspect of agents, of an agentic system or of a federation for which a source read here gives a measured value or a named finding. Terms a paper uses for its own method are left out."@en ;
"""
for t in TOP:
    body = " ".join(key(" ".join(x["text"])) + " Limits: " + x["how"] for x in [t] + KIDS[t["id"]])
    b += f"    rdfs:comment {q('Findings, ' + t['label'] + ': ' + body)}@en ;\n"
b += "    res:hasInventoryConcept " + " , ".join("ex:" + INV[s["id"]] for s in C.SECTIONS) + " ;\n    rdfs:member " + " , ".join("ex:Pub_" + k for k in C.SRC) + " .\n"
put("01-research/agent_aspects_research_v%s.ttl" % U, b)

# ---------------------------------------------------------------- stage 2
SF = "agent_aspects_research_v%s.ttl" % U
der = lambda i: "ex:" + INV[i] + "".join(" , ex:Pub_" + k for k in SRCOF[i])
REL = [("addsTokensTo", "adds tokens to", "AgentCount", "Tokens", "Links a number of agents to the tokens the work takes; each agent brings a context of its own that has to be read."),
 ("sharedOutBy", "shared out by", "Divisibility", "Coordination", "Links the parts of a task that can run side by side to the structure that shares them out; without such parts the structure costs and does not help."),
 ("spreadsErrorsAs", "spreads errors as", "Coordination", "FailureModes", "Links a coordination structure to a way of failing that spreads through it."),
 ("chosenBy", "chosen by", "Load", "Capability", "Links a set of tools and skills to the language model that has to choose among them."),
 ("lengthenedBy", "lengthened by", "TaskLength", "Capability", "Links a task length to the capability of the model that moved the limit to it."),
 ("lowersConsistencyOf", "lowers consistency of", "NeededSteps", "Consistency", "Links needed steps to the consistency of repeated runs, which falls as they grow."),
 ("fillsContext", "fills context", "Steps", "Context", "Links the steps of a session to the context they fill."),
 ("condensedInto", "condensed into", "Context", "Memory", "Links a context to the memory it is condensed into when the session ends or the context is full."),
 ("endsAt", "ends at", "Autonomy", "Steps", "Links the time an agent works alone to the steps it takes in that time."),
 ("assignsRolesIn", "assigns roles in", "Mixture", "Coordination", "Links a mixture of models to the structure whose roles they fill."),
 ("entersInto", "enters into", "Tokens", "CostPerSuccess", "Links the tokens of a run to the cost of a solved task."),
 ("countsFailuresOf", "counts failures of", "CostPerSuccess", "Consistency", "Links the cost of a solved task to the consistency that decides how many failures are paid for."),
 ("noticedBy", "noticed by", "FailureModes", "Checking", "Links a way of failing to the check that notices it."),
 ("reliesOn", "relies on", "SecondParty", "Trust", "Links a second party to the grounds on which it is believed."),
 ("requiresCheck", "requires check", "Trust", "Checking", "Links the trust between parties to the check that has to stand in for it."),
 ("opensUp", "opens up", "Discovery", "FederationSize", "Links the finding of other agents to the number of members it opens up."),
 ("multiplies", "multiplies", "FederationSize", "SecondParty", "Links the number of members to the second parties an agent meets."),
 ("comparesLength", "compares length", "Weight", "TaskLength", "Links the explained share to the task length it is computed for."),
 ("questionsCount", "questions count", "OneOrSeveral", "AgentCount", "Links the claim of a threshold to the number of agents it is about."),
 ("settlesFirst", "settles first", "Choice", "TaskLength", "Links the order of decisions to the aspect that is settled first.")]
b = "# RDODI stage 2: domain ontology, vocabulary. Subject: agent-aspects-rdodi. Input: the stage 1 concept inventory.\n\n" + header("http://example.org/rdodi/agent-aspects/domain", "Agent aspects domain ontology: vocabulary", "agent_aspects_tbox_v" + U,
    "RDODI stage 2 subject taxonomy of the agent-aspects-rdodi run: 8 aspects of agents, agentic systems and federations and 24 narrower aspects below them, with object properties for the relations the research states.")
for s in C.SECTIONS:
    up = f"\n    rdfs:subClassOf as:{s['parent']} ;" if s["parent"] else ""
    b += f"""
as:{s['id']} a owl:Class ;{up}
    rdfs:label {q(s['label'])}@en ;
    skos:altLabel {q(s['concept'])}@en ;
    skos:definition {q(s['definition'])}@en ;
    dcterms:source {q(SF + '#ex:' + INV[s['id']])}@en ;
    prov:wasDerivedFrom {der(s['id'])} .
"""
b += "\nas:Size owl:disjointWith as:Cost , as:Model , as:Session .\nas:Cost owl:disjointWith as:Model , as:Session .\n"
for p, l, d, r, t in REL:
    b += f"""
as:{p} a owl:ObjectProperty ;
    rdfs:label {q(l)}@en ;
    rdfs:domain as:{d} ;
    rdfs:range as:{r} ;
    skos:definition {q(t)}@en ;
    dcterms:source {q(SF + '#ex:' + INV[d] + ', #ex:' + INV[r])}@en ;
    prov:wasDerivedFrom ex:{INV[d]} , ex:{INV[r]} .
"""
put("02-domain/agent_aspects_tbox_v%s.ttl" % U, b)
EXM = {"AgentCount": "Four agents on a problem in algebra", "Coordination": "Team with a leader in the study of 260 configurations", "Load": "Flat library of two hundred skills", "TaskLength": "Task of 4 to 16 hours in the METR runs", "NeededSteps": "Telephone-support task with seven to twelve needed actions", "Divisibility": "Financial analysis shared out among agents", "Steps": "Software repair run of more than 25 steps", "Context": "Context of 64,000 tokens in the middle coding session", "Memory": "Summary that lost a detail over many sessions", "Autonomy": "Longest coding turn in a thousand", "Capability": "Time horizon of Claude Opus 4.6", "Mixture": "Strong planner with a cheap executor", "Tokens": "2.7 times the tokens on real stories", "CostPerSuccess": "Solved telephone-support task of GPT-4.1 mini", "Consistency": "Four solved runs out of four in shop service", "FailureModes": "Repeating a step", "Checking": "Leader who checks the results of the team", "SecondParty": "Customer who holds some of the tools", "Trust": "Reputation in a public registry of agents", "Discovery": "Directory that nobody asks", "FederationSize": "Network of 64 agents of different owners", "Weight": "Share explained by model and length together", "OneOrSeveral": "Threshold of 45 per cent", "Choice": "Cutting the work before adding agents"}
CQ = ["Which aspects act on the cost of a solved task, and through which relation?", "Which aspect decides whether a structure of several agents helps?", "What is named as limiting the length of task an agent can do?", "Which aspects belong to a federation and to no team with one owner?", "By which relation is a failure noticed, and where is a check required in place of trust?", "Which aspects does a session consist of, and how do they follow from each other?", "Which source grounds each aspect?"]
b = "# RDODI stage 2: domain ontology, individuals.\n\n" + header("http://example.org/rdodi/agent-aspects/domain/abox", "Agent aspects domain ontology: individuals", "agent_aspects_abox_v" + U,
    "RDODI stage 2 exemplar individuals, one for each leaf class, each a thing named in a source of the research file, joined by the relations of the vocabulary; and the one domain ontology artifact with its competency questions, source provenance and scope of reuse.")
b += f"""
asi:AgentAspectsDomainOntology a rdodi-domain:DomainOntologyArtifact , owl:NamedIndividual ;
    rdfs:label "Agent aspects domain ontology 0.1.0"@en ;
    skos:definition "The subject ontology of the agent-aspects-rdodi run as a whole: vocabulary, individuals and shapes at version 0.1.0."@en ;
    dcterms:source {q(SF + '#ex:ResearchProject_AgentAspects')}@en ;
    rdodi-domain:derivedFromResearchSubject ex:ResearchProject_AgentAspects ;
    rdodi-domain:hasCompetencyQuestion asi:CompetencyQuestions ;
    rdodi-domain:hasSourceProvenance asi:SourceProvenance ;
    rdodi-domain:hasReusabilityScope rdodi-domain:RS_GeneralDomain .

asi:CompetencyQuestions a rdodi-domain:CompetencyQuestionSet , owl:NamedIndividual ;
    rdfs:label "Competency questions of the agent aspects domain ontology"@en ;
    rdodi-domain:containsCompetencyQuestion {' , '.join('asi:CQ%d' % (i+1) for i in range(len(CQ)))} .
"""
for i, t in enumerate(CQ, 1): b += f'\nasi:CQ{i} a rdodi-domain:CompetencyQuestion , owl:NamedIndividual ;\n    rdfs:label {q(t)}@en ;\n    rdodi-domain:answeredBy asi:AgentAspectsDomainOntology .\n'
b += f'\nasi:SourceProvenance a rdodi-domain:SourceProvenance , owl:NamedIndividual ;\n    rdfs:label "Source provenance of the agent aspects domain ontology"@en ;\n    skos:definition "The concepts are derived from the sources of the research file; their grouping into eight aspects and the names of the relations are new and are this research\'s own."@en ;\n    dcterms:source {q(SF)}@en .\n'
for i, l in EXM.items():
    rel = "".join(f"    as:{p} asi:Ex_{r} ;\n" for p, _, d, r, _ in REL if d == i)
    b += f"\nasi:Ex_{i} a as:{i} , owl:NamedIndividual ;\n    rdfs:label {q(l)}@en ;\n    skos:definition {q('An instance of ' + SEC[i]['concept'].lower() + ' that the sources measure or name: ' + l[0].lower() + l[1:] + '.')}@en ;\n{rel}    dcterms:source {q(SF + '#ex:Pub_' + first(i))}@en ;\n    prov:wasDerivedFrom ex:{INV[i]} , ex:Pub_{first(i)} .\n"
put("02-domain/agent_aspects_abox_v%s.ttl" % U, b)
tops = " , ".join("as:" + t["id"] for t in TOP)
def props(what, items): return "".join(f'    sh:property [ sh:path {p} ; sh:minCount 1 ; {x}sh:severity sh:Violation ; sh:message {q(what + " " + m)}@en ] ;\n' for p, x, m in items)
b = "# RDODI stage 2: domain ontology, shapes. Run on vocabulary and individuals together, with RDFS inference.\n\n" + header("http://example.org/rdodi/agent-aspects/domain/shacl", "Agent aspects domain ontology: shapes", "agent_aspects_shacl_v" + U,
    "Holds the individuals to the vocabulary: every class and property is labelled, defined and sourced; every class has an exemplar and takes part in a relation, its own or that of a class below it; no individual falls into two unrelated classes; there is one domain ontology artifact.")
b += "\nas:ClassShape a sh:NodeShape ;\n    rdfs:label \"Every aspect is labelled, defined, sourced and exemplified\"@en ;\n    sh:targetClass owl:Class ;\n" + props("Every aspect", [("rdfs:label", "", "has a label."), ("skos:definition", "", "has a definition."), ("dcterms:source", "", "names the research file."), ("prov:wasDerivedFrom", "sh:nodeKind sh:IRI ; ", "links to the concept or source it comes from."), ("[ sh:inversePath rdf:type ]", "", "has an exemplar, its own or one of a class below it.")])
b += '''    sh:sparql [ a sh:SPARQLConstraint ; sh:severity sh:Violation ; sh:message "Every aspect takes part in a relation, its own or that of a class below it; one that does not is unconnected."@en ;
        sh:prefixes <http://example.org/rdodi/agent-aspects/domain/shacl> ;
        sh:select """SELECT $this WHERE { FILTER(STRSTARTS(STR($this), "http://example.org/rdodi/agent-aspects/domain#")) FILTER NOT EXISTS { ?c <http://www.w3.org/2000/01/rdf-schema#subClassOf>* $this . { ?p <http://www.w3.org/2000/01/rdf-schema#domain> ?c } UNION { ?p <http://www.w3.org/2000/01/rdf-schema#range> ?c } } }""" ] .
'''
b += "\nas:PropertyShape a sh:NodeShape ;\n    rdfs:label \"Every relation is labelled, defined, sourced and has one domain and one range\"@en ;\n    sh:targetClass owl:ObjectProperty ;\n" + props("Every relation", [("rdfs:label", "", "has a label."), ("skos:definition", "", "has a definition."), ("dcterms:source", "", "names the research file."), ("rdfs:domain", "sh:maxCount 1 ; ", "has exactly one domain."), ("rdfs:range", "sh:maxCount 1 ; ", "has exactly one range.")])[:-2] + ".\n"
b += f"\nas:ExemplarShape a sh:NodeShape ;\n    rdfs:label \"Every exemplar is labelled, defined, sourced and lies on one line of the taxonomy\"@en ;\n    sh:targetClass {tops} ;\n" + props("Every exemplar", [("rdfs:label", "", "has a label."), ("skos:definition", "", "has a definition."), ("dcterms:source", "", "names its source."), ("prov:wasDerivedFrom", "sh:nodeKind sh:IRI ; ", "links to the concept or source it comes from.")])
b += '''    sh:sparql [ a sh:SPARQLConstraint ; sh:severity sh:Violation ; sh:message "An exemplar belongs to two aspects of which neither is above the other; a relation used outside its domain or range causes this."@en ;
        sh:select """SELECT $this ?c1 ?c2 WHERE { $this a ?c1 , ?c2 . FILTER(STRSTARTS(STR(?c1), "http://example.org/rdodi/agent-aspects/domain#")) FILTER(STRSTARTS(STR(?c2), "http://example.org/rdodi/agent-aspects/domain#")) FILTER(STR(?c1) < STR(?c2)) FILTER NOT EXISTS { ?c1 <http://www.w3.org/2000/01/rdf-schema#subClassOf>* ?c2 } FILTER NOT EXISTS { ?c2 <http://www.w3.org/2000/01/rdf-schema#subClassOf>* ?c1 } }""" ] .

as:SingleArtifactShape a sh:NodeShape ;
    rdfs:label "There is exactly one domain ontology artifact"@en ;
    sh:targetNode rdodi-domain:DomainOntologyArtifact ;
    sh:property [ sh:path [ sh:inversePath rdf:type ] ; sh:minCount 1 ; sh:maxCount 1 ; sh:severity sh:Violation ; sh:message "There is exactly one domain ontology artifact."@en ] .
'''
put("02-domain/agent_aspects_shacl_v%s.ttl" % U, b.replace('        sh:prefixes <http://example.org/rdodi/agent-aspects/domain/shacl> ;\n', ''))

# ---------------------------------------------------------------- stage 3
D = "http://example.org/rdodi/agent-aspects/document"
b = "# RDODI stage 3: document. One section for each class of the stage 2 taxonomy, in its order. A paragraph break in doc:contentText is a blank line.\n\n" + header(D, "Agent aspects document", "agent_aspects_document_v" + U,
    "RDODI stage 3 document of the agent-aspects-rdodi run: one section for each class of the domain ontology, drawn on the findings and sources of the research file. A research input, not a ruling.")
b += f"""
asd:Document_AgentAspects a doc:ReportContent , owl:NamedIndividual ;
    rdfs:label {q(C.TITLE + ': ' + C.SUBTITLE)}@en ;
    dcterms:title {q(C.TITLE + ': ' + C.SUBTITLE)}@en ;
    dcterms:creator "Yusuf Altunel" ; dcterms:created "{DAY}"^^xsd:date ;
    dcterms:abstract {q(' '.join(C.SUMMARY) + ' Most papers behind these statements are preprints that nobody has reviewed; the datasets are open and the computation on them can be repeated.')}@en ;
    skos:definition {q('A report of ' + str(len(C.SECTIONS)) + ' sections on the aspects of agents, agentic systems and federations. Sources: ' + C.SRC['computation'][0] + '.')}@en ;
    dcterms:source ex:ResearchProject_AgentAspects ; dcterms:source {q('Research file 0.1.0; ' + C.SRC['computation'][0])} ;
    prov:wasDerivedFrom ex:ResearchProject_AgentAspects ;
    dcterms:references {' , '.join('ex:Pub_' + k for k in C.SRC)} ;
    dcterms:isPartOf <{D}> .
"""
cits = lambda i: "(" + "; ".join(C.SRC[k][0][1:-1] for k in SRCOF[i]) + ")"
for s in C.SECTIONS:
    i = s["id"]; text = "\n\n".join(s["text"]) + "\n\nHow this is known, and its limits: " + s["how"]
    b += f"""
asd:Section_{i} a doc:TaxonomicSection , owl:NamedIndividual ;
    rdfs:label {q(s['label'])}@en ; doc:sectionTitle {q(s['label'])} ; doc:sectionNumber "{NUM[i]}" ; doc:hierarchyLevel {2 if s['parent'] else 1} ;
    skos:definition {q(s['definition'] + ' Sources: ' + cits(i) + '.')}@en ;
    doc:contentText {q(text)}@en ;{chr(10) + '    doc:hasParentSection asd:Section_' + s['parent'] + ' ;' if s['parent'] else ''}
    dcterms:source as:{i} ; dcterms:source {q('Domain class ' + s['label'] + ' of the stage 2 ontology; ' + cits(i))} ;
    prov:wasDerivedFrom as:{i} ; dcterms:references {' , '.join('ex:Pub_' + k for k in SRCOF[i])} ;
    dcterms:isPartOf <{D}> .
"""
put("03-document/agent_aspects_document_v%s.ttl" % U, b)

# ---------------------------------------------------------------- the draft of the page and the Word document
def run(code): return subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, timeout=60).stdout.rstrip()
slug = lambda i: re.sub(r"(?<!^)(?=[A-Z])", "-", i).lower()
d = [f"Title: {C.TITLE}", "Course: RDODI", "Chapter: 1", f"Subtitle: {C.SUBTITLE}", "", "# Abbreviations"] + [f"- {a}: {t}" for a, t in C.ABBR] + ["", "# References"]
d += [f"- {v[2] if v[2] in v[0] else v[2]} ({v[3]}). {v[1]}. {v[4]} | {v[5]}".replace("Altunel, Yusuf (", "Altunel, Yusuf (") for v in C.SRC.values()]
d += ["", "# Slides", "", f"## opening | {C.TITLE}", "Kind: title",
 "Notes: This page shows what is known on the aspects that make agents, systems of agents and federations succeed or fail. It rests on papers read at their source and on five public datasets that were computed on for this research. Under each text stands a note that says how the statement is known and what limits it. The programs can be changed and run.",
 "", "## parts | Agenda: the eight aspects of this research", "Kind: agenda",
 "Notes: The first two parts look at the system and at the work, the next two at the session and the language model. Then come cost and reliability, and after them federations, where the agents belong to different parties. The last part puts the aspects side by side and ends with an order in which to decide. Each part can be read alone."]
for t in TOP:
    for s in [t] + KIDS[t["id"]]:
        code = "code" in s; d += ["", f"## {slug(s['id'])} | {s['label']}", "Kind: " + ("code" if code else "concept"), "Part: " + t["label"]]
        if code:
            d += ["Goal: " + s["goal"], "```python", s["code"], "```", "```result", run(s["code"]), "```"] + ["Balloon: " + x for x in s["balloon"]]
        else:
            d += ["- " + x for x in s["points"]]
            if s.get("table"): d += ["| " + " | ".join(r) + " |" for r in s["table"]]
            if s.get("flow"): d.append("Flow: " + s["flow"])
            if s.get("picture"): d.append(f"Picture: {s['picture'][0]} | {s['picture'][1]} | drawn for this research from the results of its program" + (" and the figures of Kim et al., 2025" if "divis" in s["picture"][0] else ""))
        d += ["Notes: How this is known, and its limits: " + s["how"] if len(s["how"].split()) <= 132 else "Notes: " + s["how"], "Text: " + s["definition"]] + sum([["", x] for x in ([" ".join(s["points"])] if code else []) + s["text"] + ["How this is known, and its limits: " + s["how"]]], [])
d += ["", "## summary | Summary: what to take from this research", "Kind: summary"] + ["- " + x for x in C.SUMMARY]
d += ["Notes: The four statements differ in strength. The first rests on about 5,000 runs of METR, the second on one large study, two smaller ones and four trials of our own, the third on 23,235 runs. The fourth rests on simulations and one registry, and is the one most likely to change as federations come into real use.",
      "", "## sources | Resources: the papers and the public data", "Kind: resources", "Notes: The first seven entries are the data: our own computation, five public datasets and four trials of the agentic-systems package. The papers follow. Five of them passed peer review; the others are preprints and one company report, and the research file says for each how much of it was read and on which day.", "", "# Questions"]
for n, t, o, w in C.QUESTIONS: d += ["", f"## {n} | {t}"] + [("- [x] " + x[1:]) if x[0] == "*" else "- [ ] " + x for x in o] + ["Why: " + w]
OUT["04-interactive-page/agent_aspects_draft_v%s.md" % U] = "\n".join(d) + "\n"

# ---------------------------------------------------------------- stage 4: the record of the page
WID = [("Tokens", "Price of one more point", "Compute what a team costs for each point it gains", "The multiplier is the ratio of the tokens of the team and of one agent; the price is the difference in tokens over the difference in points."),
 ("CostPerSuccess", "Cost of a solved task with failures", "Compare language models by the cost of a solved task", "The cost of a solved task is never below the cost of a run, and rises when a failure is given a price."),
 ("Consistency", "Four successes in a row against chance", "Tell consistency from a single success rate", "The share expected by chance is the fourth power of the share for one run and lies below the share that was seen."),
 ("OneOrSeveral", "The slope that luck alone makes", "Judge whether a claimed threshold is more than chance", "With no difference between the ways the slope is negative with 20 tasks and near zero with 200.")]
b = "# RDODI stage 4: the record of the interactive page.\n\n" + header("http://example.org/rdodi/agent-aspects/page", "Agent aspects interactive page", "agent_aspects_page_abox_v" + U,
    "RDODI stage 4 record of the interactive page of the agent-aspects-rdodi run, rendered by the chapter render of CME in the default page of the courses: one content region for each section of the document, four programs the reader changes and runs, their constraints, tests and learning objectives.",
    "0.1.0 (2026-12-31): first version. The page uses CME's default page because the Owner named it for this research on 2026-12-31 (ruling AS-31 of the agentic-systems package).")
PG = "asp:Page_AgentAspects"; der_ = "    rdodi-domain:hasSourceProvenance asp:Prov_DerivedFromTheDocument ;\n"; own_ = "    rdodi-domain:hasSourceProvenance asp:Prov_AuthoredForThePage ;\n"
b += f"""
{PG} a ipo:InteractiveHTMLSurface , ipo:Page , owl:NamedIndividual ;
    rdfs:label {q(C.TITLE + ': interactive page')}@en ;
{der_}    ipo:hasContentRegion {' , '.join('asp:Sec_' + s['id'] for s in C.SECTIONS)} ;
    skos:definition "An interactive page that shows the stage 3 document of the agent-aspects-rdodi run in CME's default page: its {len(C.SECTIONS)} sections, its sources, four programs that the reader changes and runs, a quiz, and the reading functions of the courses."@en ;
    dcterms:source asd:Document_AgentAspects .

asp:Prov_DerivedFromTheDocument a rdodi-domain:ReportSubjectInput , owl:NamedIndividual ;
    rdfs:label "Carried over from the stage 3 document"@en ; dcterms:source asd:Document_AgentAspects ;
    skos:definition "The regions carry the titles, texts and citations of the stage 3 document unchanged."@en .

asp:Prov_AuthoredForThePage a rdodi-domain:ReportSubjectInput , owl:NamedIndividual ;
    rdfs:label "Written for the page"@en ; dcterms:source asd:Document_AgentAspects ;
    skos:definition "The programs, their constraints, tests and objectives and the quiz were written for the page; their figures are those of the research file."@en .

asp:Source_AgentAspectsDocument a ipo:SourceDocument , owl:NamedIndividual ;
    rdfs:label {q(C.TITLE)}@en ;
{der_}    ipo:hasLearningObjective {' , '.join('asp:LO_' + w[0] for w in WID)} , {' , '.join('asp:LO_' + t['id'] for t in TOP)} ;
    dcterms:source asd:Document_AgentAspects ;
    skos:definition "The stage 3 document, version 0.1.0, is the source the page presents."@en .
"""
for t in TOP: b += f"\nasp:LO_{t['id']} a ipo:LearningObjective , owl:NamedIndividual ;\n    rdfs:label {q('Say what is known on: ' + t['label'])}@en ;\n{own_}    dcterms:source asd:Section_{t['id']} ;\n    skos:definition {q('A reader who reaches this objective states the main finding on this aspect and what limits it.')}@en .\n"
for s in C.SECTIONS:
    b += f"\nasp:Sec_{s['id']} a ipo:ContentRegion , owl:NamedIndividual ;\n    rdfs:label {q(s['label'])}@en ;\n{der_}    dcterms:identifier \"section {NUM[s['id']]}\" ;\n    dcterms:isPartOf {PG}{' , asp:Sec_' + s['parent'] if s['parent'] else ''} ;\n    dcterms:source asd:Section_{s['id']} , {q('Domain class ' + s['label'] + ' of the stage 2 ontology; ' + cits(s['id']))} ;\n    skos:definition {q(s['definition'] + ' Sources: ' + cits(s['id']) + '.')}@en ;\n    prov:wasDerivedFrom asd:Section_{s['id']} .\n"
TEST = {}
if os.path.isfile(os.path.join(HERE, "test_page_v0_1_0.py")):
    for m in re.finditer(r"(?ms)^def test_(\w+)\(page\):\n.*?(?=^\S|\Z)", open(os.path.join(HERE, "test_page_v0_1_0.py"), encoding="utf8").read()): TEST[m.group(1)] = m.group(0).rstrip()
PASSED = os.path.isfile(os.path.join(PKG, "04-interactive-page", "widget_records.json"))
for i, l, o, c in WID:
    b += f"""
asp:Widget_{i} a ipo:InstructionalWidget , owl:NamedIndividual ;
    rdfs:label {q(l)}@en ;
{own_}    ds:selectionWarrant {q('Primitive: a continuous query, the reader changes a figure and sees the result at once. Discourse feature: the text of the section states a calculation with figures a reader may want to replace.')}@en ;
    ipo:coversLearningObjective asp:LO_{i} ; ipo:demonstratesSubject as:{i} ; wp:demonstratesConcept as:{i} ;
    ipo:enforcesDomainConstraint asp:DC_{i} ; wp:instantiatesPrimitive wp:Primitive_DynamicQueryContinuous ;
    wp:designTestPassed {'true' if PASSED else 'false'} ; dcterms:conformsTo asp:TP_{i} ; dcterms:identifier "{slug(i)}" ; dcterms:isPartOf {PG} ;
    dcterms:references {' , '.join('ex:Pub_' + k for k in SRCOF[i])} ; dcterms:source asd:Section_{i} ;
    skos:definition {q('A program under Lab that the reader changes and runs: ' + SEC[i]['goal'] + '.')}@en .

asp:DC_{i} a wp:DomainConstraint , owl:NamedIndividual ; rdfs:label {q('Constraint: ' + l)}@en ;
{own_}    wp:constraintExpression {q(c)}@en ; dcterms:source asd:Section_{i} .

asp:LO_{i} a ipo:LearningObjective , owl:NamedIndividual ; rdfs:label {q(o)}@en ;
{own_}    dcterms:source asd:Section_{i} ; skos:definition {q('A reader who reaches this objective can do this with figures of the own work: ' + o[0].lower() + o[1:] + '.')}@en .

asp:TP_{i} a wp:TestProcedure , owl:NamedIndividual ; rdfs:label {q('Test: ' + l)}@en ;
{own_}    wp:testCode {q(TEST[i])} ; dcterms:source asd:Section_{i} ;
    skos:definition "Runs the program as the page holds it, then with changed figures, and holds the constraint against what it prints."@en .
"""
b += f"\n<http://example.org/rdodi/page-selection/record/agent_aspects_page_v0_1_0> <http://example.org/rdodi/page-selection#recordForPage> {PG} .\n"
put("04-interactive-page/agent_aspects_page_abox_v%s.ttl" % U, b)

if __name__ == "__main__":
    if "--check" in sys.argv:
        bad = [p for p, t in OUT.items() if not os.path.isfile(os.path.join(PKG, p)) or open(os.path.join(PKG, p), encoding="utf8").read() != t]
        print("the files are the ones the content makes" if not bad else "DIFFERENT: " + ", ".join(bad)); sys.exit(1 if bad else 0)
    for p, t in OUT.items():
        os.makedirs(os.path.dirname(os.path.join(PKG, p)), exist_ok=True); open(os.path.join(PKG, p), "w", encoding="utf8").write(t); print(p, len(t))
