-- Companion databases and least-privilege roles for the observability stack.
--
-- Marquez and Metabase each get their own database AND their own login role.
-- They are kept separate from `datamesh` on purpose: the platform's asset store
-- must never share a schema or credentials with the tools that observe it, or an
-- outage/migration in a tool could corrupt the data it is supposed to describe.
--
-- The role names and passwords are not arbitrary: Marquez 0.51's bundled
-- `marquez.dev.yml` hardcodes `user: marquez / password: marquez` and ignores
-- POSTGRES_USER/POSTGRES_PASSWORD, so the database must match its expectation.
--
-- NOTE: docker-entrypoint-initdb.d only runs on a *fresh* volume. After changing
-- this file, recreate with `docker compose down -v`.

CREATE ROLE marquez LOGIN PASSWORD 'marquez';
CREATE DATABASE marquez OWNER marquez;

CREATE ROLE metabase LOGIN PASSWORD 'metabase';
CREATE DATABASE metabase OWNER metabase;
