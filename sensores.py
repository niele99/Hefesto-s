
# models/sensores.py
from crud.crudBase import CrudBase
from core.database import Database
from core.validator import Validar
import re
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from threading import RLock
import math


class Sensor(ABC):
    """
    Classe abstrata principal dos sensores IoT.

    Todas as classes de sensores herdarão seus atributos
    e métodos comuns.
    """

    def __init__(self, identificador, nome, unidade):
        self._identificador = identificador
        self._nome = nome
        self._unidade = unidade
        self._valor = None
        self._status = "Inativo"
        self._ultima_leitura = None
        self._dispositivo = None
        self._lock = RLock()

#OBRIGATÓRIO
    @property
    def identificador(self):
        return self._identificador

    @property
    def nome(self):
        return self._nome

    @property
    def valor(self):
        with self._lock:
            return self._valor

    @property
    def status(self):
        with self._lock:
            return self._status

    def validar_valor(self, valor):
        """Validação comum a todos os sensores."""
        try:
            numero = float(valor)
            return math.isfinite(numero)
        except (TypeError, ValueError):
            return False

    def atualizar_leitura(self, valor, dispositivo=None,
                          timestamp=None):
        """
        Recebe uma medição e atualiza o estado do sensor.
        O valor é validado pela classe específica.
        """

        if not self.validar_valor(valor):
            raise ValueError(
                f"Valor inválido para o sensor {self.nome}."
            )

        numero = float(valor)

        with self._lock:
            self._valor = numero
            self._dispositivo = dispositivo
            self._ultima_leitura = (
                timestamp or datetime.now(timezone.utc)
            )
            self._status = self.obter_status_leitura(numero)

        return self.ler_dados()

#VARIÁVEL        

    @abstractmethod
    def obter_status_leitura(self, valor):
        """Cada sensor implementará suas próprias condições."""
        pass

    @abstractmethod
    def ler_dados(self):
        """Retorna os dados específicos do sensor."""
        pass

    def obter_dados(self):
        """Retorna os dados comuns para o dashboard."""

        with self._lock:
            return {
                "id": self._identificador,
                "nome": self._nome,
                "valor": self._valor,
                "unidade": self._unidade,
                "status": self._status,
                "ultima_leitura": (
                    self._ultima_leitura.isoformat()
                    if self._ultima_leitura else None
                ),
                "dispositivo": self._dispositivo
            }

# --------------------------------
#   TEMPERATURA
#---------------------------------
class SensorTemperatura(Sensor):
    """Sensor responsável por monitorar a temperatura."""

    def __init__(self, identificador="TEMP001",
                 minimo=10, maximo=35):
        super().__init__(
            identificador,
            "Temperatura",
            "°C"
        )
        self.minimo = minimo
        self.maximo = maximo

    def obter_status_leitura(self, valor):
        if valor < self.minimo or valor > self.maximo:
            return "Alerta"
        return "Normal"

    def ler_dados(self):
        dados = self.obter_dados()
        dados["minimo"] = self.minimo
        dados["maximo"] = self.maximo
        dados["mensagem"] = (
            "Temperatura fora da faixa."
            if dados["status"] == "Alerta"
            else "Temperatura adequada."
            if dados["valor"] is not None
            else "Aguardando leitura."
        )
        return dados

# --------------------------------
#   UMIDADE
#---------------------------------



class SensorUmidade(Sensor):
    """Sensor responsável por monitorar a umidade relativa."""

    def __init__(self, identificador="UMI001",
                 minimo=30, maximo=70):
        super().__init__(
            identificador,
            "Umidade",
            "%"
        )
        self.minimo = minimo
        self.maximo = maximo

    def validar_valor(self, valor):
        return (
            super().validar_valor(valor)
            and 0 <= float(valor) <= 100
        )

    def obter_status_leitura(self, valor):
        if valor < self.minimo or valor > self.maximo:
            return "Alerta"
        return "Normal"

    def ler_dados(self):
        dados = self.obter_dados()
        dados["minimo"] = self.minimo
        dados["maximo"] = self.maximo
        dados["mensagem"] = (
            "Umidade fora da faixa."
            if dados["status"] == "Alerta"
            else "Umidade adequada."
            if dados["valor"] is not None
            else "Aguardando leitura."
        )
        return dados

# --------------------------------
#   ULTRASSÔNICO
#---------------------------------

class SensorProximidade(Sensor):
    """Sensor responsável por medir a distância de objetos."""

    def __init__(self, identificador="PROX001",
                 distancia_alerta=20):
        super().__init__(
            identificador,
            "Proximidade",
            "cm"
        )
        self.distancia_alerta = distancia_alerta

    def validar_valor(self, valor):
        return (
            super().validar_valor(valor)
            and float(valor) >= 0
        )

    def obter_status_leitura(self, valor):
        if valor <= self.distancia_alerta:
            return "Alerta"
        return "Normal"

    def ler_dados(self):
        dados = self.obter_dados()
        dados["distancia_alerta"] = self.distancia_alerta
        dados["mensagem"] = (
            "Objeto próximo!"
            if dados["status"] == "Alerta"
            else "Área livre."
            if dados["valor"] is not None
            else "Aguardando leitura."
        )
        return dados
# --------------------------------
#   GERENCIADOR
#---------------------------------

class GerenciadorSensores:
    """
    Centraliza os sensores do Hefesto's Stock.
    Permite localizar, atualizar e consultar todos.
    """

    def __init__(self):
        self._sensores = {
            "temperatura": SensorTemperatura(),
            "umidade": SensorUmidade(),
            "proximidade": SensorProximidade()
        }

    def obter_sensor(self, tipo):
        sensor = self._sensores.get(tipo.lower())

        if sensor is None:
            raise ValueError(
                f"Sensor não encontrado: {tipo}"
            )

        return sensor

    def atualizar_sensor(self, tipo, valor,
                         dispositivo=None, timestamp=None):
        sensor = self.obter_sensor(tipo)

        return sensor.atualizar_leitura(
            valor,
            dispositivo,
            timestamp
        )

    def obter_todos(self):
        return {
            tipo: sensor.ler_dados()
            for tipo, sensor in self._sensores.items()
        }

    def obter_alertas(self):
        return {
            tipo: sensor.ler_dados()
            for tipo, sensor in self._sensores.items()
            if sensor.status == "Alerta"
        }