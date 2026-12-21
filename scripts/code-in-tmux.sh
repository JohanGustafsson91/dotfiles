#!/bin/bash

SESSION_NAME=$(basename "$PWD")

if [[ "${1:-}" == "--name-session" ]]; then
    read -r -p "Tmux session name [$SESSION_NAME]: " session_name || exit 1
    SESSION_NAME=${session_name:-$SESSION_NAME}
fi

# Dots and colons are reserved in tmux target names.
SESSION_NAME=$(printf '%s' "$SESSION_NAME" | tr '.:' '__')

echo "Sanitized session name: $SESSION_NAME"

if ! tmux has-session -t "=$SESSION_NAME" 2>/dev/null; then
    echo "Creating new session: $SESSION_NAME"
    tmux new-session -d -s "$SESSION_NAME" -c "$PWD" || exit 1
    editor_pane=$(tmux split-window -h -t "=$SESSION_NAME:" -c "$PWD" -P -F '#{pane_id}') || exit 1
    tmux send-keys -t "$editor_pane" 'nvim .' Enter || exit 1
else
    echo "Session $SESSION_NAME already exists."
fi

# Select the first window when reopening an existing session.
tmux select-window -t "$SESSION_NAME:0" || { echo "Failed to select vim window"; exit 1; }

# Check if inside tmux
if [ -z "$TMUX" ]; then
    echo "Not inside tmux, attaching to session: $SESSION_NAME"
    tmux attach -t "$SESSION_NAME"
else
    echo "Already inside tmux, switching to session: $SESSION_NAME"
    tmux switch-client -t "$SESSION_NAME"
fi
