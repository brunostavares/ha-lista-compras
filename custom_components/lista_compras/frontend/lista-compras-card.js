/**
 * Cartão "Lista de compras": parecido com o cartão oficial de lista de tarefas,
 * com sugestões do cadastro enquanto se digita, quantidade, unidade e marca.
 * Sem dependências e sem etapa de compilação. Só fala com o Home Assistant.
 */
const DOMINIO = "lista_compras";
const UNIDADES = ["un", "kg", "L", "pct", "cx", "dz"];
const PAUSA_DIGITACAO = 200;

const TEXTOS = {
  pt: {
    nome: "Lista de compras",
    descricao: "Lista de compras com sugestões ao digitar, quantidade e marca",
    adicionar_item: "Adicionar item", adicionar: "Adicionar", a_comprar: "Itens a comprar:", concluidos: "Itens concluídos",
    vazia: "Nada para comprar.", limpar: "Limpar concluídos", limpar_pergunta: "Limpar os itens concluídos?",
    limpar_texto: "Eles deixam de aparecer aqui. As compras registradas no app não mudam.",
    quantidade: "Quantidade", unidade: "Unidade", marca: "Marca", opcional: "opcional", produto: "Produto", menos: "Diminuir", mais: "Aumentar",
    na_lista: "já na lista", editar: "Alterar item", salvar: "Salvar", remover: "Remover", cancelar: "Cancelar",
    nova_lista: "Nova lista", nome_lista: "Nome da lista", criar: "Criar", listas: "Listas",
    sem_listas: "Nenhuma lista aberta. Crie a primeira.", sem_entidade: "Esta lista foi concluída ou não existe mais.",
    indisponivel: "O app da lista de compras não está respondendo.", comprado: "comprado", qtd_invalida: "Informe uma quantidade válida.",
    c_entity: "Lista", c_entity_ajuda: "Vazio mostra todas as listas abertas, com botão para criar outra.", c_title: "Título",
    c_hide_completed: "Esconder os concluídos", c_hide_create: "Esconder o campo de adicionar", c_show_checkbox: "Permitir marcar e desmarcar itens",
  },
  en: {
    nome: "Shopping list (Lista de compras)",
    descricao: "Shopping list with suggestions as you type, quantity and brand",
    adicionar_item: "Add item", adicionar: "Add", a_comprar: "To buy:", concluidos: "Completed items",
    vazia: "Nothing to buy.", limpar: "Clear completed", limpar_pergunta: "Clear completed items?",
    limpar_texto: "They will no longer show here. Purchases recorded in the app don't change.",
    quantidade: "Quantity", unidade: "Unit", marca: "Brand", opcional: "optional", produto: "Product", menos: "Decrease", mais: "Increase",
    na_lista: "on the list", editar: "Change item", salvar: "Save", remover: "Remove", cancelar: "Cancel",
    nova_lista: "New list", nome_lista: "List name", criar: "Create", listas: "Lists",
    sem_listas: "No open lists. Create the first one.", sem_entidade: "This list was completed or no longer exists.",
    indisponivel: "The shopping list app is not responding.", comprado: "bought", qtd_invalida: "Enter a valid quantity.",
    c_entity: "List", c_entity_ajuda: "Leave empty to show every open list and a button to create one.", c_title: "Title",
    c_hide_completed: "Hide completed items", c_hide_create: "Hide the add field", c_show_checkbox: "Allow checking and unchecking items",
  },
};
const textos = (idioma) => TEXTOS[(idioma || navigator.language || "").toLowerCase().startsWith("pt") ? "pt" : "en"];

const ICONES = {
  mais: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  limpar: "M15,16H19V18H15V16M15,8H22V10H15V8M15,12H21V14H15V12M3,18A2,2 0 0,0 5,20H11A2,2 0 0,0 13,18V8H3V18M14,5H11L10,4H6L5,5H2V7H14V5Z",
};

