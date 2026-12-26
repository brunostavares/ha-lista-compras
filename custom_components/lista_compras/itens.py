"""Conversão entre os campos do app e o texto que a lista de tarefas nativa mostra."""

from __future__ import annotations

import re
from typing import Any

from .const import UNIDADES

_UNIDADE = {u.lower(): u for u in UNIDADES}
_DESCRICAO = re.compile(
    rf"^(?P<qtd>\d+(?:[.,]\d+)?)\s*(?P<un>{'|'.join(UNIDADES)})?(?:\s*·\s*(?P<marca>.+))?$",
    re.IGNORECASE,
)


def escrever_descricao(item: dict[str, Any]) -> str:
    """Ex.: "2 pct · Camil"."""
    texto = f"{item['quantidade']:g}".replace(".", ",") + f" {item['unidade']}"
    return f"{texto} · {item['marca']}" if item.get("marca") else texto


def ler_descricao(texto: str | None) -> dict[str, Any] | None:
    """Volta a descrição para campos. Devolve None quando não dá para entender."""
    if not texto or not texto.strip():
        return {"quantidade": 1, "marca": None}
    if not (m := _DESCRICAO.match(texto.strip())):
        return None
    quantidade = float(m["qtd"].replace(",", "."))
    campos: dict[str, Any] = {
        "quantidade": int(quantidade) if quantidade.is_integer() else quantidade,
        "marca": m["marca"].strip() if m["marca"] else None,
    }
    if m["un"]:
        campos["unidade"] = _UNIDADE[m["un"].lower()]
    return campos
