#================================IMPORTAÇÕES====================================
import requests
import base64
import re
import os
import math
import json
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from datetime import date,datetime, timezone
from core.database import Database
#=================================CLASSES==========================================
from core.validacao_put import atualizar_prod,atualizar_cliente,atualizar_fornecedor,atualizar_pedido_fornecedor,atualizar_itens,atualizar_producao,atualizar_materiais,atualizar_pagamentos,atualizar_pedidocliente,atualizar_funcionarios,atualizar_item_pedido,atualizar_oque_vai ,extcep,extemail,extcnpj
from core.validacao_post import validar_cpf, validar_nome
from core.validator import Validar
from core.security import gerar_hash_senha, verificar_senha, login_obrigatorio
from config import SECRET_KEY

from models.clientes import Cliente
from models.fornecedor import Fornecedor
from models.pedido_fornecedor import PedidoFornecedor
from models.pedido_cliente import PedidoCliente
from models.funcionario import Funcionario
from models.produtos import Produto
from models.login import Login 
from models.materia_prima import Materia_prima
from models.producao import Producao
from models.item_pedido import Item_pedido
from models.oque_vai import Oque_vai
from models.estoqueFinal import EstoqueFinal

from models.entrega_fornecedor import entrega_fornecedor

from decimal import Decimal, InvalidOperation

from models.historico_compra import historico_compra
from models.historico_vendas import HistoricoVendas
from models.sensores import GerenciadorSensores, SensorProximidade, SensorUmidade, SensorTemperatura, Sensor



app= Flask(__name__)

app.secret_key = SECRET_KEY  # Segredo configurado por variável de ambiente.


@app.before_request
def exigir_login_nas_telas_internas():
    # Evita esquecer o decorador em alguma rota nova. Login e arquivos estáticos ficam públicos.
    if request.endpoint not in {"login", "static", "index", "pag_nao_encontrada", "nova_senha"} and "id" not in session:
        return redirect(url_for("login"))

token = __import__("os").getenv("API_TOKEN", "")  # Nunca versionar tokens reais.

def to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default

def to_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

#--------------------- Provisório------------------

import bcrypt

senha = "123456".encode("utf-8")

senha_hash = bcrypt.hashpw(
    senha,
    bcrypt.gensalt()
)

print(senha_hash.decode("utf-8"))


@app.route("/")
def index():
    if "id" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


'''===================== LOGIN =========================='''



@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        # Pega os valores enviados pelos atributos 'name' do formulário HTML
        email = request.form.get("email_funcionario")
        senha = request.form.get("senha_funcionario")
        
        # Chama a autenticação da sua classe Funcionario
        usuario = Funcionario.autenticar(email, senha)
        
        if usuario:
            # Salva na sessão (caso 'usuario' seja objeto, use usuario.id / usuario.nome_funcionario)
            session["id"] = usuario.id if hasattr(usuario, "id") else usuario["id"]
            session["nome_funcionario"] = usuario.nome_funcionario if hasattr(usuario, "nome_funcionario") else usuario["nome_funcionario"]
            
            flash("Login realizado com sucesso!", "success")
            # Redireciona o navegador para a rota /dashboard
            return redirect(url_for("dashboard"))

        # Caso login falhe:
        flash("E-mail ou senha inválidos.", "danger")

    return render_template("login.html")



    


'''==================================== DASHBOARD =========================================='''





@app.route("/inicio")
@app.route("/dashboard")
@login_obrigatorio
def dashboard():

    # =====================================================
    # 1. INDICADOR DE ESTOQUE
    # =====================================================

    estoque_baixo = Materia_prima().count_itens()

    # =====================================================
    # 2. LEITURAS DOS SENSORES DIRETAMENTE DO MYSQL
    # =====================================================

    sensor_temperatura = {
        "valor": None,
        "unidade": "°C",
        "status": "Sem leitura",
        "mensagem": "Aguardando leitura."
    }

    sensor_umidade = {
        "valor": None,
        "unidade": "%",
        "status": "Sem leitura",
        "mensagem": "Aguardando leitura."
    }

    sensor_proximidade = {
        "valor": None,
        "unidade": "cm",
        "status": "Sem leitura",
        "mensagem": "Aguardando leitura."
    }

    def converter_leitura(valor):
        if valor is None:
            return None
        try:
            numero = float(valor)
        except (TypeError, ValueError, OverflowError):
            return None
        return numero if math.isfinite(numero) else None

    conexao = None
    cursor = None

    try:
        conexao = Database.connect()
        cursor = conexao.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                id,
                device_id,
                temperatura_dth,
                umnidade_dth,
                d_leitura_dth
            FROM dth
            ORDER BY d_leitura_dth DESC, id DESC
            LIMIT 1
        """)
        leitura_dth = cursor.fetchone()

        if leitura_dth:
            temperatura = converter_leitura(leitura_dth.get("temperatura_dth"))
            umidade = converter_leitura(leitura_dth.get("umnidade_dth"))

            if temperatura is not None:
                status_temp = (
                    "Alerta"
                    if temperatura < 10 or temperatura > 35
                    else "Normal"
                )
                sensor_temperatura = {
                    "valor": temperatura,
                    "unidade": "°C",
                    "status": status_temp,
                    "mensagem": (
                        "Temperatura fora da faixa."
                        if status_temp == "Alerta"
                        else "Temperatura adequada."
                    ),
                    "dispositivo": leitura_dth.get("device_id"),
                    "ultima_leitura": leitura_dth.get("d_leitura_dth")
                }

            if umidade is not None:
                status_umidade = (
                    "Alerta"
                    if umidade < 30 or umidade > 70
                    else "Normal"
                )
                sensor_umidade = {
                    "valor": umidade,
                    "unidade": "%",
                    "status": status_umidade,
                    "mensagem": (
                        "Umidade fora da faixa."
                        if status_umidade == "Alerta"
                        else "Umidade adequada."
                    ),
                    "dispositivo": leitura_dth.get("device_id"),
                    "ultima_leitura": leitura_dth.get("d_leitura_dth")
                }

        cursor.execute("""
            SELECT
                id,
                device_id,
                vz_ultrassonico,
                d_leitura_ultrassonico
            FROM ultrassonico
            ORDER BY d_leitura_ultrassonico DESC, id DESC
            LIMIT 1
        """)
        leitura_ultrassonico = cursor.fetchone()

        if leitura_ultrassonico:
            distancia_cm = converter_leitura(
                leitura_ultrassonico.get("vz_ultrassonico")
            )

            if distancia_cm is not None:
                status_proximidade = (
                    "Alerta"
                    if distancia_cm <= 20
                    else "Normal"
                )
                sensor_proximidade = {
                    "valor": distancia_cm,
                    "unidade": "cm",
                    "status": status_proximidade,
                    "mensagem": (
                        "Objeto próximo!"
                        if status_proximidade == "Alerta"
                        else "Área livre."
                    ),
                    "dispositivo": leitura_ultrassonico.get("device_id"),
                    "ultima_leitura": leitura_ultrassonico.get(
                        "d_leitura_ultrassonico"
                    )
                }

    except Exception:
        app.logger.exception(
            "Erro ao consultar os sensores IoT do dashboard."
        )
    finally:
        if cursor:
            cursor.close()
        if conexao:
            conexao.close()

    # =====================================================
    # 3. HISTÓRICO DOS ÚLTIMOS 12 MESES
    # MANTIDO DA IMPLEMENTAÇÃO ORIGINAL
    # =====================================================

    hoje = date.today()
    mes_atual = hoje.year * 12 + hoje.month - 1

    meses = []

    nomes_meses = [
        "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
        "Jul", "Ago", "Set", "Out", "Nov", "Dez"
    ]

    for deslocamento in range(11, -1, -1):

        indice = mes_atual - deslocamento

        ano, mes_zero = divmod(indice, 12)
        mes = mes_zero + 1

        meses.append({
            "chave": f"{ano:04d}-{mes:02d}",
            "nome": f"{nomes_meses[mes - 1]}/{ano}"
        })

    primeiro = meses[0]["chave"]

    ano_inicio, mes_inicio = map(
        int, primeiro.split("-")
    )

    data_inicio = date(
        ano_inicio,
        mes_inicio,
        1
    )

    if hoje.month == 12:

        data_fim = date(
            hoje.year + 1,
            1,
            1
        )

    else:

        data_fim = date(
            hoje.year,
            hoje.month + 1,
            1
        )

    compras_por_mes = {}
    vendas_por_mes = {}

    try:

        conexao = Database.connect()
        cursor = conexao.cursor(dictionary=True)

        try:

            # COMPRAS
            cursor.execute("""
                SELECT
                    DATE_FORMAT(
                        h.d_entrega_historico_compra,
                        '%Y-%m'
                    ) AS mes,
                    SUM(e.valor_total_entrrega_fornecedor) AS total
                FROM historico_compra h
                INNER JOIN entrega_fornecedor e
                    ON e.id = h.entrega_fornecedor_id
                WHERE h.d_entrega_historico_compra >= %s
                  AND h.d_entrega_historico_compra < %s
                GROUP BY DATE_FORMAT(
                    h.d_entrega_historico_compra,
                    '%Y-%m'
                )
            """, (data_inicio, data_fim))

            for registro in cursor.fetchall():

                compras_por_mes[registro["mes"]] = float(
                    registro["total"] or 0
                )

            # VENDAS
            cursor.execute("""
                SELECT
                    DATE_FORMAT(
                        d_entrega_historico_vendas,
                        '%Y-%m'
                    ) AS mes,
                    SUM(valor_total_historico_vendas) AS total
                FROM historico_vendas
                WHERE d_entrega_historico_vendas >= %s
                  AND d_entrega_historico_vendas < %s
                GROUP BY DATE_FORMAT(
                    d_entrega_historico_vendas,
                    '%Y-%m'
                )
            """, (data_inicio, data_fim))

            for registro in cursor.fetchall():

                vendas_por_mes[registro["mes"]] = float(
                    registro["total"] or 0
                )

        finally:

            cursor.close()
            conexao.close()

    except Exception:

        app.logger.exception(
            "Erro ao consultar os históricos do gráfico."
        )

    # =====================================================
    # 4. ORGANIZAÇÃO DOS DADOS DO GRÁFICO
    # =====================================================

    dashboard_labels = [
        mes["nome"] for mes in meses
    ]

    dashboard_compras = [
        compras_por_mes.get(mes["chave"], 0)
        for mes in meses
    ]

    dashboard_vendas = [
        vendas_por_mes.get(mes["chave"], 0)
        for mes in meses
    ]

    dashboard_tem_dados = (
        any(valor > 0 for valor in dashboard_compras)
        or any(valor > 0 for valor in dashboard_vendas)
    )

    # =====================================================
    # 5. ENVIO DOS DADOS AO TEMPLATE
    # =====================================================

    return render_template(
        "dashboard.html",

        estoque_baixo=estoque_baixo,

        sensor_temperatura=sensor_temperatura,
        sensor_umidade=sensor_umidade,
        sensor_proximidade=sensor_proximidade,

        dashboard_labels=dashboard_labels,
        dashboard_compras=dashboard_compras,
        dashboard_vendas=dashboard_vendas,
        dashboard_tem_dados=dashboard_tem_dados
    )


'''================================= MODELOS =================================================='''

@app.route("/modelos")
def modelos():
    """Lista os modelos cadastrados na tabela produto."""
    try:
        registros = Produto.find_all()
        return render_template("modelo.html", modelos=registros)
    except Exception:
        app.logger.exception("Falha ao carregar a tela de modelos")
        flash("Não foi possível carregar os modelos cadastrados.", "danger")
        return render_template("modelo.html", modelos=[]), 500


@app.route("/modelos/cadastrar", methods=["POST"])
def cadastrar_modelo():
    """Cadastra um modelo na própria tabela produto, sem exigir imagem."""
    nome = request.form.get("nome_produto", "").strip().upper()
    dimensoes = request.form.get("dimensoes_produto", "").strip()
    minimo = to_int(request.form.get("minimo_produto", 0), -1)
    if not nome:
        flash("Informe o nome do modelo.", "warning")
        return redirect(url_for("modelos"))
    if minimo < 0:
        flash("O mínimo para pedido deve ser zero ou maior.", "warning")
        return redirect(url_for("modelos"))
    try:
        conexao = Database.connect()
        cursor = conexao.cursor()
        try:
            cursor.execute("""
                INSERT INTO produto
                    (nome_produto, dimensoes_produto, minimo_produto, ativado_produto)
                VALUES (%s, %s, %s, 0)
            """, (nome, dimensoes, minimo))
            conexao.commit()
        except Exception:
            conexao.rollback()
            raise
        finally:
            cursor.close()
            conexao.close()
        flash("Modelo cadastrado com sucesso.", "success")
    except Exception:
        app.logger.exception("Falha ao cadastrar modelo")
        flash("Não foi possível cadastrar o modelo. Verifique os dados e o banco.", "danger")
    return redirect(url_for("modelos"))


@app.route("/api/modelos/<int:produto_id>/ficha-tecnica", methods=["GET"])
def consultar_ficha_tecnica_modelo(produto_id):
    """Consulta a composição do modelo usando produto RIGHT JOIN oque_vai."""
    produto = Produto.find_by_id(produto_id)
    if not produto:
        return jsonify({"erro": "Modelo não encontrado."}), 404

    conexao = Database.connect()
    cursor = conexao.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT
                p.id AS produto_id,
                p.nome_produto,
                p.dimensoes_produto,
                oq.id AS composicao_id,
                oq.materia_prima_id,
                oq.quant_materia_prima,
                mp.nome_materia_prima,
                mp.tipo_materia_prima
            FROM produto p
            RIGHT JOIN oque_vai oq ON oq.produto_id = p.id
            LEFT JOIN materia_prima mp ON mp.id = oq.materia_prima_id
            WHERE p.id = %s
            ORDER BY mp.tipo_materia_prima, mp.nome_materia_prima
        """, (produto_id,))
        materiais = cursor.fetchall()
        modelo_resumo = {
            "id": produto["id"],
            "nome_produto": produto.get("nome_produto"),
            "dimensoes_produto": produto.get("dimensoes_produto"),
        }
        return jsonify({"modelo": modelo_resumo, "materiais": materiais})
    except Exception:
        app.logger.exception("Falha ao consultar ficha técnica do produto %s", produto_id)
        return jsonify({"erro": "Não foi possível consultar a ficha técnica."}), 500
    finally:
        cursor.close()
        conexao.close()


