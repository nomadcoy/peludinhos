from __future__ import annotations

import random

import pytest

from peludinhos.cards import MAMBAIA, Card
from peludinhos.game import Game, GameError
from peludinhos.rules import ComboError


def cards(*codes: str) -> list[Card]:
    return [Card.parse(code) for code in codes]


def game_with(hands, starter=0, mambaia_played=True, **options) -> Game:
    return Game.from_hands(hands, starter=starter, mambaia_played=mambaia_played, **options)


def simple_hands():
    return [
        ["3♦", "5♦", "7♦", "9♦", "J♦"],
        ["4♣", "5♣", "7♣", "9♣", "J♣"],
        ["6♥", "7♥", "9♥", "J♥", "Q♥"],
        ["8♠", "9♠", "10♠", "J♠", "Q♠"],
    ]


def test_deal_gives_thirteen_cards_each_and_starter_holds_mambaia() -> None:
    for seed in range(30):
        game = Game.deal(random.Random(seed))
        assert [len(hand) for hand in game.hands] == [13, 13, 13, 13]
        all_cards = [card for hand in game.hands for card in hand]
        assert len(set(all_cards)) == 52
        assert MAMBAIA in game.hands[game.turn]
        assert game.current_play is None
        assert game.must_include == MAMBAIA


def test_first_play_must_contain_mambaia() -> None:
    game = game_with(simple_hands(), mambaia_played=False)
    with pytest.raises(GameError):
        game.play(0, cards("5♦"))
    events = game.play(0, cards("3♦"))
    assert events[0]["kind"] == "play"
    assert game.mambaia_played is True
    assert game.must_include is None
    assert game.turn == 1


def test_turn_order_and_trick_reset() -> None:
    game = game_with(simple_hands(), starter=0)
    game.play(0, cards("3♦"))
    assert game.turn == 1
    with pytest.raises(GameError):
        game.play(2, cards("4♣"))
    game.play(1, cards("4♣"))
    game.play(2, cards("6♥"))
    game.pass_turn(3)
    game.pass_turn(0)
    events = game.pass_turn(1)
    assert events[-1] == {"kind": "trick_reset", "seat": 2}
    assert game.current_play is None
    assert game.current_owner is None
    assert game.passed == set()
    assert game.turn == 2


def test_passing_player_is_out_until_trick_resets() -> None:
    game = game_with(simple_hands(), starter=0)
    game.play(0, cards("3♦"))
    assert game.pass_turn(1)[0]["kind"] == "pass"
    game.play(2, cards("6♥"))
    assert game.pass_turn(3)[0]["kind"] == "pass"
    events = game.pass_turn(0)
    assert events[0] == {"kind": "pass", "seat": 0}
    assert events[-1] == {"kind": "trick_reset", "seat": 2}
    assert game.turn == 2
    assert game.current_play is None


def test_cannot_pass_when_leading() -> None:
    game = game_with(simple_hands(), starter=0)
    with pytest.raises(GameError):
        game.pass_turn(0)
    game.play(0, cards("3♦"))
    game.play(1, cards("4♣"))
    game.play(2, cards("6♥"))
    game.pass_turn(3)
    game.pass_turn(0)
    game.pass_turn(1)
    with pytest.raises(GameError):
        game.pass_turn(2)


def test_pair_only_dies_to_higher_pair() -> None:
    game = game_with([
        ["3♦", "3♣", "8♦", "2♥"],
        ["4♣", "4♥", "9♦", "A♠"],
        ["5♥", "6♥", "7♥", "8♥"],
        ["9♠", "10♠", "J♠", "Q♠"],
    ])
    game.play(0, cards("3♦", "3♣"))
    with pytest.raises(GameError):
        game.play(1, cards("4♣"))
    with pytest.raises(ComboError):
        game.play(1, cards("4♣", "9♦"))
    game.play(1, cards("4♣", "4♥"))
    assert game.turn == 2


def test_winner_when_hand_empties() -> None:
    game = game_with([
        ["3♦", "5♦"],
        ["4♣", "5♣", "7♣"],
        ["6♥", "7♥", "9♥"],
        ["8♠", "9♠", "10♠"],
    ])
    game.play(0, cards("3♦"))
    game.pass_turn(1)
    game.pass_turn(2)
    game.pass_turn(3)
    assert game.turn == 0
    assert game.current_play is None
    events = game.play(0, cards("5♦"))
    assert events[-1] == {"kind": "win", "seat": 0}
    assert game.winner == 0
    assert game.over
    with pytest.raises(GameError):
        game.play(1, cards("4♣"))


