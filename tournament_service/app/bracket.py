import math
import random
import uuid

from app.models import BracketSlot


def build_bracket(tournament_id: uuid.UUID, team_ids: list[uuid.UUID]) -> list[BracketSlot]:
    """Строит сетку single elimination для 4, 8 или 16 команд.

    Для N команд раундов log2(N). В раунде r слотов N / 2^r.
    Слот p раунда r ведёт в слот (p + 1) // 2 раунда r + 1:
    нечётные слоты попадают на сторону team1, чётные на team2.
    """
    ids = list(team_ids)
    random.shuffle(ids)  # случайная жеребьёвка
    rounds = int(math.log2(len(ids)))

    # 1. Создаём пустые слоты всех раундов
    slots: dict[tuple[int, int], BracketSlot] = {}
    for r in range(1, rounds + 1):
        for p in range(1, len(ids) // (2**r) + 1):
            slots[(r, p)] = BracketSlot(
                id=uuid.uuid4(),
                tournament_id=tournament_id,
                round_number=r,
                slot_number=p,
            )

    # 2. Первый раунд: по две команды в слот
    for p in range(1, len(ids) // 2 + 1):
        slot = slots[(1, p)]
        slot.team1_id = ids[2 * (p - 1)]
        slot.team2_id = ids[2 * (p - 1) + 1]

    # 3. Связываем слоты: куда идёт победитель
    for (r, p), slot in slots.items():
        if r < rounds:
            nxt = slots[(r + 1, (p + 1) // 2)]
            slot.next_slot_id = nxt.id
            slot.next_slot_side = "team1" if p % 2 == 1 else "team2"

    return list(slots.values())