# ins-modo

Sobe o **servidor dedicado** do Insurgency (2014) no seu computador e deixa escolher
lista de reprodução, modo, mapas e dificuldade por uma página web, como na tela SOLO do jogo.

## Requisitos

- Linux com Python 3.10 ou mais novo (nenhum pacote extra)
- Steam com o **Insurgency** e o **Insurgency Dedicated Server**
  (Biblioteca > Ferramentas, ou `steam steam://install/237410`)

## Instalar

```bash
unzip ins-modo-1.0.0.zip
cd ins-modo-1.0.0
bash install.sh
```

Para remover: `bash uninstall.sh`.

## Usar

Abra o atalho **ins-modo** (ou rode `ins-modo`). A página abre em `http://localhost:8270`.

1. Escolha a lista de reprodução, o modo e, se quiser, os mapas na ordem desejada.
2. Ajuste dificuldade, aliados IA ou bots por equipe e clique em **Iniciar servidor**.
3. Espere o status ficar **No ar** e clique em **Entrar no jogo**
   (ou cole no console do jogo o comando `connect …` que a página mostra). O console é ativado em Opções > Teclado > Avançado.

Fechar o terminal (ou Ctrl+C) encerra o site e o servidor de jogo.

### Compartilhar o site na rede local

```bash
ins-modo web --lan
```

O terminal mostra o endereço. **Não há senha nem código de acesso:** qualquer pessoa na
mesma rede que abrir o endereço pode iniciar, trocar e parar o servidor. Use `--lan` só
em rede em que você confia (a conexão é HTTP, sem criptografia) e não exponha a porta
8270 à internet.

### Jogadores

A porta do jogo é a 27015 ou, se estiver ocupada (por exemplo, pelo jogo aberto na mesma
máquina), a próxima livre. Use a porta que a página mostra.

- **Rede local:** `connect IP-DO-ANFITRIAO:PORTA`. Libere no firewall a porta do jogo (UDP)
  (e 8270/TCP se usar `--lan`).
- **Internet:** marque "Aceitar jogadores da internet" e redirecione a porta do jogo (UDP)
  no roteador. Use senha no servidor.

O RCON usa a mesma porta em TCP, com senha aleatória a cada partida; não redirecione essa porta TCP.

### Pelo terminal

```bash
ins-modo listar
ins-modo iniciar coop checkpoint market_coop --dificuldade dificil --esquadrao 4
```

## Na página

- A última escolha (menos a senha) fica guardada no navegador.
- **Favoritos** ficam no computador anfitrião, em `~/.local/state/ins-modo/favoritos.json`,
  e aparecem em qualquer navegador. **▶** inicia na hora.
- Com o servidor no ar, dá para ver e expulsar jogadores e ajustar dificuldade, bots por
  equipe e fogo amigo sem reiniciar.

## Como funciona

- PvP: quando um jogador entra, o ins-modo tira um bot de cada equipe; quando sai, a vaga
  volta para os bots.
- Cada modo mostra um resumo no botão; a descrição completa aparece só pelo **?**, ao passar o
  mouse, chegar com Tab ou tocar nele (Esc fecha). Os textos estão em `insmodo/catalogo.py`,
  redigidos a partir do original em inglês do jogo.
- O **?** das listas de reprodução compara suprimento, bots, dificuldade e armamento.
- A cor do botão indica o tipo: verde é cooperativo contra bots, salmão é jogador contra
  jogador e cinza é treinamento.
- As imagens dos mapas são as telas do próprio jogo (`materials/vgui/maps/`), lidas dos VPKs
  do servidor dedicado (ou do jogo) e convertidas para PNG na primeira vez que são exibidas.
  Ficam em cache em `~/.local/state/ins-modo/imagens`. São protegidas por direitos autorais
  e não vêm no zip. Mapa sem imagem aparece com o fundo liso.
- O catálogo vem das playlists oficiais dentro dos arquivos do servidor, então segue o
  que está instalado. Mapas da Oficina (Workshop) não aparecem.
- A cada partida são gravados `insurgency/cfg/insmodo.cfg`, `insurgency/cfg/server_<modo>.cfg`
  (removido ao parar) e `insurgency/mapcycle_insmodo.txt` na pasta do servidor.
  Arquivos `server.cfg` e `server_<modo>.cfg` que já existam não são alterados.
- Mapas noturnos usam a mesma malha de navegação dos bots (`.nav`) do mapa normal;
  o ins-modo copia o arquivo que faltar.
- Log do servidor: `~/.local/state/ins-modo/servidor.log`.

## Desenvolvimento

```bash
python3 -m unittest discover -s tests
bash empacotar.sh      # gera dist/ins-modo-<versão>.zip
```
