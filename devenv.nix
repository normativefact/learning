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

  services.postgres = {
    enable = true;
    listen_addresses = "127.0.0.1";
    port = 5432;
    initialDatabases = [
      { name = "study_dev"; }
      { name = "study_test"; }
    ];
    hbaConf = ''
      local   all all trust
      host    all all 127.0.0.1/32 trust
      host    all all ::1/128 trust
    '';
  };

  enterShell = ''
    echo "learning dev shell: run 'devenv up -d', 'scripts/db_bootstrap.py', or 'pytest'"
  '';

  enterTest = ''
    pytest
  '';
}
