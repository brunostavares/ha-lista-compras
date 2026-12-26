"""Ações para o cartão, automações e scripts."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
import voluptuous as vol

from .const import DOMAIN, UNIDADES
from .permissoes import entidade_da_lista, exigir_controle, id_da_lista, obter_coordinator

QUANTIDADE = vol.All(vol.Coerce(float), vol.Range(min=0, min_included=False, max=9999))
CAMPOS_ITEM = {
    vol.Optional("quantidade"): QUANTIDADE,
    vol.Optional("unidade"): vol.In(UNIDADES),
    vol.Optional("marca"): vol.Any(None, cv.string),
}
ADICIONAR = vol.Schema(
    {vol.Optional("lista"): cv.entity_domain("todo"), vol.Required("produto"): cv.string, **CAMPOS_ITEM}
)
ALTERAR = vol.Schema(
    {
        vol.Required("lista"): cv.entity_domain("todo"),
        vol.Required("item"): cv.string,
        vol.Optional("produto"): cv.string,
        **CAMPOS_ITEM,
    }
)
CRIAR_LISTA = vol.Schema({vol.Required("nome"): cv.string})
COMPRAS = vol.Schema(
    {
        vol.Optional("de"): cv.date,
        vol.Optional("ate"): cv.date,
        vol.Optional("mercado"): cv.string,
        vol.Optional("produto"): cv.string,
        vol.Optional("limite"): vol.All(vol.Coerce(int), vol.Range(min=1, max=1000)),
        vol.Optional("pagina"): cv.positive_int,
    }
)
GASTOS = vol.Schema({vol.Optional("mes"): cv.matches_regex(r"^\d{4}-(0[1-9]|1[0-2])$")})


def _campos(chamada: ServiceCall) -> dict[str, Any]:
    campos = {k: chamada.data[k] for k in ("produto", "quantidade", "unidade", "marca") if k in chamada.data}
    if campos.get("marca") == "":
        campos["marca"] = None
    return campos


async def _adicionar(chamada: ServiceCall) -> ServiceResponse:
    hass = chamada.hass
    coordinator = obter_coordinator(hass)
    if entity_id := chamada.data.get("lista"):
        lista_id = id_da_lista(hass, coordinator, entity_id)
    else:
        # Sem lista informada, vale a aberta mais nova.
        if not coordinator.data.listas:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="sem_lista")
        lista_id = max(coordinator.data.listas)
        entity_id = entidade_da_lista(hass, coordinator, lista_id) or ""
    await exigir_controle(hass, chamada, entity_id)
    item = await coordinator.adicionar(lista_id, _campos(chamada), chamada.context)
    return {"lista": entity_id, "item": item}


async def _alterar(chamada: ServiceCall) -> None:
    coordinator = obter_coordinator(chamada.hass)
    lista_id = id_da_lista(chamada.hass, coordinator, chamada.data["lista"])
    await exigir_controle(chamada.hass, chamada, chamada.data["lista"])
    if campos := _campos(chamada):
        await coordinator.alterar(lista_id, chamada.data["item"], campos)


async def _criar_lista(chamada: ServiceCall) -> ServiceResponse:
    coordinator = obter_coordinator(chamada.hass)
    lista = await coordinator.criar_lista(chamada.data["nome"], chamada.context)
    return {"lista_id": lista["id"], "nome": lista["nome"]}


async def _compras(chamada: ServiceCall) -> ServiceResponse:
    coordinator = obter_coordinator(chamada.hass)
    return await coordinator.executar(coordinator.cliente.compras(**chamada.data))


async def _gastos(chamada: ServiceCall) -> ServiceResponse:
    coordinator = obter_coordinator(chamada.hass)
    return await coordinator.executar(coordinator.cliente.gastos(chamada.data.get("mes")))


@callback
def registrar_acoes(hass: HomeAssistant) -> None:
    """Registra uma vez, mesmo sem configuração, para as automações serem validadas."""
    for nome, funcao, esquema, resposta in (
        ("adicionar_item", _adicionar, ADICIONAR, SupportsResponse.OPTIONAL),
        ("alterar_item", _alterar, ALTERAR, SupportsResponse.NONE),
        ("criar_lista", _criar_lista, CRIAR_LISTA, SupportsResponse.OPTIONAL),
        ("consultar_compras", _compras, COMPRAS, SupportsResponse.ONLY),
        ("consultar_gastos", _gastos, GASTOS, SupportsResponse.ONLY),
    ):
        hass.services.async_register(DOMAIN, nome, funcao, schema=esquema, supports_response=resposta)
