# Plan and status

**Question:** where does the work stand, and what happens next? **Reader:** the maintainer, and a
cold session resuming the work (`/resume`).

## Current state

- Active milestone: M2 Metadata standards
- Active issue: #244 progress generated from GitHub's milestones, in the README and PLAN.md alike
- Active branch: `chore/m2-progress-from-milestones`
- Last merged PR: #245 ✓ docs(findings): three checks passed while verifying nothing, F-004
- Next action: #244 on a new branch `chore/m2-progress-from-milestones` recorded as active at once:
  `scripts/progress.py` renders milestones closed of M0 to M6, and per milestone the issues closed of
  those known (withdrawn ones left out), into one marked block written to both files by `--write`; the
  `plan` job checks it on a PR against the post-merge counts and elsewhere only that the two copies
  are identical; unit tests on fixed responses.
- Blocked on: nothing.

This block is true at every moment (`CLAUDE.md`, working protocol): it is updated after every unit
of work, and a PR's last commit writes the state as it will be after that PR merges. `#N ✓` means
closed or merged; a bare `#N` means open. A cold session starts with `/resume`.

## Milestones

| Milestone | Status | Issues |
|---|---|---|
| M0 Baseline | **done** (2026-12-06) | #3 ✓ · #4 ✓ · #5 ✓ · #6 ✓ · #7 ✓ · #8 ✓ · #9 ✓ · #10 ✓ |
| M1 Quality and CI | **done** (2026-12-07) | #65 ✓ · #66 ✓ · #17 ✓ · #11 ✓ · #67 ✓ · #12 ✓ · #14 ✓ · #18 ✓ · #15 ✓ · #13 ✓ · #16 ✓ · #19 ✓ · #20 ✓ · #21 ✓ · #22 ✓ · #83 ✓ |
| M2 Metadata standards | active | #37 ✓ · #63 ✓ · #95 ✓ · #96 ✓ · #97 ✓ · #107 ✓ · #98 ✓ · #99 ✓ · #100 ✓ · #101 ✓ · #115 ✓ · #102 ✓ · #103 ✓ · #109 ✓ · #110 ✓ · #113 ✓ · #119 ✓ · #123 ✓ · #124 ✓ · #23 ✓ · #24 ✓ · #138 ✓ · #142 ✓ · #140 ✓ · #104 ✓ · #133 ✓ · #146 ✓ · #141 ✓ · #148 ✓ · #149 ✓ · #150 ✓ · #151 ✓ · #25 ✓ · #154 ✓ · #158 ✓ · #159 ✓ · #155 ✓ · #160 ✓ · #156 ✓ · #161 ✓ · #157 ✓ · #162 ✓ · #163 ✓ · #164 ✓ · #165 ✓ · #134 ✓ · #170 ✓ · #166 ✓ · #171 ✓ · #167 ✓ · #172 ✓ · #168 ✓ · #174 ✓ · #169 ✓ · #175 ✓ · #173 ✓ · #182 ✓ · #176 · #177 ✓ · #178 ✓ · #180 · #181 · #194 ✓ · #198 ✓ · #200 ✓ · #201 ✓ · #202 ✓ · #211 ✓ · #212 ✓ · #213 ✓ · #214 · #221 · #223 ✓ · #224 · #227 ✓ · #228 ✓ · #229 ✓ · #230 ✓ · #231 ✓ · #232 ✓ · #234 ✓ · #235 ✓ · #236 ✓ · #237 · #238 · #239 · #240 ✓ · #26 ✓ · #27 ✓ · #28 · #90 · #241 · #242 ✓ · #243 ✓ · #244 · #245 ✓ |
| M3 Pluggable ingestion | planned | #29 · #30 · #31 · #32 · #33 · #34 · #35 · #36 · #38 |
| M4 Observability | planned | #114 · #39 · #40 · #41 · #42 · #43 |
| M5 Security and resilience | planned | #44 · #45 · #46 · #203 · #47 · #48 · #49 · #50 · #51 |
| M6 Evaluation | planned | #204 · #52 · #53 · #54 · #64 · #206 ✓ · #215 ✓ · #225 · #226 · #152 · #216 · #153 · #55 |

