from __future__ import annotations

from contextlib import ExitStack

import pytest
from starlette.testclient import TestClient

from peludinhos import server
from peludinhos.cards import Card
from peludinhos.rules import beats, classify, enumerate_combos


@pytest.fixture(autouse=True)
def clean_rooms():
    server.reset_rooms()
    yield
    server.reset_rooms()


@pytest.fixture
def client():
    return TestClient(server.app)


def server_move(state: dict) -> dict:
    hand = [Card.parse(code) for code in state["you"]["hand"]]
    game = state["game"]
    must = game["mustInclude"]
    current = None
    if game["currentPlay"] is not None:
        current = classify([Card.parse(code) for code in game["currentPlay"]["cards"]])
    legal = []
    for combo in enumerate_combos(hand):
        if must is not None and Card.parse(must) not in combo.cards:
            continue
        if current is not None and not beats(combo, current):
            continue
        legal.append(combo)
    if game["currentPlay"] is None:
        whole = [combo for combo in legal if combo.size == len(hand)]
        if whole:
            return {"type": "play", "cards": [card.code for card in whole[0].cards]}
        singles = [combo for combo in legal if combo.type == "single"]
        pick = min(singles, key=lambda combo: combo.strength)
        return {"type": "play", "cards": [card.code for card in pick.cards]}
    if not legal:
        return {"type": "pass"}
    pick = min(legal, key=lambda combo: (combo.size, combo.strength))
    return {"type": "play", "cards": [card.code for card in pick.cards]}


def receive_all(sockets: dict[int, object]) -> dict[int, dict]:
    return {index: socket.receive_json() for index, socket in sockets.items()}


def test_solo_game_has_three_bots_and_thirteen_cards(client, monkeypatch) -> None:
    monkeypatch.setattr(server, "BOT_DELAY", 60)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "solo", "name": "Ana", "token": "token-ana-0001"})
        state = ws.receive_json()
        assert state["type"] == "state"
        assert state["status"] == "playing"
        assert state["code"]
        assert state["you"]["seat"] == 0
        assert len(state["you"]["hand"]) == 13
        assert sum(1 for seat in state["seats"] if seat["isBot"]) == 3
        assert all(seat["name"] for seat in state["seats"])
        assert state["game"]["winner"] is None
        assert state["game"]["mustInclude"] == "3♦"
        assert state["game"]["mambaia"] == "3♦"


def test_create_join_start_and_first_play(client, monkeypatch) -> None:
    monkeypatch.setattr(server, "BOT_DELAY", 60)
    with ExitStack() as stack:
        host = stack.enter_context(client.websocket_connect("/ws"))
        host.send_json({"type": "create", "name": "Ana", "token": "token-ana-0001"})
        created = host.receive_json()
        code = created["code"]
        assert created["status"] == "waiting"
        assert created["you"]["seat"] == 0
        assert created["hostSeat"] == 0

        sockets = {0: host}
        for index, (name, token) in enumerate(
            [("Bia", "token-bia-0002"), ("Caio", "token-caio-0003"), ("Duda", "token-duda-0004")], start=1
        ):
            guest = stack.enter_context(client.websocket_connect("/ws"))
            sockets[index] = guest
            guest.send_json({"type": "join", "code": code.lower(), "name": name, "token": token})
            states = receive_all(sockets)
            assert states[index]["you"]["seat"] == index
            assert states[index]["code"] == code
            assert states[0]["hostSeat"] == 0

        sockets[1].send_json({"type": "add_bot"})
        assert sockets[1].receive_json()["type"] == "error"

        host.send_json({"type": "start"})
        started = receive_all(sockets)
        hands = {index: state["you"]["hand"] for index, state in started.items()}
        assert all(len(hand) == 13 for hand in hands.values())
        assert all(state["status"] == "playing" for state in started.values())

        starter = next(index for index, hand in hands.items() if "3♦" in hand)
        other_card = next(card for card in hands[starter] if card != "3♦")
        sockets[starter].send_json({"type": "play", "cards": [other_card]})
        error = sockets[starter].receive_json()
        assert error["type"] == "error"
        assert "visão dourada" in error["message"]

        sockets[starter].send_json({"type": "play", "cards": ["3♦"]})
        updated = receive_all(sockets)
        for index, state in updated.items():
            assert state["game"]["currentPlay"]["owner"] == starter
            assert state["game"]["turn"] == (starter + 1) % 4
            assert state["seats"][starter]["cardsLeft"] == 12
            assert state["game"]["mambaia"] == "3♥"
            if index == starter:
                assert "3♦" not in state["you"]["hand"]
                assert len(state["you"]["hand"]) == 12
            else:
                assert len(state["you"]["hand"]) == 13

        sockets[2].send_json({"type": "chat", "text": "  bora   jogar  "})
        chatted = receive_all(sockets)
        for state in chatted.values():
            chat_entries = [entry for entry in state["log"] if entry["kind"] == "chat"]
            assert chat_entries[-1]["text"] == "bora jogar"
            assert chat_entries[-1]["seat"] == 2
            assert chat_entries[-1]["name"] == "Caio"


