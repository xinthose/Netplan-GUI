const { test } = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync, spawn } = require("node:child_process");
const { once } = require("node:events");
const fs = require("node:fs");
const http = require("node:http");
const https = require("node:https");
const os = require("node:os");
const path = require("node:path");

test("HTTPS GUI serves the bundle and proxies authenticated API requests", { timeout: 15000 }, async t => {
  const host = process.env.TEST_GUI_IP || "127.0.0.1";
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), "netplan-gui-"));
  t.after(() => fs.rmSync(temp, { recursive: true, force: true }));
  const key = path.join(temp, "key.pem");
  const cert = path.join(temp, "cert.pem");
  execFileSync("openssl", ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
    "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost,IP:" + host,
    "-keyout", key, "-out", cert], { stdio: "ignore" });

  const api = http.createServer((req, res) => {
    if (!req.headers.authorization) {
      res.writeHead(401, { "WWW-Authenticate": "Basic" }).end();
    } else {
      res.end(JSON.stringify([req.headers.host, req.url, req.headers.authorization]));
    }
  });
  api.listen(0, "127.0.0.1");
  await once(api, "listening");
  t.after(() => api.close());
  const gui = spawn(process.execPath, ["dist/netplan-gui/browser/server.js"], {
    env: { ...process.env, NETPLAN_TLS_KEY: key, NETPLAN_TLS_CERT: cert,
      API_PORT: String(api.address().port), PORT: "0" },
    stdio: ["ignore", "pipe", "inherit"]
  });
  t.after(() => gui.kill());
  const [line] = await once(gui.stdout, "data");
  const port = Number(line.toString().trim().split(" ").pop());
  const ca = fs.readFileSync(cert);
  function get(path, headers = {}) {
    return new Promise((resolve, reject) => {
      https.get({ host, port, ca, path, headers, servername: headers.host ? "localhost" : undefined }, res => {
        let body = "";
        res.on("data", chunk => body += chunk);
        res.on("end", () => resolve({ status: res.statusCode, headers: res.headers, body }));
      }).on("error", reject);
    });
  }
  assert.equal((await get("/")).status, 200);
  assert.equal((await get("/", { host: "unknown.invalid" })).status, 403);
  assert.equal((await get("/assets/rest/rest.py")).status, 404);
  const challenge = await get("/api/get_interfaces");
  assert.equal(challenge.status, 401);
  assert.equal(challenge.headers["www-authenticate"], "Basic");
  const authorization = "Basic dGVzdA==";
  const response = await get("/api/get_interfaces", { authorization });
  assert.deepEqual(JSON.parse(response.body), ["127.0.0.1:" + api.address().port, "/get_interfaces", authorization]);

  await t.test("limits static files, pages and API requests together", async () => {
    assert.equal(response.headers["ratelimit-limit"], "120");
    const remaining = Number(response.headers["ratelimit-remaining"]);
    assert.equal(remaining, 116);
    for (let i = 0; i < remaining; i++) {
      assert.equal((await get("/favicon.ico")).status, 200);
    }
    for (const route of ["/favicon.ico", "/network", "/api/get_interfaces"]) {
      const blocked = await get(route);
      assert.equal(blocked.status, 429);
      assert.ok(Number(blocked.headers["retry-after"]) > 0);
    }
  });
});
