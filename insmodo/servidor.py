"""Sobe, acompanha e para o processo do servidor dedicado."""

import os
import re
import secrets
import socket
import subprocess
import threading
import time
from pathlib import Path

from . import partida as cfg_partida
from . import rcon
from .catalogo import COOP, nome_mapa

VAGAS = 32


def pasta_estado():
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state"
    pasta = Path(base) / "ins-modo"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def porta_livre(porta):
    for tipo in (socket.SOCK_DGRAM, socket.SOCK_STREAM):
        with socket.socket(socket.AF_INET, tipo) as s:
            if tipo == socket.SOCK_STREAM:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("0.0.0.0", porta))
            except OSError:
                return False
    return True


def escolher_porta(inicial, tentativas=20):
    """Primeira porta livre: o jogo aberto na mesma máquina costuma ocupar a 27015."""
    for porta in range(inicial, inicial + tentativas):
        if porta_livre(porta):
            return porta
    raise RuntimeError(f"Nenhuma porta livre entre {inicial} e {inicial + tentativas - 1}")


# ids de equipe do motor: 2 = Security, 3 = Insurgents
EQUIPES = (2, 3)


def comandos_bots(por_equipe, antes, agora):
    """Cada jogador que entra tira um bot de cada equipe; quem sai devolve a vaga aos bots."""
    comandos = [f"ins_bot_quota {max(0, por_equipe - agora)}"]
    for _ in range(min(agora - antes, por_equipe)):
        comandos += [f"ins_bot_kick 1 {equipe}" for equipe in EQUIPES]
    return comandos


def ler_jogadores(status):
    """Pessoas conectadas, a partir da saída do "status" (bots ficam de fora, IPs também)."""
    padrao = re.compile(r'^#\s*(\d+)(?:\s+\d+)?\s+"(.*)"\s+(\S+)(?:\s+[\d:]+\s+(\d+))?', re.M)
    return [{"id": int(i), "nome": nome, "ping": int(ping) if ping else None}
            for i, nome, unico, ping in padrao.findall(status) if unico != "BOT"]


