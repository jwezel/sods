# SODS

**SOftware Distribution System.** A Guix-shaped derivation system implemented in
Python: pure package definitions, content-addressed store paths, hermetic builds,
profiles and generations.

SODS keeps Guix's top-level architecture — one language, records all the way
down, a store at the bottom — and Nix's mechanics: a pure evaluator, canonical
derivation hashes, a content-addressed store, sandboxed builds, and binary
substitutes.

The design law is:

> Evaluation is pure; execution is a separate program.

Package code builds values. Only the build engine performs effects.

## Status

Milestone **M6 (partial)**: core values, a content-addressed store, pure
derivations, a bubblewrap engine, converted packages, profiles with rollback and
signed substitutes, a single-user store daemon with `DaemonStore`, and a
declarative `OperatingSystem` configuration value. The bootstrap seed, build
users, remote builders, importers, and a bootable image remain.

## Quick start

```sh
poetry install
poetry run pre-commit install     # after poetry install; hooks use .venv tools
poetry run pytest
poetry run pytest -m network       # real Guix/Nix oracles
poetry run sods version
poetry run sods hash /path/to/tarball
poetry run sods import pypi attrs
poetry run sods import crates serde
poetry run sods import hackage aeson
poetry run sods cache keygen --secret /tmp/cache.key
poetry run sods bootstrap list
poetry run sods bootstrap stage0 --output /tmp/stage0 --run
poetry run sods bootstrap stage1 --output /tmp/stage1 --run
poetry run sods bootstrap assembler --output /tmp/hex1-assembler
poetry run sods bootstrap hex1 --source /tmp/seed/stage1.hex1 --output /tmp/stage1
poetry run sods bootstrap hex2-assembler --output /tmp/hex2-assembler
poetry run sods bootstrap stage2 --output /tmp/stage2 --run
poetry run sods bootstrap hex3-assembler --output /tmp/hex3-assembler
poetry run sods bootstrap stage3 --output /tmp/stage3 --run
poetry run sods bootstrap hex4-assembler --output /tmp/hex4-assembler
poetry run sods bootstrap stage4 --output /tmp/stage4 --run
poetry run sods bootstrap hex5-assembler --output /tmp/hex5-assembler
poetry run sods bootstrap stage5 --output /tmp/stage5 --run
poetry run sods bootstrap hex6-assembler --output /tmp/hex6-assembler
poetry run sods bootstrap stage6 --output /tmp/stage6 --run
poetry run sods bootstrap hex7-assembler --output /tmp/hex7-assembler
poetry run sods bootstrap stage7 --output /tmp/stage7 --run
poetry run sods bootstrap hex8-assembler --output /tmp/hex8-assembler
poetry run sods bootstrap stage8 --output /tmp/stage8 --run
poetry run sods bootstrap hex9-assembler --output /tmp/hex9-assembler
poetry run sods bootstrap stage9 --output /tmp/stage9 --run
poetry run sods bootstrap hex10-assembler --output /tmp/hex10-assembler
poetry run sods bootstrap stage10 --output /tmp/stage10 --run
poetry run sods bootstrap hex11-assembler --output /tmp/hex11-assembler
poetry run sods bootstrap stage11 --output /tmp/stage11 --run
poetry run sods bootstrap linker --output /tmp/hex11-linker
poetry run sods bootstrap link --object /tmp/first.o --object /tmp/second.o \
  --output /tmp/linked
poetry run sods bootstrap hex12-compiler --output /tmp/hex12-compiler
poetry run sods bootstrap compile --source /tmp/program.sods --output /tmp/program
poetry run sods bootstrap stage12 --output /tmp/stage12 --run
poetry run sods bootstrap hex13-compiler --output /tmp/hex13-compiler
poetry run sods bootstrap hex13 --source /tmp/control.sods --output /tmp/control.hex11
poetry run sods bootstrap stage13 --output /tmp/stage13 --run
poetry run sods bootstrap hex14-compiler --output /tmp/hex14-compiler
poetry run sods bootstrap hex14 --source /tmp/functions.sods --output /tmp/functions.hex11
poetry run sods bootstrap stage14 --output /tmp/stage14 --run
poetry run sods bootstrap hex15-compiler --output /tmp/hex15-compiler
poetry run sods bootstrap hex15 --source /tmp/strings.sods --output /tmp/strings.hex11
poetry run sods bootstrap stage15 --output /tmp/stage15 --run
poetry run sods bootstrap hex16-compiler --output /tmp/hex16-compiler
poetry run sods bootstrap hex16 --source /tmp/words.sods --output /tmp/words.hex11
poetry run sods bootstrap stage16 --output /tmp/stage16 --run
poetry run sods bootstrap hex17-compiler --output /tmp/hex17-compiler
poetry run sods bootstrap hex17 --source /tmp/structs.sods --output /tmp/structs.hex11
poetry run sods bootstrap stage17 --output /tmp/stage17 --run
poetry run sods bootstrap hex18-compiler --output /tmp/hex18-compiler
poetry run sods bootstrap hex18 --source /tmp/nested.sods --output /tmp/nested.hex11
poetry run sods bootstrap stage18 --output /tmp/stage18 --run
poetry run sods bootstrap hex19-compiler --output /tmp/hex19-compiler
poetry run sods bootstrap hex19 --source /tmp/alloc.sods --output /tmp/alloc.hex11
poetry run sods bootstrap stage19 --output /tmp/stage19 --run
poetry run sods bootstrap hex20-compiler --output /tmp/hex20-compiler
poetry run sods bootstrap hex20 --source /tmp/scopes.sods --output /tmp/scopes.hex11
poetry run sods bootstrap stage20 --output /tmp/stage20 --run
poetry run sods bootstrap hex21-compiler --output /tmp/hex21-compiler
poetry run sods bootstrap hex21 --source /tmp/heap.sods --output /tmp/heap.hex11
poetry run sods bootstrap stage21 --output /tmp/stage21 --run
poetry run sods bootstrap hex22-compiler --output /tmp/hex22-compiler
poetry run sods bootstrap hex22 --source /tmp/fnptr.sods --output /tmp/fnptr.hex11
poetry run sods bootstrap stage22 --output /tmp/stage22 --run
poetry run sods bootstrap hex23-compiler --output /tmp/hex23-compiler
poetry run sods bootstrap hex23 --source /tmp/stdlib.sods --output /tmp/stdlib.hex11
poetry run sods bootstrap stage23 --output /tmp/stage23 --run
poetry run sods bootstrap hex24-compiler --output /tmp/hex24-compiler
poetry run sods bootstrap hex24 --source /tmp/printf.sods --output /tmp/printf.hex11
poetry run sods bootstrap stage24 --output /tmp/stage24 --run
poetry run sods bootstrap hex25-compiler --output /tmp/hex25-compiler
poetry run sods bootstrap hex25 --source /tmp/modules.sods --output /tmp/modules.hex11
poetry run sods bootstrap stage25 --output /tmp/stage25 --run
poetry run sods bootstrap hex26-compiler --output /tmp/hex26-compiler
poetry run sods bootstrap hex26 --source /tmp/global.sods --output /tmp/global.hex11
poetry run sods bootstrap stage26 --output /tmp/stage26 --run
poetry run sods bootstrap hex27-compiler --output /tmp/hex27-compiler
poetry run sods bootstrap hex27 --source /tmp/tokenizer.sods --output /tmp/tokenizer.hex11
poetry run sods bootstrap tokenizer --output /tmp/tokenizer
poetry run sods bootstrap hex28-compiler --output /tmp/hex28-compiler
poetry run sods bootstrap hex28 --source /tmp/parser.sods --output /tmp/parser.hex11
poetry run sods bootstrap parser --output /tmp/parser
poetry run sods bootstrap hex29-compiler --output /tmp/hex29-compiler
poetry run sods bootstrap hex29 --source /tmp/codegen.sods --output /tmp/codegen.hex11
poetry run sods bootstrap codegen --output /tmp/codegen
poetry run sods bootstrap hex38-assembler --output /tmp/hex38-assembler
poetry run sods bootstrap hex39-driver --output /tmp/hex39-driver
poetry run sods bootstrap hex40-compiler --output /tmp/hex40-compiler
poetry run sods bootstrap hex40 --source /tmp/operators.sods --output /tmp/operators.hex11
poetry run sods bootstrap hex40-driver --output /tmp/hex40-driver
poetry run sods bootstrap hex41-compiler --output /tmp/hex41-compiler
poetry run sods bootstrap hex41 --source /tmp/includes.sods --output /tmp/includes.hex11
poetry run sods bootstrap hex41-driver --output /tmp/hex41-driver
poetry run sods bootstrap hex42-compiler --output /tmp/hex42-compiler
poetry run sods bootstrap hex42 --source /tmp/typed.sods --output /tmp/typed.hex11
poetry run sods bootstrap hex42-driver --output /tmp/hex42-driver
poetry run sods bootstrap hex43-compiler --output /tmp/hex43-compiler
poetry run sods bootstrap hex43 --source /tmp/unions.sods --output /tmp/unions.hex11
poetry run sods bootstrap hex43-driver --output /tmp/hex43-driver
poetry run sods bootstrap hex44-compiler --output /tmp/hex44-compiler
poetry run sods bootstrap hex44 --source /tmp/bitwise.sods --output /tmp/bitwise.hex11
poetry run sods bootstrap hex44-driver --output /tmp/hex44-driver
poetry run sods bootstrap hex45-compiler --output /tmp/hex45-compiler
poetry run sods bootstrap hex45 --source /tmp/goto.sods --output /tmp/goto.hex11
poetry run sods bootstrap hex45-driver --output /tmp/hex45-driver
poetry run sods bootstrap hex46-compiler --output /tmp/hex46-compiler
poetry run sods bootstrap hex46 --source /tmp/pointers.sods --output /tmp/pointers.hex11
poetry run sods bootstrap hex46-driver --output /tmp/hex46-driver
poetry run sods bootstrap hex47-compiler --output /tmp/hex47-compiler
poetry run sods bootstrap hex47 --source /tmp/sized.sods --output /tmp/sized.hex11
poetry run sods bootstrap hex47-driver --output /tmp/hex47-driver
poetry run sods bootstrap hex48-compiler --output /tmp/hex48-compiler
poetry run sods bootstrap hex48 --source /tmp/globals.sods --output /tmp/globals.hex11
poetry run sods bootstrap hex48-driver --output /tmp/hex48-driver
poetry run sods bootstrap hex49-compiler --output /tmp/hex49-compiler
poetry run sods bootstrap hex49 --source /tmp/arrays.sods --output /tmp/arrays.hex11
poetry run sods bootstrap hex49-driver --output /tmp/hex49-driver
poetry run sods bootstrap hex50-compiler --output /tmp/hex50-compiler
poetry run sods bootstrap hex50 --source /tmp/matrix.sods --output /tmp/matrix.hex11
poetry run sods bootstrap hex50-driver --output /tmp/hex50-driver
poetry run sods bootstrap hex51-compiler --output /tmp/hex51-compiler
poetry run sods bootstrap hex51 --source /tmp/pointers.sods --output /tmp/pointers.hex11
poetry run sods bootstrap hex51-driver --output /tmp/hex51-driver
poetry run sods bootstrap hex52-compiler --output /tmp/hex52-compiler
poetry run sods bootstrap hex52 --source /tmp/variadic.sods --output /tmp/variadic.hex11
poetry run sods bootstrap hex52-driver --output /tmp/hex52-driver
poetry run sods bootstrap hex30-compiler --output /tmp/hex30-compiler
poetry run sods bootstrap hex30 --source /tmp/functions.sods --output /tmp/functions.hex11

poetry run sods store --store-dir /tmp/sods-store --db /tmp/sods.db \
  add ./some-directory
poetry run sods store --store-dir /tmp/sods-store --db /tmp/sods.db verify

poetry run sods drv show ./some.drv
poetry run sods drv path ./some.drv
poetry run sods build ./some.drv
poetry run sods build hello
poetry run sods build --check hello

poetry run sods install hello
poetry run sods install --substitute-url file:///tmp/cache --allow-unsigned hello
poetry run sods list-generations
poetry run sods roll-back
poetry run sods delete-generations --keep 2
poetry run sods gc
poetry run sods shell
poetry run sods repl

poetry run sods daemon          # leave running in one shell
poetry run sods build --daemon-socket ~/.local/var/sods/daemon-socket/socket hello
poetry run sods copy --from-socket ~/.local/var/sods/daemon-socket/socket /sods/store/PATH
poetry run sods build --builder-command "ssh host sods builder --stdio" hello
poetry run sods copy --from-command "ssh host sods builder --stdio" /sods/store/PATH
poetry run sods system build ./system.py
```

`docs` live at the repository root: `DESIGN.md`, `ROADMAP.md`, `MEMORY.md`.

## License

SODS is free software: you can redistribute it and/or modify it under the terms
of the GNU General Public License as published by the Free Software Foundation,
either version 3 of the License, or (at your option) any later version. See
`LICENSE`.
