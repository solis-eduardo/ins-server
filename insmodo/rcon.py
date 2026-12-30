"""Cliente mínimo do protocolo Source RCON."""

import socket
import struct


def _enviar(s, ident, tipo, corpo):
    dados = struct.pack("<ii", ident, tipo) + corpo.encode() + b"\0\0"
    s.sendall(struct.pack("<i", len(dados)) + dados)


def _ler(s, n):
    dados = b""
    while len(dados) < n:
        parte = s.recv(n - len(dados))
        if not parte:
            raise ConnectionError("RCON fechou a conexão")
        dados += parte
    return dados


def _receber(s):
    dados = _ler(s, struct.unpack("<i", _ler(s, 4))[0])
    ident, tipo = struct.unpack("<ii", dados[:8])
    return ident, tipo, dados[8:-2].decode("utf-8", "replace")


def comando(porta, senha, texto, host="127.0.0.1", espera=5):
    with socket.create_connection((host, porta), espera) as s:
        _enviar(s, 1, 3, senha)
        while True:
            ident, tipo, _ = _receber(s)
            if tipo == 2:
                break
        if ident == -1:
            raise PermissionError("Senha RCON recusada")
        _enviar(s, 2, 2, texto)
        _enviar(s, 3, 0, "")  # marcador de fim da resposta
        saida = ""
        while True:
            ident, _, corpo = _receber(s)
            if ident == 3:
                return saida
            saida += corpo