@app.route("/ficha-tecnica", methods=["GET"])
def ficha_tecnica():
    """Cadastro da composição de um produto em oque_vai."""
    try:
        return render_template(
            "ficha_tecnica.html",
            modelos=Produto.find_all(),
            materiais=Materia_prima.find_all(),
        )
    except Exception:
        app.logger.exception("Falha ao carregar a ficha técnica")
        flash("Não foi possível carregar os dados da ficha técnica.", "danger")
        return render_template("ficha_tecnica.html", modelos=[], materiais=[]), 500


@app.route("/api/modelos/<int:produto_id>/ficha-tecnica", methods=["POST"])
def salvar_ficha_tecnica(produto_id):
    """Substitui a composição do produto em uma transação, mantendo as FKs."""
    dados = request.get_json(silent=True) or {}
    linhas = dados.get("materiais")
    if not isinstance(linhas, list) or not linhas:
        return jsonify({"erro": "Adicione ao menos uma matéria-prima antes de salvar."}), 400

    produto = Produto.find_by_id(produto_id)
    if not produto:
        return jsonify({"erro": "Modelo não encontrado."}), 404

    normalizados = []
    ids_materiais = set()
    try:
        for linha in linhas:
            materia_id = to_int(linha.get("materia_prima_id"))
            quantidade = str(linha.get("quant_materia_prima", "")).strip()
            if not materia_id or not quantidade or len(quantidade) > 10:
                raise ValueError("Informe matéria-prima e quantidade válidas.")
            if materia_id in ids_materiais:
                raise ValueError("A mesma matéria-prima não pode ser adicionada duas vezes.")
            ids_materiais.add(materia_id)
            if not Materia_prima.find_by_id(materia_id):
                raise ValueError("Uma das matérias-primas selecionadas não existe.")
            normalizados.append((materia_id, produto_id, quantidade))

        conexao = Database.connect()
        cursor = conexao.cursor()
        try:
            cursor.execute("DELETE FROM oque_vai WHERE produto_id = %s", (produto_id,))
            cursor.executemany(
                "INSERT INTO oque_vai (materia_prima_id, produto_id, quant_materia_prima) VALUES (%s, %s, %s)",
                normalizados,
            )
            conexao.commit()
        except Exception:
            conexao.rollback()
            raise
        finally:
            cursor.close()
            conexao.close()
        return jsonify({"mensagem": "Ficha técnica salva com sucesso.", "total": len(normalizados)}), 201
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 400
    except Exception:
        app.logger.exception("Falha ao salvar ficha técnica do produto %s", produto_id)
        return jsonify({"erro": "Não foi possível salvar a ficha técnica."}), 500


def _dados_tela_produto_final():
    """Retorna pedidos e modelos para os seletores da tela Produto Final."""
    conexao = Database.connect()
    cursor = conexao.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT pc.id, pc.op_pedido_cliente, pc.quantidade_pedido_cliente,
                   c.nome_cliente
            FROM pedido_cliente pc
            LEFT JOIN cliente c ON c.id = pc.cliente_id
            ORDER BY pc.id DESC
        """)
        pedidos = cursor.fetchall()
        return pedidos, Produto.find_all()
    finally:
        cursor.close()
        conexao.close()


@app.route("/api/produtos/<int:produto_id>/componentes", methods=["GET"])
def componentes_do_modelo(produto_id):
    """Retorna somente as matérias-primas da ficha técnica do modelo escolhido."""
    if not Produto.find_by_id(produto_id):
        return jsonify({"erro": "Modelo não encontrado."}), 404
    conexao = Database.connect()
    cursor = conexao.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT oq.id AS composicao_id, oq.produto_id,
                   oq.materia_prima_id, oq.quant_materia_prima,
                   mp.nome_materia_prima, mp.tipo_materia_prima
            FROM oque_vai oq
            INNER JOIN materia_prima mp ON mp.id = oq.materia_prima_id
            WHERE oq.produto_id = %s
            ORDER BY mp.tipo_materia_prima, mp.nome_materia_prima
        """, (produto_id,))
        return jsonify(cursor.fetchall())
    except Exception:
        app.logger.exception("Falha ao carregar componentes do modelo %s", produto_id)
        return jsonify({"erro": "Não foi possível carregar os componentes."}), 500
    finally:
        cursor.close()
        conexao.close()


