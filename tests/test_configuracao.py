"""Telas de configuração e cliente HTTP."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_URL, CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest

from custom_components.lista_compras.api import ClienteLista, ErroApi, ErroChave, ErroConexao, normalizar_url
from custom_components.lista_compras.const import CONF_CHAVE, DOMAIN

TESTE = "custom_components.lista_compras.config_flow.ClienteLista.listas"
DADOS = {CONF_URL: "http://app:3010/api/v1/", CONF_CHAVE: "k" * 40}


async def test_configurar(hass: HomeAssistant):
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    for erro, campo in (
        (ErroChave(401, "x"), {CONF_CHAVE: "chave_invalida"}),
        (ErroApi(503, "x"), {"base": "integracao_desligada"}),
        (ErroConexao(), {"base": "sem_conexao"}),
    ):
        with patch(TESTE, side_effect=erro):
            r = await hass.config_entries.flow.async_configure(r["flow_id"], DADOS)
        assert r["errors"] == campo
    with patch(TESTE, return_value=[]), patch("custom_components.lista_compras.async_setup_entry", return_value=True):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], DADOS)
        assert r["step_id"] == "avisos"
        assert "/api/webhook/" in r["description_placeholders"]["aviso_url"]
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["data"][CONF_URL] == "http://app:3010"


async def test_trocar_chave_e_endereco(hass: HomeAssistant, entrada, app):
    with patch("custom_components.lista_compras.ClienteLista", return_value=app), patch(TESTE, return_value=[]):
        r = await entrada.start_reauth_flow(hass)
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_CHAVE: "n" * 40})
        assert r["reason"] == "reauth_successful"
        r = await entrada.start_reconfigure_flow(hass)
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_URL: "http://outro"})
        assert r["reason"] == "reconfigure_successful"
        await hass.async_block_till_done()
    assert entrada.data == {CONF_URL: "http://outro", CONF_CHAVE: "n" * 40, CONF_WEBHOOK_ID: "segredo"}


async def test_cliente(hass: HomeAssistant, aioclient_mock):
    cliente = ClienteLista(async_get_clientsession(hass), "http://app", "chave")
    aioclient_mock.get("http://app/api/v1/listas", status=401, json={"erro": "Chave inválida."})
    with pytest.raises(ErroChave, match="Chave inválida"):
        await cliente.listas()
    aioclient_mock.get("http://app/api/v1/gastos", status=200, text="<html>")
    with pytest.raises(ErroApi, match="Resposta inesperada"):
        await cliente.gastos()

    # Conexão caiu: repete com a mesma chave, para o app não duplicar.
    aioclient_mock.post("http://app/api/v1/listas/1/itens", exc=TimeoutError())
    with patch("custom_components.lista_compras.api.asyncio.sleep"), pytest.raises(ErroConexao):
        await cliente.adicionar(1, {"produto": "Leite"})
    envios = [c[2] for c in aioclient_mock.mock_calls if c[0] == "POST"]
    assert len(envios) == 2
    assert envios[0] == envios[1]
    assert "pessoa" not in envios[0]


def test_normalizar_url():
    assert normalizar_url(" http://a:1/api/v1/ ") == normalizar_url("http://a:1/") == "http://a:1"
