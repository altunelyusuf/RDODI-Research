#!/usr/bin/env python3
"""generate_page_v0_1_0.py - Stage 4 of the agent-skills-rdodi run.

Builds the interactive page with the mechanism the page-selection register chose (the corpus
shell with its instantiation script, RDODI ecosystem 28-interactive-html-surface/08-brsf-corpus-template):

  1. reads the Stage 3 document A-Box, the Stage 2 T-Box and the Stage 1 research file;
  2. writes the corpus (01-corpus-contract/agent_skills_corpus_v0_1_0.json), one entry for each
     of the 55 sections of the document;
  3. runs the ecosystem's instantiation tool on the shell; the shell is never edited by hand;
  4. applies three recorded steps to the instantiated page, because the corpus contract has no
     place for them: (a) the two calls that start engines from a content delivery network at
     load are removed and the three network origins of the optional engines are replaced by a
     scheme that cannot be fetched, so the page makes no network request; (b) one overlay block
     (style and script, below) is appended, which renders each entry as a section of the
     document, builds the navigation over the hierarchy of the sections, shows the abstract, the
     conclusion and recommendation and the references, and mounts the four widgets; (c) nothing else;
  5. writes the page A-Box (agent_skills_page_abox_v0_1_0.ttl).

Every figure a widget shows is declared in WIDGET_FIGURES with the Stage 1 record it is read
from; the generator refuses to build if a figure is not in that record.

  python3 generate_page_v0_1_0.py [--ecosystem /home/claude/ontologies/rdodi-ecosystem]

A widget's design test is recorded as passed in the A-Box only if widget_records.json holds a
pass for the page with the same SHA-256 (the tests are the wp:testCode of the A-Box, run in a browser).
"""
import argparse, datetime, glob, hashlib, json, os, re, subprocess, sys, tempfile
import rdflib
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS, OWL, SKOS, XSD

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
VERSION = "0.1.0"
V = "v0_1_0"
DOC_TTL = os.path.join(PKG, "03-document", "agent_skills_document_%s.ttl" % V)
TBOX_TTL = os.path.join(PKG, "02-domain", "agent_skills_tbox_%s.ttl" % V)
RESEARCH_TTL = os.path.join(PKG, "01-research", "agent_skills_research_%s.ttl" % V)
CORPUS = os.path.join(HERE, "01-corpus-contract", "agent_skills_corpus_%s.json" % V)
PAGE = os.path.join(HERE, "agent_skills_page_%s.html" % V)
ABOX = os.path.join(HERE, "agent_skills_page_abox_%s.ttl" % V)
RECORDS = os.path.join(HERE, "widget_records.json")
SELECTION = os.path.join(HERE, "agent_skills_page_selection_%s.ttl" % V)

DOCO = Namespace("http://example.org/rdodi/document-ontology#")
DCT = Namespace("http://purl.org/dc/terms/")
PROV = Namespace("http://www.w3.org/ns/prov#")
RES = Namespace("http://example.org/rdodi/research-ontology#")
EX = Namespace("http://example.org/agent-skills-research#")
ASK = Namespace("http://example.org/rdodi/agent-skills/domain#")
ASD = Namespace("http://example.org/rdodi/agent-skills/document#")
ASP = Namespace("http://example.org/rdodi/agent-skills/page#")
IPO = Namespace("http://example.org/rdodi/interactive-page-ontology#")
WP = Namespace("http://example.org/widget-primitives#")
DS = Namespace("http://example.org/rdodi/discourse-selection#")
PSEL = Namespace("http://example.org/rdodi/page-selection#")
RDOM = Namespace("http://example.org/rdodi/domain-ontology#")

ln = lambda u: str(u).split("#")[-1]

# ---------------------------------------------------------------------------------------------
# Figures the widgets show. Each: the text shown, the Stage 1 publication it is read from, and
# the exact words of that publication's record (rdfs:comment) that carry it.
# ---------------------------------------------------------------------------------------------
SOURCES = {   # Stage 1 key -> the citation marker the document uses for it
    "li_2026": "(Li, 2026)",
    "nandi_2026": "(Nandi et al., 2026)",
    "anthropic_multiagent_2025": "(Anthropic, 2025)",
    "kim_2025": "(Kim et al., 2025)",
    "skillsbench_2026": "(Li et al., 2026)",
    "vaf_vocab_6_41_0": "(Altunel, 2026b)",
}
WIDGET_FIGURES = [
    # selection accuracy
    ("li_2026", "above 90% correct up to about 20 skills in a flat library"),
    ("li_2026", "falls to about 20% at 200"),
    ("li_2026", "hierarchical routing recovers 37 to 40 points for a small model and 9 to 10 for a larger one at 60 skills or more"),
    # token multipliers
    ("anthropic_multiagent_2025", "agents use about 4 times the tokens of a chat and multi-agent systems about 15 times"),
    ("nandi_2026", "spent 1.4 to 4.7 times the tokens"),
    ("nandi_2026", "13 enterprise procedures"),
    ("li_2026", "53.7% fewer tokens"),
    # the variant algebra terms
    ("vaf_vocab_6_41_0", "mandatory, optional, exclusive: exactly one of its operands appears in a variant"),
    ("vaf_vocab_6_41_0", "dependency: one feature with another"),
]
# What the findings of the research file must say for the decision helper (rdfs:comment of the project).
FINDING_PHRASES = [
    "a second agent is justified by independent parts that can run in parallel, which the sources measure [kim_2025][anthropic_multiagent_2025]",
    "as this research's own addition, by a context that must stay separate or by independence of judgement",
    "otherwise the plain general agent is the default, which neither skills nor more agents reliably beat in the one controlled study [nandi_2026]",
    "a skill is added where a measurement with and without it shows that it helps [skillsbench_2026]",
    "A new domain is not a reason for a new agent; it is a reason for a skill.",
    "A skill every variant needs is mandatory, one loaded on demand is optional, a skill that needs another is a dependency, and a group of skills of which one is to be chosen is exclusive.",
    "This is a possible contribution of our own and is unproven until it is test-driven.",
]

WIDGET_DATA = {
    "selectionAccuracy": {
        "source": {"key": "li_2026", "cite": SOURCES["li_2026"],
                   "standing": "one unreviewed preprint by one author"},
        "smallMax": 20, "large": 200, "hierarchyFrom": 60,
    },
    "tokenMultipliers": {
        "groups": [
            {"id": "chat", "baseline": "a chat", "button": "Against a chat",
             "source": {"key": "anthropic_multiagent_2025", "cite": SOURCES["anthropic_multiagent_2025"],
                        "standing": "a company's engineering report on its own production system"},
             "rows": [{"label": "A single agent", "text": "about 4 times the tokens of a chat", "lo": 4, "hi": 4},
                      {"label": "A multi-agent system", "text": "about 15 times the tokens of a chat", "lo": 15, "hi": 15}],
             "scaleMax": 15, "unit": "times a chat"},
            {"id": "single", "baseline": "the single agent", "button": "Against the single agent",
             "source": {"key": "nandi_2026", "cite": SOURCES["nandi_2026"],
                        "standing": "a controlled study over 13 enterprise procedures, an unreviewed preprint"},
             "rows": [{"label": "Every coordinated arm, multi-agent or skill-augmented",
                       "text": "1.4 to 4.7 times the tokens of the single agent", "lo": 1.4, "hi": 4.7}],
             "scaleMax": 4.7, "unit": "times the single agent"},
            {"id": "mas", "baseline": "the multi-agent system before compilation", "button": "Against the multi-agent system",
             "source": {"key": "li_2026", "cite": SOURCES["li_2026"],
                        "standing": "three reasoning benchmarks, one unreviewed preprint by one author"},
             "rows": [{"label": "One agent with skills, compiled from the multi-agent system",
                       "text": "53.7% fewer tokens than the multi-agent system", "saving": 53.7}],
             "unit": "share of the multi-agent system's tokens"},
        ],
    },
    "agentOrSkill": {
        "questions": [
            {"id": "parallel", "text": "Does the work have independent parts that can run in parallel?",
             "ground": "parallel independent parts", "standing": "measured by the sources",
             "sources": [{"key": "kim_2025", "cite": SOURCES["kim_2025"]},
                         {"key": "anthropic_multiagent_2025", "cite": SOURCES["anthropic_multiagent_2025"]}]},
            {"id": "context", "text": "Must a context stay separate from the rest of the work?",
             "ground": "a context that must stay separate", "standing": "this research's own reading, not measured by a source",
             "sources": []},
            {"id": "judgement", "text": "Is independence of judgement needed, such as a reviewer that did not see the work?",
             "ground": "independence of judgement", "standing": "this research's own reading, not measured by a source",
             "sources": []},
        ],
        "defaultSources": [{"key": "nandi_2026", "cite": SOURCES["nandi_2026"], "for": "the plain general agent as the default"},
                           {"key": "skillsbench_2026", "cite": SOURCES["skillsbench_2026"], "for": "adding a skill only where a measurement with and without it shows that it helps"}],
    },
    "variantToy": {
        "source": {"key": "vaf_vocab_6_41_0", "cite": SOURCES["vaf_vocab_6_41_0"]},
        "skills": [
            {"id": "house-rules", "operator": "mandatory", "note": "every variant needs it"},
            {"id": "pdf-export", "operator": "optional", "note": "loaded on demand"},
            {"id": "table-extract", "operator": "optional", "note": "loaded on demand"},
            {"id": "report-build", "operator": "dependency", "needs": "table-extract", "note": "needs table-extract"},
            {"id": "cite-apa", "operator": "exclusive", "group": "citation style", "note": "one of the citation style group"},
            {"id": "cite-ieee", "operator": "exclusive", "group": "citation style", "note": "one of the citation style group"},
        ],
    },
}
# widget id -> the section (Stage 2 class local name) it is mounted in; None = the conclusion on the Document view
WIDGET_PLACE = {"selectionAccuracy": "SkillSelection", "tokenMultipliers": "AgentArchitectureAndItsCost",
                "agentOrSkill": None, "variantToy": "VariantAlgebraTerm"}

