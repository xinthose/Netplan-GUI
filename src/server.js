"use strict";
const express = require("express");
const { rateLimit } = require("express-rate-limit");
const http = require("node:http");
const https = require("node:https");
const { readFileSync } = require("node:fs");
const { X509Certificate } = require("node:crypto");
const { isIP } = require("node:net");
const app = express();
const tls = {
  key: readFileSync(process.env.NETPLAN_TLS_KEY || "/etc/netplan-gui/server.key"),
  cert: readFileSync(process.env.NETPLAN_TLS_CERT || "/etc/netplan-gui/server.crt")
};
const certificate = new X509Certificate(tls.cert);
const port = process.env.PORT || 3000;

app.use((req, res, next) => {
  // Accept the interface receiving this request or a DNS name on our certificate.
  const host = req.hostname;
  if (!host || (isIP(host) ? host !== req.socket.localAddress : !certificate.checkHost(host))) {
    return res.sendStatus(403);
  }
  res.set("X-Frame-Options", "DENY");
  res.set("X-Content-Type-Options", "nosniff");
  res.set("Cache-Control", "no-store");
  next();
});

// Share a per-client budget across the GUI, static files and API proxy.
app.use(rateLimit({
  windowMs: 60_000,
  limit: 120,
  standardHeaders: "draft-6",
  legacyHeaders: false
}));

// Keep the API on the same origin and forward only the headers it needs.
app.use("/api", (req, res) => {
  const headers = {};
  for (const name of ["authorization", "content-type", "x-netplan-gui"]) {
    if (req.headers[name]) headers[name] = req.headers[name];
  }
  const upstream = http.request({
    hostname: "127.0.0.1", port: process.env.API_PORT || 8080, path: req.url, method: req.method, headers
  }, response => {
    res.status(response.statusCode);
    for (const name of ["content-type", "www-authenticate"]) {
      if (response.headers[name]) res.set(name, response.headers[name]);
    }
    response.pipe(res);
  });
  upstream.on("error", () => {
    if (!res.headersSent) res.status(502).json({ detail: "Netplan API unavailable." });
    else res.destroy();
  });
  req.pipe(upstream);
});

app.use(require("compression")());
// Only publish the browser bundle. The API, PM2 and Node files share its directory.
app.get(/^\/(?:[\w.-]+\.(?:js|css|ico)|(?:assets|media)\/[\w.-]+\.(?:svg|png|ttf|woff2?))$/, (req, res) => {
  if (req.path === "/server.js") return res.sendStatus(404);
  res.sendFile(req.path.slice(1), { root: __dirname });
});
app.get(["/", "/index.html", "/network", "/commands"], (req, res) => {
  res.sendFile("index.html", { root: __dirname });
});
const server = https.createServer(tls, app);
server.listen(port, "0.0.0.0", () => {
  console.log("Netplan GUI listening over HTTPS on port " + server.address().port);
});
