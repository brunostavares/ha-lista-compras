"""Base das entidades."""

from homeassistant.const import CONF_URL
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ListaCoordinator


class ListaEntity(CoordinatorEntity[ListaCoordinator]):
    """Entidade ligada ao serviço Lista de compras."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ListaCoordinator, sufixo: str) -> None:
        """O identificador não depende do nome, que pode mudar no app."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{sufixo}"
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, entry.entry_id)},
            name="Lista de compras",
            configuration_url=entry.data[CONF_URL],
        )
