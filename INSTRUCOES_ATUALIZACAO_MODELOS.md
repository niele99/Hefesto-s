# Atualização: matéria-prima, ficha técnica e produto final

## 1. Atualizar o banco de dados

Antes de iniciar o Flask, faça backup do banco `fernando` e execute **uma única vez** o arquivo:

`MIGRACAO_TIPO_MATERIA_PRIMA.sql`

Ele adiciona `materia_prima.tipo_materia_prima VARCHAR(200)`. A coluna aceita `NULL` para não invalidar materiais já cadastrados. Os novos cadastros exigem um dos valores `capa`, `miolo` ou `adereço`.

Se o banco já possuir essa coluna, não execute novamente o `ALTER TABLE`.

## 2. Fluxo implementado

1. Cadastro de matéria-prima grava o tipo escolhido.
2. Ficha Técnica seleciona um registro de `produto` e matérias-primas por `materia_prima.id`. O botão Salvar substitui, em uma transação, as linhas daquele produto em `oque_vai`, usando `produto_id`, `materia_prima_id` e `quant_materia_prima`.
3. O modal da tela Modelos consulta a ficha técnica do produto selecionado por `produto RIGHT JOIN oque_vai`, complementando os nomes e tipos pela tabela `materia_prima`.
4. Produto Final seleciona um pedido de cliente e um produto/modelo. Os seletores Capa, Miolo e Adereço são carregados apenas com componentes da ficha técnica daquele modelo, permitindo no máximo uma escolha por tipo.

## 3. Como a escolha do Produto Final é armazenada

A estrutura existente de `item_pedido` possui as FKs `produto_id` e `pedido_cliente_id`, mas não possui uma FK separada para cada componente. Para preservar a estrutura atual, os IDs das linhas escolhidas de `oque_vai` são serializados em JSON compacto no campo `especificacoes_item_pedido`; as duas FKs existentes continuam sendo gravadas normalmente.

Exemplo do conteúdo de `especificacoes_item_pedido`:

`{"capa":12,"miolo":18,"adereço":24}`

A aplicação valida no servidor que cada composição pertence ao modelo selecionado e corresponde ao tipo informado pelo seletor.

## 4. Verificações

Foram verificadas a compilação sintática dos arquivos Python, a sintaxe dos três arquivos JavaScript e a análise sintática Jinja das telas alteradas. O teste HTTP/integração com MySQL não foi executado neste ambiente porque Flask e o banco de dados do projeto não estão disponíveis aqui. Após aplicar a migração, teste o fluxo no ambiente local.
