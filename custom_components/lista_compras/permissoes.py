"""Ligação entre uma entidade de lista e a lista do app, com checagem de permissão."""

from __future__ import annotations

from homeassistant.auth.models import User
from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .coordinator import ListaConfigEntry, ListaCoordinator


@callback
def obter_coordinator(hass: HomeAssistant) -> ListaCoordinator:
    """A integração só admite uma configuração."""
    entradas: list[ListaConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entradas:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="nao_configurada")
    return entradas[0].runtime_data


@callback
def id_da_lista(hass: HomeAssistant, coordinator: ListaCoordinator, entity_id: str) -> int:
    """Lista do app por trás de uma entidade."""
    registro = er.async_get(hass).async_get(entity_id)
    prefixo = f"{coordinator.config_entry.entry_id}_lista_"
    if registro and registro.platform == DOMAIN and registro.unique_id.startswith(prefixo):
        lista_id = int(registro.unique_id.removeprefix(prefixo))
        if lista_id in coordinator.data.listas:
            return lista_id
    raise ServiceValidationError(
        translation_domain=DOMAIN, translation_key="lista_invalida", translation_placeholders={"lista": entity_id}
    )


@callback
def entidade_da_lista(hass: HomeAssistant, coordinator: ListaCoordinator, lista_id: int) -> str | None:
    """Entidade que mostra uma lista do app."""
    unico = f"{coordinator.config_entry.entry_id}_lista_{lista_id}"
    return er.async_get(hass).async_get_entity_id("todo", DOMAIN, unico)


async def exigir_controle(hass: HomeAssistant, chamada: ServiceCall, entity_id: str) -> None:
    """Quem não pode controlar a lista não escreve nela. Automações não têm usuário e passam."""
    if not chamada.context.user_id:
        return
    usuario: User | None = await hass.auth.async_get_user(chamada.context.user_id)
    if usuario is None or not usuario.permissions.check_entity(entity_id, POLICY_CONTROL):
        raise Unauthorized(context=chamada.context, entity_id=entity_id, permission=POLICY_CONTROL)
