# agent-aspects-rdodi

RDODI research run on the aspects of agents, agentic systems and federations: size, complexity, session length, language model, cost, reliability and the work between parties. Asked by the Owner on 2026-12-31; made by the agentic-systems session (ruling AS-31 of that package). A research input, not a ruling: it changes no ontology and no tool.

**To read it, open `04-interactive-page/agent_aspects_page_v0_1_0.html` in a browser.** The Word file in `03-document/` holds the same text.

## What is in it

| Folder | Content |
|---|---|
| `01-research/` | `aspects_content_v0_1_0.py`: the text, written once. `aspects_data_v0_1_0.py`: the program that computes on five public datasets and one published table, with its results in the `.json` beside it. `build_stages_v0_1_0.py`: makes the files of all stages from the text and the results. `draw_figures_v0_1_0.py`: the figures. `test_page_v0_1_0.py`: the tests of the programs on the page. The research file (`.ttl`): 31 sources with their authority levels and what was read of each, 32 concepts, the findings with their limits |
| `02-domain/` | the domain ontology: 8 aspects with 24 narrower ones, 20 relations, individuals, shapes |
| `03-document/` | the document as ontology file and as Word file |
| `04-interactive-page/` | the page in CME's default page of the courses, its draft, figures, record, selection record and test record |

## The data

The datasets are not kept here; their addresses, versions and checksums are in the research file and the results. They are: runs of METR (23,235 used), tau2-bench (10,832), MAST-Data (1,638), TraceLab (8,058 sessions) and the SWE-agent trajectories of Nebius (80,036). The last one is first reduced to one line for each run (issue, model, solved, steps, characters, ending); `01-research/nebius_reduce_v0_1_0.py` does that. One dataset on federations asks for access and was not used. METR's repository names a licence file that it does not hold, so only results computed from its runs are given here, and no run.

## How to make it again

    python3 01-research/aspects_data_v0_1_0.py DATA_FOLDER 01-research/aspects_data_v0_1_0.json --check
    python3 01-research/build_stages_v0_1_0.py --check
    python3 01-research/test_page_v0_1_0.py 04-interactive-page/agent_aspects_page_v0_1_0.html

The page and the Word file come from the draft by CME's chapter render 1.3.2 (`preview`).

## Checks

The gates of the RDODI procedure were run on 2026-12-31 with the RDODI ecosystem 1.257.0: all pass, the reasoner check among them (HermiT, consistent, no empty class). The seven competency questions return answers. The four programs run in the page and print what the text says of them. CME's own test of its default page passes on this page. The independent review is told in `01-research/RESEARCH_VERIFICATION_v0_1_0.md`.

## What to know

- The text of the page was approved by Yusuf Altunel on 2026-12-31 (14:54 Istanbul, "Yes, approved."); the record is `04-interactive-page/agent_aspects_page_approval_v0_1_1.ttl`, bound to the draft by its digest. The page still carries the mark "Preview of a draft that is not approved": the mark is out of date, and CME's tool takes it off only by a release, which the point below holds up.
- The same draft would also give a slide deck. Two checks refuse that deck: its last slide has more references than fit, and its figures are pictures instead of native charts. The deck was not asked for and is not part of this package; a release through CME's tool would need both settled, because it releases the three files together.
- The procedure's register for choosing a page names the course page of SEN0414. The Owner named CME's standard page for this research, so that one was used; the selection record gives the kind of page.
