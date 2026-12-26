"""Gastos do mês, por mercado, e a última compra."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import ListaConfigEntry, ListaCoordinator
from .entity import ListaEntity

PARALLEL_UPDATES = 0

# O app fecha o mês no horário de Brasília, seja qual for o fuso do HA.
BRASILIA = timezone(timedelta(hours=-3))


async def async_setup_entry(
    hass: HomeAssistant, entry: ListaConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Cria os sensores fixos e um por mercado, conforme aparecem."""
    coordinator = entry.runtime_data
    async_add_entities(
        [GastoMes(coordinator), GastoMesAnterior(coordinator), UltimaCompra(coordinator), UltimoAviso(coordinator)]
    )
    conhecidos: set[str] = set()

    @callback
    def acompanhar() -> None:
        novos = [m for m in coordinator.mercados if m not in conhecidos]
        conhecidos.update(novos)
        async_add_entities(GastoMercado(coordinator, m) for m in novos)

    acompanhar()
    entry.async_on_unload(coordinator.async_add_listener(acompanhar))


class SensorReais(ListaEntity, SensorEntity):
    """Valor em reais."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "BRL"
    _attr_suggested_display_precision = 2

    @property
    def _gastos(self) -> dict[str, Any]:
        return self.coordinator.data.gastos


class SensorDoMes(SensorReais):
    """Total que zera no dia 1º, com estatísticas de longo prazo."""

    _attr_state_class = SensorStateClass.TOTAL

    @property
    def last_reset(self) -> datetime:
        """Início do mês consultado."""
        ano, mes = map(int, self._gastos["mes"].split("-"))
        return datetime(ano, mes, 1, tzinfo=BRASILIA)


class GastoMes(SensorDoMes):
    """Total do mês."""

    _attr_translation_key = "gasto_mes"
    # Detalhe para a tela: não vale guardar uma cópia a cada mudança no histórico do HA.
    _unrecorded_attributes = frozenset({"por_mercado", "por_categoria", "por_produto"})

    def __init__(self, coordinator: ListaCoordinator) -> None:
        """Sensor único."""
        super().__init__(coordinator, "gasto_mes")

    @property
    def native_value(self) -> float:
        """Total em reais."""
        return self._gastos["total"]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Divisões do total."""
        return {k: self._gastos[k] for k in ("mes", "compras", "itens", "por_mercado", "por_categoria", "por_produto")}


class GastoMesAnterior(SensorReais):
    """Total do mês passado, para comparar."""

    _attr_translation_key = "gasto_mes_anterior"

    def __init__(self, coordinator: ListaCoordinator) -> None:
        """Sensor único."""
        super().__init__(coordinator, "gasto_mes_anterior")

    @property
    def native_value(self) -> float:
        """Total em reais."""
        return self._gastos["mes_anterior"]["total"]


class GastoMercado(SensorDoMes):
    """Total do mês em um mercado."""

    _attr_translation_key = "gasto_mercado"

    def __init__(self, coordinator: ListaCoordinator, mercado: str) -> None:
        """Um sensor por mercado."""
        super().__init__(coordinator, f"mercado_{mercado.casefold()}")
        self._mercado = mercado
        self._attr_translation_placeholders = {"mercado": mercado}

    @property
    def native_value(self) -> float:
        """Zero quando ainda não houve compra ali no mês."""
        return next((x["total"] for x in self._gastos["por_mercado"] if x["mercado"] == self._mercado), 0)


class UltimaCompra(SensorReais):
    """Total da última ida ao mercado, com o que foi comprado."""

    _attr_translation_key = "ultima_compra"
    _unrecorded_attributes = frozenset({"itens"})

    def __init__(self, coordinator: ListaCoordinator) -> None:
        """Sensor único."""
        super().__init__(coordinator, "ultima_compra")

    @property
    def native_value(self) -> float | None:
        """Total em reais."""
        compra = self.coordinator.data.ultima_compra
        return compra["total"] if compra else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Data, mercado e itens."""
        if not (compra := self.coordinator.data.ultima_compra):
            return {}
        campos = ("produto", "marca", "quantidade", "unidade", "preco_unitario", "total")
        return {
            "compra_id": compra["id"],
            "data": compra["data"],
            "mercado": compra["mercado"],
            "lista": compra["lista"],
            "em_andamento": compra["finalizada_em"] is None,
            "itens": [{c: i[c] for c in campos} for i in compra["itens"]],
        }


class UltimoAviso(ListaEntity, SensorEntity):
    """Quando o app avisou o HA pela última vez. Vazio indica que AVISO_URL não está ligado."""

    _attr_translation_key = "ultimo_aviso"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: ListaCoordinator) -> None:
        """Sensor único."""
        super().__init__(coordinator, "ultimo_aviso")

    @property
    def native_value(self) -> datetime | None:
        """Hora do aviso."""
        return self.coordinator.ultimo_aviso