@app.route("/produto-final", methods=["GET", "POST"])
def produto_final():
    """Registra a configuração escolhida para um pedido de cliente."""
    if request.method == "GET":
        try:
            pedidos, modelos = _dados_tela_produto_final()
            return render_template("produto_final.html", pedidos=pedidos, modelos=modelos)
        except Exception:
            app.logger.exception("Falha ao carregar Produto Final")
            flash("Não foi possível carregar pedidos e modelos.", "danger")
            return render_template("produto_final.html", pedidos=[], modelos=[]), 500

    pedido_id = to_int(request.form.get("pedido_cliente_id"))
    produto_id = to_int(request.form.get("produto_id"))
    selecoes = {
        "capa": request.form.get("capa_id", type=int),
        "miolo": request.form.get("miolo_id", type=int),
        "adereço": request.form.get("adereco_id", type=int),
    }
    selecoes = {tipo: composicao_id for tipo, composicao_id in selecoes.items() if composicao_id}

    try:
        if not pedido_id or not PedidoCliente.find_by_id(pedido_id):
            raise ValueError("Selecione um pedido de cliente existente.")
        if not produto_id or not Produto.find_by_id(produto_id):
            raise ValueError("Selecione um modelo existente.")
        if not selecoes:
            raise ValueError("Selecione ao menos um componente do modelo.")

        ids = list(selecoes.values())
        if len(ids) != len(set(ids)):
            raise ValueError("Escolha somente um componente para cada tipo.")

        conexao = Database.connect()
        cursor = conexao.cursor(dictionary=True)
        try:
            placeholders = ",".join(["%s"] * len(ids))
            cursor.execute(f"""
                SELECT oq.id AS composicao_id, oq.produto_id, mp.tipo_materia_prima
                FROM oque_vai oq
                INNER JOIN materia_prima mp ON mp.id = oq.materia_prima_id
                WHERE oq.id IN ({placeholders}) AND oq.produto_id = %s
            """, tuple(ids) + (produto_id,))
            validos = cursor.fetchall()
        finally:
            cursor.close()
            conexao.close()

        if len(validos) != len(selecoes):
            raise ValueError("Um componente selecionado não pertence à ficha técnica deste modelo.")
        tipos_encontrados = {str(item["tipo_materia_prima"]).strip().casefold(): item["composicao_id"] for item in validos}
        for tipo, composicao_id in selecoes.items():
            if tipos_encontrados.get(tipo) != composicao_id:
                raise ValueError(f"O componente selecionado não corresponde ao tipo {tipo}.")

        especificacoes = json.dumps(selecoes, ensure_ascii=False, separators=(",", ":"))
        if len(especificacoes) > 100:
            raise ValueError("As especificações selecionadas excedem o limite de armazenamento.")

        Item_pedido(
            ativado_item_pedido=0,
            especificacoes_item_pedido=especificacoes,
            produto_id=produto_id,
            pedido_cliente_id=pedido_id,
        ).insert()
        flash("Produto final vinculado ao pedido com sucesso.", "success")
        return redirect(url_for("produto_final"))
    except ValueError as erro:
        flash(str(erro), "warning")
    except Exception:
        app.logger.exception("Falha ao salvar produto final no pedido %s", pedido_id)
        flash("Não foi possível salvar a configuração do produto final.", "danger")

    pedidos, modelos = _dados_tela_produto_final()
    return render_template("produto_final.html", pedidos=pedidos, modelos=modelos), 400

'''=================================== ENTRADA================================================='''

# ======================== ENTRADA DE FORNECEDORES ========================

def get_entrega_fornecedor_form():
    """Obtém e valida os dados enviados pelo formulário de entrada."""

    item = request.form.get("item_entrega_fornecedor", "").strip().upper()
    observacao = request.form.get("observacao_entrega_fornecedor", "").strip()

    fornecedor_id = to_int(request.form.get("fornecedor_id"))
    quantidade = to_int(request.form.get("quantidadde_entrega_fornecedor"))

    try:
        valor_unitario = Decimal(
            request.form.get("valor_unt_entrega_fornecedor", "0").replace(",", ".")
        )
        valor_total = Decimal(
            request.form.get("valor_total_entrrega_fornecedor", "0").replace(",", ".")
        )
    except (InvalidOperation, ValueError):
        raise ValueError("Informe valores monetários válidos.")

    if not item:
        raise ValueError("Informe o nome do item.")

    if not fornecedor_id:
        raise ValueError("Selecione um fornecedor.")

    if quantidade <= 0:
        raise ValueError("A quantidade deve ser maior que zero.")

    if valor_unitario <= 0 or valor_total <= 0:
        raise ValueError("Os valores da entrega devem ser maiores que zero.")

    if not Fornecedor.find_by_id(fornecedor_id):
        raise ValueError("O fornecedor selecionado não existe.")

    return {
        "valor_total_entrrega_fornecedor": valor_total,
        "valor_unt_entrega_fornecedor": valor_unitario,
        "item_entrega_fornecedor": item,
        "quantidadde_entrega_fornecedor": quantidade,
        "observacao_entrega_fornecedor": observacao or None,
        "fornecedor_id": fornecedor_id,
        "status_entrega_fornecedor": 0
    }


@app.route("/entrada", methods=["GET", "POST"])
def entrada():

    if request.method == "POST":
        try:
            dados = get_entrega_fornecedor_form()

            nova_entrega = entrega_fornecedor(**dados)
            nova_entrega.insert()

            flash("Entrega cadastrada com sucesso! Aguarde a confirmação do recebimento.", "success")
            return redirect(url_for("entrada"))

        except ValueError as erro:
            flash(str(erro), "warning")

        except Exception:
            app.logger.exception("Erro ao cadastrar entrega de fornecedor.")
            flash("Não foi possível cadastrar a entrega. Confira os dados informados.", "danger")

    try:
        entregas = entrega_fornecedor.find_all()
        fornecedores = Fornecedor.find_all()
        pedidos = PedidoFornecedor.find_all()

        # Cria um dicionário para encontrar o nome do fornecedor pelo ID.
        fornecedores_por_id = {
            fornecedor["id"]: fornecedor["nome_fornecedor"]
            for fornecedor in fornecedores
        }

        # Recupera a data prevista nos pedidos correspondentes.
        datas_por_entrega = {}

        for pedido in pedidos:
            chave = (
                pedido["fornecedor_id"],
                str(pedido["item_pedido_pedido_fornecedor"]).strip().casefold()
            )

            datas_por_entrega.setdefault(
                chave,
                pedido.get("d_entrega_pedido_fornecedor")
            )

        entregas_tela = []

        for registro in entregas:
            chave = (
                registro["fornecedor_id"],
                str(registro["item_entrega_fornecedor"]).strip().casefold()
            )

            data_prevista = datas_por_entrega.get(chave)

            if hasattr(data_prevista, "strftime"):
                data_prevista = data_prevista.strftime("%d/%m/%Y")
            elif data_prevista:
                data_prevista = str(data_prevista).split(" ")[0]

            entregas_tela.append({
                **registro,
                "fornecedor_nome": fornecedores_por_id.get(
                    registro["fornecedor_id"],
                    "Fornecedor não encontrado"
                ),
                "data_prevista": data_prevista or "Não informada"
            })

        return render_template(
            "entrada.html",
            entregas=entregas_tela,
            fornecedores=fornecedores
        )

    except Exception:
        app.logger.exception("Erro ao carregar a tela de entrada.")
        flash("Não foi possível carregar as entregas.", "danger")

        return render_template(
            "entrada.html",
            entregas=[],
            fornecedores=Fornecedor.find_all()
        )



@app.route("/entrada/<int:indice>/confirmar", methods=["POST"])
def confirmar_entrega(indice):
    try:
        registro = entrega_fornecedor.find_by_id(indice)

        if not registro:
            flash("Entrega não encontrada.", "warning")
            return redirect(url_for("entrada"))

        if int(registro["status_entrega_fornecedor"]) == 1:
            flash("Esta entrega já foi confirmada.", "info")
            return redirect(url_for("entrada"))

        linhas = entrega_fornecedor.update_field(
            indice,
            "status_entrega_fornecedor",
            1
        )

        if linhas == 0:
            flash(
                "Não foi possível alterar o status da entrega.",
                "warning"
            )
            return redirect(url_for("entrada"))

        # O trigger trg_regi registra automaticamente
        # a compra na tabela historico_compra.
        flash(
            "Recebimento confirmado! A compra foi enviada ao histórico.",
            "success"
        )

    except Exception:
        app.logger.exception(
            "Erro ao confirmar entrega %s.",
            indice
        )
        flash(
            "Não foi possível confirmar o recebimento.",
            "danger"
        )

    return redirect(url_for("entrada"))


'''================================== TRATAMENTO DE ERRO - 404====================================='''
@app.errorhandler(404)
def pag_nao_encontrada(error):
    return render_template("404.html"),404