class Servidor:
    def __init__(self, pasta, porta=27015):
        self.pasta = pasta
        self.porta_inicial = porta
        self.porta = porta
        self.log = pasta_estado() / "servidor.log"
        self.proc = None
        self.partida = None
        self.senha_rcon = ""
        self.trava = threading.RLock()

    def vivo(self):
        return self.proc is not None and self.proc.poll() is None

    def iniciar(self, partida):
        with self.trava:
            self.parar()
            self.porta = escolher_porta(self.porta_inicial)
            self.senha_rcon = secrets.token_hex(16)
            cfg_partida.preparar(self.pasta, partida, self.senha_rcon)
            libs = f"{self.pasta}:{self.pasta / 'bin'}"
            args = [
                # caminho relativo de propósito: com o absoluto o motor encerra ao abrir
                "./srcds_linux", "-game", "insurgency", "-console", "-usercon", "-norestart",
                "-port", str(self.porta), "-maxplayers", str(VAGAS),
                "+servercfgfile", cfg_partida.CFG,
                "+exec", cfg_partida.CFG,
                "+map", f"{partida['mapas'][0]} {partida['modo']}",
            ]
            with open(self.log, "wb") as saida:
                self.proc = subprocess.Popen(
                    args, cwd=self.pasta, stdin=subprocess.PIPE, stdout=saida,
                    stderr=subprocess.STDOUT, env={**os.environ, "LD_LIBRARY_PATH": libs})
            self.partida = partida
            if partida["modo"] not in COOP and partida["modo"] != "training":
                threading.Thread(target=self._vigiar_bots, args=(self.proc,),
                                 daemon=True).start()
    
    def _vigiar_bots(self, proc, intervalo=3):
        """PvP: ajusta os bots enquanto este processo do servidor estiver vivo."""
        antes = 0
        while proc is self.proc and proc.poll() is None:
            time.sleep(intervalo)
            try:
                por_equipe = self.partida["bots"]
                achado = re.search(r"^players\s*:\s*(\d+) humans?", self.rcon("status"), re.M)
                if not achado:
                    continue
                agora = int(achado[1])
                # a troca de mapa reexecuta o cfg e restaura a cota: confere sempre
                cota = re.search(r'"ins_bot_quota" = "(\d+)"', self.rcon("ins_bot_quota"))
                if agora != antes or (cota and int(cota[1]) != max(0, por_equipe - agora)):
                    for comando in comandos_bots(por_equipe, antes, agora):
                        self.rcon(comando)
                    antes = agora
            except (OSError, TypeError):
                pass  # carregando mapa ou encerrando

    def rcon(self, texto):
        return rcon.comando(self.porta, self.senha_rcon, texto)

    def trocar_mapa(self, mapa):
        with self.trava:
            if not self.vivo():
                raise RuntimeError("O servidor não está rodando")
            if mapa not in self.partida["playlist"]["modos"][self.partida["modo"]]:
                raise ValueError("Mapa indisponível neste modo")
            try:
                self.rcon(f'changelevel "{mapa}" {self.partida["modo"]}')
            except ConnectionError:
                pass  # o motor derruba a conexão RCON ao trocar de mapa

    def ajustar(self, dificuldade=None, fogo_amigo=None, bots=None):
        """Muda opções com a partida rodando e as grava no cfg, para valer nos próximos mapas."""
        with self.trava:
            if not self.vivo():
                raise RuntimeError("O servidor não está rodando")
            p = self.partida
            novo, comandos = dict(p), []
            if dificuldade is not None:
                novo["dificuldade"] = cfg_partida._inteiro(
                    {"dificuldade": dificuldade}, "dificuldade", None, 0, 3)
                comandos.append(f"ins_bot_difficulty {dificuldade}")
            if fogo_amigo is not None:
                novo["fogo_amigo"] = bool(fogo_amigo)
                comandos.append(f"mp_friendlyfire {int(bool(fogo_amigo))}")
            if bots is not None and p["modo"] not in COOP and p["modo"] != "training":
                novo["bots"] = cfg_partida._inteiro({"bots": bots}, "bots", 0, 0, 16)
                pessoas = len(ler_jogadores(self.rcon("status")))
                comandos.append(f"ins_bot_quota {max(0, novo['bots'] - pessoas)}")
                if pessoas:
                    for _ in range(p["bots"] - novo["bots"]):
                        comandos += [f"ins_bot_kick 1 {e}" for e in EQUIPES]
            (self.pasta / "insurgency/cfg" / cfg_partida.CFG).write_text(
                cfg_partida.gerar_cfg(novo, self.senha_rcon))
            self.partida = novo
            for comando in comandos:
                self.rcon(comando)

    def jogadores(self):
        with self.trava:
            if not self.vivo():
                return []
            try:
                return ler_jogadores(self.rcon("status"))
            except OSError:
                return []

    def expulsar(self, ident):
        with self.trava:
            if isinstance(ident, bool) or ident not in [j["id"] for j in self.jogadores()]:
                raise ValueError("Jogador não encontrado")
            self.rcon(f"kickid {int(ident)}")

    def parar(self):
        with self.trava:
            if self.vivo():
                # encerra direto: o "quit" do motor termina em segfault e gera relatório de falha
                self.proc.kill()
                self.proc.wait()
            if self.proc is not None:
                cfg_partida.limpar(self.pasta)
            self.proc = None
            self.partida = None
    
    def esperar_pronto(self, limite=180):
        fim = time.time() + limite
        while time.time() < fim and self.vivo():
            if self.estado()["situacao"] == "rodando":
                return True
            time.sleep(2)
        return False

    def estado(self):
        with self.trava:
            info = {"situacao": "parado", "porta": self.porta}
            if self.proc is None:
                return info
            if self.proc.poll() is not None:
                return {**info, "situacao": "falhou", "log": self.fim_do_log()}
            p = self.partida
            info.update(situacao="iniciando", modo=p["modo"], playlist=p["playlist"]["id"],
                        senha=p["senha"], internet=p["internet"], coop=p["modo"] in COOP,
                        dificuldade=p["dificuldade"], fogo_amigo=p["fogo_amigo"],
                        bots_por_equipe=p["bots"])
            try:
                status = self.rcon("status")
            except OSError:
                return info
            mapa = re.search(r"^map\s*:\s*(\S+)", status, re.M)
            jogadores = re.search(r"^players\s*:\s*(\d+) humans?, (\d+) bots?", status, re.M)
            if mapa:
                info.update(situacao="rodando", mapa=mapa[1], mapa_nome=nome_mapa(mapa[1]))
            if jogadores:
                info.update(humanos=int(jogadores[1]), bots=int(jogadores[2]))
            return info

    def fim_do_log(self, linhas=15):
        ruido = ("PrecacheScriptSound", "Direct precache")
        try:
            texto = self.log.read_text(errors="replace").splitlines()
        except OSError:
            return ""
        return "\n".join([t for t in texto if not t.startswith(ruido)][-linhas:])
