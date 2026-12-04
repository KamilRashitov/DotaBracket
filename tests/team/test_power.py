from types import SimpleNamespace

import pytest

from app.power import coach_multiplier, player_power, team_power


def member(m=50, l=50, t=50, g=50, w=50):
    return SimpleNamespace(
        mechanics=m, laning=l, teamfight=t, game_sense=g, teamwork=w
    )


def test_player_power_all_fifty():
    # Веса в сумме дают 1, поэтому при всех 50 сила равна 50
    assert player_power(member()) == pytest.approx(50)


def test_player_power_uses_weights():
    # 0.25*100 + 0.15*0 + 0.25*0 + 0.20*0 + 0.15*0
    assert player_power(member(m=100, l=0, t=0, g=0, w=0)) == pytest.approx(25)
    # teamfight весит столько же, сколько mechanics
    assert player_power(member(m=0, l=0, t=100, g=0, w=0)) == pytest.approx(25)
    # laning и teamwork весят по 0.15
    assert player_power(member(m=0, l=100, t=0, g=0, w=0)) == pytest.approx(15)


def test_coach_multiplier():
    assert coach_multiplier(member(g=50, w=50)) == pytest.approx(1.05)
    assert coach_multiplier(member(g=100, w=100)) == pytest.approx(1.10)


def test_team_power_matches_spec_example():
    players = [member() for _ in range(5)]
    avg, mult, power = team_power(players, member())
    assert avg == pytest.approx(50)
    assert mult == pytest.approx(1.05)
    assert power == pytest.approx(52.5)


def test_team_power_is_average_of_players():
    players = [member(m=100, l=100, t=100, g=100, w=100)] + [
        member(m=50, l=50, t=50, g=50, w=50) for _ in range(4)
    ]
    avg, _, _ = team_power(players, member())
    assert avg == pytest.approx((100 + 4 * 50) / 5)