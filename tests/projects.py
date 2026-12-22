# python-ok: public skill, runs on strangers' machines with no build step; plugin directories reject binaries
"""Made-up small projects for the facts, lint and init tests."""
import json


def make(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8', newline='\n')
    return root


NODE = {
    'package.json': json.dumps({
        'name': 'tidy-notes', 'version': '1.2.0', 'description': 'Sort a folder of notes by date and topic.',
        'license': 'MIT', 'bin': {'tidy-notes': 'src/cli.js'},
        'repository': {'url': 'git+https://github.com/example-org/tidy-notes.git'}}, indent=2),
    'src/cli.js': "const { program } = require('commander');\nprogram.command('sort <dir>')\n"
                  "  .option('-d, --dry-run', 'show only');\nprogram.command('undo');\n",
    'node_modules/dep/index.js': "program.command('never-listed');\n",
    'CHANGELOG.md': '# Changelog\n\n## 1.2.0\n\n- Undo command.\n\n## 1.1.0\n\n- Dry run.\n\n'
                    '## 1.0.0\n\n- First.\n\n## 0.9.0\n\n- Old.\n',
    'examples/basic.sh': 'tidy-notes sort notes\n',
    'README.md': '# tidy-notes\n\nSorts your notes.\n\n## Usage\n\nRun it on a folder of notes.\n',
}

PYTHON = {
    'pyproject.toml': '[project]\nname = "pantry-list"\nversion = "0.3.1"\n'
                      'description = "Plan meals from what is in the pantry."\n'
                      'license = {text = "Apache-2.0"}\n\n[project.scripts]\npantry = "pantry.cli:main"\n',
    'pantry/cli.py': 'import argparse\np = argparse.ArgumentParser()\nsub = p.add_subparsers()\n'
                     "a = sub.add_parser('plan')\na.add_argument('-d', '--days', type=int)\n"
                     "import click\n"
                     "@click.command()\n"
                     "@click.option('--verbose', is_flag=True)\n"
                     'def shop_list():\n    pass\n',
}

RUST = {
    'Cargo.toml': '[package]\nname = "loglens"\nversion = "2.0.0"\nedition = "2021"\n'
                  'description = "Read long log files by error."\nlicense = "MIT"\n',
    'src/main.rs': 'use clap::{Parser, Subcommand};\n\n#[derive(Parser)]\nstruct Cli {\n    #[arg(short, long)]\n'
                   '    max_lines: usize,\n    #[arg(long = "since")]\n    from: String,\n}\n\n'
                   '#[derive(Subcommand)]\nenum Command {\n    /// Group errors\n    Group { file: String },\n'
                   '    TailFile,\n}\n\nfn main() {}\n',
    'target/debug/junk.rs': '#[arg(long = "never-listed")]\n',
}

SKILL = {
    '.claude-plugin/plugin.json': json.dumps({
        'name': 'recipe-cards', 'version': '1.0.0', 'description': 'Turn notes into recipe cards.',
        'license': 'MIT', 'repository': 'https://github.com/example-org/recipe-cards'}, indent=2),
    'skills/recipe-cards/SKILL.md': '---\nname: recipe-cards\ndescription: Turn notes into recipe cards.\n---\n\n# x\n',
}

PROJECTS = {'node': NODE, 'python': PYTHON, 'rust': RUST, 'skill': SKILL}
