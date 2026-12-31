// Sugestões de CID-10 e CIAP-2 por nome ou código. Sem JavaScript, o campo aceita o código digitado.
document.querySelectorAll("input[data-codigos]").forEach((campo) => {
  const lista = document.createElement("datalist");
  const nome = document.createElement("small");
  lista.id = campo.id + "-lista";
  nome.className = "nome-codigo";
  campo.setAttribute("list", lista.id);
  campo.setAttribute("autocomplete", "off");
  campo.removeAttribute("maxlength");
  campo.after(lista, nome);
  let espera;
  const consultar = async () => {
    const texto = campo.value.trim();
    if (texto.length < 2) return;
    const resposta = await fetch(`/aps/codigos/?t=${campo.dataset.codigos}&q=${encodeURIComponent(texto)}`);
    if (!resposta.ok) return;
    const { itens } = await resposta.json();
    lista.replaceChildren(...itens.map(([codigo, descricao]) => new Option(descricao, codigo)));
    const exato = itens.find(([codigo]) => codigo === texto.toUpperCase().replace(".", ""));
    nome.textContent = exato ? exato[1] : "";
  };
  campo.addEventListener("input", () => {
    clearTimeout(espera);
    espera = setTimeout(consultar, 200);
  });
  consultar();
});