# ---------------------------------------------------------------------------------------------
# Design tests: the wp:testCode of the A-Box. Python for Playwright; each defines test(page) and
# is run against the built page in a headless browser (see the report of the run).
# ---------------------------------------------------------------------------------------------
TEST_CODE = {
"selectionAccuracy": r'''
def test(page):
    # Constraint: an accuracy is shown only at the library sizes the study reports (about 20 or
    # fewer, and 200); between them the widget says "not measured" and shows no percentage.
    page.evaluate("selectPrinciple('SkillSelection')")
    w = page.locator('#detailpane [data-widget="selectionAccuracy"]')
    assert w.count() == 1, "the widget is not inside the Skill Selection section"
    slider = w.locator('input[type=range]'); flat = w.locator('[data-out="flat"]'); hier = w.locator('[data-out="hier"]')
    for n in range(1, 201):
        slider.fill(str(n))
        status, text = flat.get_attribute('data-status'), flat.inner_text()
        if n <= 20:
            assert status == 'reported' and 'bove 90%' in text, (n, status, text)
        elif n < 200:
            assert status == 'not-measured' and 'ot measured' in text and '%' not in text, (n, status, text)
        else:
            assert status == 'reported' and 'bout 20%' in text, (n, status, text)
    box = w.locator('input[type=checkbox]'); box.check()
    for n in (1, 20, 59, 60, 61, 200):
        slider.fill(str(n)); text = hier.inner_text()
        if n >= 60:
            assert hier.get_attribute('data-status') == 'reported' and '37 to 40' in text and '9 to 10' in text, (n, text)
        else:
            assert hier.get_attribute('data-status') == 'not-reported' and '37' not in text and '9 to 10' not in text, (n, text)
    box.uncheck(); assert hier.is_hidden()
''',
"tokenMultipliers": r'''
def test(page):
    # Constraint: figures with different baselines are never on one scale; choosing a baseline
    # shows only the rows of the source that uses it, and names the others without their figures.
    page.evaluate("selectPrinciple('AgentArchitectureAndItsCost')")
    w = page.locator('#detailpane [data-widget="tokenMultipliers"]')
    assert w.count() == 1, "the widget is not inside the Agent Architecture and Its Cost section"
    own = {'chat': ['4', '15'], 'single': ['1.4', '4.7'], 'mas': ['53.7']}
    import re
    for b in ('chat', 'single', 'mas'):
        w.locator('button[data-baseline="%s"]' % b).click()
        rows = w.locator('[data-row]'); assert rows.count() >= 1
        for i in range(rows.count()):
            assert rows.nth(i).get_attribute('data-row') == b, "a row of another baseline is on this scale"
        vals = ' '.join(w.locator('[data-row] .val').all_inner_texts())
        nums = re.findall(r'\d+(?:\.\d+)?', vals)
        assert sorted(nums) == sorted(own[b]), (b, nums)
        scale = w.locator('[data-out="scale"]').inner_text()
        foreign = [x for k in own if k != b for x in own[k]]
        assert not [x for x in re.findall(r'(?<![\w.])\d+(?:\.\d+)?(?!\w)', scale) if x in foreign and x not in own[b]], (b, scale)
        others = w.locator('[data-out="others"]').inner_text()
        assert not re.findall(r'\d+(?:\.\d+)?\s*(?:times|%)', others), "another baseline's figure is shown beside this scale: " + others
        assert w.locator('button[data-baseline="%s"]' % b).get_attribute('aria-pressed') == 'true'
''',
"agentOrSkill": r'''
def test(page):
    # Constraint: a second agent is the answer only if at least one of the three grounds holds;
    # otherwise the plain general agent, plus a skill only where a measurement shows it helps.
    page.evaluate("switchTop('overview')")
    w = page.locator('#view-overview [data-widget="agentOrSkill"]')
    assert w.count() == 1, "the widget is not inside the conclusion"
    import itertools
    qs = ('parallel', 'context', 'judgement')
    for combo in itertools.product(('no', 'yes'), repeat=3):
        for q, a in zip(qs, combo):
            w.locator('input[name="aos-%s"][value="%s"]' % (q, a)).check()
        out = w.locator('[data-out="verdict"]'); verdict, text = out.get_attribute('data-verdict'), out.inner_text()
        if 'yes' in combo:
            assert verdict == 'second-agent', (combo, verdict)
            assert ('kim_2025' in text) == (combo[0] == 'yes'), (combo, text)
            assert ("own reading" in text) == ('yes' in combo[1:]), (combo, text)
        else:
            assert verdict == 'general-agent' and 'plain general agent' in text and 'nandi_2026' in text and 'skillsbench_2026' in text, (combo, text)
''',
"variantToy": r'''
def test(page):
    # Constraint: a selection is an admissible variant iff the mandatory skill is in it, every
    # dependency is met and exactly one skill of the exclusive group is chosen (all 64 selections).
    page.evaluate("selectPrinciple('VariantAlgebraTerm')")
    w = page.locator('#detailpane [data-widget="variantToy"]')
    assert w.count() == 1, "the widget is not inside the Variant Algebra Term section"
    text = w.inner_text()
    assert 'toy example' in text and 'unproven' in text, "the widget does not say that it is a toy example and an unproven reading"
    import itertools
    ids = ['house-rules', 'pdf-export', 'table-extract', 'report-build', 'cite-apa', 'cite-ieee']
    seen = 0
    for bits in itertools.product((False, True), repeat=6):
        sel = dict(zip(ids, bits))
        for i in ids:
            w.locator('input[data-skill="%s"]' % i).set_checked(sel[i])
        expected = sel['house-rules'] and (not sel['report-build'] or sel['table-extract']) and (sel['cite-apa'] != sel['cite-ieee'])
        out = w.locator('[data-out="variant"]')
        assert (out.get_attribute('data-admissible') == 'true') == expected, (sel, out.inner_text())
        if expected: seen += 1
        else: assert w.locator('[data-out="reasons"] li').count() >= 1, sel
    assert seen >= 1
''',
}

