"""Listas, ações, sensores, avisos e comandos do cartão."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError, Unauthorized
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_capture_events, async_fire_time_changed

from custom_components.lista_compras.api import ErroChave, ErroConexao
from custom_components.lista_compras.const import DOMAIN
from custom_components.lista_compras.diagnostics import async_get_config_entry_diagnostics
from custom_components.lista_compras.itens import escrever_descricao, ler_descricao

LISTA = "todo.lista_de_compras_semana"


async def acao(hass, dominio, nome, dados, resposta=False, contexto=None):
    r = await hass.services.async_call(
        dominio, nome, dados, blocking=True, return_response=resposta, context=contexto
    )
    await hass.async_block_till_done()
    return r


async def itens(hass, entidade=LISTA):
    r = await acao(hass, "todo", "get_items", {"entity_id": entidade}, True)
    return r[entidade]["items"]


async def nativo(hass, nome, **dados):
    await acao(hass, "todo", nome, {"entity_id": LISTA, **dados})


@pytest.mark.parametrize(
    ("texto", "campos"),
    [
        ("2 kg · Camil", {"quantidade": 2, "unidade": "kg", "marca": "Camil"}),
        ("1,5 l", {"quantidade": 1.5, "unidade": "L", "marca": None}),
        ("3", {"quantidade": 3, "marca": None}),
        ("", {"quantidade": 1, "marca": None}),
        (None, {"quantidade": 1, "marca": None}),
        ("o de sempre", None),
        ("2 caixotes", None),
    ],
)
def test_ler_descricao(texto, campos):
    assert ler_descricao(texto) == campos


def test_descricao_vai_e_volta():
    item = {"quantidade": 0.35, "unidade": "kg", "marca": "Sadia"}
    assert escrever_descricao(item) == "0,35 kg · Sadia"
    assert ler_descricao(escrever_descricao(item)) == item


async def test_adicionar_pela_lista_nativa(hass: HomeAssistant, entrada, app):
    await nativo(hass, "add_item", item="Feijão preto")
    await nativo(hass, "add_item", item="Carne", description="1,5 kg · Friboi")
    assert [(i["summary"], i["description"], i["status"]) for i in await itens(hass)] == [
        ("Feijão preto", "1 pct", "needs_action"),
        ("Carne", "1,5 kg · Friboi", "needs_action"),
    ]
    assert hass.states.get(LISTA).state == "2"
    with pytest.raises(ServiceValidationError):
        await nativo(hass, "add_item", item="Pão", description="uns três")


async def test_marcar_desmarcar_e_limpar(hass: HomeAssistant, entrada, app):
    await nativo(hass, "add_item", item="Leite", description="6 L · Itambé")
    await nativo(hass, "update_item", item="Leite", status="completed")
    assert app.listas_[1]["itens"] == []
    assert [(i["summary"], i["status"]) for i in await itens(hass)] == [("Leite", "completed")]

    await nativo(hass, "update_item", item="Leite", status="needs_action")
    (volta,) = app.listas_[1]["itens"]
    assert (volta["produto"], volta["quantidade"], volta["unidade"], volta["marca"]) == ("Leite", 6, "L", "Itambé")
    assert len(await itens(hass)) == 1

    await nativo(hass, "update_item", item="Leite", status="completed")
    await nativo(hass, "remove_completed_items")
    assert await itens(hass) == []


async def test_comprado_no_app(hass: HomeAssistant, entrada, app):
    await nativo(hass, "add_item", item="Arroz")
    uid = app.listas_[1]["itens"][0]["id"]
    app.comprar(uid)
    # Marcar no HA algo que acabou de ser comprado mostra o motivo.
    with pytest.raises(HomeAssistantError, match="já foi comprado"):
        await nativo(hass, "update_item", item="Arroz", status="completed")
    await entrada.runtime_data.async_refresh()
    assert (await itens(hass))[0]["status"] == "completed"
    with pytest.raises(HomeAssistantError, match="já foi comprado"):
        await nativo(hass, "update_item", item="Arroz", status="needs_action")
    await nativo(hass, "remove_completed_items")
    assert await itens(hass) == []
    assert len(app.listas_[1]["itens"]) == 1  # Limpar no HA não mexe na compra.


async def test_alterar_e_remover(hass: HomeAssistant, entrada, app):
    await nativo(hass, "add_item", item="Pão", description="2 un · Wickbold")
    await nativo(hass, "update_item", item="Pão", rename="Pão integral")
    assert app.listas_[1]["itens"][0]["marca"] == "Wickbold"
    uid = (await itens(hass))[0]["uid"]
    await acao(hass, DOMAIN, "alterar_item", {"lista": LISTA, "item": uid, "quantidade": 3, "marca": ""})
    assert (await itens(hass))[0] | {} == {
        "uid": uid, "summary": "Pão integral", "description": "3 un", "status": "needs_action",
    }
    await nativo(hass, "remove_item", item=uid)
    assert app.listas_[1]["itens"] == []


async def test_listas_abrem_e_fecham(hass: HomeAssistant, entrada, app):
    r = await acao(hass, DOMAIN, "criar_lista", {"nome": "Churrasco"}, True)
    churrasco = "todo.lista_de_compras_churrasco"
    assert hass.states.get(churrasco).attributes["lista_id"] == r["lista_id"]
    # Sem lista informada, vai para a mais nova.
    r = await acao(hass, DOMAIN, "adicionar_item", {"produto": "Carvão", "quantidade": 2}, True)
    assert r["lista"] == churrasco

    app.listas_[r["item"]["lista_id"]]["concluida_em"] = "2026-12-26T12:00:00Z"
    await entrada.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(churrasco) is None
    assert er.async_get(hass).async_get(churrasco) is None
    with pytest.raises(ServiceValidationError):
        await acao(hass, DOMAIN, "adicionar_item", {"lista": churrasco, "produto": "Sal"})


async def test_quem_pediu_e_permissao(hass: HomeAssistant, entrada, app, hass_admin_user, hass_read_only_user):
    dados = {"lista": LISTA, "produto": "Café"}
    await acao(hass, DOMAIN, "adicionar_item", dados, contexto=Context(user_id=hass_admin_user.id))
    await acao(hass, DOMAIN, "adicionar_item", dados)
    assert app.pessoas == [hass_admin_user.name, None]
    with pytest.raises(Unauthorized):
        await acao(hass, DOMAIN, "adicionar_item", dados, contexto=Context(user_id=hass_read_only_user.id))


async def test_app_fora_do_ar(hass: HomeAssistant, entrada, app):
    app.fora_do_ar = ErroConexao("recusada")
    with pytest.raises(HomeAssistantError, match="não respondeu"):
        await nativo(hass, "add_item", item="Ovo")
    await entrada.runtime_data.async_refresh()
    assert hass.states.get(LISTA).state == STATE_UNAVAILABLE
    app.fora_do_ar = None
    await entrada.runtime_data.async_refresh()
    assert hass.states.get(LISTA).state == "0"


async def test_chave_recusada_pede_outra(hass: HomeAssistant, entrada, app):
    app.fora_do_ar = ErroChave(401, "Chave inválida.")
    await entrada.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert [f["context"]["source"] for f in hass.config_entries.flow.async_progress()] == ["reauth"]


async def test_gastos(hass: HomeAssistant, entrada, app):
    mes = hass.states.get("sensor.lista_de_compras_gasto_do_mes")
    assert mes.state == "100.5"
    assert mes.attributes["last_reset"] == "2026-12-01T00:00:00-03:00"
    assert hass.states.get("sensor.lista_de_compras_gasto_do_mes_anterior").state == "80"
    ultima = hass.states.get("sensor.lista_de_compras_ultima_compra")
    assert (ultima.state, ultima.attributes["mercado"]) == ("100.5", "Extra")

    # Mês novo sem compra no mercado conhecido: zero, e não indisponível.
    app.mes, app.por_mercado = "2027-01", [{"mercado": "Dia", "total": 20, "compras": 1, "itens": 1}]
    await entrada.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.lista_de_compras_gasto_do_mes_em_extra").state) == 0
    assert hass.states.get("sensor.lista_de_compras_gasto_do_mes_em_dia").state == "20"


async def test_consultas(hass: HomeAssistant, entrada):
    r = await acao(hass, DOMAIN, "consultar_compras", {"de": "2026-12-01", "mercado": "Extra"}, True)
    assert r["filtros"] == {"de": "2026-12-01", "mercado": "Extra"}
    assert (await acao(hass, DOMAIN, "consultar_gastos", {"mes": "2026-11"}, True))["mes"] == "2026-11"


async def test_aviso_atualiza_e_vira_evento(hass: HomeAssistant, entrada, app, hass_client_no_auth):
    eventos = async_capture_events(hass, "lista_compras_compra_finalizada")
    cliente = await hass_client_no_auth()
    app.listas_[1]["nome"] = "Mês"
    r = await cliente.post(
        "/api/webhook/segredo",
        json={"evento": "compra_finalizada", "lista_id": 1, "compra": {"id": 7, "mercado": "Extra", "total": 10}},
    )
    assert r.status == 200
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert hass.states.get(LISTA).attributes["friendly_name"] == "Lista de compras Mês"
    assert eventos[0].data == {"lista_id": 1, "id": 7, "mercado": "Extra", "total": 10}
    assert (await cliente.post("/api/webhook/segredo", data="oi")).status == 400


async def test_comandos_do_cartao(hass: HomeAssistant, entrada, app, hass_ws_client):
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "lista_compras/assinar", "entity_id": LISTA})
    assert (await ws.receive_json())["success"]
    assert (await ws.receive_json())["event"] == {"itens": []}
    await nativo(hass, "add_item", item="Leite", description="2 L")
    (item,) = (await ws.receive_json())["event"]["itens"]
    assert (item["produto"], item["quantidade"], item["unidade"], item["concluido"]) == ("Leite", 2, "L", False)

    await ws.send_json_auto_id({"type": "lista_compras/sugestoes", "termo": "fei", "entity_id": LISTA})
    r = await ws.receive_json()
    assert r["result"][0] == {"nome": "Feijão preto", "unidade": "pct", "termo": "fei", "lista": 1, "tipo": "produto"}


async def test_marcados_sobrevivem_ao_reinicio(hass: HomeAssistant, entrada, app):
    await nativo(hass, "add_item", item="Leite")
    await nativo(hass, "update_item", item="Leite", status="completed")
    with patch("custom_components.lista_compras.ClienteLista", return_value=app):
        assert await hass.config_entries.async_reload(entrada.entry_id)
        await hass.async_block_till_done()
    assert [(i["summary"], i["status"]) for i in await itens(hass)] == [("Leite", "completed")]


async def test_cartao_novo_vale_ao_recarregar(hass: HomeAssistant, entrada, app, tmp_path):
    antes = {u for u in hass.data[DATA_EXTRA_MODULE_URL].urls if "lista-compras-card" in u}
    novo = tmp_path / "cartao.js"
    novo.write_text("// outro")
    with (
        patch("custom_components.lista_compras.ClienteLista", return_value=app),
        patch("custom_components.lista_compras.CARTAO", novo),
    ):
        assert await hass.config_entries.async_reload(entrada.entry_id)
    depois = {u for u in hass.data[DATA_EXTRA_MODULE_URL].urls if "lista-compras-card" in u}
    assert len(antes) == len(depois) == 1
    assert antes != depois


async def test_diagnostico_sem_segredos(hass: HomeAssistant, entrada):
    texto = str(await async_get_config_entry_diagnostics(hass, entrada))
    assert "kkk" not in texto
    assert "segredo" not in texto
