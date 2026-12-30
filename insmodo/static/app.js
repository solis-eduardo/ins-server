const $ = (id) => document.getElementById(id);

let catalogo, playlist, modo, estado = {};
let selecionados = [];
let luz = "todos";

async function api(caminho, corpo) {
  const opcoes = { headers: {} };
  if (corpo) {
    opcoes.method = "POST";
    opcoes.headers["Content-Type"] = "application/json";
    opcoes.body = JSON.stringify(corpo);
  }
  const resposta = await fetch(caminho, opcoes);
  const dados = await resposta.json();
  if (!resposta.ok) throw new Error(dados.erro);
  return dados;
}

function mostrarErro(texto) {
  $("erro").textContent = texto || "";
  $("erro").hidden = !texto;
}

function botao(texto, ativo, aoClicar) {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = texto;
  b.classList.toggle("ativo", ativo);
  b.setAttribute("aria-pressed", ativo);
  b.onclick = aoClicar;
  return b;
}

const TIPOS = {
  pvp: "jogador contra jogador",
  pve: "cooperativo contra bots",
  treino: "treinamento",
};

// a diferença visual é só a cor; este texto oculto é para leitores de tela
function selo(tipo) {
  const s = document.createElement("span");
  s.className = "so-leitor";
  s.textContent = TIPOS[tipo] ? ` (${TIPOS[tipo]})` : "";
  return s;
}

// "?" ao lado de um botão: abre a descrição longa só por ele (hover, foco ou toque)
function comAjuda(b, id, rotulo, texto) {
  const cartao = document.createElement("div");
  cartao.className = "modo";
  // ícone e nome numa linha própria, para o botão empilhar título e resumo a partir do topo
  const titulo = document.createElement("span");
  titulo.append(...[...b.childNodes].filter((n) => n.nodeName !== "SMALL"));
  b.prepend(titulo);
  cartao.append(b);
  if (!texto) return cartao;

  const detalhe = document.createElement("div");
  detalhe.id = `detalhe-${id}`;
  detalhe.className = "detalhe";
  detalhe.setAttribute("role", "tooltip");
  detalhe.textContent = texto;
  b.setAttribute("aria-describedby", detalhe.id);

  const ajuda = document.createElement("button");
  ajuda.type = "button";
  ajuda.className = "ajuda";
  ajuda.textContent = "?";
  ajuda.setAttribute("aria-label", rotulo);
  ajuda.setAttribute("aria-expanded", false);
  ajuda.setAttribute("aria-controls", detalhe.id);
  ajuda.onclick = () => {
    const abrir = !cartao.classList.contains("aberto");
    fecharDetalhes();
    cartao.classList.toggle("aberto", abrir);
    cartao.classList.toggle("dispensado", !abrir);
    ajuda.setAttribute("aria-expanded", abrir);
  };
  cartao.onmouseleave = cartao.onfocusout = () => cartao.classList.remove("dispensado");
  cartao.append(ajuda, detalhe);
  return cartao;
}

function resumoNoBotao(b, texto) {
  if (!texto) return;
  const resumo = document.createElement("small");
  resumo.textContent = texto;
  b.append(resumo);
}

function cartaoDoModo(m) {
  const b = botao(m.nome, m === modo, () => escolherModo(m));
  b.prepend(icone(m.id));
  b.append(selo(m.tipo));
  resumoNoBotao(b, m.resumo);
  const cartao = comAjuda(b, `modo-${m.id}`, `Sobre o modo ${m.nome}`, m.descricao);
  cartao.classList.add(`tipo-${m.tipo}`);
  return cartao;
}

function fecharDetalhes() {
  document.querySelectorAll(".modo.aberto").forEach((c) => {
    c.classList.remove("aberto");
    c.querySelector(".ajuda").setAttribute("aria-expanded", false);
  });
}

// Esc esconde a descrição mesmo com o mouse ou o foco no botão; toque fora também fecha
document.addEventListener("keydown", (ev) => {
  if (ev.key !== "Escape") return;
  fecharDetalhes();
  document.querySelectorAll(".modo:hover, .modo:focus-within")
    .forEach((c) => c.classList.add("dispensado"));
});
document.addEventListener("click", (ev) => {
  if (!ev.target.closest(".modo")) fecharDetalhes();
});

// sem imagem (jogo sem a textura, ou erro), o botão fica com o fundo padrão
function imagemDoMapa(id) {
  const img = document.createElement("img");
  img.alt = "";
  img.onerror = () => img.remove();
  img.src = `/imagens/${id}.png`;
  return img;
}

