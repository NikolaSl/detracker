from detracker.cli import build_parser, _row, _table_widths


def test_short_options_parse():
    args = build_parser().parse_args(["-d", "6", "-a", "-j", "-u", "-c"])
    assert args.duration == 6
    assert args.show_all is True
    assert args.json is True
    assert args.check is True
    assert args.unique is True


def test_removed_linux_check_alias():
    try:
        build_parser().parse_args(["--linux-check"])
    except SystemExit:
        pass
    else:
        raise AssertionError("--linux-check should not be accepted")


def test_table_uses_short_ecosystem_column():
    widths = _table_widths()
    header = _row(["ADDRESS", "RSSI", "SIGNAL", "ECOSYSTEM", "ID", "EVIDENCE"], widths)
    assert "ECOSYSTEM" in header
    assert "TYPE/MODEL" not in header
    assert widths[3] == 10
    assert widths[5] >= 24
