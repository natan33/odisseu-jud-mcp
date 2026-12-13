# Roadmap — só fontes gratuitas

Critério: nada que exija chave paga, cadastro comercial ou raspagem
agressiva de site de tribunal. Cada item entra com testes offline
(respostas gravadas) e aviso honesto das limitações da fonte.

## v0.2 — entregue ✅

1. **Publicações do DJEN** (`consultar_publicacoes`)
   - Fonte: API pública do Diário de Justiça Eletrônico Nacional
     (PJe Comunica), sem autenticação, por número do processo.
   - Traz o que o DataJud não tem: texto da comunicação, partes,
     advogados e link da certidão.
   - Limitação conhecida: a API bloqueia redes fora do Brasil
     (HTTP 403 geográfico); a tool deve explicar isso em vez de
     fingir que não há publicação.

2. **Explicar movimentações** (`explicar_movimentacao`)
   - Glossário local, em linguagem simples, das movimentações mais
     comuns (conclusão, juntada, intimação, audiência, arquivamento…),
     baseado nas Tabelas Processuais Unificadas (TPU) do CNJ.
   - Classifica relevância: decisão/prazo/audiência × ato de secretaria.
   - Base para o futuro RAG sobre a TPU completa.

3. **Novidades desde uma data** (`verificar_novidades`)
   - “Mudou alguma coisa desde a semana passada?” comparando a última
     movimentação conhecida com a consulta atual.
   - É a peça que transforma consulta em monitoramento.

4. **Estatísticas do andamento** (`estatisticas_processo`)
   - Tempo total, movimentações por ano, maior período parado,
     dias corridos e úteis desde a última movimentação.
   - Feriados nacionais via BrasilAPI (gratuita) com fallback local
     de cálculo, sem depender dela para funcionar.

## v0.3 — consolidação (entregue na v0.2 ✅)

5. **Linha do tempo unificada** (`linha_do_tempo`): DataJud + DJEN na
   mesma cronologia, deduplicando o que aparecer nas duas fontes.
6. **Consulta em lote** (`consultar_lote`): vários números de uma vez,
   com limite pequeno e espaçamento entre chamadas para respeitar o
   limite de requisições do DataJud; ordena por quem está parado há
   mais tempo.
7. **Relatório em Markdown** (`gerar_relatorio`): capa, resumo,
   últimas movimentações e avisos, pronto para colar num e-mail ou
   numa conversa com o advogado.
8. **Links oficiais** (`links_oficiais`): endereço da consulta pública
   do tribunal derivado do número, para conferência humana quando o
   DataJud estiver atrasado.
9. **Cache local com TTL** e backoff: menos chamadas repetidas,
   respeito ao limite da API pública.

## v0.4 — pesquisa jurídica (entregue na v0.2 ✅)

10. **Jurisprudência e legislação via LexML** (`pesquisar_lexml`):
    busca no acervo público do LexML (SRU/XML, sem chave) por termo,
    com link para a fonte oficial. Escopo separado da consulta
    processual, para não misturar andamento com pesquisa.
11. **Prompts MCP prontos**: “resuma para leigo”, “prepare perguntas
    para o advogado”, “o que mudou desde a última consulta”.

## v0.3 — petições em massa (entregue ✅)

12. **Petições em massa** (`analisar_modelo_peticao` +
    `gerar_peticoes_massa`): planilha Excel/CSV (database montado no
    LibreOffice Calc ou Excel, cabeçalho = nome dos campos) + modelo
    Word do usuário com `{{campo}}` e `{{imagem:campo}}`, gerando um
    PDF por linha via LibreOffice headless em lote. Tudo local;
    dependências no extra `[peticoes]`.

## Fora do escopo (de propósito)

- Busca por nome/CPF/CNPJ raspando portais de tribunais: frágil,
  esbarra em captcha e em termos de uso; não combina com um projeto
  que quer ser confiável.
- Qualquer exploração comercial dos dados do DataJud sem autorização
  do CNJ, conforme os termos da API pública.
- Dados de clientes, do empregador ou de processos reais nos exemplos
  e testes: só números públicos da documentação oficial.

## Ainda em aberto

- RAG sobre a TPU completa (classes, assuntos e movimentos) para
  explicar qualquer código, não só as movimentações comuns.
- Pipeline agendado de monitoramento de uma lista de processos, com
  aviso de mudança (a peça `verificar_novidades` já existe).
- Publicação no PyPI.
- Validação do DJEN a partir de uma rede no Brasil (deste ambiente
  de desenvolvimento ele retorna 403 geográfico, como documentado).
