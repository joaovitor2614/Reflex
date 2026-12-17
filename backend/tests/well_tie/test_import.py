from pathlib import Path

import numpy as np
import pytest
import segyio

from app.core.exceptions import InvalidInputError
from app.well_tie import io
from app.well_tie.config import TextFormat

TDR = """~Version Information Block
VERS .                 2.00:  CWLS LOG ASCII STANDARD - VERSION 2.00
WRAP .                   NO:  One line per depth step
~Well Information Block
STRT .METRES        0.0000 : Start
STOP .METRES       12.0000 : Stop
STEP .METRES             4 : Step
NULL .              -999.25 : Null
~Curve Information Block
TVDSS .METRES      : TVDSS Reference
ETIM  .MS          : Two Way Time
~A TVDSS ETIM
 0.0000 40.0
 4.0000 44.0
 8.0000 48.0
 12.0000 52.0
"""


def test_checkshot_is_read_from_a_las_tdr() -> None:
    shots = io.parse_checkshot(TDR, (0, 12))

    assert list(shots.md_m) == [0, 4, 8, 12]
    assert list(shots.twt_ms) == [40, 44, 48, 52]


def test_one_way_time_is_doubled() -> None:
    shots = io.parse_checkshot(TDR, (0, 12), owt=True)

    assert list(shots.twt_ms) == [80, 88, 96, 104]


def test_tvdss_becomes_md_with_the_kb_elevation() -> None:
    shots = io.parse_checkshot(TDR, (10, 22), kb_m=10.0)

    assert list(shots.md_m) == [10, 14, 18, 22]


def test_points_outside_the_logs_are_ignored() -> None:
    shots = io.parse_checkshot(TDR, (3, 9))

    assert list(shots.md_m) == [4, 8]
    with pytest.raises(InvalidInputError, match="at least 2 points inside"):
        io.parse_checkshot(TDR, (5, 10))


def test_a_las_without_time_is_explained() -> None:
    text = TDR.replace("ETIM ", "OTHER").replace("ETIM", "OTHER")

    with pytest.raises(InvalidInputError, match="depth and time curves"):
        io.parse_checkshot(text, (0, 12))


def test_wavelet_in_milliseconds_is_centred_and_resampled() -> None:
    time, amplitude = io.parse_wavelet("0, 0.1\n3, 0.5\n6, 1.0\n9, 0.5\n12, 0.1\n")

    assert list(time) == [0, 3, 6, 9, 12]
    wavelet = io.resample_wavelet(time, amplitude, 4.0)
    np.testing.assert_allclose(wavelet, [0.1 + 0.4 * 2 / 3, 1.0, 0.1 + 0.4 * 2 / 3])


def test_wavelet_in_seconds_with_a_header_keeps_its_time_zero() -> None:
    text = "time,amplitude\n-0.008,0\n-0.004,0.5\n0,1\n0.004,0.5\n0.008,0\n"

    time, amplitude = io.parse_wavelet(text)

    assert list(time) == [-8, -4, 0, 4, 8]
    assert list(io.resample_wavelet(time, amplitude, 4.0)) == [0, 0.5, 1, 0.5, 0]


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("1.0,X,-0.004\n0.5,Y,0.000\n0.25,Z,0.004\n", "Line 2: expected two numbers"),
        ("0,1\n3,1\n3,1\n6,1\n9,1\n", "Line 3: time must increase"),
        ("0,1\n3,1\n7,1\n9,1\n12,1\n", "evenly spaced"),
        ("0,1\n3,1\n", "at least 5"),
    ],
)
def test_invalid_wavelet_is_explained(text: str, problem: str) -> None:
    with pytest.raises(InvalidInputError, match=problem):
        io.parse_wavelet(text)


def write_volume(path: Path, scalar: int, x: list[float], y: list[float]) -> None:
    spec = segyio.spec()
    spec.format = 5
    spec.samples = [0.0, 4.0, 8.0]
    spec.tracecount = len(x)
    with segyio.create(str(path), spec) as segy:
        segy.bin[segyio.BinField.Interval] = 4000
        for i, (px, py) in enumerate(zip(x, y, strict=True)):
            factor = scalar if scalar > 0 else -1 / scalar
            segy.header[i] = {
                segyio.TraceField.SourceGroupScalar: scalar,
                segyio.TraceField.CDP_X: round(px / factor),
                segyio.TraceField.CDP_Y: round(py / factor),
            }
            segy.trace[i] = np.full(3, float(i), dtype=np.float32)


@pytest.mark.parametrize("scalar", [-100, 10])
def test_traces_are_found_by_coordinates(tmp_path: Path, scalar: int) -> None:
    path = tmp_path / "volume.segy"
    x, y = [1000.0, 1050.0, 1000.0, 1050.0], [2000.0, 2000.0, 2050.0, 2050.0]
    write_volume(path, scalar, x, y)

    index = io.index_segy(path)

    np.testing.assert_allclose(index.x, x)
    assert io.nearest_trace(index, 1048.0, 2049.0) == 3
    trace, time = io.read_trace(path, 3)
    assert list(trace) == [3, 3, 3]
    assert list(time) == [0, 4, 8]
    with pytest.raises(InvalidInputError, match="outside the seismic volume"):
        io.nearest_trace(index, 5000.0, 2000.0)


def test_a_volume_without_coordinates_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "volume.segy"
    write_volume(path, -100, [0.0, 0.0], [0.0, 0.0])

    with pytest.raises(InvalidInputError, match="no X/Y coordinates"):
        io.index_segy(path)


def test_wavelet_delimiter_and_skipped_lines_are_chosen_by_the_user() -> None:
    rows = ["-0.006;0", "-0.003;0.5", "0;1", "0.003;0.5", "0.006;0"]
    text = "\n".join(["Wavelet exported by a tool", "extracted at 2026", "time;amplitude", *rows])

    time, amplitude = io.parse_wavelet(text, TextFormat("semicolon", 2))

    assert list(time) == [-6, -3, 0, 3, 6]
    assert list(amplitude) == [0, 0.5, 1, 0.5, 0]
    with pytest.raises(InvalidInputError, match="Line 2: expected two numbers"):
        io.parse_wavelet(text, TextFormat("semicolon", 0))


def test_a_delimiter_that_does_not_match_is_explained() -> None:
    with pytest.raises(InvalidInputError, match="Line 2: expected two numbers"):
        io.parse_wavelet("t,a\n0,1\n3,1\n6,1\n9,1\n12,1\n", TextFormat("tab"))


def test_tab_separated_checkshot_without_header_after_skipped_lines() -> None:
    text = "Report\nMD\tTWT\n3\t10\n6\t20\n9\t30\n"

    shots = io.parse_checkshot(text, (0, 12), text_format=TextFormat("tab", 2))

    assert list(shots.md_m) == [3, 6, 9]
    with pytest.raises(InvalidInputError, match="expected the header"):
        io.parse_checkshot(text, (0, 12))


def test_a_stored_wavelet_reads_back_without_the_options() -> None:
    time, amplitude = io.parse_wavelet("0;1\n3;2\n6;3\n9;2\n12;1\n", TextFormat("semicolon"))

    again_time, again_amplitude = io.parse_wavelet(io.format_wavelet(time, amplitude))

    assert list(again_time) == list(time)
    assert list(again_amplitude) == list(amplitude)
