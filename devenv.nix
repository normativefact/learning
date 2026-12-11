{ pkgs, ... }:

{
  languages.python = {
    enable = true;
    venv.enable = true;
    uv = {
      enable = true;
      sync.enable = true;
      sync.allExtras = true; # installs the `dev` extra (pytest)
    };
  };

  # The grader shells out to these CLIs (`claude -p`, `codex exec`, `agy -p`).
  # They're not packaged here; install whichever you use on your PATH.

  enterShell = ''
    echo "learnharness dev shell: run 'pytest' or 'learn --help'"
  '';

  enterTest = ''
    pytest
  '';
}