function desenhar() {
  $("playlists").replaceChildren(...catalogo.playlists.map((p) => {
    const b = botao(p.nome, p === playlist, () => escolherPlaylist(p));
    b.prepend(icone(p.id));
    b.append(selo(p.tipo));
    resumoNoBotao(b, p.descricao);
    const cartao = comAjuda(b, `lista-${p.id}`, `Sobre a lista ${p.nome}`, p.detalhe);
    cartao.classList.add(`tipo-${p.tipo}`);
    return cartao;
  }));

  $("modos").replaceChildren(...playlist.modos.map(cartaoDoModo));

  const visiveis = modo.mapas.filter((m) => luz === "todos" || m.noite === (luz === "noite"));
  $("mapas").replaceChildren(...visiveis.map((m) => {
    const ordem = selecionados.indexOf(m.id);
    const b = botao("", ordem >= 0, () => {
      if (ordem >= 0) selecionados.splice(ordem, 1);
      else selecionados.push(m.id);
      desenhar();
    });
    const nome = document.createElement("span");
    nome.textContent = m.nome;
    b.append(imagemDoMapa(m.id), nome);
    b.classList.toggle("noite", m.noite);
    if (ordem >= 0) b.dataset.ordem = ordem + 1;
    return b;
  }));

  document.querySelectorAll(".coop").forEach((e) => (e.hidden = !modo.coop));
  document.querySelectorAll(".pvp").forEach((e) => (e.hidden = modo.coop || modo.id === "training"));
  atualizarBotoes();
  lembrar();
}

// ---- escolha atual: resumo na barra fixa e memória entre recargas ----
function pedidoAtual() {
  return {
    playlist: playlist.id,
    modo: modo.id,
    mapas: selecionados,
    dificuldade: numero("dificuldade"),
    esquadrao: numero("esquadrao"),
    bots: numero("bots") ?? 0,
    senha: $("senha").value,
    fogo_amigo: $("fogo_amigo").checked,
    internet: $("internet").checked,
  };
}

function lembrar() {
  const pedido = pedidoAtual();
  const nomes = selecionados.map((id) => modo.mapas.find((m) => m.id === id).nome);
  const dificuldade = $("dificuldade").selectedOptions[0].textContent;
  $("resumo").textContent = `${playlist.nome} · ${modo.nome} · ${dificuldade}`;
  $("resumo-mapas").textContent = nomes.length
    ? nomes.join(" → ") : `Todos os ${modo.mapas.length} mapas, embaralhados`;
  delete pedido.senha; // a senha não fica guardada no navegador
  localStorage.setItem("escolha", JSON.stringify(pedido));
}

// aplica uma escolha salva, ignorando o que não existir mais no catálogo
function aplicar(pedido) {
  const p = catalogo.playlists.find((x) => x.id === pedido?.playlist);
  const m = p?.modos.find((x) => x.id === pedido.modo);
  if (!m) return false;
  playlist = p;
  modo = m;
  selecionados = (pedido.mapas || []).filter((id) => m.mapas.some((x) => x.id === id));
  $("dificuldade").value = pedido.dificuldade ?? "";
  $("esquadrao").value = pedido.esquadrao ?? "";
  $("bots").value = pedido.bots ?? 8;
  $("senha").value = pedido.senha ?? "";
  $("fogo_amigo").checked = pedido.fogo_amigo ?? true;
  $("internet").checked = pedido.internet ?? false;
  desenhar();
  return true;
}

// ---- favoritos ----
async function mostrarFavoritos() {
  const salvos = await api("/api/favoritos");
  $("favoritos").replaceChildren(...Object.entries(salvos).map(([nome, pedido]) => {
    const item = document.createElement("li");
    const usar = botao(nome, false, () => {
      if (!aplicar(pedido)) mostrarErro("Este favorito usa uma lista ou modo que não existe mais.");
    });
    usar.title = "Carregar";
    const jogar = botao("▶", false, () => { if (aplicar(pedido)) enviar("/api/iniciar", pedido); });
    jogar.title = "Iniciar agora";
    jogar.setAttribute("aria-label", `Iniciar ${nome}`);
    const apagar = botao("×", false, async () => {
      await enviar("/api/favoritos/apagar", { nome });
      mostrarFavoritos();
    });
    apagar.setAttribute("aria-label", `Apagar ${nome}`);
    item.append(usar, jogar, apagar);
    return item;
  }));
}

// ---- partida no ar: jogadores e ajustes ----
let ajustesCarregados = false;

async function mostrarPartida() {
  const noAr = estado.situacao === "rodando";
  $("partida").hidden = !noAr;
  if (!noAr) {
    ajustesCarregados = false;
    return;
  }
  // preenche uma vez, para não apagar o que a pessoa está digitando
  if (!ajustesCarregados) {
    $("vivo-dificuldade").value = estado.dificuldade ?? "";
    $("vivo-bots").value = estado.bots_por_equipe;
    $("vivo-fogo").checked = estado.fogo_amigo;
    ajustesCarregados = true;
  }
  document.querySelector(".vivo-pvp").hidden = estado.coop || estado.modo === "training";
  const jogadores = await api("/api/jogadores");
  $("jogadores").replaceChildren(...jogadores.map((j) => {
    const item = document.createElement("li");
    const nome = document.createElement("span");
    nome.textContent = j.ping == null ? j.nome : `${j.nome} (${j.ping} ms)`;
    item.append(nome, botao("Expulsar", false, () => {
      if (confirm(`Expulsar ${j.nome}?`)) enviar("/api/expulsar", { id: j.id });
    }));
    return item;
  }));
  if (!jogadores.length) $("jogadores").textContent = "Ninguém conectado.";
}

