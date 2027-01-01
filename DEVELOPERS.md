# Developing Netplan GUI

Use Node.js 22.24 or 26, npm, Python 3.14, uv and Chrome.

1. Run `npm ci` from the repository root.
2. Activate your Telerik license with `npx kendo-ui-license activate`. Keep license files outside the repository. To refresh a license, install `@progress/kendo-cli` and run `kendo license refresh` as your regular user.
3. Run `uv sync --locked --project src/assets/rest` to create the development environment.

## Local development

Use a disposable Ubuntu VM for integration work. The API can modify host networking and power state. Run `npm start` locally. Angular proxies `/api` to the loopback API on port 8080. Do not expose the development server.

For UI work, use an unprivileged API process with an existing test YAML and a private password file outside the checkout. Set both paths before starting it. Sign in as `admin`. The Apply and power commands target the host even with a test file, so use the automated tests for those operations.

```sh
cd src/assets/rest
export NETPLAN_FILE=/absolute/path/to/test.yaml
export NETPLAN_PASSWORD_FILE=/absolute/path/to/private-password
.venv/bin/python -m uvicorn rest:app --host 127.0.0.1 --port 8080 --reload
```

## Verify from the repository root

```sh
npm run lint
npm test -- --watch=false --browsers=ChromeHeadless --reporters=progress
npm run e2e
src/assets/rest/.venv/bin/python -m unittest discover -s test -p test_rest.py
npm run build
```

Playwright starts a separate server on port 44273. Set `E2E_PORT` to choose another port. The API tests use temporary YAML, mock Apply and run isolated generation when Netplan is installed.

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
