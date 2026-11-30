function pc --description 选择或编辑项目与全局个人命令库
    argparse -x global,project g/global p/project e/edit h/help -- $argv
    or return 2

    if set -q _flag_help
        printf '%s\n' \
            '用法：pc [--global | --project] [--edit]' \
            '项目内默认使用项目命令库，项目外默认使用全局命令库。' \
            '  -g, --global   使用全局命令库' \
            '  -p, --project  使用当前 Git 项目的命令库' \
            '  -e, --edit     编辑所选命令库' \
            '  -h, --help     显示帮助' \
            '选择界面：Ctrl-G 切换命令库，Enter 填入命令行，Esc 取消。'
        return 0
    end
    if set -q argv[1]
        printf 'pc: 不支持的参数：%s\n' $argv >&2
        return 2
    end

    set -l root (command git rev-parse --show-toplevel 2>/dev/null)
    set -l scope global
    if set -q root[1]; and not set -q _flag_global
        set scope project
    end
    if set -q _flag_project; and not set -q root[1]
        printf '%s\n' 'pc: 请先进入 Git 项目目录。' >&2
        return 1
    end

    set -l base ~/.config
    if set -q XDG_CONFIG_HOME[1]; and test -n "$XDG_CONFIG_HOME"
        set base "$XDG_CONFIG_HOME"
    end

    while true
        set -l file "$base/project-commands/global.tsv"
        set -l label 全局命令
        set -l edit_hint 'pc --global --edit'
        if test "$scope" = project
            # 沿用原脚本的绝对项目路径，使已有命令库可以直接使用。
            set file "$base/project-commands$root/commands.tsv"
            set label 项目命令
            set edit_hint 'pc --project --edit'
        end

        if set -q _flag_edit
            command mkdir -p -- (path dirname "$file"); or return 1
            set -l editor (string split --no-empty ' ' -- "$EDITOR")
            if not set -q editor[1]
                set editor vi
            end
            command $editor "$file"
            return $status
        end

        if not command -q fzf
            printf '%s\n' 'pc: 需要安装 fzf 才能选择命令。' >&2
            return 1
        end
        if test -e "$file"; and not test -r "$file"
            printf 'pc: 无法读取命令库：%s\n' "$file" >&2
            return 1
        end

        set -l header "Enter 填入命令行 · Esc 取消 · $edit_hint 编辑"
        set -l switch_args
        if set -q root[1]
            set header "Ctrl-G 切换项目/全局 · $header"
            set switch_args --expect=ctrl-g
        end

        # 空命令库也保留选择界面，用户仍可切换到另一个命令库。
        set -l rows
        if test -f "$file"
            set rows (command awk 'index($0,"\t") > 1 && substr($0,index($0,"\t")+1) ~ /[^[:space:]]/' "$file")
        end
        set -l selection (string join \n -- $rows | command fzf \
            --no-multi --height='~40%' --min-height=5 --layout=reverse --info=inline \
            --prompt="$label > " --header="$header" $switch_args)
        set -l picker_status $status
        if set -q root[1]
            # fzf 在空库中按预期键仍返回 1，切换必须先于退出状态处理。
            if test $picker_status -le 1; and test "$selection[1]" = ctrl-g
                if test "$scope" = project
                    set scope global
                else
                    set scope project
                end
                continue
            end
        end

        if test $picker_status -ne 0
            return $picker_status
        end
        if set -q root[1]
            set -e selection[1]
        end

        set -l fields (string split -m 1 \t -- "$selection[1]")
        if not set -q fields[2]; or test -z (string trim -- "$fields[2]")
            return 1
        end
        commandline -r -- "$fields[2]"
        or return $status
        commandline -f repaint
        return $status
    end
end
