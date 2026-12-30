"""Combinações salvas no computador anfitrião, valendo para qualquer navegador."""

import json
import threading

from . import partida

CAMPOS = ("playlist", "modo", "mapas", "dificuldade", "esquadrao", "bots",
          "senha", "fogo_amigo", "internet")
LIMITE = 30


class Favoritos:
    def __init__(self, arquivo, catalogo):
        self.arquivo = arquivo
        self.catalogo = catalogo
        self.trava = threading.Lock()

    def listar(self):
        try:
            dados = json.loads(self.arquivo.read_text())
        except (OSError, ValueError):
            return {}
        return dados if isinstance(dados, dict) else {}

    def _gravar(self, dados):
        self.arquivo.touch(mode=0o600)  # pode conter a senha da partida
        self.arquivo.write_text(json.dumps(dados, ensure_ascii=False, indent=1))

    def salvar(self, nome, pedido):
        nome = nome.strip() if isinstance(nome, str) else ""
        if not 0 < len(nome) <= 40:
            raise ValueError("Dê um nome de até 40 caracteres ao favorito")
        partida.validar(pedido, self.catalogo)
        with self.trava:
            dados = self.listar()
            if nome not in dados and len(dados) >= LIMITE:
                raise ValueError(f"Limite de {LIMITE} favoritos")
            dados[nome] = {c: pedido[c] for c in CAMPOS if c in pedido}
            self._gravar(dados)

    def apagar(self, nome):
        with self.trava:
            dados = self.listar()
            if dados.pop(nome, None) is not None:
                self._gravar(dados)
