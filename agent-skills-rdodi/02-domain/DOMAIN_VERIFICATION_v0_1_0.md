# Verification of the agent skills domain ontology (stage two)

Date: 2026-12-20. Built by a separate agent from the research file 0.1.0 alone (no web), then checked by the session with the method's own gates.

## What was run
- Parse of the three files (vocabulary 634 statements, individuals 427, shapes 142); the subject's shapes on vocabulary and individuals: 0 violations; the ecosystem's artifact shapes (competency questions, source provenance, reusability scope): 0 violations. Taxonomy: 8 top-level classes, 47 below, depth 3; 41 leaf classes, each with an exemplar; the ten header predicates on all three files; file names in form. Twelve broken copies were each refused by the shapes.
- Coverage: all 44 inventory concepts of the research file are classes, with the inventory's definitions. 32 object properties, each with one domain and one range; no class unconnected; the 7 competency questions each return rows as queries.
- Not run: the reasoner consistency check (no reasoner is installed here; three disjointness pairs were checked by hand, which is no proof).

## Modelling decisions the research does not settle
Three grouping classes are not inventory concepts (agent design, architecture cost measure, task kind). Curated, self-generated and malicious skill sit under agent skill; skill shadowing and semantic confusability under library and selection. Everything the research only proposes (a skill's link to an operation, a capability and a tool; skills as features; an agent as a variant; the open point on the exclusive operator) is a scope note, never a property. The exemplars of our own vocabularies are the terms themselves.

## Found in the research file while modelling it, not repaired there
- Open standard governance is defined with versioned releases and a proposal process as if in place; the source gives them as a roadmap.
- Skill regression is defined as a task, skill-induced failure as a failure of a run; the ontology models both as failures.
- Six definitions carry a single study's result inside the definition (for example that a self-generated skill gives no benefit on average).
- Skill registry is defined more widely than its source record.
- Named in the findings but not in the inventory, so not modelled: practice reuse, agent configuration, feature space, variant set, the composition operator, the assets folder, the name field, the backlog framework's competency.
These go into the next version of the research file.
