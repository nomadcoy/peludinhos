from __future__ import annotations

import random

from peludinhos.bot import BOT_NAMES, choose_move
from peludinhos.cards import Card
from peludinhos.game import Game
from peludinhos.rules import ComboError, beats, classify


def play(game: Game, seat: int, *codes: str) -> list[dict]:
    return game.play(seat, [Card.parse(code) for code in codes])


def resolve(game: Game, seat: int) -> list[dict]:
    action, codes = choose_move(game, seat)
    if action == "pass":
        return game.pass_turn(seat)
    return game.play(seat, [Card.parse(code) for code in codes])


def test_bot_names_are_unique() -> None:
    assert len(BOT_NAMES) == len(set(BOT_NAMES))
    assert len(BOT_NAMES) >= 8


def test_bot_opens_with_mambaia() -> None:
    for seed in range(10):
        game = Game.deal(random.Random(seed))
        seat = game.turn
        action, codes = choose_move(game, seat)
        assert action == "play"
        assert codes == ["3♦"]


def test_bot_follows_with_lowest_legal_single() -> None:
    game = Game.from_hands([
        ["3♦", "4♦"],
        ["5♣", "6♣"],
        ["9♥", "10♥"],
        ["J♠", "Q♠"],
    ])
    play(game, 0, "3♦")
    action, codes = choose_move(game, 1)
    assert action == "play"
    assert codes == ["5♣"]


def test_bot_cannot_beat_and_passes() -> None:
    game = Game.from_hands([
        ["3♦", "4♣"],
        ["5♣", "6♣"],
        ["9♥", "10♥"],
        ["2♠", "Q♠"],
    ])
    play(game, 0, "3♦")
    play(game, 1, "5♣")
    play(game, 2, "9♥")
    game.hands[3] = [Card.parse("4♠")]
    game.turn = 3
    action, _ = choose_move(game, 3)
    assert action == "pass"


def test_bot_plays_whole_hand_to_win() -> None:
    game = Game.from_hands([
        ["3♦", "4♣", "5♣", "6♣", "7♣"],
        ["8♣", "9♣"],
        ["10♥", "J♥"],
        ["Q♠", "K♠"],
    ], mambaia_played=False)
    action, codes = choose_move(game, 0)
    assert action == "play"
    assert sorted(codes) == sorted(["3♦", "4♣", "5♣", "6♣", "7♣"])
    events = game.play(0, [Card.parse(code) for code in codes])
    assert events[-1]["kind"] == "win"


def test_bot_follows_with_cheapest_beat() -> None:
    game = Game.from_hands([
        ["3♦", "6♦", "8♣", "K♣"],
        ["9♣", "J♣", "A♣", "2♣"],
        ["4♥", "4♠", "7♥", "7♠"],
        ["5♠", "10♠", "Q♠", "3♠"],
    ])
    play(game, 0, "3♦")
    action, codes = choose_move(game, 1)
    assert action == "play"
    assert codes == ["9♣"]


def test_bots_finish_games_without_illegal_moves() -> None:
    for seed in range(40):
        game = Game.deal(random.Random(seed))
        turns = 0
        while not game.over:
            turns += 1
            assert turns < 600, "partida de bots não terminou"
            seat = game.turn
            before = set(game.hands[seat])
            action, codes = choose_move(game, seat)
            if action == "pass":
                events = game.pass_turn(seat)
                assert events[0]["kind"] == "pass"
            else:
                parsed = [Card.parse(code) for code in codes]
                assert len(set(parsed)) == len(parsed)
                assert set(parsed) <= before
                try:
                    combo = classify(parsed)
                except ComboError as exc:
                    raise AssertionError(f"bot jogou arranjo inválido: {codes}") from exc
                if not game.mambaia_played:
                    assert Card.parse("3♦") in parsed
                if game.current_play is not None:
                    assert beats(combo, game.current_play)
                events = game.play(seat, parsed)
                assert any(event["kind"] == "play" for event in events)
            assert len(game.hands[seat]) == len(before) - (0 if action == "pass" else len(codes))
        assert game.winner is not None
        assert game.hands[game.winner] == []
