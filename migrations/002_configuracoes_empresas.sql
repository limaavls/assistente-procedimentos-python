-- ============================================================
-- PROJETO: ASSISTENTE CORPORATIVO DE PROCEDIMENTOS
-- MIGRACAO: 002
-- DESCRICAO: Configuracoes corporativas por empresa (etapa 8.2)
-- DATA: 2026-12-01
-- BANCO: PostgreSQL 15+
-- ============================================================

-- Requisitos:
-- A tabela empresas e a tabela registros_auditoria devem existir.
--
-- Esta migracao:
-- 1. cria configuracoes_empresas e logotipos_empresas
--    (uma linha por empresa em cada);
-- 2. aceita o evento 'configuracao_alterada' na auditoria;
-- 3. habilita RLS e revoga privilegios dos papeis do Supabase.
--
-- Empresas sem linha usam os valores padrao da aplicacao,
-- por isso nao ha preenchimento de dados.
--
-- Nao executar no SQLite.
-- Executar somente com autorizacao expressa do proprietario,
-- primeiro em banco descartavel e com backup verificado.
-- ============================================================

BEGIN;


CREATE TABLE IF NOT EXISTS public.configuracoes_empresas (

    empresa_id VARCHAR(36) PRIMARY KEY
        REFERENCES public.empresas (id) ON DELETE CASCADE,

    nome_comercial VARCHAR(160) NOT NULL,

    nome_assistente VARCHAR(80) NOT NULL,

    cor_primaria VARCHAR(7) NOT NULL,

    cor_secundaria VARCHAR(7) NOT NULL,

    cor_destaque VARCHAR(7) NOT NULL,

    mensagem_boas_vindas VARCHAR(500) NOT NULL,

    descricao VARCHAR(1000),

    fontes_expandidas BOOLEAN NOT NULL DEFAULT FALSE,

    historico_expandido BOOLEAN NOT NULL DEFAULT FALSE,

    criado_em_utc TIMESTAMPTZ NOT NULL DEFAULT now(),

    atualizado_em_utc TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- Mais restritivo que o modelo ORM (length = 7),
    -- que precisa ser portavel para o SQLite.
    CONSTRAINT ck_configuracao_cor_primaria
        CHECK (cor_primaria ~ '^#[0-9A-F]{6}$'),

    CONSTRAINT ck_configuracao_cor_secundaria
        CHECK (cor_secundaria ~ '^#[0-9A-F]{6}$'),

    CONSTRAINT ck_configuracao_cor_destaque
        CHECK (cor_destaque ~ '^#[0-9A-F]{6}$')
);


-- Logotipo ja reprocessado como PNG pela aplicacao
-- (logotipos_corporativos.py). Tabela separada para nao
-- carregar a imagem junto com a configuracao.

CREATE TABLE IF NOT EXISTS public.logotipos_empresas (

    empresa_id VARCHAR(36) PRIMARY KEY
        REFERENCES public.empresas (id) ON DELETE CASCADE,

    conteudo_png BYTEA NOT NULL,

    largura INTEGER NOT NULL,

    altura INTEGER NOT NULL,

    sha256 VARCHAR(64) NOT NULL,

    criado_em_utc TIMESTAMPTZ NOT NULL DEFAULT now(),

    atualizado_em_utc TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT ck_logotipo_dimensoes
        CHECK (largura > 0 AND altura > 0),

    CONSTRAINT ck_logotipo_sha256
        CHECK (sha256 ~ '^[0-9a-f]{64}$'),

    -- 2 MB de margem; a aplicacao grava no maximo 512x512.
    CONSTRAINT ck_logotipo_tamanho
        CHECK (octet_length(conteudo_png) <= 2097152)
);


-- ============================================================
-- AUDITORIA: NOVO EVENTO
-- ============================================================

-- A troca de CHECK adquire bloqueio exclusivo breve em
-- registros_auditoria e valida as linhas existentes.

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
        'configuracao_alterada'
    )
);


-- ============================================================
-- SEGURANCA
-- ============================================================


ALTER TABLE public.configuracoes_empresas
ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.logotipos_empresas
ENABLE ROW LEVEL SECURITY;


REVOKE ALL PRIVILEGES
ON TABLE public.configuracoes_empresas, public.logotipos_empresas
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
                 public.configuracoes_empresas,
                 public.logotipos_empresas FROM %I',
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

-- RLS habilitado sem politicas nao comprova isolamento;
-- papeis privilegiados podem ignorar RLS.
--
-- A autorizacao (administrador ativo da propria empresa)
-- e feita em persistencia_configuracoes_corporativas.py.
--
-- Reversao (somente com autorizacao):
--   DROP TABLE public.logotipos_empresas;
--   DROP TABLE public.configuracoes_empresas;
--   e restaurar ck_auditoria_evento sem 'configuracao_alterada'
--   depois de remover ou reclassificar esses registros.
--
-- ============================================================
-- FIM DA MIGRACAO
-- ============================================================
