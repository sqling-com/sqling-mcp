"""A database reloaded while the server is running.

The call map is worked out once and kept, so it has to notice when the file
beneath it is loaded again: otherwise a query answers from the new load and
called_by from the old one. These build their own small databases, so they run
without the Northwind fixtures.
"""
import sqlite3

from sqling_mcp import navigation as nav
from sqling_mcp.db import Catalog


def _forms(path):
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE form_files (form_file_pk INTEGER, file_name TEXT, module_name TEXT,
                                 module_kind TEXT, menu_module TEXT);
        CREATE TABLE form_blocks (form_block_pk INTEGER);
        CREATE TABLE form_triggers (form_trigger_pk INTEGER);
        CREATE TABLE form_code_calls (form_file_fk INTEGER, owner_pk INTEGER, owner_type TEXT,
                                      owner_name TEXT, line_no INTEGER, call_name TEXT,
                                      target_kind TEXT, target TEXT, written TEXT);
        INSERT INTO form_files VALUES (1, 'MAIN.fmb', 'MAIN', 'form', NULL);
        INSERT INTO form_files VALUES (2, 'SEARCH.fmb', 'SEARCH', 'form', NULL);
    """)
    conn.commit(); conn.close()
    return str(path)


def _reports(path):
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE report_files (report_file_pk INTEGER, file_name TEXT, module_name TEXT);
        CREATE TABLE report_code_calls (report_file_fk INTEGER, owner_pk INTEGER, owner_type TEXT,
                                        owner_name TEXT, line_no INTEGER, call_name TEXT,
                                        target_kind TEXT, target TEXT, written TEXT);
        INSERT INTO report_files VALUES (1, 'SUMMARY.rdf', 'SUMMARY');
        INSERT INTO report_files VALUES (2, 'DETAIL.rdf', 'DETAIL');
    """)
    conn.commit(); conn.close()
    return str(path)


def _add_call(path, table, call, kind, target):
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO %s VALUES (1, 1, 'Trigger', 'GO', 1, ?, ?, ?, ?)" % table,
                 (call, kind, target, "'%s'" % target))
    conn.commit(); conn.close()


def test_a_call_added_by_a_reload_is_seen(tmp_path):
    path = _forms(tmp_path / "forms.sqlite")
    cat = Catalog(path)
    assert nav.called_by(cat, "SEARCH")["called_by"] == []
    _add_call(path, "form_code_calls", "CALL_FORM", "form", "SEARCH")
    assert nav.called_by(cat, "SEARCH")["called_by"] == ["MAIN.fmb"]
    assert nav.calls(cat, "MAIN")["leads_to"] == ["SEARCH.fmb"]
    assert nav.reachable(cat, "MAIN")["counts"]["reached"] == 2
    assert [f["file"] for f in nav.never_called(cat)["files"]] == ["MAIN.fmb"]


def test_a_whole_new_load_copied_over_the_open_file_is_seen(tmp_path):
    path = _forms(tmp_path / "forms.sqlite")
    newer = _forms(tmp_path / "newer.sqlite")
    _add_call(newer, "form_code_calls", "CALL_FORM", "form", "SEARCH")
    cat = Catalog(path)
    assert nav.called_by(cat, "SEARCH")["called_by"] == []
    source, target = sqlite3.connect(newer), sqlite3.connect(path)
    source.backup(target)
    source.close(); target.close()
    assert nav.called_by(cat, "SEARCH")["called_by"] == ["MAIN.fmb"]


def test_a_reload_of_the_attached_reports_database_is_seen(tmp_path):
    reports = _reports(tmp_path / "reports.sqlite")
    cat = Catalog(_forms(tmp_path / "forms.sqlite"), reports)
    assert nav.called_by(cat, "DETAIL")["called_by"] == []
    _add_call(reports, "report_code_calls", "SRW.RUN_REPORT", "report", "DETAIL")
    assert nav.called_by(cat, "DETAIL")["called_by"] == ["SUMMARY.rdf"]


def test_the_map_is_kept_while_nothing_changes(tmp_path):
    cat = Catalog(_forms(tmp_path / "forms.sqlite"), _reports(tmp_path / "reports.sqlite"))
    assert nav.graph(cat) is nav.graph(cat)
