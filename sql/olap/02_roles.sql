DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'engineer') THEN
        CREATE ROLE engineer
            NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
    ELSE
        ALTER ROLE engineer
            NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analyst') THEN
        CREATE ROLE analyst
            NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
    ELSE
        ALTER ROLE analyst
            NOLOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
    END IF;
END
$$;

DO $$
BEGIN
    EXECUTE format(
        'REVOKE CONNECT, TEMPORARY ON DATABASE %I FROM PUBLIC',
        current_database()
    );
    EXECUTE format(
        'GRANT CONNECT, CREATE, TEMP ON DATABASE %I TO engineer',
        current_database()
    );
    EXECUTE format(
        'ALTER DATABASE %I OWNER TO engineer',
        current_database()
    );
    EXECUTE format(
        'GRANT CONNECT ON DATABASE %I TO analyst',
        current_database()
    );
END
$$;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

ALTER SCHEMA public OWNER TO engineer;
ALTER SCHEMA staging OWNER TO engineer;
ALTER SCHEMA snapshots OWNER TO engineer;
ALTER SCHEMA marts OWNER TO engineer;

GRANT USAGE, CREATE ON SCHEMA public, staging, snapshots, marts TO engineer;
GRANT USAGE ON SCHEMA public, staging, snapshots, marts TO analyst;

DO $$
DECLARE
    object_record record;
BEGIN
    FOR object_record IN
        SELECT namespace.nspname, relation.relname, relation.relkind
        FROM pg_class AS relation
        JOIN pg_namespace AS namespace ON namespace.oid = relation.relnamespace
        WHERE namespace.nspname IN ('public', 'staging', 'snapshots', 'marts')
          AND relation.relkind IN ('r', 'p', 'v', 'm', 'S', 'f')
    LOOP
        CASE object_record.relkind
            WHEN 'S' THEN
                EXECUTE format(
                    'ALTER SEQUENCE %I.%I OWNER TO engineer',
                    object_record.nspname,
                    object_record.relname
                );
            WHEN 'v' THEN
                EXECUTE format(
                    'ALTER VIEW %I.%I OWNER TO engineer',
                    object_record.nspname,
                    object_record.relname
                );
            WHEN 'm' THEN
                EXECUTE format(
                    'ALTER MATERIALIZED VIEW %I.%I OWNER TO engineer',
                    object_record.nspname,
                    object_record.relname
                );
            WHEN 'f' THEN
                EXECUTE format(
                    'ALTER FOREIGN TABLE %I.%I OWNER TO engineer',
                    object_record.nspname,
                    object_record.relname
                );
            ELSE
                EXECUTE format(
                    'ALTER TABLE %I.%I OWNER TO engineer',
                    object_record.nspname,
                    object_record.relname
                );
        END CASE;
    END LOOP;
END
$$;

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public, staging, snapshots, marts
    TO engineer;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public, staging, snapshots, marts
    TO engineer;
GRANT ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public, staging, snapshots, marts
    TO engineer;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public, staging, snapshots, marts
    FROM PUBLIC;

GRANT SELECT ON ALL TABLES IN SCHEMA public, staging, snapshots, marts TO analyst;

ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA public
    GRANT ALL PRIVILEGES ON TABLES TO engineer;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA staging
    GRANT ALL PRIVILEGES ON TABLES TO engineer;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA snapshots
    GRANT ALL PRIVILEGES ON TABLES TO engineer;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA marts
    GRANT ALL PRIVILEGES ON TABLES TO engineer;

ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA public
    GRANT ALL PRIVILEGES ON SEQUENCES TO engineer;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA staging
    GRANT ALL PRIVILEGES ON SEQUENCES TO engineer;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA snapshots
    GRANT ALL PRIVILEGES ON SEQUENCES TO engineer;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA marts
    GRANT ALL PRIVILEGES ON SEQUENCES TO engineer;

ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA public
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA staging
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA snapshots
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA marts
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA public
    GRANT SELECT ON TABLES TO analyst;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA staging
    GRANT SELECT ON TABLES TO analyst;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA snapshots
    GRANT SELECT ON TABLES TO analyst;
ALTER DEFAULT PRIVILEGES FOR ROLE engineer IN SCHEMA marts
    GRANT SELECT ON TABLES TO analyst;
