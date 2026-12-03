-- Rex config migrated from tmux, Herdr, Ghostty, kitty, WezTerm and iTerm2.

-- cmd+k clears the terminal (by choice); the session picker moves to shift+cmd+k.
rex.bind("cmd+k", "com.superlogical.terminal.clear")
rex.bind("shift+cmd+k", "session.switch")

-- Ghostty "keybind = super+enter=unbind": let cmd+enter reach the program in the pane.
rex.unbind("cmd+enter")

-- WezTerm config.keys: SHIFT|CMD t -> SpawnTab
rex.bind("shift+cmd+t", "client.tab.new")

-- iTerm2 GlobalKeyMap
rex.bind("shift+cmd+left", "client.tab.move", { direction = "backward" }) -- 0xf702-0x320000, action 33
rex.bind("shift+cmd+right", "client.tab.move", { direction = "forward" }) -- 0xf703-0x320000, action 34
rex.bind("cmd+right", "pane.focus_next") -- 0xf703-0x300000, action 0
rex.bind("cmd+left", "pane.focus_previous") -- 0xf702-0x300000, action 2
rex.bind("shift+enter", "pane.send_key", { key = "ctrl+j" }) -- 0xd-0x20000, action 12, text "\n"
