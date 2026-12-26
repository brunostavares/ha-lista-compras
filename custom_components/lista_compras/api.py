"""Cliente da API /api/v1 do app Lista de compras."""

from __future__ import annotations

import asyncio
from typing import Any
import uuid

from aiohttp import ClientError, ClientSession, ClientTimeout

TEMPO_LIMITE = ClientTimeout(total=10)


class ErroApi(Exception):
    """O app recusou o pedido. A mensagem já vem em português, pronta para a tela."""

    def __init__(self, status: int, mensagem: str) -> None:
        """Guarda o status HTTP para quem precisa distinguir 404 de 409."""
        super().__init__(mensagem)
        self.status = status


class ErroChave(ErroApi):
    """Chave errada."""


class ErroConexao(Exception):
    """O app não respondeu."""


def normalizar_url(url: str) -> str:
    """Aceita o endereço com ou sem barra final e com ou sem /api/v1."""
    return url.strip().rstrip("/").removesuffix("/api/v1").rstrip("/")


class ClienteLista:
    """Chamadas à API. Não guarda estado."""

    def __init__(self, sessao: ClientSession, url: str, chave: str) -> None:
        """Recebe a sessão HTTP compartilhada do HA."""
        self._sessao = sessao
        self._base = f"{normalizar_url(url)}/api/v1"
        self._chave = chave

    async def _pedir(
        self,
        metodo: str,
        caminho: str,
        *,
        corpo: dict[str, Any] | None = None,
        parametros: dict[str, Any] | None = None,
    ) -> Any:
        try:
            async with self._sessao.request(
                metodo,
                self._base + caminho,
                json=corpo,
                params={k: str(v) for k, v in (parametros or {}).items() if v is not None},
                headers={"Authorization": f"Bearer {self._chave}"},
                timeout=TEMPO_LIMITE,
                allow_redirects=False,
            ) as r:
                try:
                    dados = await r.json()
                except ValueError, ClientError:
                    dados = None
                if r.status == 200 and dados is not None:
                    return dados
                mensagem = dados.get("erro") if isinstance(dados, dict) else None
                mensagem = mensagem or f"Resposta inesperada do app ({r.status})."
                raise (ErroChave if r.status == 401 else ErroApi)(r.status, mensagem)
        except (ClientError, TimeoutError, ValueError) as err:
            raise ErroConexao(str(err) or type(err).__name__) from err

    async def _criar(self, caminho: str, corpo: dict[str, Any]) -> dict[str, Any]:
        """Repete uma vez se a conexão cair: a mesma chave impede registro em dobro."""
        corpo = {**{k: v for k, v in corpo.items() if v is not None}, "chave": uuid.uuid4().hex}
        try:
            return await self._pedir("POST", caminho, corpo=corpo)
        except ErroConexao:
            await asyncio.sleep(0.5)
            return await self._pedir("POST", caminho, corpo=corpo)

    async def listas(self) -> list[dict[str, Any]]:
        """Listas abertas, da mais nova para a mais antiga."""
        return await self._pedir("GET", "/listas")

    async def lista(self, lista_id: int) -> dict[str, Any]:
        """Uma lista com os itens."""
        return await self._pedir("GET", f"/listas/{lista_id}")

    async def criar_lista(self, nome: str, pessoa: str | None = None) -> dict[str, Any]:
        """Cria uma lista vazia."""
        return await self._criar("/listas", {"nome": nome, "pessoa": pessoa})

    async def adicionar(self, lista_id: int, item: dict[str, Any], pessoa: str | None = None) -> dict[str, Any]:
        """Adiciona um item. Sem unidade, o app usa a do cadastro."""
        return await self._criar(f"/listas/{lista_id}/itens", {**item, "pessoa": pessoa})

    async def alterar(self, item_id: int, mudancas: dict[str, Any]) -> dict[str, Any]:
        """Altera só os campos enviados."""
        return await self._pedir("PATCH", f"/itens/{item_id}", corpo=mudancas)

    async def tirar(self, item_id: int) -> None:
        """Tira o item da lista."""
        await self._pedir("DELETE", f"/itens/{item_id}")

    async def sugestoes(self, termo: str, lista_id: int | None = None, tipo: str = "produto") -> list[dict[str, Any]]:
        """Até 5 cadastros parecidos com o que está sendo digitado."""
        return await self._pedir("GET", "/sugestoes", parametros={"q": termo, "lista": lista_id, "tipo": tipo})

    async def compras(self, **filtros: Any) -> dict[str, Any]:
        """Itens comprados no período."""
        return await self._pedir("GET", "/compras", parametros=filtros)

    async def compra(self, compra_id: int) -> dict[str, Any]:
        """Uma ida ao mercado."""
        return await self._pedir("GET", f"/compras/{compra_id}")

    async def gastos(self, mes: str | None = None) -> dict[str, Any]:
        """Totais do mês."""
        return await self._pedir("GET", "/gastos", parametros={"mes": mes})
