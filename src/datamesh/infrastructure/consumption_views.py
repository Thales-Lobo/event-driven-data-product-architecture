"""Consumption port: governance-enforcing SQL views and a restricted BI role.

Plugging a BI tool straight into ``base_data`` / ``data_product`` would bypass the
governance dimension entirely -- ``sensitivity_level`` would be a *description* of
a policy nobody enforces. That would undercut the dissertation's central claim
that governance here is computational rather than organizational.

So the consumption port is built the other way round: the views below are derived
*from* the governance metadata, and a dedicated ``bi_reader`` role is granted
access to the views only, never to the base tables. A restricted asset is then
not merely labelled restricted -- it is unreachable, and that is verifiable with
a single failing SELECT.

The views also flatten the JSONB metadata into relational columns, which
demonstrates the storage argument from ``models.py``: keeping the four dimensions
in JSONB does not forfeit queryability.
"""

from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from datamesh.infrastructure.database import engine

logger = logging.getLogger(__name__)

#: Sensitivity tiers a ``bi_reader`` may see. ``restricted`` is deliberately absent.
_VISIBLE_TIERS = "('public', 'internal')"

_STATEMENTS: tuple[str, ...] = (
    # --- Base Data, filtered by governance --------------------------------------
    f"""
    CREATE OR REPLACE VIEW v_base_data_internal AS
    SELECT
        base_data_id,
        reference_period,
        version,
        value,
        asset_metadata->'business'->>'domain'              AS domain,
        asset_metadata->'business'->>'description'         AS description,
        asset_metadata->'technical'->>'source_system'      AS source_system,
        asset_metadata->'governance'->>'owner_domain'      AS owner_domain,
        asset_metadata->'governance'->>'sensitivity_level' AS sensitivity_level,
        asset_metadata->'operational'->>'quality_status'   AS quality_status,
        (asset_metadata->'operational'->>'data_quality_score')::float
                                                           AS data_quality_score,
        asset_metadata->'provenance'->>'raw_data_pointer'  AS raw_data_pointer,
        created_at
    FROM base_data
    WHERE asset_metadata->'governance'->>'sensitivity_level' IN {_VISIBLE_TIERS}
    """,
    """
    CREATE OR REPLACE VIEW v_base_data_public AS
    SELECT * FROM v_base_data_internal WHERE sensitivity_level = 'public'
    """,
    # --- Data Products, filtered by governance ----------------------------------
    f"""
    CREATE OR REPLACE VIEW v_data_product_internal AS
    SELECT
        product_id,
        reference_period,
        version,
        value,
        asset_metadata->'business'->>'domain'              AS domain,
        asset_metadata->'business'->>'description'         AS description,
        asset_metadata->'governance'->>'owner_domain'      AS owner_domain,
        asset_metadata->'governance'->>'sensitivity_level' AS sensitivity_level,
        asset_metadata->>'rule_id'                         AS rule_id,
        asset_metadata->>'rule_version'                    AS rule_version,
        asset_metadata->>'triggered_by'                    AS triggered_by,
        (asset_metadata->>'triggered_by_version')::int     AS triggered_by_version,
        jsonb_array_length(asset_metadata->'composition_lineage') AS dependency_count,
        created_at
    FROM data_product
    WHERE asset_metadata->'governance'->>'sensitivity_level' IN {_VISIBLE_TIERS}
    """,
    """
    CREATE OR REPLACE VIEW v_data_product_public AS
    SELECT * FROM v_data_product_internal WHERE sensitivity_level = 'public'
    """,
    # --- Composition lineage, flattened into a relational edge list -------------
    # One row per (product version -> upstream version) edge. This is what a BI
    # tool needs to chart lineage, and it proves the JSONB metadata is a queryable
    # catalog rather than an opaque blob. An upstream version is identified by
    # (base_data_id, reference_period, version) (ADR 0003), so the join needs all three.
    f"""
    CREATE OR REPLACE VIEW v_lineage_edges AS
    SELECT
        dp.product_id,
        dp.reference_period                       AS product_reference_period,
        dp.version                                AS product_version,
        dp.value                                  AS product_value,
        dp.created_at                             AS product_created_at,
        dp.asset_metadata->>'rule_id'             AS rule_id,
        dp.asset_metadata->>'rule_version'        AS rule_version,
        dp.asset_metadata->>'triggered_by'        AS triggered_by,
        edge->>'base_data_id'                     AS base_data_id,
        edge->>'reference_period'                 AS base_data_reference_period,
        (edge->>'version')::int                   AS base_data_version,
        (edge->>'timestamp_used')::timestamptz    AS timestamp_used,
        bd.value                                  AS base_data_value
    FROM data_product dp
    CROSS JOIN LATERAL
        jsonb_array_elements(dp.asset_metadata->'composition_lineage') AS edge
    LEFT JOIN base_data bd
        ON bd.base_data_id = edge->>'base_data_id'
       AND bd.reference_period = edge->>'reference_period'
       AND bd.version = (edge->>'version')::int
    WHERE dp.asset_metadata->'governance'->>'sensitivity_level' IN {_VISIBLE_TIERS}
    """,
    # --- Control-plane reactivity, as data --------------------------------------
    # Time between the triggering Base Data version being written and the
    # dependent product version being persisted: the reactivity claim, queryable.
    # An event for period P only recomputes P, so the trigger's period is the
    # product's own.
    """
    CREATE OR REPLACE VIEW v_control_plane_timeline AS
    SELECT
        dp.product_id,
        dp.reference_period         AS reference_period,
        dp.version                  AS product_version,
        dp.value                    AS product_value,
        dp.asset_metadata->>'triggered_by' AS triggered_by,
        (dp.asset_metadata->>'triggered_by_version')::int AS triggered_by_version,
        trigger_bd.created_at       AS trigger_created_at,
        dp.created_at               AS product_created_at,
        EXTRACT(EPOCH FROM (dp.created_at - trigger_bd.created_at)) AS reaction_seconds
    FROM data_product dp
    LEFT JOIN base_data trigger_bd
        ON trigger_bd.base_data_id = dp.asset_metadata->>'triggered_by'
       AND trigger_bd.reference_period = dp.reference_period
       AND trigger_bd.version = (dp.asset_metadata->>'triggered_by_version')::int
    """,
)

