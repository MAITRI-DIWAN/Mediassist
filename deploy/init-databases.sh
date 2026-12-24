#!/bin/sh
# Runs once, the first time the database container starts: one database per service (each service owns its data).
set -e
for db in mediassist_gateway mediassist_appointments mediassist_records mediassist_billing; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres -c "CREATE DATABASE $db OWNER $POSTGRES_USER"
done
