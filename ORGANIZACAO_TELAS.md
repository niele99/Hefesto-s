# Organização das telas — Hefesto's Stock

## Telas organizadas

- **Modelos:** `GET /modelos` → `templates/modelo.html` (`modelos`)
- **Ficha Técnica:** `GET /ficha-tecnica` → `templates/ficha_tecnica.html` (`ficha_tecnica`)
- **Produto Final:** `GET /produto-final` → `templates/produto_final.html` (`produto_final`)

## Arquivos estáticos

- `static/css/telas_modelos.css`: estilos das três telas, isolados por classes de página.
- `static/js/modelo.js`: JavaScript do modal de visualização da ficha técnica.

As três páginas herdam `templates/base.html`, utilizam `url_for()` nos links internos e mantêm os elementos visuais e a estrutura de conteúdo recebidos no ZIP das novas telas.

## Limite preservado

O backend enviado contém somente a rota GET `/modelos` para esse conjunto de telas. Não foram encontradas rotas, classes/modelos ou operações de persistência para salvar ficha técnica ou produto final. Para respeitar a solicitação de não criar nem alterar regras de negócio, foram adicionadas somente as rotas GET necessárias para abrir as páginas. O formulário de Produto Final mantém o destino POST original (`/produto_final`), que não possui implementação no backend fornecido; portanto, o salvamento não foi simulado nem declarado funcional.

## Verificações realizadas

- Compilação sintática de `app.py` e dos módulos Python em `models/`.
- Parsing Jinja das três páginas.
- Conferência dos links internos e caminhos dos arquivos estáticos.

O teste HTTP com Flask não pôde ser executado neste ambiente porque a dependência `Flask` não está instalada. Execute o projeto no ambiente virtual habitual com as dependências de `requirements.txt`.


## Integração de modelo, ficha técnica e produto final

- `produto` representa os modelos.
- `oque_vai` armazena a composição com `produto_id` e `materia_prima_id`.
- `item_pedido` registra o modelo e pedido pelas FKs existentes; os IDs das composições escolhidas ficam em `especificacoes_item_pedido` (JSON compacto).
- A coluna `materia_prima.tipo_materia_prima` é adicionada pela migração `MIGRACAO_TIPO_MATERIA_PRIMA.sql`.
