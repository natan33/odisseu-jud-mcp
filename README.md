# datajud-mcp

Servidor [MCP](https://modelcontextprotocol.io) em Python para consultar
processos públicos brasileiros pelo número único CNJ, usando a API
pública do [DataJud](https://datajud-wiki.cnj.jus.br/api-publica/)
do Conselho Nacional de Justiça.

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

## Como rodar

Requer Python 3.10+.

```bash
pip install .
datajud-mcp
```

Ou, em desenvolvimento:

```bash
pip install -e ".[dev]"
pytest -q
python -m datajud_mcp.server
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
- **Sem partes, advogados ou teor de decisões/publicações.** O DataJud
  entrega capa e movimentações codificadas (TPU), nada além disso.
- **Processos sigilosos não aparecem.** Zero resultados não prova que o
  processo não existe: pode ser sigilo, alias errado ou base ainda não
  carregada.
- `dataHoraUltimaAtualizacao` é a atualização da base, **não** a data da
  última movimentação.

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

Próximos passos planejados, só com fontes gratuitas — publicações do
DJEN, glossário de movimentações (TPU), verificação de novidades,
estatísticas de andamento e pesquisa no LexML. Detalhes e prioridades
em [ROADMAP.md](ROADMAP.md).

## Licença

MIT. Veja [LICENSE](LICENSE).
