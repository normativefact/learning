from learnharness.store.config import load_config


def test_runner_pty_and_search_overrides(tmp_path):
    (tmp_path / "learn.toml").write_text(
        '[runners.agy]\npty = true\n[search_runners.agy]\ncommand = ["agy", "-p", "{prompt}"]\n'
    )
    c = load_config(tmp_path)
    assert c.runner_pty == {"agy"} and c.search_commands["agy"][0] == "agy"
    assert c.runner_commands == {}
