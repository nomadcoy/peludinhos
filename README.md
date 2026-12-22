# Peludinhos

**Pôquer chinês de ex-faficheiros — online, de graça e 100% livre.**

52 cartas, 4 lugares, 13 na mão. O jogo que nasceu nos corredores da UFMG e virou lenda nas mesas do Peludinho, agora num app pra jogar com a turma de qualquer lugar: 4 humanos, ou 1–3 humanos e o resto no CPU.

> Em memória do Peludinho, que amava esse jogo. A mesa é dele.

---

## O que já dá pra fazer (v0.1)

- **Jogar solo** contra 3 CPUs, direto no navegador.
- **Criar mesa** e mandar o código de 4 letras pros amigos.
- **Entrar numa mesa** pelo código; até 4 pessoas; lugares vazios viram CPU quando o anfitrião começa.
- **Partida completa**: 3♦ (a *visão dourada*) abre o jogo, arranjos de 1, 2, 3 ou 5 cartas, dru-dru só mata dru-dru, quadra vale, mesada limpa quando todos passam, quem esvazia a mão primeiro bate.
- **Reconexão automática**: se a página recarregar ou a conexão cair, você volta pro seu lugar com a mesma mão; enquanto você tá fora, o CPU segura as pontas.
- **Mural da mesa** com o histórico da partida e chat (com jargão da casa em botão).
- **Estética zine/pixo**: stencil, fita crepe, xerox, cigarro, folha, parede de república.

As regras estão sendo **validadas com o Jaspion e a turma** — tudo que foi decidido na implementação e ainda precisa de confirmação tá listado em [`docs/regras.md`](docs/regras.md).

## Rodando

Precisa só de **Python 3.11+**. Sem Node, sem build, sem banco.

```bash
pip install -r requirements.txt
python -m peludinhos
```

Abre em <http://localhost:8000>.

Opções: `python -m peludinhos --host 0.0.0.0 --port 8000 --reload`.

### Jogar com os amigos

- **Mesma rede (Wi-Fi, república, RU):** o servidor já sobe em `0.0.0.0`. Descubra seu IP (`ipconfig` no Windows, `hostname -I` no Linux) e manda pro pessoal `http://SEU_IP:8000`.
- **Pela internet:** é só fazer o deploy (veja a seção abaixo) — o app já fica com um link público `https://...`.
- **Importante:** as salas ficam em memória e o servidor é single-process. Rode com **1 worker** só (o padrão). Reiniciou o processo? As mesas em andamento se perdem.

## Deploy de graça (GitHub + Render)

O GitHub Pages **não serve** pra esse app: ele só hospeda arquivos estáticos, e o Peludinhos precisa de um processo Python rodando com WebSocket (as salas ficam na memória do servidor). O caminho gratuito é: código no **GitHub** + um **Web Service free do Render** conectado ao repositório — cada `git push` na `main` publica sozinho.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/nomadcoy/peludinhos)

O repositório já vem com [`render.yaml`](render.yaml) (Blueprint) configurado: plano free, Python, `pip install -r requirements.txt` e `uvicorn peludinhos.server:app --host 0.0.0.0 --port $PORT`.

1. Crie um repositório no GitHub (sem README) e suba o projeto:

   ```bash
   git init -b main
   git add .
   git commit -m "Peludinhos v0.1"
   git remote add origin https://github.com/SEU-USUARIO/peludinhos.git
   git push -u origin main
   ```

2. Entre em <https://dashboard.render.com> com a conta do GitHub → **New → Blueprint** → escolha o repositório → **Apply**.
   (Ou **New → Web Service**: Build Command `pip install -r requirements.txt`, Start Command `uvicorn peludinhos.server:app --host 0.0.0.0 --port $PORT`, plano **Free**.)
3. Em ~2 minutos o jogo fica no ar em `https://<nome-do-servico>.onrender.com`. Manda o link pra turma. Dentro do lobby tem o botão **COPIAR LINK DE CONVITE** (`https://.../?mesa=ABCD`): quem abrir já cai na mesa — se já tiver apelido salvo entra direto, senão é só digitar o apelido.
4. Mudou o código? `git add . && git commit -m "..." && git push` → o Render rebuilda e publica sozinho.

### O que esperar do plano free do Render

- **Dorme depois de 15 min sem tráfego** (requisições HTTP ou mensagens de WebSocket). A primeira visita depois disso leva ~1 min pra acordar, com uma telinha de loading do Render. Com gente jogando, as mensagens de WebSocket contam como tráfego e seguram o servidor acordado.
- **750 horas de instância por mês** por workspace — de sobra pra uma mesa; dormindo, nem gasta.
- **Reiniciou, deployou ou dormiu? As salas em andamento se perdem** (é tudo em memória, sem banco). E o servidor precisa rodar com **1 worker só** (o padrão).
- 0,1 CPU e 512 MB de RAM — tranquilo pro jogo, que é levinho.

