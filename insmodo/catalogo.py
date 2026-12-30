"""Catálogo da tela SOLO, lido das playlists que vêm dentro dos VPKs do próprio jogo."""

import re
import struct

# ordem de exibição; id da playlist -> (nome, descrição), iguais à tradução oficial
PLAYLISTS = {
    "coop": ("Clássico", "Cooperativo com as configurações padrão."),
    "coop_hardcore": ("Hardcore", "Mais armas, mais suprimento e maior dificuldade."),
    "coop_elite": ("Elite", "Mais realista, com suprimentos táticos."),
    "pvp_tactical": ("Operações Táticas", "Reforço por objetivo ou vida única."),
    "pvp_sustained": ("Combate Contínuo", "Muitos reforços, para combates épicos."),
    "comp": ("Competitivo", "5 contra 5, focado em partidas equilibradas."),
    "training": ("Treinamento", "Complexo de treino para praticar."),
}

# texto do "?" de cada lista: números lidos das playlists do jogo; o perfil de armamento
# de Hardcore e Elite vem de relatos da comunidade na Steam (2015)
DETALHES = {
    "coop": "O cooperativo de antes da atualização que trouxe Hardcore e Elite, com o arsenal "
            "original. 15 pontos de suprimento, de 5 a 18 bots e dificuldade normal. "
            "Boa escolha para começar.",
    "coop_hardcore": "Mais escolha de equipamento e 20 pontos de suprimento. Em troca, os "
            "insurgentes têm equipamento paramilitar (blindagem pesada, AK74 com munição "
            "perfurante, granadas incendiárias), vêm em maior número (8 a 24) e a "
            "dificuldade é difícil. Mortos podem falar por voz.",
    "coop_elite": "Equipamento mais restrito e realista, com só 10 pontos de suprimento. Os "
            "insurgentes também são menos equipados (AKM, fuzis Mosin, MP40, coquetéis "
            "molotov), mas vêm em maior número que no Clássico (8 a 24). Dificuldade normal.",
    "pvp_tactical": "Jogador contra jogador em ritmo tático: Emboscada, Fogo aberto e "
            "Eliminação. Reforço só ao cumprir objetivos, ou uma vida por rodada. "
            "10 pontos de suprimento e até 24 jogadores.",
    "pvp_sustained": "Jogador contra jogador com muitos reforços, para combates longos: "
            "Avanço, Disputa, Assalto e Ocupação. 10 pontos de suprimento e até 32 jogadores.",
    "comp": "Fogo aberto pensado para 5 contra 5. Rodadas de 3min30, vence quem fizer 6 (no "
            "máximo 11) e os lados trocam a cada 5. Começa com 8 pontos de suprimento e ganha "
            "mais capturando objetivos e ajudando a abater. Sem marcação de jogadores.",
    "training": "Complexo de treino para aprender os controles e testar armas, sem pressa.",
}

COOP = {"checkpoint", "conquer", "hunt", "outpost", "survival"}

MODOS = {
    "ambush": "Emboscada",
    "checkpoint": "Checkpoint",
    "conquer": "Conquista",
    "elimination": "Eliminação",
    "firefight": "Fogo aberto",
    "flashpoint": "Ponto de partida",
    "hunt": "Caça",
    "infiltrate": "Infiltração",
    "occupy": "Ocupação",
    "outpost": "Posto avançado",
    "push": "Avanço",
    "skirmish": "Disputa",
    "strike": "Assalto",
    "survival": "Sobrevivência",
    "training": "Treinamento",
    "vendetta": "Vingança",
    "vip": "VIP",
}

