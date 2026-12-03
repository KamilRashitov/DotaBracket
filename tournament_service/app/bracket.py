import math
import random
import uuid

from app.models import BracketSlot

UPPER = "upper"
LOWER = "lower"
GRAND_FINAL = "grand_final"


def _side(p: int) -> str:
    """Нечётный слот попадает на сторону team1, чётный на team2."""
    return "team1" if p % 2 == 1 else "team2"


def build_bracket(
    tournament_id: uuid.UUID, team_ids: list[uuid.UUID], fmt: str = "single"
) -> list[BracketSlot]:
    """Строит сетку для 4, 8 или 16 команд: single или double elimination."""
    ids = list(team_ids)
    random.shuffle(ids)  # случайная жеребьёвка
    n = len(ids)
    k = int(math.log2(n))  # число раундов верхней сетки

    slots: dict[tuple[str, int, int], BracketSlot] = {}

    def make(bracket: str, rnd: int, count: int) -> None:
        for p in range(1, count + 1):
            slots[(bracket, rnd, p)] = BracketSlot(
                id=uuid.uuid4(),
                tournament_id=tournament_id,
                bracket=bracket,
                round_number=rnd,
                slot_number=p,
            )

    def winner_to(src: BracketSlot, dst: BracketSlot, side: str) -> None:
        src.next_slot_id = dst.id
        src.next_slot_side = side

    def loser_to(src: BracketSlot, dst: BracketSlot, side: str) -> None:
        src.loser_next_slot_id = dst.id
        src.loser_next_slot_side = side

    # ---------- верхняя сетка: раунд r содержит n / 2^r слотов ----------
    for r in range(1, k + 1):
        make(UPPER, r, n // 2**r)

    for p in range(1, n // 2 + 1):
        slot = slots[(UPPER, 1, p)]
        slot.team1_id = ids[2 * (p - 1)]
        slot.team2_id = ids[2 * (p - 1) + 1]

    for r in range(1, k):
        for p in range(1, n // 2**r + 1):
            winner_to(slots[(UPPER, r, p)], slots[(UPPER, r + 1, (p + 1) // 2)], _side(p))

    if fmt == "single":
        return list(slots.values())

    # ---------- нижняя сетка: 2k - 2 раундов ----------
    lower_rounds = 2 * k - 2

    def lower_count(r: int) -> int:
        if r % 2 == 1:  # внутренний раунд (L1 тоже): n / 2^(j+1), j = (r+1)/2
            return n // 2 ** ((r + 1) // 2 + 1)
        return n // 2 ** ((r + 2) // 2)  # раунд добивания: n / 2^j, j = (r+2)/2

    for r in range(1, lower_rounds + 1):
        make(LOWER, r, lower_count(r))

    # Проигравшие первого раунда верхней сетки попадают в L1 парами
    for p in range(1, n // 2 + 1):
        loser_to(slots[(UPPER, 1, p)], slots[(LOWER, 1, (p + 1) // 2)], _side(p))

    # Победители нижнего раунда r идут в раунд r + 1
    for r in range(1, lower_rounds):
        for p in range(1, lower_count(r) + 1):
            if (r + 1) % 2 == 0:
                # Следующий раунд принимает проигравших сверху: победитель на team1
                winner_to(slots[(LOWER, r, p)], slots[(LOWER, r + 1, p)], "team1")
            else:
                winner_to(
                    slots[(LOWER, r, p)], slots[(LOWER, r + 1, (p + 1) // 2)], _side(p)
                )

    # Проигравшие верхних раундов 2..k падают в раунды добивания (team2)
    for j in range(2, k + 1):
        for p in range(1, n // 2**j + 1):
            loser_to(slots[(UPPER, j, p)], slots[(LOWER, 2 * j - 2, p)], "team2")

    # ---------- гранд-финал ----------
    make(GRAND_FINAL, 1, 1)
    grand = slots[(GRAND_FINAL, 1, 1)]
    winner_to(slots[(UPPER, k, 1)], grand, "team1")
    winner_to(slots[(LOWER, lower_rounds, 1)], grand, "team2")

    return list(slots.values())