'''===================================== HISTÓRICO DE COMPRA ========================================='''
@app.route("/compras", methods=["GET"])
def rend_hist_compra():
    conexao = Database.connect()
    cursor = conexao.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT hc.id, hc.d_entrega_historico_compra,
                   hc.d_realizacao_historico_compra,
                   ef.quantidadde_entrega_fornecedor,
                   ef.valor_total_entrrega_fornecedor,
                   ef.valor_unt_entrega_fornecedor,
                   ef.status_entrega_fornecedor,
                   ef.item_entrega_fornecedor,
                   ef.observacao_entrega_fornecedor,
                   f.nome_fornecedor,
                   pf.d_entrega_pedido_fornecedor AS prazo_final
            FROM historico_compra hc
            INNER JOIN entrega_fornecedor ef ON ef.id = hc.entrega_fornecedor_id
            LEFT JOIN pedido_fornecedor pf ON pf.id = ef.pedido_fornecedor_id
            INNER JOIN fornecedor f ON f.id = ef.fornecedor_id
            ORDER BY hc.d_entrega_historico_compra DESC, hc.id DESC
        """)
        compras = cursor.fetchall()
        fornecedores = sorted({c["nome_fornecedor"] for c in compras if c.get("nome_fornecedor")})
        return render_template("historico_compra.html", compras=compras, fornecedores=fornecedores)
    finally:
        cursor.close()
        conexao.close()


@app.route ("/vendas", methods=["GET"])
def rend_hist_vendas():
    return render_template("historico_vendas.html", vendas=HistoricoVendas.find_all())
'''================================== PERFIL USUARIO ==============================================='''
@app.route("/perfil", methods = ["GET"])
@login_obrigatorio
def rend_perfil():
    funcionario = Funcionario.find_by_id(session["id"])
    if not funcionario:
        session.clear()
        flash("Usuário da sessão não foi encontrado.", "danger")
        return redirect(url_for("login"))
    return render_template("perfil_usuario.html", funcionario=funcionario)


'''---------PRODUTO--------'''


def get_produto_form():
    # O formulário envia a imagem como arquivo; o banco atual armazena LONGTEXT.
    arquivo = request.files.get("imagem_produto")
    imagem = ""
    if arquivo and arquivo.filename:
        conteudo = arquivo.read()
        imagem = f"data:{arquivo.mimetype};base64," + base64.b64encode(conteudo).decode("ascii")

    return {
        "nome_produto": request.form.get("nomeProduto", "").strip().upper(),
        "dimensoes_produto": request.form.get("dimensoesProduto", "").strip(),
        "imagem_produto": imagem,
        "minimo_produto": to_int(request.form.get("estoqueMinimo", 0)),
        "ativado_produto": 0,
    }

@app.route("/produto", methods=["GET"])
def produto():
    return render_template("cad_produto.html")



'''========================RASTREIO==========================='''
@app.route("/rastreio", methods=["GET"])
def rend_rastreio():
    return render_template("rastreio.html")


@app.route("/api/rastreio/pedido/<int:pedido_id>", methods=["GET"])
def api_rastreio_pedido(pedido_id):
    """Consulta o histórico persistido pelo aplicativo mobile."""
    conexao = Database.connect()
    cursor = conexao.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT pc.id, pc.op_pedido_cliente,
                   DATE_FORMAT(pc.prazo_final_pedido_cliente, '%d/%m/%Y') AS prazo_final,
                   c.nome_cliente
            FROM pedido_cliente pc
            INNER JOIN cliente c ON c.id = pc.cliente_id
            WHERE pc.id = %s LIMIT 1
        """, (pedido_id,))
        pedido = cursor.fetchone()
        if not pedido:
            return jsonify({"message": "Pedido de cliente não encontrado."}), 404

        cursor.execute("""
            SELECT id, etapa_producao, status_producao,
                   DATE_FORMAT(acontecimento_producao, '%d/%m/%Y') AS data_atualizacao,
                   DATE_FORMAT(acontecimento_producao, '%H:%i') AS hora_atualizacao
            FROM producao WHERE pedido_cliente_id = %s
            ORDER BY id DESC LIMIT 1
        """, (pedido_id,))
        atual = cursor.fetchone()

        cursor.execute("""
            SELECT DISTINCT p.nome_produto
            FROM item_pedido ip INNER JOIN produto p ON p.id = ip.produto_id
            WHERE ip.pedido_cliente_id = %s ORDER BY p.nome_produto
        """, (pedido_id,))
        produtos = [r["nome_produto"] for r in cursor.fetchall()]

        producao, timeline = None, []
        if atual:
            producao = {"id": int(atual["id"]), "etapa": atual["etapa_producao"],
                        "statusProducao": int(atual["status_producao"])}
            cursor.execute("""
                SELECT id, etapa_producao, status_producao,
                       DATE_FORMAT(acontecimento_producao, '%d/%m/%Y') AS data_evento,
                       DATE_FORMAT(acontecimento_producao, '%H:%i') AS hora_evento
                FROM historico_producao WHERE producao_id = %s
                ORDER BY acontecimento_producao ASC, id ASC
            """, (atual["id"],))
            timeline = [{"id": int(e["id"]), "etapa": e["etapa_producao"],
                         "status": int(e["status_producao"]), "data": e["data_evento"],
                         "hora": e["hora_evento"]} for e in cursor.fetchall()]
            if not timeline:
                timeline = [{"id": f"atual-{atual['id']}", "etapa": atual["etapa_producao"],
                             "status": int(atual["status_producao"]), "data": atual["data_atualizacao"],
                             "hora": atual["hora_atualizacao"]}]
        return jsonify({
            "pedido": {"id": int(pedido["id"]), "nomeCliente": pedido["nome_cliente"],
                       "prazoFinal": pedido["prazo_final"], "opStatus": int(pedido["op_pedido_cliente"])},
            "producao": producao, "produtos": produtos, "timeline": timeline
        })
    except Exception:
        app.logger.exception("Falha ao consultar rastreio do pedido %s", pedido_id)
        return jsonify({"message": "Não foi possível consultar o rastreio deste pedido."}), 500
    finally:
        cursor.close()
        conexao.close()

# GET/DELETE consultam a tabela produto pelo ID real, não por índice de lista.
@app.route("/produto/<int:indice>", methods=["GET"])
def buscar_produto(indice):
    registro = Produto.find_by_id(indice)
    return (jsonify(registro), 200) if registro else (jsonify({"erro": "Produto não encontrado."}), 404)


@app.route("/produto/<int:indice>", methods=["POST", "DELETE"])
def deletar_produto(indice):
    try:
        removidos = Produto.delete(indice)
        return (jsonify({"mensagem": "Produto removido com sucesso!"}), 200) if removidos else (jsonify({"erro": "Produto não encontrado."}), 404)
    except Exception:
        app.logger.exception("Falha ao excluir produto %s", indice)
        return jsonify({"erro": "Produto possui vínculos ou não pôde ser excluído."}), 409

'''Post Produto'''
@app.route("/produto", methods=["POST"])
def produto_incluir():
    dados = get_produto_form()
    produto = Produto(**dados)
    try:
        if not dados["imagem_produto"]:
            raise ValueError("Selecione uma imagem para o produto.")
        produto.insert()
        flash("Produto cadastrado com sucesso.", "success")
        return redirect(url_for("produto"))
    except Exception as e:
        flash(f"Erro ao cadastrar : {e}", "erro")
        return render_template("cad_produto.html")

@app.route("/produto/<int:indice>", methods=["PUT"])
def atualizar_cadliv(indice):
    dados = request.get_json(silent=True) or {}
    if set(dados) - set(Produto.fields) or not dados:
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = Produto.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Produto não encontrado."}), 404
    atual.update(dados)
    try:
        Produto(**{campo: atual.get(campo) for campo in Produto.fields}).update(indice)
        return jsonify({"mensagem": "Produto atualizado com sucesso."})
    except Exception:
        app.logger.exception("Falha ao atualizar produto %s", indice)
        return jsonify({"erro": "Não foi possível atualizar o produto."}), 500


"""---------CLIENTES-----------"""


@app.route("/cliente")
def cliente():
    return render_template("cad_cliente.html")


def get_cliente_form():
    # Os nomes abaixo correspondem aos atributos reais da tabela cliente.
    return {
        "nome_cliente": request.form.get("nome_cliente", "").strip().upper(),
        # Armazenamos somente dígitos porque o schema reserva 14 caracteres para CNPJ.
        "cnpj_cliente": re.sub(r"\D", "", request.form.get("cnpj_cliente", "")),
        "email_cliente": request.form.get("email_cliente", "").strip().lower(),
        "tel_cliente": re.sub(r"\D", "", request.form.get("tel_cliente", "")),
        "cep_cliente": re.sub(r"\D", "", request.form.get("cep_cliente", "")),
        # Checkbox marcado = inativo (1); desmarcado = ativo (0).
        "ativado_cliente": 1 if request.form.get("ativado_cliente") == "1" else 0,
    }


@app.route("/cliente/pesquisa", methods=["GET"])
def procurar_cliente():
    termo = request.args.get("q", "").strip()
    clientes = Cliente.find_all_cliente(termo or None)
    return render_template("consulta_cliente.html", cliente=clientes, termo=termo)


@app.route("/consulta/cliente", methods=["GET"])
def consulta_cliente():
    clientes = Cliente.find_all_cliente()
    return render_template("consulta_cliente.html", cliente=clientes, termo="")


@app.route("/consulta/funcionario", methods=["GET"])
def consulta_funcionario():
    termo = request.args.get("q", "").strip()
    registros = Funcionario.search(["nome_funcionario", "email_funcionario", "classificacao_funcionario"], termo) if termo else Funcionario.find_all()
    return render_template("consulta_funcionario.html", funcionarios=registros, termo=termo)


@app.route("/consulta/fornecedor", methods=["GET"])
def consulta_fornecedor():
    termo = request.args.get("q", "").strip()
    registros = Fornecedor.search(["nome_fornecedor", "cnpj_fornecedor", "materia_prima_fornecedor"], termo) if termo else Fornecedor.find_all()
    return render_template("consulta_fornecedor.html", fornecedores=registros, termo=termo)


@app.route("/consulta/produtos", methods=["GET"])
def consulta_produtos():
    termo = request.args.get("q", "").strip()
    registros = Produto.search(["nome_produto", "dimensoes_produto"], termo) if termo else Produto.find_all()
    return render_template("consulta_produtos.html", produtos=registros, termo=termo)


@app.route("/cliente/pesquisa/<int:indice>", methods=["POST", "DELETE"])
def deletar_cliente(indice):
    try:
        Cliente.safe_delete_cliente(indice)
        flash("Cliente excluído com sucesso.", "success")
    except ValueError as erro:
        flash(str(erro), "warning")
    except Exception as erro:
        app.logger.exception("Falha ao excluir cliente %s", indice)
        flash("Não foi possível excluir o cliente. Verifique os vínculos e o log.", "danger")
    return redirect(url_for("consulta_cliente"))


@app.route("/cadastro/cliente", methods=["POST"])
def cliente_incluir():
    dados = get_cliente_form()
    try:
        novo_cliente = Cliente(**dados)
        erros = novo_cliente.validate()
        if erros:
            for erro in erros:
                flash(erro, "warning")
            return render_template("cad_cliente.html"), 400
        # O CrudBase obtém o ID AUTO_INCREMENT; não se passa um ID manual.
        novo_cliente.insert()
        flash("Cliente cadastrado com sucesso.", "success")
        return redirect(url_for("cliente"))
    except Exception as erro:
        app.logger.exception("Falha ao cadastrar cliente")
        flash(f"Erro ao cadastrar cliente: {erro}", "danger")
        return render_template("cad_cliente.html"), 400


