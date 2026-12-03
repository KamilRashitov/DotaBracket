import random
import uuid


def simulate(
    team1_id: uuid.UUID,
    team2_id: uuid.UUID,
    team1_power: float,
    team2_power: float,
    best_of: int,
) -> dict:
    """Играем карты, пока одна из команд не наберёт нужное число побед.

    BO1: нужна 1 победа, BO3: нужно 2.
    На каждой карте побеждает тот, у кого power * uniform(0.85, 1.15) больше.
    """
    wins_needed = best_of // 2 + 1
    score1 = score2 = 0
    games = []

    while score1 < wins_needed and score2 < wins_needed:
        roll1 = team1_power * random.uniform(0.85, 1.15)
        roll2 = team2_power * random.uniform(0.85, 1.15)
        if roll1 >= roll2:
            score1 += 1
            game_winner = team1_id
        else:
            score2 += 1
            game_winner = team2_id
        games.append(
            {
                "game_number": len(games) + 1,
                "team1_roll": round(roll1, 2),
                "team2_roll": round(roll2, 2),
                "winner_id": game_winner,
            }
        )

    return {
        "team1_score": score1,
        "team2_score": score2,
        "winner_id": team1_id if score1 > score2 else team2_id,
        "games": games,
    }