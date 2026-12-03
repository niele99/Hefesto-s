document.addEventListener("DOMContentLoaded", () => {
    const modelo = document.getElementById("produto_id");
    const selects = {
        capa: document.getElementById("capa_id"),
        miolo: document.getElementById("miolo_id"),
        adereco: document.getElementById("adereco_id")
    };
    const mensagem = document.getElementById("mensagem-componentes");
    const nomes = { capa: "capa", miolo: "miolo", adereco: "adereço" };

    function limparSelect(select, texto) {
        select.replaceChildren();
        const option = document.createElement("option");
        option.value = "";
        option.textContent = texto;
        select.appendChild(option);
        select.disabled = true;
    }

    Object.values(selects).forEach(select => limparSelect(select, "Selecione primeiro um modelo"));

    modelo.addEventListener("change", async () => {
        Object.values(selects).forEach(select => limparSelect(select, "Nenhum componente disponível"));
        mensagem.textContent = "Carregando componentes da ficha técnica...";
        if (!modelo.value) return;
        try {
            const resposta = await fetch(`/api/produtos/${encodeURIComponent(modelo.value)}/componentes`);
            const componentes = await resposta.json();
            if (!resposta.ok) throw new Error(componentes.erro || "Falha ao carregar componentes.");
            const agrupados = { capa: [], miolo: [], adereco: [] };
            componentes.forEach(item => {
                const tipo = String(item.tipo_materia_prima || "").trim().toLocaleLowerCase("pt-BR");
                const chave = tipo === "adereço" || tipo === "adereco" ? "adereco" : tipo;
                if (agrupados[chave]) agrupados[chave].push(item);
            });
            Object.entries(selects).forEach(([chave, select]) => {
                const itens = agrupados[chave];
                limparSelect(select, itens.length ? `Selecione ${nomes[chave]}` : `Sem ${nomes[chave]} na ficha técnica`);
                itens.forEach(item => {
                    const option = document.createElement("option");
                    option.value = item.composicao_id;
                    option.textContent = `${item.nome_materia_prima} — ${item.quant_materia_prima ?? ""}`;
                    select.appendChild(option);
                });
                select.disabled = itens.length === 0;
            });
            mensagem.textContent = componentes.length
                ? "Escolha no máximo um componente de cada tipo. Os itens exibidos pertencem à ficha técnica do modelo."
                : "Este modelo ainda não possui ficha técnica cadastrada.";
        } catch (erro) {
            mensagem.textContent = erro.message;
        }
    });
});
