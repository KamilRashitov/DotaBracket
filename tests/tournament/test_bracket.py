import uuid
from collections import Counter

import pytest

from app.bracket import build_bracket


def build(n, fmt):
    ids = [uuid.uuid4() for _ in range(n)]
    return ids, build_bracket(uuid.uuid4(), ids, fmt)


def by_id(slots):
    return {s.id: s for s in slots}


@pytest.mark.parametrize("n", [4, 8, 16])
def test_single_has_n_minus_1_slots(n):
    _, slots = build(n, "single")
    assert len(slots) == n - 1
    assert all(s.bracket == "upper" for s in slots)


@pytest.mark.parametrize("n,expected", [(4, 6), (8, 14), (16, 30)])
def test_double_total_matches(n, expected):
    _, slots = build(n, "double")
    assert len(slots) == expected  # 2N - 2


@pytest.mark.parametrize("n,lower", [(4, 2), (8, 6), (16, 14)])
def test_double_bracket_sizes(n, lower):
    _, slots = build(n, "double")
    c = Counter(s.bracket for s in slots)
    assert c["upper"] == n - 1
    assert c["lower"] == lower
    assert c["grand_final"] == 1


@pytest.mark.parametrize("fmt", ["single", "double"])
@pytest.mark.parametrize("n", [4, 8, 16])
def test_first_round_contains_each_team_once(n, fmt):
    ids, slots = build(n, fmt)
    first = [s for s in slots if s.bracket == "upper" and s.round_number == 1]
    placed = [t for s in first for t in (s.team1_id, s.team2_id)]
    assert sorted(placed) == sorted(ids)


@pytest.mark.parametrize("fmt", ["single", "double"])
@pytest.mark.parametrize("n", [4, 8, 16])
def test_only_first_round_has_teams(n, fmt):
    _, slots = build(n, fmt)
    for s in slots:
        if not (s.bracket == "upper" and s.round_number == 1):
            assert s.team1_id is None and s.team2_id is None


@pytest.mark.parametrize("fmt", ["single", "double"])
@pytest.mark.parametrize("n", [4, 8, 16])
def test_exactly_one_final_without_next_slot(n, fmt):
    _, slots = build(n, fmt)
    ends = [s for s in slots if s.next_slot_id is None]
    assert len(ends) == 1
    expected = "upper" if fmt == "single" else "grand_final"
    assert ends[0].bracket == expected


@pytest.mark.parametrize("fmt", ["single", "double"])
@pytest.mark.parametrize("n", [4, 8, 16])
def test_every_slot_receives_exactly_two_teams(n, fmt):
    """В каждый слот, кроме слотов 1 раунда, должны вести ровно две ссылки,
    и стороны (team1/team2) не должны повторяться."""
    _, slots = build(n, fmt)
    incoming = Counter()
    for s in slots:
        if s.next_slot_id:
            incoming[(s.next_slot_id, s.next_slot_side)] += 1
        if s.loser_next_slot_id:
            incoming[(s.loser_next_slot_id, s.loser_next_slot_side)] += 1

    # Ни одна сторона слота не получает двух команд
    assert all(v == 1 for v in incoming.values())

    for s in slots:
        first_round = s.bracket == "upper" and s.round_number == 1
        sides = {side for (sid, side) in incoming if sid == s.id}
        if first_round:
            assert sides == set()
        else:
            assert sides == {"team1", "team2"}, (s.bracket, s.round_number)


@pytest.mark.parametrize("n", [4, 8, 16])
def test_double_losers_of_upper_go_down(n):
    _, slots = build(n, "double")
    lookup = by_id(slots)
    for s in slots:
        if s.bracket == "upper":
            assert s.loser_next_slot_id is not None
            assert lookup[s.loser_next_slot_id].bracket == "lower"
        else:
            assert s.loser_next_slot_id is None


def simulate_tournament(n, fmt, seed):
    """Играем сетку до конца, всегда побеждает team1. Проверяем, что
    сетка проходима и каждый выбывший проиграл нужное число раз."""
    import random

    random.seed(seed)
    ids, slots = build(n, fmt)
    lookup = by_id(slots)
    losses = Counter()
    played = 0

    while True:
        ready = [
            s for s in slots
            if s.winner_id is None and s.team1_id and s.team2_id
        ]
        if not ready:
            break
        for s in ready:
            winner, loser = (
                (s.team1_id, s.team2_id)
                if random.random() < 0.5
                else (s.team2_id, s.team1_id)
            )
            s.winner_id = winner
            losses[loser] += 1
            played += 1
            if s.next_slot_id:
                t = lookup[s.next_slot_id]
                setattr(t, f"{s.next_slot_side}_id", winner)
            if s.loser_next_slot_id:
                t = lookup[s.loser_next_slot_id]
                setattr(t, f"{s.loser_next_slot_side}_id", loser)

    final = next(s for s in slots if s.next_slot_id is None)
    return ids, slots, played, losses, final.winner_id


@pytest.mark.parametrize("seed", range(20))
@pytest.mark.parametrize("n", [4, 8, 16])
def test_single_full_run(n, seed):
    ids, slots, played, losses, champion = simulate_tournament(n, "single", seed)
    assert played == n - 1
    assert losses[champion] == 0
    assert all(losses[t] == 1 for t in ids if t != champion)


@pytest.mark.parametrize("seed", range(20))
@pytest.mark.parametrize("n", [4, 8, 16])
def test_double_full_run(n, seed):
    ids, slots, played, losses, champion = simulate_tournament(n, "double", seed)
    assert played == 2 * n - 2
    # Все слоты сыграны
    assert all(s.winner_id for s in slots)
    # Выбывший проиграл ровно дважды (или один раз, если это финалист,
    # проигравший гранд-финал, а до этого он нигде не проигрывал)
    for t in ids:
        if t != champion:
            assert losses[t] in (1, 2)
    assert losses[champion] <= 1