# ---------------------------------------------------------------------------------------------
# The overlay appended to the instantiated page (style + script). __DOC__ and __WD__ are filled in.
# ---------------------------------------------------------------------------------------------
OVERLAY_CSS = r'''
/* agent-skills-rdodi document overlay (generate_page_v0_1_0.py). Colours come from the shell's variables. */
#app{grid-template-rows:auto auto auto 1fr auto;}
header.topbar .toolbtn, header.topbar .tag{display:none;}
#llmModeBanner, #interactEngineRow{display:none !important;}
[onclick*="enableWebLLM"],[onclick*="enableEmbeddings"],[onclick*="enableOxigraph"],[onclick*="downloadConversation"],[onclick*="downloadSessionLogZip"],[onclick^="if(confirm("]{display:none !important;}
footer.status > span{display:none;} footer.status > span#docFooter{display:inline;}
#docnav{display:flex;flex-wrap:wrap;gap:4px 6px;padding:6px 12px;background:var(--panel);border-bottom:1px solid var(--line);}
#docnav button{border:1px solid var(--line);background:transparent;color:var(--ink);border-radius:12px;padding:3px 9px;font-size:calc(11.5px * var(--fs, 1));cursor:pointer;min-height:0;}
#docnav button:hover{border-color:var(--navy);}
#docnav button[aria-current="true"]{background:var(--navy);color:#fff;border-color:var(--navy);}
#docnav .dn-num{font-weight:700;margin-right:4px;}
.dtree, .dtree ul{list-style:none;margin:0;padding:0;} .dtree ul{margin-left:14px;border-left:1px dotted #9aa5b5;padding-left:4px;}
.dtree ul[hidden]{display:none;}
.dline{display:flex;align-items:flex-start;gap:2px;}
.drow{flex:1;text-align:left;border:none;background:transparent;color:var(--ink);padding:5px 6px;border-radius:5px;cursor:pointer;font-size:calc(13px * var(--fs, 1));line-height:1.3;min-height:0;}
.drow:hover{background:rgba(120,140,170,.16);} .drow[aria-current="true"]{background:rgba(70,110,180,.2);font-weight:600;}
.drow .dnum{color:var(--sub);font-family:var(--mono);font-size:calc(11px * var(--fs, 1));margin-right:6px;}
.dcaret{flex:none;width:18px;height:18px;margin-top:4px;border:1px solid #9aa5b5;border-radius:3px;background:var(--panel);color:var(--ink);cursor:pointer;font-size:11px;line-height:1;padding:0;min-height:0;}
.dspacer{flex:none;width:18px;}
.docsec h3, .docfront h2{margin:.2em 0 .6em;} .docfront h2{font-size:calc(20px * var(--fs, 1));line-height:1.3;}
.doc-num{color:var(--sub);font-family:var(--mono);margin-right:8px;}
.doc-crumbs{font-size:calc(12px * var(--fs, 1));color:var(--sub);margin-bottom:4px;}
.doc-crumbs button, .doc-link{border:none;background:none;color:var(--navy);cursor:pointer;padding:0;font:inherit;text-decoration:underline;min-height:0;}
[data-theme="dark"] .doc-crumbs button, [data-theme="dark"] .doc-link{color:var(--gold-lt);}
.doc-body p{max-width:78ch;line-height:1.55;margin:.2em 0 .9em;font-size:calc(14.5px * var(--fs, 1));}
.doc-children{margin-top:12px;} .doc-foot{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px;padding-top:10px;border-top:1px solid var(--line);}
.doc-foot button, .doc-contents button{border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:7px;padding:6px 11px;cursor:pointer;font-size:calc(12.5px * var(--fs, 1));}
.doc-foot button:hover, .doc-contents button:hover{border-color:var(--navy);}
.doc-contents ol{margin:.3em 0;padding-left:0;list-style:none;display:grid;gap:6px;}
.doc-contents button{width:100%;text-align:left;}
.rw{margin:14px 0 6px;border:1px solid var(--line);border-left:4px solid var(--gold);border-radius:8px;padding:12px 14px;background:rgba(176,138,46,.06);max-width:86ch;}
.rw h4{margin:0 0 2px;font-size:calc(14.5px * var(--fs, 1));text-transform:none;letter-spacing:0;color:var(--ink);} .rw .rw-kicker{font-size:calc(11px * var(--fs, 1));text-transform:uppercase;letter-spacing:.5px;color:var(--sub);}
.rw p{margin:.4em 0;font-size:calc(13.5px * var(--fs, 1));line-height:1.5;} .rw .rw-src{font-size:calc(12px * var(--fs, 1));color:var(--sub);}
.rw .rw-key{font-family:var(--mono);font-size:.92em;border:1px solid var(--line);border-radius:4px;padding:0 4px;white-space:nowrap;}
.rw label{font-size:calc(13.5px * var(--fs, 1));} .rw input[type=range]{width:100%;max-width:520px;}
.rw .rw-out{border:1px solid var(--line);border-radius:6px;padding:8px 10px;margin:8px 0;background:var(--panel);}
.rw .rw-out[data-status="not-measured"], .rw .rw-out[data-status="not-reported"]{border-style:dashed;}
.rw .rw-flag{display:inline-block;font-size:calc(11px * var(--fs, 1));font-weight:700;border-radius:10px;padding:1px 8px;margin-right:6px;border:1px solid currentColor;}
.rw .rw-flag.reported{color:#2f7a4f;} .rw .rw-flag.unmeasured{color:#a05a1a;} .rw .rw-flag.no{color:#a03a3a;}
.rw-strip{position:relative;height:34px;max-width:520px;margin:6px 0 20px;border:1px solid var(--line);border-radius:4px;background:repeating-linear-gradient(45deg,transparent 0 6px,rgba(160,90,26,.22) 6px 8px);}
.rw-strip .seg-small{position:absolute;left:0;top:0;bottom:0;background:#2f7a4f;opacity:.75;}
.rw-strip .seg-large{position:absolute;right:0;top:0;bottom:0;width:4px;background:#a03a3a;}
.rw-strip .mark{position:absolute;top:-4px;bottom:-4px;width:2px;background:var(--ink);}
.rw-strip .tick{position:absolute;top:100%;font-size:calc(11px * var(--fs, 1));color:var(--sub);transform:translateX(-50%);white-space:nowrap;}
.rw-btns{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0;}
.rw-btns button{border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:7px;padding:6px 11px;cursor:pointer;font-size:calc(12.5px * var(--fs, 1));}
.rw-btns button[aria-pressed="true"]{background:var(--navy);color:#fff;border-color:var(--navy);}
.rw-bar{display:grid;grid-template-columns:minmax(120px,34%) 1fr;gap:4px 10px;align-items:center;margin:8px 0;}
.rw-bar .track{position:relative;height:16px;background:rgba(120,140,170,.18);border-radius:3px;}
.rw-bar .fill{position:absolute;top:0;bottom:0;background:var(--navy);border-radius:3px;min-width:3px;}
.rw-bar .fill.saved{background:repeating-linear-gradient(45deg,transparent 0 5px,rgba(47,122,79,.55) 5px 7px);border:1px dashed #2f7a4f;}
[data-theme="dark"] .rw-bar .fill{background:var(--gold-lt);}
.rw-bar .val{grid-column:2;font-size:calc(12.5px * var(--fs, 1));}
.rw fieldset{border:1px solid var(--line);border-radius:6px;margin:8px 0;padding:6px 10px;} .rw legend{font-size:calc(13px * var(--fs, 1));font-weight:600;padding:0 4px;}
.rw fieldset label{margin-right:14px;} .rw .rw-note{font-size:calc(12px * var(--fs, 1));color:var(--sub);}
.rw table{border-collapse:collapse;margin:6px 0;} .rw td, .rw th{padding:4px 10px 4px 0;text-align:left;font-size:calc(13px * var(--fs, 1));vertical-align:top;}
.rw ul{margin:.3em 0;padding-left:1.2em;font-size:calc(13.5px * var(--fs, 1));}
[data-theme="dark"] aside#explorer{background:var(--panel);}
@media(max-width:1000px){#docnav{padding:5px 8px;gap:3px 4px;} #docnav button{padding:2px 7px;}}
'''

