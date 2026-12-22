from __future__ import annotations

import asyncio
import json
import random
import secrets
import time
from dataclasses import dataclass, field
from pathlib import Path

from starlette.applications import Starlette
from starlette.routing import Mount, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocket, WebSocketDisconnect

from .bot import BOT_NAMES, choose_move
from .cards import MAMBAIA, Card
from .game import Game, GameError
from .rules import ComboError

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"
ROOM_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ"
MAX_LOG = 80
LOG_SENT = 60
BOT_DELAY = 0.9
CLEANUP_SECONDS = 600.0
PLAYERS = 4


@dataclass
class Seat:
    name: str
    token: str | None
    is_bot: bool = False
    connected: bool = False
    ws: WebSocket | None = field(default=None, repr=False)


@dataclass
class Room:
    code: str
    seats: list[Seat | None] = field(default_factory=lambda: [None] * PLAYERS)
    host_seat: int | None = None
    status: str = "waiting"
    game: Game | None = None
    log: list[dict] = field(default_factory=list)
    bot_task: asyncio.Task | None = field(default=None, repr=False)
    cleanup_task: asyncio.Task | None = field(default=None, repr=False)
    created_at: float = field(default_factory=time.monotonic)


ROOMS: dict[str, Room] = {}


def reset_rooms() -> None:
    for room in list(ROOMS.values()):
        for task in (room.bot_task, room.cleanup_task):
            if task is not None and not task.done():
                task.cancel()
    ROOMS.clear()


def _clean_name(raw: object, default: str = "Anônimo") -> str:
    name = " ".join(str(raw or "").split())[:18]
    return name or default


def _clean_token(raw: object) -> str:
    token = str(raw or "").strip()[:64]
    if len(token) >= 8:
        return token
    return secrets.token_urlsafe(12)


def _new_room_code() -> str:
    while True:
        code = "".join(secrets.choice(ROOM_ALPHABET) for _ in range(4))
        if code not in ROOMS:
            return code


def _log(room: Room, kind: str, text: str, seat: int | None = None, name: str | None = None) -> None:
    entry: dict = {"kind": kind, "seat": seat, "text": text}
    if name is not None:
        entry["name"] = name
    room.log.append(entry)
    if len(room.log) > MAX_LOG:
        del room.log[:-MAX_LOG]


def _bot_name(room: Room) -> str:
    used = {s.name for s in room.seats if s is not None}
    for name in random.sample(BOT_NAMES, len(BOT_NAMES)):
        if name not in used:
            return name
    return "CPU"


def _add_bot(room: Room) -> bool:
    free = next((i for i, s in enumerate(room.seats) if s is None), None)
    if free is None:
        return False
    name = _bot_name(room)
    room.seats[free] = Seat(name=name, token=None, is_bot=True, connected=True)
    _log(room, "system", f"{name} (CPU) sentou na mesa.")
    return True


def _is_auto(seat: Seat | None) -> bool:
    return seat is not None and (seat.is_bot or not seat.connected)


def _next_host(room: Room) -> int | None:
    start = room.host_seat
    offsets = range(1, PLAYERS + 1) if start is not None else range(PLAYERS)
    for offset in offsets:
        index = ((start or 0) + offset) % PLAYERS
        seat = room.seats[index]
        if seat is not None and not seat.is_bot and seat.connected:
            return index
    return None


def _name_of(room: Room, index: int | None) -> str:
    if index is None:
        return "?"
    seat = room.seats[index]
    return seat.name if seat is not None else "?"


