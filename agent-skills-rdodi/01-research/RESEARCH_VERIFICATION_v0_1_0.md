# Verification of the agent skills research (stage one)

Date: 2026-12-20. A research input, not a ruling.

## What was run
- Stage gates on the research file (0.1.0) with the RDODI ecosystem 1.257.0: parse (613 statements); research shapes, 0 violations (the first run refused the file with "FAIR F2: ontology MUST carry dcterms:description." and "FAIR F2: ontology MUST carry dcterms:title."; both were added); inventory, 44 distinct concepts, each naming a source in the file; scorecard computable: topic coverage 1.00, citation strength 0.20, authority profile 3 sources at level 1, 1 at level 2, 2 at level 3, 14 at level 4.
- One independent review by a separate agent that edited nothing and used no web: every bracketed claim of the findings against the "as read" record of its source in the file, the inventory against the same records, and the claims about our own files against the files (the handover, the agentic-systems vocabulary 1.0.0, the VAF vocabulary 6.41.0).

## What the review found and what was done
- Numbers: every percentage, multiplier, count and date in the findings matched its source record. Nothing to repair.
- The description of VAF did not match the file: there is no operator called alternative and no separate exclusion operator; the exclusive operator means exactly one of its operands, dependency is a variability operator, and the split into variability and relational operators was not the file's. The source record, three inventory concepts and the VAF paragraph were rewritten from the definitions read by query, and the one point the algebra leaves open for skills (at most one, where exclusive says exactly one) is stated.
- Eleven sentences whose source key supported only part of the sentence, or that carried no key, were split, re-keyed or marked as this research's own reading (among them: what multi-agent systems spend tokens on; the non-significance of the gain from high-quality skills in the controlled study; the three grounds for a second agent, of which only parallel parts is sourced; practice reuse, which records the application of a published practice and not learning from runs).
- Overstatement was lowered in eight places (single preprints no longer generalised; "stable" removed for a format whose release process is still on its roadmap; the bound of twenty skills is a starting value to be confirmed by our own measurement; the conclusion says the evidence indicates).
- A consequence the first text had not drawn was added to the conclusion: in the one controlled study the plain single agent is the default that neither skills nor more agents reliably beat, so a skill is added only where a measurement with and without it shows that it helps.
- A finding of the review about our own vocabulary was added: the only mention of skill in the agentic-systems vocabulary separates a capability from a competency of the backlog framework, so a proposed skill class must state its relation to that competency.

## Limits, not repaired
- Eleven of the twenty sources were read in the excerpt of the source's own page that the search returned, not as the full page; three author lists were not read. Each source says how it was read.
- Fourteen sources carry no credentialing (preprints, a talk, a workshop paper, a project page); the numbers are indications.
- The review ran one round; the repairs were checked by the gates and by re-reading, not by a second review.
- No experiment of our own was run. The use of VAF for skill sets is this research's own reading and is unproven.
