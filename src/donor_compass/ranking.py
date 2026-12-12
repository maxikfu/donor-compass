from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum

from donor_compass.model import Channel, Model
from donor_compass.store import Row

THANK_ORDER = {Channel.CALL: 0, Channel.NOTE: 1, Channel.EMAIL: 2}


class ListName(StrEnum):
    ASK = "ASK"
    THANK = "THANK"


@dataclass(frozen=True)
class Donor:
    constituent_id: str
    lifetime: float
    largest: float
    last_gift_date: date | None
    last_gift_amount: float
    gave_fy25: bool | None
    gave_fy26: bool | None
    gave_fy27: bool | None
    has_phone: bool | None
    has_email: bool | None
    do_not_solicit: bool | None


@dataclass(frozen=True)
class Action:
    list: ListName
    rank: int
    donor: Donor
    channel: Channel
    who: str
    message_type: str
    group: str
    reason: str
    channel_note: str
    chance: float | None = None
    priority: float | None = None


def amount(value: object) -> float:
    return float(value) if isinstance(value, (int, float)) else 0.0


def yes(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def donor_from(row: Row) -> Donor:
    last_date = row.get("last_gift_date")
    return Donor(
        constituent_id=str(row["constituent_id"]),
        lifetime=amount(row.get("lifetime_giving_since_2024")),
        largest=amount(row.get("largest_gift")),
        last_gift_date=last_date if isinstance(last_date, date) else None,
        last_gift_amount=amount(row.get("last_gift_amount")),
        gave_fy25=yes(row.get("gave_fy25")),
        gave_fy26=yes(row.get("gave_fy26")),
        gave_fy27=yes(row.get("gave_fy27_so_far")),
        has_phone=yes(row.get("has_phone")),
        has_email=yes(row.get("has_email")),
        do_not_solicit=yes(row.get("do_not_solicit")),
    )


def money(value: float) -> str:
    return f"${value:,.0f}"


def last_gave(donor: Donor) -> str:
    return f"last gave {money(donor.last_gift_amount)} on {donor.last_gift_date}"


def in_pool(donor: Donor, model: Model) -> bool:
    return donor.lifetime >= model.min_lifetime or donor.largest >= model.min_largest


def ask_channel(rank: int, model: Model) -> tuple[Channel, str]:
    if rank <= model.call_up_to_rank:
        return Channel.CALL, f"rank {rank} (top {model.call_up_to_rank})"
    if rank <= model.note_up_to_rank:
        return Channel.NOTE, f"rank {rank} (top {model.note_up_to_rank})"
    return Channel.EMAIL, f"rank {rank}"


def thank_channel(donor: Donor, model: Model) -> tuple[Channel, str]:
    gift = round(donor.last_gift_amount)
    lifetime = round(donor.lifetime)
    if gift >= model.thank_call_gift:
        return Channel.CALL, f"gift of {money(gift)} this year"
    if lifetime >= model.thank_call_lifetime:
        return Channel.CALL, f"{money(lifetime)} given since 2024"
    if gift >= model.thank_note_gift:
        return Channel.NOTE, f"gift of {money(gift)} this year"
    return Channel.EMAIL, f"gift of {money(gift)} this year"


def reachable(donor: Donor, chosen: tuple[Channel, str]) -> tuple[Channel, str]:
    channel, why = chosen
    if channel is Channel.CALL and donor.has_phone is not True:
        return Channel.NOTE, f"{why}; no phone on file, so a note instead of a call"
    if channel is Channel.EMAIL and donor.has_email is not True:
        return Channel.NOTE, f"{why}; no email on file, so a note instead of an email"
    return channel, why


def asked(donor: Donor, model: Model) -> Action | None:
    if donor.do_not_solicit is True:
        return None
    if donor.gave_fy25 is None or donor.gave_fy26 is None:
        return None
    pattern = model.patterns.get((donor.gave_fy25, donor.gave_fy26))
    if pattern is None:
        return None
    return Action(
        list=ListName.ASK,
        rank=0,
        donor=donor,
        channel=Channel.EMAIL,
        who="",
        message_type=pattern.message_type,
        group=pattern.group,
        reason=(
            f"{pattern.group}; {money(donor.lifetime)} since 2024; "
            f"largest gift {money(donor.largest)}; {last_gave(donor)}"
        ),
        channel_note="",
        chance=pattern.chance,
        priority=pattern.chance * donor.lifetime,
    )


def thanked(donor: Donor) -> Action:
    return Action(
        list=ListName.THANK,
        rank=0,
        donor=donor,
        channel=Channel.EMAIL,
        who="",
        message_type="THANK_YOU",
        group="Already gave this year",
        reason=(
            f"Gave this year; {money(donor.lifetime)} since 2024; {last_gave(donor)}"
        ),
        channel_note="",
    )


def by_priority(action: Action) -> float:
    return -(action.priority or 0.0)


def by_thank_order(action: Action) -> tuple[int, int]:
    return THANK_ORDER[action.channel], -round(action.donor.last_gift_amount)


def placed(
    action: Action, rank: int, chosen: tuple[Channel, str], model: Model
) -> Action:
    channel, note = reachable(action.donor, chosen)
    return replace(
        action, rank=rank, channel=channel, channel_note=note, who=model.who[channel]
    )


def rank(rows: list[Row], model: Model) -> tuple[list[Action], list[Action]]:
    asks: list[Action] = []
    thanks: list[Action] = []
    for donor in (donor_from(row) for row in rows):
        if not in_pool(donor, model):
            continue
        if donor.gave_fy27 is True:
            thanks.append(thanked(donor))
            continue
        ask = asked(donor, model)
        if ask is not None:
            asks.append(ask)
    asks.sort(key=by_priority)
    ranked_asks = [
        placed(action, number, ask_channel(number, model), model)
        for number, action in enumerate(asks, 1)
    ]
    channelled = [
        placed(action, 0, thank_channel(action.donor, model), model)
        for action in thanks
    ]
    channelled.sort(key=by_thank_order)
    ranked_thanks = [
        replace(action, rank=number) for number, action in enumerate(channelled, 1)
    ]
    return ranked_asks, ranked_thanks


def calculation(action: Action) -> str | None:
    if action.chance is None or action.priority is None:
        return None
    return (
        f"{action.chance} x {money(action.donor.lifetime)} = {money(action.priority)}"
    )
