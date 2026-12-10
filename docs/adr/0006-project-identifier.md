# ADR 0006: The project's permanent identifier, and what it resolves to

- Date: 2026-12-10
- Status: accepted. The maintainer set the direction on 2026-12-10:
  - register a namespace at w3id.org, but not `edp`, which is too short and generic to claim in a
    shared public registry for one research project;
  - point it at content that is versioned and that the maintainer controls long term, with GitHub
    Pages from this repository the obvious candidate.

  This ADR picks the name, the layout and the resolution. It may be rejected in review.
- Implementation: #155.
- ADR 0005 is unchanged: every published schema keeps its `$id` (its decision 4). If a later
  version takes a w3id.org `$id`, as ADR 0005 anticipates, that move gets an ADR of its own.

## Context and problem statement

Where no standard has a term, the platform mints one (D-013). It mints them in
`https://w3id.org/edp#`, a placeholder for a registration that was never made. The CloudEvents
`type` prefix `org.w3id.edp` mirrors that placeholder (D-030).

Three things must be fixed before the first release (0.1.0) publishes those IRIs in an artifact
someone can cite:

1. which name to claim in w3id.org's registry;
2. what the name resolves to;
3. how the IRIs the code mints relate to the name.

The placeholder carries a specific hazard. w3id.org gives a name to whoever registers it first. If
another project registered `edp`, every IRI this platform had published would redirect to that
project's content.

## Decision drivers

- **One project, one name.** A shared registry is a commons. A short, generic name claims more than
  one dissertation needs (maintainer).
- **The identifier and its content cannot drift apart.** What an IRI resolves to is built from the
  repository that mints the IRI, and CI checks it.
- **Content the maintainer controls long term**, with no service to run.
- **An identifier stays fixed once released.** ADR 0005 makes a published schema immutable, and a
  release fixes the IRIs it publishes in the same way.

## Considered options

### The name

1. **`edp`.** Rejected by the maintainer: short and generic, and anyone could claim it first.
2. **A coined acronym, such as `edpa`.** Rejected for the same reason: four letters are still
   generic.
3. **An institutional path, such as `ime-usp/…`.** Rejected: it would claim a namespace on behalf of
   an institution that did not ask for one.
4. **`event-driven-data-product-architecture`** (chosen). It is the dissertation's title and the
   repository's name, so one name identifies the work in the dissertation, on GitHub, on Pages, at
   w3id.org and on Zenodo (#153). Its cost is length, in full IRIs and in event types. Documents use
   the local prefix `edp:`, so the length shows only where a full IRI is written.

### What it resolves to

1. **GitHub Pages, deployed from this repository by CI** (chosen). The site is built from files the
   repository holds and checks, under the maintainer's account, with no server to run.
2. **Raw files on GitHub (`raw.githubusercontent.com`)**, which ADR 0005's schema `$id`s use.
   Rejected as the redirect target:
   - every file is served as `text/plain`;
   - there is no landing page for the namespace itself.
3. **The catalog (`CATALOG_BASE_URI`).** Rejected for the reason ADR 0005 gives: one term would
   resolve differently in each deployment.
4. **A separate site or repository.** Rejected: a second place to keep in step with the code, which
   is the drift this decision exists to prevent.

## Decision

1. **The namespace is `https://w3id.org/event-driven-data-product-architecture/`.** The maintainer
   registers it with a pull request to `perma-id/w3id.org` from their own account. #155 drafts it.
2. **The layout under it:**
   - `vocab#`: the terms the platform mints, for example `…/vocab#qualityStatus`. `edp:` is its
     local prefix. It is a hash namespace because the vocabulary is small and served as one
     document.
   - `schemas/`: the JSON Schemas, by version, for any version that takes a w3id.org `$id`.
   - the namespace itself: the project, which redirects to the repository.
3. **w3id.org redirects to GitHub Pages**, deployed from `main` by CI.
   - The vocabulary document is generated from `adapters/standards/namespaces.py`, the constants
     that mint the IRIs, and CI fails when it is stale.
   - The schema files are immutable once published (ADR 0005).

   What an IRI resolves to is therefore checked against the code that minted it.
4. **The CloudEvents `type` prefix is derived from the namespace**, as its reverse-DNS form:
   `org.w3id.event-driven-data-product-architecture.`. The code derives it from `NAMESPACE`, so the
   two cannot disagree.
5. **The IRIs move before 0.1.0**, so no release publishes the placeholder.
   - The two event schemas whose description names the type are republished at 1.0.1, a PATCH:
     only the description changes.
   - The 1.0.0 files keep their text, which names the type that events of that version carried.

## Consequences

- Good: one name identifies the work everywhere, and the project claims nothing generic in a shared
  registry.
- Good: no release ever publishes the placeholder, so the hazard of someone else claiming `edp`
  never reaches a published IRI.
- Good: CI checks that the content the identifier resolves to agrees with the code that minted it.
- Bad: full IRIs and event types are long.
- Bad: until the maintainer's registration is merged, the IRIs do not resolve. This was already true
  of the placeholder.
- Bad: the orchestrator rejects events still held in Kafka under the retired prefix. The reset in
  [`DEPLOYMENT.md`](../DEPLOYMENT.md) clears them, as it did after #24.

## Confirmation

- `tests/unit/test_cloudevents.py` asserts that every message's `type` is the domain type under
  `org.w3id.event-driven-data-product-architecture.`. The prefix is derived from `NAMESPACE`.
- The `schemas` job (`scripts/export_schemas.py --check`) keeps the published 1.0.0 files unchanged.
  It also requires the 1.0.1 change to be at least a PATCH.
- #155's vocabulary check fails when the vocabulary document differs from what `namespaces.py`
  mints.
