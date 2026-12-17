# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import pytest

from kortravelcommon.dagster_capacity import BATCH, CapacityClasses

CLASSES = CapacityClasses("kortravelweather/capacity", ["alerts_job", "prebuild_job"])


def test_reserved_jobs_get_no_batch_tag() -> None:
    assert CLASSES.tags("alerts_job") == {}
    assert CLASSES.tags("forecast_job") == {"kortravelweather/capacity": BATCH}


@pytest.mark.parametrize(
    ("tag", "jobs"), [("", []), (" x", []), ("x", "alerts_job"), ("x", [""]), ("x", [1])]
)
def test_rejects_bad_configuration(tag, jobs) -> None:
    with pytest.raises(ValueError):
        CapacityClasses(tag, jobs)


def test_rejects_blank_job_name() -> None:
    with pytest.raises(ValueError):
        CLASSES.tags("")