OVERLAY_JS = r'''
/* agent-skills-rdodi document overlay (generate_page_v0_1_0.py): renders the corpus entries as the
   sections of the Stage 3 document and mounts the four widgets. Appended after the shell's own script. */
(function(){
'use strict';
const DOC = __DOC__;
const WD = __WD__;
const esc = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const paras = t => String(t).split(/\n\n/).map(x => '<p>'+esc(x)+'</p>').join('');
const S = DOC.sections, ORDER = DOC.order;
const byId = id => PRINCIPLES.find(p => p.id === id);
const key = s => '<span class="rw-key">'+esc(s.key)+'</span> '+esc(s.cite);
let current = {view:'abstract', sec:null};

/* ---------- pure logic of the widgets (no DOM) ---------- */
const RW = window.RW = {};
RW.selectionReading = function(n, hierarchy){
  const d = WD.selectionAccuracy;
  let flat;
  if(n <= d.smallMax) flat = {status:'reported', text:'Above 90% correct: the study reports this for flat libraries up to about '+d.smallMax+' skills.'};
  else if(n >= d.large) flat = {status:'reported', text:'About 20% correct at '+d.large+' skills.'};
  else flat = {status:'not-measured', text:'No figure is recorded at this size. The research file records one figure up to about '+d.smallMax+' skills and one at '+d.large+', and nothing between them; no value is estimated here.'};
  let hier = null;
  if(hierarchy){
    hier = n >= d.hierarchyFrom
      ? {status:'reported', text:'Reported for '+d.hierarchyFrom+' skills or more: routing through a hierarchy recovers 37 to 40 points for a small model and 9 to 10 points for a larger one. The accuracy that results at a given size is not recorded.'}
      : {status:'not-reported', text:'The recovery by a hierarchy is reported only for '+d.hierarchyFrom+' skills or more; nothing is recorded for a smaller library.'};
  }
  return {flat, hier};
};
RW.multiplierGroup = function(baseline){
  const groups = WD.tokenMultipliers.groups;
  return {shown: groups.find(g => g.id === baseline), others: groups.filter(g => g.id !== baseline)};
};
RW.agentOrSkill = function(ans){
  const grounds = WD.agentOrSkill.questions.filter(q => ans[q.id]);
  return grounds.length ? {verdict:'second-agent', grounds} : {verdict:'general-agent', grounds:[]};
};
RW.variantCheck = function(selected){
  const sk = WD.variantToy.skills, has = id => selected.indexOf(id) >= 0, reasons = [];
  sk.filter(s => s.operator === 'mandatory' && !has(s.id)).forEach(s => reasons.push('The mandatory skill '+s.id+' is missing.'));
  sk.filter(s => s.operator === 'dependency' && has(s.id) && !has(s.needs)).forEach(s => reasons.push('The skill '+s.id+' needs '+s.needs+', which is not selected (dependency).'));
  const groups = {}; sk.filter(s => s.operator === 'exclusive').forEach(s => { (groups[s.group] = groups[s.group] || []).push(s.id); });
  Object.keys(groups).forEach(g => { const c = groups[g].filter(has).length;
    if(c === 0) reasons.push('No skill of the exclusive group "'+g+'" is selected; the exclusive operator asks for exactly one.');
    else if(c > 1) reasons.push('More than one skill of the exclusive group "'+g+'" is selected; the exclusive operator asks for exactly one.'); });
  return {admissible: reasons.length === 0, reasons};
};

/* ---------- the widgets ---------- */
const MOUNT = {};
MOUNT.selectionAccuracy = function(el){
  const d = WD.selectionAccuracy, pct = n => (100*(n-1)/(d.large-1)).toFixed(2)+'%';
  el.innerHTML = '<div class="rw-kicker">Try it &middot; selection from a flat skill library</div>'+
    '<h4>How often is the right skill chosen as the library grows?</h4>'+
    '<p><label for="rw-sel-n">Size of the flat library: <b data-user-input="1" data-out="n"></b> skills</label><br>'+
    '<input type="range" id="rw-sel-n" min="1" max="'+d.large+'" step="1" value="'+d.smallMax+'" aria-describedby="rw-sel-flat"></p>'+
    '<div class="rw-strip" aria-hidden="true"><div class="seg-small" style="width:'+pct(d.smallMax)+'"></div><div class="seg-large"></div><div class="mark" data-out="mark"></div>'+
    '<span class="tick" style="left:'+pct(d.smallMax)+'">about '+d.smallMax+'</span><span class="tick" style="left:'+pct(d.hierarchyFrom)+'">'+d.hierarchyFrom+'</span><span class="tick" style="left:100%;transform:translateX(-100%)">'+d.large+'</span></div>'+
    '<p class="rw-note">Solid: the sizes at which the study reports a figure. Hatched: sizes at which the research file records no figure.</p>'+
    '<div class="rw-out" id="rw-sel-flat" data-out="flat" role="status" aria-live="polite"></div>'+
    '<p><label><input type="checkbox" data-in="hier"> Route requests through a hierarchy of skills</label></p>'+
    '<div class="rw-out" data-out="hier" role="status" aria-live="polite" hidden></div>'+
    '<p class="rw-src">Source: '+key(d.source)+', '+esc(d.source.standing)+'. The figures are indications, not settled results.</p>';
  const slider = el.querySelector('input[type=range]'), box = el.querySelector('[data-in="hier"]');
  const flag = st => st === 'reported' ? '<span class="rw-flag reported">Reported</span>' : '<span class="rw-flag unmeasured">Not measured</span>';
  const draw = () => { const n = parseInt(slider.value,10), r = RW.selectionReading(n, box.checked);
    el.querySelector('[data-out="n"]').textContent = n;
    el.querySelector('[data-out="mark"]').style.left = pct(n);
    const f = el.querySelector('[data-out="flat"]'); f.dataset.status = r.flat.status; f.innerHTML = flag(r.flat.status)+esc(r.flat.text);
    const h = el.querySelector('[data-out="hier"]'); h.hidden = !r.hier;
    if(r.hier){ h.dataset.status = r.hier.status; h.innerHTML = (r.hier.status === 'reported' ? '<span class="rw-flag reported">Reported</span>' : '<span class="rw-flag unmeasured">Not reported</span>')+esc(r.hier.text); } };
  slider.addEventListener('input', draw); box.addEventListener('change', draw); draw();
};
MOUNT.tokenMultipliers = function(el){
  const groups = WD.tokenMultipliers.groups;
  el.innerHTML = '<div class="rw-kicker">Try it &middot; what the token figures are measured against</div>'+
    '<h4>Token cost of an architecture, one baseline at a time</h4>'+
    '<p>The three sources measure against three different baselines, so their figures cannot be placed on one scale. Choose a baseline to see the figures stated against it.</p>'+
    '<div class="rw-btns" role="group" aria-label="Baseline">'+groups.map(g => '<button type="button" data-baseline="'+g.id+'" aria-pressed="false">'+esc(g.button)+'</button>').join('')+'</div>'+
    '<div class="rw-out" data-out="scale" role="status" aria-live="polite"></div>'+
    '<div class="rw-note" data-out="others"></div>';
  const draw = id => { const r = RW.multiplierGroup(id), g = r.shown;
    el.querySelectorAll('button[data-baseline]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.baseline === id)));
    let rows = '';
    g.rows.forEach(row => {
      if(row.saving !== undefined){
        rows += '<div class="rw-bar" data-row="'+g.id+'"><div>The multi-agent system (the baseline)</div><div class="track"><div class="fill" style="left:0;width:100%"></div></div>'+
                '<div>'+esc(row.label)+'</div><div class="track"><div class="fill" style="left:0;width:'+(100-row.saving)+'%"></div><div class="fill saved" style="left:'+(100-row.saving)+'%;width:'+row.saving+'%"></div></div>'+
                '<div class="val">'+esc(row.text)+' (the hatched part)</div></div>';
      } else {
        const left = row.lo === row.hi ? 0 : 100*row.lo/g.scaleMax, width = row.lo === row.hi ? 100*row.hi/g.scaleMax : 100*(row.hi-row.lo)/g.scaleMax;
        rows += '<div class="rw-bar" data-row="'+g.id+'"><div>'+esc(row.label)+'</div><div class="track"><div class="fill" style="left:'+left.toFixed(2)+'%;width:'+width.toFixed(2)+'%"></div></div><div class="val">'+esc(row.text)+(row.lo === row.hi ? '' : ' (a range, not one value)')+'</div></div>';
      }
    });
    el.querySelector('[data-out="scale"]').innerHTML = '<p><b>Baseline: '+esc(g.baseline)+'.</b> Scale: '+esc(g.unit)+'.</p>'+rows+
      '<p class="rw-src">Source: '+key(g.source)+', '+esc(g.source.standing)+'.</p>';
    el.querySelector('[data-out="others"]').innerHTML = 'Not on this scale, because they are measured against another baseline: '+
      r.others.map(o => esc(o.source.cite)+', against '+esc(o.baseline)).join('; ')+'.';
  };
  el.querySelectorAll('button[data-baseline]').forEach(b => b.addEventListener('click', () => draw(b.dataset.baseline)));
  draw(groups[0].id);
};
MOUNT.agentOrSkill = function(el){
  const d = WD.agentOrSkill;
  el.innerHTML = '<div class="rw-kicker">Try it &middot; a decision helper</div><h4>Agent or skill?</h4>'+
    '<p>The first recommendation gives three grounds for a second agent. Answer for the work you have in mind.</p>'+
    d.questions.map(q => '<fieldset><legend>'+esc(q.text)+'</legend>'+
      '<label><input type="radio" name="aos-'+q.id+'" value="no" checked> No</label><label><input type="radio" name="aos-'+q.id+'" value="yes"> Yes</label>'+
      '<div class="rw-note">Standing of this ground: '+esc(q.standing)+(q.sources.length ? ' '+q.sources.map(key).join(' ') : '')+'.</div></fieldset>').join('')+
    '<div class="rw-out" data-out="verdict" role="status" aria-live="polite"></div>'+
    '<p class="rw-note">A new domain is not a reason for a new agent; it is a reason for a skill. The helper restates the recommendation; it decides nothing.</p>';
  const draw = () => { const ans = {}; d.questions.forEach(q => { const c = el.querySelector('input[name="aos-'+q.id+'"]:checked'); ans[q.id] = !!c && c.value === 'yes'; });
    const r = RW.agentOrSkill(ans), out = el.querySelector('[data-out="verdict"]'); out.dataset.verdict = r.verdict;
    out.innerHTML = r.verdict === 'second-agent'
      ? '<p><b>A second agent is justified</b> on '+(r.grounds.length > 1 ? 'these grounds' : 'this ground')+':</p><ul>'+r.grounds.map(g => '<li>'+esc(g.ground)+' ('+esc(g.standing)+(g.sources.length ? ': '+g.sources.map(key).join(' ') : '')+')</li>').join('')+'</ul>'
      : '<p><b>The plain general agent</b>, plus a skill only where a measurement with and without it shows that it helps.</p><ul>'+d.defaultSources.map(s => '<li>'+esc(s.for)+': '+key(s)+'</li>').join('')+'</ul>';
  };
  el.querySelectorAll('input[type=radio]').forEach(i => i.addEventListener('change', draw)); draw();
};
MOUNT.variantToy = function(el){
  const d = WD.variantToy;
  el.innerHTML = '<div class="rw-kicker">Try it &middot; a toy example &middot; this research\'s own unproven reading</div>'+
    '<h4>Is this selection of skills an admissible variant?</h4>'+
    '<p>The library below is invented for this demonstration; it is a toy example, not a result. It applies the reading of this section, which is unproven until it is test-driven: skills are read as features and the operators of the vocabulary '+key(d.source)+' say which selections are admissible.</p>'+
    '<table><thead><tr><th>In the variant</th><th>Skill</th><th>Operator</th><th>Meaning here</th></tr></thead><tbody>'+
    d.skills.map(s => '<tr><td><input type="checkbox" id="rw-var-'+s.id+'" data-skill="'+s.id+'"></td><td><label for="rw-var-'+s.id+'"><code>'+esc(s.id)+'</code></label></td><td>'+esc(s.operator)+'</td><td>'+esc(s.note)+'</td></tr>').join('')+
    '</tbody></table>'+
    '<div class="rw-out" data-out="variant" role="status" aria-live="polite"></div>'+
    '<p class="rw-note">Open point of the reading: two confusable skills that must not be offered together need at most one, where the exclusive operator says exactly one. The toy applies the operator as the vocabulary states it.</p>';
  const draw = () => { const sel = Array.from(el.querySelectorAll('input[data-skill]:checked')).map(i => i.dataset.skill);
    const r = RW.variantCheck(sel), out = el.querySelector('[data-out="variant"]'); out.dataset.admissible = String(r.admissible);
    out.innerHTML = r.admissible ? '<span class="rw-flag reported">Admissible</span>This selection is an admissible variant of the toy library.'
      : '<span class="rw-flag no">Not admissible</span>This selection is not an admissible variant of the toy library:<ul data-out="reasons">'+r.reasons.map(x => '<li>'+esc(x)+'</li>').join('')+'</ul>'; };
  el.querySelectorAll('input[data-skill]').forEach(i => i.addEventListener('change', draw)); draw();
};
function mountAll(){ document.querySelectorAll('.rw[data-widget]').forEach(el => { if(!el.dataset.mounted){ el.dataset.mounted = '1'; MOUNT[el.dataset.widget](el); } }); }

/* ---------- a section of the document ---------- */
function ancestors(id){ const out = []; let p = S[id].parent; while(p){ out.unshift(p); p = S[p].parent; } return out; }
function sectionHTML(p){
  const s = S[p.id], i = ORDER.indexOf(p.id), prev = ORDER[i-1], next = ORDER[i+1];
  const crumbs = ancestors(p.id).map(a => '<button type="button" data-sec="'+a+'">'+esc(S[a].num+' '+S[a].title)+'</button> &rsaquo; ').join('');
  const wid = Object.keys(DOC.widgetPlace).find(w => DOC.widgetPlace[w] === p.id);
  return '<article class="card docsec" data-docsec="'+p.id+'" style="border-left:5px solid var(--cat-'+CATEGORIES[p.cat].css+')">'+
    '<nav class="doc-crumbs" aria-label="Position in the document">'+crumbs+'Section '+esc(s.num)+' of the document</nav>'+
    '<h3><span class="doc-num">'+esc(s.num)+'</span><span data-doc-title="'+p.id+'">'+esc(s.title)+'</span></h3>'+
    '<div class="doc-body" data-doc-text="'+p.id+'">'+paras(p.apply)+'</div>'+
    (wid ? '<div class="widget rw" data-widget="'+wid+'"></div>' : '')+
    (s.children.length ? '<div class="doc-children"><b>Subsections</b><div class="chips">'+s.children.map(c => '<span class="chip" role="button" tabindex="0" data-sec="'+c+'">'+esc(S[c].num+' '+S[c].title)+'</span>').join('')+'</div></div>' : '')+
    '<div class="doc-foot">'+
      (prev ? '<button type="button" data-sec="'+prev+'">&lsaquo; '+esc(S[prev].num+' '+S[prev].title)+'</button>' : '')+
      '<button type="button" data-ask="'+p.id+'">Ask the console about '+esc(s.title)+'</button>'+
      (next ? '<button type="button" data-sec="'+next+'">'+esc(S[next].num+' '+S[next].title)+' &rsaquo;</button>' : '<button type="button" data-view="references">References &rsaquo;</button>')+
    '</div></article>';
}
window.principleDetailHTML = sectionHTML;

/* ---------- the Document view: title, abstract, conclusion and recommendation, contents ---------- */
function frontHTML(){
  return '<article class="card docfront"><div class="pnum">Research input &middot; '+esc(DOC.creator)+' &middot; '+esc(DOC.created)+' &middot; document '+esc(DOC.docVersion)+'</div><h2 data-doc-title="document">'+esc(DOC.title)+'</h2></article>'+
    '<article class="card" id="doc-abstract"><h3>Abstract</h3><div class="doc-body" data-doc-text="abstract">'+paras(DOC.abstract)+'</div></article>'+
    '<article class="card" id="doc-conclusion"><h3>Conclusion and recommendation</h3><div class="doc-body" data-doc-text="conclusion">'+paras(DOC.conclusion)+'</div>'+
      '<div class="widget rw" data-widget="agentOrSkill"></div></article>'+
    '<article class="card doc-contents" id="doc-contents"><h3>Sections</h3><ol>'+DOC.tops.map(t => '<li><button type="button" data-sec="'+t+'"><span class="doc-num">'+esc(S[t].num)+'</span>'+esc(S[t].title)+' <span class="rw-note">('+S[t].count+' sections)</span></button></li>').join('')+
      '</ol><p><button type="button" class="doc-link" data-view="references">References ('+DOC.referenceCount+')</button></p></article>'+
    '<article class="card" id="doc-about"><h3>About this page</h3>'+DOC.about.map(x => '<p class="small">'+esc(x)+'</p>').join('')+'</article>';
}

/* ---------- navigation: the tree in the sidebar and the bar of major sections ---------- */
function treeHTML(){
  const node = id => { const s = S[id];
    return '<li><div class="dline">'+(s.children.length ? '<button type="button" class="dcaret" data-tog="'+id+'" aria-expanded="true" aria-label="Collapse or expand '+esc(s.title)+'">&minus;</button>' : '<span class="dspacer"></span>')+
      '<button type="button" class="drow" data-sec="'+id+'"><span class="dnum">'+esc(s.num)+'</span>'+esc(s.title)+'</button></div>'+
      (s.children.length ? '<ul id="dkids-'+id+'">'+s.children.map(node).join('')+'</ul>' : '')+'</li>'; };
  const leaf = (v, t) => '<li><div class="dline"><span class="dspacer"></span><button type="button" class="drow" data-view="'+v+'">'+t+'</button></div></li>';
  return '<div class="exp-toolbar"><button type="button" data-tree="expand">Expand all</button><button type="button" data-tree="collapse">Collapse all</button></div>'+
    '<div class="exp-title">The document ('+ORDER.length+' sections)</div>'+
    '<nav aria-label="Sections of the document"><ul class="dtree">'+leaf('abstract','Abstract')+leaf('conclusion','Conclusion and recommendation')+DOC.tops.map(node).join('')+leaf('references','References')+'</ul></nav>';
}
function navHTML(){
  return '<button type="button" data-view="abstract">Abstract</button><button type="button" data-view="conclusion">Conclusion and recommendation</button>'+
    DOC.tops.map(t => '<button type="button" data-sec="'+t+'"><span class="dn-num">'+esc(S[t].num)+'</span>'+esc(S[t].title)+'</button>').join('')+
    '<button type="button" data-view="references">References</button>';
}
function setTree(open){ document.querySelectorAll('#explorer .dcaret').forEach(c => toggle(c.dataset.tog, open)); }
function toggle(id, open){ const ul = document.getElementById('dkids-'+id), c = document.querySelector('#explorer .dcaret[data-tog="'+id+'"]'); if(!ul) return;
  const o = open === undefined ? ul.hidden : open; ul.hidden = !o; c.setAttribute('aria-expanded', String(o)); c.innerHTML = o ? '&minus;' : '+'; }
function markCurrent(){
  const top = current.sec ? (ancestors(current.sec)[0] || current.sec) : null;
  document.querySelectorAll('#explorer .drow, #docnav button').forEach(b => {
    const inNav = !!b.closest('#docnav');
    const on = b.dataset.sec ? (inNav ? b.dataset.sec === top : b.dataset.sec === current.sec) : (!current.sec && b.dataset.view === current.view);
    if(on) b.setAttribute('aria-current','true'); else b.removeAttribute('aria-current'); });
  if(current.sec){ ancestors(current.sec).forEach(a => toggle(a, true));
    const row = document.querySelector('#explorer .drow[data-sec="'+current.sec+'"]'); if(row && row.offsetParent !== null) row.scrollIntoView({block:'nearest'}); }
}
function goSection(id){ current = {view:'section', sec:id}; _select(id); mountAll(); document.getElementById('main').scrollTop = 0; markCurrent(); closeDrawer(); }
function goView(v){
  current = {view:v, sec:null};
  if(v === 'references'){ switchTop('research'); document.getElementById('main').scrollTop = 0; }
  else { switchTop('overview'); switchSub('overview','main'); const el = document.getElementById(v === 'conclusion' ? 'doc-conclusion' : 'doc-abstract');
    if(v === 'abstract') document.getElementById('main').scrollTop = 0; else if(el) el.scrollIntoView({block:'start'}); }
  markCurrent(); closeDrawer();
}
function closeDrawer(){ if(window.innerWidth <= 1000 && typeof toggleExplorerDrawer === 'function') toggleExplorerDrawer(false); }
window.RW.goSection = goSection; window.RW.goView = goView;

/* ---------- take over the shell's hooks ---------- */
const _select = window.selectPrinciple;
window.selectPrinciple = function(id){ goSection(id); };
const _leftMenu = window.applyLeftMenuVisibility;
window.applyLeftMenuVisibility = function(){ _leftMenu(true); };          // the tree stays visible on every tab
window.updateCountFooter = function(){};
const _switchTop = window.switchTop;
window.switchTop = function(id){ _switchTop(id);
  if(id === 'overview' && (current.sec || !current.view || current.view === 'references')){ current = {view:'abstract', sec:null}; }
  if(id === 'interact'){ current = {view:null, sec:null}; }
  if(id === 'research'){ current = {view:'references', sec:null}; }
  if(id === 'explorer' && !current.sec){ current = {view:'section', sec:window.CURRENT_PRINCIPLE || ORDER[0]}; }
  mountAll(); markCurrent(); };

function init(){
  document.title = DOC.shortTitle+' - interactive page';
  document.querySelector('header.topbar h1').textContent = DOC.shortTitle;
  const nav = document.createElement('nav'); nav.id = 'docnav'; nav.setAttribute('aria-label','Major sections of the document'); nav.innerHTML = navHTML();
  document.getElementById('toptabs').after(nav);
  const ex = document.getElementById('explorer'); ex.innerHTML = treeHTML();
  document.getElementById('sub-overview-main').innerHTML = frontHTML();
  const fw = document.querySelector('#view-overview .subtabs button[data-sub="frameworks"]'); if(fw) fw.hidden = true;
  const ov = document.querySelector('#view-overview .subtabs button[data-sub="main"]'); if(ov) ov.textContent = 'Document';
  const rg = document.querySelector('#view-interact .subtabs button[data-sub="regression"]'); if(rg) rg.hidden = true;
  const pane = document.getElementById('detailpane'); if(pane) pane.innerHTML = sectionHTML(byId(ORDER[0]));
  // the shell's About and Build views are not offered by this page (no tab leads to them); their one outside link is taken out
  document.querySelectorAll('#view-about a[href], #view-build a[href]').forEach(x => x.removeAttribute('href'));
  const foot = document.querySelector('footer.status'); const sp = document.createElement('span'); sp.id = 'docFooter'; sp.textContent = DOC.footer; foot.appendChild(sp);
  document.addEventListener('click', e => {
    const t = e.target.closest('[data-tog],[data-tree],[data-sec],[data-view],[data-ask]'); if(!t) return;
    if(t.dataset.tog){ toggle(t.dataset.tog); return; }
    if(t.dataset.tree){ setTree(t.dataset.tree === 'expand'); return; }
    if(t.dataset.ask){ askAgentAbout(t.dataset.ask); return; }
    if(t.dataset.sec){ goSection(t.dataset.sec); return; }
    if(t.dataset.view){ goView(t.dataset.view); }
  });
  document.addEventListener('keydown', e => { if((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('.chip[data-sec]')){ e.preventDefault(); goSection(e.target.dataset.sec); } });
  window.applyLeftMenuVisibility();
  mountAll(); markCurrent();
}
if(document.readyState === 'loading') window.addEventListener('DOMContentLoaded', init); else init();
})();
'''