# modo -> (resumo, descrição), redigidos a partir das chaves game_description_* do
# insurgency_english.txt (a tradução oficial em português tem erros e lacunas)
DESCRICOES = {
    "ambush": (
        "Escolte o VIP até a extração, ou embosque-o.",
        "A equipe de escolta protege o VIP e precisa levá-lo até o ponto de extração. "
        "A equipe de emboscada precisa encontrar e eliminar o VIP, que se reconhece "
        "pela roupa diferente."),
    "checkpoint": (
        "Avance objetivo por objetivo e resista aos contra-ataques.",
        "Modo cooperativo por missão: avance pelo território ocupado, um objetivo de cada vez, "
        "limpando as áreas e resistindo a possíveis contra-ataques. Alguns objetivos são "
        "esconderijos de armas que precisam ser destruídos, então alguém do esquadrão deve "
        "levar explosivos."),
    "conquer": (
        "Tome o território inimigo e destrua seus esconderijos.",
        "Avance pelo território controlado pelo inimigo e domine a área. Destruir os "
        "esconderijos de armas enfraquece o inimigo."),
    "elimination": (
        "Destrua um dos dois esconderijos inimigos, ou defenda os seus.",
        "Busca e destruição: a equipe atacante precisa destruir um dos dois esconderijos de "
        "armas da equipe defensora, que tem de protegê-los."),
    "firefight": (
        "Capture os objetivos ou elimine a equipe inimiga.",
        "Para vencer, sua equipe precisa capturar todos os objetivos territoriais ou eliminar "
        "a equipe inimiga. Capturar um objetivo traz reforços para a sua equipe."),
    "hunt": (
        "Elimine os insurgentes e os esconderijos de armas.",
        "Localize e elimine todos os inimigos e esconderijos de armas da área."),
    "occupy": (
        "Domine o ponto central para cortar os reforços inimigos.",
        "No estilo rei da colina: controlar o objetivo central garante um fluxo constante de "
        "reforços. Para vencer, corte os reforços do inimigo e elimine a presença dele na área."),
    "outpost": (
        "Defenda o posto avançado pelo maior tempo possível.",
        "Proteja seu posto avançado e o esconderijo de armas dentro dele. Sua equipe recebe "
        "reforços ao fim de cada ataque inimigo."),
    "push": (
        "Ataque capturando ponto por ponto, ou detenha o avanço.",
        "Os atacantes capturam um ponto de cada vez, empurrando o inimigo para trás, e os "
        "defensores precisam impedir o avanço. Os atacantes começam com poucas ondas de "
        "reforço e pouco tempo, mas ganham mais ondas e mais tempo a cada ponto capturado."),
    "skirmish": (
        "Domine tudo e destrua o esconderijo, ou elimine o inimigo.",
        "Vence quem controlar todos os territórios e destruir o esconderijo inimigo, ou "
        "eliminar a equipe adversária. Cada objetivo tomado do inimigo revive na hora os "
        "aliados mortos e dá uma onda extra de reforço. Proteja seu esconderijo: se ele for "
        "destruído, sua equipe deixa de ganhar ondas ao capturar."),
    "strike": (
        "Destrua todos os esconderijos inimigos, ou defenda os seus.",
        "Busca e destruição: a equipe atacante precisa destruir todos os esconderijos de armas "
        "da equipe defensora, que tem de protegê-los."),
    "survival": (
        "Alcance os abrigos e sobreviva o máximo que puder.",
        "Tome os abrigos ativos para ganhar suprimentos e reforçar a equipe. Dá para se "
        "reabastecer em qualquer abrigo, a qualquer momento. Sobreviva à ocupação inimiga "
        "pelo maior tempo possível."),
    "training": (
        "Treino avançado com um instrutor.",
        "Avaliação de treinamento avançado em um complexo remoto no Iraque. Siga as "
        "orientações do instrutor."),
}

MAPAS = {"contact": "Contato", "district": "Distrito", "drycanal": "Canal Seco",
         "embassy": "Embaixada", "training": "Galpão de Treinamento"}


def tipo_modo(modo):
    """"pve" (cooperativo contra bots), "pvp" ou "treino"."""
    if modo == "training":
        return "treino"
    return "pve" if modo in COOP else "pvp"


def tipo_playlist(categoria, modos):
    """Segue a "category" da playlist; sem ela, só decide se todos os modos concordam."""
    tipo = {"coop": "pve", "pvp": "pvp", "solo": "treino"}.get(categoria)
    if tipo:
        return tipo
    dos_modos = {tipo_modo(m) for m in modos}
    return dos_modos.pop() if len(dos_modos) == 1 else None


def nome_mapa(mapa):
    base = mapa.removesuffix("_night")
    sufixo = " à Noite" if base != mapa else ""
    base = base.removesuffix("_coop")
    return MAPAS.get(base, base.replace("_", " ").title()) + sufixo


