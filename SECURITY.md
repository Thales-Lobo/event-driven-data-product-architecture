# Security policy

## Supported versions

This is an academic prototype. Only `main` (and the latest release, once releases exist) receives
fixes. It is not intended for production deployment.

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's private vulnerability reporting:
<https://github.com/Thales-Lobo/event-driven-data-product-architecture/security/advisories/new>.
Describe what you found, how to reproduce it, and the impact you expect. You will get an answer
within a few days. There is no bug bounty.

## Scope

In scope:

- anything that lets a caller read an asset its governance metadata (`sensitivity_level`) should
  hide from it, including through the catalog API, the standards projections or the `bi_reader`
  views;
- anything that breaks the integrity of the audit trail: mutating an immutable version, forging
  `composition_lineage`, or losing a control-plane event;
- secrets leaking through logs, events, OpenLineage payloads or images.

Known and tracked, so no report is needed:

- the Compose stack ships local-development credentials (`datamesh`, `bi_reader`, Grafana `admin`)
  and services without authentication. Hardening is milestone M5; see issues #45, #46 and #47.

Out of scope: vulnerabilities in third-party services run by the Compose file (Kafka, Postgres,
Marquez, Metabase, Grafana, Prometheus). Report those upstream.

The threat model will be in `docs/SECURITY_MODEL.md` (issue #44).
