# Netplan GUI API

Run `uv sync --locked --no-dev` in this directory before starting PM2. The API uses a single Uvicorn worker and a process-local lock to serialize saves and applies. Keep one instance per host.

The default configuration is `/etc/netplan/01-network-manager-all.yaml`. Override it with `NETPLAN_FILE` to select another existing YAML file in `/etc/netplan`. The administrator password file defaults to `/etc/netplan-gui/password` and can be overridden with `NETPLAN_PASSWORD_FILE`.

The GUI forwards `/api/` to the loopback API. All requests require HTTP Basic authentication as `admin`. Mutating operations require POST and the `X-Netplan-GUI: 1` header. Connect from the LAN through the HTTPS GUI on port 3000. Keep Uvicorn on 127.0.0.1:8080.
