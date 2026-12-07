FROM postgres:16-alpine

# Copy configuration
COPY postgresql.conf /etc/postgresql/postgresql.conf

# Copy initialization SQL scripts
COPY init/01_schema.sql /docker-entrypoint-initdb.d/01_schema.sql
COPY init/02_seed.sql /docker-entrypoint-initdb.d/02_seed.sql

# Set default configuration file argument
CMD ["postgres", "-c", "config_file=/etc/postgresql/postgresql.conf"]