# ---------------------------------------------------------------------------------------------
def highest(pattern):
    fs = glob.glob(pattern)
    if not fs: sys.exit("FAIL: no file matches " + pattern)
    return sorted(fs, key=lambda p: [int(x) for x in re.findall(r"_v(\d+)_(\d+)_(\d+)", p)[-1]])[-1]

def load():
    d = Graph(); d.parse(DOC_TTL, format="turtle")
    t = Graph(); t.parse(TBOX_TTL, format="turtle")
    r = Graph(); r.parse(RESEARCH_TTL, format="turtle")
    return d, t, r

def check_figures(r, d):
    """Refuse to build if a figure a widget shows is not in the Stage 1 record it names."""
    bad = []
    for key, phrase in WIDGET_FIGURES:
        text = " ".join(str(o) for o in r.objects(EX["Pub_" + key], RDFS.comment))
        if phrase not in text: bad.append("%s: %r" % (key, phrase))
    findings = " ".join(str(o) for o in r.objects(EX.ResearchProject_AgentSkills, RDFS.comment))
    for phrase in FINDING_PHRASES:
        if phrase not in findings: bad.append("findings: %r" % phrase)
    doc_text = " ".join(str(o) for o in d.objects(None, DOCO.contentText))
    for key, cite in SOURCES.items():
        if (EX["Pub_" + key], RDF.type, RES.Publication) not in r: bad.append("no publication record " + key)
        if cite not in doc_text: bad.append("citation marker %s not in the document" % cite)
    if bad: sys.exit("FAIL: widget figures not grounded in the Stage 1 file:\n  " + "\n  ".join(bad))

