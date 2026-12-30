-- SPDX-License-Identifier: GPL-3.0-or-later
-- SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
-- Origin: digitie/pinvi@601ea878 infra/postgres/map-auth
-- Modified: 2026-12-31 provision only one store per invocation
-- psql -X -d postgres -v auth_store=fuel_ev_auth -f provision.sql
-- Supply forest_auth instead on the Forest host. Passwords are provisioned separately.
\set ON_ERROR_STOP on
SELECT set_config('kt.auth_store', :'auth_store', false);
-- 유지관리 DB에서만 실행한다. 암호는 이 파일에서 만들거나 바꾸지 않는다.
DO $$
DECLARE
    principal text;
BEGIN
    IF current_database() <> 'postgres' THEN
        RAISE EXCEPTION 'maintenance database required';
    END IF;
    -- 기존 회원 DB의 ACL은 별도 승인된 단계에서만 변경한다. 새 역할이 기본 CONNECT를 받으면 생성 전 중단한다.
    IF EXISTS (
        SELECT FROM pg_database d, LATERAL aclexplode(coalesce(d.datacl,acldefault('d',d.datdba))) a
        WHERE d.datname='pinvi' AND a.grantee=0 AND a.privilege_type='CONNECT'
    ) THEN
        RAISE EXCEPTION 'review PinVi database CONNECT before provisioning';
    END IF;
    principal := current_setting('kt.auth_store');
    IF principal NOT IN ('fuel_ev_auth','forest_auth') THEN
        RAISE EXCEPTION 'invalid store';
    END IF;
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = principal) THEN
            EXECUTE format('CREATE ROLE %I LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS', principal);
        END IF;
        IF EXISTS (SELECT FROM pg_database WHERE datname='pinvi'
                   AND has_database_privilege(principal,oid,'CONNECT')) THEN
            RAISE EXCEPTION 'map role has access to PinVi database';
        END IF;
        IF NOT EXISTS (
            SELECT FROM pg_roles r WHERE rolname = principal AND rolcanlogin
            AND NOT (rolinherit OR rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
            AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member = r.oid OR roleid = r.oid)
            AND NOT EXISTS (SELECT FROM pg_database WHERE datdba = r.oid)
        ) THEN
            RAISE EXCEPTION 'unsafe map auth role';
        END IF;

END $$;

SELECT format('CREATE DATABASE %I TEMPLATE template0', :'auth_store')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'auth_store')
\gexec
\connect :auth_store
\ir schema.sql