def test_errors_for_missing_cards_and_wrong_turn() -> None:
    game = game_with(simple_hands(), starter=0)
    with pytest.raises(GameError):
        game.play(1, cards("3♦"))
    with pytest.raises(GameError):
        game.play(0, cards("4♣"))
    with pytest.raises(GameError):
        game.play(0, cards("9♦", "9♦"))
    with pytest.raises(ComboError):
        game.play(0, cards("3♦", "5♦"))
    with pytest.raises(ComboError):
        game.play(0, cards("3♦", "5♦", "7♦", "9♦"))


def test_legal_combos_respects_current_play() -> None:
    game = game_with([
        ["3♦", "3♣", "8♦", "2♥", "5♠", "5♥"],
        ["4♣"],
        ["5♥", "6♥", "5♦"],
        ["5♣"],
    ])
    game.play(0, cards("3♦"))
    game.play(1, cards("4♣"))
    legal = game.legal_combos(2)
    assert {c.type for c in legal} == {"single"}
    assert {c.cards[0].code for c in legal} == {"5♥", "6♥", "5♦"}
    assert all(c.strength[0] > 1 for c in legal)


def test_mambaia_is_lowest_card_not_played_yet() -> None:
    game = game_with(
        [
            ["3♦", "3♥", "4♦", "7♣"],
            ["3♠", "5♦", "8♣", "9♣"],
            ["3♣", "6♦", "10♣", "J♣"],
            ["4♥", "6♣", "Q♦", "K♣"],
        ],
        starter=0,
        mambaia_played=False,
    )
    assert game.mambaia == Card.parse("3♦")
    game.play(0, cards("3♦"))
    assert game.mambaia == Card.parse("3♥")
    for seat in (1, 2, 3):
        game.pass_turn(seat)
    game.play(0, cards("3♥"))
    assert game.mambaia == Card.parse("3♠")
    for seat in (1, 2, 3):
        game.pass_turn(seat)
    game.play(0, cards("4♦"))
    assert game.mambaia == Card.parse("3♠")


def test_quadra_is_playable_and_dies_to_straight_flush() -> None:
    game = game_with(
        [
            ["6♦", "6♣", "6♠", "6♥", "3♣", "2♥"],
            ["9♠", "10♠", "J♠", "Q♠", "K♠", "2♦"],
            ["3♦", "4♦", "5♦", "7♦", "8♦"],
            ["4♣", "5♣", "7♣", "8♣", "9♣"],
        ],
        starter=0,
    )
    events = game.play(0, cards("6♦", "6♣", "6♠", "6♥", "3♣"))
    assert events[0]["type"] == "four"
    assert events[0]["label"] == "quadra de 6 com 3"
    assert game.turn == 1
    events = game.play(1, cards("9♠", "10♠", "J♠", "Q♠", "K♠"))
    assert events[0]["type"] == "straight_flush"
    assert game.turn == 2
    assert game.current_owner == 1


def test_five_card_same_category_only_mode() -> None:
    game = game_with(
        [
            ["10♦", "J♣", "Q♠", "K♥", "A♣", "4♦"],
            ["3♠", "5♠", "7♠", "9♠", "J♠", "5♦"],
            ["2♥", "2♣"],
            ["6♥", "6♣"],
        ],
        cross_category_five=False,
    )
    game.play(0, cards("10♦", "J♣", "Q♠", "K♥", "A♣"))
    with pytest.raises(GameError):
        game.play(1, cards("3♠", "5♠", "7♠", "9♠", "J♠"))


def test_five_card_cross_category_by_default() -> None:
    game = game_with([
        ["10♦", "J♣", "Q♠", "K♥", "A♣", "3♥"],
        ["3♠", "5♠", "7♠", "9♠", "J♠", "4♥"],
        ["2♥", "2♣"],
        ["6♥", "6♣"],
    ])
    game.play(0, cards("10♦", "J♣", "Q♠", "K♥", "A♣"))
    game.play(1, cards("3♠", "5♠", "7♠", "9♠", "J♠"))
    assert game.current_owner == 1
    assert game.turn == 2
