"""Local administration API. Run a single worker to serialize Netplan updates."""

import logging
import os
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path

import yaml
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette.middleware.trustedhost import TrustedHostMiddleware

import models

NETPLAN = Path(os.getenv("NETPLAN_FILE", "/etc/netplan/01-network-manager-all.yaml"))
PASSWORD = Path(os.getenv("NETPLAN_PASSWORD_FILE", "/etc/netplan-gui/password"))
LOG_DIR = Path("/var/log/netplan-gui")
LOG_NAME = "netplan-gui-rest.log"
LOG_BACKUPS = 3
logger = logging.getLogger("netplan_gui.rest")
logger.setLevel(logging.INFO)
logger.propagate = False
SYSTEM_ROOT = Path("/")
LOCK = threading.Lock()
basic = HTTPBasic(realm="Netplan GUI")


class PrivateRotatingHandler(RotatingFileHandler):
    def _open(self):
        # Apply private permissions on every new file, including after rollover.
        def opener(path, flags):
            return os.open(path, flags | os.O_NOFOLLOW, 0o600)

        return open(self.baseFilename, self.mode, encoding=self.encoding, opener=opener)


def file_handler(directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    return PrivateRotatingHandler(
        directory / LOG_NAME, maxBytes=20 * 1024 * 1024,
        backupCount=LOG_BACKUPS, encoding="utf-8"
    )


@asynccontextmanager
async def lifespan(app):
    try:
        handler = file_handler(LOG_DIR)
    except PermissionError:
        if os.geteuid() == 0:
            raise
        handler = file_handler(Path.home() / ".local/state/netplan-gui")
    app.state.log_dir = Path(handler.baseFilename).parent
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    try:
        logger.info("Netplan GUI API started")
        yield
    finally:
        logger.info("Netplan GUI API stopped")
        logger.removeHandler(handler)
        handler.close()


def authorize(request: Request, credentials: HTTPBasicCredentials = Depends(basic)):
    try:
        if PASSWORD.stat().st_mode & 0o077:
            raise HTTPException(503, "Restrict the administrator password file to mode 600.")
        password = PASSWORD.read_bytes().strip()
    except OSError:
        raise HTTPException(503, "Configure the administrator password first.") from None
    if not password or credentials.username != "admin" or not secrets.compare_digest(
        credentials.password.encode(), password
    ):
        raise HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": 'Basic realm="Netplan GUI"'})
    # Cross-origin forms cannot supply this header. No cross-origin preflight is allowed.
    if request.method == "POST" and request.headers.get("X-Netplan-GUI") != "1":
        raise HTTPException(403, "Missing request header")


app = FastAPI(dependencies=[Depends(authorize)], openapi_url=None, lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.middleware("http")
async def log_request(request: Request, call_next):
    # Log only known route names, never raw URLs, credentials or request bodies.
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = getattr(request.scope.get("route"), "path", "<unknown>")
        level = logging.ERROR if status >= 500 else logging.WARNING if status >= 400 else logging.INFO
        logger.log(level, "%s %s %d", request.method, route, status)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Validation errors can contain the submitted Wi-Fi password.
    return JSONResponse({"detail": "Invalid request fields."}, status_code=422)


def read_config():
    if NETPLAN.suffix != ".yaml" or NETPLAN.is_symlink():
        raise HTTPException(500, "Select a regular Netplan .yaml file.")
    try:
        config = yaml.safe_load(NETPLAN.read_bytes())
    except (OSError, yaml.YAMLError):
        raise HTTPException(500, "Cannot read Netplan YAML. Check the file and permissions.") from None
    if not isinstance(config, dict) or not isinstance(config.get("network"), dict):
        raise HTTPException(422, "Missing Netplan network configuration.")
    return config


def run_netplan(*args):
    try:
        subprocess.run(["netplan", *args], check=True, timeout=45, capture_output=True)
    except subprocess.CalledProcessError:
        if args[0] == "generate":
            raise HTTPException(422, "Netplan rejected the configuration. No changes saved.") from None
        raise HTTPException(500, "Netplan apply failed. Check connectivity and the saved configuration.") from None
    except (OSError, subprocess.TimeoutExpired):
        raise HTTPException(500, "Netplan could not finish. Check the host before retrying.") from None


def update_config(edit):
    with LOCK:
        config = read_config()
        edit(config["network"])
        content = yaml.safe_dump(config, allow_unicode=True, sort_keys=False)
        # Validate the merged configuration without generating live renderer files.
        with tempfile.TemporaryDirectory() as temp:
            for directory in ("lib/netplan", "etc/netplan", "run/netplan"):
                target = Path(temp) / directory
                target.mkdir(parents=True)
                for source in (SYSTEM_ROOT / directory).glob("*.yaml"):
                    if source != NETPLAN:
                        shutil.copyfile(source, target / source.name)
                        (target / source.name).chmod(0o600)
            if (Path(temp) / "run/netplan" / NETPLAN.name).exists():
                raise HTTPException(409, "A runtime Netplan file overrides this configuration.")
            candidate = Path(temp) / "etc/netplan" / NETPLAN.name
            candidate.write_text(content)
            candidate.chmod(0o600)
            run_netplan("generate", "--root-dir", temp)

        # Same-filesystem rename keeps the previous file intact on write failure.
        with tempfile.NamedTemporaryFile(dir=NETPLAN.parent, delete=False) as output:
            pending = Path(output.name)
            try:
                output.write(content.encode())
                output.flush()
                os.fsync(output.fileno())
                os.replace(pending, NETPLAN)
            finally:
                pending.unlink(missing_ok=True)
    return {"response": "OK"}


@app.post("/apply")
def apply():
    with LOCK:
        run_netplan("apply")
    return {"response": "OK"}


@app.get("/get_interfaces")
def get_interfaces():
    network = read_config()["network"]
    wifi = network.get("wifis", {}).get("wlp1s0", {})
    result = {"wifi_ssid": next(iter(wifi.get("access-points", {})), "")}
    for name, section in (("eth0", "ethernets"), ("eth1", "ethernets"), ("br0", "bridges"), ("wifi", "wifis")):
        nic = wifi if name == "wifi" else network.get(section, {}).get(name, {})
        result[name + "_addresses"] = nic.get("addresses", [])
        result[name + "_nameservers"] = nic.get("nameservers", {}).get("addresses", [])
        result[name + "_gateway"] = next(
            (r.get("via", "") for r in nic.get("routes", []) if r.get("to") in ("default", "0.0.0.0/0")), ""
        )
        if section == "ethernets":
            result[name + "_mac"] = nic.get("match", {}).get("macaddress", "")
            result[name + "_dhcp"] = nic.get("dhcp4", False)
    return result


def addressing(data):
    if not data.addresses:
        raise HTTPException(422, "A static address is required.")
    settings = {"addresses": data.addresses}
    if data.gateway:
        settings["routes"] = [{"to": "default", "via": data.gateway}]
    if data.nameservers:
        settings["nameservers"] = {"addresses": data.nameservers}
    return settings


def ethernet(name, mac, dhcp=False):
    return {"match": {"macaddress": mac}, "set-name": name, "dhcp4": dhcp, "dhcp6": False}


def remove_device(network, section, name):
    devices = network.get(section, {})
    if name in devices:
        del devices[name]
        if not devices:
            del network[section]


@app.post("/submitBridge")
def submit_bridge(data: models.SubmitBridge):
    def edit(network):
        network.setdefault("bridges", {})["br0"] = {
            "interfaces": ["eth0", "eth1"], **addressing(data)
        }
        ports = network.setdefault("ethernets", {})
        ports["eth0"] = ethernet("eth0", data.mac1)
        ports["eth1"] = ethernet("eth1", data.mac2)

    return update_config(edit)


def submit_ethernet(name, data):
    def edit(network):
        if data.deleteEth:
            remove_device(network, "ethernets", name)
            return
        remove_device(network, "bridges", "br0")
        port = ethernet(name, data.mac, data.dhcp)
        if not data.dhcp:
            port.update(addressing(data))
        network.setdefault("ethernets", {})[name] = port

    return update_config(edit)


@app.post("/submitEth1")
def submit_eth1(data: models.SubmitEth):
    return submit_ethernet("eth0", data)


@app.post("/submitEth2")
def submit_eth2(data: models.SubmitEth):
    return submit_ethernet("eth1", data)


@app.post("/submitWiFi")
def submit_wifi(data: models.SubmitWiFi):
    def edit(network):
        if data.deleteWiFi:
            remove_device(network, "wifis", "wlp1s0")
            return
        if not data.ssid:
            raise HTTPException(422, "An SSID is required.")
        devices = network.setdefault("wifis", {})
        previous = devices.get("wlp1s0", {}).get("access-points", {})
        access = previous.get(data.ssid) or {}
        if data.openNetwork:
            access = {}
        elif data.ssidPassword:
            access = {"password": data.ssidPassword}
        elif data.ssid not in previous:
            raise HTTPException(422, "Enter a password or select Open network.")
        devices["wlp1s0"] = {
            "dhcp4": False, "dhcp6": False, **addressing(data),
            "access-points": {data.ssid: access},
        }

    return update_config(edit)


def logs():
    directory = app.state.log_dir
    paths = sorted(directory.glob("netplan-gui*.log"))
    paths.extend(directory / f"{LOG_NAME}.{n}" for n in range(1, LOG_BACKUPS + 1))
    return [p for p in paths if not p.is_symlink() and p.is_file()]


@app.get("/logs", response_class=PlainTextResponse)
def view_logs():
    parts = []
    for path in logs():
        with path.open("rb") as stream:
            stream.seek(max(0, path.stat().st_size - 65536))
            parts.append(path.name + "\n" + stream.read(65536).decode(errors="replace"))
    return "\n".join(parts) or "No logs yet."


@app.post("/clear_all_log_files")
def clear_logs():
    for path in logs():
        path.write_bytes(b"")
    return {"response": "OK"}


@app.post("/change_log_file_perm")
def secure_logs():
    for path in logs():
        path.chmod(0o600)
    return {"response": "OK"}


def power(command):
    time.sleep(3)
    subprocess.run(["systemctl", command], check=True)


@app.post("/reboot_station")
def reboot_station():
    threading.Thread(target=power, args=("reboot",)).start()
    return {"response": "OK"}


@app.post("/shutdown_station")
def shutdown_station():
    threading.Thread(target=power, args=("poweroff",)).start()
    return {"response": "OK"}


@app.get("/get_ip_a")
def get_ip_a():
    return {"response": subprocess.check_output(["ip", "a"], text=True)}


def ethernet_status(index):
    devices = SYSTEM_ROOT / "sys/class/net"
    expected = f"eth{index}"
    port = devices / expected
    try:
        if not port.exists():
            # Reserve any ports already renamed by Netplan. Use predictable
            # Linux Ethernet names for the other slots, excluding Wi-Fi.
            slot = 1 if index == 1 and not (devices / "eth0").exists() else 0
            candidates = sorted(
                path for path in devices.glob("en*")
                if (path / "device").exists() and not (path / "wireless").exists()
                and (path / "type").read_text().strip() == "1"
            )
            if slot >= len(candidates):
                return {"response": f"Ethernet {index + 1}: no wired interface detected."}
            port = candidates[slot]
        state = (port / "operstate").read_text().strip()
    except FileNotFoundError:
        return {"response": f"Ethernet {index + 1}: interface unavailable."}
    except OSError as error:
        logger.error("Cannot read %s status: %s", expected, error)
        raise HTTPException(503, "Cannot read Ethernet status.") from None
    return {"response": f"{port.name}: {state}"}


@app.get("/get_eth0_status")
def get_eth0_status():
    return ethernet_status(0)


@app.get("/get_eth1_status")
def get_eth1_status():
    return ethernet_status(1)
