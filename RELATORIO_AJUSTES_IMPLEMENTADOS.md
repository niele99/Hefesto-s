# Hefesto's Stock — ajustes implementados

Projeto base preservado: `Hefestos_Stock_atualizado_modelos_ficha_produto`.

## Alterações
1. **Modelos:** formulário de cadastro na tela `/modelos`, gravando na tabela `produto` com as colunas atuais do schema. Listagem e ficha técnica preservadas.
2. **Consulta de matéria-prima:** reorganizada conforme a referência, com pesquisa, tabela, fornecedor obtido pelo relacionamento `materia_prima -> pedido_fornecedor -> fornecedor` e ação de cadastro.
3. **Histórico de compras:** tabela alinhada à referência; valores e datas vinculados aos registros de compra/entrega; filtros de mês e fornecedor funcionais.
4. **Rastreio web + mobile:** criada a API web `/api/rastreio/pedido/<id>`, lendo `producao` e `historico_producao`. A tela monta a linha do tempo e atualiza a cada 10 segundos. O mobile já consulta o mesmo histórico pelo endpoint Node `/api/rastreio/pedido/:pedidoId`; os triggers `trg_historico_producao_insert` e `trg_historico_producao_update` registram as mudanças feitas pelo aplicativo.
5. **Responsividade:** ajustes CSS específicos para cadastro de matéria-prima e entrada, preservando a identidade visual.
6. **Login:** formulário web usa `url_for('login')`; login mobile agora valida `ativado_funcionario = 0`, estado ativo usado pelo model Flask.

## Validações executadas
- Compilação sintática dos 33 arquivos Python: sem erros.
- `node --check` em `HefestoMOBILE/server.js`: sem erros.
- Parse Jinja dos templates alterados: sem erros.

## Antes de executar
- Atualize o banco com as migrações SQL incluídas, especialmente a criação de `historico_producao` e seus triggers, e a coluna `pedido_fornecedor_id` em `entrega_fornecedor`.
- Não foi possível validar consultas reais contra o MySQL nem executar o fluxo em navegador/aparelho, pois esta sessão não está conectada ao banco local.
- O login web já possuía formulário POST e autenticação Flask; o ajuste foi tornar o destino explícito. O login mobile recebeu a validação do status ativo.
