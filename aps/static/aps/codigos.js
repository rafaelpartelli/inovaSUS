// CIAP-2, CID-10 e SIGTAP: sugestões ao digitar e caixa de seleção.
// Sem JavaScript, os campos continuam aceitando o código digitado.
(() => {
  const letras = (texto) => texto.split(" ").map((x) => [x, "Capítulo " + x]);
  const TIPOS = {
    ciap: { titulo: "CIAP-2", capitulos: letras("A B D F H K L N P R S T U W X Y Z") },
    cid: { titulo: "CID-10", capitulos: letras("A B C D E F G H I J K L M N O P Q R S T Z") },
    exame: { titulo: "Exames (SIGTAP)", capitulos: [["02", "Diagnóstico"], ["0202", "Laboratório"], ["0203", "Citopatologia"], ["0204", "Raios X e mamografia"], ["0205", "Ultrassom"], ["0211", "Métodos diagnósticos"], ["0214", "Testes rápidos"]] },
    oci: { titulo: "OCI (SIGTAP grupo 09)", capitulos: [["09", "Oferta de Cuidado Integrado"]] },
    procedimento: { titulo: "Procedimentos (SIGTAP)", capitulos: [["01", "Promoção e prevenção"], ["02", "Diagnóstico"], ["0301", "Consultas e atendimentos"], ["0303", "Tratamentos clínicos"], ["0307", "Odontologia"], ["0401", "Pequenas cirurgias"]] },
  };

  const criar = (marca, atributos = {}, texto = "") => {
    const no = document.createElement(marca);
    Object.entries(atributos).forEach(([k, v]) => no.setAttribute(k, v));
    no.textContent = texto;
    return no;
  };
  const buscar = async (tipo, texto, capitulo = "") => {
    const parametros = new URLSearchParams({ t: tipo, q: texto, c: capitulo });
    const resposta = await fetch(`/aps/codigos/?${parametros}`);
    return resposta.ok ? (await resposta.json()).itens : [];
  };
  const atrasar = (funcao) => {
    let espera;
    return () => {
      clearTimeout(espera);
      espera = setTimeout(funcao, 200);
    };
  };
  const avisar = (campo) => campo.dispatchEvent(new Event("input", { bubbles: true }));

  // Caixa única, reaproveitada por todos os campos.
  const caixa = criar("dialog", { class: "seletor" });
  const titulo = criar("h2");
  const pesquisa = criar("input", { type: "search", placeholder: "Nome ou código", "aria-label": "Buscar" });
  const capitulos = criar("select", { "aria-label": "Capítulo ou grupo" });
  const itens = criar("div", { class: "seletor-itens" });
  const adicionar = criar("button", { type: "button" }, "Adicionar marcados");
  const fechar = criar("button", { type: "button", class: "secundario" }, "Fechar");
  const acoes = criar("div", { class: "seletor-acoes" });
  acoes.append(adicionar, fechar);
  caixa.append(titulo, pesquisa, capitulos, itens, acoes);
  document.body.append(caixa);

  const marcados = new Set();
  let destino;
  let pedido = 0;
  const listar = async () => {
    const atual = ++pedido;
    const resultado = await buscar(destino.dataset.codigos, pesquisa.value.trim(), capitulos.value);
    if (atual !== pedido) return;
    itens.replaceChildren(
      ...resultado.map(([codigo, nome]) => {
        const linha = criar("label");
        const marca = criar("input", { type: "checkbox", value: codigo });
        marca.checked = marcados.has(codigo);
        marca.addEventListener("change", () => (marca.checked ? marcados.add(codigo) : marcados.delete(codigo)));
        linha.append(marca, criar("strong", {}, codigo), criar("span", {}, nome));
        return linha;
      })
    );
    if (!resultado.length) itens.append(criar("p", { class: "ajuda" }, "Nada encontrado."));
  };
  pesquisa.addEventListener("input", atrasar(listar));
  pesquisa.addEventListener("keydown", (e) => e.key === "Enter" && e.preventDefault());
  capitulos.addEventListener("change", listar);
  fechar.addEventListener("click", () => caixa.close());

  const abrir = (campo) => {
    destino = campo;
    const tipo = TIPOS[campo.dataset.codigos];
    titulo.textContent = tipo.titulo;
    capitulos.replaceChildren(new Option("Mais usados", ""), ...tipo.capitulos.map(([v, r]) => new Option(r, v)));
    pesquisa.value = "";
    marcados.clear();
    itens.replaceChildren();
    caixa.showModal();
    listar();
  };

  // Linhas repetidas: o nome é prefixo-número-campo.
  const partes = (campo) => campo.name.match(/^(.*)-(\d+)-(\w+)$/);
  const linhaVazia = (campo) => {
    const [, prefixo, , nome] = partes(campo);
    const vazio = [...document.querySelectorAll(`input[name^="${prefixo}-"][name$="-${nome}"]`)].find((x) => !x.value);
    if (vazio) return vazio;
    const total = document.getElementById(`id_${prefixo}-TOTAL_FORMS`);
    const molde = document.querySelector(`template[data-lista="${prefixo}"]`);
    if (!molde || Number(total.value) >= 30) return null;
    const novo = document.createElement("template");
    novo.innerHTML = molde.innerHTML.replaceAll("__prefix__", total.value);
    const linha = novo.content.firstElementChild;
    molde.before(linha);
    total.value = Number(total.value) + 1;
    linha.querySelectorAll("input[data-codigos]").forEach(preparar);
    return linha.querySelector(`input[name$="-${nome}"]`);
  };
  const preencher = (campo, codigo) => {
    campo.value = codigo;
    const achado = partes(campo);
    if (achado) {
      const [, prefixo, numero] = achado;
      const irmao = (nome) => document.querySelector(`[name="${prefixo}-${numero}-${nome}"]`);
      if (prefixo === "problemas") irmao("avaliado").checked = true;
      if (prefixo === "exames" && !irmao("avaliado").checked) irmao("solicitado").checked = true;
    }
    avisar(campo);
  };
  adicionar.addEventListener("click", () => {
    const [primeiro, ...resto] = [...marcados];
    if (primeiro) {
      preencher(destino, primeiro);
      if (partes(destino)) {
        resto.forEach((codigo) => {
          const campo = linhaVazia(destino);
          if (campo) preencher(campo, codigo);
        });
      }
    }
    caixa.close();
  });

  function preparar(campo) {
    const lista = criar("datalist", { id: campo.id + "-lista" });
    const nome = criar("small", { class: "nome-codigo" });
    const escolher = criar("button", { type: "button", class: "secundario escolher" }, "☑ Escolher");
    campo.setAttribute("list", lista.id);
    campo.setAttribute("autocomplete", "off");
    campo.removeAttribute("maxlength");
    campo.after(escolher, lista, nome);
    escolher.addEventListener("click", () => abrir(campo));
    const consultar = async () => {
      const texto = campo.value.trim();
      if (texto.length < 2) {
        nome.textContent = "";
        return;
      }
      const achados = await buscar(campo.dataset.codigos, texto);
      lista.replaceChildren(...achados.map(([codigo, descricao]) => new Option(descricao, codigo)));
      const exato = achados.find(([codigo]) => codigo === texto.toUpperCase().replace(".", ""));
      nome.textContent = exato ? exato[1] : "";
    };
    campo.addEventListener("input", atrasar(consultar));
    consultar();
  }
  document.querySelectorAll("input[data-codigos]").forEach(preparar);

  // Exames sugeridos pelo perfil: leva os marcados para o plano.
  document.querySelectorAll("[data-sugeridos]").forEach((botao) =>
    botao.addEventListener("click", () => {
      const primeiro = document.querySelector('input[name="exames-0-codigo"]');
      if (!primeiro) return;
      const atuais = new Set([...document.querySelectorAll('input[name$="-codigo"][name^="exames-"]')].map((x) => x.value));
      document.querySelectorAll("input[data-exame]:checked").forEach((marca) => {
        if (atuais.has(marca.value)) return;
        const campo = linhaVazia(primeiro);
        if (campo) preencher(campo, marca.value);
      });
      primeiro.closest("details").open = true;
    })
  );
})();
