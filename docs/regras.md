# Regras do Peludinhos

> Documento vivo. O que o Jaspion passou tá na seção 1, já com retificações; o que decidimos sozinho pra poder rodar tá na seção 2, esperando validação.

## 1. Regras passadas pelo Jaspion

- **Baralho:** um baralho completo (52 cartas), sem coringa.
- **Jogadores:** 4 pessoas. Todas as cartas são divididas entre elas, 13 pra cada.
- **Quem começa:** quem tem o **3 de ouros**, a *visão dourada*, a menor carta do jogo.
- **Ordem:** depois do primeiro, cada um joga na sequência de onde está sentado, em sentido anti-horário
- **Arranjos:** pode-se jogar arranjos de **2 e 3 cartas de igual valor numérico* ou *5 cartas**, assim como **só uma** carta.
- **Arranjos de 5 cartas:** Os arranjos de 5 são **sequência, flush, full house, quadra mais descarte e straight flush** (retificado em 18/12/2026).
- **Valores:** a ordem de valores é 3 < 4 < 5 < 6 < 7 < 8 < 9 < 10 < J < K < Q < A < 2.
- **Como matar:** vai se matando dentro da sequência proposta, sempre do mesmo tipo. Ex.: *dupla (dru-dru) só mata com dupla*.
- **Online:** mesas com 4 pessoas; 1, 2 ou 3 podem ser humanos, o resto joga no computador.
- **Jargão:** *dru-dru* = dupla; *visão dourada* = 3♦; *Ronaldo* = dama de paus (Q♣), *mambaia* = Menor carta ainda não jogada

## 2. Decisões de implementação, validar com o Jaspion e com a turma da China

Legenda: **Hoje** = como o app tá programado. 

| # | Pergunta | Hoje no app | Onde mexe |
|---|----------|-------------|-----------|
| 1 | Qual a ordem dos valores? | `3 < 4 < 5 < 6 < 7 < 8 < 9 < 10 < J < Q < K < A < 2` — o **2 é a carta mais alta**, já que o 3♦ é a menor | `cards.py` (`RANKS`) |
| 2 | A primeira jogada do jogo precisa conter a mambaia? | **Sim.** O arranjo de abertura tem que incluir o 3♦ (pode ser carta solta, dru-dru/trio de 3 com o 3♦, ou um arranjo de 5 com ele) | `game.py` (`play`) |
| 3 | Pode passar mesmo tendo carta que mata? | **Sim**, passar é sempre permitido — menos pra quem lidera a mesada | `game.py` (`pass_turn`) |
| 4 | Quem passa pode voltar a jogar na mesma rodada? | **Não.** Quem passou fica de fora até a mesada limpar (estilo Big Two) | `game.py` (`_advance`) |
| 5 | Quando a mesada "limpa"? | Quando todos os outros 3 passam. Quem jogou por último lidera a próxima rodada com qualquer arranjo | `game.py` (`_advance`) |
| 6 | Naipes desempatam? | **Não.** Naipes só definem quem abre (3♦). Arranjos de mesmo valor não se matam | `rules.py` (`beats`) |
| 7 | Quais são os arranjos de 5? | Sequência, flush, full house e straight flush — **quadra não existe** (Jaspion, 17/12/2026). 4 iguais + 1 carta é jogada inválida | `rules.py` (`classify`) |
| 8 | Arranjo de 5 de um tipo mata arranjo de 5 de outro? | **Sim, pela hierarquia do pôquer:** sequência < flush < full house < straight flush | `rules.py` (`beats`, flag `cross_category_five`) |
| 9 | O 2 pode entrar em sequência? | **Sim**, como carta mais alta (ex.: J-Q-K-A-2). A menor sequência é 3-4-5-6-7 | `rules.py` (flag `allow_two_in_straight`) |
| 10 | Existe arranjo de 4 cartas? | **Não.** 4 iguais só formariam quadra, que não existe no jogo | `rules.py` (`classify`) |
| 11 | Como desempata full house / flush? | Full house: pelo valor do trio, depois par. Flush: carta mais alta, depois a segunda, etc. | `rules.py` (`classify`) |
| 12 | Quando a partida acaba? | Quando alguém esvazia a mão, **vence na hora**. Não continua pra decidir 2º e 3º lugar | `game.py` (`play`) |
| 13 | Existe pontuação/placar? | **Não** ainda. O fim de jogo mostra só quem bateu e quantas cartas sobraram pra cada um | `server.py` / `web/app.js` |
| 14 | O "Ronaldo" (Q♣) tem poder especial? | **Não**, por enquanto é só apelido de mesa (aparece etiquetado no app) | `cards.py` (`RONALDO`) |
| 15 | A mambaia pode ser usada em arranjo? | **Sim**, desde que o arranjo de abertura a contenha (ver #2) | `game.py` |
| 16 | Empate de quem começa? | Impossível: só existe um 3♦ | `game.py` (`deal`) |

### Termos que o app usa (ajustar se o jargão da mesa for outro)

- **Mesada limpa**: rodada encerrada porque todos passaram.
- **Bateu / PELUDINHOS!**: alguém esvaziou a mão e venceu.
- **Caiu, CPU segura as pontas**: jogador desconectou e o computador joga a mão até ele voltar.

## 3. Ata de validação com o Jaspion e turma da China

Preenche aqui conforme o Jaspion for confirmando/corrigindo (ou abre uma issue):

- [x] #7 e #10 sem quadra: arranjos de 5 são sequência, flush, full house e straight flush (Jaspion, 17/12/2026)
- [ ] #1 ordem dos valores (2 é a mais alta?)
- [ ] #2 primeira jogada contém a mambaia
- [ ] #3 pode passar tendo jogo
- [ ] #4 quem passou sai da rodada
- [ ] #6 naipes não desempatam
- [ ] #8 arranjos de 5: hierarquia de pôquer entre tipos
- [ ] #9 o 2 entra em sequência
- [ ] #12 fim de jogo e pontuação
- [ ] #14 Ronaldo tem poder?
- [ ] existe algum valor originário do truco? (p.ex.: 7 de ouros ou zap têm valor especial?)
- [ ] Jargões e nomes de jogadas (o que mais a mesa fala?)
- [ ] Regras que faltaram (algo sobre "bomba", "mambaia", contagem de cartas, revanche?)

_Última atualização: 17/12/2026 —> quadra removida do motor, do bot e do app.