def snapshot(room: Room, viewer_seat: int | None) -> dict:
    seats = []
    for index, seat in enumerate(room.seats):
        if seat is None:
            seats.append({
                "index": index, "name": None, "isBot": False, "connected": False,
                "cardsLeft": 0, "you": False,
            })
            continue
        cards_left = len(room.game.hands[index]) if room.game is not None else 0
        seats.append({
            "index": index, "name": seat.name, "isBot": seat.is_bot,
            "connected": seat.connected, "cardsLeft": cards_left,
            "you": index == viewer_seat,
        })
    game_payload = None
    hand_codes: list[str] = []
    if room.game is not None:
        game = room.game
        if viewer_seat is not None:
            hand_codes = [card.code for card in game.hands[viewer_seat]]
        current_play = None
        if game.current_play is not None:
            current_play = {
                "cards": [card.code for card in game.current_play.cards],
                "label": game.current_play.describe(),
                "type": game.current_play.type,
                "size": game.current_play.size,
                "owner": game.current_owner,
            }
        mambaia = game.mambaia
        game_payload = {
            "turn": game.turn,
            "currentPlay": current_play,
            "passed": sorted(game.passed),
            "mustInclude": None if game.mambaia_played else MAMBAIA.code,
            "mambaia": mambaia.code if mambaia is not None else None,
            "winner": game.winner,
            "yourTurn": viewer_seat is not None and game.turn == viewer_seat and game.winner is None,
        }
    return {
        "type": "state",
        "code": room.code,
        "status": room.status,
        "hostSeat": room.host_seat,
        "seats": seats,
        "you": {"seat": viewer_seat, "hand": hand_codes},
        "game": game_payload,
        "log": room.log[-LOG_SENT:],
    }


async def broadcast(room: Room) -> None:
    for index, seat in enumerate(room.seats):
        if seat is None or seat.is_bot or not seat.connected or seat.ws is None:
            continue
        try:
            await seat.ws.send_json(snapshot(room, index))
        except Exception:
            pass


async def _error(websocket: WebSocket, message: str) -> None:
    try:
        await websocket.send_json({"type": "error", "message": message})
    except Exception:
        pass


def _log_events(room: Room, events: list[dict]) -> None:
    for event in events:
        kind = event["kind"]
        if kind == "play":
            cards = " ".join(event["cards"])
            _log(room, "play", f"{_name_of(room, event['seat'])} jogou {event['label']} ({cards})", event["seat"])
        elif kind == "pass":
            _log(room, "pass", f"{_name_of(room, event['seat'])} passou.", event["seat"])
        elif kind == "trick_reset":
            _log(room, "system", f"Mesada limpa — {_name_of(room, event['seat'])} lidera a próxima.", event["seat"])
        elif kind == "win":
            _log(room, "win", f"{_name_of(room, event['seat'])} BATEU! PELUDINHOS!", event["seat"])


def _start_game(room: Room) -> None:
    for index, seat in enumerate(room.seats):
        if seat is None:
            room.seats[index] = Seat(name=_bot_name(room), token=None, is_bot=True, connected=True)
    room.game = Game.deal()
    room.status = "playing"
    _log(room, "system", "— NOVA PARTIDA — 52 cartas na mesa, 13 pra cada um. —")
    _log(room, "system", f"{_name_of(room, room.game.turn)} abre o jogo com a visão dourada (3♦).", room.game.turn)


def _auto_step(room: Room) -> bool:
    if room.status != "playing" or room.game is None or room.game.over:
        return False
    seat_index = room.game.turn
    seat = room.seats[seat_index]
    if not _is_auto(seat):
        return False
    assert seat is not None
    action, codes = choose_move(room.game, seat_index)
    if action == "pass":
        events = room.game.pass_turn(seat_index)
    else:
        events = room.game.play(seat_index, [Card.parse(code) for code in codes])
    _log_events(room, events)
    if room.game.winner is not None:
        room.status = "finished"
    return True


async def _bot_loop(room: Room) -> None:
    try:
        while True:
            await asyncio.sleep(BOT_DELAY)
            if ROOMS.get(room.code) is not room:
                return
            if not _auto_step(room):
                return
            await broadcast(room)
    except asyncio.CancelledError:
        raise
    except Exception:
        return


def _maybe_start_bots(room: Room) -> None:
    if room.status != "playing" or room.game is None or room.game.over:
        return
    seat = room.seats[room.game.turn]
    if not _is_auto(seat):
        return
    if room.bot_task is None or room.bot_task.done():
        room.bot_task = asyncio.create_task(_bot_loop(room))


