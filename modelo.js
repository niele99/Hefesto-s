document.addEventListener("DOMContentLoaded", () => {
    const modal = document.getElementById("modalFichaTecnica");
    if (!modal) return;
    const nomeModelo = document.getElementById("nomeModeloModal");
    const codigoModelo = document.getElementById("codigoModeloModal");
    const corpo = document.getElementById("corpoTabelaFicha");

    function mensagem(texto) {
        corpo.replaceChildren();
        const tr = document.createElement("tr");
        const td = document.createElement("td");
        td.colSpan = 3;
        td.className = "text-center";
        td.textContent = texto;
        tr.appendChild(td);
        corpo.appendChild(tr);
    }

    modal.addEventListener("show.bs.modal", async event => {
        const botao = event.relatedTarget;
        const modeloId = botao?.getAttribute("data-modelo-id");
        nomeModelo.textContent = botao?.getAttribute("data-modelo-nome") || "Ficha Técnica";
        codigoModelo.textContent = modeloId || "-";
        mensagem("Carregando ficha técnica...");
        if (!modeloId) return mensagem("Não foi possível identificar o modelo.");
        try {
            const resposta = await fetch(`/api/modelos/${encodeURIComponent(modeloId)}/ficha-tecnica`);
            const dados = await resposta.json();
            if (!resposta.ok) throw new Error(dados.erro || "Falha ao carregar ficha técnica.");
            const materiais = dados.materiais || [];
            if (!materiais.length) return mensagem("Este modelo ainda não possui matérias-primas cadastradas.");
            corpo.replaceChildren();
            materiais.forEach(item => {
                const tr = document.createElement("tr");
                [item.materia_prima_id, `${item.nome_materia_prima || "Material"} (${item.tipo_materia_prima || "sem tipo"})`, item.quant_materia_prima ?? "-"]
                    .forEach(valor => {
                        const td = document.createElement("td");
                        td.textContent = valor;
                        tr.appendChild(td);
                    });
                corpo.appendChild(tr);
            });
        } catch (erro) {
            console.error(erro);
            mensagem(erro.message || "Não foi possível carregar a ficha técnica.");
        }
    });

    modal.addEventListener("hidden.bs.modal", () => {
        nomeModelo.textContent = "Selecione um modelo";
        codigoModelo.textContent = "-";
        mensagem("Selecione um modelo para visualizar sua ficha técnica.");
    });

    const campoBusca = document.getElementById("codigo-modelo_consulta_modelo");
    const botaoBusca = document.getElementById("consulta-botao-busca_consulta_modelo");
    const filtrar = () => {
        const termo = (campoBusca?.value || "").trim().toLocaleLowerCase("pt-BR");
        document.querySelectorAll("#corpo-modelos tr").forEach(tr => {
            tr.hidden = !tr.textContent.toLocaleLowerCase("pt-BR").includes(termo);
        });
    };
    botaoBusca?.addEventListener("click", filtrar);
    campoBusca?.addEventListener("input", filtrar);
});