_VIEWS = (
    "v_base_data_internal",
    "v_base_data_public",
    "v_data_product_internal",
    "v_data_product_public",
    "v_lineage_edges",
    "v_control_plane_timeline",
)


async def create_views(conn: AsyncConnection) -> None:
    """Create or replace the views themselves, on any connection (tests included)."""
    for statement in _STATEMENTS:
        await conn.execute(text(statement))


async def create_consumption_views(bi_password: str) -> None:
    """Create the governance-filtered views and the least-privilege BI role.

    Idempotent: safe to run on every catalog startup. The role is granted SELECT
    on the views *only* -- an explicit REVOKE on the base tables makes the
    boundary auditable instead of implicit.
    """
    async with engine.begin() as conn:
        await create_views(conn)

        # Least-privilege consumption role, created idempotently.
        await conn.execute(
            text(
                """
                DO $$
                BEGIN
                    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'bi_reader') THEN
                        CREATE ROLE bi_reader LOGIN;
                    END IF;
                END
                $$;
                """
            )
        )
        await conn.execute(text(f"ALTER ROLE bi_reader WITH PASSWORD '{bi_password}'"))
        await conn.execute(text("GRANT CONNECT ON DATABASE datamesh TO bi_reader"))
        await conn.execute(text("GRANT USAGE ON SCHEMA public TO bi_reader"))

        # The enforcement itself: no access to the raw versioned tables.
        await conn.execute(
            text(
                "REVOKE ALL ON base_data, data_product, data_product_definition "
                "FROM bi_reader"
            )
        )
        for view in _VIEWS:
            await conn.execute(text(f"GRANT SELECT ON {view} TO bi_reader"))

    logger.info(
        "Consumption views ready; bi_reader granted SELECT on %d views.", len(_VIEWS)
    )
