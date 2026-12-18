from dataclasses import replace

import numpy as np
import pytest

from app.core.exceptions import InvalidInputError
from app.repositories.datasets import DatasetRepository
from app.well_tie import quality
from app.well_tie.config import QualityConfig, TieInputs

CONFIG = QualityConfig()
SIGNATURE = ("WELL-02", "field", "ricker25_rot30", "synthetic")


def inputs_with(repository: DatasetRepository, dt: str = "DT", rhob: str = "RHOB") -> TieInputs:
    well, checkshot, wavelet, seismic = SIGNATURE
    return repository.tie_inputs(well, dt, rhob, checkshot, wavelet, seismic)


def test_a_clean_well_has_a_long_range_away_from_the_ends(inputs: TieInputs) -> None:
    found = quality.candidate_ranges(inputs, CONFIG)

    best = found[0]
    edge = CONFIG.edge_wavelets * quality.wavelet_ms(inputs)
    assert best.length_ms >= quality.min_length_ms(inputs, CONFIG)
    assert best.top_ms >= inputs.initial_twt_ms[0] + edge - 1e-6
    assert best.bottom_ms <= inputs.initial_twt_ms[-1] - edge + 1e-6
    assert best.bad_fraction <= CONFIG.max_bad_fraction


def test_spikes_leave_no_trustworthy_stretch(repository: DatasetRepository) -> None:
    noisy = inputs_with(repository, dt="DT_NOISY")

    assert quality.bad_log_mask(noisy, CONFIG).mean() > 0.04
    assert quality.candidate_ranges(noisy, CONFIG) == []


def test_washouts_are_excluded(repository: DatasetRepository, inputs: TieInputs) -> None:
    washed = inputs_with(repository, rhob="RHOB_WASHOUT")

    clean_mask = quality.bad_log_mask(inputs, CONFIG)
    washed_mask = quality.bad_log_mask(washed, CONFIG)
    assert washed_mask.sum() > clean_mask.sum() + 100
    longest_clean = quality.candidate_ranges(inputs, CONFIG)[0].length_ms
    assert all(c.length_ms < longest_clean for c in quality.candidate_ranges(washed, CONFIG))


def test_a_flat_stretch_is_filled_data(inputs: TieInputs) -> None:
    filled = inputs.rhob.copy()
    filled[1000:1100] = filled[1000]

    flagged = quality.bad_log_mask(replace(inputs, rhob=filled), CONFIG)

    assert flagged[1000:1100].all()
    assert not quality.bad_log_mask(inputs, CONFIG)[1000:1100].all()


def test_weak_seismic_is_left_out(inputs: TieInputs) -> None:
    cutoff = 1000.0
    faded = np.where(inputs.time_ms > cutoff, inputs.seismic * 0.05, inputs.seismic)

    found = quality.candidate_ranges(replace(inputs, seismic=faded), CONFIG)

    assert found
    assert all(c.bottom_ms <= cutoff + quality.wavelet_ms(inputs) for c in found)


def test_validation_cuts_to_the_usable_interval(inputs: TieInputs) -> None:
    top, bottom = quality.validate_range(inputs, 0.0, 1e5, CONFIG)

    edge = CONFIG.edge_wavelets * quality.wavelet_ms(inputs)
    assert top >= inputs.initial_twt_ms[0] + edge - 4
    assert bottom <= inputs.initial_twt_ms[-1] - edge + 4


@pytest.mark.parametrize(("top", "bottom"), [(900.0, 600.0), (700.0, 800.0), (0.0, 100.0)])
def test_validation_refuses_a_short_or_inverted_range(
    inputs: TieInputs, top: float, bottom: float
) -> None:
    with pytest.raises(InvalidInputError):
        quality.validate_range(inputs, top, bottom, CONFIG)


def test_validation_refuses_a_range_full_of_bad_log(repository: DatasetRepository) -> None:
    noisy = inputs_with(repository, dt="DT_NOISY")

    with pytest.raises(InvalidInputError, match="bad log"):
        quality.validate_range(noisy, 400.0, 1500.0, CONFIG)
