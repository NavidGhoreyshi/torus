"""AnimationController — routes all animation gating (spec §7).

Levels 0-3 gate visual effects progressively:
  0 — nothing moves except live data
  1 — spinner glyphs, focus highlight fades
  2 — + panel transitions, focus glow pulse on running cards (default)
  3 — + animated chart easing, border shimmer on active agent rows
"""

from __future__ import annotations


class AnimationController:
    """Central animation level gate for the torus dashboard."""

    def __init__(self, level: int = 2) -> None:
        self.level = max(0, min(3, level))

    def spinners(self) -> bool:
        """Spinner glyphs animate at level >= 1."""
        return self.level >= 1

    def focus_fade(self) -> bool:
        """Focus highlight fade at level >= 1."""
        return self.level >= 1

    def transitions(self) -> bool:
        """Panel transitions at level >= 2."""
        return self.level >= 2

    def card_glow(self) -> bool:
        """Pulse glow on running project cards at level >= 2."""
        return self.level >= 2

    def chart_easing(self) -> bool:
        """Animated chart easing at level >= 3."""
        return self.level >= 3

    def border_shimmer(self) -> bool:
        """Border shimmer on active agent rows at level >= 3."""
        return self.level >= 3

    @property
    def level_name(self) -> str:
        return ("off", "minimal", "standard", "full")[self.level]