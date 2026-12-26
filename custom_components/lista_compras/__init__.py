"""Integração com o app Lista de compras."""

from __future__ import annotations

from pathlib import Path

from aiohttp import web
from homeassistant.components import webhook
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_URL, CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .api import ClienteLista
from .const import (
    CARTAO_ARQUIVO,
    CARTAO_URL,
    CONF_CHAVE,
    DOMAIN,
    EVENTO_COMPRA_FINALIZADA,
    EVENTO_COMPRA_REGISTRADA,
    PLATFORMS,
)
from .coordinator import ListaConfigEntry, ListaCoordinator
from .services import registrar_acoes
from .websocket import registrar_comandos

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

EVENTOS = {
    "compra_finalizada": (EVENTO_COMPRA_FINALIZADA, "compra"),
    "compra_registrada": (EVENTO_COMPRA_REGISTRADA, "item"),
}


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registra ações, comandos da tela e o cartão, que valem para qualquer configuração."""
    registrar_acoes(hass)
    registrar_comandos(hass)
    arquivo = Path(__file__).parent / "frontend" / CARTAO_ARQUIVO
    await hass.http.async_register_static_paths([StaticPathConfig(CARTAO_URL, str(arquivo), True)])
    # A versão no endereço faz o celular buscar o cartão novo depois de uma atualização.
    versao = (await async_get_integration(hass, DOMAIN)).version
    add_extra_js_url(hass, f"{CARTAO_URL}?v={versao}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ListaConfigEntry) -> bool:
    """Conecta ao app e passa a receber os avisos dele."""
    cliente = ClienteLista(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_CHAVE])
    coordinator = entry.runtime_data = ListaCoordinator(hass, entry, cliente)
    await coordinator.async_config_entry_first_refresh()

    async def receber_aviso(hass: HomeAssistant, webhook_id: str, request: web.Request) -> web.Response:
        try:
            aviso = await request.json()
            evento = aviso["evento"]
        except ValueError, KeyError, TypeError:
            return web.Response(status=400)
        coordinator.avisado()
        if evento in EVENTOS:
            nome, campo = EVENTOS[evento]
            dados = aviso.get(campo)
            if isinstance(dados, dict):
                hass.bus.async_fire(nome, {"lista_id": aviso.get("lista_id"), **dados})
        return web.Response(status=200)

    webhook.async_register(
        hass,
        DOMAIN,
        "Lista de compras",
        entry.data[CONF_WEBHOOK_ID],
        receber_aviso,
        local_only=True,
        allowed_methods=["POST"],
    )
    entry.async_on_unload(lambda: webhook.async_unregister(hass, entry.data[CONF_WEBHOOK_ID]))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ListaConfigEntry) -> bool:
    """Desliga a integração."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ListaConfigEntry) -> None:
    """Apaga o que foi guardado no HA. Os dados do app não são tocados."""
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
