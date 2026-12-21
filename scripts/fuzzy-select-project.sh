#!/bin/bash

cd "$HOME/code" || exit 1

declare -A open_projects
while IFS= read -r directory; do
    if [[ -n "$directory" ]]; then
        open_projects["$directory"]=1
    fi
done < <(tmux list-sessions -F '#{session_path}' 2>/dev/null)

list_projects() {
    find . -maxdepth 3 -name node_modules -prune -o \
        \( -name .git -o -type f -name package.json \) -printf '%h\0' | sort -zu
}

project_rows() {
    local directory branch marker width=0
    local -a projects
    mapfile -d '' -t projects < <(list_projects)
    projects=("${projects[@]#./}")
    for directory in "${projects[@]}"; do
        if (( ${#directory} > width )); then
            width=${#directory}
        fi
    done

    for directory in "${projects[@]}"; do
        marker=$'\033[90m○\033[0m'
        if [[ -n "${open_projects[$PWD/$directory]:-}" ]]; then
            marker=$'\033[38;2;71;255;156m●\033[0m'
        fi

        branch=$(git -C "$directory" symbolic-ref --short -q HEAD 2>/dev/null) ||
            branch=$(git -C "$directory" rev-parse --short HEAD 2>/dev/null) || branch=""
        printf '%s\t%s  %s%*s   %s\n' "$directory" "$marker" "$directory" "$((width - ${#directory}))" '' "$branch"
    done
}

selection=$(project_rows | fzf --ansi --delimiter=$'\t' --with-nth=2.. --prompt="Select project: ") || exit 1
selected_dir=${selection%%$'\t'*}
cd -- "$selected_dir" || exit 1

bash ~/.config/scripts/code-in-tmux.sh "$@"
