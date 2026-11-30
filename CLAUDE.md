# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Visão geral

Assistente em Python/Streamlit para consulta a procedimentos administrativos internos: recupera trechos de documentos (busca por palavras, semântica ou híbrida), envia ao Gemini e só apresenta a resposta depois de validar localmente cada citação. Há duas linhas no mesmo repositório:

- **Versão original** (demo pública no Streamlit Community Cloud, roda `chat.py`): documentos locais em `documentos/`, sem banco.
- **Versão corporativa** (somente local, não homologada para produção): multiempresa, SQLAlchemy (SQLite local / PostgreSQL-Supabase), login Google, governança documental, auditoria, monitoramento de chamadas à IA, métricas, custos e exportação CSV.

Todo o código, nomes de funções, mensagens e commits são em português. Commits seguem Conventional Commits em português (ex.: `feat: implementa ...`).

## Comandos

Instalação (Python 3.12+; CI usa 3.13). `requirements.txt` já inclui semântica (sentence-transformers/torch), OCR e banco via `-r`:

```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-drive.txt   # opcional: Google Drive
```

Testes (unittest, arquivos `test_*.py` na raiz; o CI roda exatamente isto):

```bash
python -m unittest discover -v
python -m unittest test_banco                                   # um arquivo
python -m unittest test_banco.NomeDaClasse.test_nome_do_metodo   # um teste
```

Não há linter ou formatter configurado.

Interfaces Streamlit:

```bash
python -m streamlit run chat.py --server.address=127.0.0.1 --browser.gatherUsageStats=false                     # chat original
python -m streamlit run interface.py --server.address=127.0.0.1 --browser.gatherUsageStats=false                # consulta individual
python -m streamlit run dashboard_metricas.py --server.address=127.0.0.1 --browser.gatherUsageStats=false       # qualidade da recuperação
python -m streamlit run chat_corporativo.py --server.address=127.0.0.1 --server.port=8502 --browser.gatherUsageStats=false
python -m streamlit run painel_admin_corporativo.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

Avaliação e validação:

```bash
python executar_avaliacao.py                 # benchmark de recuperação (sem IA)
python avaliar_gemini.py --modo hibrida      # avaliação real com Gemini (--modo todos para todas as buscas)
python busca_semantica.py                    # baixa/prepara o modelo semântico em .cache_modelos/
```

Docker (imagem da demo, torch CPU-only, roda `chat.py`):

```bash
docker build -t assistente-procedimentos .
docker run --name assistente-procedimentos-container --rm --env-file .env -p 127.0.0.1:8501:8501 assistente-procedimentos
```

## Configuração

- `.env` na raiz: `GEMINI_API_KEY`, `GEMINI_MODEL` (padrão `gemini-3.5-flash-lite` em `consulta_ia.py`), `DATABASE_URL`. Os módulos leem primeiro `os.getenv` e depois `dotenv_values(BASE / ".env")`.
- `.streamlit/secrets.toml`: credenciais OAuth/OIDC do login Google do chat corporativo.
- `DATABASE_URL` aceita apenas `sqlite://` ou PostgreSQL (`banco.normalizar_database_url`). Sem ela, os apps corporativos usam `.dados_corporativos/assistente.db` e chamam `banco.criar_tabelas`.
- `migrations/001_monitoramento_ia.sql` é exclusivo de PostgreSQL (RLS); não executar no SQLite.

## Arquitetura

Módulos planos na raiz (sem pacote). Prefixos indicam a camada: `painel_*` são telas Streamlit, `metricas_*`/`*_ia` são serviços sem UI, `test_<modulo>.py` testa `<modulo>.py`.

**Pipeline de resposta (compartilhado pelas duas versões):**
`app.py` (carregar/normalizar documentos) → `busca.py` / `busca_semantica.py` (modelo `intfloat/multilingual-e5-small`) / `busca_hibrida.py` produzem `citacoes.TrechoCandidato` → `citacoes.preparar_envio` numera os trechos como fontes `F1, F2...` → `consulta_ia.gerar_resposta` chama o Gemini com esquema JSON estruturado → `citacoes.validar_resposta` exige que cada citação esteja contida literalmente no trecho de origem e que o estado seja `respondida`, `parcial` ou `sem_evidencia` → `ApresentacaoResposta`. Nenhuma resposta bruta do modelo é exibida sem essa validação; preserve essa regra ao mexer no fluxo.

**Camada corporativa:**
- `banco.py` (engine, fábrica de sessões, `abrir_sessao`) + `modelos.py` (8 tabelas: `Empresa`, `Area`, `Usuario`, `Documento`, `VersaoDocumento`, `RegistroAuditoria`, `RegistroUtilizacaoIA`, associação usuário-área).
- `controle_acesso.py`, `autenticacao_corporativa.py`, `governanca_documental.py` (versões e vigência), `validacao_documental_segura.py` + `seguranca_ia.py` (detecção de conteúdo inseguro / prompt injection em documentos).
- `base_corporativa.py` → `busca_corporativa.py` → `citacoes_corporativas.py` → `assistente_corporativo.py`: mesmo pipeline acima, mas restrito a documentos e versões vigentes que o usuário pode acessar por empresa e área.
- Todos os serviços filtram por `empresa_id`; o isolamento multiempresa é garantido na aplicação e coberto por testes. Novas consultas devem manter esse filtro.

**Monitoramento e métricas da IA:**
`consulta_ia.gerar_resposta` (e `assistente_corporativo`) aceitam o callback `ao_registrar_chamada`; `chat_corporativo.py` acumula as chamadas numa lista e depois grava cada uma com `registrar_utilizacao_ia_segura` → `persistencia_utilizacao_ia.registrar_utilizacao_ia`, em transação independente (falha de gravação não deve bloquear a resposta). `monitoramento_ia.py` define os dataclasses (`ConsumoTokens`, `RegistroChamadaIA`); tokens ausentes ficam `None`, nunca zero. Sobre esses registros: `metricas_utilizacao_ia`, `metricas_modelos_ia`, `cobertura_tokens_ia`, `metricas_desempenho_ia`, `tarifas_ia` → `custos_ia` → `metricas_custos_ia` → `conversao_monetaria_ia` (valores com `Decimal`), e `exportacao_metricas_ia` (CSV com proteção contra injeção de fórmulas). `periodos_metricas.PeriodoMetricas` define os períodos em UTC-3 com fim exclusivo convertido para UTC, e é compartilhado por todos os painéis. `painel_metricas_corporativas.py` agrega as abas `painel_metricas_*` e é embutido em `painel_admin_corporativo.py`.

**Importação:** `importacao.py` (TXT, DOCX, PDF via pypdf, com `ocr.py`/RapidOCR para PDFs digitalizados ou mistos), `importacao_corporativa.py`, `sincronizar_drive.py`/`verificar_drive.py` (Google Drive, credenciais em `.secrets/`).

## Padrões dos testes

- Testes de banco usam `banco.criar_engine_banco("sqlite:///:memory:")` + `banco.criar_tabelas` + `banco.criar_fabrica_sessoes` no `setUp`; nunca dependem de PostgreSQL.
- Chamadas ao Gemini e ao modelo semântico são substituídas com `unittest.mock.patch`; os testes não fazem chamadas de rede.

## Estilo de código

O código usa formatação bem vertical (um argumento por linha, parênteses envolvendo expressões longas), docstrings e mensagens de erro em português, e exceções próprias por módulo (ex.: `ErroMonitoramentoIA`). Siga o estilo do arquivo que estiver editando.