@app.route("/cliente/<int:indice>/editar", methods=["GET", "POST"])
def editar_cliente(indice):
    registro = Cliente.find_by_id(indice)
    if not registro:
        flash("Cliente não encontrado.", "warning")
        return redirect(url_for("consulta_cliente"))

    if request.method == "POST":
        dados = get_cliente_form()
        try:
            cliente_atualizado = Cliente(**dados)
            erros = cliente_atualizado.validate()
            if erros:
                for erro in erros:
                    flash(erro, "warning")
                registro.update(dados)
                return render_template("cad_cliente.html", cliente_edicao=registro), 400
            cliente_atualizado.update(indice)
            flash("Cliente atualizado com sucesso.", "success")
            return redirect(url_for("consulta_cliente"))
        except Exception as erro:
            app.logger.exception("Falha ao atualizar cliente %s", indice)
            flash(f"Erro ao atualizar cliente: {erro}", "danger")
            registro.update(dados)

    return render_template("cad_cliente.html", cliente_edicao=registro)


@app.route("/cliente/<int:indice>", methods=["PUT"])
def atualizar_cadcli(indice):
    # Endpoint JSON para integrações; formulários HTML usam POST /editar.
    dados = request.get_json(silent=True) or {}
    permitidos = set(Cliente.fields)
    if not dados or set(dados) - permitidos:
        return jsonify({"erro": "Dados ausentes ou campos não permitidos."}), 400
    atual = Cliente.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Cliente não encontrado."}), 404
    atual.update(dados)
    try:
        Cliente(**{campo: atual.get(campo) for campo in Cliente.fields}).update(indice)
        return jsonify({"mensagem": "Cliente atualizado com sucesso."})
    except Exception as erro:
        app.logger.exception("Falha ao atualizar cliente %s", indice)
        return jsonify({"erro": "Falha ao atualizar cliente."}), 500

"""-----------FORNECEDORES-------------"""


def get_fornecedor_form():
    print("request",request.form) 
    return {
        "nome_fornecedor": request.form.get("nome_fornecedor", "").strip() .upper(),
        "cnpj_fornecedor": request.form.get("cnpj_fornecedor","").strip(),
        "email_fornecedor": request.form.get("email_fornecedor","").strip(),
        "tel_fornecedor": request.form.get("tel_fornecedor","").strip(),
        "cep_fornecedor": request.form.get("cep_fornecedor","").strip(),
        # No sistema, 0 representa ativo e 1 inativo (mesma convenção do funcionário).
        "ativado_fornecedor": 0 if request.form.get("ativado_fornecedor") == "1" else 1,
        "materia_prima_fornecedor":request.form.get("materia_prima_fornecedor", "").strip()
    }



'''Get fornecedores'''
@app.route("/fornecedor/<int:indice>", methods=["GET"])
def list_fornecedor(indice):
    registro = Fornecedor.find_by_id(indice)
    return (jsonify(registro), 200) if registro else (jsonify({"erro": "Fornecedor não encontrado."}), 404)

'''Delete Fornecedores'''
@app.route("/fornecedor/<int:indice>", methods=["POST", "DELETE"])
def del_fornecedore(indice):
    try:
        removidos = Fornecedor.safe_delete(indice)
        return (jsonify({"mensagem": "Fornecedor removido com sucesso!"}), 200) if removidos else (jsonify({"erro": "Fornecedor não encontrado."}), 404)
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 409

'''Post Fornecedores'''
@app.route("/fornecedor", methods=["GET"])
def fornecedor():
    return render_template("cad_fornecedor.html")


@app.route("/cadastro/fornecedor", methods=["POST"])

@app.route("/cadastro/fornecedor", methods=["POST"])
def cad_fornecedor():
    try:
        # 1. Recebe os dados enviados pelo formulário
        dados = get_fornecedor_form()

        print("\n========== CADASTRO DE FORNECEDOR ==========")
        print("DADOS RECEBIDOS:", dados)

        # 2. Cria o objeto do fornecedor
        fornecedor = Fornecedor(**dados)

        # 3. Confere os valores armazenados no modelo
        print("\nVALORES DO MODELO:")
        for campo in Fornecedor.fields:
            print(campo, "=", getattr(fornecedor, campo, None))

        # 4. Insere no banco de dados
        novo_id = fornecedor.insert()

        print("\nFORNECEDOR CADASTRADO!")
        print("ID GERADO:", novo_id)
        print("============================================\n")

        flash("Fornecedor cadastrado com sucesso!", "success")
        return redirect(url_for("fornecedor"))

    except Exception as e:
        app.logger.exception("ERRO AO CADASTRAR FORNECEDOR")

        flash(f"Erro ao cadastrar fornecedor: {e}", "danger")
        return redirect(url_for("fornecedor"))



@app.route("/fornecedor/<int:indice>", methods=["PUT"])
def atualizar_forne(indice):
    dados = request.get_json(silent=True) or {}
    if not dados or set(dados) - set(Fornecedor.fields):
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = Fornecedor.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Fornecedor não encontrado."}), 404
    atual.update(dados)
    try:
        Fornecedor(**{campo: atual.get(campo) for campo in Fornecedor.fields}).update(indice)
        return jsonify({"mensagem": "Fornecedor atualizado com sucesso."})
    except Exception:
        app.logger.exception("Falha ao atualizar fornecedor %s", indice)
        return jsonify({"erro": "Não foi possível atualizar o fornecedor."}), 500

"""----------------MATERIA PRIMA--------------------"""

@app.route("/materiais", methods=["GET"])
def materiais():
    return render_template("cad_materiais.html")

@app.route("/materia-prima", methods=["GET"])
def materia_prima():
    return render_template("cad_materiais.html")


def get_materiais_form():
    # Os campos refletem exatamente a tabela materia_prima do SQL enviado.
    return {
        "nome_materia_prima": request.form.get("nome_materia_prima", "").strip().upper(),
        "tipo_materia_prima": request.form.get("tipo_materia_prima", "").strip().casefold(),
        "d_validade_materia_prima": request.form.get("d_validade_materia_prima") or None,
        "estoque_materia_prima": to_int(request.form.get("estoque_materia_prima", 0)),
        "min_estoque_materia_prima": to_int(request.form.get("min_estoque_materia_prima", 0)),
        "d_ult_reposicao_materia_prima": request.form.get("d_ult_reposicao_materia_prima") or None,
        "descricao_materia_prima": request.form.get("descricao_materia_prima", "").strip(),
        "barracao_rua_materia_primacol": request.form.get("barracao_rua_materia_primacol", "").strip(),
        "barracao_andar_materia_prima": request.form.get("barracao_andar_materia_prima", "").strip(),
        "barracao_num_materia_prima": request.form.get("barracao_num_materia_prima", "").strip(),
        # Checkbox marcado = ativo (0); desmarcado = inativo (1).
        "ativado_materia_prima": 0 if request.form.get("ativado_materia_prima") == "1" else 1,
        "pedido_fornecedor_id": to_int(request.form.get("pedido_fornecedor_id", 0)),
    }

'''Get Materiais'''
@app.route("/materiais/<int:indice>", methods=["GET"])
def list_material(indice):
    registro = Materia_prima.find_by_id(indice)
    return (jsonify(registro), 200) if registro else (jsonify({"erro": "Material não encontrado."}), 404)

'''Delete Materiais'''
@app.route("/materiais/<int:indice>", methods = ["DELETE"])
def deletar_materiais(indice):
    try:
        removidos = Materia_prima.delete(indice)
        return (jsonify({"mensagem": "Material removido com sucesso!"}), 200) if removidos else (jsonify({"erro": "Material não encontrado."}), 404)
    except Exception:
        app.logger.exception("Falha ao excluir matéria-prima %s", indice)
        return jsonify({"erro": "Material possui vínculos ou não pôde ser excluído."}), 409

'''Post Materiais'''
@app.route("/materiais", methods=["POST"])
def material_incluir():
    dados = get_materiais_form()
    mp = Materia_prima(**dados)
    try:
        if dados["tipo_materia_prima"] not in {"capa", "miolo", "adereço"}:
            raise ValueError("Selecione um tipo válido: capa, miolo ou adereço.")
        if not dados["pedido_fornecedor_id"]:
            raise ValueError("Selecione um pedido de fornecedor válido.")
        mp.insert()
        flash("Material cadastrado com sucesso.", "success")
        return redirect(url_for("consulta_materia_prima"))
    except Exception as e:
        flash(f"Erro ao cadastrar: {e}", "danger")
    return render_template("cad_materiais.html")

@app.route("/materiais/<int:indice>", methods=["PUT"])
def atualizar_materi(indice):
    dados = request.get_json(silent=True) or {}
    if not dados or set(dados) - set(Materia_prima.fields):
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = Materia_prima.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Matéria-prima não encontrada."}), 404
    if "tipo_materia_prima" in dados and dados["tipo_materia_prima"] not in {"capa", "miolo", "adereço"}:
        return jsonify({"erro": "Tipo de matéria-prima inválido."}), 400
    atual.update(dados)
    try:
        Materia_prima(**{campo: atual.get(campo) for campo in Materia_prima.fields}).update(indice)
        return jsonify({"mensagem": "Matéria-prima atualizada com sucesso."})
    except Exception:
        app.logger.exception("Falha ao atualizar matéria-prima %s", indice)
        return jsonify({"erro": "Não foi possível atualizar a matéria-prima."}), 500

"""----------------PEDIDO CLIENTE--------------------"""