function escolherPlaylist(p) {
  playlist = p;
  escolherModo(p.modos.find((m) => m.id === "checkpoint") || p.modos[0]);
}

function escolherModo(m) {
  modo = m;
  selecionados = [];
  desenhar();
}

function atualizarBotoes() {
  const ligado = ["iniciando", "rodando"].includes(estado.situacao);
  $("iniciar").textContent = ligado ? "Reiniciar com estas opções" : "Iniciar servidor";
  $("trocar").disabled = !(estado.situacao === "rodando" && selecionados.length === 1
    && estado.playlist === playlist.id && estado.modo === modo.id);
}

function mostrarEstado() {
  const textos = { parado: "Servidor parado", iniciando: "Subindo o servidor…",
                   rodando: "No ar", falhou: "O servidor parou com erro" };
  $("situacao").textContent = textos[estado.situacao];
  $("situacao").className = estado.situacao;
  const ligado = ["iniciando", "rodando"].includes(estado.situacao);
  $("servidor").hidden = !ligado;
  $("log").hidden = estado.situacao !== "falhou";
  $("log").textContent = estado.log || "";
  if (!ligado) return atualizarBotoes();

  $("atual").textContent = estado.situacao === "rodando"
    ? `${estado.mapa_nome} · ${estado.humanos ?? 0} jogador(es), ${estado.bots ?? 0} bot(s)`
    : "Carregando o mapa (pode levar um minuto)…";
  // o servidor dedicado não responde em 127.0.0.1, só no IP da rede
  $("conectar").textContent = (estado.senha ? `password ${estado.senha}; ` : "")
    + `connect ${estado.ip}:${estado.porta}`;
  // sem o appid a Steam recusa o link ("app id invalid"): o servidor informa 0 na consulta
  $("entrar").href = `steam://connect/${estado.ip}:${estado.porta}`
    + (estado.senha ? `/${estado.senha}` : "") + "?appid=222880";
  atualizarBotoes();
}

async function consultar() {
  try {
    estado = await api("/api/estado");
    mostrarEstado();
    await mostrarPartida();
  } catch (e) {
    $("situacao").textContent = "Sem contato com o ins-modo";
    $("situacao").className = "falhou";
  }
  setTimeout(consultar, 3000);
}

async function enviar(caminho, corpo) {
  mostrarErro("");
  try {
    await api(caminho, corpo);
    estado = await api("/api/estado");
    mostrarEstado();
  } catch (e) {
    mostrarErro(e.message);
  }
}

const numero = (id) => ($(id).value === "" ? null : Number($(id).value));

$("opcoes").onsubmit = (ev) => {
  ev.preventDefault();
  enviar("/api/iniciar", pedidoAtual());
};
$("opcoes").onchange = $("opcoes").oninput = () => lembrar();
$("salvar-favorito").onclick = async () => {
  await enviar("/api/favoritos", { nome: $("nome-favorito").value, pedido: pedidoAtual() });
  mostrarFavoritos();
};
$("aplicar").onclick = () => enviar("/api/ajustar", {
  dificuldade: numero("vivo-dificuldade"),
  fogo_amigo: $("vivo-fogo").checked,
  bots: estado.coop ? null : numero("vivo-bots"),
});
$("parar").onclick = () => enviar("/api/parar", {});
$("trocar").onclick = () => enviar("/api/mapa", { mapa: selecionados[0] });
$("copiar").onclick = async () => {
  const texto = $("conectar").textContent;
  if (navigator.clipboard) await navigator.clipboard.writeText(texto);
  else getSelection().selectAllChildren($("conectar")); // http na LAN não libera a área de transferência
};
$("limpar").onclick = () => { selecionados = []; desenhar(); };
document.querySelectorAll("[data-luz]").forEach((b) => {
  b.onclick = () => {
    luz = b.dataset.luz;
    document.querySelectorAll("[data-luz]").forEach((o) => o.classList.toggle("ativo", o === b));
    desenhar();
  };
});

(async () => {
  try {
    catalogo = await api("/api/catalogo");
  } catch (e) {
    return mostrarErro(e.message);
  }
  catalogo.dificuldades.forEach((nome, i) => {
    $("dificuldade").add(new Option(nome, i));
    $("vivo-dificuldade").add(new Option(nome, i));
  });
  let anterior = null;
  try {
    anterior = JSON.parse(localStorage.getItem("escolha"));
  } catch { /* memória corrompida: começa do padrão */ }
  if (!aplicar(anterior)) escolherPlaylist(catalogo.playlists[0]);
  mostrarFavoritos();
  consultar();
})();
