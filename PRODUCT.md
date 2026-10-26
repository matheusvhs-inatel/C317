# Observatório do Turismo de Santa Rita do Sapucaí

## Platform

web — portal público responsivo e PWA.

## Stack

Next.js, React, Tailwind CSS, Recharts e Lucide, já presentes no projeto. O pedido atual
preserva esses frameworks e não altera banco, API ou pipeline.

## Users

Cidadãos, gestores, pesquisadores e empreendedores consultam indicadores, séries, relatórios
e metodologia. A descrição vem de `docs/casos-de-uso.md` e `docs/arquitetura.md`.

## Product Purpose

Dar acesso público às informações turísticas de Santa Rita do Sapucaí, com fonte e data de
atualização. O plano analítico publica os dados; o portal consulta a última versão do serving.

## Capabilities and Constraints

Filtros por indicador/período/setor, exportação CSV/JSON, relatórios PDF e catálogo de fontes.
Preservar os estados de carregamento, vazio e erro, tabela alternativa ao gráfico, teclado,
zoom e funcionamento mobile. O catálogo é genérico: nenhum indicador deve ser fixado no código.
Os dados de demonstração são identificados nas fontes; o visual não pode fazê-los parecer oficiais.

## Brand Commitments

Pedido do usuário: substituir a aparência genérica por apresentação profissional e institucional,
adequada ao uso pelo governo. Preservar o nome e a parceria acadêmica Inatel/SMCELT. Não há
brasão ou manual oficial fornecido; não inventar selo de órgão público nem afirmar homologação.

## Evidence on Hand

Código e documentação do repositório; screenshots de `docs/milestones/m5-acessibilidade/`.
O usuário autorizou o redesenho e exige desenvolvimento em branch própria.
