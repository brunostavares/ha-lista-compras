"""Configuração pela tela do HA."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_URL, CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.network import NoURLAvailableError
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
import voluptuous as vol

from .api import ClienteLista, ErroApi, ErroChave, ErroConexao, normalizar_url
from .const import CONF_CHAVE, DOMAIN, LOGGER, URL_PADRAO

SENHA = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
ENDERECO = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))


def endereco_aviso(hass: HomeAssistant, webhook_id: str) -> str:
    """Valor de AVISO_URL. O app chama pela rede local."""
    try:
        return webhook.async_generate_url(hass, webhook_id, allow_external=False, prefer_external=False)
    except NoURLAvailableError:
        return f"http://IP-DO-HOME-ASSISTANT:8123{webhook.async_generate_path(webhook_id)}"


class ListaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pede endereço e chave, testa os dois e mostra o endereço dos avisos."""

    VERSION = 1

    def __init__(self) -> None:
        """Dados entre as duas telas."""
        self._dados: dict[str, Any] = {}

    async def _testar(self, url: str, chave: str) -> dict[str, str]:
        try:
            await ClienteLista(async_get_clientsession(self.hass), url, chave).listas()
        except ErroChave:
            return {CONF_CHAVE: "chave_invalida"}
        except ErroApi as err:
            return {"base": "integracao_desligada" if err.status == 503 else "resposta_inesperada"}
        except ErroConexao:
            return {"base": "sem_conexao"}
        except Exception:
            LOGGER.exception("Falha inesperada ao testar o app")
            return {"base": "unknown"}
        return {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Endereço e chave."""
        erros: dict[str, str] = {}
        if user_input is not None:
            url = normalizar_url(user_input[CONF_URL])
            erros = await self._testar(url, user_input[CONF_CHAVE])
            if not erros:
                self._dados = {
                    CONF_URL: url,
                    CONF_CHAVE: user_input[CONF_CHAVE],
                    CONF_WEBHOOK_ID: webhook.async_generate_id(),
                }
                return await self.async_step_avisos()
        esquema = vol.Schema(
            {vol.Required(CONF_URL, default=URL_PADRAO): ENDERECO, vol.Required(CONF_CHAVE): SENHA}
        )
        return self.async_show_form(
            step_id="user", data_schema=self.add_suggested_values_to_schema(esquema, user_input), errors=erros
        )

    async def async_step_avisos(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Mostra o que colar no .env do app."""
        if user_input is not None:
            return self.async_create_entry(title="Lista de compras", data=self._dados)
        return self.async_show_form(
            step_id="avisos",
            description_placeholders={"aviso_url": endereco_aviso(self.hass, self._dados[CONF_WEBHOOK_ID])},
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Troca endereço ou chave e mostra de novo o endereço dos avisos."""
        entry = self._get_reconfigure_entry()
        erros: dict[str, str] = {}
        if user_input is not None:
            url = normalizar_url(user_input[CONF_URL])
            chave = user_input.get(CONF_CHAVE) or entry.data[CONF_CHAVE]
            erros = await self._testar(url, chave)
            if not erros:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_URL: url, CONF_CHAVE: chave})
        esquema = vol.Schema({vol.Required(CONF_URL): ENDERECO, vol.Optional(CONF_CHAVE): SENHA})
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                esquema, {CONF_URL: (user_input or entry.data)[CONF_URL]}
            ),
            errors=erros,
            description_placeholders={"aviso_url": endereco_aviso(self.hass, entry.data[CONF_WEBHOOK_ID])},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """A chave deixou de valer."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pede a chave nova."""
        entry = self._get_reauth_entry()
        erros: dict[str, str] = {}
        if user_input is not None:
            erros = await self._testar(entry.data[CONF_URL], user_input[CONF_CHAVE])
            if not erros:
                return self.async_update_reload_and_abort(entry, data_updates=user_input)
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=vol.Schema({vol.Required(CONF_CHAVE): SENHA}), errors=erros
        )
