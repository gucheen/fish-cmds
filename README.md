# fish-cmds

A personal command library for Fish. Search with fzf and insert the selected command into your command line. Review or edit it, then press Enter to run it.

- Inside a Git project, including its subdirectories, the project library opens by default.
- Outside a Git project, the global library opens by default.
- Inside a project, press `Ctrl-G` to switch between the project and global libraries. Each new session starts with the project library.
- Empty libraries can still be opened and switched. Press `Esc` to exit, then use an edit command to add entries.

## Installation

Requirements: Fish 3.6+, Git, and fzf. On macOS, install them with `brew install fish git fzf`.

With [Fisher](https://github.com/jorgebucaran/fisher) installed, install directly from [GitHub](https://github.com/gucheen/fish-cmds):

```fish
fisher install gucheen/fish-cmds
```

To install a local checkout, run this from the repository directory:

```fish
fisher install (pwd)
```

Alternatively, copy `functions/pc.fish`, `completions/pc.fish`, and `conf.d/project-commands.fish` into the corresponding directories in your Fish configuration directory, then restart Fish.

If you use the original scripts, remove the old `pc.fish` and `conf.d/project-commands.fish` before installing the plugin. Keep your existing command data. This repository does not modify the original scripts in your dotfiles.

## Usage

| Command / shortcut | Action |
| --- | --- |
| `pc` / `Alt-Shift-P` | Open the default library for the current directory |
| `pc --global` / `pc -g` | Open the global library |
| `pc --project` / `pc -p` | Open the project library; fail outside a Git project |
| `pc --edit` / `pc -e` | Edit the default library for the current directory |
| `pc --global --edit` | Edit the global library |
| `pc --project --edit` | Edit the project library |
| `pc --help` | Show help |

In the picker, type to search, press Enter to insert the selected command, or press Esc to cancel. Inside a project, press `Ctrl-G` to switch libraries. The picker requires an interactive Fish session. Editing uses `$EDITOR`, with support for space-separated arguments such as `code --wait`, and falls back to `vi` when unset.

## Command format and storage

Store one entry per line, with a literal **Tab** between the name and command. Additional tabs within the command are preserved. Lines without a tab, with an empty name, or with a blank command are hidden.

Open the editor and add entries using the format `name<Tab>command`:

```fish
pc --global --edit
```

For example, use `Disk usage` as the name and `df -h` as the command. A project library might contain an entry named `Start development` with the command `npm run dev`.

The configuration root is `$XDG_CONFIG_HOME`, falling back to `~/.config` when unset or empty:

| Library | Location |
| --- | --- |
| Global | `<config root>/project-commands/global.tsv` |
| Project | `<config root>/project-commands<absolute Git root>/commands.tsv` |

For example, the library for `/work/my-app` is stored at `~/.config/project-commands/work/my-app/commands.tsv`. Project library paths are compatible with the original `pc.fish`. Commands are stored outside the project and are not committed with it. Global commands use the current working directory; selecting a command does not change directories.

## Verification

```sh
python3 -m unittest discover -s tests -v
fish --no-config -n functions/pc.fish conf.d/project-commands.fish completions/pc.fish
```

## License

[MIT](LICENSE) © 2026 gucheen.