Issues are the durable backlog (one per planned task, each in its GitHub milestone); this file is the
working state.

## M0 Baseline (done)

- Baseline audit recorded in #3 ✓; every finding links to the issue that tracks it.
- Repository configured (#4 ✓): squash-only, auto-delete branches, labels, milestones, Dependabot
  alerts and security updates, secret scanning and push protection, private vulnerability reporting,
  CodeQL default setup, Actions permissions, ruleset `Protect main` (required `ok`, 0 approvals).
- PRs: #56 ✓ session state · #57 ✓ CI gate · #58 ✓ hygiene · #59 ✓ community files · #60 ✓ qualification and
  `DISSERTATION_CONTEXT.md` · #61 ✓ `DIVERGENCE_LOG.md` (D-001..D-017) · #62 ✓ `ARCHITECTURE.md`,
  ADRs 0001–0002, `CLAUDE.md`.
- Dependabot security PRs #1 ✓ (certifi, critical) and #2 ✓ (anyio: critical, high and medium
  advisories) merged; no open Dependabot alerts remain.

## M1 Quality and CI (done)

Ordered so mechanical changes land before tests, and the at-least-once fix gets the integration
harness it needs.

1. #65 ✓ (#69 ✓) drop the generated Portuguese docs, English `docs/README.md` (R2).
2. #66 ✓ (#70 ✓) merge-time PLAN.md updates and continuous handoff, in `CLAUDE.md` and the commands.
3. #17 ✓ (#71 ✓) ruff format and broader rules, mypy for `scripts/` (mechanical, no behavior change).
4. #11 ✓ (#72 ✓) pytest scaffold with a coverage gate; a `test` job joins `ok.needs`.
5. #67 ✓ (#73 ✓) `plan` CI job: PLAN.md must agree with GitHub issue and PR state.
6. #12 ✓ (#74 ✓) domain unit tests (no I/O).
7. #14 ✓ (#75 ✓) version-aware rule registry `(rule_id, rule_version)`, with unit tests.
8. #18 ✓ (#76 ✓) image built from `uv.lock` (`uv sync --frozen`).
9. #15 ✓ (#77 ✓) integration tests with testcontainers (Postgres, Kafka).
10. #13 ✓ (#78 ✓) **at-least-once fix** (priority high), proven by an integration test that fails on today's
    code.
11. #16 ✓ (#79 ✓) compose end-to-end harness and GDP propagation test. Its scenario holds under both
    latest-wins and per-period semantics (maintainer, 2026-12-06): two 2026-01 readings, then a
    revised 2026-01 industrial reading; the February reading is not used. #63 ✓ extends it.
