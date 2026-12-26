"""Estado da integração: consulta o app e guarda o que só existe no HA."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import ClienteLista, ErroApi, ErroChave, ErroConexao
from .const import DOMAIN, ESPERA_AVISO, INTERVALO, LOGGER

type ListaConfigEntry = ConfigEntry[ListaCoordinator]


@dataclass
class Dados:
    """Última leitura do app."""

    listas: dict[int, dict[str, Any]] = field(default_factory=dict)
    gastos: dict[str, Any] = field(default_factory=dict)
    ultima_compra: dict[str, Any] | None = None


class ListaCoordinator(DataUpdateCoordinator[Dados]):
    """Consulta o app quando ele avisa, depois de cada escrita e de tempos em tempos.

    Marcar um item no HA tira o item da lista do app. Para a lista do HA se comportar como a
    oficial (concluídos ficam visíveis e podem ser desmarcados), os marcados ficam guardados aqui.
    """

    config_entry: ListaConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ListaConfigEntry, cliente: ClienteLista) -> None:
        """Prepara a consulta e o armazenamento."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=INTERVALO,
            request_refresh_debouncer=Debouncer(hass, LOGGER, cooldown=ESPERA_AVISO, immediate=False),
        )
        self.cliente = cliente
        self.ultimo_aviso: datetime | None = None
        self.mercados: list[str] = []
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        # Por lista: itens marcados no HA e ids já limpos dos concluídos.
        self._marcados: dict[int, list[dict[str, Any]]] = {}
        self._limpos: dict[int, list[int]] = {}

    async def _async_setup(self) -> None:
        guardado = await self._store.async_load() or {}
        self._marcados = {int(k): v for k, v in guardado.get("marcados", {}).items()}
        self._limpos = {int(k): v for k, v in guardado.get("limpos", {}).items()}
        self.mercados = guardado.get("mercados", [])

    async def _salvar(self) -> None:
        await self._store.async_save(
            {
                "marcados": {str(k): v for k, v in self._marcados.items() if v},
                "limpos": {str(k): v for k, v in self._limpos.items() if v},
                "mercados": self.mercados,
            }
        )

    async def _async_update_data(self) -> Dados:
        try:
            abertas = await self.cliente.listas()
            listas, gastos, ultima = await asyncio.gather(
                asyncio.gather(*(self._ler_lista(resumo["id"]) for resumo in abertas)),
                self.cliente.gastos(),
                self._ler_ultima_compra(),
            )
        except ErroChave as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (ErroApi, ErroConexao) as err:
            raise UpdateFailed(f"Sem resposta do app: {err}") from err
        dados = Dados({x["id"]: x for x in listas if x}, gastos, ultima)

        mudou = False
        for guardados in (self._marcados, self._limpos):
            for lista_id in set(guardados) - set(dados.listas):
                del guardados[lista_id]
                mudou = True
        for linha in gastos["por_mercado"]:
            if linha["mercado"] not in self.mercados:
                self.mercados.append(linha["mercado"])
                mudou = True
        if mudou:
            await self._salvar()
        return dados

    async def _ler_lista(self, lista_id: int) -> dict[str, Any] | None:
        try:
            lista = await self.cliente.lista(lista_id)
        except ErroApi as err:
            if err.status == 404:  # Excluída entre uma consulta e outra.
                return None
            raise
        return None if lista["concluida_em"] else lista

    async def _ler_ultima_compra(self) -> dict[str, Any] | None:
        de = (dt_util.now() - timedelta(days=365)).date().isoformat()
        itens = (await self.cliente.compras(de=de, limite=1))["itens"]
        if not itens:
            return None
        try:
            return await self.cliente.compra(itens[0]["compra_id"])
        except ErroApi as err:
            if err.status == 404:
                return None
            raise

    @callback
    def avisado(self) -> None:
        """O app mudou."""
        self.ultimo_aviso = dt_util.utcnow()
        self.hass.async_create_task(self.async_request_refresh())

    # ---------- leitura ----------

    def itens(self, lista_id: int) -> list[dict[str, Any]]:
        """Itens da lista: pendentes, comprados no app e marcados aqui."""
        if not (lista := self.data.listas.get(lista_id)):
            return []
        limpos = self._limpos.get(lista_id, [])
        do_app = [
            {**i, "concluido": i["situacao"] == "comprado"} for i in lista["itens"] if i["id"] not in limpos
        ]
        ids = {i["id"] for i in lista["itens"]}
        marcados = [{**i, "concluido": True} for i in self._marcados.get(lista_id, []) if i["id"] not in ids]
        return do_app + marcados

    def item(self, lista_id: int, uid: str | None) -> dict[str, Any]:
        """Um item, ou erro se ele já não existe."""
        for i in self.itens(lista_id):
            if str(i["id"]) == uid:
                return i
        raise HomeAssistantError("Este item não está mais na lista.")

    # ---------- escrita ----------

    async def executar[T](self, chamada: Awaitable[T]) -> T:
        """Traduz as falhas do app em erro que o HA mostra na tela."""
        try:
            return await chamada
        except ErroChave as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError("O app recusou a chave da integração.") from err
        except ErroApi as err:
            raise HomeAssistantError(str(err)) from err
        except ErroConexao as err:
            raise HomeAssistantError("O app da lista de compras não respondeu. Tente de novo.") from err

    async def pessoa(self, contexto: Context | None) -> str | None:
        """Nome de quem pediu, para o app mostrar. Automações ficam como "Home Assistant"."""
        if not contexto or not contexto.user_id:
            return None
        usuario = await self.hass.auth.async_get_user(contexto.user_id)
        return ((usuario and usuario.name) or "").strip()[:30].strip() or None

    async def criar_lista(self, nome: str, contexto: Context | None) -> dict[str, Any]:
        """Cria a lista e espera ela aparecer no HA."""
        lista = await self.executar(self.cliente.criar_lista(nome, await self.pessoa(contexto)))
        await self.async_refresh()
        return lista

    async def adicionar(self, lista_id: int, campos: dict[str, Any], contexto: Context | None) -> dict[str, Any]:
        """Adiciona um item."""
        item = await self.executar(self.cliente.adicionar(lista_id, campos, await self.pessoa(contexto)))
        await self.async_refresh()
        return item

    async def alterar(self, lista_id: int, uid: str, campos: dict[str, Any]) -> None:
        """Altera um item pendente."""
        item = self.item(lista_id, uid)
        if item["concluido"]:
            raise HomeAssistantError("Desmarque o item antes de alterar."
                                     if item["situacao"] == "pendente" else "Este item já foi comprado no app.")
        try:
            await self.executar(self.cliente.alterar(item["id"], campos))
        finally:
            await self.async_refresh()

    async def marcar(self, lista_id: int, uid: str) -> None:
        """Tira o item da lista do app e guarda aqui como concluído."""
        item = self.item(lista_id, uid)
        if item["concluido"]:
            return
        await self._tirar(item["id"])
        item.pop("concluido")
        self._marcados.setdefault(lista_id, []).append(item)
        await self._salvar()
        await self.async_refresh()

    async def desmarcar(self, lista_id: int, uid: str, contexto: Context | None) -> None:
        """Devolve o item à lista do app."""
        item = self.item(lista_id, uid)
        if not item["concluido"]:
            return
        if item["situacao"] == "comprado":
            raise HomeAssistantError("Este item já foi comprado. Desfaça a compra no app.")
        campos = {k: item[k] for k in ("produto", "quantidade", "unidade", "marca")}
        await self.executar(self.cliente.adicionar(lista_id, campos, await self.pessoa(contexto)))
        self._esquecer(lista_id, item["id"])
        await self._salvar()
        await self.async_refresh()

    async def remover(self, lista_id: int, uids: list[str]) -> None:
        """Pendente sai do app; concluído só deixa de aparecer no HA."""
        try:
            for uid in uids:
                item = self.item(lista_id, uid)
                if not item["concluido"]:
                    await self._tirar(item["id"])
                elif item["situacao"] == "comprado":
                    self._limpos.setdefault(lista_id, []).append(item["id"])
                else:
                    self._esquecer(lista_id, item["id"])
        finally:
            await self._salvar()
            await self.async_refresh()

    def _esquecer(self, lista_id: int, item_id: int) -> None:
        self._marcados[lista_id] = [i for i in self._marcados.get(lista_id, []) if i["id"] != item_id]

    async def _tirar(self, item_id: int) -> None:
        await self.executar(self.cliente.tirar(item_id))
