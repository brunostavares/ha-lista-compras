# Desenvolvimento

## Estrutura

| Arquivo em `custom_components/lista_compras` | Papel |
|---|---|
| `api.py` | Cliente HTTP do app |
| `coordinator.py` | Estado: consulta o app, guarda os itens marcados no HA e faz as escritas |
| `todo.py`, `sensor.py`, `entity.py` | Entidades |
| `services.py`, `permissoes.py` | Ações e checagem de permissão do usuário |
| `websocket.py` | Comandos do cartão: `lista_compras/assinar` e `lista_compras/sugestoes` |
| `config_flow.py` | Telas de configuração |
| `itens.py` | Descrição `2 kg · Marca` para campos, e vice-versa |
| `frontend/lista-compras-card.js` | Cartão, em JavaScript puro, sem compilação |
| `brand/` | Ícone mostrado pelo HA e pelo HACS |

O HA consulta o app quando recebe um aviso, depois de cada escrita e a cada 5 minutos. Um aviso nunca é usado como dado: só dispara a consulta.
Os itens marcados ficam em `.storage/lista_compras.<id>`, porque no app eles deixam de existir.

## Testes

Precisa de Python 3.14.

```bash
uv venv --python 3.14 && source .venv/bin/activate
uv pip install -r requirements_test.txt
ruff check . && pytest -q
```

`tests/conftest.py` tem um app falso com os mesmos formatos da API. No GitHub, `validar.yml` roda os testes e as validações oficiais do HA
(hassfest) e do HACS.

## GitHub e HACS

Repositório: https://github.com/brunostavares/ha-lista-compras. O HACS só instala de repositório público; enquanto ele for privado,
a instalação é por cópia da pasta. Para abrir ao HACS: tornar o repositório público, preencher descrição e tópicos
(por exemplo `home-assistant`, `hacs`) e criar uma versão, como `v0.1.0`.

Sem um arquivo `LICENSE`, outras pessoas podem ver o código de um repositório público, mas não têm permissão de reutilizá-lo.

## Nova versão

Subir `version` em `manifest.json` (é ela que faz os celulares baixarem o cartão novo), anotar no `CHANGELOG.md` e criar a versão no GitHub.
