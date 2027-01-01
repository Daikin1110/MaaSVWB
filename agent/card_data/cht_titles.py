"""Match Traditional Chinese clients against the Simplified card index."""
from __future__ import annotations

from dataclasses import replace

from battle_engine.models import CardCatalog
from battle_engine.observer import normalize_card_name

from .cht_names import CHT_NAMES


def with_cht_titles(catalog: CardCatalog) -> CardCatalog:
    """Add official Traditional titles as aliases. IDs, display names and deck codes stay unchanged.

    The index can hold several IDs with one Simplified title. They share the
    Traditional title too, so the selected deck still decides between them.
    """
    by_name: dict[str, set[str]] = {}
    for cid, title in CHT_NAMES.items():
        if card := catalog.cards.get(cid):
            by_name.setdefault(card.name, set()).add(title)
    cards = {}
    for cid, card in catalog.cards.items():
        known = {normalize_card_name(t) for t in (card.name, *card.aliases)}
        extra = []
        for title in sorted(by_name.get(card.name, ())):
            if (key := normalize_card_name(title)) and key not in known:
                known.add(key)
                extra.append(title)
        cards[cid] = replace(card, aliases=(*card.aliases, *extra)) if extra else card
    return replace(catalog, cards=cards)
