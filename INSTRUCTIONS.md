# Install Netplan GUI 1.4.0

These instructions target Ubuntu 26.04 with Netplan, Python 3.14, Node.js 22.24 or later, npm, PM2, and [uv](https://docs.astral.sh/uv/getting-started/installation/). Install the tools on the host and make sure the account running the commands below can find them. Apache, PHP and Gunicorn are no longer required.

Use a machine with local console access. Back up the Netplan files before editing them. The API manages `eth0`, `eth1`, `br0` and `wlp1s0`. Saving replaces the selected interface definition, including any custom options on that interface. Bridge mode also configures both Ethernet members. Switching to standalone Ethernet removes `br0`. YAML comments and formatting may change.

## Upgrade from 1.3

1. Back up your old installation, including any custom Netplan path. Stop and unregister the old PM2 entries for `netplan-gui` and `netplan-gui-rest` before registering the new ones. Check the PM2 account and boot configuration so the old API cannot restart.
2. Move legacy files and logs out of the Apache document root. Old logs may contain credentials. Restrict access and rotate exposed passwords. Review your YAML against a trusted backup if the old install granted write access to all users.
3. Install into a fresh directory. Do not reuse a copied Python environment. The API now requires authentication, POST for state changes, and a separate Apply action.

## Prepare the host

The commands below use a root shell for system configuration and the privileged API. Only install a trusted release. Use a system-installed or root-owned copy of uv and Node.js.

```sh
sudo -i
apt update
apt install netplan.io iproute2 python3.14 unzip openssl
npm install -g pm2
install -d -m 700 /etc/netplan-gui /var/log/netplan-gui
chown root:root /etc/netplan
chmod 755 /etc/netplan
find /etc/netplan -maxdepth 1 -type f -name '*.yaml' -exec chown root:root {} + -exec chmod 600 {} +
```

Create the administrator password once. Store it in a password manager. To rotate it, replace the contents of the same private file with a new random password.

```sh
(umask 077 && set -C && openssl rand -hex 24 > /etc/netplan-gui/password)
cat /etc/netplan-gui/password
```

## Install and start

Extract the contents of the release ZIP directly into a fresh `/opt/netplan-gui` directory. Adjust the archive path below. Verify that `server.js` is in that directory.

```sh
install -d -m 755 /opt/netplan-gui
cd /opt/netplan-gui
unzip /path/to/netplan-gui.zip
chown -R root:root /opt/netplan-gui
chmod -R go-w /opt/netplan-gui
npm install --omit=dev --ignore-scripts express@5.3.0 compression@1.8.2
cd assets/rest
uv sync --locked --no-dev
```

Check that `/etc/netplan/01-network-manager-all.yaml` exists and contains a valid `network` mapping. For a different existing YAML file under `/etc/netplan`, export `NETPLAN_FILE` with its absolute path before starting the API. Keep one API worker per host.

```sh
pm2 start pm2.json
cd /opt/netplan-gui
pm2 start pm2.json
pm2 ls
pm2 save
pm2 startup systemd
```

Follow any startup instructions printed by PM2. Both processes should be online. Keep application files and the Python environment writable only by the administrator.

## Connect and save

Open <http://127.0.0.1:3000> and sign in as `admin` with the generated password. For remote administration, forward the port from your workstation and open the same URL there.

```sh
ssh -N -L 3000:127.0.0.1:3000 user@device
```

Both services bind to loopback. Keep ports 3000 and 8080 private. Use the SSH tunnel for remote access because HTTP Basic credentials require a protected transport. Close the browser session when finished.

- **Submit** validates the candidate with Netplan and saves it to disk. A reboot can activate saved settings.
- **Apply saved settings** runs `netplan apply` for the whole host after confirmation. This can drop your connection. There is no automatic rollback. For remote changes, keep console access available and consider using `netplan try` from the console instead.
- Leave the password blank to keep the stored credentials for the same Wi-Fi SSID. For a new SSID, enter its password or explicitly select **Open network**.
- Use **Logs** or `pm2 logs` for diagnostics. The authenticated log view shows up to 64 KiB per application log. If the API fails to start, check the virtual environment, the file paths, and `/var/log/netplan-gui`. Use `ip link` to check interface names and MAC addresses.
