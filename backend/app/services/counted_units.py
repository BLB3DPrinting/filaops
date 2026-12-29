"""Quantities of things that are counted, not measured."""
import math
from decimal import Decimal
from fractions import Fraction
from typing import Optional, Union

# A requirement in one of these is a whole number of pieces.
COUNTED_UNITS = ("EA", "EACH", "PCS", "UNIT", "BOX", "BOXES")

# How far a typed decimal may sit from 1/n and still mean 1/n.
_SHARE_TOLERANCE = Fraction(1, 400)
_ROUNDING_SLACK = Fraction(1, 10**9)


def is_counted(unit: Optional[str]) -> bool:
    return (unit or "").strip().upper() in COUNTED_UNITS


def whole_pieces(quantity: Union[Decimal, Fraction], unit: Optional[str]) -> Union[Decimal, Fraction]:
    """A counted quantity rounded up to whole pieces; a measured one as it is.

    The slack is far below the six places a quantity is stored with. It keeps
    3.0000000001, left over from a unit conversion, from becoming 4.
    """
    if not is_counted(unit):
        return quantity
    return Decimal(math.ceil(Fraction(quantity) - _ROUNDING_SLACK))


def exact_share(quantity: Union[Decimal, int, str], unit: Optional[str]) -> Fraction:
    """What one unit uses, as the person meant it.

    Six to a box is typed 0.1667 or 0.167, because 1/6 has no exact decimal.
    Taken literally, 6 x 0.1667 = 1.0002 rounds up to two boxes. A share within
    0.25% of 1/n is read as 1/n; anything else, and any measured quantity, is
    exactly what was typed.
    """
    share = Fraction(Decimal(str(quantity)))
    if is_counted(unit) and 0 < share < 1:
        n = round(1 / share)
        if abs(share * n - 1) <= _SHARE_TOLERANCE:
            return Fraction(1, n)
    return share
