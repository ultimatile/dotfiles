{ config, pkgs, ... }:

{
  # Home Manager needs a bit of information about you and the paths it should
  # manage.

  # This value determines the Home Manager release that your configuration is
  # compatible with. This helps avoid breakage when a new Home Manager release
  # introduces backwards incompatible changes.
  #
  # You should not change this value, even if you update Home Manager. If you do
  # want to update the value, then make sure to first check the Home Manager
  # release notes.
  home.stateVersion = "25.11"; # Please read the comment before changing.

  # The home.packages option allows you to install Nix packages into your
  # environment.
  home.packages = with pkgs; [
    # # Adds the 'hello' command to your environment. It prints a friendly
    # # "Hello, world!" when run.
    # pkgs.hello

    # # It is sometimes useful to fine-tune packages, for example, by applying
    # # overrides. You can do that directly here, just don't forget the
    # # parentheses. Maybe you want to install Nerd Fonts with a limited number of
    # # fonts?
    # (pkgs.nerdfonts.override { fonts = [ "FantasqueSansMono" ]; })

    # # You can also create simple shell scripts directly inside your
    # # configuration. For example, this adds a command 'my-hello' to your
    # # environment:
    # (pkgs.writeShellScriptBin "my-hello" ''
    #   echo "Hello, ${config.home.username}!"
    # '')

    # -- Homebrew からの移行候補 --
    # pkgs.github-copilot-cli
    # pkgs.atuin # old
    actionlint
    arpack
    bash
    cargo-make
    chafa
    choose # brew: choose-rust
    clang-tools # brew: clang-format
    claude-powerline
    cloc
    # Temporary workaround for NixOS/nixpkgs#607201 (gfxstream build failure with clang 23)
    (colima.override {
      krunkit = {
        meta.platforms = [ ];
      };
    })
    direnv
    docker
    dust
    doxygen
    elan
    eza
    # fancy-cat # broken
    fastfetch
    fd
    fdupes
    fish
    fishPlugins.done
    fzf
    gh
    ghq
    gibo
    gifsicle
    delta # brew: git-delta
    glow
    #gnused # installed as sed  # brew: gnu-sed
    gnuplot
    go
    graphviz
    # python313Packages.grip
    hugo
    hyperfine
    imagemagick
    jq
    lazygit
    less
    git-filter-repo
    gnumake # brew: make
    macmon
    meson
    mkdocs
    neovim
    mise
    nh
    ninja
    nixfmt
    nushell
    pandoc
    parallel
    pdfgrep
    prettier
    pwgen
    pyenv
    rbenv
    ripgrep
    rsync
    ruff
    rustup
    # rustup ships a bin/rust-analyzer proxy that picks the binary per project
    # toolchain; the standalone server must win so editors get a toolchain-independent LSP.
    # Unwrapped: the wrapped package pins RUST_SRC_PATH to nixpkgs' std, which then
    # stands in for a project toolchain lacking rust-src instead of rustup installing it.
    (lib.hiPrio rust-analyzer-unwrapped)
    sd
    shellcheck
    shfmt
    starship
    stylua
    # terminal-notifier
    tlrc
    tmux
    tombi
    tokei
    trash-cli
    tree
    tree-sitter # brew: tree-sitter-cli
    typos # brew: typos-cli
    typst
    uv
    vhs
    watchexec
    wget
    xclip
    yazi
    yq-go # brew: yq
    zig
    zizmor
    zoxide
  ];

  # Home Manager is pretty good at managing dotfiles. The primary way to manage
  # plain files is through 'home.file'.
  home.file = {
    # # Building this configuration will create a copy of 'dotfiles/screenrc' in
    # # the Nix store. Activating the configuration will then make '~/.screenrc' a
    # # symlink to the Nix store copy.
    # ".screenrc".source = dotfiles/screenrc;

    # # You can also set the file content immediately.
    # ".gradle/gradle.properties".text = ''
    #   org.gradle.console=verbose
    #   org.gradle.daemon.idletimeout=3600000
    # '';
  };

  # Home Manager can also manage your environment variables through
  # 'home.sessionVariables'. These will be explicitly sourced when using a
  # shell provided by Home Manager. If you don't want to manage your shell
  # through Home Manager then you have to manually source 'hm-session-vars.sh'
  # located at either
  #
  #  ~/.nix-profile/etc/profile.d/hm-session-vars.sh
  #
  # or
  #
  #  ~/.local/state/nix/profiles/profile/etc/profile.d/hm-session-vars.sh
  #
  # or
  #
  #  /etc/profiles/per-user/ultimatile/etc/profile.d/hm-session-vars.sh
  #
  home.sessionVariables = {
    # EDITOR = "emacs";
  };

  # Let Home Manager install and manage itself.
  programs.home-manager.enable = true;
}
