"""Constantes da integração Lista de compras."""

from datetime import timedelta
import logging

from homeassistant.const import Platform

DOMAIN = "lista_compras"
LOGGER = logging.getLogger(__package__)
PLATFORMS = [Platform.SENSOR, Platform.TODO]

CONF_CHAVE = "chave"
URL_PADRAO = "http://127.0.0.1:3010"

# Os avisos do app trazem as mudanças na hora; a consulta periódica cobre um aviso perdido.
INTERVALO = timedelta(minutes=5)
# Junta avisos seguidos (vários itens de uma vez) em uma consulta só.
ESPERA_AVISO = 0.3

UNIDADES = ["un", "kg", "L", "pct", "cx", "dz"]

# Eventos do barramento do HA, para automações.
EVENTO_COMPRA_FINALIZADA = f"{DOMAIN}_compra_finalizada"
EVENTO_COMPRA_REGISTRADA = f"{DOMAIN}_compra_registrada"

CARTAO_ARQUIVO = "lista-compras-card.js"
CARTAO_URL = f"/{DOMAIN}/{CARTAO_ARQUIVO}"
