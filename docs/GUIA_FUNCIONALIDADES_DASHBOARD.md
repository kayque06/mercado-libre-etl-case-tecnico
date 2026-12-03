# Guia de Funcionalidades — Dashboard Publicaciones

link Dashboard: https://kayque06.github.io/mercado-libre-etl-case-tecnico/dashboard.html

## Finalidade

O **Dashboard Publicaciones** apresenta os principais resultados do pipeline ETL de publicações Samsung Galaxy. O painel permite analisar modelos, vendedores, preços, garantias e modalidades de envio por meio de indicadores, gráficos e filtros interativos.

## 1. Indicadores principais

| Indicador | Descrição |
|---|---|
| **Anúncios** | Quantidade de publicações no recorte atual. |
| **Vendedores** | Total de vendedores distintos. |
| **Unidades vendidas** | Soma das quantidades vendidas informadas. |
| **Vendas por vendedor** | Média de unidades vendidas por vendedor, acompanhada da mediana e da comparação com a base. |
| **Preço médio** | Preço médio das publicações em dólares americanos. |
| **Frete grátis** | Percentual e quantidade de publicações com envio gratuito. |

As barras exibidas nos cards facilitam a comparação entre o resultado filtrado e a base analisada.

## 2. Filtros disponíveis

O dashboard possui filtros que atualizam os indicadores e gráficos de forma integrada:

- **Modelo do aparelho:** Galaxy S24, S24 Plus, S24 Ultra e S25.
- **Armazenamento:** capacidades identificadas nas publicações.
- **Garantia:** existência e tipo de garantia.
- **Prazo da garantia:** período informado para a cobertura.
- **Vendedor:** seleção pelo identificador do seller.
- **Modo de envio:** modalidade utilizada na publicação.
- **Tipo logístico:** fulfillment, cross docking, retirada e demais operações disponíveis.
- **Frete grátis:** publicações com ou sem envio gratuito.
- **Retirada:** retirada local ou em loja.
- **Data da carga:** ano, mês e dia do snapshot analisado.
- **Busca textual:** localização de modelos, vendedores e categorias disponíveis.

Os filtros ativos aparecem em formato de chips na parte superior do painel e podem ser removidos individualmente.

## 3. Seções analíticas

### Modelos

Compara os modelos analisados por meio de:

- quantidade de anúncios;
- preço médio em dólares;
- unidades vendidas.

### Vendedores

Apresenta:

- Top 10 vendedores por quantidade de anúncios;
- distribuição dos vendedores por faixa de anúncios;
- Top 10 vendedores por unidades vendidas;
- vendas por capacidade de armazenamento.

### Preço

Permite analisar:

- preço médio por capacidade de armazenamento;
- distribuição das publicações por faixa de preço em dólares.

### Garantia

Reúne em uma única área:

- percentual de publicações com garantia;
- distribuição por tipo de garantia;
- distribuição por prazo da garantia.

O gráfico de rosca apresenta a cobertura geral, enquanto as barras detalham os tipos e os prazos informados.

### Envios

Apresenta:

- modalidades de envio;
- percentual de frete grátis;
- tipos de operação logística;
- opções de retirada local e em loja.

### Matriz de posicionamento

Gráfico de bolhas configurável para comparar modelos ou vendedores.

É possível selecionar:

- a dimensão analisada;
- a métrica do eixo X;
- a métrica do eixo Y;
- a métrica utilizada no tamanho das bolhas.

Entre as métricas disponíveis estão anúncios, preço, unidades vendidas, vendas por anúncio, garantia e frete grátis.

## 4. Interatividade

- **Filtros cruzados:** uma seleção atualiza simultaneamente os indicadores, gráficos e textos do dashboard.
- **Seleção nos gráficos:** clicar em barras, legendas ou bolhas aplica ou remove filtros.
- **Chips de filtro:** mostram as seleções ativas e permitem removê-las individualmente.
- **Limpar filtros:** restaura a visão completa da base.
- **Busca:** localiza modelos, vendedores e categorias.
- **Navegação:** o menu superior direciona para cada seção analítica.
- **Tema visual:** permite alternar entre os modos claro e escuro.

## 5. Regras de interpretação

- Todas as métricas refletem os filtros e o snapshot selecionados.
- Os preços são apresentados em **US$**, com base no campo `price_usd`.
- Valores nulos de `sold_quantity` representam quantidade não informada e não são interpretados como zero.
- Os resultados são demonstrativos e não representam indicadores oficiais do Mercado Livre.
- O dashboard utiliza um arquivo HTML autocontido, com dados, estilos e scripts incorporados.
