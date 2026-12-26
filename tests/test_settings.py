"""Settings that make printq work on printers other than the default one."""
import json

import pytest

from printq import cli, config, footprint, planner, slicer, store, web


def test_defaults():
    assert config.bed() == (220.0, 215.0)
    assert config.max_z() == 245.0
    assert config.machine().exists() and config.filament().exists() and config.process().exists()


def test_bed_setting_changes_fit_check_and_packing(cube):
    big = cube((300, 300, 300))
    with pytest.raises(ValueError):
        footprint.check_fits(big)
    cli.main(["config", "--bed", "350x340", "--max-z", "330"])
    assert config.bed() == (350.0, 340.0) and config.max_z() == 330.0
    store.add_job(big)
    assert len(planner.make_plan(do_slice=False).plates) == 1
    page = web.render_index()
    assert "const BED = [350.0, 340.0]" in page and 'viewBox="0 0 350 340"' in page


@pytest.mark.parametrize("bad", ["350", "0x200", "axb", "-5x200", "nanx200", "infx200"])
def test_bad_bed_rejected(bad):
    with pytest.raises(SystemExit):
        cli.main(["config", "--bed", bad])
    assert config.bed() == (220.0, 215.0)


def test_profile_settings(tmp_path):
    for name in ("machine", "filament", "process"):
        f = tmp_path / f"my-{name}.json"
        f.write_text(json.dumps({"type": name}))
        cli.main(["config", f"--{name}", str(f)])
        assert getattr(config, name)() == f.resolve()


def test_missing_profile_rejected(tmp_path):
    with pytest.raises(SystemExit):
        cli.main(["config", "--machine", str(tmp_path / "nope.json")])
    assert config.machine().exists()


def test_new_job_uses_configured_process(cube, tmp_path):
    f = tmp_path / "fine.json"
    f.write_text("{}")
    cli.main(["config", "--process", str(f)])
    assert "fine-" in store.add_job(cube((10, 10, 10))).process


def test_orca_env_wins(monkeypatch):
    monkeypatch.setenv("PRINTQ_ORCA", "/opt/orca")
    assert config.orca() == "/opt/orca"


def test_missing_orca_is_clear_error(cube, monkeypatch, capsys):
    monkeypatch.setenv("PRINTQ_ORCA", "/nope/orca")
    store.add_job(cube((10, 10, 10)))
    with pytest.raises(SystemExit):
        cli.main(["plan"])
    assert "printq config --orca" in capsys.readouterr().err


def test_missing_gcode_names_the_file(capsys):
    with pytest.raises(SystemExit):
        cli.main(["add-gcode", "nope.gcode"])
    assert "nope.gcode" in capsys.readouterr().err


def test_due_must_be_a_date(cube):
    with pytest.raises(SystemExit):
        cli.main(["add", str(cube((10, 10, 10))), "--due", "26/12/2026"])
    assert store.list_jobs() == []


def test_colour_with_slash_is_safe_in_file_names(cube):
    store.add_job(cube((10, 10, 10)), color="grey/white; x")
    (plate,) = planner.make_plan(do_slice=False).plates
    assert plate.color == "grey/white; x"
    assert plate.stl.endswith("plate-1-grey-white-x.stl")


def test_slug_never_empty():
    assert slicer.slug("///") == "plate"


def test_runbook_ships_with_the_package(capsys):
    cli.main(["runbook"])
    assert "printq add" in capsys.readouterr().out
