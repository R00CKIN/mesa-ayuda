#!/bin/sh
set -eu
# Script sourced by postgres image if not executable; variables safely quoted by psql.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=app_password="$APP_DB_PASSWORD" <<'SQL'
CREATE ROLE mesa_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT PASSWORD :'app_password';
REVOKE CONNECT ON DATABASE mesa FROM PUBLIC;
GRANT CONNECT ON DATABASE mesa TO mesa_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
