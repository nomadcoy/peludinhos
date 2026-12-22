from __future__ import annotations

from peludinhos.cards import MAMBAIA, RONALDO, SUITS, Card, full_deck


def test_deck_has_52_unique_cards() -> None:
    deck = full_deck()
    assert len(deck) == 52
    assert len(set(deck)) == 52
    assert all(sum(1 for c in deck if c.rank == r) == 4 for r in {c.rank for c in deck})


def test_rank_order_has_three_lowest_and_two_highest() -> None:
    assert MAMBAIA.rank_index == 0
    assert Card("2", "♠").rank_index == 12
    assert Card("A", "♥").rank_index == 11


def test_rank_order_has_queen_above_king() -> None:
    assert Card("J", "♠").rank_index == 8
    assert Card("K", "♠").rank_index == 9
    assert Card("Q", "♠").rank_index == 10


def test_suit_order_is_diamonds_hearts_spades_clubs() -> None:
    assert SUITS == ("♦", "♥", "♠", "♣")


def test_parse_roundtrip() -> None:
    for code in ("3♦", "10♠", "J♥", "Q♣", "2♣", "A♠"):
        assert Card.parse(code).code == code


def test_parse_rejects_garbage() -> None:
    for bad in ("", "3", "1♦", "3x", "11♠", "🃏"):
        try:
            Card.parse(bad)
        except ValueError:
            continue
        raise AssertionError(f"deveria recusar {bad!r}")


def test_mambaia_and_ronaldo_codes() -> None:
    assert MAMBAIA.code == "3♦"
    assert RONALDO.code == "Q♣"