def ler_keyvalues(texto):
    """Lê o formato KeyValues da Valve como lista de pares (há chaves repetidas)."""
    fila = []
    for m in re.finditer(r'//[^\n]*|"((?:[^"\\]|\\.)*)"|([{}])|([^\s{}"]+)', texto):
        if m.group(1) is not None:
            fila.append(("txt", m.group(1)))
        elif m.group(2):
            fila.append((m.group(2), None))
        elif m.group(3):
            fila.append(("txt", m.group(3)))

    pos = 0

    def bloco():
        nonlocal pos
        pares = []
        while pos < len(fila):
            tipo, chave = fila[pos]
            pos += 1
            if tipo == "}":
                break
            if tipo != "txt" or pos >= len(fila):
                continue
            tipo_valor, valor = fila[pos]
            pos += 1
            pares.append((chave, bloco() if tipo_valor == "{" else valor))
        return pares

    return bloco()


def indice_vpk(caminho):
    """Índice de um arquivo *_dir.vpk: nome interno -> localização."""
    with open(caminho, "rb") as f:
        assinatura, versao, tamanho_arvore = struct.unpack("<III", f.read(12))
        if assinatura != 0x55AA1234:
            raise ValueError(f"{caminho} não é um VPK")
        cabecalho = 12
        if versao == 2:
            f.read(16)
            cabecalho = 28

        def texto():
            b = bytearray()
            while (c := f.read(1)) not in (b"\0", b""):
                b += c
            return b.decode("utf-8", "replace")

        indice = {}
        while ext := texto():
            while pasta := texto():
                while nome := texto():
                    _, pre, arquivo, inicio, tamanho, _ = struct.unpack("<IHHIIH", f.read(18))
                    indice[f"{pasta}/{nome}.{ext}"] = (
                        arquivo, inicio, tamanho, f.read(pre), cabecalho + tamanho_arvore)
    return indice


def ler_vpk(caminho, entrada):
    arquivo, inicio, tamanho, pre, base = entrada
    if arquivo == 0x7FFF:
        alvo, inicio = caminho, base + inicio
    else:
        alvo = caminho.with_name(caminho.name.replace("_dir.vpk", f"_{arquivo:03d}.vpk"))
    with open(alvo, "rb") as f:
        f.seek(inicio)
        return pre + f.read(tamanho)


def _cvars(pares):
    """Separa cvars gerais (chave None) das específicas de cada modo."""
    saida = {None: {}}
    for chave, valor in pares:
        if isinstance(valor, list):
            saida.setdefault(chave, {}).update((k, v) for k, v in valor if isinstance(v, str))
        else:
            saida[None][chave] = valor
    return saida


def montar_playlist(ident, texto, mapas_existentes):
    raiz = dict(ler_keyvalues(texto))["playlist"]
    secoes = {}
    for chave, valor in raiz:
        secoes.setdefault(chave, valor)
    modos = {}
    pares = secoes.get("allowed_maps") or secoes.get("solo_mapcycle") or []
    for mapa, modo in pares:
        if mapa in mapas_existentes and mapa not in modos.get(modo, []):
            modos.setdefault(modo, []).append(mapa)
    nome, descricao = PLAYLISTS[ident]
    return {
        "id": ident,
        "nome": nome,
        "descricao": descricao,
        "tipo": tipo_playlist(secoes.get("category"), modos),
        "cvars": _cvars(secoes.get("cvars", [])),
        "forcadas": _cvars(secoes.get("forced_cvars", [])),
        "modos": {m: sorted(v) for m, v in modos.items()},
    }


def carregar(pasta_servidor):
    """Lê todas as playlists oficiais instaladas, na ordem de PLAYLISTS."""
    jogo = pasta_servidor / "insurgency"
    mapas = {p.stem for p in (jogo / "maps").glob("*.bsp")}
    textos = {}
    for vpk in sorted(jogo.glob("*_dir.vpk")):
        for nome, entrada in indice_vpk(vpk).items():
            m = re.fullmatch(r"scripts/playlists/nwi/(\w+)\.playlist", nome)
            if m and m.group(1) in PLAYLISTS:
                textos[m.group(1)] = ler_vpk(vpk, entrada).decode("utf-8", "replace")
    if not textos:
        raise FileNotFoundError(f"Nenhuma playlist encontrada nos VPKs de {jogo}")
    listas = [montar_playlist(i, textos[i], mapas) for i in PLAYLISTS if i in textos]
    return [p for p in listas if p["modos"]]