12. #19 ✓ (#80 ✓) full CI: every job behind `ok`, and the `test` job on Python 3.14 and 3.12.
13. #20 ✓ in three PRs: the `docs` job, markdownlint and lychee (#81 ✓); pre-commit hooks with
    gitleaks and zizmor (#82 ✓); Dependabot security updates, Scorecard, badges, and CodeQL kept on
    default setup (#84 ✓, ADR 0002).
14. #21 ✓ (#85 ✓, #87 ✓) release-please; release PRs are the maintainer's to approve and merge, and
    the `plan` job checks them like `main` (ADR 0002, decision 8).
15. #22 ✓ in two PRs: `TESTING.md` and `DEPENDENCIES.md` (#88 ✓); `DEPLOYMENT.md` out of the README (#89 ✓).
16. #83 ✓ (#91 ✓) dependency pass: the Python lock, setup-uv, the base image by digest, Compose
    images within their major; the majors go to #90.

## M2 work queue

Ordering approved by the maintainer (2026-12-06); items 3 and 4 are theirs (2026-12-07).

1. #37 ✓ products per reference period (ADR 0003): first, so CloudEvents, JSON Schemas and SDMX
   are written once against the final key. In two PRs, cut by entity so no intermediate `main` has
   colliding identifiers: #92 ✓ Base Data and recalculation per period, with the inverted
   period-mixing case end to end, the demo and the reset (D-021); #93 ✓ products per period and the
   DCAT 3 series, period and revision levels (D-022).
2. #63 ✓ (#94 ✓) §5.3's retroactive correction as one ordered end-to-end scenario, extending the
   test from #16 ✓; a skip is observed through the orchestrator's metrics (D-023).
3. #95 ✓ documentation restructure (maintainer, 2026-12-07): before the standards work, so its issues
   land in the document whose question they answer instead of in the README. The audit and the
   split are in #95 ✓. Landing order: #96 ✓ (#105 ✓) anchors checked · #97 ✓ (#106 ✓) conventions
   cite their authority · #107 ✓ (#108 ✓) the JSON-LD context declares every key, a defect found
   by the fact check of #98 ✓ (#111 ✓) `METADATA_STANDARDS.md` · #99 ✓ (#112 ✓) `WALKTHROUGH.md` and `API.md` ·
   #100 ✓ (#116 ✓) `OBSERVABILITY.md` · #101 ✓ (#117 ✓) README entry point and hub.
4. Carried over (maintainer, 2026-12-07): #102 ✓ (#120 ✓) coverage gated per architectural layer,
   #103 ✓ mutation testing as a permanent measure (tool and baseline: #121 ✓; a trailing slash in
   `CATALOG_BASE_URI` published a second `dcat:endpointURL`, fixed in #122 ✓; the unchecked claims
   tested and the survivors triaged, 15.4% to 48.8%: #125 ✓). Found by #103 ✓: #123 ✓ (#131 ✓) every
   DCAT and PROV-O term published is defined in its vocabulary, as a class or a property (48.8% to
   75.3%; it found `prov:describes`, which PROV never defined); #124 ✓ (#132 ✓) OpenLineage events
   validated against the spec's schemas (a facet version that does not exist, a job facet on
   datasets, custom facets with no published schema; 75.3% to 96.2%). Found by the fact check of
   #98 ✓: #109 ✓ (#126 ✓) `validate_standards.py` in CI, #110 ✓ (#127 ✓, D-025) the layering and
   plane rules as tests; the orchestrator was documented as "consumes only" but publishes
   `data_product.recalculated`. Found by #100 ✓: #115 ✓ (#118 ✓, D-024) `v_lineage_edges` showed a
   restricted input's value to `bi_reader`, and the timeline view a restricted product, against
   D-012; #113 ✓ (#128 ✓) `datamesh_asset_version` was no longer monotonic with per-period versions;
   #114 (M4, before #52) the event-to-product latency stops when recalculation starts. Found by
   #102 ✓: #119 ✓ (#129 ✓) the catalog's routes, tested in-process before the standards work changes
   them: 0% to 98%. The Mutation workflow was red on `main` from #127 ✓ until #130 ✓: mutmut's instrumented copy
   of the domain imports mutmut, which the architecture tests reject.
5. #23 ✓ (#135 ✓) the standards ADR: ADR 0004 gives each concern one standard (D-026, D-027, D-028).
   Then #24 ✓ CloudEvents, in two PRs: #136 ✓ thin events (D-029), #137 ✓ the envelope (D-030);
   #138 ✓ (#139 ✓) the link check stops failing on the Scorecard badge API's timeouts; #142 ✓
   (#143 ✓, D-031) the Kafka topology declared, with auto-creation off (maintainer, 2026-12-09),
   before #140 ✓ because the demo subscribes to a topic that must exist; #140 ✓ (#144 ✓) the
   repository's own automation waits on events, never a sleep loop, and merges by auto-merge
   (maintainer, 2026-12-08); #133 ✓ (#145 ✓, D-032) producers declare the update frequency,
   before #25 ✓ so the payload schema is exported once; #146 ✓ PLAN.md never names a release PR
   (#104 ✓'s P1, decided by the maintainer on 2026-12-09 with the release gate); #141 ✓ (#147 ✓) the
   end-to-end tests wait on events, pulled forward from M4 because #144 ✓ built the mechanism
   (maintainer, 2026-12-09); #25 ✓ JSON Schemas, the platform as the registry, its compatibility
   policy decided before any schema is written (maintainer, 2026-12-09): #148 ✓ ADR 0005 and the
   rules in `SPEC.md` (D-033), #149 ✓ the schemas at 1.0.0 and the `schemas` job, #150 ✓ each
   version classified by `SPEC.md`'s table, #151 ✓ every event names its schema and readers between
   planes are open. The maintainer's batch of 2026-12-10, first what must land before 0.1.0: #154 ✓
   the release notes show tests and CI (#104 ✓'s N1); #155 ✓ the project's w3id.org namespace,
   resolved from GitHub Pages (R7): #158 ✓ the namespace and the event types derived from it, ADR
   0006 (D-034); #159 ✓ the vocabulary document, the Pages workflow, and the w3id.org pull request
   drafted for the maintainer; then #156 ✓ (#160 ✓) no read path bypasses the model, checked for
   Python and for the SQL views (a finding of #151 ✓, D-035, for #152); #157 ✓ (#161 ✓) `/resume`
   loads only what it needs, 32.9 KB to 12.4 KB at a session start. Then #134 ✓ the descriptors
   of Silva et al. (2024), with an ADR superseding ADR 0004 (R6): #162 ✓ `on_demand` is the EU
   frequency `AS_NEEDED`, not an `edp:` term (D-036), and the quality-score metric, the one `edp:`
   value the platform owns, is declared in the vocabulary, before 0.1.0; #163 ✓ ADR 0007 supersedes
   ADR 0004 and makes the descriptors a DCAT 3 profile that mints no property (D-037); #164 ✓ the
   descriptors in the projection (completeness, `dct:valid`, the policy's `dct:identifier`, definitions
   insert-only); #165 ✓ the profile as DCTAP, `PROFILE.md`, and its check. The maintainer's batch of
   2026-12-11, before #27 ✓: #166 ✓ (#170 ✓) ADR 0008, the record changes only forward (N3
   declined; release notes record the engineering; ADR amendments in the open; #104 ✓ closed);
   #167 ✓ (#171 ✓) the record check in CI, with ADRs 0002 and 0004 disclosing their edits;
   #168 ✓ (#172 ✓) findings in their own home (F-001, an append-only model is not by itself
   auditable, with a fourth instance found in D-007; F-002, claims held once checked; D-038), and
   the thesis map; #169 ✓ (#174 ✓) the divergence log in force, generated; #173 ✓ a cold-start test
   whose gap report is the deliverable: posted on #173 ✓, which routes each gap to a fix in the
   record or to #176 (before #31), #177 ✓ (R9), #178 ✓, #179 (M5), #180 or #181; G-04 fixed in
   #183 ✓, G-01 to G-03, G-08, G-11 and G-12 recorded in #185 ✓ (D-039 to D-041),
   G-03, G-07 to G-09, G-11 and G-13 stated in #186 ✓, G-15 and ADR 0003 in #187 ✓. #182 ✓
   (#184 ✓) an unclean stop is harmless: commit discipline, and an integrity check as
   `/resume`'s first action (maintainer, 2026-12-12). The maintainer's batch of 2026-12-12, in
   #191 ✓: F-003, governance made computational still drifted from the governance it claimed, in
   both directions (D-043); ADR 0009 approved, with a confirmation that each observation's source
   resolves; R9 decided on #177 ✓; #189 and #190 ✓ filed.
   #190 ✓ (#192 ✓) merged local branches deleted routinely: `git branch -d` refuses every
   squash-merged branch, so `check_session.py --delete-merged` compares and deletes; 35 deleted.
   #27 ✓ (#193 ✓) RDF Data Cube with SDMX concepts (ADR
   0009 in #188 ✓ and #191 ✓, D-042): `adapters/standards/datacube.py`, the cube as a distribution of
   the product's DCAT series and its catalog route, the Recommendation's IC-1 to IC-19 ASK queries
   run as a test over a revised product, each observation's `prov:wasDerivedFrom` dereferenced on
   the catalog, and #123 ✓'s term check extended to `qb:` and SDMX-RDF. The maintainer's steer of
   2026-12-13, in #195 ✓: F-003's lossy projection presented as a structural limit of publishing
   contracts in a standard language, scoped to period alignment (the format and the coercion are
   contingent), and #178 ✓ framed so in its last comment; a standards conformance check proves that
   each of its constraints can fail (`TESTING.md`), and #194 ✓ was to prove the cube's fourteen
   unproven constraints, a method withdrawn on 2026-12-15;
   #177 ✓'s ADR settles first that a tag asserts that an obligation applies, never that it
   is met, and evaluates the W3C Data Privacy Vocabulary before coining. #177 ✓'s ADR 0010 in #196 ✓
   (D-044): a tag declares which law applies, never that it is met; DPV 2.3 has the relation
   (`dpv:hasApplicableLaw`) and the "none" term (`dpv:NotApplicable`) but no Brazilian law, so the
   LGPD is named by its LexML URN and the platform coins only the scheme, `edp:applicableLaws`; the
   member becomes `applicable_laws`, required, at 2.0.0. Then #177 ✓'s implementation, in two PRs:
   #197 ✓ stored records name their schema (`metadata_schema`), and every reader refuses another
   schema or major before reading a member (ADR 0005, decision 5), with the read-path check
   narrowed to `read_record`; #199 ✓ the member, `applicable_laws`, required and closed in the
   model and in the published 2.0.0 schemas alike, DPV 2.3 pinned, the scheme in `vocab.ttl`
   (D-045, closing D-040). Found while scoping it: #198 ✓, the JSON-LD profile states code values
   as IRIs relative to the document. The maintainer's steer of 2026-12-15: ADR 0010 approved except its
   decision 4; the rename is recorded as the implementation correcting Listing 4.2 (D-046); ADR
   0011 makes a product inherit its inputs' laws unless it declares a break with a reason (#200 ✓),
   and #203 (M5) asks the same of `sensitivity_level`; a claim that generalizes names the open
   issues checked against it (`FINDINGS.md`, the template). Four gaps for the final report: #201 ✓
   threats to validity, and what the performance experiments can claim; #202 ✓ the ledger of measures,
   before M2 closes; #204 (M6, first) one command regenerates the evaluation. Found by #201 ✓: no issue
   covered §4.10.2's real data and domain experts, now #206 ✓ (R10). Conformance is
   reported in two categories, verified by a negative control or vacuously satisfied, and no cube
   feature is added to make a constraint bite (#194 ✓). Order: #200 ✓'s ADR (#205 ✓); #201 ✓ (#207 ✓);
   #200 ✓'s implementation (#208 ✓, D-048); #194 ✓ (#209 ✓); #202 ✓ (#210 ✓); the
   maintainer's batch of 2026-12-16: #211 ✓ (#217 ✓, D-049) the rule of ADR 0011 stated once for every
   restriction, with #203 as its application; #212 ✓ (#218 ✓) the claims register, which #216 (M6)
   audits cold;
   #213 ✓ (#220 ✓, D-051) the scope, a general architecture validated in a public institution; #215 ✓ (M6) SEADE's experts,
   split from #206 ✓, which keeps the real data and needs no access (#219 ✓, D-050: the analytical claim
   about schedules);
   #198 ✓ (#222 ✓), which left #221, five members that state text; #223 ✓ the Mutation workflow,
   red on `main` from #159 ✓ until #223 ✓: mutmut's copy lacked the files the record checks read,
   and the read-path check counted its trampolines; #224 the integrity check reports such a workflow.
   The maintainer's batch of 2026-12-19: no contact with SEADE from this project, and no artifact
   addressed to it; the expert validation of §4.10.2 and §5.3 is withdrawn (#227 ✓, D-052: #215 ✓ and #206 ✓
   closed, R10 and R11 withdrawn, threat E9); the real series come from IBGE directly; #225 (#228 ✓,
   D-053) is to capture them from now on, because their revisions are lost if nobody keeps them, and
   IBGE refused it from GitHub's runners one day (#229 ✓, D-054) and answered them
   the next, so it runs there (#232 ✓, D-057; R13 done, a ruleset protects its branch); #225 closes
   on its first capture. The Abstract's institutional utility is withdrawn (#234 ✓, D-058), and the
   register lacks rows for the Abstract's other claims (#233, M6); the mutation workflow's silent outage
   is F-003's fifth instance and threat I5 (#235 ✓), and #224 reports a red run, not a stopped control;
   the Bitol tests' format checker checked neither `uri` nor `date-time` until #236 ✓ (threat C6);
   #226 (M6) ingests them once the implementations are done and reviewed, replacing #206 ✓. Then
   #26 ✓ ODPS and ODCS, in two PRs: #230 ✓ each asset's ODCS
   contract (D-055), then #231 ✓ each product as an ODPS document whose ports name them (D-056);
   #178 ✓ ADR 0013 on what a schema promises against the validator (#240 ✓, D-059), built by #237
   scalars and timestamps, #238 the stated rule and #239 the classifier, before #28
   SPEC, which follows it; #214 the laws leave the domain model, after #178 ✓ and before #28; #189 each
   governance claim converged with its enforcement, after #178 ✓; #180 a `dct:conformsTo` that resolves;
   #176 definitions validated, before #31; #181 the mutation score, last before #90.
   The maintainer's batch of 2026-12-20: #224 stays a red run, and #241 reports a control that stops
   running, first the capture, whose schedule GitHub disables after 60 days without activity; the
   capture fails a run only when no run of 7 days captured both tables, a threshold from IBGE's
   calendar (#242 ✓); ADR 0013 accepted, with the stated rule found by a program (#243 ✓, D-060); a check that verified
   nothing, named under F-003 (#245 ✓, F-004; #236 ✓ is F-003's sixth instance); a generated progress
   view (#244); then #237.
6. #90 dependency pass at the end of the milestone, with the image majors carried over from M1.

## Requests for the maintainer

Batched; work continues on everything that does not depend on them (approved by the maintainer,
2026-12-06).

| # | Request | Needed for | Status |
|---|---|---|---|
| R1 | Reference-period semantics and retroactive corrections (#37 ✓, D-010) | M2 | **decided** 2026-12-06: per-period products; ADR 0003, D-018; implemented in #37 ✓ (D-021, D-022), tested in #63 ✓ (D-023), evaluated in #64 |
| R2 | Untracked Portuguese guide `docs/arquitetura-e-metadados.{html,pdf}` and `docs/README.md` | — | **decided** 2026-12-06: deleted, rendered docs ignored, English `docs/README.md` (#65 ✓, #69 ✓) |
| R3 | Review ADR 0001 (pre-M0 architecture, recorded retroactively). Status set to `proposed`; a 15-line summary was re-sent on 2026-12-06 after the first was not seen | — | open, not blocking |
| R4 | The first release (0.1.0): the open release PR's CI gate, PLAN.md's reference to it, and its notes (#104 ✓) | — | **decided** 2026-12-09: the maintainer approves the held run on the release PR's head before merging; no App token while releases are rare; PLAN.md never names a release PR, and the `plan` job rejects one (ADR 0002, decision 8). Notes: N1 (#154 ✓, maintainer, 2026-12-10); N3 declined (maintainer, 2026-12-11): merged history is never revised for presentation, and the notes show every type but `style` and `deps` (ADR 0008, #170 ✓). #158 ✓ and #162 ✓ landed what 0.1.0 needed: the maintainer approves the held run and merges it |
| R5 | OpenSSF Best Practices badge: file the self-certification at bestpractices.dev (it needs the maintainer's account); most "passing" criteria are met (ADR 0002, decision 9) | — | open, not blocking |
| R6 | The qualification's entry for Silva et al. (2024) names other co-authors and pages than the paper (D-027); correct it in the dissertation. Review ADR 0004's decision 6, which makes contribution 2 concrete as a three-descriptor Dublin Core profile | #134 ✓ | review **decided** 2026-12-10 and done: ADR 0007 (#163 ✓) supersedes ADR 0004, and its decision 6 makes contribution 2 a DCAT 3 profile, not a Dublin Core extension (D-037). Open: the citation, in the dissertation |
| R7 | Register the project's namespace with w3id.org: a pull request to `perma-id/w3id.org` from the maintainer's account (#155 ✓) | permanent identifiers | **decided** 2026-12-10: not `edp`, which is too generic to claim in a shared registry, but `https://w3id.org/event-driven-data-product-architecture/`; it redirects to GitHub Pages deployed from this repository, now enabled. The pull request is drafted in #155 ✓ (its last comment); opening it needs the maintainer's account. Checked 2026-12-11: every target resolves, and the draft needs nothing beyond the handle; one README bullet now names the profile (#155 ✓, its last comment) |
| R8 | Enable Zenodo's GitHub integration for this repository (the maintainer's Zenodo account, signed in with GitHub), so every later release is archived with a DOI (#153) | the DOI the dissertation cites | **decided** 2026-12-11: enable now; 0.1.0 is not held for it, since the DOI that matters is the submitted version's. Steps in #153. Open: the toggle |
| R9 | Decide what a compliance tag is, and whether validation rejects metadata without one (#177 ✓, G-02 of #173 ✓'s gap report) | §4.4.4's rejection of missing compliance tags | **decided** 2026-12-12: a tag is a term of a published, versioned concept scheme, reusing an authority's terms and coining only where none exists, and an unknown term is rejected; the member is required, with an explicit term declaring that no obligation applies, so absence is a declaration, not an oversight (#177 ✓, after #27 ✓). Refined 2026-12-13: a tag asserts that an obligation applies, never that it is met; an attestation, if one is ever needed, carries who attested and when; the W3C Data Privacy Vocabulary is evaluated first, and `edp:` coins only its gaps |
| R10 | Access to SEADE for the case study's two input series (#206 ✓) | — | **withdrawn** 2026-12-19 (maintainer): no contact with SEADE from this project, and no artifact addressed to it (D-052). The series are IBGE's, public, and taken from IBGE directly (#225, #226) |
| R11 | The review by SEADE's domain experts (#215 ✓) | — | **withdrawn** 2026-12-19 (maintainer): the expert validation of §4.10.2 and §5.3 is not part of this dissertation, since institutional contact runs through the advisor and the wider CCDEP project (D-052). Its statement, #215 ✓'s first comment, was deleted. What it leaves unverified is threat E9 |
| R12 | Ask the graduate committee of IME-USP, in writing, which declaration of AI assistance a dissertation must carry when an AI agent wrote code, tests and documentation, and whether CNPq's Portaria 2.664 applies. No rule of IME-USP was found on 2026-12-16. Some USP units have their own (FFCLRP, EESC, FAU), so one may exist that is not published. The qualification's statement (p. 35) covers translation and fluency only | the dissertation's AI statement; threat I2 | open, not blocking |
| R13 | Protect the branch `capture/ibge` from deletion and force-push, with a ruleset of its own (#225). The capture workflow only appends to it, and its history is the observed revision record, which cannot be rebuilt once lost. Today only `main` is protected, and the agent never changes rulesets | the case study's revision record (#226) | **done** 2026-12-20, approved by the maintainer: ruleset 30057484 refuses the branch's deletion and any force-push, with no bypass |
| R14 | **Where the capture of IBGE's series runs** (#225). IBGE's API refused the workflow's first run from GitHub's hosted runner, HTTP 403 on every request (2026-12-19), and serves the same requests from the maintainer's machine; both of its API hosts answer through Cloudflare. The workflow is disabled, and nothing is captured. Nothing is lost before IBGE's next release of either series, expected in January: it still serves the values recorded on 2026-12-16 (D-054) | the observed revision record (#226) | **settled** 2026-12-20 by test, as the maintainer asked: IBGE's two APIs answered three hosted runners, so the capture runs where it was written, enabled again (D-057). A self-hosted runner is what GitHub advises against for a public repository |

## Pointers

- Specification: [`DISSERTATION_CONTEXT.md`](DISSERTATION_CONTEXT.md) (distilled) and
  [`thesis/qualification.pdf`](thesis/qualification.pdf).
- Departures from the qualification: [`DIVERGENCE_LOG.md`](DIVERGENCE_LOG.md).
- Architecture: [`ARCHITECTURE.md`](ARCHITECTURE.md). Decisions: [`adr/`](adr/) — 0001 baseline
  architecture (proposed) · 0002 repository automation · 0003 reference periods · 0004 metadata
  standards (superseded by 0007) · 0005 schema compatibility and identity · 0006 the project's
  permanent identifier · 0007 metadata standards, restated, with the DCAT 3 profile · 0008 the
  record changes only forward · 0009 the statistical description at each period's current
  revision · 0010 compliance tags declare the law that applies · 0011 a product inherits its inputs'
  laws, and dropping one carries its reason (proposed).
