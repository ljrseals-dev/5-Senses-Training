from mte.cli import main


def test_help():
    assert main([]) == 0
    assert main(["nope"]) == 2


def test_combos(capsys):
    assert main(["combos", "--vram", "12", "--top", "1"]) == 0
    assert "combinations fit" in capsys.readouterr().out
