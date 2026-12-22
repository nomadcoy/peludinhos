from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Sequence

from .cards import MAMBAIA, RANKS, SUITS, Card, full_deck
from .rules import Combo, ComboError, beats, classify, enumerate_combos

PLAYERS = 4
HAND_SIZE = 13


class GameError(Exception):
    pass


@dataclass
class Game:
    hands: list[list[Card]]
    turn: int
    current_play: Combo | None = None
    current_owner: int | None = None
    passed: set[int] = field(default_factory=set)
    mambaia_played: bool = False
    played: set[Card] = field(default_factory=set)
    winner: int | None = None
    allow_two_in_straight: bool = True
    cross_category_five: bool = True
    events: list[dict] = field(default_factory=list)

    @classmethod
    def deal(cls, rng: random.Random | None = None, **options) -> "Game":
        rng = rng or random.Random()
        deck = full_deck()
        rng.shuffle(deck)
        hands = [
            sorted(deck[i * HAND_SIZE:(i + 1) * HAND_SIZE], key=lambda c: (c.rank_index, c.suit_index))
            for i in range(PLAYERS)
        ]
        starter = next(i for i, hand in enumerate(hands) if MAMBAIA in hand)
        return cls(hands=hands, turn=starter, **options)

    @classmethod
    def from_hands(
        cls,
        hands: Sequence[Sequence[str | Card]],
        starter: int | None = None,
        *,
        mambaia_played: bool = True,
        **options,
    ) -> "Game":
        parsed = [
            sorted(
                (c if isinstance(c, Card) else Card.parse(c) for c in hand),
                key=lambda c: (c.rank_index, c.suit_index),
            )
            for hand in hands
        ]
        if starter is None:
            starter = next((i for i, hand in enumerate(parsed) if MAMBAIA in hand), 0)
        return cls(hands=parsed, turn=starter, mambaia_played=mambaia_played, **options)

    @property
    def over(self) -> bool:
        return self.winner is not None

    @property
    def must_include(self) -> Card | None:
        return None if self.mambaia_played else MAMBAIA

    @property
    def mambaia(self) -> Card | None:
        for rank in RANKS:
            for suit in SUITS:
                card = Card(rank, suit)
                if card not in self.played:
                    return card
        return None

    def _advance(self, events: list[dict], after: int) -> None:
        candidate = (after + 1) % PLAYERS
        while candidate in self.passed:
            candidate = (candidate + 1) % PLAYERS
        if candidate == self.current_owner:
            leader = candidate
            self.current_play = None
            self.current_owner = None
            self.passed.clear()
            self.turn = leader
            events.append({"kind": "trick_reset", "seat": leader})
        else:
            self.turn = candidate

    def legal_combos(self, seat: int) -> list[Combo]:
        combos = enumerate_combos(self.hands[seat], allow_two_in_straight=self.allow_two_in_straight)
        legal: list[Combo] = []
        for combo in combos:
            if not self.mambaia_played and MAMBAIA not in combo.cards:
                continue
            if self.current_play is not None and not beats(
                combo, self.current_play, cross_category_five=self.cross_category_five
            ):
                continue
            legal.append(combo)
        return legal

    def can_play(self, seat: int) -> bool:
        return bool(self.legal_combos(seat))

    def play(self, seat: int, cards: Sequence[Card]) -> list[dict]:
        if self.winner is not None:
            raise GameError("A partida já acabou.")
        if seat != self.turn:
            raise GameError("Não é a sua vez, calma aí.")
        cards = list(cards)
        hand = self.hands[seat]
        seen: set[Card] = set()
        for card in cards:
            if card in seen:
                raise GameError(f"Carta repetida: {card}.")
            seen.add(card)
            if card not in hand:
                raise GameError(f"Você não tem {card} na mão.")
        combo = classify(cards, allow_two_in_straight=self.allow_two_in_straight)
        if not self.mambaia_played and MAMBAIA not in cards:
            raise GameError("A primeira jogada do jogo tem que levar a visão dourada (3♦).")
        if self.current_play is not None and not beats(
            combo, self.current_play, cross_category_five=self.cross_category_five
        ):
            raise GameError(
                f"{combo.describe()} não mata {self.current_play.describe()}. Tenta outro arranjo ou passa."
            )
        for card in cards:
            hand.remove(card)
        self.played.update(cards)
        if MAMBAIA in cards:
            self.mambaia_played = True
        self.current_play = combo
        self.current_owner = seat
        events: list[dict] = [
            {
                "kind": "play",
                "seat": seat,
                "cards": [c.code for c in combo.cards],
                "label": combo.describe(),
                "type": combo.type,
            }
        ]
        if not hand:
            self.winner = seat
            events.append({"kind": "win", "seat": seat})
            self.events.extend(events)
            return events
        self._advance(events, seat)
        self.events.extend(events)
        return events

    def pass_turn(self, seat: int) -> list[dict]:
        if self.winner is not None:
            raise GameError("A partida já acabou.")
        if seat != self.turn:
            raise GameError("Não é a sua vez, calma aí.")
        if self.current_play is None:
            raise GameError("Você lidera a rodada — não dá pra passar.")
        self.passed.add(seat)
        events: list[dict] = [{"kind": "pass", "seat": seat}]
        self._advance(events, seat)
        self.events.extend(events)
        return events


__all__ = ["ComboError", "Game", "GameError", "PLAYERS"]
