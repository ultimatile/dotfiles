# dotfiles

![macOS](https://img.shields.io/badge/macOS-000000?style=flat-square&logo=apple&logoColor=white)
![home-manager](https://img.shields.io/badge/home--manager-5277C3?style=flat-square&logo=nixos&logoColor=white)
![Ghostty](https://img.shields.io/badge/Ghostty-3551F3?style=flat-square&logo=ghostty&logoColor=white)
![Fish](https://img.shields.io/badge/Fish-34C534?style=flat-square&logo=fishshell&logoColor=white)
![Starship](https://img.shields.io/badge/Starship-DD0B78?style=flat-square&logo=starship&logoColor=white)
![Neovim](https://img.shields.io/badge/Neovim-57A143?style=flat-square&logo=neovim&logoColor=white)
![LazyVim](https://img.shields.io/badge/LazyVim-16161E?style=flat-square&logo=lazyvim&logoColor=white)
![Claude Code](https://img.shields.io/badge/Claude_Code-D97757?style=flat-square&logo=claudecode&logoColor=white)

<sub>Sub</sub><br>
![WezTerm](https://img.shields.io/badge/WezTerm-4E49EE?style=flat-square&logo=wezterm&logoColor=white)
![Zsh](https://img.shields.io/badge/Zsh-F15A24?style=flat-square&logo=zsh&logoColor=white)
![Nushell](https://img.shields.io/badge/Nushell-4E9A06?style=flat-square&logo=nushell&logoColor=white)
![Vim](https://img.shields.io/badge/Vim-019733?style=flat-square&logo=vim&logoColor=white)

## Aerospace

```sh:
ln -s $HOME/dotfiles,.config}/aerospace/aerospace.toml
```

## Atuin

```sh:
ln -s $HOME/{dotfiles,.config}/atuin/config.toml
```

## Claude

```sh:
ln -s $HOME/{dotfiles/,}.claude/rules
ln -s $HOME/{dotfiles/,}.claude/hooks
ln -s $HOME/{dotfiles/,}.claude/CLAUDE.md
ln -s $HOME/{dotfiles/,}.claude/settings.json
ln -s $HOME/{dotfiles/,}.claude/keybindings.json
ln -s $HOME/{dotfiles/,}.claude/claude-powerline.json
ln -s $HOME/ghq/github.com/ultimatile/hpc/.claude/skills/hpc $HOME/dotfiles/.claude/skills/hpc
ln -s $HOME/{dotfiles/,}.claude/skills/japanese-writing
ln -s $HOME/{dotfiles/,}.claude/skills/logseq-paper-notes
ln -s $HOME/{dotfiles/,}.claude/skills/delegate-to-gemini
```

For the in-house tools the hooks call, see [`.claude/README.md`](.claude/README.md).

Tests for the hooks live in `.claude/hooks-test/` and are deliberately absent from
the links above: they are only ever run from this repository, so `~/.claude` has no
reason to carry them. Run them from the repository root.

```sh:
uvx pytest .claude/hooks-test
```

## Codex

```sh
sh "$HOME/dotfiles/codex/apply-config.sh"
```

## Cwq

Lists linked worktrees, tagged by the tool that created them (Claude Code, gwq, other).
Inside a git repository it lists that repository's; outside one, or with `-a`, those of every ghq repository.
`cwq cd [query]` (fish function) picks one with fzf and moves there.

```sh:
ln -s $HOME/{dotfiles/cwq,.local/bin}/cwq
```

## Direnv

```sh:
ln -s $HOME/{dotfiles,.config}/direnv/direnvrc
```

## Fancy-cat

```sh:
ln -s $HOME/{dotfiles,.config}/fancy-cat/config.json
```

## Find Orphan

```sh:
chmod +x $HOME/dotfiles/find-orphan/find-orphan
ln -s $HOME/{dotfiles/find-orphan,.local/bin}/find-orphan
```

## Fish

```sh:
ln -s $HOME/{dotfiles,.config}/fish/config.fish
ln -s $HOME/{dotfiles,.config}/fish/functions
ln -s $HOME/{dotfiles,.config}/fish/completions
ln -s $HOME/{dotfiles,.config}/fish/conf.d/nix.fish
```

## DASH

```sh:
ln -s $HOME/{dotfiles,.config}/gh-dash/config.yml
```

## Ghostty

```sh
ghostty_config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/ghostty"
ghostty_app_dir="$HOME/Library/Application Support/com.mitchellh.ghostty"
mkdir -p "$ghostty_config_dir" "$ghostty_app_dir"
ln -s "$HOME/dotfiles/ghostty/config" "$ghostty_config_dir/config"
cp -n "$HOME/dotfiles/ghostty/machine-specific" "$ghostty_app_dir/"
```

If you already linked the shared `config` in Application Support, move that link to `config.duplicate.bak`. Ghostty loads both locations, so two links to the shared config load `machine-specific` twice and trigger `cycle detected`.

## Git

Add the following to your `.gitconfig` file:

```ini:
[include]
  path = /path/to/dotfiles/git/.gitconfig
```

## Glow

```sh:
ln -s $HOME/{dotfiles/,Library/Preferences/glow/}glow.yml
```

## Gnuplot

```sh:
ln -s $HOME/{dotfiles/,}.gnuplot
```

## Gwq

```sh:
ln -s $HOME/{dotfiles,.config}/gwq/config.toml
```

## Hammerspoon

requirement: swpunc

```sh:
ln -s $HOME/{dotfiles/,.}hammerspoon/init.lua
```

## Home Manager

```sh
ln -sfn $HOME/{dotfiles,.config}/home-manager
cp -n $HOME/dotfiles/home-manager/machine-specific{.example,}.nix
```

```sh
$HOME/dotfiles/home-manager/bin/hm-switch
```

## HPC (Personal Project)

```sh:
ln -s $HOME/{dotfiles,.config}/hpc/config.toml
```

## JuliaPkgTemplatesCLI (Personal Project)

```sh:
ln -s $HOME/{dotfiles,.config}/jtc/config.toml
```

## Karabiner-Elements

```sh
ln -s $HOME/{dotfiles/karabiner/complex_modifications,.config/karabiner/assets}
```

## Lazygit

```sh:
ln -s $HOME/{dotfiles,Library/Application\ Support}/lazygit/config.yml
```

## Lazygit Anywhere

```sh:
chmod +x $HOME/dotfiles/lazygit-anywhere/lazygit-{anywhere,lru}
ln -s $HOME/{dotfiles/lazygit-anywhere,.local/bin}/lazygit-anywhere
ln -s $HOME/{dotfiles/lazygit-anywhere,.local/bin}/lazygit-lru
```

## Matplotlib

```sh:
ln -s $HOME/{dotfiles/,.}matplotlib/matplotlibrc
```

## Modulefiles

```sh:
ln -s $HOME/{dotfiles/,}modulefiles
```

## Neovim

```sh:
ln -s $HOME/{dotfiles,.config}/nvim
```

## Neovim nightly build

```sh:
cd ./nvim-nightly
nix build
nix profile install
```

## Nushell

```sh:
ln -s $HOME/{dotfiles,Library/Application\ Support}/nushell/config.nu
ln -s $HOME/{dotfiles,Library/Application\ Support}/nushell/env.nu
```

## Rex

```sh:
mkdir -p $HOME/.config/rex
ln -s $HOME/{dotfiles,.config}/rex/init.lua
```

## Starship

```sh:
ln -s $HOME/{dotfiles,.config}/starship.toml
```

## swpunc (punctuation switcher)

```sh:
chmod +x $HOME/dotfiles/swpunc
ln -s $HOME/{dotfiles,.local/bin}/swpunc
```

## sw-nvim-cmp-blink

requirement: gsed

```sh:
chmod +x $HOME/dotfiles/sw-nvim-cmp-blink
ln -s $HOME/{dotfiles,.local/bin}/sw-nvim-cmp-blink
```

## Typos

```sh:
ln -s $HOME/{dotfiles/typos/,}.typos.toml
```

## Vim

```sh:
ln -s $HOME/{dotfiles/vim/,}.vimrc
```

## WezTerm

```sh:
ln -s $HOME/{dotfiles,.config}/wezterm
```

## Z shell

```sh:
ln -s $HOME/{dotfiles/zsh/,}.zprofile
```
