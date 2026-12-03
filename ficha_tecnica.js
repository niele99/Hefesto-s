document.addEventListener("DOMContentLoaded", () => {
    const modeloSelect = document.getElementById("produto-ficha-tec");
    const materialSelect = document.getElementById("materia-prima_ficha-tec");
    const quantidadeInput = document.getElementById("quantidade_ficha-tec");
    const adicionarBtn = document.getElementById("adicionar-material-ficha");
    const salvarBtn = document.getElementById("botao-salvar-ficha-tec");
    const corpo = document.getElementById("corpo-tabela-ficha-tec");
    const materiais = new Map();
    let linhas = [];

    function mensagem(texto) {
        corpo.replaceChildren();
        const tr = document.createElement("tr");
        const td = document.createElement("td");
        td.colSpan = 4;
        td.className = "text-center";
        td.textContent = texto;
        tr.appendChild(td);
        corpo.appendChild(tr);
    }

    function renderizar() {
        corpo.replaceChildren();
        if (!linhas.length) return mensagem("Nenhuma matéria-prima adicionada.");
        linhas.forEach((item, indice) => {
            const tr = document.createElement("tr");
            [item.materia_prima_id, item.nome, item.quantidade].forEach(valor => {
                const td = document.createElement("td");
                td.textContent = valor;
                tr.appendChild(td);
            });
            const acao = document.createElement("td");
            const remover = document.createElement("button");
            remover.type = "button";
            remover.className = "btn btn-sm btn-outline-danger";
            remover.textContent = "Remover";
            remover.addEventListener("click", () => {
                linhas.splice(indice, 1);
                renderizar();
            });
            acao.appendChild(remover);
            tr.appendChild(acao);
            corpo.appendChild(tr);
        });
    }

    async function carregarFicha() {
        const id = modeloSelect.value;
        linhas = [];
        materiais.clear();
        renderizar();
        if (!id) return;
        mensagem("Carregando ficha técnica...");
        try {
            const resposta = await fetch(`/api/modelos/${encodeURIComponent(id)}/ficha-tecnica`);
            const dados = await resposta.json();
            if (!resposta.ok) throw new Error(dados.erro || "Falha ao consultar ficha técnica.");
            (dados.materiais || []).forEach(item => {
                const linha = {
                    materia_prima_id: Number(item.materia_prima_id),
                    nome: item.nome_materia_prima,
                    quantidade: String(item.quant_materia_prima ?? "")
                };
                linhas.push(linha);
                materiais.set(linha.materia_prima_id, linha.nome);
            });
            renderizar();
        } catch (erro) {
            mensagem(erro.message);
        }
    }

    adicionarBtn.addEventListener("click", () => {
        const id = Number(materialSelect.value);
        const quantidade = quantidadeInput.value.trim();
        const opcao = materialSelect.selectedOptions[0];
        if (!id || !quantidade || Number(quantidade) <= 0) {
            alert("Selecione uma matéria-prima e informe uma quantidade válida.");
            return;
        }
        if (linhas.some(item => item.materia_prima_id === id)) {
            alert("Esta matéria-prima já foi adicionada à ficha técnica.");
            return;
        }
        linhas.push({ materia_prima_id: id, nome: opcao.textContent.trim(), quantidade });
        materialSelect.value = "";
        quantidadeInput.value = "";
        renderizar();
    });

    salvarBtn.addEventListener("click", async () => {
        const produtoId = modeloSelect.value;
        if (!produtoId) return alert("Selecione o modelo/produto.");
        if (!linhas.length) return alert("Adicione ao menos uma matéria-prima.");
        salvarBtn.disabled = true;
        try {
            const resposta = await fetch(`/api/modelos/${encodeURIComponent(produtoId)}/ficha-tecnica`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ materiais: linhas.map(item => ({
                    materia_prima_id: item.materia_prima_id,
                    quant_materia_prima: item.quantidade
                })) })
            });
            const dados = await resposta.json();
            if (!resposta.ok) throw new Error(dados.erro || "Não foi possível salvar.");
            alert(dados.mensagem || "Ficha técnica salva.");
            await carregarFicha();
        } catch (erro) {
            alert(erro.message);
        } finally {
            salvarBtn.disabled = false;
        }
    });

    modeloSelect.addEventListener("change", carregarFicha);
    renderizar();
});
