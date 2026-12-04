import random
import uuid

from app.simulation import simulate

A, B = uuid.uuid4(), uuid.uuid4()


def test_bo1_has_one_game_and_score_1_0():
    for seed in range(50):
        random.seed(seed)
        r = simulate(A, B, 50, 50, best_of=1)
        assert len(r["games"]) == 1
        assert sorted([r["team1_score"], r["team2_score"]]) == [0, 1]


def test_bo3_winner_has_exactly_two_wins():
    for seed in range(200):
        random.seed(seed)
        r = simulate(A, B, 50, 50, best_of=3)
        assert max(r["team1_score"], r["team2_score"]) == 2
        assert min(r["team1_score"], r["team2_score"]) in (0, 1)
        assert 2 <= len(r["games"]) <= 3


def test_winner_matches_score():
    for seed in range(100):
        random.seed(seed)
        r = simulate(A, B, 60, 40, best_of=3)
        expected = A if r["team1_score"] > r["team2_score"] else B
        assert r["winner_id"] == expected


def test_roll_stays_within_15_percent():
    random.seed(1)
    r = simulate(A, B, 100, 100, best_of=3)
    for g in r["games"]:
        assert 85 <= g["team1_roll"] <= 115
        assert 85 <= g["team2_roll"] <= 115


def test_much_stronger_team_wins_almost_always():
    # 100 против 50: даже при разбросе ±15% слабый не может выиграть карту
    # (минимум сильного 85 больше максимума слабого 57.5)
    random.seed(7)
    for _ in range(100):
        r = simulate(A, B, 100, 50, best_of=3)
        assert r["winner_id"] == A
        assert (r["team1_score"], r["team2_score"]) == (2, 0)