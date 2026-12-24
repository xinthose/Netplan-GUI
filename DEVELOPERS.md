# Notes for Developers

## Set up the app

- Use Node.js 26 and run `npm ci` from the repository root.
- Keep your Telerik key in `%APPDATA%\Telerik\telerik-license.txt` on Windows or `~/.telerik/telerik-license.txt` on Linux and macOS. Run `npx kendo-ui-license activate` after renewing the key or if npm skips the licensing install script.
- Install Google Chrome for the Karma and Playwright tests.

## Bench Testing

### app

- `npm start`
- `npm run lint`
- `npm test -- --watch=false --browsers=ChromeHeadless`
- `npm run e2e` starts its own local server on port 4200.

### REST

- install regular packages mentioned in `INSTRUCTIONS.md`
- `pip install "uvicorn[standard]"`
- `cd src/assets/rest`
- `sudo uvicorn rest:app --reload --host 0.0.0.0 --port 8080`

## Build Release

- `npm run build`
- zip the files inside this folder: `dist/netplan-gui/browser` and name it `netplan-gui`
- upload `netplan-gui.zip` as a new release in project [releases](https://github.com/xinthose/Netplan-GUI/releases) along with the file `3rdpartylicenses.txt`

## Update Packages

- Check `npm outdated --include=dev` and the [Angular compatibility table](https://angular.dev/reference/versions).
- Use `npm run ng -- update @angular/core @angular/cli` for Angular migrations.
- Angular 22 requires TypeScript 6.0.x. Check peer dependencies before upgrading TypeScript.

## Package Documentation

- [Kendo UI for Angular](https://www.telerik.com/kendo-angular-ui/components/)
- [Bootstrap](https://getbootstrap.com)
- [FastAPI](https://fastapi.tiangolo.com/)
