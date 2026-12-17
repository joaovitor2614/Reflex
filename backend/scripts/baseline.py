"""Runs the no-LLM tie on every synthetic well and compares it with the truth."""

import numpy as np

from app.repositories.datasets import DatasetRepository
from app.settings.loader import get_settings
from app.well_tie import io, model
from app.well_tie.baseline import run_baseline
from app.well_tie.config import Array, TieInputs, TieState


def tdr_error_ms(repository: DatasetRepository, well: str, inputs: TieInputs, twt: Array) -> float:
    """RMS difference to the true TDR inside the analysis window."""
    text = (repository.root / "truth" / f"{well}.txt").read_text("utf-8")
    truth = io.parse_checkshot(text, (0, 1e5))
    start, end = model.window_limits(inputs)
    inside = (twt >= start) & (twt <= end)
    expected = np.interp(inputs.md_m[inside], truth.md_m, truth.twt_ms)
    return float(np.sqrt(np.mean((twt[inside] - expected) ** 2)))


def main() -> None:
    repository = DatasetRepository(get_settings().data_dir)
    for well in repository.well_ids():
        for wavelet in ("ricker25", "ricker25_rot30"):
            inputs = repository.tie_inputs(well, "DT", "RHOB", "field", wavelet, "synthetic")
            before = model.evaluate(inputs, TieState())
            state, after = run_baseline(inputs)
            print(
                f"{well} {wavelet:15s} corr {before.metrics.correlation:.3f} -> "
                f"{after.metrics.correlation:.3f} | TDR RMS "
                f"{tdr_error_ms(repository, well, inputs, before.twt_ms):5.1f} -> "
                f"{tdr_error_ms(repository, well, inputs, after.twt_ms):5.1f} ms | "
                f"lag {after.metrics.lag_ms:+.0f} | vel {after.metrics.velocity_change_pct:.1f}% "
                f"| shift {state.shift_ms:+.0f} | phase left {after.metrics.phase_deg:+.0f}"
            )


if __name__ == "__main__":
    main()
