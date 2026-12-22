from __future__ import annotations

from dataclasses import dataclass

RANKS = ("3", "4", "5", "6", "7", "8", "9", "10", "J", "K", "Q", "A", "2")
SUITS = ("♦", "♥", "♠", "♣")
RANK_INDEX = {rank: i for i, rank in enumerate(RANKS)}
SUIT_INDEX = {suit: i for i, suit in enumerate(SUITS)}


@dataclass(frozen=True, slots=True)
class Card:
    rank: str
    suit: str

    @property
    def rank_index(self) -> int:
        return RANK_INDEX[self.rank]

    @property
    def suit_index(self) -> int:
        return SUIT_INDEX[self.suit]

    @property
    def code(self) -> str:
        return f"{self.rank}{self.suit}"

    @property
    def is_red(self) -> bool:
        return self.suit in ("♥", "♦")

    @classmethod
    def parse(cls, code: str) -> "Card":
        code = str(code).strip()
        if len(code) < 2:
            raise ValueError(f"Carta inválida: {code!r}")
        rank, suit = code[:-1].upper(), code[-1]
        if rank not in RANK_INDEX or suit not in SUIT_INDEX:
            raise ValueError(f"Carta inválida: {code!r}")
        return cls(rank, suit)

    def __str__(self) -> str:
        return self.code


MAMBAIA = Card("3", "♦")
RONALDO = Card("Q", "♣")


def full_deck() -> list[Card]:
    return [Card(rank, suit) for suit in SUITS for rank in RANKS]