/** Cria um elemento. Texto sempre entra como texto, nunca como HTML. */
function h(tag, props = {}, ...filhos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k in el && k !== "role" && k !== "list") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...filhos.flat().filter((f) => f !== null && f !== undefined && f !== false));
  return el;
}
function icone(nome) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  p.setAttribute("d", ICONES[nome]);
  svg.append(p);
  return svg;
}
const lerQuantidade = (t) => {
  const n = Number(String(t).trim().replace(",", "."));
  return n > 0 && n <= 9999 ? Math.round(n * 1000) / 1000 : null;
};

const ESTILO = `
  :host { display: block; }
  ha-card { height: 100%; box-sizing: border-box; overflow: hidden auto; color: var(--primary-text-color); }
  [hidden] { display: none !important; }
  button, input, select { font: inherit; color: inherit; }
  button { cursor: pointer; border: 0; background: none; padding: 0; touch-action: manipulation; }
  :is(button, input, select):focus-visible { outline: 2px solid var(--primary-color); outline-offset: 1px; }
  :disabled { opacity: .5; cursor: default; }
  svg { width: 24px; height: 24px; fill: currentColor; display: block; }
  .listas { display: flex; gap: 8px; overflow-x: auto; padding: 16px 16px 2px; scrollbar-width: none; }
  .listas button { flex: none; min-height: 36px; padding: 0 14px; border: 1px solid var(--divider-color); border-radius: 18px; }
  .listas button[aria-pressed=true] { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  .listas .nova { display: flex; align-items: center; gap: 4px; padding-left: 8px; color: var(--primary-color); }
  .listas .nova svg { width: 20px; height: 20px; }
  .adicionar { padding: 16px 16px 0; }
  .entrada { display: flex; align-items: center; border: 1px solid var(--input-outlined-idle-border-color, var(--divider-color)); border-radius: 8px; }
  .entrada:focus-within { border-color: var(--primary-color); box-shadow: 0 0 0 1px var(--primary-color); }
  .entrada input { flex: 1; min-width: 0; min-height: 48px; padding: 0 14px; border: 0; background: none; font-size: 16px; }
  .entrada input:focus-visible { outline: none; }
  .entrada button { width: 44px; height: 44px; display: grid; place-items: center; margin-right: 2px; color: var(--primary-color); }
  .sugestoes { list-style: none; margin: 4px 0 0; padding: 0; border: 1px solid var(--divider-color); border-radius: 8px; overflow: hidden; }
  .sugestoes li { display: flex; justify-content: space-between; align-items: center; gap: 12px; min-height: 44px; padding: 6px 14px; box-sizing: border-box; cursor: pointer; }
  .sugestoes li + li { border-top: 1px solid var(--divider-color); }
  .sugestoes li[aria-selected=true], .sugestoes li:active { background: rgba(var(--rgb-primary-color, 3, 169, 244), .15); }
  .sugestoes span { overflow-wrap: anywhere; }
  .sugestoes small { flex: none; max-width: 55%; text-align: right; color: var(--secondary-text-color); }
  .detalhes { display: grid; grid-template-columns: auto 1fr; gap: 10px; margin-top: 10px; }
  .detalhes .largo { grid-column: 1 / -1; }
  .campo { display: block; min-width: 0; }
  .campo > span { display: block; margin-bottom: 4px; font-size: 13px; color: var(--secondary-text-color); }
  .campo input, .campo select { width: 100%; box-sizing: border-box; min-height: 44px; padding: 0 12px; border: 1px solid var(--divider-color); border-radius: 8px; background: var(--card-background-color); font-size: 16px; }
  .passo { display: grid; grid-template-columns: 44px 64px 44px; }
  .passo input { border-radius: 0; border-inline: 0; padding: 0 2px; text-align: center; }
  .passo button { border: 1px solid var(--divider-color); font-size: 20px; }
  .passo button:first-child { border-radius: 8px 0 0 8px; }
  .passo button:last-child { border-radius: 0 8px 8px 0; }
  .btn { min-height: 44px; padding: 0 16px; border-radius: 22px; font-weight: 500; color: var(--primary-color); }
  .btn.cheio { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .btn.perigo { color: var(--error-color); }
  .cabecalho { display: flex; align-items: center; justify-content: space-between; min-height: 40px; padding: 8px 16px 0; }
  .cabecalho h2 { margin: 0; font-size: inherit; font-weight: 500; }
  .cabecalho.destaque h2 { font-size: 20px; font-weight: 700; }
  .cabecalho button { width: 40px; height: 40px; display: grid; place-items: center; color: var(--secondary-text-color); }
  .divisor { height: 1px; margin: 8px 0; background: var(--divider-color); }
  .itens { list-style: none; margin: 0; padding: 0 0 8px; }
  .itens li { display: flex; align-items: center; padding-left: 8px; }
  .marca-item { flex: none; display: grid; place-items: center; width: 44px; height: 48px; cursor: pointer; }
  .marca-item input { width: 20px; height: 20px; margin: 0; accent-color: var(--primary-color); cursor: inherit; }
  .texto { flex: 1; min-width: 0; min-height: 48px; padding: 6px 16px 6px 8px; text-align: left; }
  .marca-item + .texto, .ponto + .texto { padding-left: 4px; }
  .ponto { flex: none; align-self: flex-start; width: 8px; height: 8px; margin: 13px 8px 0 10px; border-radius: 50%; background: var(--primary-color); }
  .concluido .ponto { background: var(--secondary-text-color); }
  .texto span, .texto small { display: block; overflow-wrap: anywhere; }
  .texto small { color: var(--secondary-text-color); font-size: 14px; }
  .concluido .texto span { text-decoration: line-through; color: var(--secondary-text-color); }
  .texto:disabled { opacity: 1; }
  .recado { margin: 0; padding: 16px; color: var(--secondary-text-color); }
  dialog { width: min(420px, calc(100vw - 32px)); box-sizing: border-box; padding: 20px; border: 0; border-radius: 16px; background: var(--ha-dialog-surface-background, var(--card-background-color)); color: var(--primary-text-color); }
  dialog::backdrop { background: rgba(0, 0, 0, .5); }
  dialog h2 { margin: 0 0 14px; font-size: 20px; font-weight: 500; }
  dialog p { margin: 0 0 14px; color: var(--secondary-text-color); }
  dialog .campo { margin-bottom: 12px; }
  dialog .lado { display: grid; grid-template-columns: auto 1fr; gap: 10px; }
  .erro { color: var(--error-color); }
  .acoes { display: flex; justify-content: flex-end; gap: 4px; margin-top: 4px; }
  .acoes .perigo:first-child { margin-right: auto; }
`;

