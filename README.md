# Assistente de Procedimentos Administrativos

**Pergunte em português e receba a resposta com o trecho do documento que a comprova.**

[**Abrir a demonstração**](https://assistente-procedimentos-victor.streamlit.app/) · documentos fictícios, sem cadastro

![Pergunta sobre o prazo de ajuste do ponto, respondida com a fonte e o trecho do documento](docs/demo-resposta.jpg)

## O problema

Em muitas empresas, a regra existe, mas está perdida em algum PDF. As pessoas perguntam ao colega, e cada um responde de um jeito. Uma IA comum responde rápido, mas pode inventar um prazo.

## A solução

1. **Busca** os trechos dos documentos que tratam da pergunta: por palavras, por significado ou pelas duas formas juntas.
2. **Envia** só esses trechos ao Gemini, e só depois que a pessoa autoriza.
3. **Confere** cada citação. Se o texto citado não existe no trecho original, a resposta é rejeitada.
4. **Admite** quando não sabe: "Não encontrei essa informação nos trechos consultados."

A conferência garante que o trecho citado existe, não que a interpretação da IA esteja certa. Por isso, a tela sempre pede revisão humana.

## Experimente

A demonstração pode levar um ou dois minutos para abrir se estiver parada. Faça a pergunta, marque a autorização e clique em "Gerar resposta com IA". Sugestões:

- "Como corrigir o registro de ponto?"
- "Qual o prazo para solicitar o ajuste do ponto?"
- "Qual o valor do vale-refeição?" (não está nos documentos)

## O que há no projeto

| | Versão original | Versão corporativa |
| --- | --- | --- |
| Onde roda | Demonstração pública | Somente em ambiente local |
| Para quê | Consultar documentos com respostas verificáveis | Usar o mesmo assistente em várias empresas |
| Destaques | Importação de PDF, DOCX e imagens com OCR (só no seu computador) | Login Google, acesso por área, versões e vigência dos documentos, auditoria e custos da IA |

- **Mais de 2.000 testes automatizados**, executados a cada envio pelo GitHub Actions, sem chamadas reais à IA.
- **Tecnologias:** Python, Streamlit, SQLAlchemy, PostgreSQL/Supabase, Gemini, Sentence Transformers e Docker.

> Projeto de estudo e portfólio, em desenvolvimento. A versão corporativa ainda não está pronta para dados reais; veja o que falta em [Limitações e requisitos para produção](#limitações-e-requisitos-para-produção).

## Rodar no seu computador

Requer Python 3.12 ou superior:

```bash
git clone https://github.com/limaavls/assistente-procedimentos-python.git
cd assistente-procedimentos-python
python -m pip install -r requirements.txt
python -m streamlit run chat.py --server.address=127.0.0.1
```

Para gerar respostas, crie um arquivo `.env` com a sua `GEMINI_API_KEY`. Mais detalhes em [Instalação](#instalação) e [Configuração do ambiente](#configuração-do-ambiente).

**Autor:** Victor Lima Silva · [GitHub](https://github.com/limaavls)

---

O restante deste documento é a referência técnica. Atalhos: [arquitetura](#arquitetura-geral) · [citações verificáveis](#citações-verificáveis) · [estratégias de busca](#estratégias-de-busca) · [avaliação](#avaliação-automática) · [testes](#testes-automatizados) · [próximas etapas](#próximas-etapas)

---

# Versões do projeto

## Versão original

A versão original utiliza documentos locais e possui:

- Consulta individual.
- Chat com contexto limitado.
- Importação de documentos.
- OCR local.
- Busca por palavras.
- Busca semântica.
- Busca híbrida.
- Integração opcional com Gemini.
- Citações verificáveis.
- Avaliação automática.
- Dashboard de qualidade.
- Sincronização com Google Drive.
- Docker.
- Demonstração online.

## Versão corporativa

A evolução corporativa acrescenta:

- Estrutura multiempresa.
- Persistência em banco de dados.
- PostgreSQL e Supabase.
- Compatibilidade local com SQLite.
- Autenticação Google no chat corporativo.
- Perfis de usuários.
- Controle de acesso por área.
- Governança documental.
- Versionamento de documentos.
- Controle de vigência.
- Painel administrativo.
- Auditoria corporativa.
- Segurança inicial da inteligência artificial.
- Monitoramento das chamadas à IA.
- Indicadores de utilização.
- Indicadores individuais por usuário.
- Contabilização de tokens.
- Estimativas financeiras.
- Conversão monetária.
- Indicadores de desempenho.
- Exportação de relatórios CSV.

A autenticação e a autorização do painel administrativo ainda precisam ser reforçadas antes de sua utilização em produção.

---

# Funcionalidades

| Recurso | Funcionamento |
| --- | --- |
| Consulta individual | Pesquisa e recuperação de trechos de documentos. |
| Conversa | Perguntas complementares com contexto limitado. |
| Importação local | Importação de TXT, PDF, DOCX e imagens compatíveis. |
| Prévia de importação | Revisão do conteúdo antes da inclusão. |
| OCR | Extração de texto de imagens e documentos digitalizados. |
| PDFs mistos | Extração textual e OCR somente quando necessário. |
| Busca por palavras | Recuperação por correspondência lexical. |
| Busca semântica | Recuperação por similaridade de embeddings. |
| Busca híbrida | Combinação de rankings lexical e semântico. |
| Gemini API | Geração opcional de respostas com inteligência artificial. |
| Citações verificáveis | Conferência local das evidências apresentadas. |
| Histórico de fontes | Preservação das referências utilizadas nas respostas. |
| Avaliação automática | Verificação de recuperação e qualidade das respostas. |
| Dashboard de qualidade | Acompanhamento dos resultados de avaliação. |
| Multiempresa | Organização dos registros por empresa. |
| Banco de dados | Persistência dos dados corporativos. |
| Autenticação Google | Identificação de usuários no chat corporativo. |
| Perfis de acesso | Administrador, gestor e colaborador. |
| Controle por área | Associação entre usuários e áreas autorizadas. |
| Governança documental | Cadastro e organização de documentos. |
| Versionamento | Histórico de versões documentais. |
| Vigência | Controle da versão válida para consulta. |
| Painel administrativo | Gerenciamento das estruturas corporativas. |
| Auditoria | Registro dos eventos de utilização. |
| Segurança inicial | Validação documental e proteção inicial da IA. |
| Monitoramento | Registro de chamadas ao provedor de IA. |
| Métricas corporativas | Indicadores consolidados por empresa. |
| Métricas individuais | Indicadores por usuário. |
| Filtros temporais | Análise de períodos predefinidos e personalizados. |
| Contabilização de tokens | Registro e consolidação do consumo conhecido. |
| Cobertura de metadados | Identificação de informações ausentes. |
| Indicadores financeiros | Estimativas de custos por chamada e período. |
| Tarifas históricas | Aplicação de preços conforme vigência cadastrada. |
| Simulação tarifária | Cálculo com uma data de referência alternativa. |
| Conversão monetária | Conversão de USD para BRL. |
| Desempenho | Tempos de resposta e percentis. |
| Exportação CSV | Geração de cinco tipos de relatórios. |
| Google Drive | Sincronização com uma pasta previamente aprovada. |
| Docker | Execução da versão original em ambiente isolado. |
| Testes automatizados | Validação de funcionalidades e integrações. |

---

# Arquitetura geral

## Fluxo de recuperação e resposta

```text
Documentos
    |
    v
Importação / Google Drive
    |
    v
Extração de texto
    |
    v
OCR quando necessário
    |
    v
Base de documentos
    |
    v
Estratégia de recuperação
    |
    +-- Busca por palavras
    |
    +-- Busca semântica
    |
    +-- Busca híbrida
    |
    v
Trechos candidatos
    |
    v
Referências locais F1, F2, F3...
    |
    v
Preparação da consulta
    |
    v
Gemini API, quando autorizada
    |
    v
Resposta estruturada
    |
    v
Validação das citações
    |
    v
Apresentação da resposta
```

## Arquitetura corporativa

```text
Usuário
    |
    v
Autenticação Google
    |
    v
Identificação empresarial
    |
    v
Validação de perfil e áreas
    |
    v
Assistente corporativo
    |
    +-- Documentos autorizados
    |
    +-- Versões vigentes
    |
    +-- Recuperação de informações
    |
    +-- Validação de evidências
    |
    v
Gemini API
    |
    +-- Registro de utilização
    |
    +-- Registro de duração
    |
    +-- Registro de tokens
    |
    +-- Registro de erros
    |
    v
PostgreSQL / Supabase
    |
    +-- Auditoria
    |
    +-- Métricas empresariais
    |
    +-- Indicadores individuais
    |
    +-- Custos estimados
    |
    +-- Desempenho
    |
    v
Painel administrativo
    |
    v
Exportação de relatórios
```

A arquitetura representa os componentes implementados. Os controles administrativos e a segurança em nível de banco ainda exigem validação e reforço para produção.

---

# Tecnologias utilizadas

| Tecnologia | Aplicação |
| --- | --- |
| Python | Linguagem principal. |
| Streamlit | Interfaces web e dashboards. |
| SQLAlchemy | Persistência e consultas ao banco. |
| SQLite | Desenvolvimento e testes locais. |
| PostgreSQL | Banco de dados corporativo. |
| Supabase | Infraestrutura de banco de dados PostgreSQL. |
| Google OAuth/OIDC | Autenticação no chat corporativo. |
| Gemini API | Geração de respostas. |
| Google Drive API | Sincronização documental. |
| Sentence Transformers | Busca semântica. |
| PyTorch | Processamento dos modelos de embeddings. |
| RapidOCR | Reconhecimento óptico de caracteres. |
| ONNX Runtime | Execução dos modelos de OCR. |
| PyMuPDF | Processamento de PDFs. |
| Pandas | Organização de indicadores e gráficos. |
| Decimal | Precisão dos cálculos monetários. |
| Docker | Containerização da aplicação. |
| unittest | Testes automatizados. |
| GitHub Actions | Automação das verificações do projeto. |
| Git e GitHub | Controle de versão. |

---

# Citações verificáveis

O módulo `citacoes.py` centraliza a preparação, validação e apresentação das evidências utilizadas pela inteligência artificial.

Cada consulta gera referências locais para os trechos efetivamente enviados:

```text
F1
F2
F3
...
```

Essas referências pertencem exclusivamente à consulta atual.

Uma referência F1 de determinada pergunta não representa necessariamente o mesmo documento de outra pergunta.

## Estrutura de resposta

A resposta da inteligência artificial segue uma estrutura equivalente a:

```json
{
  "status": "respondida",
  "itens": [
    {
      "texto": "Orientação baseada nos documentos.",
      "evidencias": [
        {
          "fonte_id": "F1",
          "citacao": "Passagem literal existente no trecho enviado."
        }
      ]
    }
  ]
}
```

## Estados aceitos

| Status | Significado |
| --- | --- |
| respondida | Existem itens fundamentados nas evidências. |
| parcial | Somente parte da pergunta pôde ser respondida. |
| sem_evidencia | Não existem evidências suficientes para responder. |

Quando não existe evidência suficiente:

```text
Não encontrei essa informação nos trechos consultados.
```

## Validação local

A aplicação verifica:

- JSON válido.
- Status permitido.
- Estrutura esperada.
- Existência da fonte.
- Fonte pertencente à consulta atual.
- Citação não vazia.
- Citação existente no trecho correspondente.
- Orientação acompanhada de evidência.
- Ausência de itens quando o status é sem_evidencia.

A comparação normaliza espaços e quebras de linha.

Não existe correção aproximada de palavras, números, negações, datas ou valores.

Exemplo:

```text
Documento:
O prazo é de 5 dias úteis.

Citação:
O prazo é de 10 dias úteis.

Resultado:
REJEITADA
```

## Limite da validação

A validação confirma a existência da fonte e da passagem citada.

Ela não comprova que a interpretação da inteligência artificial está necessariamente correta.

Por esse motivo, a aplicação apresenta avisos sobre a necessidade de revisão humana.

---

# Localização das fontes

As buscas preservam a posição dos trechos sempre que possível.

A estrutura `TrechoCandidato` registra:

```text
texto
inicio
fim
indice_recorte
```

## Documentos PDF

Os marcadores de página são mantidos:

```text
[Página 1]
[Página 2]
[Página 3]
```

Isso permite localizar as citações quando a posição é confiável.

Exemplos:

```text
Página 3
Páginas 3-4
```

O número interno de um recorte semântico não é considerado número de página.

---

# OCR local

O módulo `ocr.py` permite trabalhar com imagens e páginas digitalizadas.

Tecnologias utilizadas:

- RapidOCR.
- ONNX Runtime.
- PyMuPDF.

## Formatos aceitos

```text
PNG
JPG
JPEG
BMP
TIF
TIFF
WEBP
```

## PDFs digitalizados

O sistema tenta inicialmente realizar a extração textual convencional.

Quando uma página não possui texto extraível, ela é renderizada para processamento por OCR.

```text
Página PDF
    |
    v
Possui texto extraível?
    |
    +-- Sim: extração textual
    |
    +-- Não: renderização e OCR
```

## PDFs mistos

Exemplo:

```text
[Página 1]
Texto extraído normalmente.

[Página 2]
[Extração: OCR]
Texto reconhecido pelo OCR.

[Página 3]
Texto extraído normalmente.
```

## Limites

| Configuração | Valor |
| --- | --- |
| DPI padrão | 200 |
| DPI mínimo | 72 |
| DPI máximo | 300 |
| Limite de pixels por página | 25.000.000 |

PDFs protegidos continuam sendo recusados.

## Revisão do OCR

O reconhecimento óptico pode interpretar incorretamente:

- Letras.
- Números.
- Datas.
- Acentos.
- Valores.
- Nomes.
- Pontuação.

A aplicação não corrige automaticamente o conteúdo reconhecido.

---

# Estratégias de busca

O assistente possui três estratégias de recuperação:

1. Busca por palavras.
2. Busca semântica local.
3. Busca híbrida.

Todas retornam o mesmo contrato interno:

```text
arquivo
texto original
lista de TrechoCandidato
```

## Busca por palavras

Implementada em:

```text
busca.py
```

Classifica documentos conforme palavras distintas em comum com a pergunta.

Características:

- Desconsidera diferenças entre maiúsculas e minúsculas.
- Desconsidera acentos.
- Preserva posições dos parágrafos.
- Não reconhece sinônimos automaticamente.

É especialmente útil para códigos, siglas, nomes, termos exatos e expressões literais.

## Busca semântica

Implementada em:

```text
busca_semantica.py
```

Modelo utilizado:

```text
intfloat/multilingual-e5-small
```

Fluxo:

```text
Pergunta
    |
    v
Embedding da pergunta
    |
    v
Comparação com embeddings dos documentos
    |
    v
Similaridade
    |
    v
Ranking de trechos
```

Configuração da base original de demonstração:

| Item | Regra |
| --- | --- |
| Execução | CPU local |
| Recortes | Até 300 tokens |
| Sobreposição | 50 tokens |
| Tamanho da base | Sem limite fixo; até 5.000 trechos reaproveitados em memória |
| Documentos finais | Até 3 |
| Trechos por documento | Até 2 |

O modelo é armazenado localmente em:

```text
.cache_modelos/
```

## Busca híbrida

Implementada em:

```text
busca_hibrida.py
```

Combina busca por palavras e busca semântica utilizando Reciprocal Rank Fusion, ou RRF.

Configuração:

```python
RRF_K = 60
PESO_PALAVRAS = 1.0
PESO_SEMANTICA = 1.0
```

| Configuração | Valor |
| --- | --- |
| Documentos finais | Até 3 |
| Trechos por documento | Até 4 |
| Peso lexical | 1.0 |
| Peso semântico | 1.0 |
| RRF K | 60 |

---

# Avaliação automática

Arquivos principais:

```text
avaliacao.py
casos_avaliacao.py
executar_avaliacao.py
avaliar_respostas_controladas.py
avaliar_gemini.py
```

A base original de avaliação possui 12 casos fictícios documentados.

O sistema verifica:

- Recuperação dos documentos esperados.
- Termos esperados.
- Termos proibidos.
- Status da resposta.
- Validade das citações.
- Falhas operacionais.
- Qualidade das respostas.

## Métricas de recuperação

São calculadas:

- Precision.
- Recall.
- Reciprocal Rank.
- Mean Reciprocal Rank (MRR).

## Benchmark de recuperação

Execute:

```powershell
python executar_avaliacao.py
```

Resultados históricos observados:

| Estratégia | Aprovação de recuperação | Recall | MRR |
| --- | --- | --- | --- |
| Palavras | 91,7% | 0,917 | 0,819 |
| Semântica | 100% | 1,000 | 1,000 |
| Híbrida | 100% | 1,000 | 0,903 |

Esses resultados correspondem ao conjunto fictício utilizado naquela avaliação.

Não representam uma garantia de desempenho em outras bases documentais.

## Avaliação opcional com Gemini

```powershell
python avaliar_gemini.py --modo hibrida
```

Ou:

```powershell
python avaliar_gemini.py --modo todos
```

A avaliação real exige autorização explícita.

## Falhas de qualidade e falhas operacionais

Falhas de qualidade incluem:

- Documento esperado não recuperado.
- Status incorreto.
- Conteúdo esperado ausente.
- Citação rejeitada.

Falhas operacionais incluem:

- HTTP 429.
- Falha de conexão.
- Indisponibilidade da API.
- Outros erros técnicos.

As falhas operacionais são registradas separadamente.

## Resultados locais

Os resultados das avaliações são armazenados em:

```text
.avaliacoes/
```

---

# Dashboard de qualidade

Arquivos:

```text
dashboard_metricas.py
metricas_dashboard.py
```

Execução:

```powershell
python -m streamlit run dashboard_metricas.py --server.address=127.0.0.1 --browser.gatherUsageStats=false
```

Indicadores apresentados:

- Execuções.
- Casos avaliados.
- Falhas operacionais.
- Taxa de aprovação.
- Precision.
- Recall.
- MRR.
- Citações válidas.
- Conteúdo válido.
- Status válido.
- Histórico.
- Comparação entre modos de busca.

O dashboard possui compatibilidade com resultados antigos de avaliação.

Este dashboard mede a qualidade das avaliações do assistente e não deve ser confundido com o painel corporativo de utilização.

---

# Estrutura multiempresa

A versão corporativa organiza os registros por empresa.

Cada empresa pode possuir:

- Áreas.
- Usuários.
- Documentos.
- Versões documentais.
- Registros de auditoria.
- Registros de utilização da inteligência artificial.

Os serviços corporativos aplicam filtros por empresa e verificações de vínculo.

O isolamento na camada de aplicação foi contemplado nos testes automatizados.

A proteção completa em nível de banco, autenticação e autorização administrativa ainda exige reforço antes da disponibilização comercial.

---

# Banco de dados corporativo

Arquivos principais:

```text
banco.py
modelos.py
```

Tecnologias:

```text
SQLAlchemy
SQLite
PostgreSQL
Supabase
```

## SQLite

Utilizado para:

- Desenvolvimento local.
- Testes automatizados.
- Bancos temporários.
- Validação independente de serviços externos.

Banco local padrão do painel administrativo:

```text
.dados_corporativos/assistente.db
```

## PostgreSQL

Utilizado para persistência corporativa.

A conexão é configurada por meio da variável:

```text
DATABASE_URL
```

## Supabase

O Supabase fornece a infraestrutura PostgreSQL utilizada na evolução corporativa.

Estrutura de tabelas implementada:

| Tabela | Finalidade |
| --- | --- |
| empresas | Cadastro das empresas. |
| areas | Áreas organizacionais. |
| usuarios | Cadastro e perfis de usuários. |
| usuario_areas | Associação entre usuários e áreas. |
| documentos_corporativos | Cadastro dos documentos. |
| versoes_documento | Histórico e conteúdo das versões. |
| registros_auditoria | Eventos corporativos. |
| registros_utilizacao_ia | Monitoramento das chamadas à IA. |

Total: oito tabelas na estrutura corporativa documentada.

A etapa 8 acrescenta duas tabelas, definidas em `migrations/002_configuracoes_empresas.sql`. A migração foi aplicada no Supabase em 02/12/2026, com autorização do proprietário, diretamente no banco existente (sem ensaio prévio em banco descartável, porque o download oficial do PostgreSQL estava indisponível). Antes, foram feitos uma checagem somente leitura e um backup lógico local das oito tabelas. Depois, a estrutura foi conferida e uma gravação de teste foi revertida:

| Tabela | Finalidade |
| --- | --- |
| configuracoes_empresas | Identidade visual e textual de cada empresa (uma linha por empresa). |
| logotipos_empresas | Logotipo reprocessado como PNG (uma linha por empresa). |

A mesma migração passa a aceitar o evento `configuracao_alterada` na restrição `ck_auditoria_evento` de `registros_auditoria`.

Bancos SQLite locais já existentes recebem as tabelas novas pelo `create_all`, mas **não** recebem a nova restrição de auditoria. Neles, salvar a personalização falha até o banco local ser recriado ou migrado.

## Migração do monitoramento

Arquivo:

```text
migrations/001_monitoramento_ia.sql
```

A migração inclui a estrutura de monitoramento da inteligência artificial e proteções adicionais de integridade no PostgreSQL.

Entre os controles implementados:

- Relacionamento com a empresa.
- Relacionamento opcional com usuário.
- Restrições para valores de tokens.
- Restrições de duração.
- Índices de consulta.
- Proteção contra associação de usuários de outra empresa.
- Preservação do histórico de utilização após exclusão de usuários.

A migração foi validada em banco de desenvolvimento.

Não deve ser reaplicada indiscriminadamente em ambientes existentes.

A estratégia completa de migrações para instalações novas e atualizações futuras ainda precisa ser consolidada.

## Row Level Security

As tabelas corporativas possuem configuração inicial de RLS no Supabase.

Entretanto, a ativação de RLS, isoladamente, não garante isolamento empresarial.

O desenvolvimento ainda utiliza uma conexão administrativa privilegiada em determinados componentes.

Antes da produção será necessário:

- Configurar uma função de banco com privilégios mínimos.
- Implementar políticas adequadas de acesso.
- Revisar as permissões das tabelas.
- Validar o isolamento entre empresas no PostgreSQL.
- Impedir acesso direto não autorizado.
- Revisar a utilização de credenciais privilegiadas.

---

# Autenticação e controle de acesso

Arquivos principais:

```text
controle_acesso.py
chat_corporativo.py
assistente_corporativo.py
```

## Autenticação Google

O chat corporativo possui integração de autenticação Google.

A configuração utiliza os recursos de autenticação do Streamlit e credenciais OAuth/OIDC.

Informações necessárias:

- Client ID.
- Client Secret.
- Redirect URI.
- Cookie secret.
- Configuração do provedor de identidade.

As credenciais devem ser armazenadas localmente em:

```text
.streamlit/secrets.toml
```

Nunca inclua os valores reais no repositório.

## Perfis

| Perfil | Finalidade |
| --- | --- |
| administrador | Administração e gerenciamento, conforme autorização implementada. |
| gestor | Acompanhamento e acesso às informações permitidas. |
| colaborador | Consulta aos procedimentos autorizados. |

## Controle de áreas

Os usuários podem ser associados a áreas organizacionais.

Documentos podem possuir:

- Associação com uma área específica.
- Classificação como documento geral da empresa.

A consulta corporativa considera os vínculos e as permissões aplicáveis.

## Acesso ao painel administrativo

O painel administrativo é o console do operador da plataforma: lista todas as empresas, cadastra empresas e exibe a auditoria de todas elas.

Por isso, o acesso não depende do perfil de um usuário dentro de uma empresa. Ele exige:

- Login Google pelo mesmo mecanismo do chat corporativo.
- E-mail confirmado pelo provedor (`email_verified`).
- E-mail presente em `OPERADORES_PLATAFORMA`, no `.env` ou no ambiente, separado por vírgula ou ponto e vírgula.

Sem `OPERADORES_PLATAFORMA` configurado, ninguém entra. Nenhum dado do painel é carregado antes dessa verificação (`acesso_painel_admin.py`).

## Limitações atuais

- O operador tem acesso a todas as empresas. Administradores de cada empresa ainda não possuem um painel restrito à própria empresa; a personalização da identidade é feita por eles no chat corporativo.
- Entradas e saídas do painel administrativo ainda não são registradas na auditoria, porque o operador não pertence a uma empresa.
- O banco continua acessado com credenciais privilegiadas; RLS e privilégios mínimos seguem pendentes.

O painel não deve ser exposto publicamente enquanto essas pendências existirem.

---

# Governança documental

Arquivos principais:

```text
governanca_documental.py
importacao_corporativa.py
validacao_documental_segura.py
```

Funcionalidades:

- Cadastro de documentos.
- Identificação por código.
- Classificação por tipo.
- Associação com áreas.
- Importação de conteúdo.
- Prévia da extração.
- Revisão textual.
- Cadastro de versões.
- Identificação de responsáveis.
- Identificação de aprovadores.
- Controle de vigência.
- Histórico documental.
- Validação inicial de segurança.

## Ciclo documental

```text
Cadastro do documento
    |
    v
Importação do arquivo
    |
    v
Extração de texto
    |
    v
OCR quando necessário
    |
    v
Revisão do conteúdo
    |
    v
Criação da versão como rascunho
    |
    v
Validação documental
    |
    v
Publicação
    |
    v
Versão vigente
```

As consultas corporativas devem utilizar as versões vigentes e autorizadas dos documentos.

---

# Auditoria corporativa

A auditoria registra eventos relacionados à utilização da aplicação.

Entre os eventos monitorados:

- Login.
- Logout.
- Consultas.
- Consultas sem evidência.
- Erros de consulta.
- Status das respostas.
- Utilização da inteligência artificial.

O painel de auditoria permite acompanhar os registros corporativos.

Arquivo de interface:

```text
painel_auditoria_corporativa.py
```

Os registros de auditoria são utilizados para calcular indicadores empresariais e individuais.

A retenção de dados, a minimização de informações pessoais, a proteção de perguntas registradas e a auditoria de exportações ainda precisam ser revisadas para produção.

---

# Segurança inicial da inteligência artificial

A solução possui mecanismos iniciais de proteção e validação.

Entre eles:

- Controle de acesso aos documentos.
- Validação de versões antes da publicação.
- Identificação de conteúdo potencialmente inseguro.
- Validação local de citações.
- Conferência das referências utilizadas.
- Tratamento de respostas sem evidência.
- Tratamento de erros operacionais.
- Separação entre dados empresariais.
- Proteção inicial contra instruções indevidas em documentos.
- Mensagens de erro controladas em módulos de métricas.

Esses mecanismos não eliminam todos os riscos de prompt injection, interpretação incorreta, exposição de dados ou acesso indevido.

A segurança deve ser considerada uma atividade contínua.

---

# Monitoramento da inteligência artificial

Arquivos principais:

```text
monitoramento_ia.py
persistencia_utilizacao_ia.py
consulta_ia.py
```

O monitoramento registra informações das chamadas realizadas ao provedor de inteligência artificial.

## Informações registradas

| Campo | Descrição |
| --- | --- |
| empresa_id | Empresa associada à utilização. |
| usuario_id | Usuário associado, quando disponível. |
| provedor | Provedor de IA. |
| modelo | Modelo utilizado. |
| sucesso | Resultado da operação monitorada. |
| duracao_ms | Duração em milissegundos. |
| tokens_entrada | Tokens de entrada informados. |
| tokens_saida | Tokens de saída informados. |
| tokens_total | Total de tokens informado. |
| tokens_pensamento | Tokens de pensamento informados. |
| tokens_cache | Tokens de cache informados. |
| tipo_erro | Classificação do erro. |
| codigo_erro | Código de erro, quando disponível. |
| criado_em_utc | Data e horário de persistência. |

O registro é realizado a partir das informações disponibilizadas pelo SDK da IA.

Informações ausentes são preservadas como valores nulos.

## Persistência

O monitoramento corporativo utiliza uma transação independente para registrar as chamadas.

Uma falha de persistência não deve necessariamente impedir a apresentação da resposta original ao usuário.

Ainda não existe uma fila persistente para recuperar registros que não puderam ser armazenados.

## Significado de sucesso

Uma chamada bem-sucedida significa que a operação monitorada retornou com sucesso.

Isso não significa necessariamente que:

- A resposta está correta.
- As citações foram aprovadas.
- A pergunta foi integralmente respondida.
- O usuário ficou satisfeito.

Os indicadores da API e os indicadores de qualidade documental são analisados separadamente.

---

# Métricas corporativas

Arquivos:

```text
metricas_corporativas.py
metricas_usuarios.py
periodos_metricas.py
```

## Indicadores por empresa

- Total de consultas.
- Consultas respondidas.
- Consultas sem evidência.
- Erros de consulta.
- Taxa de respostas completas.
- Usuários com atividade.
- Consultas com inteligência artificial.
- Consultas sem inteligência artificial.
- Eventos de auditoria.
- Logins.
- Logouts.

## Indicadores por usuário

- Identificação do usuário.
- Perfil.
- Situação cadastral.
- Total de consultas.
- Consultas respondidas.
- Consultas sem evidência.
- Erros.
- Utilização da inteligência artificial.
- Logins.
- Logouts.
- Última atividade.
- Consumo individual de tokens.

Os indicadores incluem usuários sem atividade no período.

## Taxa de adoção

A taxa de adoção considera os usuários atualmente ativos que realizaram pelo menos uma consulta no período selecionado.

```text
Taxa de adoção =
Usuários ativos com consultas
dividido por
Total de usuários ativos
multiplicado por 100
```

A situação cadastral utilizada é a situação atual.

O indicador não representa necessariamente a quantidade histórica de usuários ativos no início do período.

---

# Filtros de período

Arquivo:

```text
periodos_metricas.py
```

Períodos disponíveis:

| Identificador | Descrição |
| --- | --- |
| hoje | Dia atual. |
| ontem | Dia anterior. |
| ultimos_7_dias | Últimos sete dias. |
| ultimos_30_dias | Últimos 30 dias. |
| ultimos_90_dias | Últimos 90 dias. |
| mes_atual | Mês atual. |
| mes_anterior | Mês anterior. |
| personalizado | Intervalo de datas informado. |
| todo_historico | Todos os registros disponíveis. |

Os filtros de calendário utilizam como referência o fuso UTC-3 adotado no projeto.

Os limites são convertidos para UTC para as consultas ao banco.

A data final informada pelo usuário é inclusiva no calendário, enquanto o limite final da consulta é exclusivo.

Os filtros são compartilhados pelas seções do painel de métricas.

---

# Métricas de utilização da IA

Arquivos:

```text
metricas_utilizacao_ia.py
metricas_modelos_ia.py
cobertura_tokens_ia.py
```

Indicadores:

- Total de chamadas.
- Chamadas bem-sucedidas.
- Chamadas com erro.
- Taxa de sucesso da API.
- Taxa de erros.
- Chamadas com metadados.
- Chamadas sem metadados.
- Consumo de tokens.
- Média de tokens por chamada.
- Utilização por provedor.
- Utilização por modelo.
- Participação dos modelos no consumo conhecido.

## Categorias de tokens

| Categoria | Descrição |
| --- | --- |
| Entrada | Tokens das solicitações. |
| Saída | Tokens das respostas. |
| Total | Total informado pelo provedor. |
| Pensamento | Tokens de processamento adicional informados. |
| Cache | Tokens relacionados ao conteúdo em cache. |

As categorias não são necessariamente independentes.

Tokens de cache podem estar incluídos nos tokens de entrada.

O total de tokens não deve ser recalculado pela soma indiscriminada de todas as categorias.

## Valores ausentes

O sistema diferencia:

```text
0    = valor conhecido igual a zero
None = informação não disponibilizada
```

Os indicadores de consumo representam os valores conhecidos.

## Cobertura dos metadados

São calculados três tipos principais de cobertura:

### Cobertura de algum metadado

Proporção de chamadas que possuem pelo menos uma categoria de tokens informada.

### Cobertura do total de tokens

Proporção de chamadas que possuem o total de tokens informado.

### Cobertura integral

Proporção de chamadas que possuem todas as categorias monitoradas.

Uma chamada pode possuir cobertura de algum metadado sem apresentar cobertura integral.

## Média de tokens

A média considera somente chamadas cujo total de tokens é conhecido.

Não utiliza chamadas sem metadados como se elas tivessem consumo zero.

---

# Primeira chamada monitorada

Durante o desenvolvimento foi registrada uma chamada real à Gemini.

Exemplo observado:

| Indicador | Valor |
| --- | --- |
| Modelo | gemini-3.5-flash-lite |
| Tokens de entrada | 779 |
| Tokens de saída | 109 |
| Total de tokens | 888 |
| Tokens de pensamento | Não informados |
| Tokens de cache | Não informados |
| Duração | Aproximadamente 2,598 segundos |

O registro foi utilizado como referência para cenários reproduzíveis de testes.

A ausência dos metadados de pensamento e cache não foi interpretada automaticamente como consumo zero.

Uma única chamada não representa uma amostra suficiente para avaliar o desempenho típico da aplicação.

---

# Indicadores financeiros

Arquivos:

```text
tarifas_ia.py
custos_ia.py
metricas_custos_ia.py
conversao_monetaria_ia.py
```

O sistema possui um motor de estimativa financeira baseado nas tarifas cadastradas e nos metadados disponíveis.

## Catálogo de tarifas

O catálogo permite registrar:

- Provedor.
- Modelo.
- Preço de entrada.
- Preço de saída.
- Preço de pensamento.
- Preço de cache.
- Moeda.
- Modalidade.
- Plano.
- Início de vigência.
- Fim de vigência.
- Data de verificação.
- Fonte.

As tarifas são expressas por um milhão de tokens.

A fonte de referência cadastrada para Gemini é:

https://ai.google.dev/gemini-api/docs/pricing

O catálogo não é atualizado automaticamente.

Os preços devem ser revisados antes de utilização comercial.

## Tarifas históricas

Por padrão, o cálculo utiliza a tarifa vigente na data UTC do registro de monitoramento.

O sistema não aplica automaticamente tarifas atuais a registros anteriores ao início de vigência cadastrado.

## Simulação tarifária

É possível selecionar uma data alternativa de referência.

O relatório identifica explicitamente quando uma simulação tarifária foi utilizada.

A simulação não representa o faturamento histórico efetivamente realizado.

## Cálculo por chamada

O motor considera:

- Custo de entrada.
- Custo de saída.
- Custo de pensamento.
- Custo de cache.

A composição respeita as regras cadastradas de inclusão de categorias, evitando dupla contabilização.

Os cálculos utilizam `Decimal` para preservar a precisão monetária.

## Consolidação financeira

Os custos podem ser analisados por:

- Empresa.
- Usuário.
- Provedor.
- Modelo.
- Período.

Indicadores calculados:

- Chamadas com tarifa.
- Chamadas sem tarifa.
- Chamadas com dados inválidos.
- Chamadas com custo determinado.
- Chamadas com custo indeterminado.
- Custo conhecido.
- Custo total estimado.
- Custo médio por chamada calculada.
- Cobertura financeira.
- Cobertura tarifária.
- Motivos de indeterminação.

## Custo conhecido e custo total

O custo conhecido representa o subtotal das chamadas integralmente calculadas.

Quando existem chamadas com custo indeterminado, o custo total do período permanece indeterminado.

Exemplo:

```text
Chamadas registradas: 100
Chamadas com custo determinado: 80
Chamadas com custo indeterminado: 20

Cobertura financeira: 80%

Custo conhecido: disponível
Custo total: indeterminado
```

Um custo conhecido igual a zero não significa necessariamente utilização gratuita.

## Conversão monetária

O sistema permite converter estimativas de USD para BRL.

A cotação possui:

- Valor.
- Data de referência.
- Fonte.
- Moeda de origem.
- Moeda de destino.

A cotação é informada manualmente.

O sistema não consulta automaticamente valores cambiais.

## Precisão monetária

Os custos individuais são preservados antes do arredondamento.

Exemplo fictício:

```text
Custo individual em BRL:
R$ 0,00503250

Quantidade de chamadas:
1.000

Consolidação antes do arredondamento:
R$ 5,03

Arredondamento individual antecipado:
R$ 10,00
```

O arredondamento antecipado pode produzir distorções financeiras relevantes.

## Limites das estimativas

Os indicadores não representam necessariamente o faturamento efetivo do provedor.

Também não incluem automaticamente:

- Impostos.
- IOF.
- Spread cambial.
- Descontos comerciais.
- Franquias gratuitas.
- Créditos promocionais.
- Armazenamento.
- Infraestrutura.
- Outros custos operacionais.

O plano pago e a modalidade standard são utilizados como referências nos indicadores atuais.

A conciliação com o faturamento efetivo permanece como melhoria futura.

---

# Métricas de desempenho

Arquivo:

```text
metricas_desempenho_ia.py
```

O módulo consolida os tempos das operações monitoradas do provedor de IA.

## Indicadores

- Duração média.
- Duração mínima.
- Duração máxima.
- Percentil P50.
- Percentil P90.
- Percentil P95.
- Percentil P99.
- Duração média das chamadas bem-sucedidas.
- Duração média das chamadas com erro.
- Cobertura de durações válidas.
- Chamadas dentro da meta.
- Chamadas acima da meta.

## Percentis

| Percentil | Significado |
| --- | --- |
| P50 | Duração não ultrapassada por pelo menos 50% das chamadas válidas. |
| P90 | Duração não ultrapassada por pelo menos 90% das chamadas válidas. |
| P95 | Duração não ultrapassada por pelo menos 95% das chamadas válidas. |
| P99 | Duração não ultrapassada por pelo menos 99% das chamadas válidas. |

O cálculo utiliza o método nearest rank, sem interpolação.

O P50 pode diferir da mediana convencional para conjuntos com quantidade par de registros.

Os percentis consolidados são calculados sobre as durações das chamadas.

Não são obtidos pela média dos percentis de diferentes modelos.

## Meta de desempenho

Meta padrão:

```text
5 segundos
```

Intervalo configurável no painel:

```text
0,1 a 300 segundos
```

Uma chamada exatamente na meta é considerada dentro da meta.

A meta representa uma referência interna e não uma garantia contratual de SLA.

## Limitações

O tempo monitorado corresponde à operação da IA.

Não representa necessariamente o tempo completo da interação, incluindo:

- Busca documental.
- Processamento local.
- Preparação da consulta.
- Validação das citações.
- Apresentação da resposta.

Chamadas com erro podem apresentar duração reduzida por terem sido interrompidas.

O cálculo dos percentis mantém durações em memória, exigindo otimização futura para grandes volumes.

---

# Painel administrativo corporativo

Arquivo principal:

```text
painel_admin_corporativo.py
```

Execução local:

```powershell
python -m streamlit run painel_admin_corporativo.py --server.address 127.0.0.1 --server.port 8501
```

Endereço:

```text
http://127.0.0.1:8501
```

O painel possui sete abas:

| Aba | Finalidade |
| --- | --- |
| Empresas | Cadastro e acompanhamento empresarial. |
| Áreas | Organização das áreas. |
| Usuários | Cadastro e associação de usuários. |
| Documentos | Cadastro documental. |
| Versões | Importação, revisão e publicação de versões. |
| Auditoria | Acompanhamento dos eventos corporativos. |
| Métricas e Indicadores | Utilização, custos, desempenho e relatórios. |

O painel deve ser utilizado exclusivamente em ambiente local de desenvolvimento até a implementação dos controles administrativos necessários.

---

# Painel de métricas corporativas

A estrutura foi organizada em módulos independentes.

```text
painel_metricas_corporativas.py
painel_metricas_usuarios.py
painel_metricas_tokens.py
painel_metricas_custos.py
painel_metricas_desempenho.py
painel_exportacao_metricas.py
```

## Seções

### Visão geral

Apresenta:

- Consultas.
- Respostas completas.
- Usuários com atividade.
- Chamadas à IA.
- Distribuição dos resultados.
- Eventos de auditoria.

### Usuários

Apresenta:

- Usuários ativos e inativos.
- Taxa de adoção.
- Ranking de utilização.
- Filtro por perfil.
- Filtro por situação cadastral.
- Pesquisa por nome e e-mail.
- Relatório individual.
- Consumo individual de IA.

### Tokens e modelos

Apresenta:

- Consumo consolidado.
- Tokens conhecidos por categoria.
- Média de tokens.
- Cobertura dos metadados.
- Ranking de modelos.
- Filtro por provedor.
- Filtro por modelo.
- Participação no consumo.
- Taxas de sucesso e erros.

### Custos financeiros

Apresenta:

- Estimativas em dólares.
- Conversão opcional para reais.
- Cotação configurável.
- Cobertura financeira.
- Cobertura tarifária.
- Composição dos custos.
- Motivos de indeterminação.
- Detalhamento por modelo.
- Catálogo de tarifas.
- Simulação tarifária.

### Desempenho

Apresenta:

- Tempo médio.
- Menor e maior duração.
- Percentis P50, P90, P95 e P99.
- Meta configurável.
- Cobertura das durações.
- Comparação entre sucessos e erros.
- Comparação de desempenho entre modelos.

### Exportação

Permite gerar e baixar relatórios CSV dos indicadores corporativos.

## Navegação

O painel de métricas utiliza:

- Empresa selecionada no painel principal.
- Período compartilhado.
- Navegação interna por seção.
- Consultas sob demanda para determinados detalhamentos.

A navegação interna evita executar simultaneamente todas as seções de métricas.

As abas principais do Streamlit ainda podem executar conteúdos de abas não selecionadas durante atualizações da aplicação.

---

# Exportação de relatórios corporativos

Arquivos:

```text
exportacao_metricas_ia.py
painel_exportacao_metricas.py
```

O sistema possui cinco tipos de relatórios:

| Relatório | Conteúdo |
| --- | --- |
| Geral | Consultas, auditoria e utilização da IA. |
| Usuários | Indicadores individuais e situação cadastral. |
| Tokens | Consumo e cobertura por modelo. |
| Financeiro | Custos estimados e conversão monetária. |
| Desempenho | Duração, percentis e cumprimento da meta. |

## Formato

| Configuração | Valor |
| --- | --- |
| Extensão | CSV |
| Codificação | UTF-8 com BOM |
| Separador de colunas | Ponto e vírgula |
| Separador decimal | Vírgula |
| Quebra de linha | CRLF |
| Campos | Entre aspas |
| Limite de registros | 100.000 |
| Limite de colunas | 200 |

Os arquivos são preparados para importação em aplicativos de planilha configurados para o padrão brasileiro.

A compatibilidade final deve ser validada no aplicativo utilizado.

## Identificação dos relatórios

Os nomes incluem:

- Tipo de relatório.
- Identificador da empresa.
- Período.
- Data e horário de geração em UTC.

Exemplo:

```text
financeiro_empresa_teste_todo_historico_20261127_153000_utc.csv
```

## Preservação das informações

Valores desconhecidos são exportados como campos vazios.

Valores iguais a zero são preservados.

Os cálculos monetários mantêm a precisão decimal antes da exportação.

Aplicativos de planilha podem aplicar limites próprios de precisão durante a importação.

## Segurança CSV

O motor possui proteção inicial contra injeção de fórmulas.

Exemplos:

```text
Texto original: =1+1
Texto exportado: '=1+1

Texto original: +100
Texto exportado: '+100

Número original: -100
Número exportado: -100
```

A proteção é aplicada aos textos e cabeçalhos.

Também são realizadas validações de:

- Colunas duplicadas.
- Nomes de arquivos.
- Caracteres inválidos.
- Tipos de valores.
- Quantidade de registros.
- Quantidade de colunas.

A proteção reduz riscos, mas não representa garantia absoluta de segurança em todos os aplicativos de planilha.

## Consistência transacional

No PostgreSQL, a geração de relatórios utiliza:

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY;
```

Essa configuração busca preservar uma visão consistente dos dados durante a geração de cada relatório.

A geração utiliza consultas de leitura e encerra a sessão sem persistir alterações.

## Privacidade dos relatórios

Relatórios individuais podem conter nomes, e-mails e informações de atividade.

Devem ser compartilhados somente com pessoas autorizadas.

A autorização administrativa, a auditoria de exportações e os limites de tamanho em bytes permanecem como requisitos para produção.

---

# Identidade visual corporativa

Etapa 8. Cada empresa pode ter nome comercial, nome do assistente, três cores, mensagem de boas-vindas, descrição, logotipo e preferências de exibição próprias. Empresas sem personalização usam os valores padrão e o comportamento original do chat.

## Módulos

| Módulo | Responsabilidade |
| --- | --- |
| `configuracoes_corporativas.py` | Dataclass imutável `ConfiguracaoCorporativa`, validação de textos e cores `#RRGGBB`, luminância e contraste WCAG. |
| `persistencia_configuracoes_corporativas.py` | Leitura e gravação da configuração e do logotipo, com autorização e auditoria. |
| `logotipos_corporativos.py` | Validação e reprocessamento seguro de logotipos. |
| `identidade_corporativa.py` | Textos prontos para exibição, com escape de Markdown. |
| `tema_corporativo.py` | CSS do tema, montado somente a partir de cores validadas. |
| `painel_personalizacao.py` | Tela de personalização exibida no chat corporativo. |

## Controles de segurança

- A empresa é sempre derivada do usuário autenticado, nunca de um `empresa_id` vindo da interface.
- Somente administradores ativos de empresas ativas gravam a configuração ou o logotipo. A verificação ocorre na camada de persistência; ocultar a tela é apenas conveniência.
- Cada alteração gera o evento `configuracao_alterada`, com os nomes dos campos alterados e sem os valores.
- Textos da empresa passam por escape de Markdown antes da exibição: links, imagens externas, HTML, LaTeX e diretivas do Streamlit aparecem como texto literal.
- O CSS do tema contém apenas cores `#RRGGBB` revalidadas e seletores fixos. Nenhum texto da empresa entra no CSS.
- Cada combinação de cores mantém contraste mínimo WCAG AA (4,5:1 para texto, 3:1 para títulos). Uma cor sem contraste suficiente é substituída pela cor do texto.
- Configurações visuais não alteram permissões, citações nem auditoria. O aviso sobre documentos vigentes e permitidos é fixo, e as fontes continuam sempre acessíveis: as preferências só definem se aparecem abertas ou fechadas.

## Logotipo

- Aceita apenas PNG, JPEG ou WebP, identificados pela assinatura real do arquivo.
- Limite de 2 MB, conferido antes da leitura do upload, e de 16 milhões de pixels, conferido antes da decodificação.
- Imagens animadas, SVG e URLs externas não são aceitos.
- A imagem é sempre regravada como PNG de até 512 px, sem metadados.

## Onde a personalização é feita

A tela de personalização fica na barra lateral do chat corporativo, que possui login Google, e só aparece para administradores.

O painel administrativo não recebeu a aba de personalização porque ainda não possui autenticação. Selecionar um administrador manualmente seria uma autenticação fictícia.

## Limitações

- A migração 002 não foi ensaiada em banco descartável antes de ser aplicada no Supabase.
- O CSS depende de seletores internos do Streamlit (`data-testid`). Revalide visualmente a cada atualização do Streamlit.
- O tema não altera a paleta base do Streamlit (clara ou escura). Campos de entrada mantêm as cores do tema base.
- O Streamlit continua exibindo seu limite global de upload. O limite efetivo de 2 MB é aplicado pela aplicação.
- A validação visual foi feita com login simulado e banco descartável, não com login Google real.

---

# Demonstração comercial

Etapa 9. O script `semear_demonstracao.py` cria a empresa de demonstração **Panda Solutions** com conteúdo fictício:

- Três áreas: Almoxarifado, Recursos Humanos e Financeiro.
- Quatro POPs fictícios em `demonstracao/pops/`, publicados como versões vigentes. O POP de TI é geral; os demais pertencem a uma área.
- Um administrador com o e-mail Google informado e dois usuários fictícios (`@panda-demo.invalid`, que não fazem login) para demonstrar perfis e áreas.
- Identidade visual Panda Solutions e, opcionalmente, o logotipo.

```powershell
python semear_demonstracao.py --admin-email seu-email@gmail.com --logo caminho\logo.png
```

Por padrão, grava em `.dados_corporativos/demonstracao.db`, separado do banco de trabalho. Outro banco exige `--banco URL --executar`; sem `--executar`, apenas simula. Executar de novo não duplica dados.

Para abrir o chat com o banco da demonstração, a variável de ambiente tem prioridade sobre o `.env`:

```powershell
$env:DATABASE_URL="sqlite:///C:/caminho/do/repositorio/.dados_corporativos/demonstracao.db"; python -m streamlit run chat_corporativo.py --server.address=127.0.0.1 --server.port=8501
```

Perguntas sugeridas: "Com quantos dias de antecedência devo pedir férias?", "Qual o prazo de atendimento de um chamado crítico?", "Qual o limite diário de alimentação no reembolso?".

---

# Google Drive

A versão original possui integração com uma pasta previamente aprovada no Google Drive.

Arquivos:

```text
verificar_drive.py
sincronizar_drive.py
```

Funcionalidades:

- Verificação da pasta.
- Listagem de documentos.
- Importação de arquivos.
- Atualização de cópias locais.
- Retirada de cópias gerenciadas.
- Backups antes de alterações.
- Manifesto de sincronização.
- Repetição periódica enquanto o programa estiver em execução.
- OCR para formatos compatíveis.

## Formatos suportados

```text
TXT
PDF
DOCX
Google Docs
PNG
JPG
JPEG
BMP
TIFF
WEBP
```

Backups:

```text
.estado_drive/historico/
```

Manifesto:

```text
.estado_drive/manifesto.json
```

A sincronização da versão original não deve ser interpretada como integração automática com toda a governança documental corporativa.

A integração com n8n permanece planejada para uma etapa posterior.

---

# Instalação

Clone o repositório:

```powershell
git clone https://github.com/limaavls/assistente-procedimentos-python.git
```

Entre na pasta:

```powershell
cd assistente-procedimentos-python
```

Crie um ambiente virtual:

```powershell
python -m venv .venv
```

Ative o ambiente virtual no Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Instale as dependências principais:

```powershell
python -m pip install -r requirements.txt
```

Dependências adicionais podem ser instaladas conforme os recursos utilizados.

Busca semântica:

```powershell
python -m pip install -r requirements-semantica.txt
```

OCR:

```powershell
python -m pip install -r requirements-ocr.txt
```

Google Drive:

```powershell
python -m pip install -r requirements-drive.txt
```

A versão corporativa utiliza também as dependências de banco de dados e autenticação previstas na configuração do projeto.

A reprodução completa do ambiente corporativo em uma instalação nova deverá ser verificada durante a preparação para produção.

---

# Configuração do ambiente

Crie um arquivo `.env` local.

Exemplo ilustrativo:

```dotenv
GEMINI_API_KEY=SUA_CHAVE
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=SUA_URL_DE_CONEXAO
OPERADORES_PLATAFORMA=operador@exemplo.com
```

Substitua os exemplos pelas configurações adequadas do seu ambiente.

Não envie credenciais reais ao GitHub.

A URL de conexão PostgreSQL deve ser obtida no ambiente de banco utilizado e configurada de acordo com o driver instalado.

## Autenticação Google

As credenciais de autenticação devem ser configuradas no arquivo:

```text
.streamlit/secrets.toml
```

Utilize os valores gerados para o seu aplicativo OAuth/OIDC.

Não publique esse arquivo com credenciais reais.

---

# Interfaces disponíveis

## Chat original

```powershell
python -m streamlit run chat.py --server.address=127.0.0.1 --browser.gatherUsageStats=false
```

## Consulta individual

```powershell
python -m streamlit run interface.py --server.address=127.0.0.1 --browser.gatherUsageStats=false
```

## Dashboard de qualidade

```powershell
python -m streamlit run dashboard_metricas.py --server.address=127.0.0.1 --browser.gatherUsageStats=false
```

## Chat corporativo

```powershell
python -m streamlit run chat_corporativo.py --server.address=127.0.0.1 --server.port=8502 --browser.gatherUsageStats=false
```

## Painel administrativo

```powershell
python -m streamlit run painel_admin_corporativo.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

Os endereços e portas podem ser ajustados no ambiente local.

O painel administrativo não deve ser exposto publicamente enquanto os controles de segurança estiverem pendentes.

---

# Docker

O projeto original possui suporte à execução em container.

Arquivos:

```text
Dockerfile
.dockerignore
requirements-demo.txt
```

Imagem base:

```text
python:3.12-slim
```

## PyTorch CPU-only

A imagem utiliza a distribuição CPU-only do PyTorch:

https://download.pytorch.org/whl/cpu

Isso evita dependências CUDA desnecessárias em ambientes sem GPU.

Comparação histórica observada:

| Imagem | Disk usage | Content size |
| --- | --- | --- |
| Anterior | 11,4 GB | 3,82 GB |
| CPU-only | 3,86 GB | Aproximadamente 999 MB |

Os tamanhos podem variar conforme as versões das dependências e o cache.

## Build

```powershell
docker build -t assistente-procedimentos .
```

Reconstrução sem cache:

```powershell
docker build --no-cache -t assistente-procedimentos .
```

## Execução local

```powershell
docker run --name assistente-procedimentos-container --rm --env-file .env -p 127.0.0.1:8501:8501 assistente-procedimentos
```

Acesse:

```text
http://127.0.0.1:8501
```

Utilize um arquivo de ambiente adequado à demonstração, sem credenciais corporativas desnecessárias.

## Healthcheck

Endpoint utilizado:

```text
/_stcore/health
```

Verificação:

```powershell
docker inspect --format='{{.State.Health.Status}}' assistente-procedimentos-container
```

Resultado esperado:

```text
healthy
```

## Testes no container

```powershell
docker exec assistente-procedimentos-container python -m unittest discover -v
```

Uma execução histórica da versão original apresentou:

```text
Ran 300 tests in 15.673s

OK
```

Esse resultado pertence a uma etapa anterior.

Em 27/12/2026, a imagem foi reconstruída com o código atual e os 1998 testes passaram dentro do container. A imagem continua executando a versão original (`chat.py`).

---

# Demonstração pública

Configuração documentada da versão original:

```text
Repository:
limaavls/assistente-procedimentos-python

Branch:
main

Main file:
chat.py

Python:
3.12
```

A demonstração utiliza Streamlit Community Cloud.

O modelo semântico (cerca de 470 MB) é baixado na primeira busca por significado ou híbrida. `chat.py` autoriza esse download com `BAIXAR_MODELO_SEMANTICO=1`; use `0` para impedir. As telas corporativas não baixam o modelo sozinhas.

Endereço:

https://assistente-procedimentos-victor.streamlit.app/

## Secrets do deploy

Exemplo:

```toml
GEMINI_API_KEY = "CHAVE_CONFIGURADA_NO_STREAMLIT"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

Os valores reais são configurados no ambiente de deploy.

`chat.py` aceita até 50 consultas à IA por dia, somando todos os visitantes (`LIMITE_DIARIO` em `limite_uso.py`). A contagem fica em memória e zera quando o app reinicia; por isso, mantenha também um limite de gasto na chave, no Google.

O envio de documentos só aparece quando o servidor roda com `--server.address=127.0.0.1`. Na demonstração e no Docker ele fica escondido, porque a pasta `documentos/` é a mesma para todos os visitantes.

A versão pública não deve receber documentos corporativos reais ou credenciais administrativas.

---

# Dependências e organização

Arquivos de dependências documentados:

```text
requirements.txt
requirements-semantica.txt
requirements-ocr.txt
requirements-drive.txt
requirements-demo.txt
packages.txt
```

A busca semântica utiliza:

```text
sentence-transformers
```

O OCR utiliza:

```text
RapidOCR
ONNX Runtime
PyMuPDF
```

Pacotes Linux documentados:

```text
libgl1
libglib2.0-0
```

---

# Organização do projeto

Estrutura resumida dos principais componentes:

```text
assistente-procedimentos-python/
|
|-- .github/
|   +-- workflows/
|       +-- testes.yml
|
|-- migrations/
|   |-- 001_monitoramento_ia.sql
|   +-- 002_configuracoes_empresas.sql
|
|-- documentos/
|
|-- app.py
|-- busca.py
|-- busca_semantica.py
|-- busca_hibrida.py
|-- citacoes.py
|-- consulta_ia.py
|-- conversa.py
|-- importacao.py
|-- ocr.py
|-- painel_documentos.py
|
|-- interface.py
|-- chat.py
|
|-- verificar_drive.py
|-- sincronizar_drive.py
|
|-- avaliacao.py
|-- casos_avaliacao.py
|-- executar_avaliacao.py
|-- avaliar_respostas_controladas.py
|-- avaliar_gemini.py
|
|-- metricas_dashboard.py
|-- dashboard_metricas.py
|
|-- banco.py
|-- modelos.py
|-- controle_acesso.py
|-- governanca_documental.py
|-- importacao_corporativa.py
|-- validacao_documental_segura.py
|-- assistente_corporativo.py
|-- chat_corporativo.py
|
|-- painel_admin_corporativo.py
|-- painel_auditoria_corporativa.py
|
|-- periodos_metricas.py
|-- metricas_corporativas.py
|-- metricas_usuarios.py
|
|-- monitoramento_ia.py
|-- persistencia_utilizacao_ia.py
|-- metricas_utilizacao_ia.py
|-- metricas_modelos_ia.py
|-- cobertura_tokens_ia.py
|
|-- tarifas_ia.py
|-- custos_ia.py
|-- metricas_custos_ia.py
|-- conversao_monetaria_ia.py
|
|-- metricas_desempenho_ia.py
|
|-- painel_metricas_corporativas.py
|-- painel_metricas_usuarios.py
|-- painel_metricas_tokens.py
|-- painel_metricas_custos.py
|-- painel_metricas_desempenho.py
|
|-- exportacao_metricas_ia.py
|-- painel_exportacao_metricas.py
|
|-- validar_custos_ia.py
|-- validar_desempenho_ia.py
|
|-- configuracoes_corporativas.py
|-- persistencia_configuracoes_corporativas.py
|-- logotipos_corporativos.py
|-- identidade_corporativa.py
|-- tema_corporativo.py
|-- painel_personalizacao.py
|
|-- test_*.py
|
|-- requirements.txt
|-- requirements-semantica.txt
|-- requirements-drive.txt
|-- requirements-ocr.txt
|-- requirements-demo.txt
|-- packages.txt
|
|-- Dockerfile
|-- .dockerignore
|-- .gitignore
+-- README.md
```

A estrutura acima destaca os principais módulos e não representa necessariamente a listagem integral de todos os arquivos do repositório.

---

# Testes automatizados

O projeto utiliza o framework `unittest`.

Os testes abrangem:

- Processamento de documentos.
- OCR.
- Busca lexical.
- Busca semântica.
- Busca híbrida.
- Conversas.
- Citações.
- Integração com inteligência artificial.
- Avaliação automática.
- Dashboard de qualidade.
- Google Drive.
- Configuração Docker.
- Persistência corporativa.
- Controle de acesso.
- Governança documental.
- Segurança inicial.
- Auditoria.
- Métricas empresariais.
- Métricas individuais.
- Filtros de período.
- Monitoramento da IA.
- Persistência de utilização.
- Contabilização de tokens.
- Cobertura dos metadados.
- Tarifas.
- Estimativas financeiras.
- Conversão monetária.
- Métricas de desempenho.
- Painéis administrativos.
- Exportação de relatórios.
- Proteção inicial contra fórmulas CSV.

## Executar toda a suíte

```powershell
python -m unittest discover -v
```

Execução resumida:

```powershell
python -m unittest discover -q
```

## Testes de métricas corporativas

```powershell
python -m unittest -v test_metricas_corporativas test_metricas_usuarios test_periodos_metricas
```

## Testes de monitoramento

```powershell
python -m unittest -v test_monitoramento_ia test_persistencia_utilizacao_ia
```

## Testes financeiros

```powershell
python -m unittest -v test_custos_ia test_metricas_custos_ia test_conversao_monetaria_ia
```

## Testes de desempenho

```powershell
python -m unittest -v test_metricas_desempenho_ia test_painel_metricas_desempenho
```

## Testes dos painéis

```powershell
python -m unittest -v test_painel_metricas_corporativas test_painel_metricas_usuarios test_painel_metricas_tokens test_painel_metricas_custos test_painel_metricas_desempenho
```

## Testes de exportação

```powershell
python -m unittest -v test_exportacao_metricas_ia test_painel_exportacao_metricas
```

## Testes de integração administrativa

```powershell
python -m unittest -v test_painel_metricas_corporativas test_painel_admin_corporativo
```

A suíte de integração administrativa foi atualizada para contemplar sete abas e seis seções internas de métricas.

## Situação da regressão geral

A regressão geral da etapa 7 foi concluída em 27/11/2026, conforme o resultado do terminal do ambiente local:

```text
Ran 1908 tests in 38.515s

OK
```

Foram executados 1.908 testes, sem falhas ou erros reportados pelo unittest. A aprovação não substitui a validação visual, a revisão de segurança ou a homologação para produção.

Resultados históricos:

| Validação | Resultado |
| --- | --- |
| Versão original em Docker | 300 testes aprovados em execução anterior. |
| Regressão anterior à etapa 7 | 492 testes aprovados. |
| Integridade adicional PostgreSQL | 3 verificações aprovadas. |
| Regressão da etapa 7 (27/11/2026) | 1.908 testes; resultado OK em 38,515 segundos. |
| Regressão da etapa 8 (02/12/2026) | 1.979 testes; resultado OK (Python 3.15, sem OCR real instalado). |

Não são utilizadas contagens estimadas como resultados definitivos.

---

# Validação no PostgreSQL

A estrutura corporativa possui scripts de validação dos indicadores.

## Validação financeira

```powershell
python validar_custos_ia.py
```

## Validação de desempenho

```powershell
python validar_desempenho_ia.py
```

Esses scripts utilizam registros persistidos no banco e foram preparados para execução em ambiente PostgreSQL.

Não realizam novas chamadas à Gemini.

Utilizam transações de leitura para verificar a consistência dos indicadores.

Devem permanecer restritos ao ambiente administrativo de desenvolvimento.

Os scripts não substituem testes de segurança, desempenho em escala ou conciliação com faturamento real.

---

# Privacidade e proteção de credenciais

O projeto utiliza configurações locais e variáveis de ambiente.

Arquivos e diretórios que devem permanecer protegidos:

```text
.env
.secrets/
.streamlit/secrets.toml
.dados_corporativos/
.estado_drive/
.avaliacoes/
.cache_modelos/
documentos/importado_*.txt
documentos/drive_*.txt
```

Também devem ser protegidos:

- Credenciais Google.
- Chaves da Gemini.
- URLs de conexão ao banco.
- Arquivos CSV corporativos.
- Documentos privados.
- Backups empresariais.
- Registros contendo informações pessoais.

Antes de cada commit, verifique o conteúdo do Git e as regras do `.gitignore`.

A presença de um arquivo em uma lista de proteção documentada não comprova que ele esteja efetivamente ignorado pelo Git.

A extração, o OCR e as buscas podem ser realizados localmente.

Na geração com Gemini, o conteúdo encaminhado ao provedor depende da consulta e das evidências selecionadas.

O armazenamento corporativo utiliza o banco configurado, que pode estar em infraestrutura externa.

---

# Limitações e requisitos para produção

O projeto encontra-se em desenvolvimento corporativo.

As funcionalidades implementadas ainda exigem revisão antes da utilização comercial com dados reais.

Principais pendências:

## Segurança

- Autenticação administrativa.
- Autorização administrativa por empresa.
- Privilégios mínimos no PostgreSQL.
- Políticas de RLS adequadas.
- Testes adicionais de isolamento empresarial.
- Revisão das mensagens de erro administrativas.
- Proteção de informações pessoais.
- Revisão da retenção de auditoria.
- Auditoria das exportações.
- Reforço contra prompt injection.

## Infraestrutura

- Estratégia completa de migrações.
- Validação de instalações novas.
- Backups corporativos.
- Recuperação de falhas.
- Monitoramento operacional.
- Gerenciamento de credenciais.
- Validação atualizada do Docker corporativo.

## Desempenho

- Otimização de consultas por modelo.
- Otimização de percentis em grandes volumes.
- Limites de memória.
- Limites de tamanho dos relatórios.
- Testes de carga.
- Consistência transacional dos indicadores.

## Financeiro

- Atualização das tarifas.
- Cotação cambial automatizada.
- Conciliação com faturamento real.
- Identificação de descontos e créditos.
- Controle de orçamento.
- Alertas de consumo.

## Qualidade e interface

- Validação visual completa.
- Validação dos downloads no navegador.
- Compatibilidade dos relatórios com Excel.
- Identidade visual corporativa.
- Configurações personalizadas por empresa.
- Demonstração comercial controlada.

## Automação

- Integração com n8n.
- Fluxos automatizados de documentos.
- Notificações.
- Agendamentos.
- Integrações empresariais adicionais.

A existência de testes aprovados não equivale à homologação para produção.

---

# Evolução da versão original

| Melhoria | Situação |
| --- | --- |
| Conversa com contexto | Implementada |
| Importação TXT/PDF/DOCX | Implementada |
| Busca semântica | Implementada |
| Sincronização Google Drive | Implementada |
| Citações verificáveis | Implementada |
| OCR | Implementada |
| Busca híbrida | Implementada |
| Avaliação automática | Implementada |
| Dashboard de qualidade | Implementada |
| Docker | Implementado na versão original |
| Demonstração online | Implementada na versão original |

---

# Roadmap corporativo

| Etapa | Funcionalidade | Situação |
| --- | --- | --- |
| 1 | Estrutura multiempresa e Supabase | Implementada |
| 2 | Autenticação Google e perfis | Implementada no chat corporativo |
| 3 | Governança documental | Implementada |
| 4 | Painel administrativo | Implementado em ambiente local |
| 5 | Auditoria corporativa | Implementada |
| 6 | Segurança inicial da IA | Implementada com pendências |
| 7 | Métricas, custos e desempenho | Implementada, em finalização |
| 8 | Identidade visual e configurações | Implementada; migração 002 aplicada no Supabase |
| 9 | Demonstração comercial | Planejada |
| 10 | Automação com n8n | Planejada |

As etapas representam a implementação funcional.

Não representam aprovação integral de segurança ou disponibilidade para produção.

---

# Detalhamento da etapa 7

| Subetapa | Funcionalidade | Situação |
| --- | --- | --- |
| 7.1 | Métricas por empresa | Implementada e testada |
| 7.2 | Métricas por usuário | Implementada e testada |
| 7.3 | Filtros por período | Implementada e testada |
| 7.4 | Monitoramento real da IA | Implementada e testada |
| 7.5 | Contabilização de tokens | Implementada e testada |
| 7.6 | Estimativas financeiras | Implementada e testada |
| 7.7 | Métricas de desempenho | Implementada e testada |
| 7.8 | Integração ao painel | Implementada e testada |
| 7.9 | Regressão geral | 1.908 testes; resultado OK |
| 7.10 | Documentação e versionamento | Em finalização |

## Detalhamento do painel

| Subetapa | Funcionalidade |
| --- | --- |
| 7.8.1 | Estrutura inicial |
| 7.8.2 | Filtros compartilhados |
| 7.8.3 | Indicadores gerais |
| 7.8.4 | Indicadores por usuário |
| 7.8.5 | Tokens e modelos |
| 7.8.6 | Indicadores financeiros |
| 7.8.7 | Indicadores de desempenho |
| 7.8.8 | Exportação CSV |
| 7.8.9 | Integração administrativa |
| 7.8.10 | Validação visual |

A validação visual completa no navegador ainda deve ser formalmente registrada.

---

# Detalhamento da etapa 8

| Subetapa | Funcionalidade | Situação |
| --- | --- | --- |
| 8.1 | Estrutura de configurações corporativas | Implementada e testada |
| 8.2 | Persistência | Implementada e testada; migração 002 aplicada no Supabase |
| 8.3 | Nome comercial e identidade | Implementada e testada |
| 8.4 | Logotipo | Implementada e testada |
| 8.5 | Cores | Implementada, testada e validada visualmente |
| 8.6 | Configurações do assistente | Coberta pelos campos da 8.1 |
| 8.7 | Padronização visual | Parcial: tema aplicado ao chat corporativo |
| 8.8 | Interface de personalização | No chat corporativo, só para administradores |
| 8.9 | Integração com o chat | Implementada, testada e validada com login simulado |
| 8.10 | Testes, documentação e versionamento | Documentação atualizada; branch sem push |

---

# Próximas etapas

A sequência planejada é:

## Etapa 9 — Demonstração comercial

- Base documental fictícia.
- Empresa de demonstração.
- Usuários de demonstração.
- Indicadores simulados.
- Apresentação comercial.
- Documentação de instalação.
- Revisão de segurança.
- Validação do ambiente.

## Etapa 10 — Automação com n8n

- Integração com fluxos automatizados.
- Sincronização documental.
- Notificações.
- Processamento programado.
- Integrações adicionais.

A disponibilização pública da versão corporativa dependerá da resolução das pendências de segurança.

---

# Metodologia de desenvolvimento

O projeto é desenvolvido em etapas incrementais.

Fluxo adotado:

```text
Planejamento
    |
    v
Implementação modular
    |
    v
Validação de sintaxe
    |
    v
Testes unitários
    |
    v
Testes de integração
    |
    v
Validação funcional
    |
    v
Regressão geral
    |
    v
Atualização da documentação
    |
    v
Commit e versionamento
```

As prioridades são:

1. Funcionalidade.
2. Segurança.
3. Estabilidade.
4. Testabilidade.
5. Organização.
6. Experiência de utilização.
7. Automação.

O refinamento visual e as integrações adicionais são realizados após a consolidação das funcionalidades principais.

---

# Referências

- Python: https://www.python.org/
- Streamlit: https://streamlit.io/
- SQLAlchemy: https://www.sqlalchemy.org/
- PostgreSQL: https://www.postgresql.org/
- Supabase: https://supabase.com/
- Google Gemini API: https://ai.google.dev/
- Gemini Pricing: https://ai.google.dev/gemini-api/docs/pricing
- Google Drive API: https://developers.google.com/drive/api
- Sentence Transformers: https://www.sbert.net/
- Modelo multilingual-e5-small: https://huggingface.co/intfloat/multilingual-e5-small
- ONNX Runtime: https://onnxruntime.ai/
- PyMuPDF: https://pymupdf.readthedocs.io/
- PyTorch: https://pytorch.org/
- Pandas: https://pandas.pydata.org/
- Docker: https://www.docker.com/
- GitHub Actions: https://github.com/features/actions
- Python unittest: https://docs.python.org/3/library/unittest.html

---

# Autor

Desenvolvido por Victor Lima Silva como projeto de aprendizado e portfólio profissional em:

- Python.
- Inteligência artificial.
- Desenvolvimento de aplicações.
- Processamento de documentos.
- Recuperação de informações.
- Bancos de dados.
- Automação.
- Governança documental.
- Análise de indicadores.
- Tecnologia aplicada à rotina administrativa.

GitHub:

https://github.com/limaavls

Repositório:

https://github.com/limaavls/assistente-procedimentos-python

Demonstração:

https://assistente-procedimentos-victor.streamlit.app/

---

# Status do projeto

Projeto em desenvolvimento ativo.

A versão original possui demonstração pública.

A versão corporativa encontra-se em fase de desenvolvimento e validação local, com funcionalidades de gerenciamento, auditoria, monitoramento da inteligência artificial, estimativas financeiras, indicadores de desempenho e exportação de relatórios.

A homologação para produção dependerá das próximas validações e dos reforços de segurança documentados neste README.
