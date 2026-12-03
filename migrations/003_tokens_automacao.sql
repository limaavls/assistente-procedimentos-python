-- ============================================================
-- PROJETO: ASSISTENTE CORPORATIVO DE PROCEDIMENTOS
-- MIGRACAO: 003
-- DESCRICAO: Tokens de automacao por empresa (etapa 10)
-- DATA: 2026-12-03
-- BANCO: PostgreSQL 15+
-- ============================================================

-- Requisitos: migracao 002 aplicada.
--
-- Esta migracao:
-- 1. cria tokens_automacao (somente o hash SHA-256 do token);
-- 2. aceita o evento 'automacao_executada' na auditoria;
-- 3. habilita RLS e revoga privilegios dos papeis do Supabase.
--
-- Nao executar no SQLite.
-- Executar somente com autorizacao expressa do proprietario.
-- ============================================================

BEGIN;


CREATE TABLE IF NOT EXISTS public.tokens_automacao (

    id VARCHAR(36) PRIMARY KEY,

    empresa_id VARCHAR(36) NOT NULL
        REFERENCES public.empresas (id) ON DELETE CASCADE,

    nome VARCHAR(80) NOT NULL,

    hash_sha256 VARCHAR(64) NOT NULL UNIQUE,

    escopos VARCHAR(200) NOT NULL,

    criado_em_utc TIMESTAMPTZ NOT NULL DEFAULT now(),

    expira_em_utc TIMESTAMPTZ NOT NULL,

    revogado_em_utc TIMESTAMPTZ,

    ultimo_uso_em_utc TIMESTAMPTZ,

    CONSTRAINT ck_token_hash
        CHECK (hash_sha256 ~ '^[0-9a-f]{64}$'),

    CONSTRAINT ck_token_validade
        CHECK (expira_em_utc > criado_em_utc
               AND expira_em_utc <= criado_em_utc + INTERVAL '366 days')
);

CREATE INDEX IF NOT EXISTS ix_tokens_automacao_empresa_id
    ON public.tokens_automacao (empresa_id);


-- ============================================================
-- AUDITORIA: NOVO EVENTO
-- ============================================================

ALTER TABLE public.registros_auditoria
DROP CONSTRAINT IF EXISTS ck_auditoria_evento;

ALTER TABLE public.registros_auditoria
ADD CONSTRAINT ck_auditoria_evento
CHECK (
    evento IN (
        'login',
        'logout',
        'consulta',
        'consulta_sem_evidencia',
        'erro_consulta',
        'configuracao_alterada',
        'automacao_executada'
    )
);


-- ============================================================
-- SEGURANCA
-- ============================================================

ALTER TABLE public.tokens_automacao
ENABLE ROW LEVEL SECURITY;

REVOKE ALL PRIVILEGES
ON TABLE public.tokens_automacao
FROM PUBLIC;

DO $$
DECLARE
    papel TEXT;
BEGIN

    FOREACH papel IN ARRAY ARRAY[
        'anon',
        'authenticated',
        'service_role'
    ]

    LOOP

        IF EXISTS (
            SELECT 1
            FROM pg_roles
            WHERE rolname = papel
        ) THEN

            EXECUTE format(
                'REVOKE ALL PRIVILEGES ON TABLE
                 public.tokens_automacao FROM %I',
                papel
            );

        END IF;

    END LOOP;

END;
$$;


COMMIT;

-- Reversao (somente com autorizacao):
--   DROP TABLE public.tokens_automacao;
--   e restaurar ck_auditoria_evento sem 'automacao_executada'
--   depois de remover ou reclassificar esses registros.
-- ============================================================
-- FIM DA MIGRACAO
-- ============================================================
