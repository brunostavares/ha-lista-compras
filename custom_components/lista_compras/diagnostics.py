"""Diagnóstico para baixar pela tela do HA, sem a chave, o webhook nem o que foi comprado."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant

from .const import CONF_CHAVE
from .coordinator import ListaConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ListaConfigEntry) -> dict[str, Any]:
    """Resumo do estado."""
    c = entry.runtime_data
    return {
        "configuracao": async_redact_data(dict(entry.data), {CONF_CHAVE, CONF_WEBHOOK_ID}),
        "ultima_consulta_ok": c.last_update_success,
        "ultimo_aviso": c.ultimo_aviso,
        "listas": {i: {"itens": len(c.itens(i))} for i in c.data.listas},
        "mercados": len(c.mercados),
    }