def get_ped_cliente_form():
    return {
        "d_realizacao_pedido_cliente": request.form.get("d_realizacao_pedido_cliente", "").strip() .upper(),
        "quantidade_pedido_cliente": request.form.get("quantidade_pedido_cliente","").strip(),
        "valor_unt_pedido_cliente": request.form.get("valor_unt_pedido_cliente","").strip(),
        "valor_total_pedido_cliente": request.form.get("valor_total_pedido_cliente","").strip(),
        "prazo_final_pedido_cliente": request.form.get("prazo_final_pedido_cliente","").strip(),
        "op_pedido_cliente":  request.form.get("op_pedido_cliente", "0").strip(),
        "funcionario_id": session.get("id"),
        "cliente_id": to_int(request.form.get("cliente_id", 0))
    }

'''Get PEDIDO CLIENTE'''

@app.route("/pedido_cliente", methods=["GET"])
def pedido_clientes():
    termo = request.args.get("q", "").strip()
    pedidos = PedidoCliente.find_all_detalhado()
    if termo:
        pedidos = [p for p in pedidos if termo.casefold() in str(p.get("id")).casefold() or termo.casefold() in str(p.get("nome_cliente", "")).casefold()]
    return render_template("pedido_cliente.html", pedidos=pedidos, clientes=Cliente.find_all(), termo=termo)

'''Delete PEDIDO CLIENTE'''
@app.route("/pedido_cliente/<int:indice>", methods=["POST", "DELETE"])
def deletar_ped_cliente(indice):
    try:
        removidos = PedidoCliente.delete(indice)
        return (jsonify({"mensagem": "Pedido de cliente removido."}), 200) if removidos else (jsonify({"erro": "Pedido não encontrado."}), 404)
    except Exception:
        app.logger.exception("Falha ao excluir pedido de cliente %s", indice)
        return jsonify({"erro": "O pedido possui vínculos ou não pôde ser excluído."}), 409

'''Post PEDIDO CLIENTE'''
@app.route("/pedido_cliente", methods=["POST"])
def pedido_ped_cliente():
    dados = get_ped_cliente_form()
    try:
        ped_cli = PedidoCliente(**dados)
        ped_cli.insert()
        flash("Pedido cadastrado com sucesso.", "success")
        return redirect(url_for("pedido_clientes"))
    except Exception as e:
        flash(f"Erro ao cadastrar pedido: {e}", "danger")
    return render_template("pedido_cliente.html")

'''Put PEDIDO CLIENTE'''
@app.route("/pedido_cliente/<int:indice>", methods=["PUT"])
def atualizar_ped_cliente(indice):
    dados = request.get_json(silent=True) or {}
    if not dados or set(dados) - set(PedidoCliente.fields):
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = PedidoCliente.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Pedido não encontrado."}), 404
    atual.update(dados)
    try:
        PedidoCliente(**{campo: atual.get(campo) for campo in PedidoCliente.fields}).update(indice)
        return jsonify({"mensagem": "Pedido atualizado com sucesso."})
    except Exception:
        app.logger.exception("Falha ao atualizar pedido de cliente %s", indice)
        return jsonify({"erro": "Não foi possível atualizar o pedido."}), 500         
'''Mensagem PEDIDO NÃO ENCONTRADO'''

"""----------------PRODUÇÃO--------------------"""
@app.route("/producao", methods=["GET"])
def producao():
    return render_template("producao.html", producoes=Producao.find_all())


def get_producao_form():
    print("request",request.form) 
    return {
        "etapa_producao": request.form.get("etapa_producao", "").strip() .upper(),
        "status_producao": request.form.get("status_producao","").strip(),
        "valor_unt_pedido_cliente": request.form.get("valor_unt_pedido_cliente","").strip(),
        "valor_total_pedido_cliente": request.form.get("valor_total_pedido_cliente","").strip(),
        "prazo_final_pedido_cliente": request.form.get("prazo_final_pedido_cliente","").strip(),
        "op_pedido_cliente":  request.form.get("op_pedido_cliente","").strip(),
    }

'''Get PRODUÇÃO'''
@app.route("/producao/<int:indice>", methods=["GET"])
def buscar_producao(indice):
    registro = Producao.find_by_id(indice)
    return (jsonify(registro), 200) if registro else (jsonify({"erro": "Produção não encontrada."}), 404)

'''Delete PRODUÇÃO'''
@app.route("/producao/<int:indice>", methods=["POST", "DELETE"])
def deletar_producao(indice):
    try:
        removidos = Producao.delete(indice)
        return (jsonify({"mensagem": "Registro de produção removido."}), 200) if removidos else (jsonify({"erro": "Produção não encontrada."}), 404)
    except Exception:
        app.logger.exception("Falha ao excluir produção %s", indice)
        return jsonify({"erro": "Produção possui vínculos ou não pôde ser excluída."}), 409

'''Post PRODUÇÃO'''
@app.route("/producao", methods=["POST"])
def producao_incluir():
    dados = request.get_json(silent=True) or request.form.to_dict()
    obrigatorios = set(Producao.fields)
    if not obrigatorios.issubset(dados):
        return jsonify({"erro": "Informe etapa, status e os IDs de funcionário, cliente e pedido."}), 400
    try:
        dados["funcionario_id"] = to_int(dados.get("funcionario_id"))
        dados["cliente_id"] = to_int(dados.get("cliente_id"))
        dados["pedido_cliente_id"] = to_int(dados.get("pedido_cliente_id"))
        Producao(**dados).insert()
        return jsonify({"mensagem": "Produção cadastrada com sucesso."}), 201
    except Exception:
        app.logger.exception("Falha ao cadastrar produção")
        return jsonify({"erro": "Não foi possível cadastrar a produção. Confira os IDs relacionados."}), 400

'''Put PRODUÇÃO'''
@app.route("/producao/<int:indice>", methods=["PUT"])
def atualizar_prod(indice):
    dados = request.get_json(silent=True) or {}
    if not dados or set(dados) - set(Producao.fields):
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = Producao.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Produção não encontrada."}), 404
    atual.update(dados)
    try:
        Producao(**{campo: atual.get(campo) for campo in Producao.fields}).update(indice)
        return jsonify({"mensagem": "Produção atualizada com sucesso."})
    except Exception:
        app.logger.exception("Falha ao atualizar produção %s", indice)
        return jsonify({"erro": "Não foi possível atualizar a produção."}), 500

"""----------------PEDIDO FORNECEDOR--------------------"""

def get_ped_fornecedor_form():
    return {
        "d_entrega_pedido_fornecedor": request.form.get("d_entrega_pedido_fornecedor", "").strip(),
        # A coluna possui DEFAULT CURRENT_TIMESTAMP; o modelo define um fallback local.
        "d_realizado_pedido_fornecedor": request.form.get("d_realizado_pedido_fornecedor") or None,
        "quantidade_pedido_fornecedor": to_int(request.form.get("quantidade_pedido_fornecedor", 0)),
        "item_pedido_pedido_fornecedor": request.form.get("item_pedido_pedido_fornecedor", "").strip(),
        "fornecedor_id": to_int(request.form.get("fornecedor_id", 0)),
        "funcionario_id": session.get("id"),
    }

'''Get PEDIDO FORNECEDOR'''

@app.route("/pedido_fornecedor", methods=["GET"])
def pedido_fornecedor():
    termo = request.args.get("q", "").strip()
    pedidos = PedidoFornecedor.find_all()
    fornecedores = Fornecedor.find_all()
    nomes = {f["id"]: f["nome_fornecedor"] for f in fornecedores}
    for pedido in pedidos:
        pedido["nome_fornecedor"] = nomes.get(pedido["fornecedor_id"])
    if termo:
        pedidos = [p for p in pedidos if termo.casefold() in str(p.get("id")).casefold() or termo.casefold() in str(p.get("nome_fornecedor", "")).casefold()]
    return render_template("pedido_fornecedor.html", pedidos=pedidos, fornecedores=fornecedores, termo=termo)

'''Delete PEDIDO FORNECEDOR'''
@app.route("/pedido_fornecedor/<int:indice>", methods=["POST", "DELETE"])
def del_ped_fornecedores(indice):
    try:
        removidos = PedidoFornecedor.delete(indice)
        return (jsonify({"mensagem": "Pedido de fornecedor excluído."}), 200) if removidos else (jsonify({"erro": "Pedido não encontrado."}), 404)
    except Exception:
        app.logger.exception("Falha ao excluir pedido de fornecedor %s", indice)
        return jsonify({"erro": "Pedido possui matérias-primas vinculadas ou não pôde ser excluído."}), 409

'''Post PEDIDO FORNECEDOR'''
@app.route("/p_fornecedor", methods=["POST"])
def cad_ped_fornecedor():
    dados = get_ped_fornecedor_form()
    try:
        if not dados["fornecedor_id"] or not dados["funcionario_id"]:
            raise ValueError("Selecione um fornecedor e entre com um funcionário autenticado.")
        ped_forn = PedidoFornecedor(**dados)
        ped_forn.insert()
        flash("Pedido cadastrado com sucesso.", "success")
        return redirect(url_for("pedido_fornecedor"))
    except Exception as e:
        flash(f"Erro ao cadastrar pedido: {e}", "danger")
    return render_template("pedido_fornecedor.html", pedidos=PedidoFornecedor.find_all(), fornecedores=Fornecedor.find_all(), termo="")

'''Put PEDIDO FORNECEDOR'''
@app.route("/pedido_fornecedor/<int:indice>", methods=["PUT"])
def atualizar_ped_fornecedor(indice):
    dados = request.get_json()
    if validar_put(dados) !=None:
        atualizar_pedido_fornecedor(indice, dados, ped_fornecedor)
        return jsonify({"mensagem": "Livro atualizado com sucesso!"})
    return jsonify ({"erro": "Livro não encontrado"}), 404

print(pedido_fornecedor)

"""----------------FUNCIONÁRIOS--------------------"""


