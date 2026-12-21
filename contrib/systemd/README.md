# systemd units

## System daemon

For a canonical `/sods/store` installation shared by a `sods` group:

```sh
sudo groupadd --system sods
sudo useradd --system --no-create-home --shell /usr/sbin/nologin sods || true
sudo install -d -o sods -g sods /sods/store /sods/state
sudo cp contrib/systemd/sods-daemon.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sods-daemon
```

The example runs the daemon as root so it can drop privileges for builds with
`--build-user NAME:UID:GID`. If you do not configure build users, edit
`User=sods` into the unit and remove `--socket-group`, `--socket-mode`,
`--allow-group`, and the root-only build options.

Clients connect with `sods --daemon ...` (or `--daemon-socket
/run/sods/daemon.sock`). Add clients' groups with `--allow-group` and grant
garbage collection with `--admin-group`; see `sods daemon --help`.

## Per-user daemon

For a rootless installation initialized with `sods init --rootless`:

```sh
install -D -m 0644 contrib/systemd/sods-daemon.user.service \
  ~/.config/systemd/user/sods-daemon.service
systemctl --user daemon-reload
systemctl --user enable --now sods-daemon
```

The user unit uses the configured store and state paths and the default
per-user socket.
