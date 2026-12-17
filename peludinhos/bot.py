from __future__ import annotations

from collections import Counter

from .cards import Card
from .game import Game
from .rules import FIVE_ORDER, Combo

BOT_NAMES = (
    "Cabral",
    "Marcinha",
    "Lili",
    "Laurinha",
    "Sorió",
    "Conde",
    "Renatin",
    "Feioso",
    "Cosme",
    "Aldo",
    "Tia Neide",
    "Danigol",
    "Varguinha",
    "Jorge Alexandre",
    "Estér",
    "Bruxo",
    "Zé do Caixão (Seu Mujica)",
    "Gomes",
    "Allejo",
    "Garrincha",
    "Trótski",
    "Tio Válter",
    "Mussum",
    "Sílvio",
    "Dercy Gonçalves",
    "Chico Anysio",
    "Pelé",
    "João Leno",
)

def _power(combo: Combo) -> int:
    return max(card.rank_index for card in combo.cards)


def _has_nuke(combo: Combo) -> bool:
    return any(card.rank_index >= 11 for card in combo.cards)


def _choose_lead(hand: list[Card], legal: list[Combo], first_play: bool) -> Combo:
    if len(hand) == 1:
        return legal[0]
    whole_hand = [c for c in legal if c.size == len(hand)]
    if whole_hand:
        return whole_hand[0]
    if first_play:
        singles = [c for c in legal if c.type == "single"]
        if singles:
            return min(singles, key=lambda c: c.strength)
    hand_size = len(hand)
    cheap = [c for c in legal if not (hand_size > 6 and _has_nuke(c))] or legal
    return min(cheap, key=lambda c: (_power(c) - 2.2 * c.size, _power(c), -c.size))


def _choose_follow(game: Game, seat: int, legal: list[Combo]) -> Combo | None:
    hand = game.hands[seat]
    current = game.current_play
    size = len(hand)
    whole_hand = [c for c in legal if c.size == size]
    if whole_hand:
        return whole_hand[0]
    rank_counts = Counter(card.rank for card in hand)

    def key(combo: Combo):
        category = FIVE_ORDER.index(combo.type) if combo.size == 5 else 0
        breaks_group = 0
        if combo.type == "single" and size > 6:
            breaks_group = 1 if rank_counts[combo.cards[0].rank] >= 2 else 0
        return (breaks_group, category, combo.strength)

    best = min(legal, key=key)
    if size >= 7 and current is not None and current.size <= 2 and _has_nuke(best):
        return None
    return best


def choose_move(game: Game, seat: int) -> tuple[str, list[str]]:
    legal = game.legal_combos(seat)
    if not legal:
        return ("pass", [])
    hand = game.hands[seat]
    if game.current_play is None:
        combo = _choose_lead(hand, legal, first_play=not game.mambaia_played)
        return ("play", [card.code for card in combo.cards])
    combo = _choose_follow(game, seat, legal)
    if combo is None:
        return ("pass", [])
    return ("play", [card.code for card in combo.cards])
