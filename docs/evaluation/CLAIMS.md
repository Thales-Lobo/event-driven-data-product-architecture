# The claims register

**Question:** what does the dissertation claim, what supports each claim, and what would refute it?
**Reader:** the author before writing a sentence that asserts something, and whoever audits the text
against its evidence.

Two claims made in December 2026 were wrong when they were written, and were caught late. Each should
have been a change of status on a row here.

## How to use

- **Every claim the dissertation will make has a row**, added in the PR that first makes it. A sentence
  with no row is not asserted.
- **The row states the claim as it may be written today.** When a claim turns out to say too much, its
  text becomes the smaller one, its status becomes *narrowed*, and [Changes](#changes) keeps what it said.
- **Rows are never removed.** A refuted claim stays, so that nobody makes it again. Its correction, if
  there is one, is a new row.
- **"Refuted by" is written before the evidence is trusted.** It names what to look for, and what is
  already known against the claim.
- A choice is an [ADR](../adr/), a departure from the qualification is a
  [divergence](../DIVERGENCE_LOG.md), and a threat to the evaluation as a whole is in
  [`THREATS.md`](THREATS.md). A row points to them.

**Kinds:** *contribution*, *novelty* (nobody did it before), *limitation*, *conformance* (to a standard).

**Status:**

| Status | Means | May be asserted |
|---|---|---|
| proposed | Nothing verifies it yet | No |
| verified against the literature | Sources read at their origin support it: papers, specifications, or the data a claim is about | Yes |
| verified by test | A named test or check fails when it stops holding | Yes |
| verified by record | A dated instance in this repository's history shows it. Only for what building the platform showed ([`FINDINGS.md`](../FINDINGS.md)) | Yes, as far as its instances reach |
| narrowed | The first wording claimed too much. The evidence supports the wording the row has now | Yes, as worded |
| refuted | False as stated | No |
| withdrawn | No longer claimed: the evidence it was to rest on will not exist. Its evidence cites the divergence row that withdrew it | No |

`scripts/check_claims.py` runs in the `record` job. It fails when a row is incomplete, when something a
row cites does not exist, when a row disappears, and when a claim or a status changes with no line in
Changes.

## Claims

| ID | Kind | Claim | Asserted in | Evidence | Refuted by | Status |
|---|---|---|---|---|---|---|
| CL-001 | contribution | Ingestion, control and publication run as three processes from one image. The catalog loads no Kafka code, the ingestion plane never consumes, and the control plane serves no HTTP API | §1.3 (contribution 1), Ch. 4; `docs/ARCHITECTURE.md` | ADR 0001, D-001, D-025; `tests/unit/test_architecture.py` | An import that the static graph does not see. No test stops the broker and reads the catalog, so "a Kafka outage does not degrade discovery" is argued from the imports | verified by test (2026-12-07) |
| CL-002 | contribution | A retroactive correction recomputes the corrected period alone, with nobody intervening, and earlier revisions stay served unchanged | §4.4.2, §5.3; `docs/WALKTHROUGH.md` | D-023; `tests/e2e/test_gdp_propagation.py` | A correction in a published series that behaves otherwise (#64, #226), or a redelivered event that mints a second version (#49) | verified by test (2026-12-07) |
| CL-003 | contribution | An event that the broker holds is processed at least once, and one that fails is retried before the next one of its partition | §4.6; `docs/ARCHITECTURE.md` | D-020; `tests/integration/test_at_least_once.py` | Killing the orchestrator in the middle of an event (#51). The wider "no update is lost" is false today: a crash between the commit and the publish loses the event (#48) | narrowed (2026-12-16) |
| CL-004 | contribution | The event-to-product latency of this system at a stated load on a stated host, and the load at which it stops keeping up, are measured and can be reproduced | §1.3 (contribution 3), §4.10.1; `docs/evaluation/README.md` | Nothing yet: #114 corrects the metric, then #52 measures it. D-047 says what it may not be compared with | A figure that the command of #204 does not reproduce | proposed (2026-12-16) |
| CL-005 | contribution | Completeness, validity and usage restrictions are published as a DCAT 3 profile that mints no property and no class | §1.3 (contribution 2), §2.5; `docs/PROFILE.md` | ADR 0007, D-037; `tests/unit/test_profile.py` | A published version that breaks a constraint, or a profiled term used against its definition, which the test cannot see | verified by test (2026-12-11) |
| CL-006 | novelty | Silva et al. (2024) publish their descriptors as a figure and leave the evaluation open. Here three of them are machine-readable and checked on every published version | §1.3, §2.5 | [The paper](https://doi.org/10.5753/sbbd.2024.243162), read for D-027 | A schema or an evaluation published by its authors since | verified against the literature (2026-12-07) |
| CL-007 | novelty | Transformations in a data mesh stay on batch schedules even where catalogs exist, and metadata that triggers them is the gap this work fills | §3.4, §3.5 (pp. 14–17); `README.md` | The qualification's review of six works. Nobody has checked practice since | Already known against it: [Apache Airflow](https://airflow.apache.org/docs/apache-airflow/3.3.1/authoring-and-scheduling/asset-scheduling.html) has run a pipeline when an asset it consumes is updated since version 2.4. So the trigger is not new. What may remain, unchecked: it is derived from the product's own metadata, it is scoped to one reference period, and the version records it | proposed (2026-12-16) |
| CL-008 | contribution | An append-only data model does not by itself produce an auditable one: everything a record's meaning depends on must also be pinned or immutable | §4.7, results; `docs/FINDINGS.md` | F-001, D-038, with five instances | A record that depends on mutable state outside its version chain and still cannot change its meaning. F-001 says that it is not shown to be new | verified by record (2026-12-11) |
| CL-009 | contribution | In every area of this project where a claim stated only in prose was first checked, at least one such claim was false | Method; `docs/FINDINGS.md` | F-002, with instances in five areas | An area where every claim held when first checked. F-002 counts only the claims that failed, so this says nothing about how often one does | narrowed (2026-12-16) |
| CL-010 | contribution | Governance made computational still drifted from the governance it claimed, in both directions | §2.6, §4.4.4, results; `docs/FINDINGS.md` | F-003, D-043, with four instances found by one reading (#173) | An instance that was never claimed, or that a check already enforced | verified by record (2026-12-12) |
| CL-011 | limitation | A rule that relates two values of a document, over a domain too large or too open to enumerate, cannot be stated in JSON Schema 2020-12. A contract published in it is then weaker than its enforcement | §4.4.4, discussion; `docs/FINDINGS.md` | F-003, its mechanism; [the specification](https://json-schema.org/draft/2020-12/json-schema-validation), whose `const` and `enum` take literals | A keyword that refers to another value of the document. Some validators have one as an extension (`$data`), which is not in the specification | narrowed (2026-12-16) |
| CL-012 | novelty | When a product weakens a restriction it would inherit, the weakening and its reason are part of the product's own immutable version, and the published contract rejects a version that hides one | §4.3, §4.4.2; ADR 0012 | The search in ADR 0012; `tests/unit/test_json_schema.py::test_the_model_and_the_published_schema_agree_on_every_composition_of_laws` | One work or product with both. One search found none, and Daga et al. (2015) was read only in its abstract | narrowed (2026-12-16) |
| CL-013 | contribution | At the SQL consumption port, nobody is shown the value of a restricted input through an indicator they may read | §2.7, §4.4.3; `docs/ARCHITECTURE.md` | D-012, D-024; `tests/integration/test_consumption_port.py` | It covers direct access, not inference: GDP's published rule and its public input give the restricted one away (#47). The HTTP catalog has no authorization at all | narrowed (2026-12-16) |
| CL-014 | conformance | Each product's cube satisfies the RDF Data Cube's integrity constraints: seven verified by a negative control, twelve vacuous | §2.5; `docs/TESTING.md`, `docs/METADATA_STANDARDS.md` | ADR 0009, D-042; `tests/unit/test_datacube.py` | A control that stops failing. The twelve are evidence of nothing, so "nineteen hold" may not be written alone | verified by test (2026-12-16) |
| CL-015 | conformance | Every OpenLineage event and facet validates against the specification's schema for the version it names | §2.5; `docs/METADATA_STANDARDS.md` | `tests/unit/test_openlineage.py` | A facet whose schema is valid and whose meaning is not the one it is used for | verified by test (2026-12-07) |
| CL-016 | conformance | Every control-plane message is a valid CloudEvents 1.0.2 document, with an id derived from the version it announces | §4.6; `docs/METADATA_STANDARDS.md` | D-030; `tests/unit/test_cloudevents.py` | Two versions that share an id | verified by test (2026-12-08) |
| CL-017 | conformance | Every class and property the catalog publishes is one that its vocabulary defines | §2.5; `docs/METADATA_STANDARDS.md` | `tests/unit/test_projections.py::test_every_predicate_and_class_published_is_a_term_of_its_vocabulary` | A defined term used against its definition. The test checks that a term exists, not what it means | verified by test (2026-12-07) |
| CL-018 | conformance | A reader that validates against the published JSON Schema accepts exactly what the platform accepts | §4.4.4; the commit of #149 | `tests/unit/test_json_schema.py` checks that each file is the model's export, not that the two accept the same documents | D-041: documents that one accepts and the other rejects, in both directions. #178 decides what the schema promises instead | refuted (2026-12-12) |
| CL-019 | conformance | The JSON-LD annotation of a record states the same facts as its DCAT projection | `docs/METADATA_STANDARDS.md` ("lossless") | `tests/unit/test_jsonld_context.py` checks every key, and the values of the laws only | #198: three members' codes expanded to IRIs relative to the document, until 2026-12-16. #221: five members still state text. CL-030 is what holds | refuted (2026-12-13) |
| CL-020 | contribution | No standard is part of the domain model: it imports none and names none, and each is added or replaced in `src/datamesh/adapters/standards` | §2.5, Ch. 4; `docs/METADATA_STANDARDS.md` | D-013; `tests/unit/test_architecture.py::test_the_domain_imports_only_pydantic_and_the_standard_library` | A standard whose adoption changes a domain model. Two closed sets of codes, `update_frequency` and `applicable_laws`, were added to the domain with an external list in view (D-032, D-045) | narrowed (2026-12-16) |
| CL-021 | contribution | Every product version names the exact input versions, the rule version and the trigger it was computed from | §2.7 (TR), §4.4.2; `docs/ARCHITECTURE.md` | D-005, D-018; `tests/integration/test_write_path.py::test_recalculation_pins_the_exact_upstream_versions`, `tests/unit/test_metadata.py` | A version written without one of them. The trigger is optional in the schema, for records older than the member | verified by test (2026-12-07) |
| CL-022 | contribution | A past value can be rebuilt from its lineage alone | §4.7 | Nothing yet: #53 measures the share that can | A rule whose body was edited, a definition that changed (#31), or a raw file that was replaced (#36) | proposed (2026-12-16) |
| CL-023 | contribution | The catalog describes every product as a contract, in ODPS with ODCS, and maps each product to the contracts of its inputs | §1.3 (contribution 4), §4.8 | D-013, D-028, D-055, D-056; `tests/unit/test_products_odps.py`, `tests/unit/test_contracts.py`, `tests/integration/test_catalog_routes.py::test_every_port_of_a_product_leads_to_the_contract_it_names` | "Between products" waits for #38: products depend only on Base Data. There is no interface for people until #42 | narrowed (2026-12-19) |
| CL-024 | contribution | Lifecycle events, such as schema evolution and access patterns, are kept as first-class metadata | §1.3 (contribution 5) | D-015 | Access patterns are not recorded (#47) | proposed (2026-12-16) |
| CL-025 | contribution | A new source needs one connector class and its registration, and nothing else | §2.7 (OS) | Nothing yet: #54 counts what one took | A source that delivers many rows, since a reading holds one value (#32) | proposed (2026-12-16) |
| CL-026 | contribution | Building the design exposed two errors in its own Listing 4.2: a product with no reference period, and a tag that claims compliance nobody can check | §4.4.2, results | D-018, D-046 | A reading of the listing under which a correction, or a rejected tag, was already well defined | verified by record (2026-12-16) |
| CL-027 | contribution | **Analytical, not measured.** A job that runs every T leaves a product stale for up to T after its input changes, however fast the job is. A recalculation triggered by the change has no such term | §1.3 (contribution 3), §4.6; `docs/evaluation/README.md` | D-050; the argument from what a schedule is, with the age of a copy under periodic synchronization in [Cho and Garcia-Molina (2000)](https://doi.org/10.1145/342009.335391) | Reading it as more than it says. An event has delays of its own (#52), with no bound while its partition is blocked (#49), and a source that is read on a schedule brings the same term back one step earlier | narrowed (2026-12-16) |
| CL-028 | contribution | The case study's two inputs exist as public monthly series, and published values change: seven months of industrial production differ between two of SEADE's files. No record yet observes IBGE revising either series. The first is the capture's history, from its first commit (#225) | §4.10.2, §5.3; `docs/evaluation/README.md` | `docs/evaluation/series_revisions.csv`, from IBGE's tables [8888](https://sidra.ibge.gov.br/tabela/8888) and [5906](https://sidra.ibge.gov.br/tabela/5906) and SEADE's files. Seven industry months compare two SEADE files. Every services month, and every last industry value, compares SEADE's file with IBGE's API | A difference between SEADE's two files that is a change of base, of adjustment or of format, not a revision: its file of 2026-09-28 is labelled a dictionary, and its columns differ. All values are 2022 = 100 without seasonal adjustment. The platform has not yet run on them (#226) | narrowed (2026-12-20) |
| CL-029 | contribution | The architecture is general by design: what is specific to the public sector, to one country or to the case is outside the domain model, with two exceptions, the code of one law and a period that is always a month | Abstract, §1.2, Ch. 4; `docs/ARCHITECTURE.md`, `docs/DISSERTATION_CONTEXT.md` | D-051; `tests/unit/test_architecture.py::test_the_domain_names_no_country_sector_or_case` | A second deployment that has to edit the domain. None exists, so generality is argued and not shown. The test looks for listed terms, so it misses a specificity nobody listed, as it does the monthly period | narrowed (2026-12-16) |
| CL-030 | conformance | In the annotated record of a version, every code (update frequency, sensitivity, laws) and the business domain expand to the IRI that its DCAT projection publishes, and no IRI is relative to the document. It is what holds of CL-019 | §2.5, §4.8; `docs/METADATA_STANDARDS.md` | `tests/unit/test_jsonld_context.py`, read by two JSON-LD processors | A third processor that expands a value otherwise. Five other members still state text where DCAT states a resource or another type (#221), so "the same facts" may not be written | verified by test (2026-12-16) |
| CL-031 | contribution | The platform has run on the case study's real series, IBGE's two public indices, through revisions that IBGE really published | §4.10.2, §5.3; `docs/evaluation/README.md` | Nothing yet: planned for #226, once the implementations are done and reviewed (D-053). Until then the capture is to keep every revision IBGE publishes (#225), enabled again on GitHub's runners on 2026-12-20 after one day's refusal (D-054, D-057). No claim may rest on real data before this row changes | A revision that the platform fails to propagate, or an architecture that had to change to take the series. Either is reported, not hidden | proposed (2026-12-19) |
| CL-032 | conformance | Every asset's data contract is a valid ODCS v3.2.0 document, served at the URL its `id` names | §4.8; `docs/METADATA_STANDARDS.md` | D-055; `tests/unit/test_contracts.py`, against Bitol's own schema, pinned, with a negative control; `tests/integration/test_catalog_routes.py::test_each_assets_contract_is_valid_odcs_served_where_its_id_says` | A valid contract that promises what a served version does not have. The schema checks the contract's form, not that the catalog keeps the promised key | verified by test (2026-12-19) |
| CL-033 | conformance | Every product's ODPS document is a valid ODPS v1.1.0 document, and every port's contract id resolves on the catalog to the contract that carries it | §4.8; `docs/METADATA_STANDARDS.md` | D-056; `tests/unit/test_products_odps.py`, against Bitol's own schema, pinned, with a negative control; `tests/integration/test_catalog_routes.py::test_every_port_of_a_product_leads_to_the_contract_it_names` | A valid document whose ports omit a dependency the orchestrator uses. The ports are read from the same definition, which only #176 validates | verified by test (2026-12-19) |
| CL-034 | contribution | The proposal has institutional utility, which Fundação SEADE, as a partner validation environment, demonstrates | The qualification's Abstract and Resumo | None, and none planned: it rested on the Foundation's participation, which D-052 and D-058 withdraw. The Abstract made the claim, and the register had no row for it until 2026-12-20 (#233) | Nothing in this work can test it: that would take an institution's participation, which this dissertation does not seek. What the case study shows instead, on public data, is CL-031 | withdrawn (2026-12-20) |
| CL-035 | conformance | A reader that validates against a published schema accepts exactly what the platform accepts, except the rules that the schema states it cannot express. Today there is one, a product's alignment to its own period | §4.4.4; ADR 0013 | Nothing yet: ADR 0013 decides it, and #237 and #238 build it with the agreement test that is to verify it. It corrects CL-018, which claimed equality with no exception | A document that the model and the schema judge differently for a reason the schema does not state. The agreement test samples documents member by member, so it shows agreement on its corpus, not on every document | proposed (2026-12-20) |
| CL-036 | contribution | From a published schema file alone, a program finds every rule of the model that the schema does not check: which rule, at which version, and the members it relates. A schema without the keyword checks every rule of its model | §4.4.4; ADR 0013, decision 5; D-060 | Nothing yet: #238 builds the keyword, and the test that reads only the published files (ADR 0013, Confirmation) | A rule the model enforces that the schema neither expresses nor lists; a `relates` that misses a member the rule constrains; a program that needs the statement's words to find either. Not a novelty claim: ODCS's `quality` rules already publish checks beyond the schema, in other languages, and must be read before anything here is called new | proposed (2026-12-20) |

## Changes

A line per change of a claim's text or status, the newest last. Lines are only added. Those up to
2026-12-16 were written when the register was created, from what the record said before it.

| Date | Row | From | To | Why |
|---|---|---|---|---|
| 2026-12-12 | CL-018 | proposed | refuted | A schema validator accepted a product that the model rejects (#173, D-041) |
| 2026-12-13 | CL-011 | proposed | narrowed | It said that everything the schema dropped was a limit of the language. #178 will remove two of the three losses, the timestamp's format and the coercion |
| 2026-12-13 | CL-019 | verified by test | refuted | The test read the keys of the record, not its values (#198) |
| 2026-12-16 | CL-011 | narrowed | narrowed | It said "a relation between two values". ADR 0011's rule is one and can be published, because the set of laws is small and closed |
| 2026-12-16 | CL-012 | proposed | narrowed | It said that how obligations compose was an open question. Wider et al. (2023, p. 6), whom the qualification cites, propagate by default with a local override |
| 2026-12-16 | CL-012 | narrowed | narrowed | Policies propagated along a data flow (Daga et al., 2015; Zhao et al., 2021) and a justification that is kept (Microsoft Purview) are prior art too (ADR 0012) |
| 2026-12-16 | CL-003 | proposed | narrowed | It said that no update is lost. Publishing is not transactional with the commit (#48) |
| 2026-12-16 | CL-009 | verified by record | narrowed | It said that a claim held only once a check enforced it. The claims that held when first checked were never counted |
| 2026-12-16 | CL-013 | proposed | narrowed | It said that an indicator does not expose its restricted inputs. Its rule can be inverted (#47) |
| 2026-12-16 | CL-020 | proposed | narrowed | It said that adopting the standards changed nothing in the domain. That held for the projections of D-013, not for every one since |
| 2026-12-16 | CL-027 | proposed | narrowed | It said that a schedule puts a floor on staleness equal to its period. T is the worst case and not the floor, and the claim covers only the step after the input is stored |
| 2026-12-16 | CL-029 | proposed | narrowed | It said that the architecture is general. The audit of #213 found two things specific to the case inside the domain model (#214, ADR 0003) |
| 2026-12-19 | CL-023 | proposed | narrowed | It said that the catalog maps the dependencies between products. Products depend only on Base Data until #38, so what holds is each product's map to its inputs' contracts (#26) |
| 2026-12-20 | CL-028 | verified against the literature | narrowed | It said that both series' past values are really revised. No pair of the saved values is two observations of IBGE: seven industry months compare two SEADE files, and every services month compares SEADE with IBGE (maintainer, 2026-12-20) |

## The cold-start audit

The final review is a check of this table, not a general read-through (#216). A fresh session, given the
repository and no conversation, takes each row in turn:

1. Open everything under "Evidence", and run the tests it names.
2. Decide from that alone whether the claim holds **as worded**, for a reader who does not know the
   project.
3. Look for what "Refuted by" names, in the repository and in the literature.
4. Check that each place under "Asserted in" says no more than the row does.

It reports every claim whose support does not hold, and every one it could not decide. It does not fix
them: a change of status is a separate act, with its line in Changes.

A fresh session has no memory of the project, but it can share the blind spots of the agent that wrote
it (threat I2). A row whose evidence was written by an outside authority is stronger than one whose
test the agent wrote, and the audit says which is which.
