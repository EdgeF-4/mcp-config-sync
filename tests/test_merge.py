"""Tests for the merge operation (combine several canonical configs)."""

import pytest

from mcp_config_sync.operations import MergeConflictError, merge


def canonical(servers: dict) -> dict:
    return {"version": "1", "servers": servers}


def test_merge_combines_distinct_servers():
    a = canonical({"fs": {"type": "stdio", "command": "npx"}})
    b = canonical({"api": {"type": "http", "url": "https://mcp.example.com"}})
    result = merge([a, b])
    assert set(result.canonical["servers"]) == {"fs", "api"}
    assert result.canonical["version"] == "1"
    assert result.warnings == []


def test_merge_errors_on_conflict_by_default():
    a = canonical({"fs": {"type": "stdio", "command": "npx"}})
    b = canonical({"fs": {"type": "stdio", "command": "uvx"}})
    with pytest.raises(MergeConflictError) as info:
        merge([a, b])
    assert "fs" in info.value.conflicts


def test_merge_first_wins_keeps_earliest():
    a = canonical({"fs": {"type": "stdio", "command": "npx"}})
    b = canonical({"fs": {"type": "stdio", "command": "uvx"}})
    result = merge([a, b], on_conflict="first")
    assert result.canonical["servers"]["fs"]["command"] == "npx"
    assert any("fs" in w for w in result.warnings)
    assert all("Review" in w for w in result.warnings)


def test_merge_last_wins_keeps_latest():
    a = canonical({"fs": {"type": "stdio", "command": "npx"}})
    b = canonical({"fs": {"type": "stdio", "command": "uvx"}})
    result = merge([a, b], on_conflict="last")
    assert result.canonical["servers"]["fs"]["command"] == "uvx"
    assert any("fs" in w for w in result.warnings)
    assert all("Review" in w for w in result.warnings)


def test_merge_reports_each_conflicting_name_once():
    a = canonical(
        {
            "fs": {"type": "stdio", "command": "npx"},
            "api": {"type": "http", "url": "https://mcp.example.com"},
        }
    )
    b = canonical(
        {
            "fs": {"type": "stdio", "command": "uvx"},
            "api": {"type": "http", "url": "https://other.example.com"},
        }
    )
    with pytest.raises(MergeConflictError) as info:
        merge([a, b])
    assert sorted(info.value.conflicts) == ["api", "fs"]
