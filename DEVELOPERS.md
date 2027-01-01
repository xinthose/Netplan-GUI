# Notes for Developers

## Set up the app

- Use Node.js 26 and run `npm ci` from the repository root.
- Get Telerik license
  - `npm i -g @progress/kendo-cli@latest`
  - run this command as non root: `kendo license refresh`
  - run this command in project root: `npx kendo-ui-license activate`
- `npm i` // install all required npm packages

## Bench Testing

### app

- `npm start`

### REST

- install regular packages mentioned in `INSTRUCTIONS.md`
- `cd src/assets/rest`
- `sudo .venv/bin/python -m uvicorn rest:app --reload --host 0.0.0.0 --port 8080`

## Build Release

- `npm run build`
- zip the files inside this folder: `dist/netplan-gui/browser` and name it `netplan-gui`
- upload `netplan-gui.zip` as a new release in project [releases](https://github.com/xinthose/Netplan-GUI/releases) along with the file `3rdpartylicenses.txt`

## Package Documentation

- [Kendo UI for Angular](https://www.telerik.com/kendo-angular-ui/components/)
- [Bootstrap](https://getbootstrap.com)
- [FastAPI](https://fastapi.tiangolo.com/)