let contador = 0;

class ListaComprasCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    const t = textos(document.querySelector("home-assistant")?.hass?.locale?.language);
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "entity", selector: { entity: { filter: { integration: DOMINIO, domain: "todo" } } } },
        { name: "hide_completed", selector: { boolean: {} } },
        { name: "hide_create", selector: { boolean: {} } },
        { name: "show_checkbox", selector: { boolean: {} } },
      ],
      computeLabel: (campo) => t[`c_${campo.name}`],
      computeHelper: (campo) => t[`c_${campo.name}_ajuda`],
    };
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._itens = null;
    this._ocupados = new Set();
  }

  setConfig(config) {
    if (config.entity && !String(config.entity).startsWith("todo.")) {
      throw new Error("entity: todo.*");
    }
    this._config = config;
    this._pronto = false;
    if (this._hass) this._atualizar();
  }

  set hass(hass) {
    const antes = this._hass;
    this._hass = hass;
    // O HA entrega um objeto novo a cada mudança de qualquer entidade: só redesenha se for das listas.
    if (antes && this._pronto && antes.locale === hass.locale && antes.connection === hass.connection
      && antes.entities === hass.entities && this._vigiadas.every((id) => antes.states[id] === hass.states[id])) return;
    this._atualizar();
  }

  connectedCallback() {
    if (this._hass) this._atualizar();
  }

  disconnectedCallback() {
    clearTimeout(this._pausa);
    this._parar();
  }

  getCardSize() {
    return 3 + Math.min(this._itens?.length ?? 3, 10);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  // ---------- estado ----------

  /** Listas abertas, da mais nova para a mais antiga. */
  _listas() {
    const { entities, states } = this._hass;
    return Object.values(entities)
      .filter((e) => e.platform === DOMINIO && e.entity_id.startsWith("todo.") && states[e.entity_id])
      .map((e) => ({ id: e.entity_id, estado: states[e.entity_id] }))
      .sort((a, b) => (b.estado.attributes.lista_id ?? 0) - (a.estado.attributes.lista_id ?? 0));
  }

  _nomeLista({ id, estado }) {
    const aparelho = this._hass.devices?.[this._hass.entities[id]?.device_id];
    const prefixo = `${aparelho?.name_by_user || aparelho?.name || ""} `;
    const nome = estado.attributes.friendly_name || id;
    return nome.startsWith(prefixo) ? nome.slice(prefixo.length) : nome;
  }

  _atualizar() {
    this._t = textos(this._hass.locale?.language);
    if (!this._pronto) this._montar();
    const listas = this._listas();
    this._vigiadas = [...listas.map((l) => l.id), ...(this._config.entity ? [this._config.entity] : [])];

    let escolhida = this._config.entity;
    if (!escolhida) {
      const nova = this._esperada && listas.find((l) => l.estado.attributes.lista_id === this._esperada);
      if (nova) { this._escolhida = nova.id; this._esperada = undefined; }
      if (!listas.some((l) => l.id === this._escolhida)) this._escolhida = listas[0]?.id;
      escolhida = this._escolhida;
      this._desenharListas(listas);
    }
    const estado = escolhida && this._hass.states[escolhida];
    this._disponivel = !!estado && estado.state !== "unavailable";
    if (this._entidade !== escolhida || (this._disponivel && !this._assinatura) || !this._disponivel) {
      this._parar();
      if (this._entidade !== escolhida) this._itens = null;
      this._entidade = escolhida;
      if (this._disponivel && this.isConnected) this._assinar();
    }
    const t = this._t;
    this._recado.textContent = !escolhida ? t.sem_listas : !estado ? t.sem_entidade : !this._disponivel ? t.indisponivel : "";
    this._recado.hidden = !this._recado.textContent;
    this._area.hidden = !!this._config.hide_create || !this._disponivel;
    this._corpo.hidden = !this._disponivel;
    this._desenharItens();
  }

  async _assinar() {
    const marca = (this._assinatura = {});
    try {
      const parar = await this._hass.connection.subscribeMessage(
        ({ itens }) => { if (this._assinatura === marca) { this._itens = itens; this._desenharItens(); } },
        { type: `${DOMINIO}/assinar`, entity_id: this._entidade },
      );
      if (this._assinatura === marca) marca.parar = parar;
      else parar();
    } catch (e) {
      // Tenta de novo na próxima mudança de estado; a lista pode estar nascendo ou sumindo.
      if (this._assinatura === marca) this._assinatura = undefined;
      console.warn("lista-compras-card:", e?.message ?? e);
    }
  }

  _parar() {
    this._assinatura?.parar?.();
    this._assinatura = undefined;
  }

  // ---------- desenho ----------

  /** Parte fixa: não é refeita a cada atualização, para não perder o que está sendo digitado. */
  _montar() {
    const t = this._t;
    this._pronto = true;
    this._parar();
    this._chips = h("div", { className: "listas", role: "group", "aria-label": t.listas, hidden: !!this._config.entity });
    this._recado = h("p", { className: "recado", role: "status" });
    this._corpo = h("div");
    this._area = this._montarAdicionar();
    this._dialogo = h("dialog", { onclick: (e) => { if (e.target === this._dialogo) this._dialogo.close(); } });
    const cartao = h("ha-card", {}, this._chips, this._area, this._recado, this._corpo);
    if (this._config.title) cartao.header = this._config.title;
    this.shadowRoot.replaceChildren(h("style", { textContent: ESTILO }), cartao, this._dialogo);
  }

  _desenharListas(listas) {
    this._chips.replaceChildren(
      ...listas.map((l) => h("button", {
        type: "button", textContent: this._nomeLista(l), "aria-pressed": String(l.id === this._escolhida),
        onclick: () => { this._escolhida = l.id; this._limparEntrada(); this._atualizar(); },
      })),
      h("button", { type: "button", className: "nova", onclick: () => this._abrirNovaLista() }, icone("mais"), this._t.nova_lista),
    );
  }

  _numero(n, casas = 3) {
    return new Intl.NumberFormat(this._hass.locale?.language, { maximumFractionDigits: casas }).format(n);
  }

  _desenharItens() {
    if (!this._itens || !this._disponivel) { this._corpo.replaceChildren(); return; }
    const t = this._t;
    // Redesenhar troca os elementos: devolve o foco a quem estava usando o teclado.
    const foco = this.shadowRoot.activeElement?.dataset?.foco;
    const pendentes = this._itens.filter((i) => !i.concluido);
    const feitos = this._config.hide_completed ? [] : this._itens.filter((i) => i.concluido);
    this._corpo.replaceChildren(
      pendentes.length ? h("div", { className: "cabecalho destaque" }, h("h2", { textContent: t.a_comprar })) : h("p", { className: "recado", textContent: t.vazia }),
      h("ul", { className: "itens" }, pendentes.map((i) => this._linha(i))),
      ...(feitos.length ? [
        h("div", { className: "divisor" }),
        h("div", { className: "cabecalho" }, h("h2", { textContent: t.concluidos }),
          h("button", { type: "button", title: t.limpar, "aria-label": t.limpar, onclick: () => this._abrirLimpar(feitos) }, icone("limpar"))),
        h("ul", { className: "itens" }, feitos.map((i) => this._linha(i))),
      ] : []),
    );
    if (foco) this._corpo.querySelector(`[data-foco="${CSS.escape(foco)}"]`)?.focus();
  }

  _linha(i) {
    const partes = [`${this._numero(i.quantidade)} ${i.unidade}`, i.marca, i.comprado && this._t.comprado].filter(Boolean);
    // Marcar é opcional: tira o item da lista de quem está no mercado.
    const caixa = this._config.show_checkbox && h("input", {
      type: "checkbox", checked: i.concluido, disabled: i.comprado || this._ocupados.has(i.uid), "aria-label": i.produto,
      onchange: () => this._alternar(i),
    });
    const texto = h("button", { type: "button", className: "texto", disabled: i.concluido, onclick: () => this._abrirEdicao(i) },
      h("span", { textContent: i.produto }), h("small", { textContent: partes.join(" · ") }));
    if (caixa) caixa.dataset.foco = `c${i.uid}`;
    texto.dataset.foco = `t${i.uid}`;
    return h("li", { className: i.concluido ? "concluido" : "" }, caixa ? h("label", { className: "marca-item" }, caixa) : h("span", { className: "ponto" }), texto);
  }

  // ---------- adicionar com sugestões ----------

  /** Campo com sugestões do cadastro. `aoEscolher` recebe a sugestão inteira. */
  _campoBusca({ tipo, rotulo, placeholder, aoEscolher, aoDigitar, aoReceber, aoConfirmar }) {
    const id = `lc-${++contador}`;
    const lista = h("ul", { className: "sugestoes", id, role: "listbox", hidden: true, "aria-label": placeholder ?? rotulo });
    let achados = [];
    let ativa = -1;
    let pedido = 0;
    let pausa;
    const entrada = h("input", {
      type: "text", maxLength: tipo === "marca" ? 60 : 80, autocomplete: "off", autocapitalize: "sentences", spellcheck: false, placeholder,
      enterKeyHint: "done", role: "combobox", "aria-label": placeholder ?? rotulo, "aria-autocomplete": "list", "aria-expanded": "false", "aria-controls": id,
      oninput: () => {
        aoDigitar?.();
        clearTimeout(pausa);
        const termo = entrada.value.trim();
        if (!termo) return fechar();
        pausa = this._pausa = setTimeout(() => buscar(termo), PAUSA_DIGITACAO);
      },
      onkeydown: (e) => {
        if (e.isComposing) return;
        if (e.key === "Enter") {
          e.preventDefault();
          if (ativa >= 0) escolher(achados[ativa]);
          else { fechar(); aoConfirmar?.(); }
        } else if (e.key === "Escape" && !lista.hidden) { e.preventDefault(); e.stopPropagation(); fechar(); }
        else if ((e.key === "ArrowDown" || e.key === "ArrowUp") && achados.length) {
          e.preventDefault();
          ativa = (ativa + (e.key === "ArrowDown" ? 1 : achados.length + (ativa < 0 ? 0 : -1))) % achados.length;
          marcar();
        }
      },
      onblur: () => fechar(),
    });
    const fechar = () => {
      clearTimeout(pausa);
      pedido++;
      achados = []; ativa = -1;
      lista.hidden = true;
      entrada.setAttribute("aria-expanded", "false");
      entrada.removeAttribute("aria-activedescendant");
    };
    const marcar = () => {
      [...lista.children].forEach((li, n) => li.setAttribute("aria-selected", String(n === ativa)));
      entrada.setAttribute("aria-activedescendant", ativa >= 0 ? `${id}-${ativa}` : "");
    };
    const escolher = (s) => { fechar(); entrada.value = s.nome; aoEscolher?.(s); };
    const buscar = async (termo) => {
      const meu = ++pedido;
      let r;
      try {
        r = await this._hass.callWS({ type: `${DOMINIO}/sugestoes`, termo, tipo, entity_id: this._entidade });
      } catch { r = []; } // Sem sugestão ainda dá para adicionar; o erro de verdade aparece ao gravar.
      if (meu !== pedido) return; // Chegou depois de outra tecla.
      achados = r; ativa = -1;
      aoReceber?.(r);
      lista.replaceChildren(...r.map((s, n) => h("li", {
        id: `${id}-${n}`, role: "option", "aria-selected": "false",
        // Impede o campo de perder o foco antes do toque virar escolha.
        onpointerdown: (e) => e.preventDefault(), onmousedown: (e) => e.preventDefault(), onclick: () => escolher(s),
      }, h("span", { textContent: s.nome }), h("small", { textContent: this._resumo(s) }))));
      lista.hidden = !r.length;
      entrada.setAttribute("aria-expanded", String(!!r.length));
    };
    return { entrada, lista, fechar };
  }

  /** Ex.: "já na lista · R$ 8,90/pct · Extra · 20/12" */
  _resumo(s) {
    const u = s.ultima_compra;
    const partes = [s.na_lista && this._t.na_lista];
    if (u) {
      const preco = new Intl.NumberFormat(this._hass.locale?.language, { style: "currency", currency: "BRL" }).format(u.preco_unitario);
      const [, mes, dia] = u.data.split("-");
      partes.push(`${preco}/${u.unidade}`, u.mercado, `${dia}/${mes}`);
    }
    return partes.filter(Boolean).join(" · ");
  }

  _camposQuantidade(quantidade = 1, unidade = "un") {
    const t = this._t;
    const qtd = h("input", { type: "text", inputMode: "decimal", value: String(quantidade).replace(".", ","), "aria-label": t.quantidade, onfocus: () => qtd.select() });
    const somar = (n) => {
      const atual = lerQuantidade(qtd.value) ?? 0;
      const novo = Math.round((atual + n) * 1000) / 1000;
      if (novo > 0) qtd.value = String(novo).replace(".", ",");
    };
    const un = h("select", { "aria-label": t.unidade }, UNIDADES.map((u) => h("option", { value: u, textContent: u })));
    un.value = unidade;
    const passo = h("div", { className: "passo" },
      h("button", { type: "button", textContent: "−", "aria-label": t.menos, onclick: () => somar(-1) }), qtd,
      h("button", { type: "button", textContent: "+", "aria-label": t.mais, onclick: () => somar(1) }));
    return {
      qtd, un,
      passo: h("div", { className: "campo" }, h("span", { textContent: t.quantidade }), passo),
      unidade: h("label", { className: "campo" }, h("span", { textContent: t.unidade }), un),
    };
  }

  _campoMarca(valor, aoConfirmar) {
    const t = this._t;
    const marca = this._campoBusca({ tipo: "marca", rotulo: t.marca, aoConfirmar });
    marca.entrada.value = valor ?? "";
    marca.bloco = h("div", { className: "campo largo" }, h("span", { textContent: `${t.marca} (${t.opcional})` }), marca.entrada, marca.lista);
    return marca;
  }

  _montarAdicionar() {
    const t = this._t;
    // Sem mexer na unidade, vale a do cadastro, decidida pelo app.
    let unidadeEscolhida = false;
    const q = this._camposQuantidade();
    q.un.addEventListener("change", () => { unidadeEscolhida = true; });
    const adicionar = () => this._adicionar({ produto, q, marca, unidade: unidadeEscolhida ? q.un.value : undefined });
    const marca = this._campoMarca("", adicionar);
    const detalhes = h("div", { className: "detalhes", hidden: true }, q.passo, q.unidade, marca.bloco,
      h("button", { type: "button", className: "btn cheio largo", textContent: t.adicionar, onclick: adicionar }));
    q.qtd.addEventListener("keydown", (e) => { if (e.key === "Enter") adicionar(); });
    const produto = this._campoBusca({
      tipo: "produto", placeholder: t.adicionar_item, aoConfirmar: adicionar,
      aoDigitar: () => {
        detalhes.hidden = !produto.entrada.value.trim();
        if (!unidadeEscolhida) q.un.value = "un";
      },
      // Nome digitado por inteiro: mostra a unidade que o app vai usar.
      aoReceber: (r) => {
        const igual = r.find((s) => s.nome.toLowerCase() === produto.entrada.value.trim().toLowerCase());
        if (igual && !unidadeEscolhida) q.un.value = igual.unidade;
      },
      aoEscolher: (s) => {
        detalhes.hidden = false;
        q.un.value = s.unidade;
        unidadeEscolhida = true;
      },
    });
    this._limparEntrada = () => {
      produto.fechar(); marca.fechar();
      produto.entrada.value = ""; marca.entrada.value = "";
      q.qtd.value = "1"; q.un.value = "un";
      unidadeEscolhida = false;
      detalhes.hidden = true;
    };
    return h("div", { className: "adicionar" },
      h("div", { className: "entrada" }, produto.entrada,
        h("button", { type: "button", title: t.adicionar_item, "aria-label": t.adicionar_item, onclick: adicionar }, icone("mais"))),
      produto.lista, detalhes);
  }

  async _adicionar({ produto, q, marca, unidade }) {
    const nome = produto.entrada.value.trim();
    if (!nome) { produto.entrada.focus(); return; }
    if (this._adicionando) return;
    const quantidade = lerQuantidade(q.qtd.value);
    if (!quantidade) { this._avisar(this._t.qtd_invalida); q.qtd.focus(); return; }
    this._adicionando = true;
    const dados = { lista: this._entidade, produto: nome, quantidade };
    if (unidade) dados.unidade = unidade;
    if (marca.entrada.value.trim()) dados.marca = marca.entrada.value.trim();
    // Só limpa depois de gravar: se falhar, o que foi digitado continua no campo.
    if (await this._acao(DOMINIO, "adicionar_item", dados)) {
      this._limparEntrada();
      produto.entrada.focus();
    }
    this._adicionando = false;
  }

  // ---------- ações ----------

  _avisar(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
  }

  /** Chama uma ação do HA. Devolve se deu certo; o erro aparece no aviso do próprio HA. */
  async _acao(dominio, acao, dados, resposta = false) {
    try {
      const r = await this._hass.callService(dominio, acao, dados, undefined, false, resposta);
      return r?.response ?? true;
    } catch (e) {
      this._avisar(e?.message || String(e));
      return false;
    }
  }

  async _alternar(i) {
    this._ocupados.add(i.uid);
    this._desenharItens();
    await this._acao("todo", "update_item", { entity_id: this._entidade, item: i.uid, status: i.concluido ? "needs_action" : "completed" });
    this._ocupados.delete(i.uid);
    this._desenharItens();
  }

  _abrirDialogo(titulo, conteudo, botoes, aoEnviar) {
    const form = h("form", { onsubmit: async (e) => {
      e.preventDefault();
      if (this._enviando) return;
      this._enviando = true;
      const fechar = await aoEnviar();
      this._enviando = false;
      if (fechar) this._dialogo.close();
    } }, h("h2", { textContent: titulo }), ...conteudo, h("div", { className: "acoes" }, ...botoes));
    this._dialogo.replaceChildren(form);
    this._dialogo.setAttribute("aria-label", titulo);
    this._dialogo.showModal();
    return form;
  }

  _botaoCancelar() {
    return h("button", { type: "button", className: "btn", textContent: this._t.cancelar, onclick: () => this._dialogo.close() });
  }

  _abrirEdicao(i) {
    const t = this._t;
    const enviar = () => form.requestSubmit();
    const produto = this._campoBusca({ tipo: "produto", rotulo: t.produto, aoConfirmar: enviar, aoEscolher: (s) => { q.un.value = s.unidade; } });
    produto.entrada.value = i.produto;
    const q = this._camposQuantidade(i.quantidade, i.unidade);
    const marca = this._campoMarca(i.marca, enviar);
    const erro = h("p", { className: "erro", role: "alert", hidden: true });
    const form = this._abrirDialogo(t.editar, [
      h("div", { className: "campo" }, h("span", { textContent: t.produto }), produto.entrada, produto.lista),
      h("div", { className: "lado" }, q.passo, q.unidade), marca.bloco, erro,
    ], [
      h("button", { type: "button", className: "btn perigo", textContent: t.remover, onclick: async () => {
        if (await this._acao("todo", "remove_item", { entity_id: this._entidade, item: [i.uid] })) this._dialogo.close();
      } }),
      this._botaoCancelar(),
      h("button", { type: "submit", className: "btn cheio", textContent: t.salvar }),
    ], async () => {
      const quantidade = lerQuantidade(q.qtd.value);
      if (!quantidade || !produto.entrada.value.trim()) {
        erro.textContent = t.qtd_invalida;
        erro.hidden = false;
        return false;
      }
      return this._acao(DOMINIO, "alterar_item", {
        lista: this._entidade, item: i.uid, produto: produto.entrada.value.trim(), quantidade, unidade: q.un.value, marca: marca.entrada.value.trim() || null,
      });
    });
  }

  _abrirNovaLista() {
    const t = this._t;
    const nome = h("input", { type: "text", maxLength: 80, required: true, autocomplete: "off", enterKeyHint: "done" });
    this._abrirDialogo(t.nova_lista, [h("label", { className: "campo" }, h("span", { textContent: t.nome_lista }), nome)],
      [this._botaoCancelar(), h("button", { type: "submit", className: "btn cheio", textContent: t.criar })],
      async () => {
        if (!nome.value.trim()) return false;
        const r = await this._acao(DOMINIO, "criar_lista", { nome: nome.value.trim() }, true);
        if (r) { this._esperada = r.lista_id; this._atualizar(); }
        return !!r;
      });
    nome.focus();
  }

  _abrirLimpar(feitos) {
    const t = this._t;
    this._abrirDialogo(t.limpar_pergunta, [h("p", { textContent: t.limpar_texto })],
      [this._botaoCancelar(), h("button", { type: "submit", className: "btn cheio", textContent: t.limpar })],
      () => this._acao("todo", "remove_item", { entity_id: this._entidade, item: feitos.map((i) => i.uid) }));
  }
}

if (!customElements.get("lista-compras-card")) {
  customElements.define("lista-compras-card", ListaComprasCard);
  const t = textos();
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "lista-compras-card",
    name: t.nome,
    description: t.descricao,
    preview: true,
    getEntitySuggestion: (hass, entityId) => (hass.entities?.[entityId]?.platform === DOMINIO && entityId.startsWith("todo.")
      ? { config: { type: "custom:lista-compras-card", entity: entityId } } : null),
  });
}