def _schedule_cleanup(room: Room) -> None:
    if room.cleanup_task is not None and not room.cleanup_task.done():
        return

    async def _cleanup() -> None:
        await asyncio.sleep(CLEANUP_SECONDS)
        if ROOMS.get(room.code) is not room:
            return
        if any(s is not None and not s.is_bot and s.connected for s in room.seats):
            return
        if room.bot_task is not None and not room.bot_task.done():
            room.bot_task.cancel()
        ROOMS.pop(room.code, None)

    room.cleanup_task = asyncio.create_task(_cleanup())


def _drop_room(room: Room) -> None:
    ROOMS.pop(room.code, None)
    for task in (room.bot_task, room.cleanup_task):
        if task is not None and not task.done():
            task.cancel()


async def _detach(room: Room, seat_index: int, ws: WebSocket) -> None:
    if ROOMS.get(room.code) is not room:
        return
    seat = room.seats[seat_index]
    if seat is None or seat.ws is not ws:
        return
    name = seat.name
    if room.status == "waiting":
        room.seats[seat_index] = None
        _log(room, "system", f"{name} vazou da mesa.")
        if room.host_seat == seat_index:
            room.host_seat = _next_host(room)
        if not any(s is not None and not s.is_bot and s.connected for s in room.seats):
            _drop_room(room)
            return
        await broadcast(room)
        return
    seat.connected = False
    seat.ws = None
    if room.status == "playing":
        _log(room, "system", f"{name} caiu — o CPU segura as pontas até voltar.")
    else:
        _log(room, "system", f"{name} saiu.")
    if room.host_seat == seat_index:
        room.host_seat = _next_host(room)
    _maybe_start_bots(room)
    if not any(s is not None and not s.is_bot and s.connected for s in room.seats):
        _schedule_cleanup(room)
    await broadcast(room)


async def _handle_create(
    websocket: WebSocket, name: str, token: str, *, bots: int = 0, start: bool = False
) -> tuple[Room, int]:
    code = _new_room_code()
    room = Room(code=code)
    room.seats[0] = Seat(name=name, token=token, connected=True, ws=websocket)
    room.host_seat = 0
    ROOMS[code] = room
    _log(room, "system", f"Mesa {code} criada por {name}.")
    for _ in range(max(0, min(PLAYERS - 1, bots))):
        _add_bot(room)
    if start:
        _start_game(room)
    await broadcast(room)
    _maybe_start_bots(room)
    return room, 0


async def _handle_join(websocket: WebSocket, raw_code: str, name: str, token: str) -> tuple[Room, int]:
    code = "".join(ch for ch in str(raw_code).upper() if ch.isalnum())[:8]
    room = ROOMS.get(code)
    if room is None:
        raise GameError("Mesa não encontrada. Confere o código aí.")
    for index, seat in enumerate(room.seats):
        if seat is not None and not seat.is_bot and seat.token == token:
            old_ws = seat.ws
            was_connected = seat.connected
            seat.ws = websocket
            seat.connected = True
            if room.host_seat is None:
                room.host_seat = index
            if old_ws is not None and old_ws is not websocket:
                try:
                    await old_ws.close(code=4001)
                except Exception:
                    pass
            if not was_connected and room.status != "waiting":
                _log(room, "system", f"{seat.name} voltou pra mesa.")
            await broadcast(room)
            _maybe_start_bots(room)
            return room, index
    if room.status != "waiting":
        raise GameError("Essa mesa já tá em jogo. Só dá pra voltar com o mesmo navegador/apelido de antes.")
    free = next((i for i, s in enumerate(room.seats) if s is None), None)
    if free is None:
        raise GameError("Mesa lotada (4/4).")
    room.seats[free] = Seat(name=name, token=token, connected=True, ws=websocket)
    if room.host_seat is None:
        room.host_seat = free
    _log(room, "system", f"{name} sentou na mesa.")
    await broadcast(room)
    return room, free


