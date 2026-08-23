"""Outbound adapters projecting the internal model onto external standards.

Architectural stance (the dissertation's "standards at the edges, invariants at
the core" argument): standard vocabularies are a *representation* concern, not a
domain concern. The internal model stays optimized for computational governance
(strict Pydantic validation, immutability, monotonic versioning); interoperability
is achieved by projecting that model onto established vocabularies here, at the
publication boundary -- exactly mirroring how ``adapters/sources`` normalizes
heterogeneous inputs on the way in.

Consequence: adopting DCAT/PROV/schema.org/OpenLineage required **zero** changes
to ``domain/``. That is the point, and it is verifiable by diffing the layer.
"""