def get_funcionario_form():
    # Nomes alinhados às colunas obrigatórias da tabela funcionario.
    return {
        "nome_funcionario": request.form.get("nome_funcionario", "").strip().upper(),
        "tel_funcionario": request.form.get("tel_funcionario", request.form.get("telefone_funcionario", "")).strip(),
        "email_funcionario": request.form.get("email_funcionario", "").strip().lower(),
        "cpf_funcionario": request.form.get("cpf_funcionario", "").strip(),
        "classificacao_funcionario": request.form.get("classificacao_funcionario", request.form.get("cargo_funcionario", "")).strip(),
        "cep_funcionario": request.form.get("cep_funcionario", "").strip(),
        "foto_nome": request.form.get("foto_nome", "").strip(),
        "foto_localizacao": request.form.get("foto_localizacao", "").strip(),
        "foto_blob": request.form.get("foto_blob", "") or b"",
        "num_clt_funcionario": request.form.get("num_clt_funcionario", "").strip(),
        "senha_funcionario": request.form.get("senha_funcionario", ""),
        "ativado_funcionario": 0,
    }
#>>>>>>>>>>pra renderizar a tela<<<<<<<<<<<
@app.route("/funcionario" , methods=["GET"])
def funcionario():
    return render_template("cad_funcionario.html", )

@app.route("/funcionario/<int:indice>", methods=["GET"])
def buscar_funcionario(indice):
    registro = Funcionario.find_by_id(indice)
    return (jsonify(registro), 200) if registro else (jsonify({"erro": "Funcionário não encontrado."}), 404)


@app.route("/funcionario/<int:indice>", methods=["POST", "DELETE"])
def deletar_funcionarios(indice):
    try:
        removidos = Funcionario.safe_delete(indice)
        return (jsonify({"mensagem": "Funcionário removido com sucesso."}), 200) if removidos else (jsonify({"erro": "Funcionário não encontrado."}), 404)
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 409

'''Post Funcionários'''
@app.route("/funcionario", methods=["POST"])
def funcionario_incluir():
    dados = get_funcionario_form()
    try:
        Funcionario.inserir(dados)
        flash("Novo funcionário cadastrado com sucesso.", "success")
        return redirect(url_for("funcionario"))
    except Exception as e:
        flash(f"Erro ao cadastrar : {e}", "danger")
    return render_template("cad_funcionario.html")


@app.route("/funcionario/<int:indice>", methods=["PUT"])
def atualizar_func(indice):
    dados = request.get_json(silent=True) or {}
    if not dados or set(dados) - set(Funcionario.fields):
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = Funcionario.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Funcionário não encontrado."}), 404
    atual.update(dados)
    if dados.get("senha_funcionario"):
        atual["senha_funcionario"] = gerar_hash_senha(dados["senha_funcionario"])
    try:
        Funcionario(**{campo: atual.get(campo) for campo in Funcionario.fields}).update(indice)
        return jsonify({"mensagem": "Funcionário atualizado com sucesso."})
    except Exception:
        app.logger.exception("Falha ao atualizar funcionário %s", indice)
        return jsonify({"erro": "Não foi possível atualizar o funcionário."}), 500

# Itens de pedido: operações persistidas no MySQL.
@app.route("/itempedido", methods=["GET"])
def ites_pedido_get():
    return jsonify(Item_pedido.find_all())


@app.route("/itempedido/<int:indice>", methods=["GET"])
def itens_pedido(indice):
    registro = Item_pedido.find_by_id(indice)
    if registro :
        return (jsonify(registro), 200) 
    return(jsonify({"erro": "Item não encontrado."}), 404)


@app.route("/itempedido/<int:indice>", methods=["POST", "DELETE"])
def deletar_item_pedido(indice):
    try:
        removidos = Item_pedido.delete(indice)
        return (jsonify({"mensagem": "Item removido."}), 200) if removidos else (jsonify({"erro": "Item não encontrado."}), 404)
    except Exception:
        app.logger.exception("Falha ao excluir item de pedido %s", indice)
        return jsonify({"erro": "Item possui vínculos ou não pôde ser excluído."}), 409


@app.route("/itempedido", methods=["POST"])
def Item_incluir():
    dados = request.get_json(silent=True) or request.form.to_dict()
    try:
        dados["produto_id"] = to_int(dados.get("produto_id"))
        dados["pedido_cliente_id"] = to_int(dados.get("pedido_cliente_id"))
        Item_pedido(**dados).insert()
        return jsonify({"mensagem": "Item vinculado ao pedido com sucesso."}), 201
    except Exception:
        app.logger.exception("Falha ao inserir item de pedido")
        return jsonify({"erro": "Informe um produto e um pedido de cliente existentes."}), 400


@app.route("/item_pedido/<int:indice>", methods=["PUT"])
def atualizar_tabela_itempedido(indice):
    dados = request.get_json(silent=True) or {}
    if not dados or set(dados) - set(Item_pedido.fields):
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = Item_pedido.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Item não encontrado."}), 404
    atual.update(dados)
    try:
        Item_pedido(**{campo: atual.get(campo) for campo in Item_pedido.fields}).update(indice)
        return jsonify({"mensagem": "Item atualizado."})
    except Exception:
        app.logger.exception("Falha ao atualizar item %s", indice)
        return jsonify({"erro": "Não foi possível atualizar o item."}), 500


# Composição de produto (matéria-prima utilizada).
@app.route("/oque_vai", methods=["GET"])
def oque_vai():
    return jsonify(Oque_vai.find_all())


@app.route("/oqvai/<int:indice>", methods=["GET"])
def o_q_vai(indice):
    registro = Oque_vai.find_by_id(indice)
    return (jsonify(registro), 200) if registro else (jsonify({"erro": "Composição não encontrada."}), 404)


@app.route("/oque_vai/<int:indice>", methods=["POST", "DELETE"])
def deletar_oque_vai(indice):
    try:
        removidos = Oque_vai.delete(indice)
        return (jsonify({"mensagem": "Composição removida."}), 200) if removidos else (jsonify({"erro": "Composição não encontrada."}), 404)
    except Exception:
        app.logger.exception("Falha ao excluir composição %s", indice)
        return jsonify({"erro": "Composição possui vínculos ou não pôde ser excluída."}), 409


@app.route("/oque_vai", methods=["POST"])
def oque_vai_incluir():
    dados = request.get_json(silent=True) or request.form.to_dict()
    try:
        dados["materia_prima_id"] = to_int(dados.get("materia_prima_id"))
        dados["produto_id"] = to_int(dados.get("produto_id"))
        Oque_vai(**dados).insert()
        return jsonify({"mensagem": "Matéria-prima vinculada ao produto."}), 201
    except Exception:
        app.logger.exception("Falha ao inserir composição de produto")
        return jsonify({"erro": "Informe uma matéria-prima e um produto existentes."}), 400


@app.route("/oque_vai/<int:indice>", methods=["PUT"])
def atualizar_tabela_oquevai(indice):
    dados = request.get_json(silent=True) or {}
    if not dados or set(dados) - set(Oque_vai.fields):
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = Oque_vai.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Composição não encontrada."}), 404
    atual.update(dados)
    try:
        Oque_vai(**{campo: atual.get(campo) for campo in Oque_vai.fields}).update(indice)
        return jsonify({"mensagem": "Composição atualizada."})
    except Exception:
        app.logger.exception("Falha ao atualizar composição %s", indice)
        return jsonify({"erro": "Não foi possível atualizar a composição."}), 500

# Não existe tabela pagamento no schema recebido; não fingimos que a operação foi salva.
@app.route("/pagamento", methods=["GET", "POST"])
@app.route("/pagamento/<int:indice>", methods=["GET", "PUT", "DELETE"])
def pagamento_indisponivel(indice=None):
    return jsonify({
        "erro": "Módulo de pagamentos ainda não implementado no banco.",
        "motivo": "O schema hefesto não possui tabela pagamento. Defina os campos e vínculos antes de persistir."
    }), 501


# Estoque final: o ID do registro é próprio; a FK de produção é producao_id.
@app.route("/estoque/final", methods=["GET"])
def final_estoque():
    return jsonify(EstoqueFinal.find_all())


@app.route("/estoque/final/<int:indice>", methods=["DELETE", "POST"])
def deletar_estoque_final(indice):
    try:
        removidos = EstoqueFinal.delete(indice)
        return (jsonify({"mensagem": "Item removido do estoque final."}), 200) if removidos else (jsonify({"erro": "Item não encontrado."}), 404)
    except Exception:
        app.logger.exception("Falha ao excluir estoque final %s", indice)
        return jsonify({"erro": "Registro possui vínculos ou não pôde ser excluído."}), 409


@app.route("/estoque/final", methods=["POST"])
def estoque_final():
    dados = request.get_json(silent=True) or request.form.to_dict()
    try:
        dados["producao_id"] = to_int(dados.get("producao_id"))
        EstoqueFinal(**dados).insert()
        return jsonify({"mensagem": "Item adicionado ao estoque final."}), 201
    except Exception:
        app.logger.exception("Falha ao inserir estoque final")
        return jsonify({"erro": "Informe uma produção existente e a localização do barracão."}), 400


@app.route("/estoque/final/<int:indice>", methods=["PUT"])
def atualizar_estqfim(indice):
    dados = request.get_json(silent=True) or {}
    if not dados or set(dados) - set(EstoqueFinal.fields):
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = EstoqueFinal.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Registro não encontrado."}), 404
    atual.update(dados)
    try:
        EstoqueFinal(**{campo: atual.get(campo) for campo in EstoqueFinal.fields}).update(indice)
        return jsonify({"mensagem": "Estoque final atualizado."})
    except Exception:
        app.logger.exception("Falha ao atualizar estoque final %s", indice)
        return jsonify({"erro": "Não foi possível atualizar o estoque final."}), 500


# Histórico de compra: a tabela exige referência a uma entrega de fornecedor.
@app.route("/histcompra", methods=["GET"])
def hist_compra():
    return jsonify(historico_compra.find_all())


@app.route("/histcompra/<int:indice>", methods=["GET"])
def compras(indice):
    registro = historico_compra.find_by_id(indice)
    return (
        (jsonify(registro), 200)
        if registro
        else (jsonify({"erro": "Histórico de compra não encontrado."}), 404)
    )


