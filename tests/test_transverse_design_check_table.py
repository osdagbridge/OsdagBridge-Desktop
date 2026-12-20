"""Tests for the Design Check table in the Transverse Member Design dialog."""
import os
import re
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QDialog
from osdagbridge_desktop.ui.dialogs.transverse_member_design import TransverseMemberDesign

COLUMNS = 8
PAIR = "G1-G2"

PASSED = {"Member.efficiency": "0.42", "Member.compression_capacity": "354.15",
          "section_size.designation": "100 x 100 x 10", "design_status": True}
FAILED_WITH_RATIO = {"Member.efficiency": "1.88", "Member.compression_capacity": "12.2",
                     "section_size.designation": "45 x 45 x 3", "design_status": False}
FAILED_NO_RATIO = {"Member.efficiency": "", "section_size.designation": "", "design_status": False}


class TableOnly(TransverseMemberDesign):
    def __init__(self):
        QDialog.__init__(self)
        self._backend = SimpleNamespace(output_dict={})
        self._pair_keys = [PAIR]
        self._members_per_pair = {PAIR: 1}


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def dialog(app):
    return TableOnly()


def rows(html):
    return [re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr) for tr in re.findall(r"<tr>(.*?)</tr>", html)]


def forces(tension=7.542, compression=7.164):
    return {"pairs": {PAIR: {"diag_tension_kN": tension, "diag_compression_kN": compression}}}


def check_table(html):
    table = rows(html)
    assert "Status" not in table[0]
    assert table[0][-1] == "Utilization Ratio"
    assert all(len(row) == COLUMNS for row in table)
    return table[1:]


def test_empty_table_has_no_status_column(dialog):
    body = check_table(dialog._empty_design_check_html())
    assert body == [["—"] * COLUMNS]


RED, GREEN = "#c0392b", "#3a7d00"
EXACTLY_ONE = dict(PASSED, **{"Member.efficiency": "1.0"})


def ratio(cell):
    color = re.search(r"color:(#[0-9a-fA-F]{6})", cell)
    return re.sub(r"<[^>]+>", "", cell), color.group(1) if color else None


@pytest.mark.parametrize("design, expected", [
    (PASSED, ("42%", GREEN)),
    (EXACTLY_ONE, ("100%", GREEN)),
    (FAILED_WITH_RATIO, ("188%", RED)),
])
def test_crossbracing_shows_ratio_as_percentage(dialog, design, expected):
    designs = {PAIR: {"diagonal": {"tension": design, "compression": design}}}
    body = check_table(dialog._build_cb_design_check_html(PAIR, forces(), designs))
    assert [ratio(row[-1]) for row in body] == [expected, expected]


@pytest.mark.parametrize("design, expected", [
    (PASSED, ("42%", GREEN)),
    (EXACTLY_ONE, ("100%", GREEN)),
    (FAILED_WITH_RATIO, ("188%", RED)),
])
def test_end_diaphragm_shows_ratio_as_percentage(dialog, design, expected):
    designs = {PAIR: {"ed_designs": {"diagonal": {"tension": design, "compression": design}}}}
    body = check_table(dialog._build_ed_design_check_html(PAIR, forces(), designs))
    assert [ratio(row[-1]) for row in body] == [expected] * 4


@pytest.mark.parametrize("builder, designs", [
    ("_build_cb_design_check_html", {PAIR: {"diagonal": {"tension": FAILED_NO_RATIO}}}),
    ("_build_ed_design_check_html", {PAIR: {"ed_designs": {"diagonal": {"tension": FAILED_NO_RATIO}}}}),
])
def test_failed_design_without_ratio_shows_fail(dialog, builder, designs):
    body = check_table(getattr(dialog, builder)(PAIR, forces(compression=None), designs))
    assert body and all(ratio(row[-1]) == ("FAIL", RED) for row in body)


def test_member_not_designed_shows_dash(dialog):
    body = check_table(dialog._build_cb_design_check_html(PAIR, forces(compression=None), {PAIR: {}}))
    assert [row[-1] for row in body] == ["—"]
