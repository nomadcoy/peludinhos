from __future__ import annotations

import pytest

from peludinhos.cards import RANK_INDEX, Card
from peludinhos.rules import ComboError, beats, classify, enumerate_combos


def cards(*codes: str) -> list[Card]:
    return [Card.parse(code) for code in codes]


def combo(*codes: str):
    return classify(cards(*codes))


def test_single_pair_triple_classification() -> None:
    assert combo("7♦").type == "single"
    dru = combo("7♦", "7♣")
    assert dru.type == "pair"
    assert dru.label == "dru-dru"
    assert dru.strength == (4,)
    tri = combo("7♦", "7♣", "7♠")
    assert tri.type == "triple"
    assert tri.strength == (4,)


@pytest.mark.parametrize(
    "codes",
    [
        (),
        ("7♦", "8♣"),
        ("7♦", "7♣", "8♠"),
        ("7♦", "8♣", "9♠", "10♦"),
    ],
)
def test_invalid_simple_combos(codes) -> None:
    with pytest.raises(ComboError):
        combo(*codes)


def test_duplicate_cards_rejected() -> None:
    with pytest.raises(ComboError):
        combo("7♦", "7♦")


@pytest.mark.parametrize(
    "codes,kind",
    [
        (("3♦", "4♣", "5♠", "6♥", "7♣"), "straight"),
        (("10♠", "J♥", "Q♦", "K♣", "A♠"), "straight"),
        (("J♥", "Q♠", "K♦", "A♣", "2♠"), "straight"),
        (("3♠", "6♠", "9♠", "Q♠", "2♠"), "flush"),
        (("9♦", "9♣", "9♠", "4♥", "4♣"), "full_house"),
        (("K♦", "K♣", "K♠", "K♥", "3♣"), "four"),
        (("6♣", "7♣", "8♣", "9♣", "10♣"), "straight_flush"),
    ],
)
def test_five_card_classification(codes, kind) -> None:
    assert combo(*codes).type == kind


@pytest.mark.parametrize(
    "codes",
    [
        ("3♦", "4♣", "5♠", "6♥", "8♣"),
        ("A♦", "3♣", "4♠", "5♥", "2♣"),
        ("3♦", "4♣", "5♠", "6♥", "2♣"),
        ("3♦", "5♣", "7♠", "9♥", "J♣"),
    ],
)
def test_junk_five_cards_rejected(codes) -> None:
    with pytest.raises(ComboError):
        combo(*codes)


def test_four_of_a_kind_is_quadra() -> None:
    quad = combo("6♦", "6♣", "6♠", "6♥", "3♣")
    assert quad.type == "four"
    assert quad.label == "quadra"
    assert quad.strength == (RANK_INDEX["6"], RANK_INDEX["3"])
    assert quad.describe() == "quadra de 6 com 3"
    quad_ace = combo("6♦", "6♣", "6♠", "6♥", "A♣")
    assert beats(quad_ace, quad)
    assert not beats(quad, quad_ace)


def test_two_in_sequence_is_configurable() -> None:
    top_straight = cards("10♦", "J♣", "Q♥", "K♠", "A♣")
    with_two = cards("J♣", "Q♥", "K♦", "A♠", "2♣")
    assert classify(top_straight, allow_two_in_straight=False).type == "straight"
    with pytest.raises(ComboError):
        classify(with_two, allow_two_in_straight=False)
    assert classify(with_two, allow_two_in_straight=True).type == "straight"
    suited_with_two = cards("J♥", "Q♥", "K♥", "A♥", "2♥")
    assert classify(suited_with_two, allow_two_in_straight=True).type == "straight_flush"
    assert classify(suited_with_two, allow_two_in_straight=False).type == "flush"


def test_pair_only_beats_same_type_higher() -> None:
    pair_sevens = combo("7♦", "7♣")
    pair_eights = combo("8♦", "8♣")
    single_two = combo("2♦")
    trio_sevens = combo("7♦", "7♣", "7♠")
    assert beats(pair_eights, pair_sevens)
    assert not beats(pair_sevens, pair_eights)
    assert not beats(pair_sevens, combo("7♠", "7♥"))
    assert not beats(single_two, pair_sevens)
    assert not beats(trio_sevens, pair_sevens)
    assert not beats(pair_sevens, single_two)


def test_single_two_beats_single_ace() -> None:
    assert beats(combo("2♣"), combo("A♠"))
    assert not beats(combo("K♠"), combo("A♠"))


def test_triple_comparison() -> None:
    assert beats(combo("9♦", "9♣", "9♠"), combo("8♦", "8♣", "8♠"))
    assert not beats(combo("8♦", "8♣", "8♠"), combo("8♥", "8♠", "8♦"))


def test_queen_beats_king_in_new_order() -> None:
    assert beats(combo("Q♠"), combo("K♠"))
    assert not beats(combo("K♠"), combo("Q♠"))
    assert beats(combo("Q♠", "Q♥"), combo("K♦", "K♣"))
    assert beats(combo("A♠"), combo("Q♠"))


def test_five_card_comparisons() -> None:
    straight_low = combo("3♦", "4♣", "5♠", "6♥", "7♣")
    straight_high = combo("4♦", "5♣", "6♠", "7♥", "8♣")
    straight_top = combo("10♦", "J♣", "Q♠", "K♥", "A♣")
    flush_low = combo("3♠", "5♠", "7♠", "9♠", "J♠")
    flush_high = combo("4♥", "6♥", "8♥", "10♥", "Q♥")
    full_low = combo("3♦", "3♣", "3♠", "4♥", "4♣")
    full_high = combo("4♦", "4♣", "4♠", "3♥", "3♣")
    full_trips = combo("5♦", "5♣", "5♠", "2♥", "2♣")
    four_low_kicker = combo("6♦", "6♣", "6♠", "6♥", "3♣")
    four_high_kicker = combo("6♦", "6♣", "6♠", "6♥", "A♣")
    straight_flush = combo("3♣", "4♣", "5♣", "6♣", "7♣")

    assert beats(straight_high, straight_low)
    assert beats(straight_top, straight_high)
    assert beats(flush_high, flush_low)
    assert beats(flush_low, straight_top)
    assert beats(full_high, full_low)
    assert beats(full_trips, full_high)
    assert beats(four_low_kicker, full_trips)
    assert beats(four_high_kicker, four_low_kicker)
    assert beats(straight_flush, four_high_kicker)
    assert beats(straight_flush, flush_high)
    assert not beats(straight_low, flush_low)
    assert not beats(straight_low, straight_low)
    assert not beats(flush_high, full_low)
    assert not beats(full_trips, four_low_kicker)
    assert not beats(four_low_kicker, four_low_kicker)


def test_five_card_same_category_only_mode() -> None:
    flush = combo("3♠", "5♠", "7♠", "9♠", "J♠")
    straight_top = combo("10♦", "J♣", "Q♠", "K♥", "A♣")
    assert not beats(flush, straight_top, cross_category_five=False)
    assert not beats(straight_top, flush, cross_category_five=False)


def test_enumerate_combos_finds_all_sizes() -> None:
    hand = cards("3♦", "3♣", "3♠", "4♥", "4♣", "5♠", "6♥", "7♣")
    found = enumerate_combos(hand)
    sizes = {c.size for c in found}
    assert sizes == {1, 2, 3, 5}
    assert sum(1 for c in found if c.type == "single") == 8
    assert sum(1 for c in found if c.type == "pair") == 3 + 1
    assert sum(1 for c in found if c.type == "triple") == 1
    assert any(c.type == "straight" for c in found)
