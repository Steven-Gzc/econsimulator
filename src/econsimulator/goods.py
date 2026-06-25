"""Goods and price anchors used by the local market."""

from enum import StrEnum


class Good(StrEnum):
    """Tradable goods in the one-state closed market."""

    GRAIN = "grain"
    FRUIT = "fruit"
    COTTON = "cotton"
    WOOD = "wood"
    IRON = "iron"
    COAL = "coal"
    TOOLS = "tools"
    CLOTHES = "clothes"
    FURNITURE = "furniture"
    SERVICES = "services"


BASE_PRICES: dict[Good, float] = {
    Good.GRAIN: 20.0,
    Good.FRUIT: 30.0,
    Good.COTTON: 30.0,
    Good.WOOD: 20.0,
    Good.IRON: 40.0,
    Good.COAL: 30.0,
    Good.TOOLS: 60.0,
    Good.CLOTHES: 50.0,
    Good.FURNITURE: 60.0,
    Good.SERVICES: 30.0,
}


def goods_in_display_order() -> list[Good]:
    """Return goods in a stable order for reports and CLI output."""

    return list(BASE_PRICES)