def test_solo_full_game_with_bots_and_restart(client, monkeypatch) -> None:
    monkeypatch.setattr(server, "BOT_DELAY", 0.005)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "solo", "name": "Ana", "token": "token-ana-0001"})
        state = ws.receive_json()
        steps = 0
        while state["status"] != "finished":
            steps += 1
            assert steps < 3000, "partida travou"
            if state["game"]["yourTurn"]:
                ws.send_json(server_move(state))
            state = ws.receive_json()
        winner = state["game"]["winner"]
        assert winner is not None
        assert state["seats"][winner]["cardsLeft"] == 0
        assert any(entry["kind"] == "win" for entry in state["log"])

        ws.send_json({"type": "restart"})
        fresh = ws.receive_json()
        while fresh["type"] != "state":
            fresh = ws.receive_json()
        assert fresh["status"] == "playing"
        assert len(fresh["you"]["hand"]) == 13
        assert fresh["game"]["winner"] is None


def test_reconnect_reclaims_seat_with_token(client, monkeypatch) -> None:
    monkeypatch.setattr(server, "BOT_DELAY", 60)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "create", "name": "Ana", "token": "token-ana-0001"})
        code = ws.receive_json()["code"]
        ws.send_json({"type": "add_bot"})
        ws.receive_json()
        ws.send_json({"type": "start"})
        state = ws.receive_json()
        hand_before = state["you"]["hand"]
    with client.websocket_connect("/ws") as ws2:
        ws2.send_json({"type": "join", "code": code, "name": "Outra Pessoa", "token": "token-beto-9999"})
        error = ws2.receive_json()
        assert error["type"] == "error"
        assert "mesa já tá em jogo" in error["message"]
        ws2.send_json({"type": "join", "code": code, "name": "Ana", "token": "token-ana-0001"})
        reclaimed = ws2.receive_json()
        assert reclaimed["type"] == "state"
        assert reclaimed["you"]["seat"] == 0
        assert reclaimed["you"]["hand"] == hand_before
        assert reclaimed["seats"][0]["connected"] is True
        assert reclaimed["hostSeat"] == 0
        assert any("voltou" in entry["text"] for entry in reclaimed["log"])


def test_leave_and_waiting_room_host_transfer(client) -> None:
    with client.websocket_connect("/ws") as ws1:
        ws1.send_json({"type": "create", "name": "Ana", "token": "token-ana-0001"})
        code = ws1.receive_json()["code"]
        with client.websocket_connect("/ws") as ws2:
            ws2.send_json({"type": "join", "code": code, "name": "Bia", "token": "token-bia-0002"})
            state2 = ws2.receive_json()
            ws1.receive_json()
            assert state2["hostSeat"] == 0
            ws1.send_json({"type": "leave"})
            assert ws1.receive_json()["type"] == "left"
            after = ws2.receive_json()
            assert after["hostSeat"] == 1
            assert after["seats"][0]["name"] is None
            assert sum(1 for seat in after["seats"] if seat["name"]) == 1