def sections(d):
    secs = sorted(d.subjects(RDF.type, DOCO.TaxonomicSection),
                  key=lambda s: [int(x) for x in str(d.value(s, DOCO.sectionNumber)).split(".")])
    out = []
    for s in secs:
        par = d.value(s, DOCO.hasParentSection)
        out.append({"iri": s, "id": ln(d.value(s, PROV.wasDerivedFrom)), "num": str(d.value(s, DOCO.sectionNumber)),
                    "level": int(d.value(s, DOCO.hierarchyLevel)), "title": str(d.value(s, DOCO.sectionTitle)),
                    "label": str(d.value(s, RDFS.label)), "definition": str(d.value(s, SKOS.definition)),
                    "text": str(d.value(s, DOCO.contentText)),
                    "parent": ln(d.value(par, PROV.wasDerivedFrom)) if par is not None else None,
                    "source_text": next((str(o) for o in d.objects(s, DCT.source) if isinstance(o, Literal)), None)})
    return out

def build_corpus(d, t, secs, doc):
    css = ["strategy", "decision", "talent", "process", "collab"]
    by = {s["id"]: s for s in secs}
    def top(s):
        while s["parent"]: s = by[s["parent"]]
        return s["id"]
    cats = {}
    for s in secs:
        if s["parent"] is None: cats[s["id"]] = {"label": s["title"], "css": css[len(cats) % len(css)]}
    principles = [{"id": s["id"], "cat": top(s), "short": s["title"], "tr": "", "n": i + 1, "en": s["definition"], "en_short": s["title"],
                   "apply": s["text"], "fw": [], "reinforces": [], "roles": []} for i, s in enumerate(secs)]
    relations = [{"source": s["id"], "target": s["parent"], "type": "structural", "subtype": "taxonomy",
                  "evidence": "%s is a subclass of %s in the Stage 2 domain ontology." % (s["title"], by[s["parent"]]["title"])}
                 for s in secs if s["parent"]]
    cites = sorted((str(c) for c in d.objects(doc, DOCO.citationText)), key=lambda x: x.lower())
    citations = []
    for i, c in enumerate(cites):
        m = re.search(r"(https?://\S+)$", c)
        citations.append({"n": i + 1, "text": c, **({"url": m.group(1)} if m else {})})
    return {
        "MISSION": "Fewer agents with richer skills. This page lets a reader browse the research input on agent skills section by section, try its four demonstrations and ask questions of its own content.",
        "CATEGORIES": cats, "PRINCIPLES": principles, "FRAMEWORKS": {}, "RELATIONS": relations, "CITATIONS": citations,
        "TOP_TABS": [{"id": "overview", "label": "Document"}, {"id": "explorer", "label": "Sections"},
                     {"id": "interact", "label": "Ask"}, {"id": "research", "label": "References"}],
    }

def instantiate(eco, corpus_path, out_path):
    base = os.path.join(eco, "28-interactive-html-surface", "08-brsf-corpus-template")
    tool = highest(os.path.join(base, "02-tooling", "instantiate_corpus_v*.py"))
    shell = highest(os.path.join(base, "05-source-reference", "lcw_kb_interactive_v*.html"))
    res = subprocess.run([sys.executable, tool, "--source", shell, "--corpus", corpus_path, "--out", out_path],
                         capture_output=True, text=True)
    if res.returncode != 0 or "[OK] wrote" not in res.stdout:
        sys.exit("FAIL: the instantiation tool refused:\n" + res.stdout + res.stderr)
    return tool, shell

NETWORK_ORIGINS = ["https://cdn.jsdelivr.net/", "https://esm.run/", "https://cdnjs.cloudflare.com/"]
AUTOSTART = "enableEmbeddings();\nenableOxigraph();\n"

def overlay(html, doc_json, wd_json):
    if html.count(AUTOSTART) != 1: sys.exit("FAIL: the shell's engine auto-start was not found exactly once; the shell changed")
    html = html.replace(AUTOSTART, "/* removed by generate_page_v0_1_0.py: this page makes no network request (the shell started two engines from a content delivery network here) */\n")
    for o in NETWORK_ORIGINS:
        html = html.replace(o, "offline-by-design:/")
    block = ("<style>" + OVERLAY_CSS + "</style>\n<script>" +
             OVERLAY_JS.replace("__DOC__", doc_json).replace("__WD__", wd_json) + "</script>\n")
    if html.count("</body>") != 1: sys.exit("FAIL: the shell has no single </body>")
    return html.replace("</body>", block + "</body>")