Alternativas: qualquer host que rode Python/Docker com WebSocket funciona (tem um [`Dockerfile`](Dockerfile) no repo). Railway e Fly.io não têm mais tier grátis permanente; Hugging Face Spaces (Docker) ou uma VPS também servem. Pra uma mesa só entre amigos na mesma rede, roda local mesmo.

## Como joga

1. Baralho completo (52 cartas, sem coringa) dividido pra 4 pessoas — 13 pra cada.
2. Quem tem o **3♦ (a visão dourada)** abre o jogo. A vez anda no sentido da mesa.
3. Dá pra jogar **1, 2, 3 ou 5 cartas**: carta, **dru-dru** (dupla), trio, ou um arranjo de pôquer (sequência, flush, full house, **quadra** ou straight flush).
4. Pra **matar**, o arranjo tem que ser do mesmo tamanho e maior. Dru-dru só cai pra dru-dru.
5. Quem não mata, passa. Se ninguém matar, a **mesada limpa** e quem jogou por último lidera de novo.
6. Quem esvaziar a mão primeiro grita **PELUDINHOS!** e leva a mesa.

Jargão: **visão dourada** = 3♦ · **mambaia** = menor carta ainda não jogada · **dru-dru** = dupla · **Ronaldo** = dama de paus (Q♣).

### Regras atuais (retificadas no PR #1 do Kassio)

- Ordem das cartas: `3 < 4 < 5 < 6 < 7 < 8 < 9 < 10 < J < K < Q < A < 2` — **Q (dama) acima do K (rei)**, o 2 é a mais alta e o 3 a menor.
- Ordem dos naipes: `♦ < ♥ < ♠ < ♣` (por enquanto só ordena a mão; desempate por naipe ainda não vale).
- Arranjos de 5 seguem a hierarquia do pôquer: straight < flush < full house < **quadra (4 iguais + kicker)** < straight flush.
- A primeira jogada do jogo precisa **conter** o 3♦.
- Pode passar mesmo tendo jogo? Hoje sim (menos pra quem lidera a mesada).
- Quem passa fica fora da rodada até a mesada limpar.
- O 2 pode entrar em sequência como carta mais alta (J-K-Q-A-2).
- A partida acaba na hora que alguém bate (sem placar por posição).
- "Ronaldo" (Q♣) é só apelido decorativo — ainda não tem poder especial.

Ainda **pendentes de retificação** (propostas na seção 2 de [`docs/regras.md`](docs/regras.md), não implementadas): desempate por naipe, voltar a jogar depois de passar, placar de 30 pontos, desempate de quem começa e escolha da regra do 2 em sequência.

A lista completa, com o que já foi confirmado, tá em [`docs/regras.md`](docs/regras.md). Concorda/discorda? Abre uma issue ou manda pro Jaspion responder.

## Estrutura

```
peludinhos/
  cards.py     baralho, cartas, visão dourada e Ronaldo
  rules.py     classificação dos arranjos (1/2/3/5), comparação e "mata"
  game.py      motor da partida: distribuição, turnos, passes, mesada limpa, vitória
  bot.py       CPU maloqueiro que joga barato e segura os A/2
  server.py    salas em memória + WebSocket + Starlette (estático em web/)
  __main__.py  entrada: python -m peludinhos
web/
  index.html, style.css, app.js   frontend sem build
  assets/                          SVGs, fontes (com licenças)
tests/                            motor, regras, bot e fluxo WebSocket
docs/regras.md                    regras confirmadas + hipóteses a validar
```

O motor (`cards`, `rules`, `game`, `bot`) é Python puro, sem dependência externa — dá pra reaproveitar num bot de Discord, numa CLI ou num campeonato futuro.

## Testes

```bash
pip install -r requirements-dev.txt
pytest
```

Cobre classificação e comparação de arranjos, regras de turno/passe/mesada limpa, vitória, partidas completas de bots (sem jogadas ilegais) e o fluxo de salas via WebSocket (criar, entrar, começar, jogar, reconectar, sair).

## Contribuindo

O projeto é livre pra usar, modificar e compartilhar. Se quiser ajudar:

- **Validar regras** com quem conhece o jogo (Jaspion, a turma da UFMG) — atualiza `docs/regras.md`.
- **Jargões e zoeira**: mais apelidos de cartas, mensagens de mesa, stickers.
- **Ideias na mesa**: placar por posição, espectadores, som, PWA/offline, mais CPUs, torneio, deploy público.
- **Código**: mantém o motor Python puro e testado; o frontend continua sem build.

Sem aposta, sem lucro, sem frescura. Respeito sempre.

## Licença e créditos

Código sob **MIT** (veja [`LICENSE`](LICENSE)) — usa, modifica, compartilha.

Fontes em `web/assets/fonts/`: Anton e Staatliches (SIL Open Font License 1.1), Permanent Marker e Special Elite (Apache License 2.0) — detalhes em [`web/assets/fonts/README.md`](web/assets/fonts/README.md).

Jogo criado por estudantes da UFMG. App feito na maloca, em BH, em homenagem ao Peludinho.
