"""Comandos que o cartão usa: acompanhar uma lista e buscar sugestões enquanto se digita."""

from __future__ import annotations

from typing import Any

from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import config_validation as cv
import voluptuous as vol

from .const import DOMAIN
from .permissoes import id_da_lista, obter_coordinator


@callback
def registrar_comandos(hass: HomeAssistant) -> None:
    """Registra os comandos."""
    websocket_api.async_register_command(hass, assinar)
    websocket_api.async_register_command(hass, sugestoes)


def _exigir_leitura(connection: websocket_api.ActiveConnection, entity_id: str) -> None:
    if not connection.user.permissions.check_entity(entity_id, POLICY_READ):
        raise Unauthorized(entity_id=entity_id, permission=POLICY_READ)


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/assinar", vol.Required("entity_id"): cv.entity_domain("todo")}
)
@callback
def assinar(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Envia os itens agora e a cada mudança, com quantidade, unidade e marca separadas."""
    _exigir_leitura(connection, msg["entity_id"])
    coordinator = obter_coordinator(hass)
    lista_id = id_da_lista(hass, coordinator, msg["entity_id"])
    ultimo: list[dict[str, Any]] | None = None

    @callback
    def enviar() -> None:
        nonlocal ultimo
        itens = [
            {
                "uid": str(i["id"]),
                "produto": i["produto"],
                "marca": i["marca"],
                "quantidade": i["quantidade"],
                "unidade": i["unidade"],
                "criado_por": i["criado_por"],
                "concluido": i["concluido"],
                "comprado": i["situacao"] == "comprado",
            }
            for i in coordinator.itens(lista_id)
        ]
        if itens != ultimo:
            ultimo = itens
            connection.send_event(msg["id"], {"itens": itens})

    connection.subscriptions[msg["id"]] = coordinator.async_add_listener(enviar)
    connection.send_result(msg["id"])
    enviar()


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/sugestoes",
        vol.Required("termo"): vol.All(cv.string, vol.Length(max=80)),
        vol.Optional("entity_id"): cv.entity_domain("todo"),
        vol.Optional("tipo", default="produto"): vol.In(["produto", "marca"]),
    }
)
@websocket_api.async_response
async def sugestoes(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Repassa a busca do app. A chave da API nunca chega ao navegador."""
    coordinator = obter_coordinator(hass)
    lista_id = None
    if entity_id := msg.get("entity_id"):
        _exigir_leitura(connection, entity_id)
        lista_id = id_da_lista(hass, coordinator, entity_id)
    try:
        achados = await coordinator.executar(coordinator.cliente.sugestoes(msg["termo"], lista_id, msg["tipo"]))
    except HomeAssistantError as err:
        connection.send_error(msg["id"], websocket_api.ERR_HOME_ASSISTANT_ERROR, str(err))
        return
    connection.send_result(msg["id"], achados)