def js_json(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ecosystem", default="/home/claude/ontologies/rdodi-ecosystem")
    a = ap.parse_args()
    d, t, r = load()
    check_figures(r, d)
    doc = next(d.subjects(RDF.type, DOCO.ReportContent))
    secs = sections(d)
    classes = {ln(c) for c in t.subjects(RDF.type, OWL.Class) if str(c).startswith(str(ASK))}
    if {s["id"] for s in secs} != classes or len(secs) != len(classes):
        sys.exit("FAIL: the sections of the document are not one for each class of the Stage 2 T-Box")
    for s in secs:
        if s["title"] != str(t.value(ASK[s["id"]], RDFS.label)): sys.exit("FAIL: title of %s differs from the class label" % s["id"])
    for w, place in WIDGET_PLACE.items():
        if place and place not in classes: sys.exit("FAIL: widget %s is placed in an unknown section %s" % (w, place))

    corpus = build_corpus(d, t, secs, doc)
    os.makedirs(os.path.dirname(CORPUS), exist_ok=True)
    json.dump(corpus, open(CORPUS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    with tempfile.TemporaryDirectory() as tmp:
        raw = os.path.join(tmp, "instantiated.html")
        tool, shell = instantiate(a.ecosystem, CORPUS, raw)
        html = open(raw, encoding="utf-8").read()

    by = {s["id"]: s for s in secs}
    def count(i): return 1 + sum(count(c["id"]) for c in secs if c["parent"] == i)
    docj = {
        "title": str(d.value(doc, DCT.title)), "shortTitle": "Fewer agents with richer skills",
        "creator": str(d.value(doc, DCT.creator)), "created": str(d.value(doc, DCT.created)), "docVersion": VERSION,
        "abstract": str(d.value(doc, DCT.abstract)), "conclusion": str(d.value(doc, DOCO.contentText)),
        "referenceCount": len(corpus["CITATIONS"]),
        "order": [s["id"] for s in secs], "tops": [s["id"] for s in secs if s["parent"] is None],
        "sections": {s["id"]: {"num": s["num"], "title": s["title"], "level": s["level"], "parent": s["parent"],
                               "children": [c["id"] for c in secs if c["parent"] == s["id"]], "count": count(s["id"])} for s in secs},
        "widgetPlace": WIDGET_PLACE,
        "about": [
            "This page is stage four of the RDODI run agent-skills-rdodi. It renders the Stage 3 document of the run, version %s: the abstract, the conclusion and recommendation, the 55 sections (one for each class of the Stage 2 domain ontology, in the order of its taxonomy) and the 20 references. The text of every section is the text of the document; nothing is added to it." % VERSION,
            "Four demonstrations are placed in the sections that introduce their concepts: the selection of a skill from a flat library (Skill Selection), the token cost of an architecture by baseline (Agent Architecture and Its Cost), the choice between a second agent and a skill (Conclusion and recommendation), and a toy example of a skill set as a variant (Variant Algebra Term). Every figure they show is a figure of the Stage 1 research file, shown with its source.",
            "The page was built with the corpus shell of the RDODI ecosystem and its instantiation script, as the page-selection record beside the page states. It is one file and makes no network request: the optional engines of the shell that are fetched from a content delivery network (a live language model, semantic embeddings, the SPARQL store, the Python laboratory and the archive export) are switched off, so the Ask tab answers by term weighting over the 55 sections only.",
            "The document is a research input, not a ruling. Most of its quantitative evidence is unreviewed preprints, so the numbers are indications, not settled results.",
        ],
        "footer": "agent-skills-rdodi - interactive page %s of the Stage 3 document %s - %d sections, %d references - one file, no network request"
                  % (VERSION, VERSION, len(secs), len(corpus["CITATIONS"])),
    }
    html = overlay(html, js_json(docj), js_json(WIDGET_DATA))
    open(PAGE, "w", encoding="utf-8").write(html)
    sha = hashlib.sha256(html.encode("utf-8")).hexdigest()

    write_abox(d, t, r, doc, secs, sha, os.path.basename(tool), os.path.basename(shell))
    print("[OK] corpus  %s" % CORPUS)
    print("[OK] page    %s (%d bytes, %d lines, sha256 %s)" % (PAGE, len(html.encode("utf-8")), html.count("\n") + 1, sha))
    print("[OK] A-Box   %s" % ABOX)
    print("[OK] tool    %s on shell %s" % (os.path.basename(tool), os.path.basename(shell)))

# ---------------------------------------------------------------------------------------------
LEARNING_OBJECTIVES = [   # (local name, label, definition, source section, covered by widget)
    ("LO_SkillAndItsParts", "Describe an agent skill and its parts",
     "A reader who reaches this objective describes what an agent skill is, which parts it has and how it is loaded and governed.", "SkillAndItsParts"),
    ("LO_SkillLibraryAndSelection", "Explain why a flat skill library does not scale",
     "A reader who reaches this objective explains how the accuracy of skill selection changes with the size of a flat skill library and what a hierarchy recovers.", "SkillLibraryAndSelection"),
    ("LO_AgentArchitectureAndItsCost", "Compare the token cost of agent architectures by their baselines",
     "A reader who reaches this objective compares what the sources report on the token multiplier of single-agent and multi-agent designs and states the baseline of each figure.", "AgentArchitectureAndItsCost"),
    ("LO_SkillEvaluation", "State how a skill is evaluated",
     "A reader who reaches this objective states how a skill is evaluated with and without it and what automatic optimisation of skills claims.", "SkillEvaluation"),
    ("LO_SkillFailureAndSecurity", "Name the ways in which a skill fails or harms",
     "A reader who reaches this objective names the ways in which a skill makes an agent worse and the security findings on public skills.", "SkillFailureAndSecurity"),
    ("LO_SemanticStructureForSkills", "Describe the semantic structures proposed for skills",
     "A reader who reaches this objective describes the dependency graph, the skill ontology and the compilation to OWL that the sources propose for skills.", "SemanticStructureForSkills"),
    ("LO_AgenticSystemsVocabularyTerm", "Relate a skill to the terms of the agentic-systems vocabulary",
     "A reader who reaches this objective relates a skill to the capability, tool, operation and earned competence of the agentic-systems vocabulary.", "AgenticSystemsVocabularyTerm"),
    ("LO_VariantAlgebraTerm", "Read a skill set as a variant of a skill feature space",
     "A reader who reaches this objective reads a set of skills as a variant and decides whether a selection is admissible under the mandatory, optional, dependency and exclusive operators.", "VariantAlgebraTerm"),
    ("LO_AgentOrSkill", "Decide when a second agent is justified",
     "A reader who reaches this objective decides whether a piece of work justifies a second agent or is served by the plain general agent with a skill, on the grounds that the conclusion gives.", None),
]
WIDGETS = [   # id, label, definition, primitive, warrant, concept, LO, constraint
    ("selectionAccuracy", "Skill selection accuracy by the size of a flat library",
     "This widget lets the reader set the size of a flat skill library and shows the selection accuracy that the one study reports at the sizes it reports, marks the sizes between them as not measured, and shows the recovery by Hierarchical Skill Routing.",
     "Primitive_TwoStateAsymmetricPressure", "Feature_AsymmetricContrast",
     "Primitive: two-state simulator with asymmetric pressure. Discourse feature: asymmetric contrast (interpretive tier, judged by the builder). Span of the section Skill Selection: 'above 90% up to about 20 skills, falling to about 20% at 200'; with the section Hierarchical Skill Routing the same library, flat or routed through a hierarchy, responds differently to growth.",
     "SkillSelection", "LO_SkillLibraryAndSelection",
     "An accuracy is shown only at the library sizes the study reports (about 20 skills or fewer, and 200); at every size between them the widget states that no figure is measured and shows no percentage; the recovery by a hierarchy is shown only at 60 skills or more."),
    ("tokenMultipliers", "Token multipliers by baseline",
     "This widget lets the reader choose a baseline and shows the Token Multiplier figures that the sources state against that baseline, each with its source, and names the other sources as not comparable on that scale.",
     "Primitive_ThreeTierProvenanceBadge", "Feature_MixedSourceTiers",
     "Primitive: three-tier provenance badge system. Discourse feature: mixed source tiers (mechanical tier). Span of the section Agent Architecture and Its Cost: 'about 15 times the tokens of a chat where a single agent used about 4 times (Anthropic, 2025); ... 1.4 to 4.7 times the tokens ... of the single agent (Nandi et al., 2026); ... about 54% fewer tokens (Li, 2026)': a company's engineering report, a controlled preprint and a one-author preprint, each with its own baseline.",
     "TokenMultiplier", "LO_AgentArchitectureAndItsCost",
     "Figures measured against different baselines are never shown on one scale: the scale shows only the rows of the source that uses the chosen baseline, and the other sources are named without their figures."),
    ("agentOrSkill", "Agent or skill decision helper",
     "This widget asks the three grounds for a second agent that the conclusion gives and answers with a Multi-Agent System design only if one of them holds, and otherwise with the plain General-Purpose Agent plus a skill where a measurement shows that it helps.",
     "Primitive_MultiClassSelectorDistinct", "Feature_KCategoryEnumeration",
     "Primitive: multi-class selector with a distinct response for each class. Discourse feature: enumeration of categories (three grounds; judged by the builder, because the grounds are enumerated in a sentence and not in a list). Span of the conclusion: 'a new agent or agentic system is justified by parallel independent parts ... or, in this research's own reading, by a context that must stay separate or by independence of judgement; otherwise the plain general agent is the default'.",
     "AgentDesign", "LO_AgentOrSkill",
     "The answer is a second agent if and only if at least one of the three grounds is answered yes; the sourced ground is shown with its source keys and the two others are marked as the research's own reading."),
    ("variantToy", "Toy skill library as a variant",
     "This widget lets the reader tick the skills of an invented toy library marked mandatory, optional, dependency and exclusive and shows whether the selection is an admissible Variant, as the research's own unproven reading of the Variability Operator.",
     "Primitive_CoupledVariableExplorer", "Feature_CrossAttributeRelation",
     "Primitive: coupled-variable explorer. Discourse feature: relation across attributes (interpretive tier, judged by the builder). Span of the section Variant Algebra Term: 'a variant selects features and a variability operator governs the admissibility of variants'; the relation between the selected skills and their operators is revealed by coordinated selection.",
     "Variant", "LO_VariantAlgebraTerm",
     "A selection is admissible if and only if the mandatory skill is in it, every selected skill with a dependency has the skill it needs, and exactly one skill of the exclusive group is selected."),
]

def write_abox(d, t, r, doc, secs, page_sha, tool_name, shell_name):
    g = Graph()
    for p, n in [("asp", ASP), ("asd", ASD), ("ask", ASK), ("ex", EX), ("ipo", IPO), ("wp", WP), ("ds", DS), ("psel", PSEL), ("rdodi-domain", RDOM),
                 ("dcterms", DCT), ("prov", PROV), ("skos", SKOS), ("owl", OWL), ("xsd", XSD)]:
        g.bind(p, n)
    en = lambda s: Literal(s, lang="en")
    onto = URIRef("http://example.org/rdodi/agent-skills/page")
    me = URIRef("http://example.org/rdodi/agent/YusufAltunel")
    today = Literal("2026-12-20", datatype=XSD.date)
    g.add((onto, RDF.type, OWL.Ontology)); g.add((onto, RDFS.label, en("Agent Skills Interactive Page ABox v%s" % VERSION)))
    g.add((onto, DCT.title, en("Agent Skills Interactive Page ABox v%s" % VERSION)))
    g.add((onto, DCT.identifier, Literal("agent_skills_page_abox_%s" % V)))
    g.add((onto, DCT.created, today)); g.add((onto, DCT.modified, today)); g.add((onto, DCT.creator, me))
    g.add((onto, DCT.publisher, me)); g.add((onto, DCT.rightsHolder, me))
    g.add((onto, DCT.license, URIRef("https://creativecommons.org/licenses/by/4.0/")))
    g.add((onto, DCT.rights, en("Copyright (c) 2026 Yusuf Altunel. Licensed CC BY 4.0.")))
    g.add((onto, OWL.versionInfo, Literal(VERSION))); g.add((onto, OWL.versionIRI, URIRef(str(onto) + "/" + VERSION)))
    g.add((onto, PROV.wasAttributedTo, me))
    g.add((onto, PROV.wasGeneratedBy, URIRef("http://example.org/rdodi/activity/AgentSkillsRDODIRun_%s" % V)))
    g.add((onto, RDFS.comment, en("0.1.0 (2026-12-20): first version.")))
    g.add((onto, DCT.description, en(
        "RDODI Stage 4 page A-Box of the agent-skills-rdodi run: the interactive page built from the Stage 3 document with the corpus shell "
        "mechanism (%s on %s), one content region for each of the 55 sections of the document, four instructional widgets with their warrants, "
        "grounding, domain constraints and design tests, and the learning objectives they cover. A research input, not a ruling." % (tool_name, shell_name))))

    page = ASP.Page_AgentSkills
    g.add((page, RDF.type, IPO.InteractiveHTMLSurface)); g.add((page, RDF.type, IPO.Page)); g.add((page, RDF.type, OWL.NamedIndividual))
    g.add((page, RDFS.label, en("Fewer agents with richer skills: interactive page")))
    g.add((page, SKOS.definition, en(
        "An interactive page that renders the Stage 3 document of the agent-skills-rdodi run: its abstract, its conclusion and recommendation, "
        "its 55 sections in the hierarchy of the Stage 2 taxonomy and its 20 references, with a permanent navigation tree, a bar of the major "
        "sections, a grounded question console over its own content and four widgets placed in the sections that introduce their concepts. "
        "It is built with the corpus shell and its instantiation script and makes no network request.")))
    g.add((page, DCT.source, ASD.Document_AgentSkills))
    g.add((page, DCT.source, Literal(str(next(o for o in d.objects(doc, DCT.source) if isinstance(o, Literal))))))
    g.add((page, DCT.identifier, Literal("agent_skills_page_%s.html" % V)))
    g.add((page, DCT.hasFormat, Literal("agent_skills_page_%s.html" % V)))
    # the page-selection record kept beside the page (agent_skills_page_selection_v0_1_0.ttl) is the record for this page
    rec = URIRef("http://example.org/rdodi/page-selection/record/agent_skills_page_%s" % V)
    g.add((rec, PSEL.recordForPage, page))
    g.add((rec, RDFS.seeAlso, Literal("agent_skills_page_selection_%s.ttl" % V)))

    # source tiers (BP-D33): what is carried over from the document and what was written for the page
    derived, authored = ASP.Prov_DerivedFromTheDocument, ASP.Prov_AuthoredForThePage
    for ind, cls, label, definition in [
        (derived, RDOM.ReportSubjectInput, "Carried over from the Stage 3 document",
         "The page and its 55 content regions carry the title, text, numbers and citations of the Stage 3 document unchanged; they add no claim of their own."),
        (authored, RDOM.AuthoredForDomainOntologyV1, "Written for the page",
         "The four widgets, their constraints and design tests and the nine learning objectives were written for the page; every figure they show is a figure of the Stage 1 research file with its source, and the two grounds without a source and the reading of skills as features are marked on the page as the research's own reading; the library of the variant widget is an invented toy example.")]:
        g.add((ind, RDF.type, cls)); g.add((ind, RDF.type, OWL.NamedIndividual)); g.add((ind, RDFS.label, en(label)))
        g.add((ind, SKOS.definition, en(definition))); g.add((ind, DCT.source, ASD.Document_AgentSkills))
    g.add((page, RDOM.hasSourceProvenance, derived))

    src = ASP.Source_AgentSkillsDocument
    g.add((src, RDF.type, IPO.SourceDocument)); g.add((src, RDF.type, OWL.NamedIndividual))
    g.add((src, RDFS.label, en(str(d.value(doc, DCT.title)))))
    g.add((src, SKOS.definition, en("The Stage 3 document of the agent-skills-rdodi run, version %s, is the source document that the page represents." % VERSION)))
    g.add((src, DCT.source, ASD.Document_AgentSkills)); g.add((page, IPO.hasSourceDocument, src))
    g.add((src, RDOM.hasSourceProvenance, derived))

    for s in secs:
        reg = ASP["Sec_" + s["id"]]
        g.add((reg, RDF.type, IPO.ContentRegion)); g.add((reg, RDF.type, OWL.NamedIndividual))
        g.add((reg, RDFS.label, en(s["label"])))
        g.add((reg, SKOS.definition, en(s["definition"])))
        g.add((reg, DCT.source, s["iri"]))
        if s["source_text"]: g.add((reg, DCT.source, Literal(s["source_text"])))
        g.add((reg, PROV.wasDerivedFrom, s["iri"])); g.add((reg, RDOM.hasSourceProvenance, derived))
        g.add((reg, DCT.isPartOf, page)); g.add((page, IPO.hasContentRegion, reg))
        g.add((reg, DCT.identifier, Literal("section %s" % s["num"])))
        if s["parent"]: g.add((reg, DCT.isPartOf, ASP["Sec_" + s["parent"]]))

    by = {s["id"]: s for s in secs}
    for name, label, definition, sec in LEARNING_OBJECTIVES:
        lo = ASP[name]
        g.add((lo, RDF.type, IPO.LearningObjective)); g.add((lo, RDF.type, OWL.NamedIndividual))
        g.add((lo, RDFS.label, en(label))); g.add((lo, SKOS.definition, en(definition)))
        g.add((lo, DCT.source, by[sec]["iri"] if sec else ASD.Document_AgentSkills))
        g.add((src, IPO.hasLearningObjective, lo)); g.add((lo, RDOM.hasSourceProvenance, authored))

    records = json.load(open(RECORDS)) if os.path.exists(RECORDS) else {}
    passed_for_page = records.get("page_sha256") == page_sha
    for wid, label, definition, prim, feature, warrant, concept, lo, constraint in WIDGETS:
        place = WIDGET_PLACE[wid]
        w = ASP["Widget_" + wid[0].upper() + wid[1:]]
        sec_iri = by[place]["iri"] if place else ASD.Document_AgentSkills
        g.add((w, RDF.type, IPO.InstructionalWidget)); g.add((w, RDF.type, OWL.NamedIndividual))
        g.add((w, RDFS.label, en(label))); g.add((w, SKOS.definition, en(definition)))
        g.add((w, WP.instantiatesPrimitive, WP[prim]))
        g.add((w, DS.selectionWarrant, en(warrant)))
        g.add((w, WP.demonstratesConcept, ASK[concept])); g.add((w, IPO.demonstratesSubject, ASK[concept]))
        g.add((w, DCT.source, sec_iri))
        g.add((w, DCT.isPartOf, ASP["Sec_" + place] if place else page))
        g.add((w, IPO.coversLearningObjective, ASP[lo]))
        g.add((w, DCT.identifier, Literal(wid))); g.add((w, RDOM.hasSourceProvenance, authored))
        keys = set()
        def walk(o):
            if isinstance(o, dict):
                if "key" in o and "cite" in o: keys.add(o["key"])
                for v in o.values(): walk(v)
            elif isinstance(o, list):
                for v in o: walk(v)
        walk(WIDGET_DATA[wid])
        for k in sorted(keys): g.add((w, DCT.references, EX["Pub_" + k]))
        dc = ASP["DC_" + wid[0].upper() + wid[1:]]
        g.add((dc, RDF.type, WP.DomainConstraint)); g.add((dc, RDF.type, OWL.NamedIndividual))
        g.add((dc, RDFS.label, en("Constraint of the widget: " + label)))
        g.add((dc, WP.constraintExpression, en(constraint))); g.add((dc, DCT.source, sec_iri))
        g.add((w, IPO.enforcesDomainConstraint, dc)); g.add((dc, RDOM.hasSourceProvenance, authored))
        tp = ASP["TP_" + wid[0].upper() + wid[1:]]
        g.add((tp, RDF.type, WP.TestProcedure)); g.add((tp, RDF.type, OWL.NamedIndividual))
        g.add((tp, RDFS.label, en("Design test of the widget: " + label)))
        g.add((tp, SKOS.definition, en("A Playwright design test, in Python, that proves on the rendered page that the widget keeps its domain constraint.")))
        g.add((tp, WP.testCode, Literal(TEST_CODE[wid].strip())))
        g.add((tp, DCT.source, sec_iri))
        g.add((w, DCT.conformsTo, tp)); g.add((tp, RDOM.hasSourceProvenance, authored))
        rec_w = records.get("widgets", {}).get(wid, {}) if passed_for_page else {}
        ok = bool(rec_w.get("passed"))
        g.add((w, WP.designTestPassed, Literal(ok)))
        if ok:
            g.add((w, RDFS.comment, en("Design test run on %s in %s against the page with SHA-256 %s: passed." % (records.get("run_on"), records.get("browser"), page_sha))))
    g.serialize(destination=ABOX, format="turtle")

if __name__ == "__main__":
    main()
