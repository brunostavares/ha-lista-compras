# Lista de compras para Home Assistant

> [!IMPORTANT]
> Esta integração só funciona com o app Lista de compras, que é próprio e não está publicado. Sem ele, dá para instalar, mas não para configurar.
> O app é o dono dos dados; o Home Assistant mostra e altera o que está nele.

Integração do app próprio [Lista de compras](docs/APP.md) com o Home Assistant (HA). Funciona como a
[Shopping List oficial](https://www.home-assistant.io/integrations/shopping_list/), com sugestões do cadastro enquanto
se digita, quantidade, unidade, marca, várias listas e os gastos do mês.

![Cartão no celular](docs/imagens/cartao.png)

## O que aparece no HA

| Item | Para que serve |
|---|---|
| Cartão **Lista de compras** | Trocar de lista, criar lista, adicionar com sugestões e último preço pago, alterar, remover e, se quiser, marcar |
| Uma lista de tarefas por lista aberta | Aparece em "Listas de tarefas", na voz (Assist) e em automações. Some quando a lista é concluída no app |
| **Gasto do mês**, **do mês anterior** e **por mercado** | Sensores em reais, com estatísticas de longo prazo para gráficos |
| **Última compra** | Total, data, mercado e itens |
| **Último aviso do app** | Diagnóstico: vazio quer dizer que os avisos na hora não estão ligados |

## Instalação

Requer Home Assistant 2026.10 ou mais novo e o app com a integração ligada (`CHAVE_INTEGRACAO` no `.env` dele).

1. **Copiar os arquivos.** Pelo HACS (chamado Marketplace desde o HA 2026.11): menu ⋮ > Repositórios personalizados >
   `https://github.com/brunostavares/ha-lista-compras`, tipo Integração. Depois, baixar "Lista de compras".
   À mão: copiar `custom_components/lista_compras` para `config/custom_components/`.
2. **Reiniciar o HA.**
3. **Conectar.** Configurações > Dispositivos e serviços > Adicionar integração > Lista de compras. Informar o endereço do app
   (`http://127.0.0.1:3010` quando os dois estão no mesmo servidor e o HA usa a rede do host) e a chave.
4. **Ligar os avisos.** A última tela mostra uma linha `AVISO_URL=...`. Copiar para o `.env` do app e rodar `docker compose up -d` nele.
   O endereço precisa ser alcançável pelo app: se aparecer `127.0.0.1` ou um nome, trocar pelo IP do HA na rede local.
   Sem este passo, as mudanças chegam em até 5 minutos.
5. **Pôr o cartão no painel.** Editar painel > Adicionar cartão > Lista de compras. Não é preciso cadastrar recurso.

Para ver a linha `AVISO_URL` de novo ou trocar endereço e chave: Dispositivos e serviços > Lista de compras > Reconfigurar.

## Cartão

```yaml
type: custom:lista-compras-card
title: Compras            # opcional
entity: todo.lista_de_compras_semana   # opcional: fixa uma lista. Vazio mostra todas, com "Nova lista"
hide_completed: false     # opcional
hide_create: false        # opcional
show_checkbox: false      # opcional: caixa para marcar e desmarcar itens
```

Tudo isso também se configura pela tela.

## Comportamentos que vale conhecer

- **O cartão não tem caixa de marcar**, a não ser com `show_checkbox: true`. A lista de tarefas nativa sempre tem.
- **Marcar tira o item da lista do app.** Quem estiver no mercado deixa de vê-lo. No HA ele continua em "concluídos" e, se desmarcado,
  volta para o app.
- **Marcar não registra gasto.** Preço e mercado só entram pelo modo comprar do app.
- **Item comprado no app** aparece concluído e não pode ser desmarcado no HA. Limpar os concluídos não apaga compras.
- **Na lista de tarefas nativa**, quantidade e marca ficam na descrição: `2 kg` ou `2 kg · Camil`. Ela não tem sugestões; só o cartão tem.
- **Produto fora do cadastro** é aceito e fica "Para revisar" no app.
- **Diferenças da oficial:** não dá para reordenar itens, porque o app não guarda ordem.

## Automações

| Ação | O que faz |
|---|---|
| `lista_compras.adicionar_item` | Adiciona um produto. Sem `lista`, usa a aberta mais nova |
| `lista_compras.alterar_item` | Muda produto, quantidade, unidade ou marca |
| `lista_compras.criar_lista` | Cria uma lista |
| `lista_compras.consultar_compras` | Devolve o que foi comprado em um período |
| `lista_compras.consultar_gastos` | Devolve os totais de um mês por mercado, categoria e produto |

Marcar e remover usam as ações nativas `todo.update_item` e `todo.remove_item`.
Eventos: `lista_compras_compra_registrada` (cada item) e `lista_compras_compra_finalizada` (a ida ao mercado inteira, com `itens`).

Exemplos prontos: [painel de gastos](exemplos/painel-gastos.yaml) e [automações](exemplos/automacoes.yaml).

## Segurança

A chave fica só no servidor do HA: o cartão fala com o HA, e o HA fala com o app. O webhook dos avisos aceita apenas `POST` vindo da rede local.
O diagnóstico baixado pela tela não inclui a chave, o webhook nem os produtos.

## Desenvolvimento

Estrutura, testes e como publicar: [docs/DESENVOLVIMENTO.md](docs/DESENVOLVIMENTO.md). Mudanças: [CHANGELOG.md](CHANGELOG.md).
