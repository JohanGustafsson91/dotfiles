#!/bin/bash

if i3-msg -t get_tree | jq -e 'any(.. | objects; .window_properties.instance == "johan-codex")' >/dev/null; then
    i3-msg '[instance="^johan-codex$"] scratchpad show'
else
    exec alacritty --class Alacritty,johan-codex --working-directory "$HOME" \
        -e "$HOME/.local/bin/tmux" new-session -A -s scratchpad -c "$HOME" -n codex "$HOME/.local/bin/codex"
fi
