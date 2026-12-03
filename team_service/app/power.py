from app.models import Member

# Веса характеристик игрока (сумма = 1.0)
WEIGHTS = {
    "mechanics": 0.25,
    "laning": 0.15,
    "teamfight": 0.25,
    "game_sense": 0.20,
    "teamwork": 0.15,
}


def player_power(m: Member) -> float:
    return sum(getattr(m, stat) * w for stat, w in WEIGHTS.items())


def coach_multiplier(coach: Member) -> float:
    return 1 + (coach.game_sense + coach.teamwork) / 2000


def team_power(players: list[Member], coach: Member) -> tuple[float, float, float]:
    """Возвращает (среднее игроков, множитель тренера, итоговая сила)."""
    avg = sum(player_power(p) for p in players) / len(players)
    mult = coach_multiplier(coach)
    return avg, mult, avg * mult