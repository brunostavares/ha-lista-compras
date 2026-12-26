"""App falso: responde a /api/v1 como o app de verdade, na memória."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

from homeassistant.const import CONF_URL, CONF_WEBHOOK_ID
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lista_compras.api import ErroApi, ErroConexao
from custom_components.lista_compras.const import CONF_CHAVE, DOMAIN

UNIDADE_DO_CADASTRO = {"Feijão preto": "pct"}


class AppFalso:
    """Mesmos nomes e formatos de ClienteLista."""

    def __init__(self) -> None:
        self.listas_: dict[int, dict[str, Any]] = {}
        self.fora_do_ar: Exception | None = None
        self.pessoas: list[str | None] = []
        self.mes = "2026-12"
        self.por_mercado = [{"mercado": "Extra", "total": 100.5, "compras": 1, "itens": 3}]
        self._id = 0
        self.nova_lista("Semana")

    def _proximo(self) -> int:
        self._id += 1
        return self._id

    def nova_lista(self, nome: str) -> int:
        i = self._proximo()
        self.listas_[i] = {
            "id": i, "nome": nome, "criado_por": "Bruno", "criado_em": "2026-12-26T10:00:00Z", "concluida_em": None,
            "comprados": 0, "total": 0, "itens": [], "compras": [],
        }
        return i

    def comprar(self, item_id: int) -> None:
        self._achar(item_id)["situacao"] = "comprado"

    def _achar(self, item_id: int) -> dict[str, Any]:
        for lista in self.listas_.values():
            for i in lista["itens"]:
                if i["id"] == item_id:
                    return i
        raise ErroApi(404, "Este item foi removido da lista.")

    def _conferir(self) -> None:
        if self.fora_do_ar:
            raise self.fora_do_ar

    async def listas(self) -> list[dict[str, Any]]:
        self._conferir()
        return [x for x in self.listas_.values() if not x["concluida_em"]]

    async def lista(self, lista_id: int) -> dict[str, Any]:
        self._conferir()
        lista = self.listas_[lista_id]
        return {**lista, "itens": [dict(i) for i in lista["itens"]]}

    async def criar_lista(self, nome: str, pessoa: str | None = None) -> dict[str, Any]:
        self._conferir()
        self.pessoas.append(pessoa)
        return self.listas_[self.nova_lista(nome)]

    async def adicionar(self, lista_id: int, item: dict[str, Any], pessoa: str | None = None) -> dict[str, Any]:
        self._conferir()
        self.pessoas.append(pessoa)
        novo = {
            "id": self._proximo(), "lista_id": lista_id, "produto": item["produto"], "marca": item.get("marca"),
            "quantidade": item.get("quantidade", 1), "criado_por": pessoa or "Home Assistant", "situacao": "pendente",
            "unidade": item.get("unidade") or UNIDADE_DO_CADASTRO.get(item["produto"], "un"),
        }
        self.listas_[lista_id]["itens"].append(novo)
        return dict(novo)

    async def alterar(self, item_id: int, mudancas: dict[str, Any]) -> dict[str, Any]:
        self._conferir()
        item = self._achar(item_id)
        item.update(mudancas)
        return item

    async def tirar(self, item_id: int) -> None:
        self._conferir()
        if self._achar(item_id)["situacao"] == "comprado":
            raise ErroApi(409, "Este item já foi comprado.")
        for lista in self.listas_.values():
            lista["itens"] = [i for i in lista["itens"] if i["id"] != item_id]

    async def sugestoes(self, termo: str, lista_id: int | None = None, tipo: str = "produto") -> list[dict[str, Any]]:
        self._conferir()
        return [{"nome": "Feijão preto", "unidade": "pct", "termo": termo, "lista": lista_id, "tipo": tipo}]

    async def compras(self, **filtros: Any) -> dict[str, Any]:
        self._conferir()
        return {"total": 100.5, "itens": [{"compra_id": 7}], "filtros": {k: str(v) for k, v in filtros.items()}}

    async def compra(self, compra_id: int) -> dict[str, Any]:
        item = {"produto": "Arroz", "marca": "Camil", "quantidade": 1, "unidade": "pct"}
        item |= {"preco_unitario": 30, "total": 30}
        return {
            "id": compra_id, "data": "2026-12-20", "finalizada_em": "2026-12-20T12:00:00Z", "lista": "Semana",
            "mercado": "Extra", "total": 100.5, "itens": [item],
        }

    async def gastos(self, mes: str | None = None) -> dict[str, Any]:
        self._conferir()
        return {
            "mes": mes or self.mes, "total": sum(x["total"] for x in self.por_mercado), "compras": 1, "itens": 3,
            "mes_anterior": {"mes": "2026-11", "total": 80}, "por_mercado": self.por_mercado, "por_categoria": [],
            "por_produto": [],
        }


@pytest.fixture(autouse=True)
def _integracoes_proprias(enable_custom_integrations: None) -> None:
    """Deixa o HA de teste carregar custom_components."""


@pytest.fixture
def app() -> AppFalso:
    """App com uma lista vazia, "Semana" (id 1)."""
    return AppFalso()


@pytest.fixture
async def entrada(hass: HomeAssistant, app: AppFalso) -> MockConfigEntry:
    """Integração ligada ao app falso."""
    hass.config.language = "pt-BR"
    assert await async_setup_component(hass, "homeassistant", {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Lista de compras",
        data={CONF_URL: "http://app", CONF_CHAVE: "k" * 40, CONF_WEBHOOK_ID: "segredo"},
    )
    entry.add_to_hass(hass)
    with patch("custom_components.lista_compras.ClienteLista", return_value=app):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


__all__ = ["AppFalso", "ErroConexao"]