@app.route("/histcompra", methods=["POST"])
def hitorico_comprar():
    dados = request.get_json(silent=True) or request.form.to_dict()
    try:
        historico_compra(**dados).insert()
        return jsonify({"mensagem": "Histórico de compra registrado."}), 201
    except Exception:
        app.logger.exception("Falha ao registrar histórico de compra")
        return jsonify({"erro": "Informe datas válidas e uma entrega de fornecedor existente."}), 400


@app.route("/histcompra/<int:indice>", methods=["PUT"])
def att_hist(indice):
    dados = request.get_json(silent=True) or {}
    if not dados or set(dados) - set(historico_compra.fields):
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = historico_compra.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Histórico de compra não encontrado."}), 404
    atual.update(dados)
    try:
        historico_compra(**{campo: atual.get(campo) for campo in historico_compra.fields}).update(indice)
        return jsonify({"mensagem": "Histórico de compra atualizado."})
    except Exception:
        app.logger.exception("Falha ao atualizar histórico de compra %s", indice)
        return jsonify({"erro": "Não foi possível atualizar o histórico."}), 500


@app.route("/histcompra/<int:indice>", methods=["DELETE"])
def del_compra(indice):
    removidos = historico_compra.delete(indice)
    return (jsonify({"mensagem": "Histórico de compra excluído."}), 200) if removidos else (jsonify({"erro": "Histórico não encontrado."}), 404)


# Histórico de vendas: vincula um pedido de cliente e um item do estoque final.
@app.route("/histvenda", methods=["GET"])
def hist_venda():
    return jsonify(HistoricoVendas.find_all())


@app.route("/histvenda/<int:indice>", methods=["GET"])
def ver_venda(indice):
    registro = HistoricoVendas.find_by_id(indice)
    return (jsonify(registro), 200) if registro else (jsonify({"erro": "Histórico de venda não encontrado."}), 404)


@app.route("/histvenda", methods=["POST"])
def ins_venda():
    dados = request.get_json(silent=True) or request.form.to_dict()
    try:
        HistoricoVendas(**dados).insert()
        return jsonify({"mensagem": "Histórico de venda registrado."}), 201
    except Exception:
        app.logger.exception("Falha ao registrar histórico de venda")
        return jsonify({"erro": "Confira as datas, valores e IDs de pedido/estoque informados."}), 400


@app.route("/histvenda/<int:indice>", methods=["PUT"])
def att_venda(indice):
    dados = request.get_json(silent=True) or {}
    if not dados or set(dados) - set(HistoricoVendas.fields):
        return jsonify({"erro": "Dados ausentes ou campos inválidos."}), 400
    atual = HistoricoVendas.find_by_id(indice)
    if not atual:
        return jsonify({"erro": "Histórico de venda não encontrado."}), 404
    atual.update(dados)
    try:
        HistoricoVendas(**{campo: atual.get(campo) for campo in HistoricoVendas.fields}).update(indice)
        return jsonify({"mensagem": "Histórico de venda atualizado."})
    except Exception:
        app.logger.exception("Falha ao atualizar histórico de venda %s", indice)
        return jsonify({"erro": "Não foi possível atualizar o histórico."}), 500


@app.route("/histvenda/<int:indice>", methods=["DELETE"])
def del_venda(indice):
    removidos = HistoricoVendas.delete(indice)
    return (jsonify({"mensagem": "Histórico de venda excluído."}), 200) if removidos else (jsonify({"erro": "Histórico não encontrado."}), 404)




'''========================== ENVIOS ===================================='''

#GET ENVIOS 

@app.route("/envios", methods=["GET"])
def rend_envio():
    conexao = Database.connect()
    cursor = conexao.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT hv.id, hv.d_entrega_historico_vendas,
                   hv.quantidade_historico_vendas, hv.prazo_final_historico_vendas,
                   pc.id AS pedido_id, c.nome_cliente, c.cep_cliente,
                   p.nome_produto,
                   CASE WHEN pc.op_pedido_cliente = 2 THEN 'Concluído' ELSE 'Pendente' END AS status_envio
            FROM historico_vendas hv
            INNER JOIN pedido_cliente pc ON pc.id = hv.pedido_cliente_id
            INNER JOIN cliente c ON c.id = pc.cliente_id
            LEFT JOIN item_pedido ip ON ip.pedido_cliente_id = pc.id
            LEFT JOIN produto p ON p.id = ip.produto_id
            ORDER BY hv.d_entrega_historico_vendas DESC
        """)
        envios = cursor.fetchall()
        hoje = date.today()
        total_mes = sum(1 for e in envios if getattr(e["d_entrega_historico_vendas"], "month", hoje.month) == hoje.month and getattr(e["d_entrega_historico_vendas"], "year", hoje.year) == hoje.year)
        total_dia = sum(1 for e in envios if e["d_entrega_historico_vendas"] == hoje)
        return render_template("envios.html", envios=envios, total_mes=total_mes, total_dia=total_dia)
    finally:
        cursor.close()
        conexao.close()
    return render_template("envios.html")

'''========================= RASTREIO ========================================'''

@app.route('/rastreio')
def rastreio():
    return render_template('rastreio.html')


'''============================ ENVIOS DO DIA========================================'''
@app.route("/envio/envioDiario", methods= ["GET"])
def rend_envd():
   hoje = date.today()
   conexao = Database.connect()
   cursor = conexao.cursor(dictionary=True)
   try:
       cursor.execute("""
           SELECT hv.id, hv.d_entrega_historico_vendas,
                  hv.quantidade_historico_vendas,
                  pc.id AS pedido_id, c.nome_cliente, c.cep_cliente,
                  p.nome_produto,
                  CASE WHEN pc.op_pedido_cliente = 2 THEN 'CONCLUÍDO' ELSE 'PENDENTE' END AS status_envio
           FROM historico_vendas hv
           INNER JOIN pedido_cliente pc ON pc.id = hv.pedido_cliente_id
           INNER JOIN cliente c ON c.id = pc.cliente_id
           LEFT JOIN item_pedido ip ON ip.pedido_cliente_id = pc.id
           LEFT JOIN produto p ON p.id = ip.produto_id
           WHERE hv.d_entrega_historico_vendas = %s
           ORDER BY hv.id ASC
       """, (hoje,))
       envios = cursor.fetchall()
       return render_template("envios_do_dia.html", envios=envios)
   finally:
       cursor.close()
       conexao.close()


'''============================== MOVIMENTAÇÕES  ====================================='''

@app.route("/movimentacao", methods = ["GET"])
def rend_movimentacao():
        return render_template("movimentacoes.html")


'''============================= LOGOUT ========================================'''


@app.route("/logout")
def logout():
    session.clear()
    flash("Você saiu do sistema.", "info")
    return redirect(url_for("login"))


'''===================REDEFINIR SENHA==================='''
@app.route("/senha", methods=["GET", "POST"])
def nova_senha():
    if request.method == "POST":
        nova = request.form.get("nova_senha", "")
        confirmacao = request.form.get("confirmar_senha", "")

        if len(nova) < 6:
            flash("A nova senha deve ter pelo menos 6 caracteres.", "warning")
            return render_template("redef.html")
        if nova != confirmacao:
            flash("A confirmação da senha não corresponde.", "warning")
            return render_template("redef.html")

        usuario_id = session.get("id") or session.get("senha_reset_usuario_id")
        if not usuario_id:
            flash("Identifique o usuário pelo e-mail antes de redefinir a senha.", "warning")
            return render_template("redef.html")

        usuario = Funcionario.find_by_id(usuario_id)
        if not usuario:
            session.pop("senha_reset_usuario_id", None)
            flash("Usuário não encontrado.", "danger")
            return render_template("redef.html")

        Funcionario.update_field(usuario_id, "senha_funcionario", gerar_hash_senha(nova))
        session.pop("senha_reset_usuario_id", None)
        flash("Senha alterada com sucesso.", "success")
        return redirect(url_for("login" if "id" not in session else "rend_perfil"))

    email = request.args.get("email") or request.form.get("email_funcionario")
    if "id" not in session and email:
        conexao = Database.connect()
        cursor = conexao.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id FROM funcionario WHERE email_funcionario = %s AND ativado_funcionario = 0", (email.strip().lower(),))
            usuario = cursor.fetchone()
            if usuario:
                session["senha_reset_usuario_id"] = usuario["id"]
            else:
                flash("Nenhum usuário ativo encontrado com este e-mail.", "warning")
        finally:
            cursor.close()
            conexao.close()

    return render_template("redef.html")

@app.route("/consulta/materia-prima", methods=["GET"])
def consulta_materia_prima():
    termo = request.args.get("q", "").strip()
    conexao = Database.connect()
    cursor = conexao.cursor(dictionary=True)
    try:
        sql = """
            SELECT mp.*, f.nome_fornecedor AS nome_fornecedor
            FROM materia_prima mp
            LEFT JOIN pedido_fornecedor pf ON pf.id = mp.pedido_fornecedor_id
            LEFT JOIN fornecedor f ON f.id = pf.fornecedor_id
        """
        parametros = ()
        if termo:
            sql += """ WHERE mp.nome_materia_prima LIKE %s
                       OR mp.descricao_materia_prima LIKE %s
                       OR f.nome_fornecedor LIKE %s
                       OR CAST(mp.id AS CHAR) LIKE %s """
            busca = f"%{termo}%"
            parametros = (busca, busca, busca, busca)
        sql += " ORDER BY mp.id DESC"
        cursor.execute(sql, parametros)
        return render_template("materia_prima.html", materiais=cursor.fetchall(), termo=termo)
    finally:
        cursor.close()
        conexao.close()

if __name__ == "__main__":
    # Debug só deve ser ativado explicitamente no ambiente de desenvolvimento.
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")