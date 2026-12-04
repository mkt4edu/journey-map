# Journey Map

**Veja o seu pipeline andar.** Um mapa de jornada animado feito com dados reais do
CRM, em três camadas: **de onde as pessoas vieram**, **como andaram no pipeline** e
**qual toque veio logo antes de cada avanço**. O volume vira fluxo, e quem não avança
cai da linha e some.

[**Abrir a demonstração →**](https://mkt4edu.github.io/journey-map/) · [Read in English](README.md)

![Journey Map](docs/demo.gif)

Gratuito e aberto, feito pela [Mkt4edu](https://mkt4edu.com) e pela [4RevOps](https://4revops.com). Licença MIT. Um arquivo HTML, sem
build, sem dependências e sem rastreamento. Seus dados não saem do navegador.

## Teste em 30 segundos

```bash
git clone https://github.com/mkt4edu/journey-map && cd journey-map
python3 -m http.server 8000      # qualquer servidor estático serve
# abra http://localhost:8000/?data=examples/higher-ed.json
```

Ou só dê dois cliques no `index.html`: ele abre com a demonstração embutida, e você
pode soltar qualquer `.json` de jornada na página.

## Três camadas, um mapa

| camada | pergunta que responde | no exemplo |
|---|---|---|
| **Fontes** | de onde vieram? | paid ads, organic search, referral |
| **Jornada** | até onde chegaram e onde pararam? | lead → qualificado → oportunidade → ganho ou perdido |
| **Toques** | o que veio logo antes de cada avanço? | email sequence, SDR call, AI agent chat, no recorded touch |

## Por que

Uma tabela de pipeline diz que 1,9% dos leads viraram clientes. Ela não diz **onde
as pessoas pararam** nem **o que empurrou quem avançou**. O mapa mostra as duas coisas:

- **A perda é o produto.** Cada etapa tem um traço pontilhado embaixo, por onde caem
  partículas cinza, com o motivo escrito ("nunca qualificou", "ainda aberto").
- **O que veio logo antes de cada avanço.** A passagem de uma etapa para outra é
  dividida pelo último toque no intervalo (e-mail, ligação, WhatsApp, agente de IA), e
  "sem toque registrado" aparece como um caminho próprio, nunca como um buraco
  escondido.
- **Ligação que o dado não comprova tem desenho próprio.** Um formulário que não está
  associado à campanha vira uma linha âmbar tracejada com o motivo escrito, em vez de
  uma ligação falsa ou de uma ligação que some.
- **Ele diz de onde veio cada número.** A nota de fonte faz parte do formato. Um mapa
  que admite o próprio limite é um diagnóstico; um que não admite é um infográfico.

O fluxo é comprimido (`volume^0,62`) para que o fim do pipeline continue visível ao
lado do começo. O volume real está sempre na espessura da linha e no rótulo.

## Três jeitos de usar

### 1. Desenhar a partir de um JSON

Abra a [demonstração](https://mkt4edu.github.io/journey-map/) e solte um arquivo
`.json` na página, ou aponte para uma URL: `index.html?data=https://.../minha-jornada.json`.
Para compartilhar um arquivo só, cole o seu JSON no bloco `journey-data` dentro do
`index.html`. Use `"lang": "pt"` para a interface em português.

O formato completo está em [docs/data-format.md](docs/data-format.md) (em inglês).
Exemplos (em inglês): [SaaS B2B](examples/saas-b2b.json) · [captação de graduação](examples/higher-ed.json). Para a interface em português, use `"lang": "pt"` no JSON.

### 2. Gerar direto da HubSpot

Um script Python, só com a biblioteca padrão, lê um pipeline de negócios e escreve as
três camadas, separadas por ano de criação:

- **fontes**, pela fonte original de cada negócio (`hs_analytics_source`);
- **jornada**: etapas em ordem, "chegou pelo menos até esta etapa", saídas de ganho e
  perda, e o que ainda está aberto como perda;
- **toques**: para um avanço (o primeiro, ou o que você indicar em `--touch-at`), a
  última ligação, e-mail, reunião, nota ou mensagem associada ao negócio, entre a
  entrada na etapa anterior e a entrada na seguinte. Quem não teve nada nesse
  intervalo vira **"Sem toque registrado"**, e o mapa diz a cobertura, por exemplo
  *"9% dos avanços tiveram um toque registrado logo antes"*.

```bash
export HUBSPOT_TOKEN=pat-...     # app privado com crm.objects.deals.read e crm.schemas.deals.read
python3 connectors/hubspot/hubspot_pipeline.py                      # lista os pipelines
python3 connectors/hubspot/hubspot_pipeline.py --pipeline default --since 2024 --lang pt --currency BRL --html meu-pipeline.html
```

Usa `hs_v2_date_entered_*` quando o portal tem e recorre ao histórico bruto da etapa
quando não tem. Etapas que o time deixa abertas mas que significam perda entram com
`--lost "Sem interesse,Desistência"`. Cada camada é conferida contra a etapa antes de
gravar o arquivo; se não fechar, o script para em vez de desenhar um mapa errado.

### 3. Pedir ao Claude Code

O repositório também é um plugin do Claude Code, com uma skill que faz o trabalho
inteiro: faz três perguntas, reconhece o portal, **mede se o dado responde à pergunta
antes de coletar**, atribui cada avanço ao último toque antes dele e escreve o mapa.

```bash
claude plugin marketplace add mkt4edu/journey-map
claude plugin install journey-map@4revops
```

Depois peça: *"mapeia o nosso pipeline de vendas desde 2024 e mostra o que empurrou os negócios."*

## Como funciona

- **Um arquivo de uns 63 KB.** O `index.html` traz o motor, os estilos e os dados da
  demonstração. Sem framework e sem build. As únicas chamadas externas são a fonte Poppins
  e um JSON que você indicar com `?data=`.
- **Três camadas de desenho.** As caixas são HTML comum, então o texto fica nítido e
  selecionável. As linhas são caminhos SVG. As partículas rodam num canvas 2D,
  posicionadas ao longo de cada caminho com `getPointAtLength` e animadas com
  `requestAnimationFrame`.
- **Escala honesta.** A espessura da linha e a quantidade de partículas seguem
  `volume^0.62`, para que uma etapa com 24 negócios continue visível ao lado de uma
  com 10.000. O rótulo mostra sempre o número real.
- **Os dados são um JSON simples**: nós, ligações, motivos de queda e uma frase
  obrigatória dizendo de onde vieram os números. Formato em
  [docs/data-format.md](docs/data-format.md).
- **O conector da HubSpot** tem umas 480 linhas de Python 3.8+, só com a biblioteca
  padrão. Ele contorna o limite de 10.000 resultados da API de busca dividindo as
  consultas e se recusa a gravar um mapa cujas camadas não fecham.

## Limites, sem rodeio

- O mapa é uma foto do momento em que o dado foi lido. Ele não se atualiza sozinho.
- O script da HubSpot cobre pipelines de negócios e lê os toques associados ao
  negócio. Toque que só existe no contato, WhatsApp guardado fora da HubSpot ou agente
  de IA registrado como nota pedem a skill do Claude Code, porque cada portal guarda
  isso num lugar diferente.
- Foi feito para desktop. No celular, mostra o mapa, mas não o painel lateral.

## Como contribuir

Issues e pull requests são bem-vindos, em português ou inglês. Bons lugares para
começar:

- **Conectores para outros CRMs**: Pipedrive, Salesforce, RD Station. Basta um script
  que gere o formato JSON, e a página desenha.
- **Um layout para celular** do painel lateral.
- **Testes do conector** com respostas da API gravadas.
- **O seu mapa como exemplo**, anonimizado, em `examples/`.

Achou um número que não fecha? Abra uma issue com o JSON (sem dado pessoal) que a
gente olha.

## Sobre a Mkt4edu e a 4RevOps

O Journey Map é feito pelo time da **[Mkt4edu](https://mkt4edu.com)** (educação) e
da **[4RevOps](https://4revops.com)** (outros mercados), parceiro HubSpot que já
implantou o CRM em mais de 250 empresas em 5 países. Fazemos implantação de CRM,
revenue operations e agentes de IA ligados ao CRM.

Fizemos este mapa para os diagnósticos dos nossos clientes: uma reunião com o pipeline
andando na tela vale mais do que um relatório de 40 páginas. Abrimos porque o método
(medir antes de coletar, atribuir cada avanço ao toque que veio antes e escrever o que
o dado não comprova) vale mais do que o código.

## Licença

[MIT](LICENSE)
