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
```

Check `command -v uv` in this root shell. A development install under your regular user's home directory is private to that account. If root lacks its own installation, Ubuntu systems with Snap can install [astral-uv](https://snapcraft.io/astral-uv) system-wide. Skip this command if a system or root-owned copy is already available.

```sh
snap install astral-uv --classic
```

Verify that root can run `uv` before continuing. If Snap installed it but the shell cannot find it, run `export PATH="$PATH:/snap/bin"` in this shell.

```sh
uv --version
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

## Configure LAN access

The web server listens on all IPv4 interfaces. Before starting it, restrict inbound TCP port 3000 to trusted management clients using the host or network firewall. Keep port 8080 private. For example, with an active default-deny UFW firewall, replace the example subnet in `ufw allow from 192.168.4.0/24 to any port 3000 proto tcp` with your management subnet. Check for existing broader rules.

Use a certificate trusted by the client computers with the device's stable DNS name or LAN IP in its subject alternative names. Install the PEM certificate chain at `/etc/netplan-gui/server.crt` and its private key at `/etc/netplan-gui/server.key` with mode 600 on the key. To use different paths, set `NETPLAN_TLS_CERT` and `NETPLAN_TLS_KEY` before starting the GUI. The server requires both files.

For a small private LAN without a certificate authority, create a self-signed certificate once on the device. Replace the example IP with the address shown by `ip -4 -brief address`. These commands create new files, so skip them if you already installed a certificate.

```sh
LAN_IP=192.168.4.40
(umask 077 && openssl req -x509 -newkey rsa:3072 -noenc -days 365 \
  -subj "/CN=$LAN_IP" -addext "subjectAltName=IP:$LAN_IP,IP:127.0.0.1,DNS:localhost" \
  -addext "basicConstraints=critical,CA:FALSE" \
  -keyout /etc/netplan-gui/server.key -out /etc/netplan-gui/server.crt)
openssl x509 -in /etc/netplan-gui/server.crt -noout -fingerprint -sha256
```

Verify the fingerprint through a trusted channel before trusting the public certificate on each client. Keep the key on the device. Renew the certificate before expiry or if the address changes, then restart the GUI with `pm2 restart netplan-gui` and update client trust.

## Install and start

Extract the contents of the release ZIP directly into a fresh `/opt/netplan-gui` directory. Adjust the archive path below. Verify that `server.js` is in that directory.

```sh
install -d -m 755 /opt/netplan-gui
cd /opt/netplan-gui
unzip /path/to/netplan-gui-1.4.0.zip
chown -R root:root /opt/netplan-gui
chmod -R go-w /opt/netplan-gui
npm install --omit=dev --ignore-scripts express@5.3.0 compression@1.8.2 express-rate-limit@8.7.6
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

From a computer on the management LAN, open `https://<device-ip>:3000` (for example, `https://192.168.4.40:3000`) or use the DNS name on the certificate. Verify the certificate before signing in as `admin` with the generated password. The GUI forwards `/api/` to FastAPI on the device at `127.0.0.1:8080`. Close the browser session when finished.

To view the current `admin` password, run this command as root on the device hosting Netplan GUI. It displays the password in plain text.

```sh
cat /etc/netplan-gui/password
```

- The HTTPS server allows 120 requests per client IP per minute across pages, assets and API calls. If you receive HTTP 429, wait for the number of seconds in the `Retry-After` header before retrying.
- **Submit** validates the candidate with Netplan and saves it to disk. A reboot can activate saved settings.
- **Apply saved settings** runs `netplan apply` for the whole host after confirmation. This can drop your connection. There is no automatic rollback. For remote changes, keep console access available and consider using `netplan try` from the console instead.
- Leave the password blank to keep the stored credentials for the same Wi-Fi SSID. For a new SSID, enter its password or explicitly select **Open network**.
- Use **Logs** or `pm2 logs` for diagnostics. The API writes `/var/log/netplan-gui/netplan-gui-rest.log` and keeps three 20 MiB backups. The authenticated log view shows the last 64 KiB of each log, including backups. **Clear All Log Files** clears backups too.
- If the API fails to start, check the virtual environment, the file paths, and `/var/log/netplan-gui`. Use `ip link` to check interface names and MAC addresses.
