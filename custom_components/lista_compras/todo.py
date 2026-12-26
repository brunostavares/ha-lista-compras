"""Cada lista aberta do app vira uma lista de tarefas nativa."""

from __future__ import annotations

from typing import Any

from homeassistant.components.todo import (
    DOMAIN as TODO_DOMAIN,
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import ListaConfigEntry, ListaCoordinator
from .entity import ListaEntity
from .itens import escrever_descricao, ler_descricao

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant, entry: ListaConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Acompanha as listas que abrem e fecham no app."""
    coordinator = entry.runtime_data
    prefixo = f"{entry.entry_id}_lista_"
    conhecidas: set[int] = set()

    @callback
    def acompanhar() -> None:
        if not coordinator.last_update_success:
            return
        abertas = set(coordinator.data.listas)
        registro = er.async_get(hass)
        # Olha o registro, e não só as conhecidas, para pegar lista concluída com o HA desligado.
        for e in er.async_entries_for_config_entry(registro, entry.entry_id):
            if e.domain == TODO_DOMAIN and int(e.unique_id.removeprefix(prefixo)) not in abertas:
                registro.async_remove(e.entity_id)
        novas = abertas - conhecidas
        conhecidas.clear()
        conhecidas.update(abertas)
        async_add_entities(ListaTodo(coordinator, i) for i in sorted(novas))

    acompanhar()
    entry.async_on_unload(coordinator.async_add_listener(acompanhar))


class ListaTodo(ListaEntity, TodoListEntity):
    """Uma lista de compras."""

    _attr_translation_key = "lista"
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(self, coordinator: ListaCoordinator, lista_id: int) -> None:
        """Guarda qual lista do app é esta."""
        super().__init__(coordinator, f"lista_{lista_id}")
        self.lista_id = lista_id

    @property
    def _lista(self) -> dict[str, Any] | None:
        return self.coordinator.data.listas.get(self.lista_id)

    @property
    def available(self) -> bool:
        """Lista concluída no app some; app fora do ar deixa indisponível."""
        return super().available and self._lista is not None

    @property
    def name(self) -> str | None:
        """Nome dado no app."""
        return self._lista["nome"] if self._lista else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Dados da lista, úteis em automações."""
        if not (lista := self._lista):
            return {}
        return {
            "lista_id": self.lista_id,
            "criada_por": lista["criado_por"],
            "comprados": lista["comprados"],
            "total_comprado": lista["total"],
        }

    @property
    def todo_items(self) -> list[TodoItem]:
        """Pendentes e concluídos."""
        return [
            TodoItem(
                uid=str(i["id"]),
                summary=i["produto"],
                description=escrever_descricao(i),
                status=TodoItemStatus.COMPLETED if i["concluido"] else TodoItemStatus.NEEDS_ACTION,
            )
            for i in self.coordinator.itens(self.lista_id)
        ]

    @callback
    def _handle_coordinator_update(self) -> None:
        # Lista que acabou de sair do app: a remoção pelo registro cuida dela.
        if self._lista is not None or not self.coordinator.last_update_success:
            super()._handle_coordinator_update()

    @staticmethod
    def _campos_da_descricao(texto: str | None) -> dict[str, Any]:
        if (campos := ler_descricao(texto)) is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="descricao_invalida")
        return campos

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Adiciona um item. A descrição aceita "2 kg" ou "2 kg · Marca"."""
        campos = {"produto": item.summary, **self._campos_da_descricao(item.description)}
        await self.coordinator.adicionar(self.lista_id, campos, self._context)

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Marca, desmarca ou altera um item, só no que mudou."""
        uid = item.uid or ""
        atual = self.coordinator.item(self.lista_id, uid)
        campos: dict[str, Any] = {}
        if item.summary and item.summary != atual["produto"]:
            campos["produto"] = item.summary
        if (item.description or "") != escrever_descricao(atual):
            campos |= self._campos_da_descricao(item.description)
        concluir = item.status == TodoItemStatus.COMPLETED
        if not concluir and atual["concluido"]:
            if campos:
                raise ServiceValidationError(translation_domain=DOMAIN, translation_key="desmarque_antes")
            await self.coordinator.desmarcar(self.lista_id, uid, self._context)
            return
        if campos:
            await self.coordinator.alterar(self.lista_id, uid, campos)
        if concluir:
            await self.coordinator.marcar(self.lista_id, uid)

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Tira itens da lista."""
        await self.coordinator.remover(self.lista_id, uids)
