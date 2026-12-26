# O app

App web próprio (Node e SQLite) com lista de compras em tempo real, modo comprar e histórico de preços. Tem repositório separado.

Esta integração usa a API `/api/v1` dele. O contrato completo está no arquivo `INTEGRACAO.md` do app. Em resumo:

| Uso | Pedido |
|---|---|
| Listas e itens | `GET`/`POST /listas`, `GET /listas/:id`, `POST /listas/:id/itens`, `PATCH`/`DELETE /itens/:id` |
| Sugestões | `GET /sugestoes?q=` |
| Compras e gastos | `GET /compras`, `GET /compras/:id`, `GET /gastos` |
| Avisos | O app envia `POST` ao webhook do HA a cada mudança |

Autenticação: `Authorization: Bearer <CHAVE_INTEGRACAO>`.
