# odisseu-jud-mcp

Servidor [MCP](https://modelcontextprotocol.io) em Python para consultar
processos públicos brasileiros pelo número único CNJ, usando as fontes públicas e gratuitas do CNJ —
[DataJud](https://datajud-wiki.cnj.jus.br/api-publica/) para capa e
movimentações e DJEN (PJe Comunica) para publicações — além de
pesquisa no acervo público do LexML.

A ideia: um agente de IA (ou uma IDE compatível com MCP) consegue
responder, em linguagem natural, onde um processo está, qual foi a
última movimentação e há quanto tempo ele não se move — chamando
ferramentas determinísticas, sem inventar andamento.

## Ferramentas (tools)

| Tool | O que faz |
|---|---|
| `validar_numero_cnj` | Confere formato e dígito verificador (módulo 97) sem chamar API; deriva o tribunal do próprio número. |
| `explicar_numero_cnj` | Decodifica o que o número já revela sem chamar API: ano, ramo da Justiça, tribunal e código da unidade de origem, segmento a segmento — e o que ele não revela. |
| `consultar_processo` | Capa + movimentações em ordem cronológica. |
| `ultimas_movimentacoes` | Só as N movimentações mais recentes. |
| `resumir_andamento_processo` | Resumo determinístico: tribunal, vara, classe, última movimentação e dias parado na base. |
| `consultar_publicacoes` | Publicações/intimações no DJEN: texto, partes, advogados e link. Sem autenticação; rede fora do Brasil recebe 403 geográfico explicado. |
| `linha_do_tempo` | Cronologia unificada DataJud + DJEN; se uma fonte falhar, devolve a outra com aviso. |
| `explicar_movimentacao` | Glossário em linguagem simples das movimentações comuns, com categoria e relevância. Não é aconselhamento jurídico. |
| `verificar_novidades` | Movimentações posteriores a uma data — a peça de monitoramento. |
| `estatisticas_processo` | Tempo total, movimentações por ano, maior período parado e dias corridos/úteis (estimativa nacional) desde a última. |
| `consultar_lote` | Até 10 processos de uma vez, espaçando chamadas, ordenados por dias parado. |
| `gerar_relatorio` | Relatório em Markdown pronto para compartilhar. |
| `links_oficiais` | Só links verificados (DJEN, DataJud e consulta do tribunal quando conhecida). |
| `pesquisar_lexml` | Legislação/jurisprudência no acervo público do LexML, com link oficial quando houver. |
| `analisar_modelo_peticao` | Confere planilha × modelo Word de petição sem gerar arquivo: campos faltantes, vazios e prévia. |
| `gerar_peticoes_massa` | Uma petição por linha da planilha a partir do modelo Word, em PDF via LibreOffice headless. |

Prompts MCP prontos: `resumir_para_leigo`, `perguntas_para_advogado`
e `o_que_mudou`.

## Como rodar

Requer Python 3.10+.

```bash
pip install .
odisseu-jud-mcp
```

Ou, em desenvolvimento:

```bash
pip install -e ".[dev]"
pytest -q
python -m odisseu_jud_mcp.server
```

A chave pública do DataJud é lida de `DATAJUD_API_KEY`; sem ela, o
servidor busca a chave pública atual na
[wiki oficial do CNJ](https://datajud-wiki.cnj.jus.br/api-publica/acesso/).
A chave nunca aparece nas respostas das tools.

Exemplo de configuração de cliente MCP em
[`examples/mcp-client-config.json`](examples/mcp-client-config.json).

## Exemplo de conversa

> **Você:** Qual foi a última movimentação do processo
> 0000832-35.2018.4.01.3202?
>
> **Agente:** *(chama `ultimas_movimentacoes`)* A movimentação mais
> recente registrada no DataJud é “Ato ordinatório”, em 03/07/2024.
> Atenção: a base do DataJud pode estar atrasada em relação ao site do
> tribunal.

## Limitações da fonte (leia antes de confiar no andamento)

- **A base pode estar atrasada.** Num teste real em dezembro de 2026, a
  última movimentação no DataJud estava **149 dias atrás** da última
  movimentação exibida no site oficial do tribunal. Por isso toda
  resposta carrega esse aviso: confira a data antes de concluir.
- **DataJud não traz partes, advogados nem teor de decisões.** Para
  publicações existe o DJEN (`consultar_publicacoes`), mas ele só tem
  o que foi publicado no diário e **bloqueia redes fora do Brasil**
  (HTTP 403 geográfico) — a tool explica isso em vez de fingir que
  não há publicação.
- **LexML é metadado de busca.** Confira o inteiro teor na fonte
  oficial antes de citar norma ou jurisprudência.
- **Dias úteis são estimativa nacional** (feriados nacionais
  calculados localmente), sem feriados locais nem recesso forense.
- **Processos sigilosos não aparecem.** Zero resultados não prova que o
  processo não existe: pode ser sigilo, alias errado ou base ainda não
  carregada.
- `dataHoraUltimaAtualizacao` é a atualização da base, **não** a data da
  última movimentação.

## Petições em massa (planilha + modelo Word → PDFs)

Mala direta documental, 100% local, no espírito da mala direta do
LibreOffice: centenas de petições em minutos, sem enviar dado nenhum
para servidor.

```bash
pip install "odisseu-jud-mcp[peticoes]"   # python-docx + openpyxl
# PDF em lote requer o LibreOffice instalado (soffice no PATH)
```

1. **Monte o database** no Excel ou no LibreOffice Calc: uma linha por
   petição, e o **cabeçalho com o nome exato dos campos** (`nome`,
   `cpf`, `processo`, `valor`…). Salve como `.xlsx` ou `.csv`.
2. **Escreva o modelo** em Word (`.docx`) — pode ser um modelo que você
   já usa — marcando onde cada dado entra:
   - `{{nome}}` para texto da coluna `nome` (vale em parágrafos,
     tabelas, cabeçalho e rodapé);
   - `{{imagem:comprovante}}` **sozinho num parágrafo** para inserir
     imagem; a célula guarda o caminho do arquivo (relativo à pasta
     da planilha, se não for absoluto).
3. **Confira antes**: `analisar_modelo_peticao` mostra campos sem
   coluna, células vazias e a prévia da primeira linha, sem gerar nada.
4. **Gere**: `gerar_peticoes_massa` cria um `.docx` por linha e converte
   todos de uma vez com o LibreOffice headless. O nome do arquivo
   aceita `{{campo}}` e `{{linha}}` (ex.: `peticao-{{nome}}`), nunca
   sobrescreve sem pedir, e erro numa linha não derruba o lote.

Exemplo fictício pronto em
[`examples/peticoes/`](examples/peticoes/): rode
`gerar_modelo_exemplo.py` e use `clientes-exemplo.csv`.

Limitações honestas: a substituição é por parágrafo, mantendo o estilo
do primeiro trecho — negrito/itálico no meio de parágrafo com
placeholder pode se perder. E o essencial: **confira cada petição
gerada antes de protocolar**; automação não substitui a revisão do
advogado, e dados sensíveis da planilha devem ficar só na sua máquina.

## Cuidados de uso

- Respeite os [termos do DataJud](https://datajud-wiki.cnj.jus.br/api-publica/):
  sem exploração comercial sem autorização do CNJ e dentro do limite de
  requisições da API pública. Este servidor faz uma consulta por chamada
  de tool, com no máximo uma repetição em erro transitório.
- Use apenas números de processos públicos. Não coloque dados de
  clientes, do seu empregador ou de processos reais seus em issues,
  exemplos ou testes — os exemplos aqui são os números públicos da
  documentação oficial.

## Testes

Os testes rodam offline, com respostas gravadas da API (mock de
transporte), para o CI não depender do DataJud:

```bash
pytest -q
```

## Roadmap

A v0.2 entregou DJEN, glossário, novidades, estatísticas, linha do
tempo, lote, relatório, links oficiais, cache, LexML e prompts.
A v0.3 adicionou petições em massa (planilha + modelo Word → PDFs
via LibreOffice). O que restou (RAG sobre a TPU completa,
monitoramento agendado, PyPI) está em [ROADMAP.md](ROADMAP.md).

## Licença

MIT. Veja [LICENSE](LICENSE).
