"""Money helpers and fee-adjusted pricing math.

All money is handled in INTEGER CENTS internally — never floats — so
fee and profit figures are exact. Dollar amounts only exist at the
edges (user input and display).

Fee rates live in :mod:`listing_publisher.channels` as the fee tables
the tool uses. They are the published rates at the time of writing;
marketplaces change them, so the README says so plainly and the
``channels`` command prints the rates in use.
"""

from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, InvalidOperation

from .channels import CHANNELS, get_channel


def parse_money(value: str) -> int:
    """Parse a dollar amount such as "24.99" into integer cents.

    Accepts an optional leading "$" and surrounding whitespace.
    Raises ValueError on anything that is not a non-negative amount
    with at most two decimal places.
    """
    if value is None:
        raise ValueError("missing amount")
    text = str(value).strip().lstrip("$").strip()
    if not text:
        raise ValueError("empty amount")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"not a valid amount: {value!r}") from None
    if amount < 0:
        raise ValueError(f"amount must not be negative: {value!r}")
    if -amount.as_tuple().exponent > 2:
        raise ValueError(f"amount has more than two decimal places: {value!r}")
    return int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))


def format_money(cents: int) -> str:
    """Format integer cents as a dollar string, e.g. 2499 -> "$24.99"."""
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    return f"{sign}${cents // 100}.{cents % 100:02d}"


def format_money_plain(cents: int) -> str:
    """Money without the $ sign, for CSV output."""
    return f"{Decimal(int(cents)) / 100:.2f}"


def channel_fee_cents(
    channel_slug: str, price_cents: int, shipped: bool = True
) -> int:
    """The marketplace fee charged on one sale at ``price_cents``.

    Fee rules per channel (see ``channels.py`` for the full tables):

    - eBay: 13.25% + $0.30.
    - Etsy: 6.5% transaction + 3% payment processing + $0.20 listing
      + $0.25 payment fixed = 9.5% + $0.45.
    - Facebook Marketplace: 10% on shipped sales (minimum $0.40),
      0% on local pickup.
    - Depop: 10% + 3.3% payment processing + $0.45 = 13.3% + $0.45.
    - Mercari: no seller fee (buyer pays the service fee), $0.
    - Poshmark: 20% on sales of $15+, flat $2.95 on sales under $15.
    - Vinted: no seller fee (buyer pays the buyer-protection fee), $0.
    """
    profile = get_channel(channel_slug)
    percent = Decimal(str(profile["fee_percent"]))
    fixed = int(profile["fee_fixed_cents"])
    if profile["slug"] == "facebook" and not shipped:
        return 0
    if profile["slug"] == "facebook":
        # 10% of the price, with a $0.40 minimum fee.
        percent_part = (
            Decimal(price_cents) * percent / Decimal(100)
        ).to_integral_value(rounding=ROUND_HALF_UP)
        return max(int(percent_part) + fixed, 40)
    if profile["slug"] == "poshmark" and price_cents < 1500:
        # Sales under $15 carry a flat $2.95 fee instead of 20%.
        return 295
    percent_part = (
        Decimal(price_cents) * percent / Decimal(100)
    ).to_integral_value(rounding=ROUND_HALF_UP)
    return int(percent_part) + fixed


def net_profit_cents(
    channel_slug: str, price_cents: int, cost_cents: int, shipped: bool = True
) -> int:
    """Net profit on one sale: price minus channel fee minus cost."""
    fee = channel_fee_cents(channel_slug, price_cents, shipped=shipped)
    return price_cents - fee - cost_cents


def net_profit_all_channels(
    price_cents: int, cost_cents: int, shipped: bool = True
) -> dict[str, int]:
    """Net profit per channel at the master price, keyed by slug."""
    return {
        slug: net_profit_cents(slug, price_cents, cost_cents, shipped=shipped)
        for slug in CHANNELS
    }


def _net_at(channel_slug: str, price: int, cost: int, shipped: bool) -> int:
    return net_profit_cents(channel_slug, price, cost, shipped)


def price_for_target_profit_cents(
    channel_slug: str,
    cost_cents: int,
    target_profit_cents: int,
    shipped: bool = True,
    max_price_cents: int = 100_000_00,  # $100,000 sanity ceiling
) -> int | None:
    """The smallest list price (integer cents) whose net profit on
    ``channel_slug`` is at least ``target_profit_cents``.

    Solved by binary search over integer cents, so the answer is
    exact — no float drift, no rounding shortfall. Returns None when
    no price up to the sanity ceiling can reach the target (for
    example a channel whose fee percent is 100% or more, or a target
    so large the fee alone eats it).
    """
    profile = get_channel(channel_slug)
    if Decimal(str(profile["fee_percent"])) >= 100:
        return None
    if target_profit_cents < 0:
        raise ValueError("target profit must not be negative")
    low, high = 0, max_price_cents
    if _net_at(channel_slug, high, cost_cents, shipped) < target_profit_cents:
        return None
    # Binary search for the smallest price with net >= target.
    while low < high:
        mid = (low + high) // 2
        if _net_at(channel_slug, mid, cost_cents, shipped) >= target_profit_cents:
            high = mid
        else:
            low = mid + 1
    return low


def price_for_target_margin_cents(
    channel_slug: str,
    cost_cents: int,
    target_margin_percent: float,
    shipped: bool = True,
    max_price_cents: int = 100_000_00,
) -> int | None:
    """The smallest list price whose net margin (profit / price) is at
    least ``target_margin_percent`` on ``channel_slug``.

    Returns None when the fee percent alone already meets or exceeds
    100% minus the target margin, or no price under the ceiling works.
    """
    if not 0 <= target_margin_percent < 100:
        raise ValueError("target margin % must be between 0 and 100")
    profile = get_channel(channel_slug)
    if Decimal(str(profile["fee_percent"])) + Decimal(str(target_margin_percent)) >= 100:
        return None
    low, high = 1, max_price_cents
    if _margin_at(channel_slug, high, cost_cents, shipped) < target_margin_percent:
        return None
    while low < high:
        mid = (low + high) // 2
        if _margin_at(channel_slug, mid, cost_cents, shipped) >= target_margin_percent:
            high = mid
        else:
            low = mid + 1
    return low


def _margin_at(channel_slug: str, price: int, cost: int, shipped: bool) -> float:
    if price <= 0:
        return 0.0
    return _net_at(channel_slug, price, cost, shipped) / price * 100.0


def margin_percent(
    channel_slug: str, price_cents: int, cost_cents: int, shipped: bool = True
) -> float:
    """Net margin as a percentage of the list price on one channel."""
    return _margin_at(channel_slug, price_cents, cost_cents, shipped)


def is_target_unreachable(
    channel_slug: str, target_price_cents: int | None, master_price_cents: int
) -> bool:
    """True when the fee-adjusted price is impossible, or more than
    three times the master price (a price no buyer would pay)."""
    if target_price_cents is None:
        return True
    if master_price_cents <= 0:
        return True
    return target_price_cents > 3 * master_price_cents


def fee_breakdown(
    channel_slug: str, price_cents: int, shipped: bool = True
) -> dict:
    """The fee split for one sale, for display in reports."""
    profile = get_channel(channel_slug)
    fee = channel_fee_cents(channel_slug, price_cents, shipped=shipped)
    return {
        "channel": profile["slug"],
        "channel_name": profile["name"],
        "price_cents": price_cents,
        "fee_cents": fee,
        "fee_percent": profile["fee_percent"],
        "fee_fixed_cents": profile["fee_fixed_cents"],
        "fee_note": profile["fee_note"],
    }
