-- ============================================================
-- PROJETO: ASSISTENTE CORPORATIVO DE PROCEDIMENTOS
-- MIGRACAO: 001
-- DESCRICAO: Monitoramento da utilizacao da IA
-- DATA: 2026-11-26
-- BANCO: PostgreSQL 15+
-- ============================================================

-- Requisitos:
-- As tabelas empresas e usuarios devem existir.
--
-- Esta migracao cria a estrutura de monitoramento,
-- habilita RLS e reforca a integridade empresarial.
--
-- Nao executar no SQLite.
-- ============================================================

BEGIN;


CREATE TABLE IF NOT EXISTS public.registros_utilizacao_ia (

    id VARCHAR(36) PRIMARY KEY,

    empresa_id VARCHAR(36) NOT NULL,

    usuario_id VARCHAR(36),

    provedor VARCHAR(40) NOT NULL,

    modelo VARCHAR(160) NOT NULL,

    sucesso BOOLEAN NOT NULL,

    tokens_entrada BIGINT,

    tokens_saida BIGINT,

    tokens_total BIGINT,

    tokens_pensamento BIGINT,

    tokens_cache BIGINT,

    duracao_ms DOUBLE PRECISION NOT NULL,

    tipo_erro VARCHAR(120),

    codigo_erro INTEGER,

    criado_em_utc TIMESTAMP WITH TIME ZONE NOT NULL,

    CONSTRAINT fk_utilizacao_ia_empresa
        FOREIGN KEY (empresa_id)
        REFERENCES public.empresas(id)
        ON DELETE CASCADE,

    CONSTRAINT fk_utilizacao_ia_usuario
        FOREIGN KEY (usuario_id)
        REFERENCES public.usuarios(id)
        ON DELETE SET NULL,

    CONSTRAINT ck_utilizacao_ia_tokens_entrada
        CHECK (
            tokens_entrada IS NULL
            OR tokens_entrada >= 0
        ),

    CONSTRAINT ck_utilizacao_ia_tokens_saida
        CHECK (
            tokens_saida IS NULL
            OR tokens_saida >= 0
        ),

    CONSTRAINT ck_utilizacao_ia_tokens_total
        CHECK (
            tokens_total IS NULL
            OR tokens_total >= 0
        ),

    CONSTRAINT ck_utilizacao_ia_tokens_pensamento
        CHECK (
            tokens_pensamento IS NULL
            OR tokens_pensamento >= 0
        ),

    CONSTRAINT ck_utilizacao_ia_tokens_cache
        CHECK (
            tokens_cache IS NULL
            OR tokens_cache >= 0
        ),

    CONSTRAINT ck_utilizacao_ia_duracao
        CHECK (
            duracao_ms >= 0
            AND duracao_ms < 'Infinity'::DOUBLE PRECISION
        ),

    CONSTRAINT ck_utilizacao_ia_codigo_erro
        CHECK (
            codigo_erro IS NULL
            OR codigo_erro BETWEEN 100 AND 599
        ),

    CONSTRAINT ck_utilizacao_ia_resultado
        CHECK (
            (
                sucesso = TRUE
                AND tipo_erro IS NULL
                AND codigo_erro IS NULL
            )
            OR
            (
                sucesso = FALSE
                AND tipo_erro IS NOT NULL
            )
        ),

    CONSTRAINT ck_utilizacao_ia_provedor
        CHECK (
            LENGTH(TRIM(provedor)) > 0
        ),

    CONSTRAINT ck_utilizacao_ia_modelo
        CHECK (
            LENGTH(TRIM(modelo)) > 0
        )
);


-- ============================================================
-- INDICES
-- ============================================================


CREATE INDEX IF NOT EXISTS ix_utilizacao_ia_empresa_periodo
ON public.registros_utilizacao_ia (
    empresa_id,
    criado_em_utc
);


CREATE INDEX IF NOT EXISTS ix_utilizacao_ia_usuario_periodo
ON public.registros_utilizacao_ia (
    empresa_id,
    usuario_id,
    criado_em_utc
);


CREATE INDEX IF NOT EXISTS ix_utilizacao_ia_modelo_periodo
ON public.registros_utilizacao_ia (
    empresa_id,
    provedor,
    modelo,
    criado_em_utc
);


CREATE INDEX IF NOT EXISTS ix_registros_utilizacao_ia_usuario_id
ON public.registros_utilizacao_ia (
    usuario_id
);


CREATE INDEX IF NOT EXISTS ix_registros_utilizacao_ia_criado_em_utc
ON public.registros_utilizacao_ia (
    criado_em_utc
);


-- ============================================================
-- INTEGRIDADE ENTRE EMPRESA E USUARIO
-- ============================================================


DO $$
BEGIN

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'uq_usuarios_empresa_id_id'
        AND conrelid = 'public.usuarios'::regclass
    ) THEN

        ALTER TABLE public.usuarios
        ADD CONSTRAINT uq_usuarios_empresa_id_id
        UNIQUE (empresa_id, id);

    END IF;


    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'fk_utilizacao_ia_empresa_usuario'
        AND conrelid =
            'public.registros_utilizacao_ia'::regclass
    ) THEN

        ALTER TABLE public.registros_utilizacao_ia
        ADD CONSTRAINT fk_utilizacao_ia_empresa_usuario
        FOREIGN KEY (empresa_id, usuario_id)
        REFERENCES public.usuarios (empresa_id, id)
        ON DELETE SET NULL (usuario_id);

    END IF;

END;
$$;


-- ============================================================
-- SEGURANCA
-- ============================================================


ALTER TABLE public.registros_utilizacao_ia
ENABLE ROW LEVEL SECURITY;


REVOKE ALL PRIVILEGES
ON TABLE public.registros_utilizacao_ia
FROM PUBLIC;


-- Papeis especificos do Supabase.
-- A verificacao permite utilizar a migracao tambem
-- em instalacoes PostgreSQL sem esses papeis.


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
                 public.registros_utilizacao_ia FROM %I',
                papel
            );

        END IF;

    END LOOP;

END;
$$;


COMMIT;


-- ============================================================
-- OBSERVACOES
-- ============================================================

-- O backend atual utiliza conexao direta ao PostgreSQL.
--
-- Papeis privilegiados podem ignorar RLS.
--
-- A autenticacao e a autorizacao empresarial continuam
-- obrigatorias na camada da aplicacao.
--
-- A migracao evita recriar objetos com nomes existentes,
-- mas nao substitui uma verificacao de compatibilidade
-- das estruturas previamente instaladas.
--
-- Antes da producao:
-- 1. Configurar papel dedicado para o backend.
-- 2. Revisar privilegios e politicas RLS.
-- 3. Validar isolamento entre empresas.
-- 4. Proteger o painel administrativo.
-- 5. Revisar a retencao dos registros.
--
-- ============================================================
-- FIM DA MIGRACAO
-- ============================================================