async def _handle_room_action(room: Room, seat_index: int, mtype: str, msg: dict) -> None:
    if mtype == "add_bot":
        if room.host_seat != seat_index:
            raise GameError("Só quem criou a mesa mexe nos CPUs.")
        if room.status != "waiting":
            raise GameError("A mesa já tá em jogo.")
        if not _add_bot(room):
            raise GameError("Mesa já tá lotada (4/4).")
        await broadcast(room)
    elif mtype == "remove_bot":
        if room.host_seat != seat_index:
            raise GameError("Só quem criou a mesa mexe nos CPUs.")
        if room.status != "waiting":
            raise GameError("A mesa já tá em jogo.")
        for index in range(PLAYERS - 1, -1, -1):
            seat = room.seats[index]
            if seat is not None and seat.is_bot:
                room.seats[index] = None
                _log(room, "system", f"{seat.name} (CPU) foi embora.")
                break
        else:
            raise GameError("Não tem nenhum CPU na mesa.")
        await broadcast(room)
    elif mtype == "start":
        if room.host_seat != seat_index:
            raise GameError("Só quem criou a mesa aperta o começar.")
        if room.status != "waiting":
            raise GameError("Essa mesa já tá em jogo.")
        _start_game(room)
        await broadcast(room)
        _maybe_start_bots(room)
    elif mtype == "restart":
        if room.host_seat != seat_index:
            raise GameError("Só quem criou a mesa pode começar outra.")
        if room.status != "finished":
            raise GameError("A partida ainda tá rolando.")
        _start_game(room)
        await broadcast(room)
        _maybe_start_bots(room)
    elif mtype == "play":
        if room.status != "playing" or room.game is None:
            raise GameError("A partida não tá rolando.")
        raw_cards = msg.get("cards")
        if not isinstance(raw_cards, list) or not raw_cards:
            raise GameError("Escolhe as cartas pra jogar.")
        parsed = [Card.parse(str(code)) for code in raw_cards]
        events = room.game.play(seat_index, parsed)
        _log_events(room, events)
        if room.game.winner is not None:
            room.status = "finished"
        await broadcast(room)
        _maybe_start_bots(room)
    elif mtype == "pass":
        if room.status != "playing" or room.game is None:
            raise GameError("A partida não tá rodando.")
        events = room.game.pass_turn(seat_index)
        _log_events(room, events)
        await broadcast(room)
        _maybe_start_bots(room)
    elif mtype == "chat":
        text = " ".join(str(msg.get("text") or "").split())[:200]
        if not text:
            return
        _log(room, "chat", text, seat_index, name=_name_of(room, seat_index))
        await broadcast(room)
    else:
        raise GameError("Não entendi o que você mandou.")


async def ws_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    room: Room | None = None
    seat_index: int | None = None
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                await _error(websocket, "Mensagem malformada.")
                continue
            if not isinstance(msg, dict):
                await _error(websocket, "Mensagem malformada.")
                continue
            mtype = str(msg.get("type") or "")
            if mtype == "ping":
                await websocket.send_json({"type": "pong"})
                continue
            try:
                if mtype in ("create", "solo", "join"):
                    if room is not None and seat_index is not None:
                        await _detach(room, seat_index, websocket)
                        room, seat_index = None, None
                    name = _clean_name(msg.get("name"))
                    token = _clean_token(msg.get("token"))
                    if mtype == "create":
                        room, seat_index = await _handle_create(websocket, name, token)
                    elif mtype == "solo":
                        room, seat_index = await _handle_create(websocket, name, token, bots=PLAYERS - 1, start=True)
                    else:
                        code = str(msg.get("code") or "")
                        room, seat_index = await _handle_join(websocket, code, name, token)
                elif mtype == "leave":
                    if room is not None and seat_index is not None:
                        await _detach(room, seat_index, websocket)
                    room, seat_index = None, None
                    await websocket.send_json({"type": "left"})
                else:
                    if room is None or seat_index is None or ROOMS.get(room.code) is not room:
                        await _error(websocket, "Você não tá em nenhuma mesa.")
                        continue
                    await _handle_room_action(room, seat_index, mtype, msg)
            except (GameError, ComboError, ValueError) as exc:
                await _error(websocket, str(exc))
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        if room is not None and seat_index is not None:
            try:
                await _detach(room, seat_index, websocket)
            except Exception:
                pass


app = Starlette(
    routes=[
        WebSocketRoute("/ws", ws_endpoint),
        Mount("/", app=StaticFiles(directory=str(WEB_DIR), html=True), name="web"),
    ]
)
