from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from typing import Iterable, Sequence

from .cards import Card, RANKS

FIVE_ORDER = ("straight", "flush", "full_house", "four", "straight_flush")

LABELS = {
    "single": "carta",
    "pair": "dru-dru",
    "triple": "trio",
    "straight": "sequência",
    "flush": "flush",
    "full_house": "full house",
    "four": "quadra",
    "straight_flush": "straight flush",
}


class ComboError(ValueError):
    pass


@dataclass(frozen=True)
class Combo:
    type: str
    cards: tuple[Card, ...]
    strength: tuple[int, ...]

    @property
    def size(self) -> int:
        return len(self.cards)

    @property
    def label(self) -> str:
        return LABELS[self.type]

    def describe(self) -> str:
        if self.type == "single":
            return f"carta {RANKS[self.strength[0]]}"
        if self.type == "pair":
            return f"dru-dru de {RANKS[self.strength[0]]}"
        if self.type == "triple":
            return f"trio de {RANKS[self.strength[0]]}"
        if self.type == "straight":
            return f"sequência até {RANKS[self.strength[0]]}"
        if self.type == "straight_flush":
            return f"straight flush até {RANKS[self.strength[0]]}"
        if self.type == "flush":
            return f"flush (carta alta {RANKS[self.strength[0]]})"
        if self.type == "four":
            return f"quadra de {RANKS[self.strength[0]]} com {RANKS[self.strength[1]]}"
        return f"full house de {RANKS[self.strength[0]]} com {RANKS[self.strength[1]]}"


def _ordered(cards: Sequence[Card]) -> tuple[Card, ...]:
    return tuple(sorted(cards, key=lambda c: (-c.rank_index, c.suit_index)))


def classify(cards: Iterable[Card], *, allow_two_in_straight: bool = True) -> Combo:
    cards = list(cards)
    n = len(cards)
    if n == 0:
        raise ComboError("Arranjo vazio: escolhe pelo menos uma carta.")
    if len(set(cards)) != n:
        raise ComboError("Tem carta repetida nesse arranjo.")
    if n > 5:
        raise ComboError("Arranjo gigante: no máximo 5 cartas (1, 2, 3 ou 5).")
    if n == 4:
        raise ComboError("Não existe arranjo de 4 cartas: vai de 1, 2, 3 ou 5.")
    ordered = _ordered(cards)
    idxs = sorted(c.rank_index for c in cards)
    if n == 1:
        return Combo("single", ordered, (idxs[0],))
    if n == 2:
        if idxs[0] != idxs[1]:
            raise ComboError("Dru-dru é duas cartas do mesmo valor.")
        return Combo("pair", ordered, (idxs[0],))
    if n == 3:
        if len(set(idxs)) != 1:
            raise ComboError("Trio é três cartas do mesmo valor.")
        return Combo("triple", ordered, (idxs[0],))

    counts = Counter(idxs)
    flush = len({c.suit for c in cards}) == 1
    uniq = sorted(counts)
    straight = len(uniq) == 5 and uniq[-1] - uniq[0] == 4
    if straight and not allow_two_in_straight and 12 in counts:
        straight = False

    if straight and flush:
        return Combo("straight_flush", ordered, (uniq[-1],))
    if 4 in counts.values():
        quad = next(rank for rank, count in counts.items() if count == 4)
        kicker = next(rank for rank in counts if rank != quad)
        return Combo("four", ordered, (quad, kicker))
    if sorted(counts.values()) == [2, 3]:
        trip = next(rank for rank, count in counts.items() if count == 3)
        pair = next(rank for rank in counts if rank != trip)
        return Combo("full_house", ordered, (trip, pair))
    if flush:
        return Combo("flush", ordered, tuple(sorted(idxs, reverse=True)))
    if straight:
        return Combo("straight", ordered, (uniq[-1],))
    raise ComboError(
        "Cinco cartas que não formam nada: precisa ser sequência, flush, full house, quadra ou straight flush."
    )


def beats(new: Combo, current: Combo, *, cross_category_five: bool = True) -> bool:
    if new.size != current.size:
        return False
    if new.type == current.type:
        return new.strength > current.strength
    if new.size == 5 and cross_category_five:
        return FIVE_ORDER.index(new.type) > FIVE_ORDER.index(current.type)
    return False


def enumerate_combos(cards: Iterable[Card], *, allow_two_in_straight: bool = True) -> list[Combo]:
    cards = list(cards)
    found: list[Combo] = []
    for size in (1, 2, 3, 5):
        for pick in combinations(cards, size):
            try:
                found.append(classify(pick, allow_two_in_straight=allow_two_in_straight))
            except ComboError:
                continue
    return found
