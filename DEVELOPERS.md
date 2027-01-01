# Developing Netplan GUI

Use Node.js 22.24 or 26, npm, Python 3.14, uv and Chrome.

1. Run `npm ci` from the repository root.
2. Activate your Telerik license with `npx kendo-ui-license activate`. Keep license files outside the repository. To refresh a license, install `@progress/kendo-cli` and run `kendo license refresh` as your regular user.
3. Run `uv sync --locked --project src/assets/rest` to create the development environment.

## Local development

Use a disposable Ubuntu VM for integration work. The API can modify host networking and power state. Run `npm start` from the repository root on a trusted development LAN. Angular serves HTTPS on all IPv4 interfaces and proxies `/api` to the loopback API on port 8080. Open `https://<device-ip>:4200` from another computer. Find the address with `ip -4 -brief address`. Restrict TCP port 4200 to trusted testers. For local-only development use `npm start -- --host 127.0.0.1`.

Angular generates a temporary development certificate by default. For trusted access, run `npm start -- --ssl-cert /path/to/dev.crt --ssl-key /path/to/dev.key` with a certificate covering the LAN address. Use separate development credentials and keys. For deployment use the [production HTTPS server](INSTRUCTIONS.md#configure-lan-access).

For UI work, use an unprivileged API process with an existing test YAML and a private password file outside the checkout. Set both paths before starting it. Sign in as `admin`. The Apply and power commands target the host even with a test file, so use the automated tests for those operations.

```sh
cd src/assets/rest
export NETPLAN_FILE=/absolute/path/to/test.yaml
export NETPLAN_PASSWORD_FILE=/absolute/path/to/private-password
.venv/bin/python -m uvicorn rest:app --host 127.0.0.1 --port 8080 --reload
```

Uvicorn writes API events to `/var/log/netplan-gui/netplan-gui-rest.log`. If your development user lacks permission, the API automatically uses `~/.local/state/netplan-gui/netplan-gui-rest.log`. The Logs button reads the active directory in either case.

## Verify from the repository root

```sh
npm run lint
npm test -- --watch=false --browsers=ChromeHeadless --reporters=progress
npm run e2e
src/assets/rest/.venv/bin/python -m unittest discover -s test -p test_rest.py
npm run build
node --test test/server.test.cjs
```

The HTTPS test requires OpenSSL and serves the built bundle on a temporary port with a mock API. Set `TEST_GUI_IP` to a local LAN IPv4 address to test that interface. Playwright starts a separate server on port 44273. Set `E2E_PORT` to choose another port. The API tests use temporary YAML, mock Apply and run isolated generation when Netplan is installed.

## Package a release

Check the version in package.json, pyproject.toml, uv.lock and CHANGELOG.md. Run the checks above on a clean checkout. Zip the contents of `dist/netplan-gui/browser` including hidden files, before installing any server dependencies into the build. Verify that the archive contains `assets/rest/uv.lock` and excludes virtual environments, bytecode, passwords and licenses used for activation.

```sh
(cd dist/netplan-gui/browser && zip -r ../netplan-gui.zip .)
```

Verify a fresh installation following [the installation instructions](INSTRUCTIONS.md). Publish the ZIP and `dist/netplan-gui/3rdpartylicenses.txt` together.

## References

- [Kendo UI for Angular](https://www.telerik.com/kendo-angular-ui/components/)
- [Bootstrap](https://getbootstrap.com)
- [FastAPI](https://fastapi.tiangolo.com/)
