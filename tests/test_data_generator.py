"""Навчальні дані: зустрічі без прогалин, а мітка — чим зустріч закінчилася в польоті."""

import numpy as np
import pytest

from core import config, data_generator
from core.data_generator import DATASETS, ends_in_danger, generate, load, random_encounter, save
from core.features import FEATURES
from tests.world import World, plane, uav


@pytest.fixture(scope="module")
def rows():
    return generate(4000, seed=5)


def column(rows, name):
    return rows[:, FEATURES.index(name)]


def test_two_runs_give_the_same_file(tmp_path):
    files = []
    for name in ("first.csv", "second.csv"):
        save(generate(300, seed=7), tmp_path / name)
        files.append((tmp_path / name).read_bytes())
    assert files[0] == files[1]


def test_saved_encounters_are_read_back(tmp_path, rows):
    save(rows, tmp_path / "rows.csv")
    features, labels = load(tmp_path / "rows.csv")
    assert features == pytest.approx(rows[:, :-1], abs=0.0051)
    assert (labels == rows[:, -1]).all()


def test_file_with_other_columns_is_refused(tmp_path):
    (tmp_path / "old.csv").write_text("v1,v2,collision_risk\n1,2,0.3\n", encoding="utf-8")
    with pytest.raises(ValueError, match="інші ознаки"):
        load(tmp_path / "old.csv")


def test_network_is_checked_on_encounters_it_never_saw():
    (_, training_seed), (_, check_seed) = DATASETS.values()
    training, check = (generate(500, seed) for seed in (training_seed, check_seed))
    assert not set(map(tuple, training.tolist())) & set(map(tuple, check.tolist()))


def test_distances_have_no_gaps(rows):
    furthest = config.NETWORK_RANGE["distance"][1]
    count, _ = np.histogram(column(rows, "distance"), bins=15, range=(0, furthest))
    assert count.min() > 100


@pytest.mark.parametrize("name", config.NETWORK_RANGE)
def test_encounters_fill_the_whole_range_of_the_network(rows, name):
    low, high = config.NETWORK_RANGE[name]
    values, slack = column(rows, name), (high - low) * 0.02
    assert low - slack <= values.min() <= low + slack
    assert high - slack <= values.max() <= high + slack


def test_there_are_enough_dangerous_encounters(rows):
    assert set(rows[:, -1]) == {0, 1}
    assert rows[:, -1].mean() > 0.05


def test_label_is_the_result_of_the_flight():
    """Ті самі зустрічі, але пролітає їх справжній політ, крок за кроком."""
    rng = np.random.default_rng(11)
    dangerous = 0
    for _ in range(60):
        one, other = random_encounter(rng)
        label = ends_in_danger(one, other, rng)
        x, y, z = other.position
        world = World(
            [
                uav(y=one.altitude, course=one.rotation[1], speed=one.speed),
                plane(x=x, y=y, z=z, course=other.rotation[1], speed=other.speed),
            ]
        )
        world.flight.apply_altitudes()
        flown = world.others[0]
        flown.turn, flown.target_altitude = other.turn, other.target_altitude
        closest = world.distance()
        for _ in range(round(config.FORECAST_S / config.STEP_S)):
            world.flight.step(lambda *_: None)
            closest = min(closest, world.distance())
        assert (closest <= config.ZONE_RADIUS["red"]) == label
        dangerous += label
    assert 0 < dangerous < 60


def test_command_creates_both_files(tmp_path, monkeypatch):
    files = {tmp_path / "new" / name: (20, seed) for seed, name in enumerate(("training.csv", "check.csv"))}
    monkeypatch.setattr(data_generator, "DATASETS", files)
    data_generator.main()
    assert all(len(load(path)[0]) == 20 for path in files)


def test_interrupted_writing_does_not_leave_half_of_the_data(tmp_path, monkeypatch):
    def interrupted(path, *args, **kwargs):
        path.write_text("половина", encoding="utf-8")
        raise KeyboardInterrupt

    monkeypatch.setattr(data_generator.np, "savetxt", interrupted)
    with pytest.raises(KeyboardInterrupt):
        data_generator.save(np.zeros((1, 1)), tmp_path / "training.csv")
    assert not (tmp_path / "training.csv").exists()  # наступна команда створить дані заново
