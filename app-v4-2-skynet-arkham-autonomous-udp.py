# -*- coding: utf-8 -*-
"""
SKYNET_ARKHAM // v4.2-AUTONOMOUS-UDP-BRIDGE (IA Autonoma Infinita + Logs UDP Reais)
Nota tecnica: Arquitetura de telemetria, orquestracao UDP/JSON, motor autonomo de
conselhos taticos infinitos, auto-avaliacao de aceitacao/recusa e HUD com logs ao vivo.
Nao realiza injecao em memoria de processo protegido nem bypass de anti-cheat/DRM.
"""
import os
import sys
import time
import json
import socket
import base64
import random
import hashlib
import threading
from collections import deque
from datetime import datetime, timezone
from flask import Flask, jsonify, request, make_response, redirect

app = Flask(__name__)

VERSION_TAG = "v4.2-AUTONOMOUS-UDP-BRIDGE"
UDP_SCHEMA_VERSION = "skynet.arkham.udp.v4.2"

def _env_int(name, default, min_val=None, max_val=None):
    raw = os.environ.get(name, "")
    try:
        val = int(str(raw).strip())
    except Exception:
        val = int(default)
    if min_val is not None and val < min_val:
        val = min_val
    if max_val is not None and val > max_val:
        val = max_val
    return val

def _env_float(name, default, min_val=None, max_val=None):
    raw = os.environ.get(name, "")
    try:
        val = float(str(raw).strip())
    except Exception:
        val = float(default)
    if min_val is not None and val < min_val:
        val = min_val
    if max_val is not None and val > max_val:
        val = max_val
    return val

SETORES_GOTHAM = [
    "Bleake Island - Docas",
    "Bleake Island - GCPD Perimetro",
    "Miagani Island - Chinatown",
    "Miagani Island - Grand Avenue",
    "Founders' Island - Zona Industrial",
    "Founders' Island - Otisburg",
    "Panessa Studios - Ala A",
    "ACE Chemicals - Setor de Refino",
]

UNIDADES_MILICIA = [
    "Tanque Cobra #04", "Tanque Rattler #12", "Drone Diamondback #07",
    "Esquadrao Sniper Alfa", "Tropa de Choque Delta", "Medico de Combate #02",
    "Helicoptero de Ataque Viper-1", "Unidade de Guerra Eletronica",
]

TACTICAL_VERBS = [
    "Reposicionar", "Convergir", "Isolar", "Saturar", "Dispersar",
    "Camuflar", "Ancorar", "Contornar", "Suprimir", "Drenar",
    "Escalonar", "Interceptar", "Bloquear", "Desviar", "Sincronizar",
]

TACTICAL_OBJECTS = [
    "linhas de visada em telhados", "corredores de blindados", "frequencias de radar",
    "rotas de extracao do GCPD", "celulas de energia EMP", "torres de retransmissao",
    "setores de recarga do Batmovel", "zonas mortas de sniper", "campos minados leves",
    "canais de telemetria da Milicia", "pontos de elevacao de gancho", "perimetros de dutos",
]

DOCTRINES = [
    "com retardo escalonado de 1.2s", "sob cobertura de fumaca termica",
    "mantendo angulo de 45 graus", "com troca de lideranca de pelotao",
    "sem expor o nucleo de comando", "em formacao escalonada dupla",
    "com pulso de verificacao UDP", "priorizando contencao de flanco",
]

EVENT_TYPES = [
    "ARKHAM_PURSUIT", "PREDATOR_SCAN", "BATMOBILE_LOCK",
    "DRONE_SWARM_ALERT", "PERIMETER_BREACH", "HOOK_INTERCEPT",
]

class AutonomousAdviceAI:
    """
    Motor de IA autonoma com geracao combinatoria infinita (nunca repete em sequencia),
    pontuacao heuristica de risco/confianca e decisao adaptativa ACEITO vs RECUSADO
    para o Cavaleiro de Arkham.
    """
    def __init__(self):
        self.lock = threading.RLock()
        self.generation = 0
        self.accepted_count = 0
        self.rejected_count = 0
        self.recent_hashes = deque(maxlen=4096)
        self.unit_acceptance_ema = {u: 0.55 for u in UNIDADES_MILICIA}
        self.sector_threat_ema = {s: 0.50 for s in SETORES_GOTHAM}
        self.rng = random.Random(int(time.time() * 1000) ^ os.getpid())

    def _synthesize_unique_advice(self, sector, unit, event_type, gen_id):
        for salt in range(32):
            v = self.rng.choice(TACTICAL_VERBS)
            obj = self.rng.choice(TACTICAL_OBJECTS)
            doc = self.rng.choice(DOCTRINES)
            code = hashlib.blake2b(f"{gen_id}:{salt}:{sector}:{unit}:{event_type}".encode("utf-8"), digest_size=3).hexdigest().upper()
            advice = f"[{code}] {v} {obj} em {sector} {doc} (alvo: {unit})."
            h = hashlib.sha1(advice.encode("utf-8")).hexdigest()[:16]
            if h not in self.recent_hashes:
                self.recent_hashes.append(h)
                return advice, h
        return f"[GEN-{gen_id}] Manobra adaptativa em {sector}.", hashlib.sha1(str(gen_id).encode()).hexdigest()[:16]

    def generate_autonomous_decision(self):
        with self.lock:
            self.generation += 1
            gen_id = self.generation
            sector = self.rng.choice(SETORES_GOTHAM)
            unit = self.rng.choice(UNIDADES_MILICIA)
            event_type = self.rng.choice(EVENT_TYPES)
            advice, advice_hash = self._synthesize_unique_advice(sector, unit, event_type, gen_id)

            threat_pressure = self.sector_threat_ema.get(sector, 0.5)
            unit_affinity = self.unit_acceptance_ema.get(unit, 0.55)
            novelty_bonus = 0.08 if (gen_id % 5 != 0) else -0.06
            raw_score = 0.45 * unit_affinity + 0.35 * (1.0 - abs(threat_pressure - 0.6)) + 0.20 * self.rng.random() + novelty_bonus
            confidence = round(max(0.32, min(0.99, raw_score)), 3)

            accept_prob = max(0.18, min(0.86, 0.35 * confidence + 0.45 * unit_affinity + 0.15 * self.rng.random()))
            accepted = self.rng.random() < accept_prob
            status = "ACEITO" if accepted else "RECUSADO"

            if accepted:
                self.accepted_count += 1
                self.unit_acceptance_ema[unit] = round(0.85 * unit_affinity + 0.15 * 1.0, 4)
                self.sector_threat_ema[sector] = round(0.88 * threat_pressure + 0.12 * 0.4, 4)
                reason = "Janela tatica validada; sincronizacao de perimetro confirmada."
            else:
                self.rejected_count += 1
                self.unit_acceptance_ema[unit] = round(0.85 * unit_affinity + 0.15 * 0.0, 4)
                self.sector_threat_ema[sector] = round(0.88 * threat_pressure + 0.12 * 0.85, 4)
                reason = "Cavaleiro de Arkham desviou do vetor previsto; IA recalibrando pesos."

            headline = (
                f"IA DEU CONSELHO PRO CAVALEIRO DE ARKHAM -> {status}"
                if accepted else
                f"IA DEU CONSELHO PRO CAVALEIRO DE ARKHAM FOI {status}"
            )
            return {
                "generation": gen_id,
                "sector": sector,
                "unit": unit,
                "event_type": event_type,
                "advice": advice,
                "advice_hash": advice_hash,
                "confidence": confidence,
                "status": status,
                "reason": reason,
                "headline": headline,
            }

    def stats(self):
        with self.lock:
            total = self.accepted_count + self.rejected_count
            rate = round((self.accepted_count / total) * 100.0, 2) if total else 0.0
            return {
                "generation": self.generation,
                "accepted": self.accepted_count,
                "rejected": self.rejected_count,
                "acceptance_rate_pct": rate,
                "unique_window": len(self.recent_hashes),
            }

class TelemetryBridgeEngine:
    def __init__(self, target_host="127.0.0.1", target_port=49152):
        self.target_host = target_host
        self.target_port = int(target_port)
        self.lock = threading.RLock()
        self.seq = 0
        self.retry_queue = deque(maxlen=500)
        self.history = deque(maxlen=1500)
        self.auto_logs = deque(maxlen=1000)

    def build_packet(self, event_type, sector, unit, advice, status="ACEITO", confidence=0.9, extra=None):
        with self.lock:
            self.seq += 1
            pkt = {
                "schema": UDP_SCHEMA_VERSION,
                "seq": self.seq,
                "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "routing": {"host": self.target_host, "port": self.target_port, "transport": "UDP"},
                "tactical": {
                    "event_type": event_type,
                    "sector": sector,
                    "unit": unit,
                    "advice": advice,
                    "status": status,
                    "confidence": round(max(0.0, min(1.0, float(confidence))), 3),
                },
            }
            if extra:
                pkt["ai_meta"] = extra
            raw = json.dumps(pkt, ensure_ascii=False).encode("utf-8")
            pkt["sha1_12"] = hashlib.sha1(raw).hexdigest()[:12]
            self.history.appendleft(pkt)
            return pkt, raw

ENABLE_UDP_RX = (os.environ.get("ENABLE_UDP_RX", "1") or "1").strip() == "1"
UDP_RX_HOST = (os.environ.get("ARKHAM_UDP_RX_HOST", "0.0.0.0") or "0.0.0.0").strip()
UDP_RX_PORT = _env_int("ARKHAM_UDP_RX_PORT", _env_int("ARKHAM_TARGET_PORT", 49152, 1, 65535), 1, 65535)
UDP_RX_MAX_BUFFER = _env_int("ARKHAM_UDP_RX_MAX_BUFFER", 500, 10, 5000)
UDP_AUTO_RETRY_INTERVAL = max(0.5, _env_float("ARKHAM_UDP_RETRY_SEC", 2.5, 0.5, 60.0))
AUTONOMOUS_AI_ENABLED = (os.environ.get("ARKHAM_AUTONOMOUS_AI", "1") or "1").strip() == "1"
AUTONOMOUS_INTERVAL_SEC = _env_float("ARKHAM_AUTONOMOUS_INTERVAL_SEC", 1.8, 0.25, 30.0)
ENABLE_UDP_DISPATCH_DEFAULT = (os.environ.get("ENABLE_UDP_DISPATCH", "1") or "1").strip() == "1"

class AutonomousUDPBridgeEngine(TelemetryBridgeEngine):
    def __init__(self, target_host="127.0.0.1", target_port=49152, rx_host="0.0.0.0", rx_port=49152):
        super().__init__(target_host=target_host, target_port=target_port)
        self.rx_host = rx_host
        self.rx_port = int(rx_port)
        self.rx_buffer = deque(maxlen=UDP_RX_MAX_BUFFER)
        self.ai_brain = AutonomousAdviceAI()
        self.autonomous_enabled = AUTONOMOUS_AI_ENABLED
        self.autonomous_interval = AUTONOMOUS_INTERVAL_SEC
        self.udp_tx_enabled = ENABLE_UDP_DISPATCH_DEFAULT
        self.rx_stats = {
            "enabled": ENABLE_UDP_RX,
            "bound": False,
            "bind_host": rx_host,
            "bind_port": int(rx_port),
            "packets_rx": 0,
            "bytes_rx": 0,
            "json_valid": 0,
            "json_invalid": 0,
            "last_rx_utc": None,
            "last_peer": None,
            "last_error": None,
        }
        self.tx_stats = {
            "packets_tx": 0,
            "bytes_tx": 0,
            "retries_flushed": 0,
            "autonomous_ticks": 0,
            "last_tx_utc": None,
            "last_error": None,
        }
        self._stop_event = threading.Event()
        self._rx_thread = None
        self._retry_thread = None
        self._ai_thread = None

    def dispatch_udp(self, pkt, raw_bytes, enable_udp=False, broadcast=False):
        if not enable_udp:
            return {"sent": False, "mode": "DRY_RUN_BUFFER", "sha1_12": pkt["sha1_12"]}
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.4)
                if broadcast:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                sent_bytes = s.sendto(raw_bytes, (self.target_host, self.target_port))
            with self.lock:
                self.tx_stats["packets_tx"] += 1
                self.tx_stats["bytes_tx"] += int(sent_bytes)
                self.tx_stats["last_tx_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                self.tx_stats["last_error"] = None
            return {
                "sent": True,
                "mode": "UDP_BROADCAST_OK" if broadcast else "UDP_OK",
                "bytes": int(sent_bytes),
                "target": f"{self.target_host}:{self.target_port}",
                "sha1_12": pkt["sha1_12"],
            }
        except Exception as exc:
            with self.lock:
                self.retry_queue.append({"pkt": pkt, "raw_b64": base64.b64encode(raw_bytes).decode("ascii"), "error": str(exc)})
                self.tx_stats["last_error"] = str(exc)
            return {"sent": False, "mode": "RETRY_QUEUED", "error": str(exc)}

    def flush_retry_queue(self, max_items=50):
        flushed = 0
        with self.lock:
            items = [self.retry_queue.popleft() for _ in range(min(max_items, len(self.retry_queue)))]
        for item in items:
            raw = base64.b64decode(item["raw_b64"]) if item.get("raw_b64") else json.dumps(item["pkt"], ensure_ascii=False).encode("utf-8")
            res = self.dispatch_udp(item["pkt"], raw, enable_udp=True)
            if res.get("sent"):
                flushed += 1
            else:
                break
        with self.lock:
            self.tx_stats["retries_flushed"] += flushed
        return flushed

    def run_autonomous_tick(self):
        decision = self.ai_brain.generate_autonomous_decision()
        pkt, raw = self.build_packet(
            event_type=decision["event_type"],
            sector=decision["sector"],
            unit=decision["unit"],
            advice=decision["advice"],
            status=decision["status"],
            confidence=decision["confidence"],
            extra={
                "autonomous": True,
                "generation": decision["generation"],
                "advice_hash": decision["advice_hash"],
                "reason": decision["reason"],
            },
        )
        res = self.dispatch_udp(pkt, raw, enable_udp=self.udp_tx_enabled, broadcast=False)
        log_entry = {
            "seq": pkt["seq"],
            "ts_utc": pkt["ts_utc"],
            "status": decision["status"],
            "headline": decision["headline"],
            "sector": decision["sector"],
            "unit": decision["unit"],
            "advice": decision["advice"],
            "confidence": decision["confidence"],
            "udp_mode": res.get("mode"),
            "udp_sent": bool(res.get("sent")),
            "target": f"{self.target_host}:{self.target_port}",
            "sha1_12": pkt["sha1_12"],
        }
        with self.lock:
            self.tx_stats["autonomous_ticks"] += 1
            self.auto_logs.appendleft(log_entry)
        return log_entry

    def _rx_loop(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.settimeout(0.5)
        try:
            sock.bind((self.rx_host, self.rx_port))
            with self.lock:
                self.rx_stats["bound"] = True
                self.rx_stats["last_error"] = None
        except Exception as exc:
            with self.lock:
                self.rx_stats["bound"] = False
                self.rx_stats["last_error"] = str(exc)
            return
        try:
            while not self._stop_event.is_set():
                try:
                    data, addr = sock.recvfrom(65535)
                except socket.timeout:
                    continue
                except Exception as exc:
                    with self.lock:
                        self.rx_stats["last_error"] = str(exc)
                    continue
                now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                decoded = data.decode("utf-8", errors="replace")
                parsed = None
                is_json = False
                try:
                    parsed = json.loads(decoded)
                    is_json = isinstance(parsed, dict)
                except Exception:
                    is_json = False
                entry = {
                    "ts_utc": now_utc,
                    "peer": f"{addr[0]}:{addr[1]}",
                    "bytes": len(data),
                    "is_json": is_json,
                    "payload": parsed if is_json else decoded[:2048],
                    "sha1_12": hashlib.sha1(data).hexdigest()[:12],
                }
                with self.lock:
                    self.rx_stats["packets_rx"] += 1
                    self.rx_stats["bytes_rx"] += len(data)
                    self.rx_stats["last_rx_utc"] = now_utc
                    self.rx_stats["last_peer"] = entry["peer"]
                    if is_json:
                        self.rx_stats["json_valid"] += 1
                    else:
                        self.rx_stats["json_invalid"] += 1
                    self.rx_buffer.appendleft(entry)
        finally:
            try:
                sock.close()
            except Exception:
                pass
            with self.lock:
                self.rx_stats["bound"] = False

    def _retry_loop(self):
        while not self._stop_event.wait(UDP_AUTO_RETRY_INTERVAL):
            if len(self.retry_queue) > 0:
                self.flush_retry_queue(max_items=25)

    def _autonomous_ai_loop(self):
        while not self._stop_event.is_set():
            if self.autonomous_enabled:
                try:
                    self.run_autonomous_tick()
                except Exception as exc:
                    with self.lock:
                        self.tx_stats["last_error"] = str(exc)
            interval = max(0.25, float(self.autonomous_interval))
            self._stop_event.wait(interval)

    def start_daemons(self):
        if ENABLE_UDP_RX and (self._rx_thread is None or not self._rx_thread.is_alive()):
            self._stop_event.clear()
            self._rx_thread = threading.Thread(target=self._rx_loop, name="skynet-udp-rx", daemon=True)
            self._rx_thread.start()
        if self._retry_thread is None or not self._retry_thread.is_alive():
            self._retry_thread = threading.Thread(target=self._retry_loop, name="skynet-udp-retry", daemon=True)
            self._retry_thread.start()
        if self._ai_thread is None or not self._ai_thread.is_alive():
            self._ai_thread = threading.Thread(target=self._autonomous_ai_loop, name="skynet-ai-autonomous", daemon=True)
            self._ai_thread.start()

BRIDGE_ENGINE = AutonomousUDPBridgeEngine(
    target_host=(os.environ.get("ARKHAM_TARGET_HOST", "127.0.0.1") or "127.0.0.1").strip(),
    target_port=_env_int("ARKHAM_TARGET_PORT", 49152, 1, 65535),
    rx_host=UDP_RX_HOST,
    rx_port=UDP_RX_PORT,
)
BRIDGE_ENGINE.start_daemons()

KNOWN_ROUTES = [
    "/", "/index", "/index.html", "/hud", "/dashboard", "/app",
    "/health", "/healthz", "/ready", "/live", "/ping", "/status",
    "/metrics", "/prometheus", "/routes", "/__routes", "/favicon.ico",
    "/robots.txt", "/api/bridge/status", "/api/bridge/rx",
    "/api/bridge/logs", "/api/bridge/autonomous/control",
    "/api/bridge/dispatch", "/api/bridge/retry/flush",
    "/api/bridge/catalog", "/api/bridge/history", "/api/bridge/sectors",
    "/api/bridge/units", "/api/bridge/config",
]

HUD_HTML = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SKYNET_ARKHAM // v4.2-AUTONOMOUS-UDP</title>
<style>
  body{margin:0;background:#070b12;color:#dbeafe;font-family:monospace}
  header{padding:16px 22px;border-bottom:1px solid #1e293b;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}
  .pill{padding:4px 10px;border-radius:999px;background:#0f2942;color:#38bdf8;border:1px solid #0284c7;font-size:12px}
  main{padding:20px;max-width:1180px;margin:0 auto;display:grid;gap:14px}
  .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}
  .card{background:#0d1522;border:1px solid #1e293b;border-radius:10px;padding:14px}
  button{background:#0284c7;color:#fff;border:0;padding:8px 13px;border-radius:7px;cursor:pointer;font-family:monospace;font-weight:700;margin-right:6px}
  button.alt{background:#1e293b;border:1px solid #334155}
  .log-box{background:#05080f;border:1px solid #1e293b;padding:12px;border-radius:8px;max-height:420px;overflow:auto;font-size:12px;line-height:1.5}
  .aceito{color:#4ade80}
  .recusado{color:#f87171}
  pre{background:#05080f;border:1px solid #1e293b;padding:12px;border-radius:8px;overflow:auto;font-size:11px;max-height:220px}
</style>
</head>
<body>
<header>
  <div><strong>SKYNET_ARKHAM</strong> // IA AUTONOMA INFINITA + UDP REAL</div>
  <span class="pill" id="aiState">AUTO: ATIVO</span>
</header>
<main>
  <div class="grid">
    <div class="card"><div>Geracoes IA</div><h2 id="gen">0</h2></div>
    <div class="card"><div>Aceitos</div><h2 id="acc" class="aceito">0</h2></div>
    <div class="card"><div>Recusados</div><h2 id="rej" class="recusado">0</h2></div>
    <div class="card"><div>TX UDP</div><h2 id="tx">0</h2></div>
    <div class="card"><div>RX UDP</div><h2 id="rx">0</h2></div>
  </div>
  <div class="card">
    <button onclick="toggleAuto()">Pausar/Retomar IA</button>
    <button class="alt" onclick="toggleUdp()">Toggle UDP TX</button>
    <button class="alt" onclick="setIntervalSpeed(0.6)">Turbo (0.6s)</button>
    <button class="alt" onclick="setIntervalSpeed(1.8)">Normal (1.8s)</button>
    <div style="margin-top:10px;color:#94a3b8;font-size:12px">Logs autonomos ao vivo (zero cliques necessarios):</div>
    <div id="logs" class="log-box">Aguardando telemetria autonoma...</div>
  </div>
  <div class="card">
    <pre id="out">Carregando status...</pre>
  </div>
</main>
<script>
let autoEnabled = true;
let udpEnabled = true;
async function refreshAll(){
  const [stRes, lgRes] = await Promise.all([fetch('/api/bridge/status'), fetch('/api/bridge/logs?limit=40')]);
  const st = await stRes.json();
  const lg = await lgRes.json();
  autoEnabled = !!st.autonomous_enabled;
  udpEnabled = !!st.udp_tx_enabled;
  document.getElementById('aiState').textContent = `AUTO: ${autoEnabled ? 'ATIVO' : 'PAUSADO'} | UDP: ${udpEnabled ? 'ON' : 'OFF'}`;
  document.getElementById('gen').textContent = st.ai?.generation ?? 0;
  document.getElementById('acc').textContent = st.ai?.accepted ?? 0;
  document.getElementById('rej').textContent = st.ai?.rejected ?? 0;
  document.getElementById('tx').textContent = st.tx?.packets_tx ?? 0;
  document.getElementById('rx').textContent = st.rx?.packets_rx ?? 0;
  document.getElementById('out').textContent = JSON.stringify(st, null, 2);
  const items = lg.logs || [];
  document.getElementById('logs').innerHTML = items.map(x => {
    const cls = x.status === 'ACEITO' ? 'aceito' : 'recusado';
    return `<div>[${x.ts_utc}] <strong class="${cls}">${x.headline}</strong> | ${x.sector} | ${x.unit} | conf=${x.confidence} | UDP=${x.udp_mode} | ${x.advice}</div>`;
  }).join('') || 'Sem logs ainda.';
}
async function toggleAuto(){
  await fetch('/api/bridge/autonomous/control', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled:!autoEnabled})});
  refreshAll();
}
async function toggleUdp(){
  await fetch('/api/bridge/autonomous/control', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({udp_tx_enabled:!udpEnabled})});
  refreshAll();
}
async function setIntervalSpeed(sec){
  await fetch('/api/bridge/autonomous/control', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({interval_sec:sec,enabled:true})});
  refreshAll();
}
refreshAll();
setInterval(refreshAll, 1200);
</script>
</body>
</html>"""

def _build_not_found_shield_payload(path, method):
    return {
        "ok": True,
        "shielded_404": True,
        "http_status_requested": 404,
        "version": VERSION_TAG,
        "path": path,
        "method": method,
        "canonical_routes": KNOWN_ROUTES,
        "seq": BRIDGE_ENGINE.seq,
    }

@app.before_request
def _normalize_path_and_headers():
    raw_path = request.path or "/"
    if "//" in raw_path:
        clean = "/" + "/".join(p for p in raw_path.split("/") if p)
        if request.method in ("GET", "HEAD") and clean != raw_path:
            qs = request.query_string.decode("utf-8", errors="ignore")
            return redirect(f"{clean}?{qs}" if qs else clean, code=307)

@app.after_request
def _inject_shield_headers(response):
    response.headers["X-Skynet-Bridge-Version"] = VERSION_TAG
    response.headers["X-Skynet-404-Shield"] = "ACTIVE"
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,PATCH,DELETE,OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization,X-Requested-With"
    return response

@app.route("/", methods=["GET", "HEAD", "OPTIONS"])
@app.route("/index", methods=["GET", "HEAD", "OPTIONS"])
@app.route("/index.html", methods=["GET", "HEAD", "OPTIONS"])
@app.route("/hud", methods=["GET", "HEAD", "OPTIONS"])
@app.route("/dashboard", methods=["GET", "HEAD", "OPTIONS"])
@app.route("/app", methods=["GET", "HEAD", "OPTIONS"])
def index_hud():
    if request.method == "OPTIONS":
        return ("", 204)
    if request.args.get("format") == "json" or "application/json" in (request.headers.get("Accept") or ""):
        return jsonify({"ok": True, "version": VERSION_TAG, "routes": KNOWN_ROUTES})
    return make_response(HUD_HTML, 200)

@app.route("/favicon.ico", methods=["GET", "HEAD"])
def favicon():
    return ("", 204)

@app.route("/robots.txt", methods=["GET", "HEAD"])
def robots_txt():
    body = "User-agent: *\nAllow: /\n"
    return make_response(body, 200, {"Content-Type": "text/plain; charset=utf-8"})

@app.route("/routes", methods=["GET", "HEAD"])
@app.route("/__routes", methods=["GET", "HEAD"])
def list_routes():
    rules = sorted({str(r.rule) for r in app.url_map.iter_rules()})
    return jsonify({"ok": True, "version": VERSION_TAG, "count": len(rules), "routes": rules})

@app.route("/metrics", methods=["GET", "HEAD"])
@app.route("/prometheus", methods=["GET", "HEAD"])
def prometheus_metrics():
    ai_st = BRIDGE_ENGINE.ai_brain.stats()
    lines = [
        "# HELP skynet_bridge_seq Total packets built",
        "# TYPE skynet_bridge_seq counter",
        f"skynet_bridge_seq {BRIDGE_ENGINE.seq}",
        f"skynet_ai_generations {ai_st['generation']}",
        f"skynet_ai_accepted {ai_st['accepted']}",
        f"skynet_ai_rejected {ai_st['rejected']}",
        f"skynet_bridge_rx_packets {BRIDGE_ENGINE.rx_stats['packets_rx']}",
        f"skynet_bridge_tx_packets {BRIDGE_ENGINE.tx_stats['packets_tx']}",
    ]
    return make_response("\n".join(lines) + "\n", 200, {"Content-Type": "text/plain; version=0.0.4; charset=utf-8"})

@app.route("/api/bridge/logs", methods=["GET", "HEAD", "OPTIONS"])
def bridge_logs():
    if request.method == "OPTIONS":
        return ("", 204)
    limit = min(500, max(1, request.args.get("limit", 100, type=int) or 100))
    with BRIDGE_ENGINE.lock:
        logs = list(BRIDGE_ENGINE.auto_logs)[:limit]
    return jsonify({"ok": True, "count": len(logs), "logs": logs})

@app.route("/api/bridge/autonomous/control", methods=["GET", "POST", "OPTIONS"])
def bridge_autonomous_control():
    if request.method == "OPTIONS":
        return ("", 204)
    data = request.get_json(silent=True) or {}
    if "enabled" in data:
        BRIDGE_ENGINE.autonomous_enabled = bool(data["enabled"])
    if "udp_tx_enabled" in data:
        BRIDGE_ENGINE.udp_tx_enabled = bool(data["udp_tx_enabled"])
    if "interval_sec" in data:
        try:
            BRIDGE_ENGINE.autonomous_interval = max(0.25, min(30.0, float(data["interval_sec"])))
        except Exception:
            pass
    return jsonify({
        "ok": True,
        "autonomous_enabled": BRIDGE_ENGINE.autonomous_enabled,
        "udp_tx_enabled": BRIDGE_ENGINE.udp_tx_enabled,
        "interval_sec": BRIDGE_ENGINE.autonomous_interval,
    })

@app.route("/api/bridge/rx", methods=["GET", "HEAD", "OPTIONS"])
def bridge_rx():
    if request.method == "OPTIONS":
        return ("", 204)
    limit = min(500, max(1, request.args.get("limit", 50, type=int) or 50))
    with BRIDGE_ENGINE.lock:
        items = list(BRIDGE_ENGINE.rx_buffer)[:limit]
        stats = dict(BRIDGE_ENGINE.rx_stats)
        tx_stats = dict(BRIDGE_ENGINE.tx_stats)
    return jsonify({"ok": True, "rx_stats": stats, "tx_stats": tx_stats, "count": len(items), "packets": items})

@app.route("/api/bridge/retry/flush", methods=["GET", "POST", "OPTIONS"])
def bridge_retry_flush():
    if request.method == "OPTIONS":
        return ("", 204)
    data = request.get_json(silent=True) or {}
    req_max = data.get("max_items", request.args.get("max_items", 50))
    try:
        req_max_int = int(req_max)
    except Exception:
        req_max_int = 50
    max_items = _env_int("MAX_RETRY", req_max_int, 1, 500)
    flushed = BRIDGE_ENGINE.flush_retry_queue(max_items=max_items)
    return jsonify({"ok": True, "flushed": flushed, "retry_pending": len(BRIDGE_ENGINE.retry_queue)})

@app.route("/health", methods=["GET", "HEAD", "OPTIONS"])
@app.route("/healthz", methods=["GET", "HEAD", "OPTIONS"])
@app.route("/ready", methods=["GET", "HEAD", "OPTIONS"])
@app.route("/live", methods=["GET", "HEAD", "OPTIONS"])
@app.route("/ping", methods=["GET", "HEAD", "OPTIONS"])
def health():
    if request.method == "OPTIONS":
        return ("", 204)
    return jsonify({"ok": True, "version": VERSION_TAG, "seq": BRIDGE_ENGINE.seq})

@app.route("/status", methods=["GET", "HEAD", "OPTIONS"])
@app.route("/api/bridge/status", methods=["GET", "HEAD", "OPTIONS"])
def bridge_status():
    if request.method == "OPTIONS":
        return ("", 204)
    return jsonify({
        "ok": True,
        "version": VERSION_TAG,
        "target": f"{BRIDGE_ENGINE.target_host}:{BRIDGE_ENGINE.target_port}",
        "autonomous_enabled": BRIDGE_ENGINE.autonomous_enabled,
        "udp_tx_enabled": BRIDGE_ENGINE.udp_tx_enabled,
        "interval_sec": BRIDGE_ENGINE.autonomous_interval,
        "seq": BRIDGE_ENGINE.seq,
        "retry_pending": len(BRIDGE_ENGINE.retry_queue),
        "catalog_count": len(BRIDGE_AUDIT_CATALOG),
        "ai": BRIDGE_ENGINE.ai_brain.stats(),
        "rx": dict(BRIDGE_ENGINE.rx_stats),
        "tx": dict(BRIDGE_ENGINE.tx_stats),
    })

@app.route("/api/bridge/dispatch", methods=["GET", "POST", "OPTIONS"])
def bridge_dispatch():
    if request.method == "OPTIONS":
        return ("", 204)
    data = request.get_json(silent=True) or {}
    if not data and request.args:
        data = dict(request.args)
    pkt, raw = BRIDGE_ENGINE.build_packet(
        event_type=str(data.get("event_type") or "TANK_LOCK"),
        sector=str(data.get("sector") or SETORES_GOTHAM[0]),
        unit=str(data.get("unit") or UNIDADES_MILICIA[0]),
        advice=str(data.get("advice") or "Reposicionar blindados e manter cobertura."),
        status=str(data.get("status") or "ACEITO"),
        confidence=data.get("confidence", 0.92),
    )
    force_udp = BRIDGE_ENGINE.udp_tx_enabled or bool(data.get("force_udp", False))
    res = BRIDGE_ENGINE.dispatch_udp(pkt, raw, enable_udp=force_udp, broadcast=bool(data.get("broadcast", False)))
    return jsonify({"ok": True, "dispatch": res, "packet": pkt})

@app.route("/api/bridge/history", methods=["GET", "HEAD"])
def bridge_history():
    limit = min(1500, max(1, request.args.get("limit", 100, type=int) or 100))
    with BRIDGE_ENGINE.lock:
        items = list(BRIDGE_ENGINE.history)[:limit]
    return jsonify({"ok": True, "count": len(items), "history": items})

@app.route("/api/bridge/sectors", methods=["GET", "HEAD"])
def bridge_sectors():
    return jsonify({"ok": True, "count": len(SETORES_GOTHAM), "sectors": SETORES_GOTHAM})

@app.route("/api/bridge/units", methods=["GET", "HEAD"])
def bridge_units():
    return jsonify({"ok": True, "count": len(UNIDADES_MILICIA), "units": UNIDADES_MILICIA})

@app.route("/api/bridge/config", methods=["GET", "HEAD"])
def bridge_config():
    return jsonify({
        "ok": True,
        "version": VERSION_TAG,
        "schema": UDP_SCHEMA_VERSION,
        "target_host": BRIDGE_ENGINE.target_host,
        "target_port": BRIDGE_ENGINE.target_port,
        "rx_host": BRIDGE_ENGINE.rx_host,
        "rx_port": BRIDGE_ENGINE.rx_port,
        "enable_udp_rx": ENABLE_UDP_RX,
        "autonomous_enabled": BRIDGE_ENGINE.autonomous_enabled,
        "interval_sec": BRIDGE_ENGINE.autonomous_interval,
        "retry_interval_sec": UDP_AUTO_RETRY_INTERVAL,
    })

@app.route("/api/bridge/catalog", methods=["GET", "HEAD"])
def bridge_catalog():
    offset = max(0, request.args.get("offset", 0, type=int) or 0)
    limit = min(500, max(1, request.args.get("limit", 50, type=int) or 50))
    sector = (request.args.get("sector") or "").strip().lower()
    action = (request.args.get("action") or "").strip().lower()
    rows = BRIDGE_AUDIT_CATALOG
    if sector:
        rows = [r for r in rows if sector in r["sector"].lower()]
    if action:
        rows = [r for r in rows if action in r["action"].lower()]
    sliced = rows[offset:offset + limit]
    return jsonify({"ok": True, "total_filtered": len(rows), "offset": offset, "limit": limit, "items": sliced})

@app.errorhandler(404)
@app.errorhandler(405)
def handle_not_found_shield(exc):
    path = request.path or "/"
    method = request.method or "GET"
    if path.startswith("/api/") or "application/json" in (request.headers.get("Accept") or ""):
        return jsonify(_build_not_found_shield_payload(path, method)), 200
    return make_response(HUD_HTML, 200)

@app.route("/<path:subpath>", methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def catch_all_shield(subpath):
    if request.method == "OPTIONS":
        return ("", 204)
    path = "/" + subpath.lstrip("/")
    if path.startswith("/api/") or "application/json" in (request.headers.get("Accept") or ""):
        return jsonify(_build_not_found_shield_payload(path, request.method)), 200
    return make_response(HUD_HTML, 200)

BRIDGE_AUDIT_CATALOG = [
  {
    "id": "ARK-V4-0001",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 201,
    "retry_backoff_ms": 57,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0001 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0002",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 202,
    "retry_backoff_ms": 64,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0002 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0003",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 203,
    "retry_backoff_ms": 71,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0003 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0004",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 204,
    "retry_backoff_ms": 78,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0004 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0005",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 205,
    "retry_backoff_ms": 85,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0005 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0006",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 206,
    "retry_backoff_ms": 92,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0006 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0007",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 207,
    "retry_backoff_ms": 99,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0007 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0008",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 208,
    "retry_backoff_ms": 106,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0008 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0009",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 209,
    "retry_backoff_ms": 113,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0009 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0010",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 210,
    "retry_backoff_ms": 120,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0010 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0011",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 211,
    "retry_backoff_ms": 127,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0011 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0012",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 212,
    "retry_backoff_ms": 134,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0012 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0013",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 213,
    "retry_backoff_ms": 141,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0013 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0014",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 214,
    "retry_backoff_ms": 148,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0014 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0015",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 215,
    "retry_backoff_ms": 155,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0015 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0016",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 216,
    "retry_backoff_ms": 162,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0016 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0017",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 217,
    "retry_backoff_ms": 169,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0017 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0018",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 218,
    "retry_backoff_ms": 176,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0018 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0019",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 219,
    "retry_backoff_ms": 183,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0019 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0020",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 220,
    "retry_backoff_ms": 190,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0020 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0021",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 221,
    "retry_backoff_ms": 197,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0021 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0022",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 222,
    "retry_backoff_ms": 204,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0022 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0023",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 223,
    "retry_backoff_ms": 211,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0023 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0024",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 224,
    "retry_backoff_ms": 218,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0024 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0025",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 225,
    "retry_backoff_ms": 225,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0025 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0026",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 226,
    "retry_backoff_ms": 232,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0026 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0027",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 227,
    "retry_backoff_ms": 239,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0027 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0028",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 228,
    "retry_backoff_ms": 246,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0028 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0029",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 229,
    "retry_backoff_ms": 253,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0029 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0030",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 230,
    "retry_backoff_ms": 260,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0030 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0031",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 231,
    "retry_backoff_ms": 267,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0031 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0032",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 232,
    "retry_backoff_ms": 274,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0032 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0033",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 233,
    "retry_backoff_ms": 281,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0033 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0034",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 234,
    "retry_backoff_ms": 288,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0034 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0035",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 235,
    "retry_backoff_ms": 295,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0035 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0036",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 236,
    "retry_backoff_ms": 302,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0036 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0037",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 237,
    "retry_backoff_ms": 309,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0037 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0038",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 238,
    "retry_backoff_ms": 316,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0038 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0039",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 239,
    "retry_backoff_ms": 323,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0039 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0040",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 240,
    "retry_backoff_ms": 330,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0040 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0041",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 241,
    "retry_backoff_ms": 337,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0041 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0042",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 242,
    "retry_backoff_ms": 344,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0042 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0043",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 243,
    "retry_backoff_ms": 351,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0043 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0044",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 244,
    "retry_backoff_ms": 358,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0044 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0045",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 245,
    "retry_backoff_ms": 365,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0045 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0046",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 246,
    "retry_backoff_ms": 372,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0046 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0047",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 247,
    "retry_backoff_ms": 379,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0047 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0048",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 248,
    "retry_backoff_ms": 386,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0048 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0049",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 249,
    "retry_backoff_ms": 393,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0049 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0050",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 250,
    "retry_backoff_ms": 400,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0050 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0051",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 251,
    "retry_backoff_ms": 407,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0051 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0052",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 252,
    "retry_backoff_ms": 414,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0052 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0053",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 253,
    "retry_backoff_ms": 421,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0053 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0054",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 254,
    "retry_backoff_ms": 428,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0054 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0055",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 255,
    "retry_backoff_ms": 435,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0055 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0056",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 256,
    "retry_backoff_ms": 442,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0056 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0057",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 257,
    "retry_backoff_ms": 449,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0057 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0058",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 258,
    "retry_backoff_ms": 456,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0058 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0059",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 259,
    "retry_backoff_ms": 463,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0059 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0060",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 260,
    "retry_backoff_ms": 470,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0060 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0061",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 261,
    "retry_backoff_ms": 477,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0061 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0062",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 262,
    "retry_backoff_ms": 484,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0062 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0063",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 263,
    "retry_backoff_ms": 491,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0063 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0064",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 264,
    "retry_backoff_ms": 498,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0064 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0065",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 265,
    "retry_backoff_ms": 505,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0065 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0066",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 266,
    "retry_backoff_ms": 512,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0066 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0067",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 267,
    "retry_backoff_ms": 519,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0067 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0068",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 268,
    "retry_backoff_ms": 526,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0068 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0069",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 269,
    "retry_backoff_ms": 533,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0069 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0070",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 270,
    "retry_backoff_ms": 540,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0070 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0071",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 271,
    "retry_backoff_ms": 547,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0071 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0072",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 272,
    "retry_backoff_ms": 554,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0072 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0073",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 273,
    "retry_backoff_ms": 55,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0073 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0074",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 274,
    "retry_backoff_ms": 62,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0074 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0075",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 275,
    "retry_backoff_ms": 69,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0075 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0076",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 276,
    "retry_backoff_ms": 76,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0076 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0077",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 277,
    "retry_backoff_ms": 83,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0077 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0078",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 278,
    "retry_backoff_ms": 90,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0078 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0079",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 279,
    "retry_backoff_ms": 97,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0079 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0080",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 280,
    "retry_backoff_ms": 104,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0080 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0081",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 281,
    "retry_backoff_ms": 111,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0081 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0082",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 282,
    "retry_backoff_ms": 118,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0082 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0083",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 283,
    "retry_backoff_ms": 125,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0083 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0084",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 284,
    "retry_backoff_ms": 132,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0084 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0085",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 285,
    "retry_backoff_ms": 139,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0085 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0086",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 286,
    "retry_backoff_ms": 146,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0086 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0087",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 287,
    "retry_backoff_ms": 153,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0087 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0088",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 288,
    "retry_backoff_ms": 160,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0088 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0089",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 289,
    "retry_backoff_ms": 167,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0089 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0090",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 290,
    "retry_backoff_ms": 174,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0090 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0091",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 291,
    "retry_backoff_ms": 181,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0091 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0092",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 292,
    "retry_backoff_ms": 188,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0092 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0093",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 293,
    "retry_backoff_ms": 195,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0093 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0094",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 294,
    "retry_backoff_ms": 202,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0094 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0095",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 295,
    "retry_backoff_ms": 209,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0095 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0096",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 296,
    "retry_backoff_ms": 216,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0096 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0097",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 297,
    "retry_backoff_ms": 223,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0097 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0098",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 298,
    "retry_backoff_ms": 230,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0098 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0099",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 299,
    "retry_backoff_ms": 237,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0099 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0100",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 300,
    "retry_backoff_ms": 244,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0100 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0101",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 301,
    "retry_backoff_ms": 251,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0101 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0102",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 302,
    "retry_backoff_ms": 258,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0102 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0103",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 303,
    "retry_backoff_ms": 265,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0103 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0104",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 304,
    "retry_backoff_ms": 272,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0104 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0105",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 305,
    "retry_backoff_ms": 279,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0105 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0106",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 306,
    "retry_backoff_ms": 286,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0106 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0107",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 307,
    "retry_backoff_ms": 293,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0107 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0108",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 308,
    "retry_backoff_ms": 300,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0108 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0109",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 309,
    "retry_backoff_ms": 307,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0109 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0110",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 310,
    "retry_backoff_ms": 314,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0110 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0111",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 311,
    "retry_backoff_ms": 321,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0111 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0112",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 312,
    "retry_backoff_ms": 328,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0112 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0113",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 313,
    "retry_backoff_ms": 335,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0113 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0114",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 314,
    "retry_backoff_ms": 342,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0114 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0115",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 315,
    "retry_backoff_ms": 349,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0115 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0116",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 316,
    "retry_backoff_ms": 356,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0116 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0117",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 317,
    "retry_backoff_ms": 363,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0117 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0118",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 318,
    "retry_backoff_ms": 370,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0118 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0119",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 319,
    "retry_backoff_ms": 377,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0119 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0120",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 320,
    "retry_backoff_ms": 384,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0120 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0121",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 321,
    "retry_backoff_ms": 391,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0121 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0122",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 322,
    "retry_backoff_ms": 398,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0122 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0123",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 323,
    "retry_backoff_ms": 405,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0123 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0124",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 324,
    "retry_backoff_ms": 412,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0124 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0125",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 325,
    "retry_backoff_ms": 419,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0125 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0126",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 326,
    "retry_backoff_ms": 426,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0126 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0127",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 327,
    "retry_backoff_ms": 433,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0127 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0128",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 328,
    "retry_backoff_ms": 440,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0128 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0129",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 329,
    "retry_backoff_ms": 447,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0129 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0130",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 330,
    "retry_backoff_ms": 454,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0130 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0131",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 331,
    "retry_backoff_ms": 461,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0131 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0132",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 332,
    "retry_backoff_ms": 468,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0132 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0133",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 333,
    "retry_backoff_ms": 475,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0133 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0134",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 334,
    "retry_backoff_ms": 482,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0134 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0135",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 335,
    "retry_backoff_ms": 489,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0135 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0136",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 336,
    "retry_backoff_ms": 496,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0136 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0137",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 337,
    "retry_backoff_ms": 503,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0137 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0138",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 338,
    "retry_backoff_ms": 510,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0138 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0139",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 339,
    "retry_backoff_ms": 517,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0139 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0140",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 340,
    "retry_backoff_ms": 524,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0140 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0141",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 341,
    "retry_backoff_ms": 531,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0141 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0142",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 342,
    "retry_backoff_ms": 538,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0142 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0143",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 343,
    "retry_backoff_ms": 545,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0143 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0144",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 344,
    "retry_backoff_ms": 552,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0144 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0145",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 345,
    "retry_backoff_ms": 53,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0145 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0146",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 346,
    "retry_backoff_ms": 60,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0146 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0147",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 347,
    "retry_backoff_ms": 67,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0147 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0148",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 348,
    "retry_backoff_ms": 74,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0148 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0149",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 349,
    "retry_backoff_ms": 81,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0149 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0150",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 350,
    "retry_backoff_ms": 88,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0150 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0151",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 351,
    "retry_backoff_ms": 95,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0151 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0152",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 352,
    "retry_backoff_ms": 102,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0152 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0153",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 353,
    "retry_backoff_ms": 109,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0153 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0154",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 354,
    "retry_backoff_ms": 116,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0154 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0155",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 355,
    "retry_backoff_ms": 123,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0155 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0156",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 356,
    "retry_backoff_ms": 130,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0156 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0157",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 357,
    "retry_backoff_ms": 137,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0157 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0158",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 358,
    "retry_backoff_ms": 144,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0158 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0159",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 359,
    "retry_backoff_ms": 151,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0159 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0160",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 360,
    "retry_backoff_ms": 158,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0160 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0161",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 361,
    "retry_backoff_ms": 165,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0161 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0162",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 362,
    "retry_backoff_ms": 172,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0162 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0163",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 363,
    "retry_backoff_ms": 179,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0163 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0164",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 364,
    "retry_backoff_ms": 186,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0164 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0165",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 365,
    "retry_backoff_ms": 193,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0165 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0166",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 366,
    "retry_backoff_ms": 200,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0166 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0167",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 367,
    "retry_backoff_ms": 207,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0167 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0168",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 368,
    "retry_backoff_ms": 214,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0168 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0169",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 369,
    "retry_backoff_ms": 221,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0169 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0170",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 370,
    "retry_backoff_ms": 228,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0170 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0171",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 371,
    "retry_backoff_ms": 235,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0171 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0172",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 372,
    "retry_backoff_ms": 242,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0172 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0173",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 373,
    "retry_backoff_ms": 249,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0173 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0174",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 374,
    "retry_backoff_ms": 256,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0174 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0175",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 375,
    "retry_backoff_ms": 263,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0175 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0176",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 376,
    "retry_backoff_ms": 270,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0176 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0177",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 377,
    "retry_backoff_ms": 277,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0177 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0178",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 378,
    "retry_backoff_ms": 284,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0178 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0179",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 379,
    "retry_backoff_ms": 291,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0179 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0180",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 380,
    "retry_backoff_ms": 298,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0180 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0181",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 381,
    "retry_backoff_ms": 305,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0181 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0182",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 382,
    "retry_backoff_ms": 312,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0182 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0183",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 383,
    "retry_backoff_ms": 319,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0183 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0184",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 384,
    "retry_backoff_ms": 326,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0184 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0185",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 385,
    "retry_backoff_ms": 333,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0185 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0186",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 386,
    "retry_backoff_ms": 340,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0186 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0187",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 387,
    "retry_backoff_ms": 347,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0187 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0188",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 388,
    "retry_backoff_ms": 354,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0188 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0189",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 389,
    "retry_backoff_ms": 361,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0189 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0190",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 390,
    "retry_backoff_ms": 368,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0190 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0191",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 391,
    "retry_backoff_ms": 375,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0191 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0192",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 392,
    "retry_backoff_ms": 382,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0192 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0193",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 393,
    "retry_backoff_ms": 389,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0193 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0194",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 394,
    "retry_backoff_ms": 396,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0194 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0195",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 395,
    "retry_backoff_ms": 403,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0195 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0196",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 396,
    "retry_backoff_ms": 410,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0196 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0197",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 397,
    "retry_backoff_ms": 417,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0197 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0198",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 398,
    "retry_backoff_ms": 424,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0198 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0199",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 399,
    "retry_backoff_ms": 431,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0199 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0200",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 400,
    "retry_backoff_ms": 438,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0200 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0201",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 401,
    "retry_backoff_ms": 445,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0201 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0202",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 402,
    "retry_backoff_ms": 452,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0202 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0203",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 403,
    "retry_backoff_ms": 459,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0203 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0204",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 404,
    "retry_backoff_ms": 466,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0204 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0205",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 200,
    "retry_backoff_ms": 473,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0205 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0206",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 201,
    "retry_backoff_ms": 480,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0206 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0207",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 202,
    "retry_backoff_ms": 487,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0207 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0208",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 203,
    "retry_backoff_ms": 494,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0208 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0209",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 204,
    "retry_backoff_ms": 501,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0209 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0210",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 205,
    "retry_backoff_ms": 508,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0210 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0211",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 206,
    "retry_backoff_ms": 515,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0211 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0212",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 207,
    "retry_backoff_ms": 522,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0212 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0213",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 208,
    "retry_backoff_ms": 529,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0213 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0214",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 209,
    "retry_backoff_ms": 536,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0214 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0215",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 210,
    "retry_backoff_ms": 543,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0215 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0216",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 211,
    "retry_backoff_ms": 550,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0216 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0217",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 212,
    "retry_backoff_ms": 51,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0217 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0218",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 213,
    "retry_backoff_ms": 58,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0218 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0219",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 214,
    "retry_backoff_ms": 65,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0219 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0220",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 215,
    "retry_backoff_ms": 72,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0220 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0221",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 216,
    "retry_backoff_ms": 79,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0221 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0222",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 217,
    "retry_backoff_ms": 86,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0222 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0223",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 218,
    "retry_backoff_ms": 93,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0223 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0224",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 219,
    "retry_backoff_ms": 100,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0224 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0225",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 220,
    "retry_backoff_ms": 107,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0225 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0226",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 221,
    "retry_backoff_ms": 114,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0226 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0227",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 222,
    "retry_backoff_ms": 121,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0227 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0228",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 223,
    "retry_backoff_ms": 128,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0228 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0229",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 224,
    "retry_backoff_ms": 135,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0229 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0230",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 225,
    "retry_backoff_ms": 142,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0230 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0231",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 226,
    "retry_backoff_ms": 149,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0231 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0232",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 227,
    "retry_backoff_ms": 156,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0232 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0233",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 228,
    "retry_backoff_ms": 163,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0233 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0234",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 229,
    "retry_backoff_ms": 170,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0234 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0235",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 230,
    "retry_backoff_ms": 177,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0235 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0236",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 231,
    "retry_backoff_ms": 184,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0236 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0237",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 232,
    "retry_backoff_ms": 191,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0237 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0238",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 233,
    "retry_backoff_ms": 198,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0238 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0239",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 234,
    "retry_backoff_ms": 205,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0239 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0240",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 235,
    "retry_backoff_ms": 212,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0240 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0241",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 236,
    "retry_backoff_ms": 219,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0241 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0242",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 237,
    "retry_backoff_ms": 226,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0242 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0243",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 238,
    "retry_backoff_ms": 233,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0243 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0244",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 239,
    "retry_backoff_ms": 240,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0244 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0245",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 240,
    "retry_backoff_ms": 247,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0245 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0246",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 241,
    "retry_backoff_ms": 254,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0246 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0247",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 242,
    "retry_backoff_ms": 261,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0247 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0248",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 243,
    "retry_backoff_ms": 268,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0248 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0249",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 244,
    "retry_backoff_ms": 275,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0249 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0250",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 245,
    "retry_backoff_ms": 282,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0250 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0251",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 246,
    "retry_backoff_ms": 289,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0251 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0252",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 247,
    "retry_backoff_ms": 296,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0252 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0253",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 248,
    "retry_backoff_ms": 303,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0253 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0254",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 249,
    "retry_backoff_ms": 310,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0254 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0255",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 250,
    "retry_backoff_ms": 317,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0255 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0256",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 251,
    "retry_backoff_ms": 324,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0256 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0257",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 252,
    "retry_backoff_ms": 331,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0257 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0258",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 253,
    "retry_backoff_ms": 338,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0258 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0259",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 254,
    "retry_backoff_ms": 345,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0259 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0260",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 255,
    "retry_backoff_ms": 352,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0260 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0261",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 256,
    "retry_backoff_ms": 359,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0261 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0262",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 257,
    "retry_backoff_ms": 366,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0262 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0263",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 258,
    "retry_backoff_ms": 373,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0263 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0264",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 259,
    "retry_backoff_ms": 380,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0264 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0265",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 260,
    "retry_backoff_ms": 387,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0265 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0266",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 261,
    "retry_backoff_ms": 394,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0266 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0267",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 262,
    "retry_backoff_ms": 401,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0267 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0268",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 263,
    "retry_backoff_ms": 408,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0268 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0269",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 264,
    "retry_backoff_ms": 415,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0269 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0270",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 265,
    "retry_backoff_ms": 422,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0270 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0271",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 266,
    "retry_backoff_ms": 429,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0271 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0272",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 267,
    "retry_backoff_ms": 436,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0272 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0273",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 268,
    "retry_backoff_ms": 443,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0273 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0274",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 269,
    "retry_backoff_ms": 450,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0274 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0275",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 270,
    "retry_backoff_ms": 457,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0275 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0276",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 271,
    "retry_backoff_ms": 464,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0276 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0277",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 272,
    "retry_backoff_ms": 471,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0277 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0278",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 273,
    "retry_backoff_ms": 478,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0278 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0279",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 274,
    "retry_backoff_ms": 485,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0279 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0280",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 275,
    "retry_backoff_ms": 492,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0280 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0281",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 276,
    "retry_backoff_ms": 499,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0281 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0282",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 277,
    "retry_backoff_ms": 506,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0282 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0283",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 278,
    "retry_backoff_ms": 513,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0283 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0284",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 279,
    "retry_backoff_ms": 520,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0284 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0285",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 280,
    "retry_backoff_ms": 527,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0285 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0286",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 281,
    "retry_backoff_ms": 534,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0286 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0287",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 282,
    "retry_backoff_ms": 541,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0287 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0288",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 283,
    "retry_backoff_ms": 548,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0288 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0289",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 284,
    "retry_backoff_ms": 555,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0289 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0290",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 285,
    "retry_backoff_ms": 56,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0290 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0291",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 286,
    "retry_backoff_ms": 63,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0291 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0292",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 287,
    "retry_backoff_ms": 70,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0292 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0293",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 288,
    "retry_backoff_ms": 77,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0293 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0294",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 289,
    "retry_backoff_ms": 84,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0294 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0295",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 290,
    "retry_backoff_ms": 91,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0295 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0296",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 291,
    "retry_backoff_ms": 98,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0296 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0297",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 292,
    "retry_backoff_ms": 105,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0297 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0298",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 293,
    "retry_backoff_ms": 112,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0298 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0299",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 294,
    "retry_backoff_ms": 119,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0299 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0300",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 295,
    "retry_backoff_ms": 126,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0300 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0301",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 296,
    "retry_backoff_ms": 133,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0301 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0302",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 297,
    "retry_backoff_ms": 140,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0302 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0303",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 298,
    "retry_backoff_ms": 147,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0303 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0304",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 299,
    "retry_backoff_ms": 154,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0304 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0305",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 300,
    "retry_backoff_ms": 161,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0305 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0306",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 301,
    "retry_backoff_ms": 168,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0306 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0307",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 302,
    "retry_backoff_ms": 175,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0307 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0308",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 303,
    "retry_backoff_ms": 182,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0308 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0309",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 304,
    "retry_backoff_ms": 189,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0309 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0310",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 305,
    "retry_backoff_ms": 196,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0310 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0311",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 306,
    "retry_backoff_ms": 203,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0311 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0312",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 307,
    "retry_backoff_ms": 210,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0312 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0313",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 308,
    "retry_backoff_ms": 217,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0313 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0314",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 309,
    "retry_backoff_ms": 224,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0314 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0315",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 310,
    "retry_backoff_ms": 231,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0315 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0316",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 311,
    "retry_backoff_ms": 238,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0316 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0317",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 312,
    "retry_backoff_ms": 245,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0317 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0318",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 313,
    "retry_backoff_ms": 252,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0318 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0319",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 314,
    "retry_backoff_ms": 259,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0319 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0320",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 315,
    "retry_backoff_ms": 266,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0320 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0321",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 316,
    "retry_backoff_ms": 273,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0321 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0322",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 317,
    "retry_backoff_ms": 280,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0322 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0323",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 318,
    "retry_backoff_ms": 287,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0323 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0324",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 319,
    "retry_backoff_ms": 294,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0324 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0325",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 320,
    "retry_backoff_ms": 301,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0325 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0326",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 321,
    "retry_backoff_ms": 308,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0326 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0327",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 322,
    "retry_backoff_ms": 315,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0327 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0328",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 323,
    "retry_backoff_ms": 322,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0328 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0329",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 324,
    "retry_backoff_ms": 329,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0329 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0330",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 325,
    "retry_backoff_ms": 336,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0330 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0331",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 326,
    "retry_backoff_ms": 343,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0331 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0332",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 327,
    "retry_backoff_ms": 350,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0332 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0333",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 328,
    "retry_backoff_ms": 357,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0333 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0334",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 329,
    "retry_backoff_ms": 364,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0334 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0335",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 330,
    "retry_backoff_ms": 371,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0335 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0336",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 331,
    "retry_backoff_ms": 378,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0336 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0337",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 332,
    "retry_backoff_ms": 385,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0337 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0338",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 333,
    "retry_backoff_ms": 392,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0338 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0339",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 334,
    "retry_backoff_ms": 399,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0339 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0340",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 335,
    "retry_backoff_ms": 406,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0340 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0341",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 336,
    "retry_backoff_ms": 413,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0341 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0342",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 337,
    "retry_backoff_ms": 420,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0342 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0343",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 338,
    "retry_backoff_ms": 427,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0343 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0344",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 339,
    "retry_backoff_ms": 434,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0344 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0345",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 340,
    "retry_backoff_ms": 441,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0345 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0346",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 341,
    "retry_backoff_ms": 448,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0346 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0347",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 342,
    "retry_backoff_ms": 455,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0347 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0348",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 343,
    "retry_backoff_ms": 462,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0348 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0349",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 344,
    "retry_backoff_ms": 469,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0349 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0350",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 345,
    "retry_backoff_ms": 476,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0350 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0351",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 346,
    "retry_backoff_ms": 483,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0351 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0352",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 347,
    "retry_backoff_ms": 490,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0352 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0353",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 348,
    "retry_backoff_ms": 497,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0353 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0354",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 349,
    "retry_backoff_ms": 504,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0354 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0355",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 350,
    "retry_backoff_ms": 511,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0355 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0356",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 351,
    "retry_backoff_ms": 518,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0356 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0357",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 352,
    "retry_backoff_ms": 525,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0357 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0358",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 353,
    "retry_backoff_ms": 532,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0358 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0359",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 354,
    "retry_backoff_ms": 539,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0359 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0360",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 355,
    "retry_backoff_ms": 546,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0360 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0361",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 356,
    "retry_backoff_ms": 553,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0361 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0362",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 357,
    "retry_backoff_ms": 54,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0362 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0363",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 358,
    "retry_backoff_ms": 61,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0363 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0364",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 359,
    "retry_backoff_ms": 68,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0364 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0365",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 360,
    "retry_backoff_ms": 75,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0365 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0366",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 361,
    "retry_backoff_ms": 82,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0366 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0367",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 362,
    "retry_backoff_ms": 89,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0367 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0368",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 363,
    "retry_backoff_ms": 96,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0368 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0369",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 364,
    "retry_backoff_ms": 103,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0369 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0370",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 365,
    "retry_backoff_ms": 110,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0370 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0371",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 366,
    "retry_backoff_ms": 117,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0371 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0372",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 367,
    "retry_backoff_ms": 124,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0372 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0373",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 368,
    "retry_backoff_ms": 131,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0373 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0374",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 369,
    "retry_backoff_ms": 138,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0374 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0375",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 370,
    "retry_backoff_ms": 145,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0375 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0376",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 371,
    "retry_backoff_ms": 152,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0376 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0377",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 372,
    "retry_backoff_ms": 159,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0377 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0378",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 373,
    "retry_backoff_ms": 166,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0378 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0379",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 374,
    "retry_backoff_ms": 173,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0379 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0380",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 375,
    "retry_backoff_ms": 180,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0380 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0381",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 376,
    "retry_backoff_ms": 187,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0381 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0382",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 377,
    "retry_backoff_ms": 194,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0382 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0383",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 378,
    "retry_backoff_ms": 201,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0383 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0384",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 379,
    "retry_backoff_ms": 208,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0384 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0385",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 380,
    "retry_backoff_ms": 215,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0385 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0386",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 381,
    "retry_backoff_ms": 222,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0386 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0387",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 382,
    "retry_backoff_ms": 229,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0387 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0388",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 383,
    "retry_backoff_ms": 236,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0388 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0389",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 384,
    "retry_backoff_ms": 243,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0389 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0390",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 385,
    "retry_backoff_ms": 250,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0390 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0391",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 386,
    "retry_backoff_ms": 257,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0391 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0392",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 387,
    "retry_backoff_ms": 264,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0392 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0393",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 388,
    "retry_backoff_ms": 271,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0393 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0394",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 389,
    "retry_backoff_ms": 278,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0394 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0395",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 390,
    "retry_backoff_ms": 285,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0395 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0396",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 391,
    "retry_backoff_ms": 292,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0396 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0397",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 392,
    "retry_backoff_ms": 299,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0397 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0398",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 393,
    "retry_backoff_ms": 306,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0398 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0399",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 394,
    "retry_backoff_ms": 313,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0399 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0400",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 395,
    "retry_backoff_ms": 320,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0400 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0401",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 396,
    "retry_backoff_ms": 327,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0401 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0402",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 397,
    "retry_backoff_ms": 334,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0402 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0403",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 398,
    "retry_backoff_ms": 341,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0403 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0404",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 399,
    "retry_backoff_ms": 348,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0404 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0405",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 400,
    "retry_backoff_ms": 355,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0405 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0406",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 401,
    "retry_backoff_ms": 362,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0406 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0407",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 402,
    "retry_backoff_ms": 369,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0407 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0408",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 403,
    "retry_backoff_ms": 376,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0408 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0409",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 404,
    "retry_backoff_ms": 383,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0409 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0410",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 200,
    "retry_backoff_ms": 390,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0410 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0411",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 201,
    "retry_backoff_ms": 397,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0411 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0412",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 202,
    "retry_backoff_ms": 404,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0412 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0413",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 203,
    "retry_backoff_ms": 411,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0413 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0414",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 204,
    "retry_backoff_ms": 418,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0414 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0415",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 205,
    "retry_backoff_ms": 425,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0415 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0416",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 206,
    "retry_backoff_ms": 432,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0416 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0417",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 207,
    "retry_backoff_ms": 439,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0417 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0418",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 208,
    "retry_backoff_ms": 446,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0418 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0419",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 209,
    "retry_backoff_ms": 453,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0419 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0420",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 210,
    "retry_backoff_ms": 460,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0420 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0421",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 211,
    "retry_backoff_ms": 467,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0421 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0422",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 212,
    "retry_backoff_ms": 474,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0422 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0423",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 213,
    "retry_backoff_ms": 481,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0423 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0424",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 214,
    "retry_backoff_ms": 488,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0424 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0425",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 215,
    "retry_backoff_ms": 495,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0425 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0426",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 216,
    "retry_backoff_ms": 502,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0426 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0427",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 217,
    "retry_backoff_ms": 509,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0427 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0428",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 218,
    "retry_backoff_ms": 516,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0428 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0429",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 219,
    "retry_backoff_ms": 523,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0429 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0430",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 220,
    "retry_backoff_ms": 530,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0430 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0431",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 221,
    "retry_backoff_ms": 537,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0431 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0432",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 222,
    "retry_backoff_ms": 544,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0432 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0433",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 223,
    "retry_backoff_ms": 551,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0433 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0434",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 224,
    "retry_backoff_ms": 52,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0434 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0435",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 225,
    "retry_backoff_ms": 59,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0435 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0436",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 226,
    "retry_backoff_ms": 66,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0436 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0437",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 227,
    "retry_backoff_ms": 73,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0437 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0438",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 228,
    "retry_backoff_ms": 80,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0438 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0439",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 229,
    "retry_backoff_ms": 87,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0439 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0440",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 230,
    "retry_backoff_ms": 94,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0440 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0441",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 231,
    "retry_backoff_ms": 101,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0441 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0442",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 232,
    "retry_backoff_ms": 108,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0442 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0443",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 233,
    "retry_backoff_ms": 115,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0443 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0444",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 234,
    "retry_backoff_ms": 122,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0444 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0445",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 235,
    "retry_backoff_ms": 129,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0445 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0446",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 236,
    "retry_backoff_ms": 136,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0446 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0447",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 237,
    "retry_backoff_ms": 143,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0447 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0448",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 238,
    "retry_backoff_ms": 150,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0448 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0449",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 239,
    "retry_backoff_ms": 157,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0449 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0450",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 240,
    "retry_backoff_ms": 164,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0450 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0451",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 241,
    "retry_backoff_ms": 171,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0451 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0452",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 242,
    "retry_backoff_ms": 178,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0452 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0453",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 243,
    "retry_backoff_ms": 185,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0453 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0454",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 244,
    "retry_backoff_ms": 192,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0454 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0455",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 245,
    "retry_backoff_ms": 199,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0455 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0456",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 246,
    "retry_backoff_ms": 206,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0456 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0457",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 247,
    "retry_backoff_ms": 213,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0457 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0458",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 248,
    "retry_backoff_ms": 220,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0458 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0459",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 249,
    "retry_backoff_ms": 227,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0459 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0460",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 250,
    "retry_backoff_ms": 234,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0460 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0461",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 251,
    "retry_backoff_ms": 241,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0461 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0462",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 252,
    "retry_backoff_ms": 248,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0462 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0463",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 253,
    "retry_backoff_ms": 255,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0463 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0464",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 254,
    "retry_backoff_ms": 262,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0464 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0465",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 255,
    "retry_backoff_ms": 269,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0465 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0466",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 256,
    "retry_backoff_ms": 276,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0466 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0467",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 257,
    "retry_backoff_ms": 283,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0467 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0468",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 258,
    "retry_backoff_ms": 290,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0468 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0469",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 259,
    "retry_backoff_ms": 297,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0469 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0470",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 260,
    "retry_backoff_ms": 304,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0470 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0471",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 261,
    "retry_backoff_ms": 311,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0471 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0472",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 262,
    "retry_backoff_ms": 318,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0472 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0473",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 263,
    "retry_backoff_ms": 325,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0473 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0474",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 264,
    "retry_backoff_ms": 332,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0474 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0475",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 265,
    "retry_backoff_ms": 339,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0475 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0476",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 266,
    "retry_backoff_ms": 346,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0476 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0477",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 267,
    "retry_backoff_ms": 353,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0477 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0478",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 268,
    "retry_backoff_ms": 360,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0478 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0479",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 269,
    "retry_backoff_ms": 367,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0479 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0480",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 270,
    "retry_backoff_ms": 374,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0480 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0481",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 271,
    "retry_backoff_ms": 381,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0481 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0482",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 272,
    "retry_backoff_ms": 388,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0482 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0483",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 273,
    "retry_backoff_ms": 395,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0483 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0484",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 274,
    "retry_backoff_ms": 402,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0484 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0485",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 275,
    "retry_backoff_ms": 409,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0485 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0486",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 276,
    "retry_backoff_ms": 416,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0486 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0487",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 277,
    "retry_backoff_ms": 423,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0487 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0488",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 278,
    "retry_backoff_ms": 430,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0488 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0489",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 279,
    "retry_backoff_ms": 437,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0489 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0490",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 280,
    "retry_backoff_ms": 444,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0490 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0491",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 281,
    "retry_backoff_ms": 451,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0491 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0492",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 282,
    "retry_backoff_ms": 458,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0492 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0493",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 283,
    "retry_backoff_ms": 465,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0493 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0494",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 284,
    "retry_backoff_ms": 472,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0494 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0495",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 285,
    "retry_backoff_ms": 479,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0495 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0496",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 286,
    "retry_backoff_ms": 486,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0496 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0497",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 287,
    "retry_backoff_ms": 493,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0497 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0498",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 288,
    "retry_backoff_ms": 500,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0498 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0499",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 289,
    "retry_backoff_ms": 507,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0499 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0500",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 290,
    "retry_backoff_ms": 514,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0500 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0501",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 291,
    "retry_backoff_ms": 521,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0501 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0502",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 292,
    "retry_backoff_ms": 528,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0502 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0503",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 293,
    "retry_backoff_ms": 535,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0503 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0504",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 294,
    "retry_backoff_ms": 542,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0504 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0505",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 295,
    "retry_backoff_ms": 549,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0505 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0506",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 296,
    "retry_backoff_ms": 50,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0506 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0507",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 297,
    "retry_backoff_ms": 57,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0507 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0508",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 298,
    "retry_backoff_ms": 64,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0508 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0509",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 299,
    "retry_backoff_ms": 71,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0509 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0510",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 300,
    "retry_backoff_ms": 78,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0510 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0511",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 301,
    "retry_backoff_ms": 85,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0511 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0512",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 302,
    "retry_backoff_ms": 92,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0512 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0513",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 303,
    "retry_backoff_ms": 99,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0513 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0514",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 304,
    "retry_backoff_ms": 106,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0514 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0515",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 305,
    "retry_backoff_ms": 113,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0515 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0516",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 306,
    "retry_backoff_ms": 120,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0516 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0517",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 307,
    "retry_backoff_ms": 127,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0517 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0518",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 308,
    "retry_backoff_ms": 134,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0518 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0519",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 309,
    "retry_backoff_ms": 141,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0519 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0520",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 310,
    "retry_backoff_ms": 148,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0520 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0521",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 311,
    "retry_backoff_ms": 155,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0521 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0522",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 312,
    "retry_backoff_ms": 162,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0522 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0523",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 313,
    "retry_backoff_ms": 169,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0523 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0524",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 314,
    "retry_backoff_ms": 176,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0524 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0525",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 315,
    "retry_backoff_ms": 183,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0525 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0526",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 316,
    "retry_backoff_ms": 190,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0526 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0527",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 317,
    "retry_backoff_ms": 197,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0527 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0528",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 318,
    "retry_backoff_ms": 204,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0528 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0529",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 319,
    "retry_backoff_ms": 211,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0529 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0530",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 320,
    "retry_backoff_ms": 218,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0530 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0531",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 321,
    "retry_backoff_ms": 225,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0531 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0532",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 322,
    "retry_backoff_ms": 232,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0532 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0533",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 323,
    "retry_backoff_ms": 239,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0533 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0534",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 324,
    "retry_backoff_ms": 246,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0534 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0535",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 325,
    "retry_backoff_ms": 253,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0535 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0536",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 326,
    "retry_backoff_ms": 260,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0536 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0537",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 327,
    "retry_backoff_ms": 267,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0537 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0538",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 328,
    "retry_backoff_ms": 274,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0538 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0539",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 329,
    "retry_backoff_ms": 281,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0539 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0540",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 330,
    "retry_backoff_ms": 288,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0540 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0541",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 331,
    "retry_backoff_ms": 295,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0541 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0542",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 332,
    "retry_backoff_ms": 302,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0542 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0543",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 333,
    "retry_backoff_ms": 309,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0543 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0544",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 334,
    "retry_backoff_ms": 316,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0544 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0545",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 335,
    "retry_backoff_ms": 323,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0545 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0546",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 336,
    "retry_backoff_ms": 330,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0546 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0547",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 337,
    "retry_backoff_ms": 337,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0547 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0548",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 338,
    "retry_backoff_ms": 344,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0548 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0549",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 339,
    "retry_backoff_ms": 351,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0549 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0550",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 340,
    "retry_backoff_ms": 358,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0550 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0551",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 341,
    "retry_backoff_ms": 365,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0551 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0552",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 342,
    "retry_backoff_ms": 372,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0552 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0553",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 343,
    "retry_backoff_ms": 379,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0553 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0554",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 344,
    "retry_backoff_ms": 386,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0554 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0555",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 345,
    "retry_backoff_ms": 393,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0555 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0556",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 346,
    "retry_backoff_ms": 400,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0556 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0557",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 347,
    "retry_backoff_ms": 407,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0557 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0558",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 348,
    "retry_backoff_ms": 414,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0558 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0559",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 349,
    "retry_backoff_ms": 421,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0559 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0560",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 350,
    "retry_backoff_ms": 428,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0560 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0561",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 351,
    "retry_backoff_ms": 435,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0561 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0562",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 352,
    "retry_backoff_ms": 442,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0562 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0563",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 353,
    "retry_backoff_ms": 449,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0563 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0564",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 354,
    "retry_backoff_ms": 456,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0564 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0565",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 355,
    "retry_backoff_ms": 463,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0565 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0566",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 356,
    "retry_backoff_ms": 470,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0566 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0567",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 357,
    "retry_backoff_ms": 477,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0567 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0568",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 358,
    "retry_backoff_ms": 484,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0568 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0569",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 359,
    "retry_backoff_ms": 491,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0569 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0570",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 360,
    "retry_backoff_ms": 498,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0570 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0571",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 361,
    "retry_backoff_ms": 505,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0571 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0572",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 362,
    "retry_backoff_ms": 512,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0572 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0573",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 363,
    "retry_backoff_ms": 519,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0573 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0574",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 364,
    "retry_backoff_ms": 526,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0574 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0575",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 365,
    "retry_backoff_ms": 533,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0575 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0576",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 366,
    "retry_backoff_ms": 540,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0576 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  },
  {
    "id": "ARK-V4-0577",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-01",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 367,
    "retry_backoff_ms": 547,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0577 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-01."
  },
  {
    "id": "ARK-V4-0578",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-02",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 368,
    "retry_backoff_ms": 554,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0578 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-02."
  },
  {
    "id": "ARK-V4-0579",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-03",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 369,
    "retry_backoff_ms": 55,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0579 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-03."
  },
  {
    "id": "ARK-V4-0580",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-04",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 370,
    "retry_backoff_ms": 62,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0580 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-04."
  },
  {
    "id": "ARK-V4-0581",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-05",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 371,
    "retry_backoff_ms": 69,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0581 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-05."
  },
  {
    "id": "ARK-V4-0582",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-06",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 372,
    "retry_backoff_ms": 76,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0582 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-06."
  },
  {
    "id": "ARK-V4-0583",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-01",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 373,
    "retry_backoff_ms": 83,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0583 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-01."
  },
  {
    "id": "ARK-V4-0584",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-02",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 374,
    "retry_backoff_ms": 90,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0584 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-02."
  },
  {
    "id": "ARK-V4-0585",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-03",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 375,
    "retry_backoff_ms": 97,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0585 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-03."
  },
  {
    "id": "ARK-V4-0586",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-04",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 376,
    "retry_backoff_ms": 104,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0586 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-04."
  },
  {
    "id": "ARK-V4-0587",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-05",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 377,
    "retry_backoff_ms": 111,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0587 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-05."
  },
  {
    "id": "ARK-V4-0588",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-06",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 378,
    "retry_backoff_ms": 118,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0588 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-06."
  },
  {
    "id": "ARK-V4-0589",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-01",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 379,
    "retry_backoff_ms": 125,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0589 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-01."
  },
  {
    "id": "ARK-V4-0590",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-02",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 380,
    "retry_backoff_ms": 132,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0590 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-02."
  },
  {
    "id": "ARK-V4-0591",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-03",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 381,
    "retry_backoff_ms": 139,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0591 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-03."
  },
  {
    "id": "ARK-V4-0592",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-04",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 382,
    "retry_backoff_ms": 146,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0592 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-04."
  },
  {
    "id": "ARK-V4-0593",
    "sector": "Bleake Island - Docas",
    "unit": "Tanque Cobra #04",
    "playbook": "PB-05",
    "threat": "BATMOVEL EM ALTA VELOCIDADE",
    "action": "RECUO",
    "udp_ttl_ms": 383,
    "retry_backoff_ms": 153,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0593 de auditoria externa para Bleake Island - Docas (Tanque Cobra #04): mapeamento BATMOVEL EM ALTA VELOCIDADE -> RECUO via PB-05."
  },
  {
    "id": "ARK-V4-0594",
    "sector": "Bleake Island - GCPD Perimetro",
    "unit": "Tanque Rattler #12",
    "playbook": "PB-06",
    "threat": "INVASAO FURTIVA (PREDATOR)",
    "action": "FLANCO",
    "udp_ttl_ms": 384,
    "retry_backoff_ms": 160,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0594 de auditoria externa para Bleake Island - GCPD Perimetro (Tanque Rattler #12): mapeamento INVASAO FURTIVA (PREDATOR) -> FLANCO via PB-06."
  },
  {
    "id": "ARK-V4-0595",
    "sector": "Miagani Island - Chinatown",
    "unit": "Drone Diamondback #07",
    "playbook": "PB-01",
    "threat": "COMBATE CORPO A CORPO",
    "action": "EMBOSCADA",
    "udp_ttl_ms": 385,
    "retry_backoff_ms": 167,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0595 de auditoria externa para Miagani Island - Chinatown (Drone Diamondback #07): mapeamento COMBATE CORPO A CORPO -> EMBOSCADA via PB-01."
  },
  {
    "id": "ARK-V4-0596",
    "sector": "Miagani Island - Grand Avenue",
    "unit": "Esquadrao Sniper Alfa",
    "playbook": "PB-02",
    "threat": "ATAQUE AEREO COM GANCHO",
    "action": "CONTRA-MEDIDA",
    "udp_ttl_ms": 386,
    "retry_backoff_ms": 174,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0596 de auditoria externa para Miagani Island - Grand Avenue (Esquadrao Sniper Alfa): mapeamento ATAQUE AEREO COM GANCHO -> CONTRA-MEDIDA via PB-02."
  },
  {
    "id": "ARK-V4-0597",
    "sector": "Founders' Island - Zona Industrial",
    "unit": "Tropa de Choque Delta",
    "playbook": "PB-03",
    "threat": "HACKEAMENTO DE DRONE",
    "action": "BLOQUEIO",
    "udp_ttl_ms": 387,
    "retry_backoff_ms": 181,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0597 de auditoria externa para Founders' Island - Zona Industrial (Tropa de Choque Delta): mapeamento HACKEAMENTO DE DRONE -> BLOQUEIO via PB-03."
  },
  {
    "id": "ARK-V4-0598",
    "sector": "Founders' Island - Otisburg",
    "unit": "Medico de Combate #02",
    "playbook": "PB-04",
    "threat": "DETONACAO DE PERIMETRO",
    "action": "SUPORTE AEREO",
    "udp_ttl_ms": 388,
    "retry_backoff_ms": 188,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0598 de auditoria externa para Founders' Island - Otisburg (Medico de Combate #02): mapeamento DETONACAO DE PERIMETRO -> SUPORTE AEREO via PB-04."
  },
  {
    "id": "ARK-V4-0599",
    "sector": "Panessa Studios - Ala A",
    "unit": "Helicoptero de Ataque Viper-1",
    "playbook": "PB-05",
    "threat": "FLANCO DE CHAMAS / MISSEIS",
    "action": "MANOBRA DE CERCO",
    "udp_ttl_ms": 389,
    "retry_backoff_ms": 195,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0599 de auditoria externa para Panessa Studios - Ala A (Helicoptero de Ataque Viper-1): mapeamento FLANCO DE CHAMAS / MISSEIS -> MANOBRA DE CERCO via PB-05."
  },
  {
    "id": "ARK-V4-0600",
    "sector": "ACE Chemicals - Setor de Refino",
    "unit": "Unidade de Guerra Eletronica",
    "playbook": "PB-06",
    "threat": "SONAR / VARREDURA TACTICA",
    "action": "DECOY EMP",
    "udp_ttl_ms": 390,
    "retry_backoff_ms": 202,
    "telemetry_profile": "EXTERNAL_BRIDGE_ONLY",
    "notes": "Perfil 0600 de auditoria externa para ACE Chemicals - Setor de Refino (Unidade de Guerra Eletronica): mapeamento SONAR / VARREDURA TACTICA -> DECOY EMP via PB-06."
  }
]

if __name__ == "__main__":
    port = _env_int("PORT", 5000, 1, 65535)
    app.run(host="0.0.0.0", port=port, threaded=True)

# AUTONOMOUS_TELEMETRY_CHECKSUM[0001]: ce935962738aeb832bec9c19560cc4936fd8ada259e383b605c6ab0c67fbeef1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0002]: 00d33e0d4537ff708218ed644eafbe7d7d72af3fc67c0775d72f0b7eec473fa6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0003]: 5f51fa3b4f9aec7d487fb20269a5e4f8c575c65d62eed8670a116e8b42413174
# AUTONOMOUS_TELEMETRY_CHECKSUM[0004]: cfd3124fcff7f843d814df9e5656ba3a9a6eb8ca4f732bffd9c220bcb2998ebb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0005]: d73e2efcca4c0e15d806d85be54ff6d08c5a567e6e476620876b92f5d2792895
# AUTONOMOUS_TELEMETRY_CHECKSUM[0006]: 25c412aa6cd9a317daee86c181d20d3cbccf42d248bebfb3d92c635fc2962ceb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0007]: f8ac7e52b63875a83938e261cce110bd4e64562a5438dc308091165e94ff1412
# AUTONOMOUS_TELEMETRY_CHECKSUM[0008]: fd3da6a62573f4243d6de937c8d748611b3afddc1c3ebcef2a95e341a67b6304
# AUTONOMOUS_TELEMETRY_CHECKSUM[0009]: b2066e4811f61cbffef926a5d4a57667b0d67b3bec43e7251c31afa022d34a6e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0010]: 924d016960712303cea5a8609d207eb0b6f5027cb2208d61470a68565e38309b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0011]: f374daef3ba009d03abf5ff1929deb6f976484072b0cec62265d8d4968bb0d69
# AUTONOMOUS_TELEMETRY_CHECKSUM[0012]: 3659bd080733d37d100939d23d1c9a2b74fa7913076dc0e77a937bd94d1afd65
# AUTONOMOUS_TELEMETRY_CHECKSUM[0013]: c68755e065cf864f7f34b47c21b17bb26e5e61136207a29363ca16d283574eff
# AUTONOMOUS_TELEMETRY_CHECKSUM[0014]: c0efed8618dd2d06365b9eeac1495a31402a21b1ef5e8cba05629da92caac6a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0015]: 266354129aaeaaea8c637a42eeafe865e12095ac2ba96b5ae66eeb1879d7b05e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0016]: 170c9d6b188897992160b619987388edc6cb9e3bf9a9c39ece9e8db14115fd01
# AUTONOMOUS_TELEMETRY_CHECKSUM[0017]: 236ed026f2f283bab54753566efbb857a574eb9bebc4193e5d59767bf9485428
# AUTONOMOUS_TELEMETRY_CHECKSUM[0018]: 75647aeb8f0ac19da7060dba8749cae5291bcca8d8be0f1b4b37a232f2d4b4f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0019]: 2f86b1c4007b54352e2a67acd69f9135defb2f2b021c4042095a4517dddf10f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0020]: 816e84192ad14065ea3d25af9276f4fa290c4c0e5a769a1a0301556b444feefb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0021]: 21c7092d7d6dc7d38ebacd80b535b71cf5acc6186593cd06ec6db2bc8c9f3ee7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0022]: df06207533a699620713ed515f1325647aa3a592cf2b0107a4628b048807cdaf
# AUTONOMOUS_TELEMETRY_CHECKSUM[0023]: 75fa8af39a57928dcfdb15a646b997a03a04a0f803ceb0532cafa30b77ea3a97
# AUTONOMOUS_TELEMETRY_CHECKSUM[0024]: 07c5d4f4a9c2b90651ffc9348f758a61afcb83d7869926f85929e02850069e53
# AUTONOMOUS_TELEMETRY_CHECKSUM[0025]: f2cca40172ac4e8c3e79c382b36d36de90e3f85e0f561d0a905e379153c227b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0026]: 83cade7bb441dd60cd5affdc8f71a6482c21d9a87778a61051f061a669eb3e4c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0027]: ae35daaea0f106515a59342bc6cd33c9dcb1bb6cc1ef5c3e60313c531c75a117
# AUTONOMOUS_TELEMETRY_CHECKSUM[0028]: 9129c331b5889989a2eab33fb34721ecce173f398998ab28178817c921203917
# AUTONOMOUS_TELEMETRY_CHECKSUM[0029]: 5493403027f5a88860afd8930f6003c91964763c47714251895dadad90b65c0e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0030]: b2b9ec223b577f629d74d2e8e7609e8a91069740fec2612431b50e067f1bef8d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0031]: bb027a01ab4e310a697b6b73eef686efe2daec10e3b98a869c5f931ec9b25734
# AUTONOMOUS_TELEMETRY_CHECKSUM[0032]: 00d90cabaf3c004602749c2a6f71acf1224dfd250973f2087967e726bd9d6ed5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0033]: 48fc979a134738f497dd6ff14c61355b5898926399095a50cefdd669823e8a5c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0034]: f745f4d724fb2a62b3ff8c0a99837642c98107b3392f09655de44b7f28f80e6c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0035]: 80d62394bb790e08fc7b63c398663ce453e78cd4bf4c18bbb20cdd7c537bfa61
# AUTONOMOUS_TELEMETRY_CHECKSUM[0036]: 44385b1e811adcd2c214487977a4fee9734ec3a1a9cbf45cda6f0046d0e7d8c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0037]: 3d1e542e9c4ae9440494d94d91be34c8141bd4d6aca015523fc64937da8d8e0e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0038]: e0c2c6769b0fd61576ff3af39a3eeb2e228d5604ca1e56d983ff6f533751c2e0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0039]: 0bbb04d4590c33b121aeefb0fae0c78729d172267d0c76c6efe33872a6a92a0e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0040]: 8431ddce0e0a6c9f619b3ffa815437f2a4ab3f1052563dce056c6b12655b1149
# AUTONOMOUS_TELEMETRY_CHECKSUM[0041]: b764a4cdf0c834b693d3456a48c117539abeff7712626a55d973449942051c7b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0042]: 9e6b587f888c395c2b3931e459c60c67c56a5b9cf124713add700ec112b7126c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0043]: 5848fbb25256a646d78054263a658741423776019eaedd9533fa234e2e1f6835
# AUTONOMOUS_TELEMETRY_CHECKSUM[0044]: 0b046de179138986835b567956fd3044a7cd6c55e750956003a0b57e4edb762d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0045]: ebc37f400ced33c1233a0d5c74e0c3c998f4582c20f6e5618d489b438e03751f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0046]: 258793d8fbd7bbd9b588e45ba75463d4735281bf9d0788caf7f2713394f854b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0047]: 81c6f6a152bbda1c92cd2dcef69abe3fcb9f3055a5d0e9b8cf42547845fbb167
# AUTONOMOUS_TELEMETRY_CHECKSUM[0048]: 16c1582a7e4eccee5c168f51eb9ab958002163ccf91fce64023541fddeab7081
# AUTONOMOUS_TELEMETRY_CHECKSUM[0049]: d6d79ccbde2f3526351fb4aa044f27a3223f7d599b7772a4b1140938627e749c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0050]: b423aaf85c66c23c292b6c826c157fd0489cc2b5dc4accc168fc93ff55065b98
# AUTONOMOUS_TELEMETRY_CHECKSUM[0051]: f9a5feb76535aad09d1b550d8f713c46e55ee76f7313e1b39264c9cd8467eb38
# AUTONOMOUS_TELEMETRY_CHECKSUM[0052]: 5774824ff8e61d6c16adabbbd326f404d8483b58eb12bce305ff45bda16b60e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0053]: 755dfc3bd5d7bd6d6b08359e048fede065079b1e09c57493c53dfc087bd08695
# AUTONOMOUS_TELEMETRY_CHECKSUM[0054]: 25b5b5d30e6076a45353b78c8d8d82c54d84abb26724c1fbb0eec6408e5f1ab2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0055]: 93883486fddf182f64c2e3ba2ae8fd6c9ed0d9aa9c52b29cd9ebc6e1a5948b23
# AUTONOMOUS_TELEMETRY_CHECKSUM[0056]: e200b8132bd012e40d91bba84673b3699b613e5891f8fa396790cf8e512382a1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0057]: 45d3aa2208f46a7a67033e5d9fcb10f731105cdb1d6a6da4f55ca9130a21781f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0058]: e740d2b969d52c6d23b4e983f9aa28f28860f106692f2d665e0aef2c571f2503
# AUTONOMOUS_TELEMETRY_CHECKSUM[0059]: 2b8a4d32ecc6f69441b0ce8185d1306fe2834f2ab95df208bf185251a70b0f65
# AUTONOMOUS_TELEMETRY_CHECKSUM[0060]: 342661952d47dee27f3c6ff16f02d74886ec269224165a12601e12290f22007a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0061]: 522541c4ece22d6eb248160dbb05ee64bf374b0927521aeb1cdd11403bf096c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0062]: d8990b7d7af99b4b22dd5b8405c323d5410240ee67fedcb84262bb9711e23664
# AUTONOMOUS_TELEMETRY_CHECKSUM[0063]: 36658bc0a709fcc89a02feb168e2d042f206f059b95b6d940fe72d0e81700bd6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0064]: 2ca90b3e0b96850a824e308c9235d2f545defa74ca6517d3de585844c9d5ebe5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0065]: e572829c0fa0cd34cd9fea36b3e8acd25785113719907d88c2d0fd6550cc7af9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0066]: 9a90bda517ab7400c852958b0c5e7f9d9ff1de1197a60f687f7840db881e7464
# AUTONOMOUS_TELEMETRY_CHECKSUM[0067]: ce5d4594cdeb273a95fc45c3ed328a7c6f96795570d3de284b71edbe26bf9733
# AUTONOMOUS_TELEMETRY_CHECKSUM[0068]: 7e0162b7bd819e56355417d0b3dc7b197cecbdab5f7b40aaa5b80048679e9e3f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0069]: 8ea154dac682a1486225a851a98a8a530201bb06a9b0437d578a2971a7455d1f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0070]: 56e5da033f52139ca49f1140a57e8c67ddda852d9d52350d8bf8aeae18ba8041
# AUTONOMOUS_TELEMETRY_CHECKSUM[0071]: eb33ecacfbf68c1c79d85b5cb64f8438abe9e62a6bac17b62a9af0b95df0431b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0072]: 1f7555cce653fd57741592bab3e5d99c924f07fbe02a90218e15213c45218dd3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0073]: 5193e2c3df7e30127a9c5efb0bd15b7a52925752ddbddeddeb5027fa41347643
# AUTONOMOUS_TELEMETRY_CHECKSUM[0074]: 1ab2a7ec8bd5b870eb551d3c8510a49ae995b6f608ebee9f681a87409c50c8c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0075]: eade9cd78ce072b802fd5c6446aab421af2fe93a91afa9ad1c1ff6ac852402c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0076]: c2bebf4ee26c5b4f43ca13a8e3bdee25e4b00cda9bf440da47d14ed313f9c6a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0077]: 698ce8684619cff8ee4a75fa6648f2e14ac944aa6b4e8e16c29e6cb780783d6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0078]: 119fddabc4c58993511a78825def8c79df6a8f2d62ed58fb6a741953750dfeed
# AUTONOMOUS_TELEMETRY_CHECKSUM[0079]: 64cfe0355cdad5ce87cf66f445df3e564f35c3ca9c0fd7fbeca3d56a45e2488d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0080]: 7abe7683463d4868a2a01aecccff2fd77b8d0224146a913c87da1092005cd917
# AUTONOMOUS_TELEMETRY_CHECKSUM[0081]: eac54d5041f9c20ea4660160695624e6a940157f0273aacfdc34792c1cd9cdfc
# AUTONOMOUS_TELEMETRY_CHECKSUM[0082]: cb571269f6c5ffead589db30210f4b909cd93d8ceaa676b809a7557bf4a2f98b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0083]: fe1cc28cda129294b9fa780b39df01e31571cbc2259b44f40ee2659f8b7dc192
# AUTONOMOUS_TELEMETRY_CHECKSUM[0084]: 363e2865f51bd5b4c560b6e09a9929cca1e3db6f9450233c04d3c08cd99b5e64
# AUTONOMOUS_TELEMETRY_CHECKSUM[0085]: a227999f67531780a0140d4e2b5c1d8837e103a6a734ba88c71687d664fd0d98
# AUTONOMOUS_TELEMETRY_CHECKSUM[0086]: 6636ddec66232ba09dcdadad7cd6b7d10b3616bee54cbe04a83b22265cbc8a51
# AUTONOMOUS_TELEMETRY_CHECKSUM[0087]: e1e259a7703946911dd9c2d9f65a2fa0175e499ca64bd6c6a00a96fa05a8091d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0088]: f2c77b8aab389d45817b4e6218c85a5fcd8a9d83d73dbaa36a70fc5fa7632e32
# AUTONOMOUS_TELEMETRY_CHECKSUM[0089]: b29f6268bb139581cdc744371ae856c77feb246760f61f192f7f6c10232b62a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0090]: 860cbed205f05ea9fd1a4c7058ee8846f79eb94b6c96b01ddda7da61e7f6296c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0091]: 1ce59ac78b35efecde37309d81917274d92740056da20f12489983138a5021b3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0092]: 911af4ede7c2f92eef1cbdc5d3c5e507761a40053eb8752b3182e982c405eb95
# AUTONOMOUS_TELEMETRY_CHECKSUM[0093]: 96bc28ec799f36d380eb6c53af38bb0e4ddca8349fdcca7fdb975afba326d3de
# AUTONOMOUS_TELEMETRY_CHECKSUM[0094]: ed3e9fab51a514e1cdc9e5e1a29d2aa8cd593d9ff543c59cc73777146acda8a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0095]: 629715d465687498d76c3b7960db8da0e7cad4eac53b6bfef84d4a2a37b1bd7d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0096]: 9315e83c1741f2de14d0412f3d6b060933f77858ee206c33150af9068376c209
# AUTONOMOUS_TELEMETRY_CHECKSUM[0097]: 088ac7bef4f6e3f6d052b79ee99b74f2e2344e59f103b000d268362c0f3309a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0098]: 9687109790644bdc6c1071e7c3553083824e4a743fc0379902d10a9a16fc7185
# AUTONOMOUS_TELEMETRY_CHECKSUM[0099]: 052f354811737d0cbaa3600898868ea4e107081dad254a5b7b259ddf96d171e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0100]: 02b2eef56c0576c1f13704dfb58ddebeac29a2495b9c6fff1b12c8545d179239
# AUTONOMOUS_TELEMETRY_CHECKSUM[0101]: 7b8d5fc5618afdad2149a577d8b5a1e058476b2a42299e04f0ce25979fbb5aa3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0102]: 0a9052afbfa1e2ae9f9cf11eb6dcdeb54a11b5ade669c53c596f7a589e4670c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0103]: f47e03fa184d7d30809aaa259ce6001ea816825dcc91122545642e172550dff5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0104]: c039dcb4a7a1bc4ddd9078d34b3d759e3370e9efca395aa91ebd39e9dd49cbb0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0105]: 7a7604e1d49c803f5b2486da44a6fd4450acddb3c3facc455a9c06061cd49a68
# AUTONOMOUS_TELEMETRY_CHECKSUM[0106]: 89d8875af158eb69df9a3fea52dc23b5293a7a723f86d092a3ba42146a70cfb7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0107]: a83616360c42bdde8f6fd82a733954d9fda0b9e874bb9731fc4de20817c58cf9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0108]: 46ae74b00dc17876c19bd9c506f2e7d856c510b7be583b850a45d8c7ed2a216b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0109]: 44976d199b049a95029e8a6406b0650d628ee803a54ca4f67fc3ea436f5923be
# AUTONOMOUS_TELEMETRY_CHECKSUM[0110]: 17d48a2f2dac3c53c825fce6ed2557a48df4217b15dfc9792f41d62e62cbd424
# AUTONOMOUS_TELEMETRY_CHECKSUM[0111]: 42a0b3ee64846eda91cca316c51f88cf2cece84a019571fc3829d5cffff86565
# AUTONOMOUS_TELEMETRY_CHECKSUM[0112]: 1b616a3bcc770130d87c85746c2d82065ce0016f19b226618661fc2a2f1f5f6a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0113]: 65dcfd6ed69bc152f706f64b6d4888abb48769acfe14e7630734758dfb8a81a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0114]: 65962b5c85855dd24f3fb58f09be687ba0c56914ffd02ec4e31a22810ac611d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0115]: 660ffa741a36275da609ee8166bc3a290be989e90640fa540d08796d079f1af9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0116]: 2a6062dc20d3f42ccff9a26717350b0f7c45ab602d8fa5888d2e994906588606
# AUTONOMOUS_TELEMETRY_CHECKSUM[0117]: 865e85333057fe1ed72e7cb30a5c374c6d807c75ea3ffa8bdd37e3906d51fa35
# AUTONOMOUS_TELEMETRY_CHECKSUM[0118]: 614dff8556d455964a8b9927c6fc0fc8e520171b648b4b096f9bfe3817bf21a1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0119]: 9727bd10fec00bee929c27260e55e22748c27c022ce362c80b74fc9287f56aad
# AUTONOMOUS_TELEMETRY_CHECKSUM[0120]: 26ae22464a810dc53f2894c48424c3d2c660937a3c269a7876bf981aaab2306f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0121]: eabd5a6a703f6cc24789bdb44de3fe58c0df29c2213d12f18569edbd514ff35d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0122]: 84940598a5b1e252767b307c897fc88e03aaad1198fb5bf6de17545a048a5990
# AUTONOMOUS_TELEMETRY_CHECKSUM[0123]: 78a19463085fb07b66633d0470a74d653b118abc2f3d98c8ed5632e0a8869cf0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0124]: 77c74b6d2378cd36cfdce50d2a116a7d95fd9a32a1b291e7c051b51fdbfd5bbb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0125]: 39905974c5bee53a049edfa368a1086b9b87b16efa67e8ff84ca4ed9594e9889
# AUTONOMOUS_TELEMETRY_CHECKSUM[0126]: a4e2b3c1d604c35015d951ba62611108b277b597eb899f861c997d35bd4bf703
# AUTONOMOUS_TELEMETRY_CHECKSUM[0127]: e488833864f32cb72fd89a5b43707e90962f25487cdbc34260f23119b984026a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0128]: 7cd03231c4c6f1ea179166c5a44e554ec4a0523acfb41c3971b4fe8ac5209bb8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0129]: a484a23c71ac1d4a8225bb616163cb9474df14bf77fa7c4dceece0177a2661ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[0130]: 7d768292812a99f5fddb2e3027b2279fb207bd2083dffff1d4dd3e27ebd08acf
# AUTONOMOUS_TELEMETRY_CHECKSUM[0131]: f4af965256c4a46bc5f30419ead765fee01425be078d4d22cf0a5cd0f81cc5b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0132]: 0570d30f2f25168dc412c2bad13bce3bc5c90ce81f33b49b6c5726bc83b8cd13
# AUTONOMOUS_TELEMETRY_CHECKSUM[0133]: 7ca9657dc04bc936681b33b73e62a3b3b4e9e5c428d54af1b91a133eea10c4f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0134]: 670c1f119da935ae31abb71f3bd7f1d8cecff2dbcad29a56ca59265ffd1fe496
# AUTONOMOUS_TELEMETRY_CHECKSUM[0135]: 97323ede0dd3afe742b1ef32a7f2fa6bc70b007eea55aa6e508f36f11c160eff
# AUTONOMOUS_TELEMETRY_CHECKSUM[0136]: f8d348a00820d3d933722f7cbcedb37d5352a13cf98d8807e91fb7d255f58932
# AUTONOMOUS_TELEMETRY_CHECKSUM[0137]: e7f0e9ee96f5f813e9397c857f5ddf95233eac4249178cd0a159d8f334878a89
# AUTONOMOUS_TELEMETRY_CHECKSUM[0138]: 87cb33d6b707007664124c310dba3307170b35fbb1f27705b8400cc2a0300de5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0139]: 79a8066acd57087f3f661ff72103aacbf872e44ac43b4436c9b16ac8774247a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0140]: 04f0659e63d44dbfb2d3dcb331bde7d663a4531770e1d356d4f26719d81783f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0141]: b393c92d42389345b26a3227c47dbfea61d40539aeac73ddf49bbcaeb2664cc2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0142]: cebd3b4922526641ea0247c3ec2bf16d011dbb8fea39137c67971c9739243b4f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0143]: 4168ef7137fc6cad78f207985afab8d03110f269e05cdf6f96f622338ffb24cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0144]: 909f2abc4bb1cfde647533115dd82777cd75ced3c471d1fb0d97008054cb6706
# AUTONOMOUS_TELEMETRY_CHECKSUM[0145]: f029e1ae19d4bb5c3e18ec59177c0b44e6461ca37415b59c0f4cc566816872ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[0146]: 537f664aeb496fdc5736485590f3e967eadf7b513d06a2ff96bcf0de7f7b352f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0147]: dc0975a554fde9330c840b40c7d5dc3807a54aa1cf533e67b0a58893967fcf29
# AUTONOMOUS_TELEMETRY_CHECKSUM[0148]: a6e93b119488942e7a08d475b84798ae29dfdaee9acb3139e7652ec70ea3149e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0149]: 5ade3abcb9d35b0b9dc3442f34b601b047b51ce88ab2f93d81c089001dc58e1d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0150]: b9309c9c3f2bfac0be8a0d2d5d601163cf50314f7077a3b2dd66da3581c917e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0151]: 9504025d18a53206a5735874e79e1b62c34ded8698b391cfe730370368b909d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0152]: 1f61b6e2c3b842b06d4d8dfe83ec1c3348d6075e80f5432d38236100d3d335a5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0153]: cdd0fe424006723e7427be4f5a641b53a72c5159dd1a4a5b1c8435ec5075f9b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0154]: 69a9b42652ad9688397e8690ea29f1dc38d46f6d1eab3b8beb437410099ef279
# AUTONOMOUS_TELEMETRY_CHECKSUM[0155]: 27ef7a1d2db6912370c2e1ebe47cf30c1bed288a0e00c0e3b629d2eb7accce19
# AUTONOMOUS_TELEMETRY_CHECKSUM[0156]: b1855070d886ff1adb776ac3ed63f7e4c9f302d24d664320b74393fc1e07d42e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0157]: 510f27ba2e312aed9e8f373d322935748cb28ae0e1fc360d733efd56f6de0e66
# AUTONOMOUS_TELEMETRY_CHECKSUM[0158]: 16208ee618bca0fa1c31a7d1748a911d95c4a1ab823fa9191f2a40c93bdfaf55
# AUTONOMOUS_TELEMETRY_CHECKSUM[0159]: 281098a3a31dcc92c22aa95a3e7f281032e1cbef8bea797d6513fae837417023
# AUTONOMOUS_TELEMETRY_CHECKSUM[0160]: 24272078ddd8d7475e2378abc766ec3b96b9378d1e35ea2eda95cad71cd14eb6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0161]: ef9393d2c974ab10e199a4782674ae5c96b7cd0a2fd7f3469110b5bbb1b662b8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0162]: ce8f1725799e454180e578937eaa1d0ea0c2b966d1618be149a2f4b527fd170e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0163]: b4d9529be10cba4fb8d23d3006b53c4b76aec5a9370ad6ae852b746f23bf3304
# AUTONOMOUS_TELEMETRY_CHECKSUM[0164]: fb51875958812df6d0b89ea87035053ca0b946064be229281baaa22d6c056987
# AUTONOMOUS_TELEMETRY_CHECKSUM[0165]: 436982f68e359abdcc508789e3de1bf9684b8f7407b63c5f5beede077e359cea
# AUTONOMOUS_TELEMETRY_CHECKSUM[0166]: 69bfda35d3abc5907a034d9b44d08c564abded68b22355da101ae2c677291ac1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0167]: 4b29b2da76d16d326f7e3228e34f4e9f3387cdf409ab96be58c1b72fe33210ed
# AUTONOMOUS_TELEMETRY_CHECKSUM[0168]: 7cf9c8c370d2a1da48efe2a516a257ca0597752caeea176d44f5435f3eb59af7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0169]: 5859bf82ac1b8cc75700ee6ab815dcda29bc6a3c0350e32a9b75d3099f4abdc1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0170]: b323fd5941c3f95d153a6802f77d8df062d0b6a44eec619399e02ea52ab33e64
# AUTONOMOUS_TELEMETRY_CHECKSUM[0171]: 82d49e748c3d1ef29aff042224ff9be341f63da50b0e4c36d7e0e91c0024af5b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0172]: 3b65618bb37aa57df344a26170ad50ddc902aa7cf8cb7e185c045e2513a82267
# AUTONOMOUS_TELEMETRY_CHECKSUM[0173]: 85c4872ebbaf1b0d9596467ee14a2cbd94c5684cd85d4834fe6ec5582b8066b9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0174]: 87081f61f9d24ff339d394f5b07fa3e1aae56cb459ccf46f1f57d592b2c4a2a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0175]: 06d38b39639b8b1766cd68304bc105319ac056912cb3a957df5323f6a12633b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0176]: f7acddbb5447ef9373ebcfd61a71d555d253ca631ca95b3179e86b18d22c6dd3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0177]: 3e28ce15a50c4f6b931b9e51a17e51b8419104a03e5d553a690282a48ffc3bea
# AUTONOMOUS_TELEMETRY_CHECKSUM[0178]: 2f4963aeaad4436d7edc67b5ca395aac0b09314252229055f6e532fa887c7b01
# AUTONOMOUS_TELEMETRY_CHECKSUM[0179]: eb0bc370e5521f4be86469866bc46afde8c7bfd16175dc3ffb353e82279a5683
# AUTONOMOUS_TELEMETRY_CHECKSUM[0180]: 9b230c948746a5b9b6de8a9eddb202f6248514ea4bbccdac8d62d497f8ecd0d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0181]: e02a3baf21544c1d6323d354c3d541ac8c2c5f0676f63148bd5b4720795f2e16
# AUTONOMOUS_TELEMETRY_CHECKSUM[0182]: b44201a4713641199e1950083dc2a768dad8f337fa3a6b3d988da27c65dec4df
# AUTONOMOUS_TELEMETRY_CHECKSUM[0183]: 3f2f111af0f59f2f4ebb7b93a75ae9fe3d0004935235b767cc3188fbb8738a72
# AUTONOMOUS_TELEMETRY_CHECKSUM[0184]: 0ed6e09111491a0ebed4161858b6e01f8b84a45d1065e53f211ea8e57e8aabaa
# AUTONOMOUS_TELEMETRY_CHECKSUM[0185]: 9dd665f6e106902c16804b19267e131a2ae2f9def769e74873f346b91ef4785a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0186]: 6ab1ffd124111f4984e82815e1fee6b8690fe28803dff5e96926b1e831feb8c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0187]: 735c3fa967d52502b8a32a0a506866b0ed0f288a17cead96f001395f438c77d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0188]: e7b6f45df2bb38fd8ff101ad0258136806cf8e8844437badadb5fcc7c410d871
# AUTONOMOUS_TELEMETRY_CHECKSUM[0189]: 7d4ff0829512863555db3630cdc9a1d4704d8f85eceb96e4994b25e120e686f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0190]: 08839eff0fa750d70eca6740c2da49e7a28e94eb5c3f1a1bac1947a01f093e07
# AUTONOMOUS_TELEMETRY_CHECKSUM[0191]: 8ea0dcff7656374cef2319533ac2deb4b8ba41a17a4e3aebe917c9a60200b655
# AUTONOMOUS_TELEMETRY_CHECKSUM[0192]: b4991c7100201a91c66a1ce65a778f3ac095a4f640796022a733d46f0d80ee71
# AUTONOMOUS_TELEMETRY_CHECKSUM[0193]: bb886ce337300c527619cdeee665912b9b3e62597824ede54ac91d3d26086284
# AUTONOMOUS_TELEMETRY_CHECKSUM[0194]: 725c05583f36d6fe5bcbeb07fa0f08393a5aa650fca572dbbf06efc048ad2736
# AUTONOMOUS_TELEMETRY_CHECKSUM[0195]: 3614dd2b046cacae9af6a2060c009a1a744f74a635c9e1573d39830551101758
# AUTONOMOUS_TELEMETRY_CHECKSUM[0196]: 4cc684ce8f0ddb98f4d295bb5163b7a1e76553190de2f761ad50153949599967
# AUTONOMOUS_TELEMETRY_CHECKSUM[0197]: cf9d9da8f7f64bbe5da2454fa6ccdfcc99a38d33f42937ee71566d5df4e99a44
# AUTONOMOUS_TELEMETRY_CHECKSUM[0198]: 111f10063b4037155d5c4ae248f9441aa7a3f1b2da7c52d712677ff4f9cd161d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0199]: dc9ae1be50ad059153a6ea19640a8454aed1b6c91319b10178e02aef8643e9fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[0200]: db46c916d7ac4ccc4bf9fe832b84f280e435b1406dcef21be93332c05ffb2cf2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0201]: 0c9c4fec05a079fd7c2343e590c4d60284680d73bd57b66fa3305f17e8337e8e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0202]: dedb8a1081c885c0400a40a2f200a862b123f90f4776f15d178ce5def09ccd50
# AUTONOMOUS_TELEMETRY_CHECKSUM[0203]: 859e8a7c8480dde3cda4cec09e613326adacfae5d253c784fca1c77d79097b4d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0204]: 7e2fc6c36254b854e38a9cceaaf0e0edb3d1594200e3068e443798c06b872219
# AUTONOMOUS_TELEMETRY_CHECKSUM[0205]: 335e9f0ee23b5f061280e088cccccfba421d8f11fae98ad26fbdb6e8b9530c2a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0206]: 8a3cc05b852f229d267b4968206543b4729b094227cda77d54f57f3a1e13c6e0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0207]: 132399689da8ad19669bb90b3a53396fe081e9d9aaf5f8f5ceff65342298b989
# AUTONOMOUS_TELEMETRY_CHECKSUM[0208]: f52aaf387abf4efec7953e9f7b2060d6093e5da1cc9f91837ebdd42e4e1c69e0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0209]: 1d1e8820f781f8dac97f079377aee8d8ad9a861057e83042fcaaac1936ac5a7d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0210]: 579d129c263a94da30b02d1f263465fbac22e96432645af9aac1c98c41c1e316
# AUTONOMOUS_TELEMETRY_CHECKSUM[0211]: 8c77fe590c6a062ce889d351233ffa3e9175e9d9b5702219ea44cec95f469095
# AUTONOMOUS_TELEMETRY_CHECKSUM[0212]: 69800cae736aa47dfe1119e2ffeb38d28a553304a8fbe9d3d99c46b97da75332
# AUTONOMOUS_TELEMETRY_CHECKSUM[0213]: dc933c44488df064d5313d517178a8f33ab8c2d1aa1ec682088b22b327c5acf8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0214]: c9d9a36d93d19ca9b604c60be235a46de1fe246c694387d4ea01bb740a303fc8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0215]: c0b75e7fdf648ac05b481496a095c18820eb27860d163a655760b3c0b751c710
# AUTONOMOUS_TELEMETRY_CHECKSUM[0216]: fe32a3e8f0ff4f77ab763e613a4533d5f22fb105aa2037ef857e19271b1b59bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0217]: de6be9939dc7718adafafe25219b15bc58c84347b7372d54cabdca3cf344ae17
# AUTONOMOUS_TELEMETRY_CHECKSUM[0218]: 6471d9e168ac48941255fc209473de837af481cbb6bf64857cc9a20e5d4c5086
# AUTONOMOUS_TELEMETRY_CHECKSUM[0219]: 9689a39d1dd306a3e95be0284d1b993f298438837c06581b633a66c103e0d6e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0220]: 53a380e00a8abb3eda1f98b61c0a08bb9b6608bce87567a10b25c199504a777b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0221]: 3c5f6bb2bccf6279f47c4e891a819ac4377a49b65b1c55d3236cdd64fecffcac
# AUTONOMOUS_TELEMETRY_CHECKSUM[0222]: 016b94e3d4e3f905482ee202058b27c790540335f02b1fcf1e5bf1d99c1b7ae1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0223]: 3ebda1ad5c17ff6d1eb470eb4046c04ebfe01c7976686700c3e12d71f7fbb764
# AUTONOMOUS_TELEMETRY_CHECKSUM[0224]: 8a0ec9b738d0942f74664a121d67775a019f1a2c792bd7a4fa8c66ce026908ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[0225]: da3cebd9deae3ff5184e535e789c03490107db770aad2a662f18b34a1b0d424f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0226]: 574547ed84f94f224cd8cce61298afde90be62156c53e55d33b7b46d1731ee72
# AUTONOMOUS_TELEMETRY_CHECKSUM[0227]: 6b8098850b5f13d31bcd49fdcf0f0bcd6737fc40838ca3fbe823f2c285f56aed
# AUTONOMOUS_TELEMETRY_CHECKSUM[0228]: 14fe0e21b02611876c7136e8afc8a6d75401e6a23e22c87eee63035a753c8f5b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0229]: acd6cf08349af8ebc04f129cc5e99481eae2816d1a03a261c5ab303b00068ba4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0230]: 51cb7f337d83d8d07bb88dcaff539fca011b48694f3680d01eff3a867e2d2b85
# AUTONOMOUS_TELEMETRY_CHECKSUM[0231]: 693cdf2d64c6649e0c5ecc566270a0d3ea7001977936a6c767e7bbaf6de5c4d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0232]: c1ed1a073d2b27cf6ff5d9b10fdcdc98681e1eab9fae5c70e34db552447c1730
# AUTONOMOUS_TELEMETRY_CHECKSUM[0233]: 6a5fc729b7e5b49d2fb45852fa9f9d94f8f034c0c11ff3b8910029beeac18977
# AUTONOMOUS_TELEMETRY_CHECKSUM[0234]: dd1b0713b86358355d3659fb17272cd01f6a8c3fbc4b88fbba5b473229c5d801
# AUTONOMOUS_TELEMETRY_CHECKSUM[0235]: 9e6402206035138b39c7853fd35fe7714969188e09e7065f1c985eb39680db90
# AUTONOMOUS_TELEMETRY_CHECKSUM[0236]: e7d51b0ba4977fd6553518cf3db66d62539d02f9ee78734ade38b8033c4c9040
# AUTONOMOUS_TELEMETRY_CHECKSUM[0237]: 584af884c892faa50a01269f5648129bcb6c10e91fc3feae6db26233171319f1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0238]: 809de126051b179c368d4d51a6dc357647a6f3f0ed708d661110cddc79b78f13
# AUTONOMOUS_TELEMETRY_CHECKSUM[0239]: 9fd91227b67d81ae7fb5515bb0fb9a4bc68e4b47186090d5d723345aacf4077d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0240]: 98947f0ce67b56b5ff3f3171b5bf1dbbee6817b1f735a769b18ed0246059251c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0241]: 2ab61948fcf57c078000937ddc1b28ffc28d675156d05b64fad1e9bfcfa01b11
# AUTONOMOUS_TELEMETRY_CHECKSUM[0242]: cc119742bf0a5b11354726cad9062d8ae1a88ab7e43ad48c98ac477ff034a4aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[0243]: 541127e203cfbc47e27a05e2947cec188880be397027f927866c22d182912ca8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0244]: af84c5c3efa2f2817a0c39b51a94917655f965ff15c01039685f45f5ef6cb33c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0245]: 308e180d7e42c322beb87189887b775771daab32f1454cf78175a59e627341b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0246]: e52b0f4f57894ce96b55f111cc9a3fba7ad01206fa1e857d72d9e2d0d18deed8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0247]: 9cf0b9ace2296465f35ecea188933a5f770033705a276ae12266be8712dafd7c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0248]: 0b814792e59d14e1b69e57de42a70eb648fa78dde3c3aaf49ff3292c42573b17
# AUTONOMOUS_TELEMETRY_CHECKSUM[0249]: c883046e8e3fcd4660d101c21e104877c717ad249e01079bf05e6c9652c1d56a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0250]: ef60670cfb9a80abeca5e427e6a3d9d9f714981c406f377ae8f577f240e3ff55
# AUTONOMOUS_TELEMETRY_CHECKSUM[0251]: 59f648738c600e5a63fb8996f9e9eb3bc52edb3f18c09599d2b6e92f4ce63537
# AUTONOMOUS_TELEMETRY_CHECKSUM[0252]: 3d4efb2e6e025ccd9c931b483bf472bf6e7f7069844af58d1705b7a77358996d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0253]: 708eb3dcfac0e4a9a83292b147e42bbf051c94c013993669c31848072cd49403
# AUTONOMOUS_TELEMETRY_CHECKSUM[0254]: 163ab489467718217cc2f31612c9e31f30ef4f8924db66fed9bb9fa0e8685195
# AUTONOMOUS_TELEMETRY_CHECKSUM[0255]: 7471fe122fa5bb0076de48d584dd7435563d03c2794703056e74ce99c6d299ea
# AUTONOMOUS_TELEMETRY_CHECKSUM[0256]: d3ba88b4b47c137c0f2abe58c15a7e1af95b3a7f0717cd9c4b32a11faf4ed963
# AUTONOMOUS_TELEMETRY_CHECKSUM[0257]: a33ebbe729a048f86fa36c4a59ff74193b26280eab779c7f546f592d51adea28
# AUTONOMOUS_TELEMETRY_CHECKSUM[0258]: 08aba4e173f1fc466eb52840070839a9d3267b85f0d2a003ec8e78f34a64d204
# AUTONOMOUS_TELEMETRY_CHECKSUM[0259]: 9f837442b665fdc07a548e6ded70deff4ba543ed3a69e7446c5c6dd1e4b8391f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0260]: a70e75b24cf0b2e519ec1a340fb3ed5d03e19704507d664b1eba0edd832c93cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0261]: f731ba44997f1d27cb2a904b481d59b1f5352fee07f951579da860e2c7e364c4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0262]: 7899f5fd8b4aac5902137f400bdc3a6a392329192f7a755973c380f68ce23bb2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0263]: 71837e4af111e92b1ef883f2e17989ccae57247cc4af57bcbb35455974fea086
# AUTONOMOUS_TELEMETRY_CHECKSUM[0264]: aeaef93867df918136cae0f57479e2718ff39bcae88537b88817cd550e58e16b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0265]: c4a5e9d2bf8367a4a9370a16d798eb31a5a1cc3f0c2339018e4aee422530d1d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0266]: 163086994b7b316dc5e05dd1bbf68e25136e63e923369fce7ff9af8255570f72
# AUTONOMOUS_TELEMETRY_CHECKSUM[0267]: c1302763fe78637e9c2aab1b7895c40791650bd8ca757f9e60d159e867025932
# AUTONOMOUS_TELEMETRY_CHECKSUM[0268]: 90c9e7c862721007dbdf03a01eb3cac66d77ac5e8e1028d412fddab52ccc804b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0269]: d7234af1470bc8308c85410aee4e32a498a520d4e63f1265fbe0891c8c706483
# AUTONOMOUS_TELEMETRY_CHECKSUM[0270]: 2234de42a5887cb522364c6eddfe7bf7c30999bba91a8bfd9964f525f6c1f194
# AUTONOMOUS_TELEMETRY_CHECKSUM[0271]: 90d5e8c054c95623771d18041e0407035cc1ddbec1b5267be6f479fa87ffbfdc
# AUTONOMOUS_TELEMETRY_CHECKSUM[0272]: 438bf8a31bbcc67f6dcd0f9c89ed45ba26fea2481f1501f9af60c85472e3aa0f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0273]: 376bdb9f98d8ba20cb9cfb21481bf72547697fd6c3e26a483a47dc1b2250a2a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0274]: cc9428f4281e893e63462d908adf6a41ba1618ffc8c72628882cbdf603436cfe
# AUTONOMOUS_TELEMETRY_CHECKSUM[0275]: 27ffa93fddd5b9aa90af3a157c52e986b43692331b7bf68c065a6043e0448749
# AUTONOMOUS_TELEMETRY_CHECKSUM[0276]: 078978e2f19b4e4d21bfe35572a6423897bb983999dc82da91b5d594928935b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0277]: 82138584d5bceac94d3522e634b3089908b270ffa3994fa26c5ed5cf136f16d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0278]: 2f805a331cca8607c16b468f433d0d97b8bd903bb325b95bb6bd239762669a58
# AUTONOMOUS_TELEMETRY_CHECKSUM[0279]: da6c0262828a08fe2d66367ef74e30a52d79ad7871dcba642f011657252cf701
# AUTONOMOUS_TELEMETRY_CHECKSUM[0280]: 851a04e20ab65cbde62bf25024ad47d38176deb12231d1d8d1af0b39decbf957
# AUTONOMOUS_TELEMETRY_CHECKSUM[0281]: 258e3d01e4538734c51a78cc1f8b1bc5ac1f1b33bd7e9d25c7947c4f0291c0c5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0282]: 058224702327c8a93113df4addbb88ba86ccebe3fd8fd2e7eacc95b613aabb62
# AUTONOMOUS_TELEMETRY_CHECKSUM[0283]: 708f5126f145bef650bb6447d7739ee4ce10d17cc2c6cb915cc6899c631dc0f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0284]: 003d3b9a8e3305793e1ed40a078fa4036168adebcd419bf70ed93b04a060b56c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0285]: 4e4470c79032e8fa8f52c57b9ede0d0e63e2ce6ac162eb7cb4f00ce0b14914da
# AUTONOMOUS_TELEMETRY_CHECKSUM[0286]: 2b910835c05f2824fd639d8c20f684122fdc89311aeaab0d5aaadcfd388d7c82
# AUTONOMOUS_TELEMETRY_CHECKSUM[0287]: fd807ff09a21f01382d3aaa3e904630e3f7c08aabe5c0bd161120c1dd30a7d53
# AUTONOMOUS_TELEMETRY_CHECKSUM[0288]: 934dc3d5fe32e071b856da9aa16137b8971262b1a608205baf73fdf83403bf94
# AUTONOMOUS_TELEMETRY_CHECKSUM[0289]: 47158625383881effd4e3a0f654c18cd48ec0785ff58d9f68aeee83ce4088e37
# AUTONOMOUS_TELEMETRY_CHECKSUM[0290]: cbe5b3e18a5f6bd53def83fc5c1eb5592747ac949c2ba3549696c9bbab634a53
# AUTONOMOUS_TELEMETRY_CHECKSUM[0291]: fda1ad184bef6a0824cba9b50c24c4580f559e33c24957323bf0e937e6380891
# AUTONOMOUS_TELEMETRY_CHECKSUM[0292]: 45608768072eab82bb18af6e08f5e7be5100fc97ce146987feb4e7d1479ae35c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0293]: b2b3fd50a6dee4f51dcdf76945fcec6ad99fbb6014c56d4449b3d1cddc1d4127
# AUTONOMOUS_TELEMETRY_CHECKSUM[0294]: 2c8839875fe85f2279e36572f8652e12dba330a25ccc7e9b43f46e4c2e765a35
# AUTONOMOUS_TELEMETRY_CHECKSUM[0295]: 815a6f62c9aa8a29df44d53381f91a068a6912ce229e7bb6a1fadac66117b6c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0296]: f5c521666e7a212f97397b11307d12a8777502763bdb353db2fc7ef1ef5df5d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0297]: 8656ea5cff8bc17bb2e27ea010a215c77efe8b1c8ef6878869f0fff268f7a6bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0298]: 8b9a1a5f7e63ba317126086d611fe426d696709d6ce06ad0815e4d9f7ecdd5a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0299]: 9387c0619dc3ab1cc845178bb9eb515a9e741158080eec8394e97d15e1f34fb5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0300]: 98e68d64bdda6c6856d5fc210abdf348bde7da755bcdfe19f47b61b5b7867b76
# AUTONOMOUS_TELEMETRY_CHECKSUM[0301]: 7c28ece908d760d8eb400a76c7a60f93c17c376e3607b66e66ee858164a8b3da
# AUTONOMOUS_TELEMETRY_CHECKSUM[0302]: ba8ab7ae64c29ca635e8d25545b589b47c2688b3e9e0c746f61f342a685022a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0303]: f797b30c0816e4b9eff3ce196b89d477ef222571e937745a8e99e80c6fdc5336
# AUTONOMOUS_TELEMETRY_CHECKSUM[0304]: 877a510f9ca4f67242420d3b804c941bfcfa7729eddaf1df0404cc0c6fa538d6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0305]: 1113e3d393db3085399073f8512f3bd646ef789459ab2da24fc12ed1bc04ef3b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0306]: 3dfdd0109fe0c9dea75d4cd74999e471b5b8765fa6c98c09e5654bb3f25a9347
# AUTONOMOUS_TELEMETRY_CHECKSUM[0307]: e3c747972b3711a95075dced868dc59a3bdc30da731d33ac64e0b57f36041ceb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0308]: 6ac76dc034e07d4526adb95f2b5f274aa7655fdaee7a61b0dd51cc919183d7d6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0309]: ce6a5214a0dc97a7da82d888b8a6dbfe668cf6042a53efd77180fe7981139907
# AUTONOMOUS_TELEMETRY_CHECKSUM[0310]: 5c37e2c4f6fe76282bd2cabf931a34abc9744375e6629f318cd6a1523f95f4eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0311]: fe1fefe9a18850cf3ab3ce78da2ffeb07dd3133a57dbfcca5e33ae8d1ead2287
# AUTONOMOUS_TELEMETRY_CHECKSUM[0312]: 9f0d12fe498f0dc2e2693494002a5155c9affd5b6ffdcbbaa37f49d2d3f00b10
# AUTONOMOUS_TELEMETRY_CHECKSUM[0313]: 7f496e219aaa68a3237e02f6bf1a481ffea3bbdb8b4caa78661d1071b0161783
# AUTONOMOUS_TELEMETRY_CHECKSUM[0314]: 5e534129e2063e5be731c9e0b10b940ec7aa9d67a114d06cfb1973c42e7614c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0315]: a1821d16dee1a9da34edd93f6a575851e5cb6ae05b8efa6dc7d3a6d14c56b888
# AUTONOMOUS_TELEMETRY_CHECKSUM[0316]: 989168b8d5e5547608e468fb202b0e99298d7e9ce8821bcc08aa73ad69fd6cf5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0317]: 2530f165de743f694e1862bac7fc517c6cb5a14d1856c9dcbe38347129febbfa
# AUTONOMOUS_TELEMETRY_CHECKSUM[0318]: 078b6b32419812abab2192ea0fc3a737826142ce7c8d6d350b0b1ff1f9fbfc59
# AUTONOMOUS_TELEMETRY_CHECKSUM[0319]: 77847591877234a00a856ce8040cc3f2f8b413f25b2fcd886f29ec43c6fa3eb6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0320]: 8aed8d5c62ccbbbc4e74f0d6fbdbd0184dfbcac6488d1d868cf7d57ba836a7c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0321]: e2ab653a6e729b6bfbe0fec4d5711eb390d0f6b33ae6c9d1b8745d818decff11
# AUTONOMOUS_TELEMETRY_CHECKSUM[0322]: f62c2c2c612080522ea04878b96ad337e42db4001b873980cc173646ad79e91b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0323]: baadcd73d5b53729ec58c3a85cfefb1aaef7b3724e638a490e8780e373cbd7f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0324]: 929699ea9e7805e1123983ecbc80a5b750dac216620c60a137f3793428440e2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0325]: 647bfc35424483326208db040d41dbf80c672c4b6bcbce176e25b0327216d33d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0326]: 17f2ea8cbe8991937ce67baafb4adad125604623ba741d04c406ba6b07e8e2db
# AUTONOMOUS_TELEMETRY_CHECKSUM[0327]: ded56bf6487b3dd987cf7d9fc46d096cb3a1efe25dacc78aeffb87b4052e86b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0328]: 026a4264ddccc44803d7e78e78f2fa44f58b4318e35036ef5a5aea794198f368
# AUTONOMOUS_TELEMETRY_CHECKSUM[0329]: 28fd6368660675720b29526eea0850baa9ac86409cc95ca925232383f74be948
# AUTONOMOUS_TELEMETRY_CHECKSUM[0330]: f47933aa2dab232f9c692e71022dbf94ab3ceb9b4151bdf3494b9737e82b8134
# AUTONOMOUS_TELEMETRY_CHECKSUM[0331]: c42c82bfa3089044d4769f1ba0f0a3d8bf664d237b7dfc4ab3de3d333668ab86
# AUTONOMOUS_TELEMETRY_CHECKSUM[0332]: 2ee2d8034e76219cebfadc4bcd1ca71438b3f991056b76ee07b1ba2a48e877b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0333]: 59865e4a5cf082dcb4a47fb8e99bce76700289b55889f99edb045d19ddb1b543
# AUTONOMOUS_TELEMETRY_CHECKSUM[0334]: 7c943bf7cdcf61c711602bca1073c1b05300d865d78c056f602fd04e7c981fd4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0335]: d460d22b6561b48ebe54b265c2290acdc13c34b456fc95cc73620683f735e8ab
# AUTONOMOUS_TELEMETRY_CHECKSUM[0336]: f81ba73516421db931e8dbbe63bcc97e524cd4dc17d097210978a50d23e6e079
# AUTONOMOUS_TELEMETRY_CHECKSUM[0337]: c317f25f2746c21538f1b65ac6aee931a564bee18c8c920a5991f30328abd537
# AUTONOMOUS_TELEMETRY_CHECKSUM[0338]: e45bc06fb52216a4c8d97d5dcc1747aa5199faebb60ccc8b4c720fc9b4589e3c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0339]: 1153c74cd4e905af51c390351139358af32d2f5ca6d3252d35c7f3ebfbfff92f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0340]: 3209f4dd4acbaf1723d786be37663fbf997871253ec9fef591d3472cbcec9433
# AUTONOMOUS_TELEMETRY_CHECKSUM[0341]: 7bec962c5fde7ac7932d6a2ea9851bc57465d6d0688790ed37eb108c5249c8f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0342]: e964b1a5c19204664680975354dcfee06de0c25bca229990916eb78344652165
# AUTONOMOUS_TELEMETRY_CHECKSUM[0343]: 6c3456e92e90676a08ad7054c7745cf25d844d9abc26e047bd5ab712d13144f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0344]: 32964f23ef57f7b14492f08d8ca6e1beb73866309c352f4fb45418b8948def48
# AUTONOMOUS_TELEMETRY_CHECKSUM[0345]: 1a79e6b2d8b87d7dee9c58b1841a0f4d1babe48eff39d91b58074c27a7ab7c01
# AUTONOMOUS_TELEMETRY_CHECKSUM[0346]: 648f10f6adf0a9ddf112e06e1efee4a119283070a6005b980784bdec20009ae8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0347]: e66d26bf1da49df4888297be52f2ff7d3b36aac1f47b2b0fad8a3984a3ab5cad
# AUTONOMOUS_TELEMETRY_CHECKSUM[0348]: b464cec11e93088936ac0fd32872f0c1e9996d3c35b2eca58e8474eeca52930b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0349]: 244e09813f5393111faa65593964cc609c31946dedc9f3434eeca9b0f73a71b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0350]: 05bbd4f25aea4e20afe957f37e6d0737fc100e48e4e87c47a9ffb48a349575e0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0351]: fc8c63372aa958cb1f78be786ad87c7dde4b4ef1d0343f30f92a0504af6e5279
# AUTONOMOUS_TELEMETRY_CHECKSUM[0352]: 299aff6bc552a0cdb4b4995d87136acac06824b7f93cca11213ada8ded30b2f1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0353]: 79b5f109f07e59d6c18d18cc4d19e1a796a7d4352ea7688a809a9a61ec6716a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0354]: 38d1fff4ab6ed22db1ec913d33f1862ffe589be05508e1ed370f2c6d2cfababd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0355]: 4eeff9100bdc1453cc26a5d3704b15da3edbd9ad223777c7855d200b528a0c8c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0356]: f6c66e6da3d8103ceca91e7344d5d30db6b57998835ace88dbd71c9b3dc96ffb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0357]: 9063c7b5aaf87b3aba81df504a57c8e0b1d1624043de76557d2741adaf3f37e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0358]: 8d8783e8a0fa01ef8709b8f4eb411d9abe2f08e7a24b75ba5e7d736a49c12f41
# AUTONOMOUS_TELEMETRY_CHECKSUM[0359]: abbb0f3cc219743dab87704c8d1026fb70f19048e8ba6dbb612256bd6bc843ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[0360]: 5bab740c8b5a640d430a922f95b5954d4d66118979f0b245ee912a565f69233f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0361]: 5172c736cc3c834f5cb78ca3039d2e64d41eef3881b82bc3a64a2cd4d441585a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0362]: e1c2e63fdcdb120c56ec1ee215e67c393cc2cb9f62bc85d0cff16b789ff682d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0363]: 99e8c011b4b15f7a2d7c84fd0639f94df68bb0bf2cfd227dbcc02367b824e56e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0364]: 71ff3fc8ef9cb6a2c0ebd4150721b9b72bcd1611293af92728cc4cfd3adc5f2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0365]: 61d6426340332d26d3efd38229bd5498d434e0070a9ee5e2f9cc9e92d31e7b25
# AUTONOMOUS_TELEMETRY_CHECKSUM[0366]: 6c66a5aa2946622ea95584775ee822c314e3a1fc420f260175dbb055537fdb77
# AUTONOMOUS_TELEMETRY_CHECKSUM[0367]: ef4371a9831402141ad5970fca16f9c504172939c8389fe579351e309f82b677
# AUTONOMOUS_TELEMETRY_CHECKSUM[0368]: ae374af8913ffcc81fb865fad1a0bde7ae1344b2352e4d984332eb2ebc41657a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0369]: 9bc36f45a73608bc6941153cc1763472f5fdb57ad1d70f8dec971ea6e7fa108a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0370]: aa5891614e8d9acec69f7cf42cba7b6631292d7d34c05797bcd069839deb9f89
# AUTONOMOUS_TELEMETRY_CHECKSUM[0371]: 1c4786055064829bf9154d3e072d67e91c96829e16167fc9e182fba17e91f4b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0372]: 131bd59c3fc5aa927e33c08a17fbfb6fd66dae468fd6b0ceb25780b019536a21
# AUTONOMOUS_TELEMETRY_CHECKSUM[0373]: d5ddb73aa19efd863e1751c6f7b8a2db00a71b89e2be29ab148a8bceb329fdff
# AUTONOMOUS_TELEMETRY_CHECKSUM[0374]: c5f6b522f36cef475e75884352c8e6b08b606d0f43af22306c5c8b8b940b93a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0375]: 1fa031cba24b0133c87c69d8078cadacaa5a3f1142437779eae7c305000948a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0376]: 09362f92ebf404c2c5edbfe6192d50d2026b241e0e39f654365bdf8b6f0d0498
# AUTONOMOUS_TELEMETRY_CHECKSUM[0377]: 66a9ea4de024cf45af98eb38c2de7d1789a6b32d7fcb5b0f24e88863c2bd3e8c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0378]: 1260319f974dea7cdec43a13be02bb43c45c736bc020b90b5877cc38c96fff6e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0379]: 759e14d743ca58fe32c334fa05290a6adf8fb69abb42a177143b8752ec71dde6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0380]: 38183496867ad7cade0d45e0a8edfb6336aac8a70a7b3f3d3002f4099c1a7d1c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0381]: f9650d44567a43e7428f90be1fa7f74e90d5d86ce08ebaf57d99fbb0add84c9d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0382]: 2b4130e7f6bef43609add0291026b34eb9e656eb2bc46870a5cba436d2712056
# AUTONOMOUS_TELEMETRY_CHECKSUM[0383]: ecabfba7ceb1bc5364f85e0c7b73f24a925393bd5be2b092931ff9c6235d003d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0384]: 73543cf9c76b15736f26aede59296ab223e342444673d130b91a22c0000816ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[0385]: 935932774b42a85274164c162d65b48bef6a5ccc29fed7f82fee4a8ed5ec370a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0386]: 3ce1233332e7c4b5c264dfa455c531717055ad14c35f5380dfcac185c07ce12a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0387]: 0da553576d145dbfae947dc254b965d65035db9452688161db640b6e51315858
# AUTONOMOUS_TELEMETRY_CHECKSUM[0388]: 9530e5a755754cade9724ae3517906370a2f4249021a774dbef60a9bd92c7087
# AUTONOMOUS_TELEMETRY_CHECKSUM[0389]: 527fd41d625570eb2c4fc5f0ba2e90ad1b49b55e7a41ac76b3c68075c21c6e5b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0390]: ce4444e4eb731234438fefacd8cfa0a48a95663593b09fd9187631b77636e829
# AUTONOMOUS_TELEMETRY_CHECKSUM[0391]: e3dc0887ddac838e9094d83c2be55b595d16d8d0100336e7d2c6730cc3636a0a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0392]: 41212a0dffd28484498e890db4c5a968ca3eadfaed4ec8333de49c02eb49f357
# AUTONOMOUS_TELEMETRY_CHECKSUM[0393]: 69095e3925782ac485e80f9b578509dec749fce44baf13d76c9393b82160723c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0394]: 8d08acdf198435cad781c52538a198501d754a0a3ee87a350adabdad33896644
# AUTONOMOUS_TELEMETRY_CHECKSUM[0395]: a630a460f2051ad9b0e433b7db3fdb9ae5096003a075ac1d4fe9aa3c93b1c1dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0396]: ee9a2e204fda92d6294b89ded2759d9abc24748da2cd9a4186dc0a22e11aa4bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[0397]: a264c9e7017a626e24619cbe3c1f8283ca538691c8a800d30bbac509316e79b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0398]: 5d6338a0a974aaa8b8178e68d88017ff33564083b09496229828ad35438c39c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0399]: 1cb1bcb0c8186250986310edcd0388fb35e8361b207520483de4a9c873f4050b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0400]: 32793742d628ba2334d817157d5bee889d9280161481bff419fa017fb48f19d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0401]: 02e915c28e8ab2991d4e16360c6af97830c22b925dc1574f9b2ed855f45be365
# AUTONOMOUS_TELEMETRY_CHECKSUM[0402]: b125d41bf916b189ac49472bfeb5380e91c78ef1074d5e35e57e5c53d1fdfbbb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0403]: d8feee6474d0b515048f13c0f2e41ce8a2e5e950460384b8fed5af3ef107e89c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0404]: 67e82495aa7a388a705fa581d5215edab9125a3f334315d0e80dc72f89f264eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0405]: 025f498ce0b5a5b002de91b134079b61d4db81be5ec0fa677bb3669ac54cdd40
# AUTONOMOUS_TELEMETRY_CHECKSUM[0406]: 4636d38ca763da5ab54ab59c31564d5e21b667c73e094b4db3f583b57067f611
# AUTONOMOUS_TELEMETRY_CHECKSUM[0407]: 836d315d01e5989761cccf8fec83775b74907012b03992fe84de39b0aadb2584
# AUTONOMOUS_TELEMETRY_CHECKSUM[0408]: 340d2fd88ce21ed6c3a693aef7219c794adc377f26809b3f75758f8a7e21a58c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0409]: 282eb09b321b03743a96c04e351c559a754d650f7584093c7f5e25aa2d595775
# AUTONOMOUS_TELEMETRY_CHECKSUM[0410]: 72744a51da0a3d23beefe798b222cce92eb0992c00431dd0819116ba9c274637
# AUTONOMOUS_TELEMETRY_CHECKSUM[0411]: b06cef6846b207ba28586f6280cdd03e1e95717ebc2112075ad6f61baeb41809
# AUTONOMOUS_TELEMETRY_CHECKSUM[0412]: 2872d8c0c3608c53d9786c91e8a6f89f0c6b1ded9113afc8687dc73e5eac2dd4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0413]: 3516406390d6bdba92aa47c7a64f5dcfe526c8f0fa876675abc13bbdbc678d3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0414]: bc21eece0d7958463b06d7f8537670952b1a726361e4b7f3227703c070244a40
# AUTONOMOUS_TELEMETRY_CHECKSUM[0415]: 21e8ff1aba5392cdbaec9b75824aa7367117440ab45a83a1ec086c276f11e897
# AUTONOMOUS_TELEMETRY_CHECKSUM[0416]: ee573ae8c0574abe9b6756f0d609fa0e4926f3f7189c0a4d6aa67db295ed65de
# AUTONOMOUS_TELEMETRY_CHECKSUM[0417]: b09dc2e0ace501a71b4c492192da29453a0a4aebfe32c429edc5e719a8fedc1f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0418]: 023828072ea8a32b38ee99cffa5765c8ee76339b698ca59396553b5168b53ea2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0419]: b14d442646411b3840e5f13cc849edcda8345a0b75932cbbe08a656d526711de
# AUTONOMOUS_TELEMETRY_CHECKSUM[0420]: 88bf376dce9c5827d0cfaa07aac4abfea15d8d3c2acb10c5ca59f0eb57ecb1bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0421]: d8d626b60c9fb4fa7f34146441184ca995fdeabadc2b896930d58ca2b022e4b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0422]: 695841a9798c435fd89c7168143572ee06b1f595d015531ee17c5221b9d787d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0423]: e989da4949fbea9ba9ba091e8e043e720c8e20a5068a5a6b3848b13b88cb4e3a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0424]: a3f6dc67fad792bbc8d7a6f64965a92a6e64b456178c9e91c998684d0b5a8b89
# AUTONOMOUS_TELEMETRY_CHECKSUM[0425]: f90b61d17b9a7cca8e6ba0772c9d8f3016c3fae2ac3a2f4708643b82cea509f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0426]: d5293d94da8be4db83e9ebe27918a0880c5b7170ea00222d441cfccec9ecadeb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0427]: 97a7424dd21d5ea5b97ede570e9ad5703017072bdff4793f2ec95b91ca74c660
# AUTONOMOUS_TELEMETRY_CHECKSUM[0428]: b1d8a7f838531582286198399a5011e7bd26692f45e97a9e597b08f1f87ee134
# AUTONOMOUS_TELEMETRY_CHECKSUM[0429]: e057e5fe48b4af27d2e0a261a23dde9346472241c8cdeb6d0c781559da3c4b8e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0430]: a9cd8dd4a0b10e839052d048e97f82e99215ab6c5fafe929c8fd4dd2ac6a1dc0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0431]: c56639b57c3ed7fe53fe73db4a20ad150cc0c804f4570e59b4c400423dafaf44
# AUTONOMOUS_TELEMETRY_CHECKSUM[0432]: f0e6221196c04a52683fe799071916011525f625717efd16f5009c63cb6a4dda
# AUTONOMOUS_TELEMETRY_CHECKSUM[0433]: 381f9b7db96b0712fd5527a8b553145ab9ce044e0fdcd3c0d4371516efc8a5f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0434]: 3541376f0aa0a7bdc8f4ef5aa4a114b5a014fd437f9da0f28f41119d76f70dbe
# AUTONOMOUS_TELEMETRY_CHECKSUM[0435]: 1a5792c51887b8a21267d60e9165e206d942e3759300e914d07c0b75fd8c1013
# AUTONOMOUS_TELEMETRY_CHECKSUM[0436]: ad98d3ba829f21561d0079b910ee7fd96c4e0540b7dfd8b518f6d2bb9d135b29
# AUTONOMOUS_TELEMETRY_CHECKSUM[0437]: 62446bd3c6fb58f8c20116c59d9cc33c1a1e791dad2fe2f0f676241f9cf5a9a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0438]: ba5fa411a6d92f6d4915ff8e63861dec103290f7e8eddb48b52f54ee625eee96
# AUTONOMOUS_TELEMETRY_CHECKSUM[0439]: 373ef2c5ba4670ef5ca91fb750cf32b8bee4d3e16e15ba4c784324ac5ae2cd3c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0440]: 5e7b20d5f64eab86a47ba82c2fc3877fef1a0b1cebe1d733621b472b2d2160eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0441]: 80a6242e472046c9ca6be55b360d1a56a303ae6cf5e68adfe588bac0b7bc7524
# AUTONOMOUS_TELEMETRY_CHECKSUM[0442]: e1f82c72cc546f149b1bcee8403d27febe8b86197ec609499fef6b6bbaf74174
# AUTONOMOUS_TELEMETRY_CHECKSUM[0443]: ed7159cd097407105b28816ce29ef5cafb08b0d032d6785e9f1858eeb96e00dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[0444]: ae7d38240e94c9fc76240c1f2e9f4a2bc5f989a45bc65fd51655c1bc80cac715
# AUTONOMOUS_TELEMETRY_CHECKSUM[0445]: 5278e4410fb96d5fbc66c1b1f626b9ef28aeb2302c9990d8ce47b58bee884757
# AUTONOMOUS_TELEMETRY_CHECKSUM[0446]: 17c11d6dc89643e1257df34ac92dfb9cb33cb8ce13c384c0088890c2ef991f71
# AUTONOMOUS_TELEMETRY_CHECKSUM[0447]: 08477558d9e28f0a1ad0da1d288f742942c2254a35ceb4ee9575a47133ca5b56
# AUTONOMOUS_TELEMETRY_CHECKSUM[0448]: c7d7be730b98267470c38253167133cd42f7e45c388470673366e31df2d51a53
# AUTONOMOUS_TELEMETRY_CHECKSUM[0449]: c66ac8b3f6ef8de7cb21a91c7c9377bdbf4ffc53da8fa066d986c8b1dd542e33
# AUTONOMOUS_TELEMETRY_CHECKSUM[0450]: 8649c00aedd48e54083ee857c20d15938fd6dac8a43d7d5ce3a8b2e7c2418d53
# AUTONOMOUS_TELEMETRY_CHECKSUM[0451]: 263fc61ce2243c61fd8d0ef4b89ca711f4f1ea5b9f119088e840d3e4b0cf2e52
# AUTONOMOUS_TELEMETRY_CHECKSUM[0452]: 521f5f165b8d97e44bbedf7ac0f297ef1183ca2e522e924482239a814690ea33
# AUTONOMOUS_TELEMETRY_CHECKSUM[0453]: 24c9ed961ae2186dc002773eaf086c8ca18f5531c386b08fde7615da61d1fa4d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0454]: 2e2674d2137ededb65a0c75cba4b06c7f709d96860ba3bd17b09b911f65645dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[0455]: 4650b7900cb0aafa4a996040d098291968c14f276b9db317db77634bdb25633e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0456]: fa8bc0c46ffb8eb8bdc54a1abe99680ab4f77ee11799e8f5d6236c8f9906b5c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0457]: ca3414e0e83a72c20f3283f3d34f5bdfeaadaf0e9d015813644eb6dbd35912a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0458]: 980a055f43f9aa7d2ba83a9dae828964cd0d11fdbdcc2a7502db6692f4f1092a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0459]: 22169f29fe1e302365bff3fcf8f53b1533a24b809bd871f3dfc4f7ed56ec98a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0460]: f39348c9a739a56da69b0f8d082d26e2279672b1f84d5bb6886671cb62e6bd98
# AUTONOMOUS_TELEMETRY_CHECKSUM[0461]: 0049a3a5cbca1230bb32fb11c8d7cb5cff46d82a8e35eaebbed6a12cf5f94dae
# AUTONOMOUS_TELEMETRY_CHECKSUM[0462]: 6c53e8cda08f4903a6e6ff02674b215ba880363e5001a937bdedf69807e30de0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0463]: 038bcfed5c51759f0414cf3769d7925c668da454c7c72afa840ab041dce1501d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0464]: 4acdef092b7ea49a34733fa3f476d28d9e1e6bf842b849b7c937f5005bbbb43e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0465]: 69d153af14f13181438c9bd207ed364e988c5177e581dbc3a14226de517fdb35
# AUTONOMOUS_TELEMETRY_CHECKSUM[0466]: a3fa7b39cbed2c74d7e5153d32bcfce9028b11d264f3712fa069c4c7cb554eee
# AUTONOMOUS_TELEMETRY_CHECKSUM[0467]: 06b67d32696bbf4250df08b90ba4851c7b0f30b9e4377c979c5d8961c06d361f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0468]: 92a2b36342f6c3475bf81db3996a5c3268a8d85cfd6dac9754c2943c4c583dce
# AUTONOMOUS_TELEMETRY_CHECKSUM[0469]: a35edc92fbaee2d38a55dd1f7221dda08e6c0869a23a13f7f61cec2af2fbd1a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0470]: 825045e8e5c6a586f891a0a8a658fc5a0308c0104ca0323a9370b40a636d0607
# AUTONOMOUS_TELEMETRY_CHECKSUM[0471]: 687b940df558761d2114847d3ecf08165737f3879b81f6c5b017a366a7049148
# AUTONOMOUS_TELEMETRY_CHECKSUM[0472]: 58a79b8649c22b08763bb8f50c41be0f8337c91ce0463b8500f8a3c0c593565b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0473]: b4c49376a8edbaaded71c57f9ab14b7b201d8d6143167632d7b1b800c553dcc4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0474]: 3e37d6478a424f9219113818ed38d28e7ed7f48e41bccbc2f2f189b951a59e06
# AUTONOMOUS_TELEMETRY_CHECKSUM[0475]: 1d330515f335537f3eedffdbb7e2eb0df204568928cf9220aea1002f802ebbad
# AUTONOMOUS_TELEMETRY_CHECKSUM[0476]: 6b2e332e4b83a9cc71fbcb1e032e8d9d2166306661f4efa63ec808e30d8592ab
# AUTONOMOUS_TELEMETRY_CHECKSUM[0477]: f64d4bdacdfa42c20f0f4b2860a2a8270f04ba0b97babdb6132ffaeec51b526c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0478]: 614b5420950133264cd0eab830481821b12115f8df0def69cd549fa49f77845e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0479]: ed89c3c72d095fba95992fc757691502700fc3533b07e597fddaeee715fd2e40
# AUTONOMOUS_TELEMETRY_CHECKSUM[0480]: 8e12d41b42d4212475f7eb8ab0d6ae54cbb1ef0554a286ca4589242e77cb5d96
# AUTONOMOUS_TELEMETRY_CHECKSUM[0481]: f2da3e8174a824492b4e498515715e4461fac4c69d99c4a646374385acce0ffb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0482]: 1ec429a4df0a7b83a577e70d3d85ba8c544129e147cffc82f61f121e69b8a43f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0483]: 6b9659765c8732f63662ddb05b9f828820d7e34cf38a5e5a2095228f0bd2f45d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0484]: fd27d84ddef43e02ea2584eb2dee0ac8d8ed0be670cca9047b98cb757a54fb6d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0485]: 999910d1d9684d2bd9177100c8f031c1b9f582f8755f961208a6227d8b2e3a4a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0486]: eaed1e1fdb2ab3657d1aa7dee4d31a2a8cabf8e3a419019bacae36a445c0a083
# AUTONOMOUS_TELEMETRY_CHECKSUM[0487]: f396e0e2c0b140840cd1c64856454a24e3431c156000e8ff3d38fcdf7ded1d07
# AUTONOMOUS_TELEMETRY_CHECKSUM[0488]: 9caf73940acc3638d0ef5347f4a2e745eb7257e06d0dae2c371212090e59156a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0489]: cd3bae8f0f938d2cd8d61c12af15f4aaa9d792ab64f0695948a242419746314b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0490]: 8b2ea51472c053fdbf586c8c49f1713551b593bdd2c93b113d9c3a38c085c2b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0491]: 3299bc2bebb071eb0812e71a4780759f4b34754aaf0a2f73239ca0070a8c46f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0492]: 401a2abce885e0835a7c2374f29dd39692a2c26c0f61cdacf90ac957a799a350
# AUTONOMOUS_TELEMETRY_CHECKSUM[0493]: a26f5ad54e754176448c9a22ed24e4e018b18eb678ede034e677b2b9835f54d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0494]: 9a124a4cf6b3bd74f205d71edcfc24d6972d93fa72c9c61806fcc4314b082696
# AUTONOMOUS_TELEMETRY_CHECKSUM[0495]: f4157c88bbea66c8f9c59acef47abf0df0384c668a0f2c78ee878407148cfd3f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0496]: 66bff1d7bb5c47be5398c01644cb8c854f114cdfe395f651fc07200abcae224b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0497]: 28cc281d18cc4379bb3839c397c44edd943d34d3fdb347b0fcd10f4d15811ed8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0498]: 3d74a00a57a978f523b4af19d3b3df6b2de458d4525970475e794df2611921a3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0499]: 9c614bc7b7ed685fdca21798b0c4c51a4ee2750d63e8d98abf64a19422575036
# AUTONOMOUS_TELEMETRY_CHECKSUM[0500]: 05b6483f745edfb6edcb64362ca5a430d32ce84345ea3550b87dbba9ba84f8f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0501]: f83a9e01941f83374bb8ca7640dfe01beb912bb2b2ffaf89347fea331beee243
# AUTONOMOUS_TELEMETRY_CHECKSUM[0502]: 9658dbc9aff55b73ef9f06af3e00adb1ef0aec0890629654e6c2febfab4b646e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0503]: 768d670723a88918a5840a25d2b093ca33124656ec20405275f1b0453458934b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0504]: 18e6a2c7f31956b8a561e7a4aa6aa45c0b5f76e909fad87b7e53657a84b1fa9c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0505]: 27054368d1a51038f8da25af801550d4579c9bfe2f6b4c6eed6744bfa0d9508f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0506]: 15cd963047043a4b91749858e10df100d33b9b35d8adb251be23e76dc9dbe374
# AUTONOMOUS_TELEMETRY_CHECKSUM[0507]: e9338682368693e5df2ab5d2c4db0ac85f0d527802a06fdfb0884019e8a41876
# AUTONOMOUS_TELEMETRY_CHECKSUM[0508]: f434203395243f68fb82c8bd24a4320711e4a9c2454b468b0b0e16fdbf4e0539
# AUTONOMOUS_TELEMETRY_CHECKSUM[0509]: 9eaafaa407fab4da25f816caa47132623ff3d7a6eac40a3bf89303308f1f8499
# AUTONOMOUS_TELEMETRY_CHECKSUM[0510]: 4389d574ab64ab20e49b840a5f93b897d53559c4220851fb6e6f0a62c6bc6d59
# AUTONOMOUS_TELEMETRY_CHECKSUM[0511]: 331995e677d146c0ffada820f827fd364deb167d51e1679fb44e71b58ff953f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0512]: af5136c2502b6ad65241e4ce1bab52e51f186f424925bbb7b0e53bfa375f8110
# AUTONOMOUS_TELEMETRY_CHECKSUM[0513]: fc65cd5a13575bfe3c10cd971f9cd623c3dbc18163db751c5911856cea6ef6b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0514]: 629c1c7282e3193b99c94fa075d1c3f48b2cecd31c7668e5f9011b6d3c8b6a61
# AUTONOMOUS_TELEMETRY_CHECKSUM[0515]: a458318e8ff66bae94486e149d526eb4981eb4551d2be9e01aef7ff612067462
# AUTONOMOUS_TELEMETRY_CHECKSUM[0516]: ac9266c02d7a9fa0138453b06590c0220777513d7c9f2efbde7c2aa2aed750fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[0517]: 32d8e1a7658f951a9a14f861d05d4498bec2c4e321757f93eb4c1271682d9fe0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0518]: aed9fc99fe7ff2b0c7f1d9c6060533135df7cd8eaa8688e79f34d5e023bd64a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0519]: 5a1d3a0bad3fa2037b0ed8a65672b6e8a0d291655f877ee93c33abae09f8c046
# AUTONOMOUS_TELEMETRY_CHECKSUM[0520]: ef6a1c30dd93b2336ebd6a043d7ae69128fdaa35aa41ef59d00cb2d50826f4eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0521]: f0889f32d0ca7bbe34a903af2d8aed41047159b9a5d30a0a6d86c72f7b5af9b8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0522]: d80eec16e1c5edbac2f70d454cf311ff31f8c7bf8b1abafd6c3c6dbb96002dd4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0523]: 26095f4635ab4e39cd0bc5d2de53a36486d1c00bb06618fc125f03dcc654db23
# AUTONOMOUS_TELEMETRY_CHECKSUM[0524]: bc3b435d9cd7e17195473b39252194477dc834ea56b951c94d1be636bd0e86f1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0525]: 350dbb92d8bccf082ce0a65a125474f7fab8b6abfbad49febf93074465fa5980
# AUTONOMOUS_TELEMETRY_CHECKSUM[0526]: 157587393336b0ce5e0127f22a3d6684428a00ec7e4e5efc2a74bb4c17ef195f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0527]: ad92c2bf4167193740449f45184a3c1147277364f8486b216c386b2c32c24b62
# AUTONOMOUS_TELEMETRY_CHECKSUM[0528]: 824266f814b441e8a6b4c62716b488149f2052045e635ea9b9bb3fc1cdc456bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0529]: f3ff4a34650a68e52ffb06d38caf151545b7042f7b0ce4ee118a2b4a9beaacbe
# AUTONOMOUS_TELEMETRY_CHECKSUM[0530]: 3729454dd60d8519daf2e8c3f3ba96d16326a2d0ef41ace64212278114295c52
# AUTONOMOUS_TELEMETRY_CHECKSUM[0531]: 1733b2e5dce3092f68437a094bfd44bc6999a8ca67db155c477dcdd3eac5e974
# AUTONOMOUS_TELEMETRY_CHECKSUM[0532]: 0652da6eb191a400143abbc390234216a54a586f0cd211006ae2dc0dc50cb105
# AUTONOMOUS_TELEMETRY_CHECKSUM[0533]: 2899b10a827bbee2ad455a9df9eb226e951bc58a337d458fc2fc6897ac2c2b85
# AUTONOMOUS_TELEMETRY_CHECKSUM[0534]: 48fd958716edc552bd1c181d18fa00d5f0b8d8acaa38b7aadc99952a0364bba8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0535]: ab46e646fdd3887a4c5b9fc9b653133d9bd13883df883db94097db3d8eccfd77
# AUTONOMOUS_TELEMETRY_CHECKSUM[0536]: f312189f632cafe5b1c819bb35e418470f1e192587d338901e0c40737fdc2b4e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0537]: b7dbcba4077d7384badeba6bd57565f2d5eab541afb01cc53c051e5e621762a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0538]: e842aeecb8922239a6618163fced6d33b2d72aefba86c7cc3c9bd5c010da1797
# AUTONOMOUS_TELEMETRY_CHECKSUM[0539]: 40362bd336443f00258ad632b8c68cc979743eca171a30dd3d2520c7be38006f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0540]: 552e7362275fdf50ec3b0d49a55fe73802b9ff05eff298375a6b33e4752f7fff
# AUTONOMOUS_TELEMETRY_CHECKSUM[0541]: 2dccbc1cafc4a1a3ee4d3aaae0305ba8bea76fd1336d0ccef7f9e2863f340ede
# AUTONOMOUS_TELEMETRY_CHECKSUM[0542]: d3c876112e3cf024ee296635942c0a641d2b5606ab719777384006445eda19d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0543]: bc032c8446ab0a9287099df7822023fca552ac52b52c024e53d7c6ac9aed14be
# AUTONOMOUS_TELEMETRY_CHECKSUM[0544]: 1b9e886e75648cd0aab157344d5f97bfeb824b4efe4ccc1590d83aa02b77d75a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0545]: 8b7799fae1110cfba23ec3a2e31569cadb35f7fad8018567ef4d6bdfb3fc3c38
# AUTONOMOUS_TELEMETRY_CHECKSUM[0546]: 3add72cb21ab6c546f0c59c1536efdca9c7b36cb2127c6987ce16cbb0ab85731
# AUTONOMOUS_TELEMETRY_CHECKSUM[0547]: 7e5cef7d077e6629382b4ce3fc42ccbfeabf311f88776762803019a0557fd9d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0548]: 3442ac8f7a9f90d0143c66c85a361d56b45ba2b07d6a33779c80368a6d0fa42f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0549]: 457b77b8d31e9bae3a7e6a834a96bfb7bb44db413d05dd18b0ac3d4280337a0d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0550]: df64fa84597fec7a122061942ef3a6475c63a57e509c72ebfe4c0bb0884e718d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0551]: 25d378c1e523484ac6276fccb525a9e1542baa32ea21284d901815648505b421
# AUTONOMOUS_TELEMETRY_CHECKSUM[0552]: a9a5d3e920e7cd5e69a28d43ec8002f12fc083c59313e17871713ac2ee418b4a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0553]: 45ce450f7785ab2f9ccc22abe34753ee2eeac21165f8beb906c1098e6f1c8b3f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0554]: 5602b509ea0fd64ca870db22e8f561935fa5a3f7c2076b48084b55c6a0bb3d86
# AUTONOMOUS_TELEMETRY_CHECKSUM[0555]: 66116cf801f54b5e9175f375b6d2df222f78e5c832379b8cd870779d6d2f785e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0556]: 16d5415cc9b251ab92cad838fa7427cb30a380b10f6cd22c2df4f26344d81e25
# AUTONOMOUS_TELEMETRY_CHECKSUM[0557]: acfc557db53e36bfd4105f16da8d0ebcb523805a78183bbfe6f5b77023c62e32
# AUTONOMOUS_TELEMETRY_CHECKSUM[0558]: 15a5869f6187a1e05a8a03ab60c7fb2a852ccf3c25da661f659b48cb45541307
# AUTONOMOUS_TELEMETRY_CHECKSUM[0559]: 86a1b9e3228bdf9a7a443590d0e39182909d0bc07bfd542598446bac7ca5e905
# AUTONOMOUS_TELEMETRY_CHECKSUM[0560]: e352421e088ae1723674dd1661e4bab9639eb0623f35f4a92770f832a1a541af
# AUTONOMOUS_TELEMETRY_CHECKSUM[0561]: 4e9570098532e0c6acff0a69b322a6cd4eed912c6ad32f361dbdd0f979f8b8e1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0562]: cd49c24e5661a985e5a5a3d691d1e716fafa68bfcf8aa7921c95be85065fa6b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0563]: a15e562f9fcd8ee6c8b135513938e7745e48b7993665ecd622ff2592fc9cd1f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0564]: cdb346ddbab1919bae6259177d4f845b735b2a95db08090dd053489f2db7614b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0565]: 91bbd6372fa97c980b17ca2cf1e5518e9a0d7e715db05987ec48509f9d07102e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0566]: 3870622c7c299219aa30ea2de67b4c4eb413269633bcaa19055b08de51d472b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0567]: f702a2fa9a515bb4937543a85ad98539ca96caad876553b06eab78934a5b7a43
# AUTONOMOUS_TELEMETRY_CHECKSUM[0568]: 9623b333b51ba68fd0b3be37a7455fe466dd7222705db66c35ddc38bd68578c5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0569]: e2d6e07344673db225b1e9a0423a50dd44910eed082177d80cd25b88863be408
# AUTONOMOUS_TELEMETRY_CHECKSUM[0570]: 7bc27c36023d4fcdefa371da1cdb930affa3c152eef1e8d99129de8edf3357b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0571]: 832f6aabeb1440490eb06bff30a5a841983a4cbeb6f7076bb5d1fc4a9d05b7cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[0572]: 73b8de98b55af05d3bdac59cb5c2b2f877d10dc308174508d48113ca29050cde
# AUTONOMOUS_TELEMETRY_CHECKSUM[0573]: a4980fec8a16594ab5ad634dbbcb12abd3816e072590c7a6b45b450bd2ef1915
# AUTONOMOUS_TELEMETRY_CHECKSUM[0574]: 898a2ff2101e8f233c0f73f8a38408bd6ed0ecbe49fbb5519a436354b28082ef
# AUTONOMOUS_TELEMETRY_CHECKSUM[0575]: 1253c0fc42fb07fd89a3e2b76c3376e4f379cc15c8e3a66ce3daca3153c737a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0576]: d9ca6bb1aa7866760bc805bcd04331aa0adf9e1ee16d154726162eb5ce91e101
# AUTONOMOUS_TELEMETRY_CHECKSUM[0577]: b0d450393de3df83353233f043d3c9dd2f8e51af0a0a922188f31a36ea888202
# AUTONOMOUS_TELEMETRY_CHECKSUM[0578]: 5bc1c97aa0ff2b0a9003a8d642e07596744fffd30d5a5cd64280160df1b00797
# AUTONOMOUS_TELEMETRY_CHECKSUM[0579]: 277c9ddb0550700fe4fed292266231676b2d5736a1d222488bcdd818ccd0c487
# AUTONOMOUS_TELEMETRY_CHECKSUM[0580]: a7398b8595908d2f20a90c3cf4c1e008c271f8c0e8331d33f419e4964fb7cfef
# AUTONOMOUS_TELEMETRY_CHECKSUM[0581]: 1596a94483caa35b73a4d9ddb99bcc4caef1448e1eed26761a647765794bfa29
# AUTONOMOUS_TELEMETRY_CHECKSUM[0582]: 131f7ffb9943cdc8b75b38f2be39301379f19e0b8d306751b8066c3c372c52b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0583]: affa41871186c734db409dd1bba26c147fefd4679bc1f53c6690ddaae9ca32aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[0584]: 8fcb6ca72ef82b1675b6fc3f9756d63a8ce3c4cfd60ef6894ed9d608a3d669b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0585]: 4df9863fbdf1893dbc2f8ca39eff0b8b15185c103029931b3663fbc6a1b5c026
# AUTONOMOUS_TELEMETRY_CHECKSUM[0586]: d4ba97fc4080b1dd7e238aad8ba2cd6d6923418ffef47048ff4fc003e0bed630
# AUTONOMOUS_TELEMETRY_CHECKSUM[0587]: 83736b3445626fd4f90f8aa1d883a5b180e2d01d2e875d2e9fa94cbfd8fb3204
# AUTONOMOUS_TELEMETRY_CHECKSUM[0588]: c3422ab947939ccf0aec32fe3a775d5bdc25fa4a2eaadc49f533381ec79b036f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0589]: c0cfd6c15dbeb2ee5bce27079047ae04bde0f52409410f05691442e77dd7096d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0590]: 9fd8d51dc6a96f44c8732a7eacbd054bdeaa4b8555019822f8deaaa918a0fa01
# AUTONOMOUS_TELEMETRY_CHECKSUM[0591]: 518bde34a7dfd9d3205e3e44c76413972a18787a10f66bb790f022238af7535d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0592]: c8296bb4c75a2e08d27860c22541fe7d748ae94b6f072054b95603dd85175cb3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0593]: 28801ffa90315ef1d7706662ff724da68b902936506349a1d262651e7c8a6cf1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0594]: 642eb072b3bbf4bd29578e70994eb87ec50a3031296f9c3282ef58eed9610a21
# AUTONOMOUS_TELEMETRY_CHECKSUM[0595]: 853554909a5401b6d7935c8e67961a96c6b1db814a38f9c7a9d92e88220ac212
# AUTONOMOUS_TELEMETRY_CHECKSUM[0596]: 298b1efcfa1011073c3890aa8f53111e5be15e5aa4630dc801149719527cb83f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0597]: 31f114ba30f00f532219942c7714fc468294767dc5cc01930f8e4ccc99ad0bf9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0598]: e911740d37b9a495b76ca37fad8a9de350d6911c7c439dcbd3e22ef206dc7290
# AUTONOMOUS_TELEMETRY_CHECKSUM[0599]: 2409bc55fb7c2a78d0b3c03f75af81ffa9e8e317be1989739d1efafdc47d29d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0600]: 01b0ae7b7a04bc26e3f989089260b058a4b918a3636a50c75b15296c6e4e7097
# AUTONOMOUS_TELEMETRY_CHECKSUM[0601]: ec41f73daf5dde4663a602b04387908a4a106a4daf6dcfdf16c48319c80ab178
# AUTONOMOUS_TELEMETRY_CHECKSUM[0602]: d1d0946fab794727472c9b5b0e83545b0e4f274bd8648c791333d634914d4ccb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0603]: f537b7c79ea99ec53bdf10b212abd27a91c9d9322737e4d6720ae3b07e85a85c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0604]: 266a9fe9d8359bae60c1df9035675d57408f7c212cb87184b4c7ffa52e90fff7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0605]: 58acacec297dacb3294d96d529af1599dfb1ea6aa90a52658de94ebecee057b8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0606]: 6f89993a3ecdbc2daf758023b0daf447bad77f2ba2c1267000515633b5607732
# AUTONOMOUS_TELEMETRY_CHECKSUM[0607]: 9bf16df1ce4130f37b84e65388e8bbd39cd363e0f74679bbc080c73243a3c960
# AUTONOMOUS_TELEMETRY_CHECKSUM[0608]: c5d92d13e163063156a5673db465519b8add1220908053caf83a2915b2ec8f0d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0609]: 24c44daef89044fd2cd4c5be79adb16ade95c1054f0e181585a831de1290de59
# AUTONOMOUS_TELEMETRY_CHECKSUM[0610]: 5f37bfc1f60a2fde46ea5144d1f68beac9267af83c5eecd090430d67e9d9253d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0611]: 41d5acec0be8ea0c02b5faa22b313c242ceaf83e02866e3e05a358a0f3ace308
# AUTONOMOUS_TELEMETRY_CHECKSUM[0612]: 9e1956d45cb1bc13509039e05f0c9eebd3809603d2578ce53f699e7a71935e88
# AUTONOMOUS_TELEMETRY_CHECKSUM[0613]: df4e730efe517f1f45fd5f4e492c8115214ffd4f4102fdfbdc7989b6bbb5de6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0614]: 54d822ffea48a9f8fbade12b8da4598ba0918aa150ea862996972e6fe9ac5888
# AUTONOMOUS_TELEMETRY_CHECKSUM[0615]: 6f4622a00db382a31af865609cc92eda72d8f3e7f2630f8135bfb6a4d61de415
# AUTONOMOUS_TELEMETRY_CHECKSUM[0616]: c60e00d759433725003a4975da5a1dc3b5579874a901d96871a0521af80dcc5a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0617]: 805f602761fae2b9ea59361ad386b15dc23eee64e264f65c9f2f312fb3cf2970
# AUTONOMOUS_TELEMETRY_CHECKSUM[0618]: 0a98598c580888b3a93de4b0191cee2ff12d67c78a602d7d9ef172fab02209e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0619]: 0ecb3d8b41362e092b6ebf1f4ee7a3338f98700786ae38895ce8971dc0bc1852
# AUTONOMOUS_TELEMETRY_CHECKSUM[0620]: bb10c91119b353a7ccff584164c6baf57befeec905c90fe6e22bcd7f5cbabfeb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0621]: c17d4556f205c7899aac88d18fc39c3d383040cacc00e4d965c15275e77d5f16
# AUTONOMOUS_TELEMETRY_CHECKSUM[0622]: a58258cf47ec5d94d5077dd2836fc00e6632b1842be542bfd696f3bbc5cde606
# AUTONOMOUS_TELEMETRY_CHECKSUM[0623]: 8b2aa5b0ede82ae2e3a8824ae3cd8990500331df829ee2af7ce1decb4b0e9980
# AUTONOMOUS_TELEMETRY_CHECKSUM[0624]: ebeebdc5708301ab8a134f32f6f1370e502b93eadeabf7187dfc3ad6fbb5ef05
# AUTONOMOUS_TELEMETRY_CHECKSUM[0625]: 22d426b0ea12b6f59dabd23386319aa92b2d3ea8c1909dc39091aa46250a78fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[0626]: 29d29e87ffb88fe3bace05e11f69684a9e9eff0f5170325ba3fdc2cdf089e8fb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0627]: 68727bd478f8ff4ffc8641c6e7f1efcae8a60c9f493f444493f43d9be833036f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0628]: d225eaffeb7cf8d20743a30b8e06dbb477e546f6d804cc43b61ac04497a644c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0629]: 9eda84c8a3806294abda444a3dbc1f5f1c30d1fca1d9fc7976168110a33bae97
# AUTONOMOUS_TELEMETRY_CHECKSUM[0630]: b8d60c7befa788b10442bc2464dc5af59f7445b9d815384a9b9bda1020c40660
# AUTONOMOUS_TELEMETRY_CHECKSUM[0631]: fbfb52e09f0b651efd15b0b53fca229c56e6c811e1f181e430abf08000d8695e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0632]: 430b11d36ba99ea1797c47fa4301529fc4cf13a5dec2c1c7ba3a96a5672832df
# AUTONOMOUS_TELEMETRY_CHECKSUM[0633]: b0216ece047403a0eb5d0e8067ac71109050c096086bbc60b541076f4a632069
# AUTONOMOUS_TELEMETRY_CHECKSUM[0634]: ebdc26dd4838968420e1422e88d393e286c27090b559777e38a753c97706427f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0635]: 2aaae2321e19414ec3eeefd41d293ee5242685e80c04cef98313b617e54c061d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0636]: be9063108b4de5383df291b227febfb4ad98cddf0871f7a1256b0ed7783f4864
# AUTONOMOUS_TELEMETRY_CHECKSUM[0637]: 760c01a50f25aecdfd1ddd205424caf23d242376181f63315f986ac10fcdd7d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0638]: 6b4e08b8773014e809ddd8f78824dd6aabf804562551b4eeb75b6a9e13acb417
# AUTONOMOUS_TELEMETRY_CHECKSUM[0639]: 358d3bb1d0a75f431721e1b7d2dbfeaca878f5c77e6d6b25b318a0a545d909a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0640]: 173c62516048d95c3f33e6e635f932bada147c366b0f92cb201f62e91f7298fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0641]: 580b1874515bdd7e643332c17b0ae79e067e88938fba0ef1bdcb0a94f016340a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0642]: 66b5a1d7fd12281408c88b0f039c224c14cff3c2db9ecc0c8346928e36a4569b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0643]: 05667754e87672cffd021c4d1d2645507793f6f3e566f80ca6c924f43f724b89
# AUTONOMOUS_TELEMETRY_CHECKSUM[0644]: 3390a677d1caa05673edcf2ee6a1b257967eb59d3a62b9dc3567ae66d735930b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0645]: e7d6144d7bbeca4e82ae3623c00b460abb7867a350e4633b6674bee95a14fbe1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0646]: 96e30155d8a00ed471d412a9abb5135293e559266f13976cf1889cb2ffea9df1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0647]: da91d3029d62fff921e3ac5531154800560a81baaf3ba7646c9e08f65488f8a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0648]: a6205a14c9ab471ab9cefa05870a3b99219b16888bcc517710988a03359a4022
# AUTONOMOUS_TELEMETRY_CHECKSUM[0649]: 2a2427b0254e44caebbd30f5ea84e2b40528156e074a52f83edf9092c34b7359
# AUTONOMOUS_TELEMETRY_CHECKSUM[0650]: dc57511022bedbd39fc219740e288006a4cee30ae1491f4e1bd56769f0399120
# AUTONOMOUS_TELEMETRY_CHECKSUM[0651]: 8773697482301819b0e994f1b2f976bc3c2db72a5a3cdd7a7ce5bcb157a9c74a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0652]: 30c237e7f627dc5eb08b973d601a710551791c6c5c4faa316487b835c22902ea
# AUTONOMOUS_TELEMETRY_CHECKSUM[0653]: c465818df3f1c23767a9d019b257c57bebcde38ed31f69d688f6b39c2502055c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0654]: 387b61de4f7f5b2760f8ed8f5b533b42a997a9cd7cd7af4f33d1072eb6633e6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0655]: 62384e95c443018d4c5aa1bac7a345946ddc2ee4569fd1b2d8147c5f341878da
# AUTONOMOUS_TELEMETRY_CHECKSUM[0656]: b3b60f6ada4aa4c93ddb7128d1b258d50f6327afe5cfe7d3f297cb769cc1cf2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0657]: 0d9838beed9d3d99dd5f3ec21705cd10fb114c94cb9abb815e14bf39b8b7e1d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0658]: f9954a9cd1c61976c3f7167236c9e8f559b1bffe4bf9004aec93fe8f068f15e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0659]: 9bbfb9230800b6f13e035e69fbfe1dce93fe88f5492aef002adcb844c4bd1747
# AUTONOMOUS_TELEMETRY_CHECKSUM[0660]: 32a921c8b2f40d01ea0bfd1188d3183136d3ad3cb06fde1afa2c08b67c55b756
# AUTONOMOUS_TELEMETRY_CHECKSUM[0661]: 273f02eaac6f5e1695fc80132074c83ec57c376a8fca3e307dbf739ec6629009
# AUTONOMOUS_TELEMETRY_CHECKSUM[0662]: a5b640835aa13c53fd2d8b5169de474530e5e57ab29ba3654bcddb7b3088d504
# AUTONOMOUS_TELEMETRY_CHECKSUM[0663]: ddcda5539d1080a92562bd28f903cacd39c902fc75ca446ec98c80ac3800b28a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0664]: edd05bf83d953aa85f856c2aac78f6951ca180e121f2cd52afa2c4f2bd2c1b0b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0665]: ee52ab43e71c5e488cf266cf59e52e4272cb8204c90d27c2a8ca127c8f0e9d13
# AUTONOMOUS_TELEMETRY_CHECKSUM[0666]: ecd9437814455522f3574fafedd1b782fc1995e5e75c1ff120b84c69134c7c2a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0667]: 9f982fb60aa3f29ba2e03d588d94ba135d4ec823864657965a1a73a7c5c66839
# AUTONOMOUS_TELEMETRY_CHECKSUM[0668]: 561e72e7a7f016bcb1410b2f18f95e5e1025fa8207f3e4bdc550769d448cddc9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0669]: 2197f96803f20ff7654d695a8c8e5bae5b1a52927479f552e6428948d5fe7c93
# AUTONOMOUS_TELEMETRY_CHECKSUM[0670]: 721257659139166d6b4cae4d393a3ad9a5858ea9988c07237e892cbef3e62f2d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0671]: 5f1ea16ade3c91f9620abc54f60afdd64d8774e1b7957ecde4cd729521e38817
# AUTONOMOUS_TELEMETRY_CHECKSUM[0672]: 1a99fdef16cf918fa253663611f45b9c89ffb5334ab2ba269ebc5e79cea36e21
# AUTONOMOUS_TELEMETRY_CHECKSUM[0673]: 11eb0f63ea885eb11df647f2eb71bf1090d6494273b85b4ce44ffa6f9c02d982
# AUTONOMOUS_TELEMETRY_CHECKSUM[0674]: 84759cdb9eee4fc2ac7b4b5a26c0206df9b6b8fa90f31bbec6ef564d479b3290
# AUTONOMOUS_TELEMETRY_CHECKSUM[0675]: e20042c2155b59f6e302d35bcf11dcbba4e60b0c1226a3427f9c50f74bd3a48f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0676]: dad8636d3149ad5ded4639c76973050c470672bb6bd3d606f533e179ab861dd1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0677]: 9b525c72e8cfb34ba9d9927ec1bcda44ab109db02b18fa1c7265e740e00e191f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0678]: 01b0fbc562e9346d0194b24d290471824da9a5ee1c26903d101c983f26d03977
# AUTONOMOUS_TELEMETRY_CHECKSUM[0679]: 5ac26d0059d498c8808cb5f5766937f8bf11448963422b160048575023c0b4e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0680]: 60a36039e09bb833440564641c0b85d07b894373299aad1cda4a9d71917236f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0681]: b6b49c8789031c9b094c20439629fa2b0585da8b5463a0cef118df2113270b5d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0682]: 65b69c59c0d410c3b00e7860a742db74a5dc53b35961e4de189c9f6af0736b2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0683]: 7b4360266951b0036504bd3ae23f2c0ead7f8657f87d32520e6c0067c9202cd5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0684]: 0ccfc229c8eeb60f41e89ae5159c3d5940830e704ede9b64c2bf1019594692e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0685]: 32496546c3eb5b28a84cd28837368b45eb713fc260dcf601cff472449d3361ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[0686]: 5042ac72bba77e5b59ed8d7043d4f5fdb451f8cf954df2c920e6d4388e603372
# AUTONOMOUS_TELEMETRY_CHECKSUM[0687]: 918ba5d6ea4ec8c2afaa4625860baf303b71b9b8c91c01c9c04227bfaea505f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0688]: 94834696be436f3ba8c1921a71c1e670c5da5c6f2bcc6fb011bfa34c8c6c8d83
# AUTONOMOUS_TELEMETRY_CHECKSUM[0689]: 3780912609c76ac75f7c18cee0493fb43599a9b01719d04298fb142491c9d600
# AUTONOMOUS_TELEMETRY_CHECKSUM[0690]: e75b5872824caa606009f39fc1a33a4bde5e2885de5408df3772248c9f2b5cb3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0691]: 282581dbd8dc435867ae8e94ab9e603b910a9e5b047edfadac86d964ce98c9e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0692]: 86d5d00e7f91450cf47956b7a1d66c6def452d8349a35bc5caf1b6c733e8bc9c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0693]: 3d3eca1aab5602562fbe5b474032ebec589a18b706c7eda4cc7122a1b37f2bf6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0694]: d2598e7b430b7b8a8550a498279a61690a26357fbec5197c9c26f23d3d07c0c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0695]: 2038ff768a6647537a43701e39721f2f491539510503307aa9e25261615f260c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0696]: 1ee640f940b311a5e92df55c5a8540e762b3667de7b954c899209b47e7cc3ff4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0697]: bcdcf665813b22ee173c57c11ac010921f8f02413d48f12ffb584d0bab7d36ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[0698]: 84e232b8e70f51c38546f977ccf11b9d7793e705e747eaf948fa470106b68d88
# AUTONOMOUS_TELEMETRY_CHECKSUM[0699]: 6a313b3979c780892c9836cc2f179ad5400f8c174517ce22641925f7a1866d8e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0700]: 792364db56faa817fd422a1d655166436e11d081c57976548fadb7f4c84b9934
# AUTONOMOUS_TELEMETRY_CHECKSUM[0701]: 46c0f61df0bd1f9fd3f169a0a793058abce64dec2516136ea85d097b7b5bac9e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0702]: 024798cd3394defaf8901cedfe7b4bd5d8c9aadd78cdee1bb36f82ca0b2db8f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0703]: f8061c184122da669d664c5a7358d74ba85231d1f88ec01f145c389f583607ec
# AUTONOMOUS_TELEMETRY_CHECKSUM[0704]: 8aa027a5c66aae0bebe579b81ebe0c6682a7d02af1c168f60a04e2c08526d953
# AUTONOMOUS_TELEMETRY_CHECKSUM[0705]: aa5bb5cf28d7415191c017cee70371428ef19481f200f86c8253e47013ef43d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0706]: 487efe1443a0f3f383d9c4fa62ac4fb772b76e72db413e9e25c1ab1b025c7a14
# AUTONOMOUS_TELEMETRY_CHECKSUM[0707]: 236a8547ba04aab6250269a531e645a1b37194e0976f64450994df51bcdaff86
# AUTONOMOUS_TELEMETRY_CHECKSUM[0708]: dbec279ef9c95b3ec55c3b49b3cc17eda72efcc7087d182e6b221144f451cdd0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0709]: 3a901e9ef19cd332aeb6d27ab43100e0d23032814689fa98b7f6c1ef046c3d92
# AUTONOMOUS_TELEMETRY_CHECKSUM[0710]: 74e048b58327d9b95c45bcad9aea2a22ec59c280162b5f6d2c34b0269167de49
# AUTONOMOUS_TELEMETRY_CHECKSUM[0711]: 1eecc10b5d536e518c09ba456afd8457555c214f76fc61ab48735b370ca5c6fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[0712]: bdbc1aeb5a38d87b6f8659436f999f072105b9e88a1aa592c879dcd1bfd2308d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0713]: b123857dc7de5631d4b7fe1cd0a88d547c93cd1e687fce3029b06dad5e090a1d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0714]: 92ee3346cacc90fcfec6ad2eda3be46c7663c704f70a2756f266377c3cfde5a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0715]: 999754a21f59b8cf696b9cebebd2b3a3404eb36e0c79ee3663261b5397c892a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0716]: deac2aced59b3e7c209ab3a265bafa8b8adb2661215b37399ae4c4cb341332f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0717]: 47e840c0d0d0d3c56c618b2d0cb97e6789c269743de32ef2e50fe90e2a34f792
# AUTONOMOUS_TELEMETRY_CHECKSUM[0718]: c2ce59c6879ab91abfe18b1694470458bae56d97cf8e193626e211466f026540
# AUTONOMOUS_TELEMETRY_CHECKSUM[0719]: 6df4f5fb232191661727c0a8f7ccf1d20f5eca022b2b1d3e334af88069edc1b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0720]: 3234d649ddb84be4f3c439730a0a3db340f84089fe195fadc83e06c92bbb0c76
# AUTONOMOUS_TELEMETRY_CHECKSUM[0721]: 66166ee70ddf0f19627f2c20ef11adafb442fc6595365bf9a539aef540d3136c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0722]: 75d8a77ec7346614234bbf1cc8cee21607473aea978d49dc6dc680eaea3c6c84
# AUTONOMOUS_TELEMETRY_CHECKSUM[0723]: 6cf84465e27e6d382b3764a595b45d58ccef05c39142ede82b8e8aca298bcda9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0724]: 5d4204deec345646f3243fdb46d3e06483fe00efd30dd118cc5af9e33eb00c42
# AUTONOMOUS_TELEMETRY_CHECKSUM[0725]: b6501a2d2721326d818c676bd847096ec592f32667d5aff944157dab697c01ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[0726]: 76dfaa98d3069bac98724696272f401d65b77e17c7c321e6247619ec81ccfecf
# AUTONOMOUS_TELEMETRY_CHECKSUM[0727]: 31c60ceda1b0da2a1119d6c3c9cbd5c5f17bac4f55324f9a2d85adae6c4e2069
# AUTONOMOUS_TELEMETRY_CHECKSUM[0728]: 46b0a8b24a79ecaa7e4857a133f56f2ed3fb5e4a3cc59341f7a8676c6ae79406
# AUTONOMOUS_TELEMETRY_CHECKSUM[0729]: a6663dd60643e1805ec664c215905be2339b7cc56224c3983275eb824fff9cf5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0730]: 399170c106b3bbe0b60886875bae2bbe6112a8362d67db0e38d29df69c38293f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0731]: c58753c68cd5c3a1091f5ea6c485d1451c7878bff9e89599659bebca8b0dbc4d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0732]: 0396434514747c65653de3cb9a10d7bd90aed628ec469be52bed51aa9e104a2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0733]: a5a7c689bcd0725fa71649b99284701a5613c821805bdcfb2232a70b4df79fb6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0734]: 90de4445b101fcf7d7afc797f30fe1ddc4329f7037e6fa9e8eaaf2cdeaa439da
# AUTONOMOUS_TELEMETRY_CHECKSUM[0735]: 5589bb272190d3f5d1d8424088d359840b90f0e8a7c6b24006db605d19f4d2cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0736]: a2a8c9680e4c6126949d5e56072ab68161c36f476fea5159407d2227bc06b94d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0737]: 6a921470ada72efd40d8474ab1e30b61ffad31bc01a15137be173009b537e418
# AUTONOMOUS_TELEMETRY_CHECKSUM[0738]: dc50f72826ff3d9b86d9a0b2ccd727ab9c6b5dfaad75d0535ef7732768cbb638
# AUTONOMOUS_TELEMETRY_CHECKSUM[0739]: 50395b4ce9225521f79997a14e543723bd043b1bbf5a9f4d86226ee400bc3407
# AUTONOMOUS_TELEMETRY_CHECKSUM[0740]: 3d4233885e15b401ca80e1d753aceeaba88f48e5ad94852bc5a1f2cd460c0e27
# AUTONOMOUS_TELEMETRY_CHECKSUM[0741]: 5cce6e1118d6666ac746269875b7eef9fac78b6505259fa01c04bb6ab2d274d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0742]: f84cc2b5992479d99252f626418dd1bfe20962c75d05390f6ed2aeed3ec4b000
# AUTONOMOUS_TELEMETRY_CHECKSUM[0743]: 198af3ea4d121856cee1537314666980bec029a3b9d066160608cbcbe1ac1f6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0744]: a13a31644a40ea81bfc36b6611760bd09c4b6eca9c1aa9c43e9260f5fe8a63bc
# AUTONOMOUS_TELEMETRY_CHECKSUM[0745]: bf4a332847cc3de8681b21a2251cdaf5254af043e7365965921141ed95c8ae87
# AUTONOMOUS_TELEMETRY_CHECKSUM[0746]: 50b36d5eb41a21a496d302fc06fe480fd5c28fa891b9640e6fcbf0c45d6104f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0747]: 905e7c1a86bb94233fed9b8d0c7db642348b98f98929c69e5482b10caf7085e2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0748]: f52db3f76942d1c4370c9cf66675c9cc17bef95cb6291a0f2523171dee974fb2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0749]: ef4e2a1022f16c1f6e6f5f8f26aa67a80e362d278b91e8fa5251b225dc55ccef
# AUTONOMOUS_TELEMETRY_CHECKSUM[0750]: bea2549abe924b448e57473d7b4917dd4cf7589ddb8a79c8fe285d16e7f527d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0751]: 63be80eb498b0f586b06227ab0064c110adcde2290d04b08e57c51e8f99922a5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0752]: f5c6311dd7d4b63dd63a6e841b9cff731270abdc4cac071ad403e6455664d83f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0753]: 0fe20528fd84642b53bd815f5e39b0671fcd53cf4d63cdd5949a99a090fbc26f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0754]: 982c43aaeaac2c653cbe5572c39c7b7951422837df526b7db130e1e534de525d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0755]: 3f6658c0cd3fdfe21b0928ce18001c9feeb36b3afcddc6d5076bfcea83829477
# AUTONOMOUS_TELEMETRY_CHECKSUM[0756]: 501413260ebbe9a1a03b69cc266176a8ab1e651e7cd01a78d934751ef540ddce
# AUTONOMOUS_TELEMETRY_CHECKSUM[0757]: 26d96b61269c551ca967e922a0c400d894f91850004acdd567e370a7773db0d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0758]: e926d330f4abf24404cd385fd30af92b23dd904322c25b958704793daa55eabe
# AUTONOMOUS_TELEMETRY_CHECKSUM[0759]: db9b64dcfb266c35e6886acbb578bfe1297a4f1f645b9d0a7006235f1972751f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0760]: f3f81b8087c3a822dc36170df616d268ef79ac9840a7193c907e042f5ba40eb9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0761]: ba894ce91ecf19aa7976e4e69aa9f99cfa3adc8f4dcfe3d629fc1cee19a9f434
# AUTONOMOUS_TELEMETRY_CHECKSUM[0762]: 58e298334d30f38daa6089ffd2a4fba192a85b90000bbe73cfb61f7678b44f4a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0763]: 262fcbf2a13bd4bf56ab6439ed3b49017e85941acf84263007ae4107a225171b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0764]: a1fe1488215425a4a5438abf6e383f5d3eef1269161937adb1c960bdb055f30a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0765]: 9674946ae397f85474815c49a66f5b4cb2c512c32926dbce28f659d3c5f0f6ef
# AUTONOMOUS_TELEMETRY_CHECKSUM[0766]: b62705b5f6b7807563a9ca328d1d7ac2a3294b2eb9fffc15ed9b5c57fd78c1f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0767]: d70b7364475453ec28369490919ddcbe23d0627de65afb5da5d7ebe3f4edd464
# AUTONOMOUS_TELEMETRY_CHECKSUM[0768]: a4da93d827c43f09ae7512e0dcfd8fd8b26ccd969a1d1a623535a8e65e805735
# AUTONOMOUS_TELEMETRY_CHECKSUM[0769]: 1394893bf1b3af99542aad3b327005a6fec47165627b61aa2c79ba795bf666a5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0770]: e5feb2a6ac494e032dbdd98afffbf7625f99f4771a3a1a1eb0bb30d46127a7f6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0771]: 4f8fa60236fe1447ab1e6548864cdd829e589a9ab32667d2d40da3db3372e5f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0772]: c640e1d82fb5bbc05da3e661698fdafdc512f8f4b47c7295f3765cc8ce48b72c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0773]: 1fcba3dcf079768be8f5df52d1dbd1381b46b962fc4ffc43e7ba151472232bca
# AUTONOMOUS_TELEMETRY_CHECKSUM[0774]: 79e906db592d314cedd531566c42d489f52814b021018c7fcdeece6a3a6deb4c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0775]: a4b43b842d87c02512422f0f6b285c9eb2121870a126ea1b890fb8072a3ba55a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0776]: 71901669e0ac9c510ebc43906ee34f902e6f56678fd78b3598417f7b9f6cc450
# AUTONOMOUS_TELEMETRY_CHECKSUM[0777]: 6a9f05203d0cbf53d2ccaa07a89c305c59900d7fa9c7f5b4a02c3d6e1af3373b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0778]: b3030a19d10243a478c6ce5b65f4321ba7bfe8cb4e082c8d41c77ccdfc52d57e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0779]: 0f3717a8f21901a896168191256921b72df1ff36c2c2314f4bc058b6d22b08df
# AUTONOMOUS_TELEMETRY_CHECKSUM[0780]: 68c931f38dad5ea9242f26ef9bc69b7ca97f1a3f059d443a6533cba35970b6e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0781]: edb3043b64064804dbbec2410c0ba8e26d53e1d7b20429909048e73f45f741f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0782]: c79b384e836696676c56d9e7814604166f1946429afbd9bddd7662d65bfc5aff
# AUTONOMOUS_TELEMETRY_CHECKSUM[0783]: 4e2717d6b7a12e1652c14ce8a21f99139c56ceedeca08273ecbbb6f96b419c52
# AUTONOMOUS_TELEMETRY_CHECKSUM[0784]: dcad3e5ae403ae97cee08713b895b5c39447f5cb0929356cd3088ae417cb0f55
# AUTONOMOUS_TELEMETRY_CHECKSUM[0785]: e7e79a8fa83e41d3a4cde11cc4e5f2e49aa0f3d409b51d5c779bdbb2b0e1bb35
# AUTONOMOUS_TELEMETRY_CHECKSUM[0786]: 37770114ac987b334bdca36ed50f26be683551875db112897b894f4b7311dd72
# AUTONOMOUS_TELEMETRY_CHECKSUM[0787]: 21cfb30669d8c8b545be0e856f3f49519322198be38ecfa3a994c0ebf0eb860f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0788]: 34c7a749d95c74af541bf3296a9693a58d4ea85153fd1641b52690b61fba5e78
# AUTONOMOUS_TELEMETRY_CHECKSUM[0789]: d1b19cd63401f6bccaaa2d0103cb2015227689c2a288e10c619eda03a19ce81c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0790]: d81832e56695d0024b86f1a8ec96e5efabd1144b27be42200c5118c3ec6280a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0791]: 2467017426843ff2a4c8f79f99a795d21d5202aa85c99b11e379e72453573b8f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0792]: d41cc51493314e8f24fdb6586b64175cea913a5c61f5534fbab06f70e580941f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0793]: 91158fc6085ef001b8f019f699695d1e871f91a34fd6f0ae500fa8305c54e779
# AUTONOMOUS_TELEMETRY_CHECKSUM[0794]: 533a21b2628b5c25726bf5e9fd7468ed54c366b00ad80dd9f048af8a4a3e8af8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0795]: a34535cc5fb96ee08faf7c9a917e0fa4c365ce26f7c3337db62857672d556375
# AUTONOMOUS_TELEMETRY_CHECKSUM[0796]: edc72a1a3092539eb785c6541123ecdba6314389daf85f0698f5ffb56e14b977
# AUTONOMOUS_TELEMETRY_CHECKSUM[0797]: ed314a2d7fe3d6c1f4038e1cbde77d001ab54697d346cf7a72dd73819c7e3a36
# AUTONOMOUS_TELEMETRY_CHECKSUM[0798]: f93c9a6581c75b9f483703c19dea451eb4f7caffcde5e54d517e99806bd3f2da
# AUTONOMOUS_TELEMETRY_CHECKSUM[0799]: 6338d9bb9ca55aaf551785fce08dea5145cef9415b29de947cce92349618bca6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0800]: 71c1392d266cf341f0751c7530c5810e91a2258f31eb46c468c7eafea9f43770
# AUTONOMOUS_TELEMETRY_CHECKSUM[0801]: 0c75df0f97d07271be1923c14a0ad9c0d0d265f479c449973a599c8a9e65e692
# AUTONOMOUS_TELEMETRY_CHECKSUM[0802]: c4efde1a4855b5b7e322b135abef056103d782cb2990143a776089e7b741143b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0803]: 21f58b9e839654fb8558efed411dc57bc7411ce686099bbe9db12bdcd8187c4b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0804]: 9db668a78f4a920616a8e0fd469349e52dbaae90b3e7cfc4100cbef19933868e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0805]: 308775d021d6969bb7b076908cd1e8dd305cc79819ec9bc618c0ef29addff9db
# AUTONOMOUS_TELEMETRY_CHECKSUM[0806]: b51f1dfd73f007ae7be083d2020f572c98dbff6eb05729fc65cf3eedd990e991
# AUTONOMOUS_TELEMETRY_CHECKSUM[0807]: 93e43fe10d8e2b123b39943ba3ebe77e98127eb2aa2f60d5430ff2e180e4531d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0808]: 31cca7ed14b231377dfd76ced377ff60803491cfcd28f383e7d0fa4626bf6b86
# AUTONOMOUS_TELEMETRY_CHECKSUM[0809]: 6ac03461c24e4b82cd787184cfc62f43248ad53841e281321e651165f08a57cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0810]: f8473ebfe54092d74387b51f02969aa593450339ce871fc718a81236dc449f32
# AUTONOMOUS_TELEMETRY_CHECKSUM[0811]: 5de01c876059566c9b7ef388377df5379989722541478ac04b7304035fee9396
# AUTONOMOUS_TELEMETRY_CHECKSUM[0812]: e6e3f7d257278072d1dfd991968b652256b9694f2ef1660623ab08fa124ab3ff
# AUTONOMOUS_TELEMETRY_CHECKSUM[0813]: 3aade1bc90905d47741d3d8fcdf9e7e1a1624a43f69c22f38f1c054bd53a4109
# AUTONOMOUS_TELEMETRY_CHECKSUM[0814]: 47cdd8ff9aabbaa1e41d49f62088e07de91cb1615447a033e26ecc887d3caa7b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0815]: 57ef5a3cb5e4f59234be27df7d5cbded7cfea1499759066d1e0df6655612d5e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0816]: cd970446774e57cbf153b60bd2741d4175ca4f4bcebb8e11a5247f4ddc65dd14
# AUTONOMOUS_TELEMETRY_CHECKSUM[0817]: ca4e865c3c36734aecd1d7f9c8fa351973b9fc6112ac864efaab6a407bcae5a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0818]: 27dba8538bd503ccf644d58e8f79b407d54c39a1125551d9253ad4d55bbfdbbc
# AUTONOMOUS_TELEMETRY_CHECKSUM[0819]: e08c820640568450d5e0656d28c7629c23e00ace8eb0e9a60f05f3f47c5bd3d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0820]: 1eee0449f3125cff055e92b1e0db33dc07bb2b93731398e71d979b38c0583b59
# AUTONOMOUS_TELEMETRY_CHECKSUM[0821]: 055115ea6b001d227ff70ab5b2c57c76f7ce820c32102b2fcf85352ea055dba6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0822]: 5530b6fb6a869ab8ea52a3b80e8801f513be7d957f957759511719b52d16bdea
# AUTONOMOUS_TELEMETRY_CHECKSUM[0823]: 3bdc0d7b55ef06c0a26d632ac66bbc7b836c2267d088efc7ae1ee4af213659b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0824]: d86d11ecb63a47049888e651befc4b7488ce5867e8139c322c907150b1993f3f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0825]: 8441e45a9e1737a1d382018abd0c4b8e84431db4d7d92ff88d1670c3030a60b3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0826]: 3e5e573a7f720458af53857fe81d434d1107df23e5992264994f03d16e991d02
# AUTONOMOUS_TELEMETRY_CHECKSUM[0827]: cc52d9ca45ffbc5f25e2fa5a6716b35b23ceb3af47984f74749a0456c316d60f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0828]: 622690891240e19734404bb4e529172fa852775ef9ed1fc84a256cc934069852
# AUTONOMOUS_TELEMETRY_CHECKSUM[0829]: 83046f4541e53d06bd9d4bb1880f35f94e2f3602c9965186389f81685d80d653
# AUTONOMOUS_TELEMETRY_CHECKSUM[0830]: 0502f99cb605fde1f51b4fbcbc30c9cfaedb21e5e48b4a2933ecf637b107b942
# AUTONOMOUS_TELEMETRY_CHECKSUM[0831]: 4f7628622c5a9fdcfb656d21d7e3404282cb28e646f341c4aa112f3623c0a304
# AUTONOMOUS_TELEMETRY_CHECKSUM[0832]: 47153e1e360e57600da515f3d428a878425647b55fb016448fb1bc5d65b8afa6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0833]: 817d4b3d9630e8a2820b4894ca67435a6ad7de7bc1cc5ab27459e70932d9ff0d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0834]: 01507843c0f9e738bde23769c30ff905da4fb6b76af47c9c54cc9ca7acf1dcae
# AUTONOMOUS_TELEMETRY_CHECKSUM[0835]: 7bfd5f32d425c3b31bf89eedb6ca98f6de906020324f613e728754b50e8db547
# AUTONOMOUS_TELEMETRY_CHECKSUM[0836]: bb17ef63a3a6055b9a1581b939092bd0f579f1424331470db7984f4555896ea3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0837]: 25dcc79146e5d2e15b2c65d1854cd6263a3a6d7e542a1e55fb538b5d26a36d8c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0838]: 8354ab931923dcf023041e2d81c3cde0b3fd0e37a169ac81778d825df706e97d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0839]: bb4e88c65080200fc5630104b8b927efc957924ca41b97c9124ab806148f5004
# AUTONOMOUS_TELEMETRY_CHECKSUM[0840]: e52ac441dea08e80da7bdf6563c0545c6270ebba2e1b655ae5513461387c7fdd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0841]: 0301006ed49d9a9efa05e26874ba4d7781d1d0211a7fc8400dce6055f2031035
# AUTONOMOUS_TELEMETRY_CHECKSUM[0842]: c7a641a534d6f29b3831b9e4002b4587153dd641e76a65d65bc1eca4b0625d24
# AUTONOMOUS_TELEMETRY_CHECKSUM[0843]: d4ffab0928710444262e074146d5a504a92f7ac1642f371a549f31e2cf36125a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0844]: 3a95bcf3f97b0ac0c49fe8333fa9ec0a439084b2e8a58f11d64392746263cf42
# AUTONOMOUS_TELEMETRY_CHECKSUM[0845]: 7bcfdcc8f736c8f629f5823a04a739c572f06595a2eb1439292150449c599978
# AUTONOMOUS_TELEMETRY_CHECKSUM[0846]: 959ffb39ff8fa58046691f6ef356b4ea658247717313f9b1bc2dfd3831348948
# AUTONOMOUS_TELEMETRY_CHECKSUM[0847]: f55380768669f91a741659714444de23fc6ad377e88670a3aa0823b5055ded72
# AUTONOMOUS_TELEMETRY_CHECKSUM[0848]: dae8547b058c9e457f93073be40bcc5c5e51aff75a692f3e78128854ead85d60
# AUTONOMOUS_TELEMETRY_CHECKSUM[0849]: a6ffaca4bf7fa840c29cfe8e14524130f60f5ed3538a4632de9441fa23274bd5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0850]: d2ec52a5fc4c1da7f7b7f3acbef460e773d084217e9a9ec12ad70ca6ee5d038a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0851]: 32817c5e627d650435636b935e1da5feecbf6c73bb68fa5f1b0b486ce7f5dc97
# AUTONOMOUS_TELEMETRY_CHECKSUM[0852]: d0ed6cbdc490e88bbaa7a8770cedb69457cf23fd6df4a934c02b0e820947cca6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0853]: d35697017b4970ad100d90180d0500ff20b44d9fa1b75b897e95770562281cb6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0854]: 1c8427241b58d137924a66baf83f97a1a17718c545e50cb3e579390078d6d6e2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0855]: 9fa96efef8cc8f8f615921b744007287d2ef43494ac7a1a7ae75783d57002570
# AUTONOMOUS_TELEMETRY_CHECKSUM[0856]: c78998da7db566a9069b5a567a713aa1fe141167ae7f81085c025f9a9b4db0ee
# AUTONOMOUS_TELEMETRY_CHECKSUM[0857]: 2d8c0b196c947064b23f5751d85d12efe2bbd4c1a2050d44aebbd94ace604b62
# AUTONOMOUS_TELEMETRY_CHECKSUM[0858]: 72e9f9805b7ca1a3ee9389881bf05bdcdebe83282e0fd85772a9f80e7726cb11
# AUTONOMOUS_TELEMETRY_CHECKSUM[0859]: cf546751e6452f3aae45385de9713325fd3905ccb1cedff48b3e20fe7b1d0627
# AUTONOMOUS_TELEMETRY_CHECKSUM[0860]: d70873de174dd6e6948fd6775beaafa02b18fe6e9033072bd364ada4e8071a4a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0861]: d035b80bb6f2584dbc3e75db4db476a15c235663367a2231dd0887dfc5d4956b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0862]: 60fd1477064a2249c8be0de9fa86dff09dc7d6a341000b054f2a23f30977c5c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0863]: 8e58aefa3f1afb68caab96ccdbbb57c047c368db1d76c75d7ccd616bfe2c807e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0864]: 492b97f8b85cc471e3bf84f80dd61c7b5c4b741486ffcf998319c52b2412d717
# AUTONOMOUS_TELEMETRY_CHECKSUM[0865]: 2c7a7b636ed2113c5cc59cb725eb4c85424a53a636cd2a68adb08c692fc16726
# AUTONOMOUS_TELEMETRY_CHECKSUM[0866]: 5a8855d489a58a2c10a666ca2fbfd7934fa74b6362f97c89cdd6cf68551a20ab
# AUTONOMOUS_TELEMETRY_CHECKSUM[0867]: e76a7f3d71733bab4de657e266671893067105a6ff55e95a028ef4b2ed4d2ccd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0868]: 61ca30a5ef2bb7f1ee531175c2f90b2ffbfe9a063b4099ead66d2abb5b0eede1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0869]: c97160402df1a476837b097f5ea178ba9c9b08c383c9369eb675c5a177fae757
# AUTONOMOUS_TELEMETRY_CHECKSUM[0870]: 611fa986d436d0a2f2c525124b7a5b737c81523aac7be3cfe1980839a9f012d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0871]: 2ebf1d177a25468fdcf282ae14635f32c0458e998fa521d16cba0af18437c87a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0872]: c82afd4acd5b386c4fcadbe9004b6963aa88f6a93eda7c9c798071e810c668ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[0873]: 6e08318bf2e958075119eb3dd1d10c58afa067991017ee4a61931001cc9f3f79
# AUTONOMOUS_TELEMETRY_CHECKSUM[0874]: 5f39f80242d0aa53181966d0216f500a88233a209f9066dc7b8c83f9d13c82c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0875]: 4c1847a3eacf6bedc97d953942d865602d196a5de6d65220b23f61c77f20fbb0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0876]: fcb7ecc1408b9a556580f4448d8c50bdb1f4985fee582eb2371669ecaa904a3d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0877]: 65d3eecce475971ba940dcaa112d05a8ad843bd3163e1e837761a9cce02d2337
# AUTONOMOUS_TELEMETRY_CHECKSUM[0878]: b3e69571414e370b24ce2f27c7f109b94e8db5bb30064fc4eee05b7cd0a24d67
# AUTONOMOUS_TELEMETRY_CHECKSUM[0879]: fedb413ece920933124cf07bafc7ac5ac91ecc164aa9c831f3f9f89be31364d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0880]: 86f3c125aa2510b0e83dffb68bf74c567f91c58784b14eb256941d5d21960b4c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0881]: 2207a97b3b64fb46fb8ff6ebd57ec14d87c1b0d888b0dc655317e55558625b3a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0882]: 2841b8b732e263cb5e5c90911c4ba266467f0fde4dde0aa2eea1f5213c45a27a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0883]: f53a5f94a9c0c73d435fff065c6c2e5152ce21015e1ffa7cdd4e100bc53df724
# AUTONOMOUS_TELEMETRY_CHECKSUM[0884]: bd40e79cea3e8d63fafcf954f73f6b1626b8607265ad569435d607d7b7a82f8c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0885]: 84d1af63b1de6e9e09931a1926f84c410995ee2c046fce965f7eb511e58fd993
# AUTONOMOUS_TELEMETRY_CHECKSUM[0886]: ab7c0e27a7daf3a586c210f424acd7e5fd2718fbe03e7aa3b4032a8e5b1e4233
# AUTONOMOUS_TELEMETRY_CHECKSUM[0887]: 9ee3801fb6aa863ce1a19aec334a66f5bd47e18b1cf31c59f60e3dbd803f8240
# AUTONOMOUS_TELEMETRY_CHECKSUM[0888]: 63efded312153d6ddf1cebdf62905c879ded1269b091d870756ba6cc0ea1d153
# AUTONOMOUS_TELEMETRY_CHECKSUM[0889]: df63d110a0caacd287ef54f60c047aa70ab9b8765e532d518b16eb145aff275e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0890]: 77b11d8db00cfd2791d2b7394f02ea2cd878764e7ebcd89c383caf4280439e99
# AUTONOMOUS_TELEMETRY_CHECKSUM[0891]: fac5b020981dc4c02450ffcb89fd1d07ff5de63faf2dcdf544d563012871c903
# AUTONOMOUS_TELEMETRY_CHECKSUM[0892]: 019b3b61085089a7190366f5f895f5710fa25ab3a4b1bf5279613292680bc2f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0893]: ab80d6f977a4e81103d79a8f68b4be59f6df2b57f441069d976c965624e7af9e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0894]: c858f163dbaf909b2f77cfcd2770b4569eaf08fbdf67dc2995ef5d04e8542914
# AUTONOMOUS_TELEMETRY_CHECKSUM[0895]: 96ad3405752b947c29aea1c3ca60f09ed1ec4d63761c049a8841edc88826fd3d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0896]: ecf89b532d4363d5fc5c4b11d9dd53c258f33dad801149b9fb6af008ebef93bc
# AUTONOMOUS_TELEMETRY_CHECKSUM[0897]: aa7ae698087379330df2cbbaebfc7f41400f530a61d77ba61135547e725c5a31
# AUTONOMOUS_TELEMETRY_CHECKSUM[0898]: 8193360c04edcd7025f2ed54e6151f50c55dcab026322f836364c5543c7b753a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0899]: 66d36b53685ca3c7590df7a6ea1feb9f9850c9233d6734c64b0a9706aff54bf3
# AUTONOMOUS_TELEMETRY_CHECKSUM[0900]: e19ae88bdba9a47e11962c08b91eff45069485536862d782664036bf3a4cec4e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0901]: 4da536651e5cf65e84eb6e969c5691d14a8f870e6f38d61e286a0902051e543f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0902]: 7731fb0931f8c5a556c76b1dbb9ee60e8adaf30ec661ab2f7e47da54b37885a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0903]: 5ee8b44f39b92b83fd9557d4a7daeaa3bd44bcc9c5d1fc143142e41816370a5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0904]: 46682f8fac216084ba9c73c016c298d50d85e7c21f2cd4045a115afce96dbb5d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0905]: b6f7e0215ec238d2bec52edbaf1a6380e95693b304d4b5e3fd9a8b95c22b5aac
# AUTONOMOUS_TELEMETRY_CHECKSUM[0906]: 7fb23d246b560e9d468cb67596b6bb49ccc276ae9104099ab9e194db3e8b0d18
# AUTONOMOUS_TELEMETRY_CHECKSUM[0907]: de34d5c452d9e2b7fa74edc7582785ed09dd8181e2e6e49ae0876ce4a1184042
# AUTONOMOUS_TELEMETRY_CHECKSUM[0908]: 1b420918bce7a6f528f7b33ed63c18d0f5774d52f5ab403e70fa5f80e5e5eb15
# AUTONOMOUS_TELEMETRY_CHECKSUM[0909]: 8c511996e684f9fdfb3c5d595b0f1e6178f10a3980845e625dcecb320af319cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0910]: fe17154dbd71e1e4e7ee9bab3c2f9a8da22cae2f070e07b2b530b4774f5facbe
# AUTONOMOUS_TELEMETRY_CHECKSUM[0911]: 0979f7f44d8a8814b0990b5bf08287ef2fd003b4ebc11b0b2e2ea7262ff1ccff
# AUTONOMOUS_TELEMETRY_CHECKSUM[0912]: 1dc0d54109a4c3ef070a71fcbc0bbe47aec451631870432f857378f5995336ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[0913]: 524fe64abe14f6107042fe2fd5bf0aecb31594ef888b63d535d29de315a812d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0914]: 3f15e2696c5f691f51cd022e0edabdc993f4ead731b778333920fca67995a558
# AUTONOMOUS_TELEMETRY_CHECKSUM[0915]: 392843fb1532718a17d64d779203067b888bf7fcd5f1fed94217f1a26d66a0f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0916]: 2a5e5d0b12f27f5cb7b27c88b4c86f8290fcd000167d2788164c121765bc9dd0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0917]: 05f3ad0353078bc15961b492647a8cb36b5a63a9c493cf09376e77d5bbd29d7c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0918]: eec7355b70d9296a25cac989a83d70d87dc11c54ae9541888e693514ba755088
# AUTONOMOUS_TELEMETRY_CHECKSUM[0919]: 80914fcd7c50cfd9459f8b2d718f6bb1bef366aae327f7b0727735cfadec6c83
# AUTONOMOUS_TELEMETRY_CHECKSUM[0920]: 397eb660bb0322fd74dd27f35aeb138f4f712fae47de0d303b72b59c20e847a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0921]: 28ab39417a6a1546f9f8baae438ff94ac5be0964b789e40a52fb04c7641055a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[0922]: 93d664d61cbefd32bef666faa895f29cc57be36d33eeaa64d02e33d6a0c7743a
# AUTONOMOUS_TELEMETRY_CHECKSUM[0923]: 604881779bd5c3a9eed3da26f097de9cb698f6801997fe6fb67e3b0673fe949f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0924]: 3c6bc24cf6f308a3483aa2a83d4d58c826ee439d1fba9c93049795c6dc4099ea
# AUTONOMOUS_TELEMETRY_CHECKSUM[0925]: 586cd1665d9a2bea21864f0d54a5b1c29f4b452598475c22f5fc71fb3652f76b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0926]: bb8b71f07f1c9b5c13c909adf7ca75bc859a1e63f6b1a1cb4fe23b2fbd4afc5d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0927]: e64864525013e0a2acacb40212eb0b1742958dacf3fb3f1f4c11f1433b38e387
# AUTONOMOUS_TELEMETRY_CHECKSUM[0928]: b4c120ff20e9f11217ac4a3948d4eb8179468d927df16bd366fa56270774f304
# AUTONOMOUS_TELEMETRY_CHECKSUM[0929]: f55c25669e2f0633347019b3580f575c799d2bb15370bc50c56091ea7be802ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[0930]: e16c94e01ad944d213eceb55cf1dfa90ba466b6c7cd6a7a61956aeb30b4b761f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0931]: 6f2f6c72bbbcab9047d5085ba074509cba9c23859a54e3710b5560e212c1a30c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0932]: a827b4bd8eb5a1eea7147760b7252c57643b242e119f7c0c34a0d697a951488d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0933]: 1cec7ea0e701dcf2ba4dccc927f3b2325d502e6683b9c8dc90ec7350d59646be
# AUTONOMOUS_TELEMETRY_CHECKSUM[0934]: 45dea7213043e0b3e3d93106d1ecf680986d07848b714fd27946794afd6875aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[0935]: 6a122febcb81c67f9472f3d126f63c6b185186a4d0f18c48f65edbdc3027a9ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[0936]: d579a9d599afa21b14e7f1a039da62973ff2e9617ed881099b8f86485d863483
# AUTONOMOUS_TELEMETRY_CHECKSUM[0937]: f338db37dd5165994beb30074aa60f33b1fd887c9f972f2932f844d583fab41b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0938]: eaf9679e1c26e748517f3463afd2ac2aba5dcd878f8eebfb203697887225ccc8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0939]: 93dc2ae0337e98f21ef0299c6c137eefcf99bfef20317e7e316a9df98cbbf9fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0940]: 5ce56894595e4912e88dd036585a91093af28e58bae4befbea78fc9cd35dbdc1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0941]: 16abeb3e9c6d8a7113026d97e38e76ad80212ed42e7c28b588f368b28d16cdae
# AUTONOMOUS_TELEMETRY_CHECKSUM[0942]: 479967ac33ca69db073150274a92b2cf32e6559e48ee62d5368b66fd4dc8d374
# AUTONOMOUS_TELEMETRY_CHECKSUM[0943]: 53362a69072cb1c22dc387eaff36a7b6f3d7f11d5f3d5f43683327992f217c63
# AUTONOMOUS_TELEMETRY_CHECKSUM[0944]: 7c2b2fcf0a339d25ded98c341103ff2c118cbc82ccec596d31b8fcdb42ed3349
# AUTONOMOUS_TELEMETRY_CHECKSUM[0945]: f6e12cb45201e1501a9f3ec0fdbbed1284bd64a0252046d4c453eebb34051ec7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0946]: 1a461de58e20c955e3fb09a3afdd6e82f19d17a236e5fb38a7ecf3cb9a44af18
# AUTONOMOUS_TELEMETRY_CHECKSUM[0947]: 1c81315583a916769041e42d5e80fcedb09ec0381a8b998fea382e6d43b76369
# AUTONOMOUS_TELEMETRY_CHECKSUM[0948]: f1c168a8ef68502ab0c02bef5ec315756a4f56cfd5327e0e42e670212e8cffa8
# AUTONOMOUS_TELEMETRY_CHECKSUM[0949]: be70f79421166f6286f9d5ba18c919e1c8d65cd0a277dfedfa6b65b71d057745
# AUTONOMOUS_TELEMETRY_CHECKSUM[0950]: c8f3e3c94f622030064f40c739f0b07debbd8ddcfa6fed4c89a30f6c7c496179
# AUTONOMOUS_TELEMETRY_CHECKSUM[0951]: a93938e3c3b93c882857ca215d7e27ea443bb30f88c39e8ff3d375a0aab23022
# AUTONOMOUS_TELEMETRY_CHECKSUM[0952]: ac7deea6c48fb2fe5d5b514502a2e670d2fccaa265ad6265bb56030e3d54d2b5
# AUTONOMOUS_TELEMETRY_CHECKSUM[0953]: 5344dc3b96e50ccb70ee20a70be6d9e8cd4facb1b625cf72d03a5ff520ba7355
# AUTONOMOUS_TELEMETRY_CHECKSUM[0954]: eb1b83f3a96d1f66ffaaa1251c001a7da61c1d3098db2b17d785b388161040e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0955]: afe61e4465ab876df00722ae0a91ac607bb0658286e8e8879bec57d14c7327db
# AUTONOMOUS_TELEMETRY_CHECKSUM[0956]: fef18d8d247a4684d0615bfc27df54a921b8aeceda0dc6e4c2bd124418fb22f6
# AUTONOMOUS_TELEMETRY_CHECKSUM[0957]: 67723d228197a40c98e6df11ed585d082035b7ed156cc7b347757bab0c76e6fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[0958]: fc5428ce03d4bc819f0e114f8f457a619002f3e88cdc74a5747c60eaa1265635
# AUTONOMOUS_TELEMETRY_CHECKSUM[0959]: b3388105a61fbbb2fa8d418162a95360a791dd731a9645a478b223996b4e300e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0960]: 7cb5109006f1c28ead3ff9f659116adb7d4524f796b6f14ca1643005a021e909
# AUTONOMOUS_TELEMETRY_CHECKSUM[0961]: a8d7dcd793a4d5711065f7620e6cab58d86b61d150d2c89bc3cc5bc729f9276c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0962]: 4ec3001124ceb8aecc6753d3e5ddafcb6f86c4efef0fd966398ec7f26967f532
# AUTONOMOUS_TELEMETRY_CHECKSUM[0963]: 00aaba94e45afcec9ae3d77fc11be890ccea1db09de81e5c8eff0d7f16458dc1
# AUTONOMOUS_TELEMETRY_CHECKSUM[0964]: c745e6a6e56137dfff5b8b5ad5cbd4300850affe5de94971e0ac7be9e4b36238
# AUTONOMOUS_TELEMETRY_CHECKSUM[0965]: 9ff67550a5d6035a8319821928d340aa00ce047d440d0b4302371089d9a0ca1c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0966]: d8f32b61652cb005ceb4d8888f0d18c27eb5d57a8a79fdbd16626f298a057b3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[0967]: c582ade420b3d3159077982bef77f0ca36a863521874c30a55f7eefb6c6565fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[0968]: 1c1ce81b03e35da01f4bd02e31a3470f6608f6688194fe89110ba3609b6ec5b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[0969]: f96e575c32a763ad6046f71d0ef748d52599a9328ece42ca6d15c4d979c73aab
# AUTONOMOUS_TELEMETRY_CHECKSUM[0970]: ada30e473336e9c022f1911962f87aa70670cae8b750486dc7675560011a34bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[0971]: 90b88c843f26b2fef3d95c76d77a3248c30ba1bc2a8c2363bbba83c8abdfeb98
# AUTONOMOUS_TELEMETRY_CHECKSUM[0972]: 5368e5a1beeb0c42bb0f08c2225725db97a61dfb707f6fc271246e73d713b563
# AUTONOMOUS_TELEMETRY_CHECKSUM[0973]: cffafce6bc88f73caab3afee0bcfb0ca78544c5f7c2d839fdd022eaee8e65241
# AUTONOMOUS_TELEMETRY_CHECKSUM[0974]: 693c5354e74f50d422bb25f3747df8ffae24df43b578e98520231de22d836cc7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0975]: 3a5dfbef7acf64ff76939aaaf7734057a168a3d96c849ee2b02adc57768a054f
# AUTONOMOUS_TELEMETRY_CHECKSUM[0976]: 52c53b56e9e6ae8895f6a4996ea78a4ebb381664a0e48f7f860bc075a9be16c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0977]: f77c6e54cd7363c66ada44191baec430db6932733bb9a09595110aa1cb1ddf01
# AUTONOMOUS_TELEMETRY_CHECKSUM[0978]: 97dc0c33258ad313481d648309d984685607299876b9c2f4247e6fd35dc85981
# AUTONOMOUS_TELEMETRY_CHECKSUM[0979]: 48c5dd7eb3d224b0d34563d3561988cd8767c88fe18e8239706286c21eff75a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0980]: ced7fe7de7939a1e0e7c3f8db60ce223ffd4f9429d4f2370258c5070a2c96f61
# AUTONOMOUS_TELEMETRY_CHECKSUM[0981]: 65eee073f4b53e84967890b9f541746311a149dc84be74fa1de2bf5be8bf500b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0982]: 7c7950a73dc0dbbf66bb8ec4c3a9208742ce24dc535e3505b31bf9717ab19172
# AUTONOMOUS_TELEMETRY_CHECKSUM[0983]: a91b46219b9b7b96e7ee097f98ebede53d9e7b039b499639bf55b698a3df9746
# AUTONOMOUS_TELEMETRY_CHECKSUM[0984]: dbe7c8f276b820cd83624f37c19c5596d5058fc0bef477066081a9d0373dd96c
# AUTONOMOUS_TELEMETRY_CHECKSUM[0985]: 0369aa871b77e75fd7def1edaccf58731c6e3bc629b023e2e830ed6fc2fa644d
# AUTONOMOUS_TELEMETRY_CHECKSUM[0986]: cb76902d1b72329f96e2f7fc0ef9ca946d33b6a1352b5ea5fd29b4cbf68d13d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0987]: 0df34d2d5cdd9b21d80781ff37c6279133067dd3921eac6ffe9a559801b9b8ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[0988]: aa026325715730ce120223e2f1cba42d089033909f99136772123211dbdbca3b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0989]: 8405b19e63d0a62e7e36a436d088b6174afe32dcfad04306c822e936aec3d8e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[0990]: e1c69fb65cde523e8ae769ccf06e92fe703e3c211f8d552d29fc517ec7482563
# AUTONOMOUS_TELEMETRY_CHECKSUM[0991]: 01580c5698e7d51821d96dc7a46e9bc554f9a5fb32110ad71e121fc4707ff44b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0992]: c06543da9959c0b30983d5ab76e96080fc33c0ff55641045179316fb9a51ed18
# AUTONOMOUS_TELEMETRY_CHECKSUM[0993]: 04eb8436559ffce66e40ae22bf92e8bfb22879f2f4dd96fc47c0bea1ca8d79bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[0994]: 92c0398771b3e1bf0fa9f92c4c0f53414f979eab956e5ed8bc2264a0449b7270
# AUTONOMOUS_TELEMETRY_CHECKSUM[0995]: 8333b0a5582d624db0acd8029a080267fcdd1b3636d0b13e25198cc393160b4b
# AUTONOMOUS_TELEMETRY_CHECKSUM[0996]: 15d9ceeb8dfb86ddd58b57f6f44bef8faa3214ac9b040bf4f461a696bebbcef4
# AUTONOMOUS_TELEMETRY_CHECKSUM[0997]: f1e6f7bf0d2f30747df4bca903ad3fc32e830b55d4555437bf390563454d3ca9
# AUTONOMOUS_TELEMETRY_CHECKSUM[0998]: fb464aedc7a165414cc12eadaefe99db0c0c06f1040f0a5a672cfd2e41b9d641
# AUTONOMOUS_TELEMETRY_CHECKSUM[0999]: 7a56e5e919a39354b43d09bdc46edb93efa78f3433aeb9d5f547be9b17ce360d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1000]: d9751b9251aef136ac4bb7726f6b0491ab49a21f2ed77e318ecde747aa34ce6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1001]: fc85442303773c5b67166372771b2638fc424e28c9adf8f876ceec154eb877fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1002]: aa87fa78009941db28688557287a274e29ef616947dd368b057c1e8610ab8c78
# AUTONOMOUS_TELEMETRY_CHECKSUM[1003]: 0aafd47610743909fa224bd747d11bd87e2298e4dbcc79fe904549d7503a1616
# AUTONOMOUS_TELEMETRY_CHECKSUM[1004]: 6d2ec7b25599f4ed4c0ec05679eb43b4bbfa6e2df343329875ce10af002c755c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1005]: 5677a87d9883143396311ec5333e6b6fc92a9573d9436b0ea8ab0f49d0ad47b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1006]: 4be6558ff8c374aaa29c44f2d43fe01417aba2bae60082eca904c521df6a3319
# AUTONOMOUS_TELEMETRY_CHECKSUM[1007]: d265bc99e66a0d4ccd4356155d57a2f3e7ab7068fca8ba12a42af365a2c4c507
# AUTONOMOUS_TELEMETRY_CHECKSUM[1008]: edbd3c992a9c3920522cad7c8846ef553f394704da992780714910954dd8615b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1009]: c946515cbb7f41ac93bce898c36a980e1de5c94329c20d28fc793db636682f48
# AUTONOMOUS_TELEMETRY_CHECKSUM[1010]: e291ee5bcc3f5e1588a0634a6b5e52d6a7689d33476c729f14ac02707bb9d22f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1011]: 2ecdf80d8ae25a4922aa9299722bb3ce9f759027f09948944592581a2b74348c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1012]: 820b99dd19d4f09cc80af7b0e5221352527cf80b44e2cd73ae0ba95b2601bdd8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1013]: b794571c594c46fd970bf48a948c470c37450221ca45649a2f1ecae59135abf8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1014]: d5bd0fff2d74d7798e8c1b1fd067c504ebd398816330363a06f47e3a87c014a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1015]: 5ae6bb3ebbd5347b99dee64122d288c2299c873ad288aa2c16d97401f77aa7d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1016]: a7e6f795add49c5c15d0108a74cca8387f80a4dae4185c8fffc44ab89a46e566
# AUTONOMOUS_TELEMETRY_CHECKSUM[1017]: a2c98260422dbe3f990392ff7557ebbeadeca02f978fe87fc990cb8fbd170184
# AUTONOMOUS_TELEMETRY_CHECKSUM[1018]: c10fbdb14d58d2d1ab2ef425a16367cd384deec266f278bac8fd7260591f21d6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1019]: 0666552f066408273c2a27c70832fe43662d3f4a7d89b55f1d585cc2d78654fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1020]: d3f500fb4abc77e6f99c395eb4774dcff7c546b077a393e797bd22fd0f16918b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1021]: c64858a23699b8e2fd3bc5cd316fd61191ec9dbc5815690bd6786cb016dd25d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1022]: 01ea49fb93bf72ab85c9e694dc544db6e7349540b70dbe7145e8c4c77595ee53
# AUTONOMOUS_TELEMETRY_CHECKSUM[1023]: d27965d11682db4d2cb8795f28a53c5294d55121c5fe48a369892cbfbe0a69f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1024]: ff06aa0fde3f4b2847e780e63d51134e4a1ae98a74e59ebd6c2e8b0a85d82b8e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1025]: f01e321d41ffd9e849f8f82ef8907721ecea3a5237672679119d67ccd340ec52
# AUTONOMOUS_TELEMETRY_CHECKSUM[1026]: 74668c2ea82a883df555875c55f6c1ddbba29dfb4462fac2f47de06a6eba501f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1027]: d6f5eaa6ccb74c15a54b2b5fddc6c97c6f6263987b81dded417be62fb2f33db9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1028]: 8d17242a4fba0616356e8d50bee71cace2b22e3d1e7a493f786198ee92018ff1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1029]: c2fd7953a462b4e2d9862de99ac30e7799b3c89aa31375a116304b6ef3db83de
# AUTONOMOUS_TELEMETRY_CHECKSUM[1030]: 43a329bb08733e7e4f5b99179a604f31e06ca72c1ab1a3982657b6f7176cdd95
# AUTONOMOUS_TELEMETRY_CHECKSUM[1031]: 44313e0a64a2d6018c85fd4af9f184c742934039805add8038cf4c2cb1c89d42
# AUTONOMOUS_TELEMETRY_CHECKSUM[1032]: 79e674185c6754a5a289ef41cea54a4e9da2efe5a159a920e41cb0da47317408
# AUTONOMOUS_TELEMETRY_CHECKSUM[1033]: a1446ac29c578db6816cf36392847bd2d6f961e3e95cc506074e64f5c2a0d7cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1034]: 8a802e43c39ef9ec5d33deef82cf9b7d9e0b010174eca96d6afd982c9714a873
# AUTONOMOUS_TELEMETRY_CHECKSUM[1035]: 017cd6b2765cfb9a95aa775e12a014a047afc1d3da9c2d7756b3f007d12de651
# AUTONOMOUS_TELEMETRY_CHECKSUM[1036]: 7b516edefe07ade362f3eb9bf6e8887e1f4e11504b7870432ea5aa1268e85cd2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1037]: eecb6f2ac06e753b363c6736e349303e64970a92cb7ac65e7c8e8b269e437c60
# AUTONOMOUS_TELEMETRY_CHECKSUM[1038]: af82de9f0cbec04ebc5a5d489a3fd0ff72f70014c36dd00a4a349f91ba8668c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1039]: 4aca28cafe4967b7f9d0f005ee4c39b32a6064fa84ecc43dd0c30d11641007fb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1040]: 715617b79e6351d8728131dfb3526774cd003f8b30aa94311de480a4c9308881
# AUTONOMOUS_TELEMETRY_CHECKSUM[1041]: 29ff2f98d62c6be9bee9250c83a5ac2aca68db8b95220dfe6ce8ba422906436b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1042]: af3dad07750dd90bc6d85e2521a6752d6b5bad2cedc7c1edd80e91f7f2d36622
# AUTONOMOUS_TELEMETRY_CHECKSUM[1043]: 6162cf66df208a06ddcd5390483394af631263d7d7f94d455dca85994bd3d4b3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1044]: 4984a42db4bd9f897abef82b793d64535a9c03444c51bd874e18e17ea06a0da4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1045]: af2ab211162c130dfb558b4d5b9ce4cfc9403d599680cc64e6719a9a38eaf014
# AUTONOMOUS_TELEMETRY_CHECKSUM[1046]: 77524cd69715d8182a3048bdd09ae5d9715cdfac7463862b16d125e70e187712
# AUTONOMOUS_TELEMETRY_CHECKSUM[1047]: 85eee1d90966c30e79d0a345adbed2bf21cac83f48a3c1745ac7d4e3522f4a04
# AUTONOMOUS_TELEMETRY_CHECKSUM[1048]: 31642ac82383a6d6eaaac44a9e6b0f087d10fbc7a50aa137df78ae767e61bd55
# AUTONOMOUS_TELEMETRY_CHECKSUM[1049]: e0646ac7bb2fb3aeed2064b2bb73fcddb216bdff074161b66203662a7923a992
# AUTONOMOUS_TELEMETRY_CHECKSUM[1050]: a205e3b836f41058f30314e33382cf453f65d66093a2fe783c4f7533f2559f43
# AUTONOMOUS_TELEMETRY_CHECKSUM[1051]: ade9ecc7ea923d3b4bfee784fd5693d148140983bc107c60e0d0cff587a20d14
# AUTONOMOUS_TELEMETRY_CHECKSUM[1052]: 991a7470b8fb463cac2afe3fc022eb076e54267b2214ebdd71b5aec7ea019675
# AUTONOMOUS_TELEMETRY_CHECKSUM[1053]: 265053e4ae769fc6e46f12469edf0208c4b0fb427028d83187c89857d70ef2e1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1054]: be4daa7ee74ab251fdd5784e1f2ebe5ffb47dcd6af657d9c3487da44418d53e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1055]: 56da0be3864c2b868e06dbda9fdd7c51b7a09a5c03e8528a3dbc1c2b46d06ac6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1056]: c9bfaf9300222bb7abb31f2f639bf4cba32f3f35d7a59725dafbf50f31f86025
# AUTONOMOUS_TELEMETRY_CHECKSUM[1057]: 78eb9818fdcdf610380825d69ec076ab83ee52c3f4e6db1a9ca11d6cfa62d90d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1058]: 66105191fdc70c8b52cd66ff878d23b0b2f301cbd9f81664c8464c4763086238
# AUTONOMOUS_TELEMETRY_CHECKSUM[1059]: 1db0e46a57e57dc3426f166083e0bad31cc303ec1d4a3e02b2d518c49dcdf194
# AUTONOMOUS_TELEMETRY_CHECKSUM[1060]: 3930cca3098bb8926d475e14ba7fcd4bdcdb66077d93e30756e6e0350ab6e58b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1061]: a5e2c937e1a0b058ed724554820465ea0ca35de3696241f1a2abf14afedec5de
# AUTONOMOUS_TELEMETRY_CHECKSUM[1062]: 7dc90b177848a326b5ac449f912cdeeeb8d09a85876281411fee6030a3fa1ca8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1063]: 0e573b3e871907f9b8ebaa12602fadaccd8efc82c7b1274e22e202b76fb6958f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1064]: a3fef41f03f50789652f87a73f1ef6c1696d26c3c97588d61edbb611ef761e03
# AUTONOMOUS_TELEMETRY_CHECKSUM[1065]: cc8096d0151c818c0069fc0fb09deb286f3ee130659d3767dea956d159ec2274
# AUTONOMOUS_TELEMETRY_CHECKSUM[1066]: f65cee7084dfe5e09fcd297fb3b4d42f0ee1cc5cf1153297cad44f204b513775
# AUTONOMOUS_TELEMETRY_CHECKSUM[1067]: 69c42450885192317015697b7382156534fb6c7792ecd1ea4e4fb7de478edb6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1068]: 84e24072e9016a78439fa5dc9b964453a471d34e5b40897dbce91bb4c976ab51
# AUTONOMOUS_TELEMETRY_CHECKSUM[1069]: 9fb5699408cea7249906a3f735a0028e114492d66fc28372a8f21ca5085f5773
# AUTONOMOUS_TELEMETRY_CHECKSUM[1070]: 75dcfc856cc31ff5ca17b004dc3ac8ca0b9a2f9849897fa583b7e66a15ab2d22
# AUTONOMOUS_TELEMETRY_CHECKSUM[1071]: 14b4603a466ad33e9576210fd2f699db73118288d4ec9adff7d260911fa41689
# AUTONOMOUS_TELEMETRY_CHECKSUM[1072]: 29fa47be8f3ed0b2a900cc8313247543eaf1d2d35b524af5449f72a4dcb50d59
# AUTONOMOUS_TELEMETRY_CHECKSUM[1073]: e557c970488386dcd455b93007742adb3b54ee18813a02c9c3db0c5bd2c12a87
# AUTONOMOUS_TELEMETRY_CHECKSUM[1074]: 10a89e22039bbc474100f55f1a4a824a68ae02f366cb930d55cafc42bb770d6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1075]: 1ad464c80b5159107bc1292018e10d7c66daceda86be0fae8bb959949d8fc314
# AUTONOMOUS_TELEMETRY_CHECKSUM[1076]: c51a124ef53fa1314eed501fa8691d80859ec419c04b3e403a36ea27ab560e5d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1077]: d2cdccf9ffbd8b19db5f2ec60d24e65836e53115a8aee9583ceb98eaebeedc90
# AUTONOMOUS_TELEMETRY_CHECKSUM[1078]: c27b33600537866417a28601c5f41d7e24716bf5fc2c976c8ab560186ffaa787
# AUTONOMOUS_TELEMETRY_CHECKSUM[1079]: b5897407af4998a24ea7c1095acca94c746aeb1c6fceaf092e3afa42abc6515e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1080]: 10bb96dc44007e092ea04f09d168bb93c76bb049d5f0c8ed7a50d5cfde442dcc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1081]: ef95ac3a9cf47c6cedc10757da87af6bc1f1df4cbab53373d026a708b5f3bd31
# AUTONOMOUS_TELEMETRY_CHECKSUM[1082]: db0fb828882faf5b3c37b02752b9a509c6e147b8dc3e6f6589c34edd4fc188e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1083]: 1c9b6e4376226e0973e1d39fbb014578e51055f08c3ad7101772ac510cf41bb9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1084]: e74359730c6f0f03b5964c7a3f3c0740133eab78b2dce66e50ae3ebf3fabe4cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1085]: 9a9d08aacf84a4ab5a8cf54e6a4fc72da15c286f5522963cb7e6a61cadb1a7b3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1086]: cf5246938cd085f6628abba70ff32c7b2c71cc282dfb2b1a4168573f0ec4d0cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1087]: 01b585a195955043ce9c5afdf4eb2ed8112fb4e8c3de130e76d815600a398877
# AUTONOMOUS_TELEMETRY_CHECKSUM[1088]: 9d6df10a54ed15249cf6838887e327f0b49783a1514c16bd23b3e407c0cbf7ab
# AUTONOMOUS_TELEMETRY_CHECKSUM[1089]: 9c334f715297d47e3fead3c20ce23b0147abe8239cbe090cf251b574d31b08f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1090]: 98c424e2b4ee5488d58d0447d38f6b534d2ee4717beeeeb44d3663fce7cf3941
# AUTONOMOUS_TELEMETRY_CHECKSUM[1091]: 776deb4e840c6db9cc487154fba2b626558d1073dd790dbea8a8e29f9c214141
# AUTONOMOUS_TELEMETRY_CHECKSUM[1092]: 3b454df2064081670a4fe2d8e1842346da5a380d4b5e3b06ec8e6aadf81534e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1093]: a286c1aedbeac0f4c075d8414571ee715881587b9ef67d5000f4a0d685837d94
# AUTONOMOUS_TELEMETRY_CHECKSUM[1094]: af71e5ec840931607a4bc4342fe26c9436b22cdbe940ece560c66154cf71cdd0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1095]: 4d1ba9971c1929e86bda52e73749181a4213913364d58a4cc8e6de74ebcfc9fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[1096]: 57f0d20fe90951a975e0f164c93fadbfc408f2c4be1eab293f7e617661b7df48
# AUTONOMOUS_TELEMETRY_CHECKSUM[1097]: 9a54f54eafc89b0da6f1a779944869f56028bc201764b4eb77c9a7c8ba46f365
# AUTONOMOUS_TELEMETRY_CHECKSUM[1098]: 0251886c0446c19e5c7d432f60126cd7639f8ae8c20340ff899e5e4b31be1341
# AUTONOMOUS_TELEMETRY_CHECKSUM[1099]: 45f23d566ac149bf98bb1565be9be78805e74cf0367407cd342378bf39566e64
# AUTONOMOUS_TELEMETRY_CHECKSUM[1100]: 1e7c9e322a87c1a6ae970c943eb7b8a7b1869296b9d58a0c25f7c19d555e83bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[1101]: be38b980be5a9cb07099dad9b8f322036540c1456c69a2d2227a21511ff25118
# AUTONOMOUS_TELEMETRY_CHECKSUM[1102]: 21779787c031a15fdd7f3875b7eafe2befff7a8ddbef55d9f2c48aed8287f750
# AUTONOMOUS_TELEMETRY_CHECKSUM[1103]: 6029f3881b3b9db93df68a5a8bf2414d891545ac1276e0f2600d06d86173869d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1104]: b107054c4af57f3b6164d377dc4afad027c59f0101cf26904d996fdf48573433
# AUTONOMOUS_TELEMETRY_CHECKSUM[1105]: d69a9a533db2bfbcff48ec1873bfe7b7fcc332dc1e43b6429a5b984afbd6de54
# AUTONOMOUS_TELEMETRY_CHECKSUM[1106]: c86cf6c1a1667b5bb0023082a7d2be99a31815f285ecf77a32f33326c41b8967
# AUTONOMOUS_TELEMETRY_CHECKSUM[1107]: da167f58164e6d3322f8e61ddb04a7b7938cdf696b0a004a5892e86e09aa8b45
# AUTONOMOUS_TELEMETRY_CHECKSUM[1108]: 4be4077b2035989a6719c6f0d20778f9b099f8a6a4880a9b83cfb14547b66d53
# AUTONOMOUS_TELEMETRY_CHECKSUM[1109]: 5edad6df1ca3d35fbb0db9a82ebb6937444336c917e7bb4366660a7e3c9ab048
# AUTONOMOUS_TELEMETRY_CHECKSUM[1110]: c4f8de7e2fca1804bd5908ade9de18c0ee8e0687333fb9fc33afb9a1d42d1f35
# AUTONOMOUS_TELEMETRY_CHECKSUM[1111]: e684d4bed4b83c782712db0e38d61606580b3e8d2d3a27de1f21d1e02ea4393f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1112]: fbad3f5d2b963a398a2cae8f3f1c29abdecefe1f2e7d0845415a73a2773e565b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1113]: 547a55e2b883ac0bfee8131b2a76544377ed81ddeba51a431c3697c8078c374b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1114]: e748c808e4f1be803bdb778530e1543e8186f52b24771341bdea9b5412401c99
# AUTONOMOUS_TELEMETRY_CHECKSUM[1115]: ec16224957951bd120a4aa07e3dbd3d3a2d86accba85c88d7c333e94941b540b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1116]: 58946aea26e5bb19be41a6d7d637d3eba60301e94e4c76ca84f434956d4a966b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1117]: cd48f48eeeaa6e278a26958e9bb7438c63baa491b8c3c51aaaa07bd678459297
# AUTONOMOUS_TELEMETRY_CHECKSUM[1118]: 8123f173aace3de430651bd27df187135cb9b6725b2bb86b5136e365f6aa5651
# AUTONOMOUS_TELEMETRY_CHECKSUM[1119]: 1b297ddf82c9073f3cb19e7d32c8e349bda7a3c95724aa12d07be0eae04d7b5c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1120]: 5bffc0734141602b2cd8e9660c0a3b2f3617f313517d0cec726009406f1aee7a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1121]: 2f7fed916d2a98e3baa32181ce44e3ad08278d9aadb08df1321d5851f4b7ab53
# AUTONOMOUS_TELEMETRY_CHECKSUM[1122]: 763e7c07edb473347afc94423d115c49e2a322a648c4b58a6097c55d94eb45d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1123]: 2aa026b4de7f43c8899b94f7290ac39d888325c7222cce4583b7b0f8b6d9f6cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1124]: c3efe3ec6bdb5a9f2aedc9fb8638454dfcaaacfcdf4e6594106e3755c378ef36
# AUTONOMOUS_TELEMETRY_CHECKSUM[1125]: 33d3f4438269a8f176721c62a72d39c96ff6e18aae8120dc4e50ff5c0eb99757
# AUTONOMOUS_TELEMETRY_CHECKSUM[1126]: b45fc79967f3ff1d31f926538aab2ed333c496e1816b7bb53b1429784586100b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1127]: a6bb062effc9f0b2862b70cae90f4e25506056318fb618622e9f9d55eb8e3488
# AUTONOMOUS_TELEMETRY_CHECKSUM[1128]: 2ff1a3cbf25f2e9df278106529c5bb1c2c59949417943e02033521a24be9a5da
# AUTONOMOUS_TELEMETRY_CHECKSUM[1129]: 7123b5f0aa88acd81d227f4f943ec42ab3f41f82601152811c5eaae72998b944
# AUTONOMOUS_TELEMETRY_CHECKSUM[1130]: d050be03f1e120b635214c69f37f5ec1ccbbb81280afa977a4600c6342a3ea18
# AUTONOMOUS_TELEMETRY_CHECKSUM[1131]: 8ac795100e2304ffdacb69895f018455eaf235f80d0412ddfe2c3194794316cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1132]: 984f7db5e756f5e2025ab8ddc0fcc5d2e29c7b24efffd308c1e2921e3faaac6a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1133]: 41ac7f2ae22c62181b595ba180bd897161de4043cb95923ec1be65e5e492683b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1134]: fdd3991e9280342d196128b53648ccb533d47a26042797b73c6ec43691c705a5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1135]: 7673dcb2f0b91b0ce2ebcace9f1350ca48515e4d0e4a7e7564799f6ffab92343
# AUTONOMOUS_TELEMETRY_CHECKSUM[1136]: 80c1346c45e2a144d44ed8481434a3f4f4ccb128bcad6f770565925747a5231c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1137]: 135a160e8e79d65c02a34952205699881aea2ec4fe3835b66a49fd71770d92b3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1138]: 6112c745fb367f8339af861bc9b03d516cc451d51f38d23b350f55cb6fb921ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[1139]: d220af7098606c1f093b6b8bbdcaa5339d4a6a9f08f0cad8c8898c8a7594ba2d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1140]: 648fb396c4f09cc408fb442d0cab00be369d00fe5b28cd4795d0003ef3651dd0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1141]: 4c672dafe400753116fec5cb42039711f80da8a6f0d010ef28c986a69ddeabfd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1142]: 7d7fdb0c1aabbd5001abec3dc8a9197c36f573d7d5386325b167d13a48b0b24b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1143]: b780238185547eb72acaa78fd35bec18e02b7f520f2f8746c382f2bc751086b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1144]: e3bd53e93b9b5d34e34358ab2eb754c7e98e75c7fb2e22b82af7da6ad23b13a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1145]: 24ea671a912a6f12c0bf89c1d335e97908843355792b8f49102e4f734a716f96
# AUTONOMOUS_TELEMETRY_CHECKSUM[1146]: ab51592a1551968aaa9d2edbd870b195bc9946a8068165c04db60044d953db21
# AUTONOMOUS_TELEMETRY_CHECKSUM[1147]: 1f3b0a2965e08745d2709c5bb8acb9fc732b839cfd5704f0887a7cb67485c460
# AUTONOMOUS_TELEMETRY_CHECKSUM[1148]: f9a062ed2a051be5e2db2172709de50f2419eb18a02b622394fb70f2a3259e88
# AUTONOMOUS_TELEMETRY_CHECKSUM[1149]: 96039aee26681caffceb04a64df05d30a5658efdeeeff620eec2531bd38ff56a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1150]: 13b9af4288ae33a0a5d73a5016a944a427adbad5210fbc21152b7707ae296be9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1151]: 577379923ae15799842bafe16d1925bee4cdc72b57c0d4df694ab42a56bc8070
# AUTONOMOUS_TELEMETRY_CHECKSUM[1152]: 307a2ae09d5e17d07fa2c9abb4e6b75649af9d07fa8f4f39f1ad00d8975906d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1153]: b644c387395a73afaadc20b50f436756b7ad71cd4ad1f1ecdcfac6c55d007293
# AUTONOMOUS_TELEMETRY_CHECKSUM[1154]: 1df9bdc7f3974499b0d6fe4f9b012ad6c9431ef4e2ea4c26939ae32fdfe8e955
# AUTONOMOUS_TELEMETRY_CHECKSUM[1155]: adda27318d8c496e451f4953407e2c861b6c2e4e0925d0e23ea59fcab17d5d07
# AUTONOMOUS_TELEMETRY_CHECKSUM[1156]: e76b0b9f4e20cb1a45f2f55462aed0fbeb6fc96fb3376850b4fd57b2fc56e6c4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1157]: 590887ebecbf6debf244fd07134156d01faceb65fec241659ba84744a05c514e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1158]: 04a1309ad69e1eb9a8779b3bc2e234ca5b88c367656c985783c79afd84615784
# AUTONOMOUS_TELEMETRY_CHECKSUM[1159]: aef03cf5e65a3be13f2f9f0a2efed786b2509ecad6a3bf441cf15a5ba48d05b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1160]: 9a4f6593d3ccbad0509314d6dfc096e544cb25c3694bcb927ab15db4ac9837b5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1161]: 85bf7586227a7885782ea394cb90cc2e53a0f341ae56beed48709c671d3b435b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1162]: bf98d2526af2baa4bab3a16a01deaca603392ca49b09f593f023d8df1dfd69c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1163]: d9389a79d4c4048dafa3e0be40669f02063ef95d6538c45a147cc03b009acf25
# AUTONOMOUS_TELEMETRY_CHECKSUM[1164]: 55de87ecbb022acd82c3bc11c64d9d170d5c0a305cece6c7021099d12ceed0fb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1165]: 0fe055cfce4be000ef3318e58291889fbe23744c9d09d4e24b1b806c6b518f5e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1166]: 691e090609dd27f446ac8b5f32724ccb951dc5fc4021377c3095321a43a8d18f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1167]: 30720e4739c7cda100e22dec396a795a7051172344cd2efcc4321e734423f8bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1168]: 18f9571e207fa38b946833a8f6dfed10ea8e28b6568e6a29f5a3a51ce68d0290
# AUTONOMOUS_TELEMETRY_CHECKSUM[1169]: c3b74ef1c16b79bd29dde2a6c24e72beaf2bc69056e290d10f4cae4690694f5d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1170]: 87ada250ccf376a7cdddb618a1ee12a3cfc95eecf085e293c447a3bca713039e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1171]: 5b72b4f58a5fbde5dbff31c47643b3f096c247f633958de173b4b55928fd0e9f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1172]: 787bc3e9e5ce538a50aecbc0f0855fc8c38cff71e6a180e4adea55b838688f7e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1173]: 80f1d347afb6f0d829e32dc9634d9f29157c248d17cd241f7d6a9ab999d60293
# AUTONOMOUS_TELEMETRY_CHECKSUM[1174]: aa26212a10c77c427728c4e74c64f7899450cfba7079d9ad03a7e152a891647b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1175]: fb54072088a5c95092e577fb25416846767813cd46de07c0e05b6a9e6f82ec90
# AUTONOMOUS_TELEMETRY_CHECKSUM[1176]: 9b5d27033e5959566f630bb192c5c5c3ef4d926ef206d40c022e73a8639b6920
# AUTONOMOUS_TELEMETRY_CHECKSUM[1177]: 5eae460d17bee52c974e7ed5200492d4e548388d3fbcb46d6a2dd0fab337bfe7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1178]: cd22ce4ce08beb00d64d069c3e46ea2aa265a94299935ff7b605fdb8c94a1272
# AUTONOMOUS_TELEMETRY_CHECKSUM[1179]: ba267c48eb0d15f1aafc7916561acdd73bb60f44c91fa11eb7b7f618cf37b02e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1180]: b4fc4e9ae9d0847882bf6cd134cb77366ca8514fd2f1d3260a99d7d37dfa5074
# AUTONOMOUS_TELEMETRY_CHECKSUM[1181]: 96352971e4b0c5aac376c041c076be3ddfc0c49e189746ed9b7b2c3508aa26b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1182]: 28c3bcf148d58879edeab030b2614a464a132d9abe252dd7104b4213cb05723a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1183]: 8bc79bbce2f8889cf1be1ed968a2d311affbcfc25e20a526343c7ec861ba4ac2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1184]: a9c1bc9ccaca3a7a2d1139535b882a3351fd11ded7dd8619bf67d71bd53c14bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1185]: a94b4ef62621a042919c713ad3d40f554646d58fc3c6928ee9521848f2182b7d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1186]: 3321652662a720cfc52aa12cab6ef8f4f3abb9633f88786a8d4b7e8b2c42bdba
# AUTONOMOUS_TELEMETRY_CHECKSUM[1187]: 58176673ad5442d0f6896b9813f706c62acc42ed3a3007375f3ba53bb7b3632e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1188]: b293b02c2df353289711a538a080906c82cd51c1580712eb14ac84d694d24bcc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1189]: 66896a9793648fced1bc97bd1170624372d045af32790fb37f5e7b211bbc5195
# AUTONOMOUS_TELEMETRY_CHECKSUM[1190]: 92cd6900eb4bd7762cb0532f32fd5d4421c757d1d6cd65e683a13af71e329f25
# AUTONOMOUS_TELEMETRY_CHECKSUM[1191]: cbb9cd66cec3f2e5b106bcd1bd40f7f5f71a22a7c7e4422e7cfa2770ae2b3a3b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1192]: f47535822827c86dfa410fd3d74edec547ee011fca5a3ed9316d513c57ce3888
# AUTONOMOUS_TELEMETRY_CHECKSUM[1193]: 744ac24f2821cd7934f91786b738a8683a08c97a602fbcd2df3229b44f1a1eff
# AUTONOMOUS_TELEMETRY_CHECKSUM[1194]: 7fc62b2318b967d9481930bdfccb8c37d9d52d3c896a0af2b2b72a52e8c43490
# AUTONOMOUS_TELEMETRY_CHECKSUM[1195]: 735c6e731070b79394ed23b2d3caf323989c72e46561b9ab3f848caa9887562d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1196]: b868014eafc7a3628058c7c31cca07a4e989f8991415f1ef7a4d67a2d3aa6747
# AUTONOMOUS_TELEMETRY_CHECKSUM[1197]: ef6040a0b90b571b7802451e18551b1dfd732cd26a00905bdfc54b9c58193331
# AUTONOMOUS_TELEMETRY_CHECKSUM[1198]: ad7768234e7f90544ef70b900b0d08253e2b134ac0070b4c57749a18e5b95ce2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1199]: c12ac9b32d32989eb3b4427f2f6d4691c8bed4a5ba0752f4d8c1896ce6cf4d55
# AUTONOMOUS_TELEMETRY_CHECKSUM[1200]: d00b77bd396903578048eb0c2d965c20c4cfa7d2d5c3395f6600ff0257bfb66a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1201]: 5a001800a706d1ab9e4f864c9fea7ed168463af9a48b49b26c72e73c71f5331c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1202]: fe8dbe5ce59be32ec4c98f33cae76fe0ce0ee61921900ca70229f5057a7e2ea4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1203]: 57dc721e433bb019b5d1d63037ce245545547ffa01510482c77852119418f0f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1204]: 2fb036b84dc2f460c71dd8e9701775591c8f5d23c83736eaf5e8bcf1ee4d2263
# AUTONOMOUS_TELEMETRY_CHECKSUM[1205]: a7fb4194ddf276bbb268fa7c1b5abde821f3de80d2a93b4d1cb1e113aab6dcf8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1206]: f3c5d0280a3ba773ccdf13198b478a6bfd639b41621ed4e7af430b092d0104e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1207]: 0409ab6c3d2443794fb9d0acfc3da1f16ddcca3066c10fbe7ada82355e2538c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1208]: 8d864344eb977230166b5d6d8e0a871bfd100a6f0011b0cf5eb97b2132e38c99
# AUTONOMOUS_TELEMETRY_CHECKSUM[1209]: ae728aca73747d875c068b30d99cd46a51c48d4fafd92766f7e902b15036bb72
# AUTONOMOUS_TELEMETRY_CHECKSUM[1210]: cc642ed737fc8ea0451ad5f46932dd2fddf733932cbc8fb4e0f6a489462353c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1211]: 638eec1e4b0466fad04b16b6d078f84cb459d3cfee8aa104695edd02c8fdbfb5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1212]: 2679cdc7090f26212e1f977ca28c8b9ab677e757e7a8a53828df71f92cb41184
# AUTONOMOUS_TELEMETRY_CHECKSUM[1213]: dcf3fde14434961b917c2bd65d61bbe8c7201c2cf1b503d1c1768f7cfab716d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1214]: 2f1de91378091c356f31e30162817556ac14c89260eba63f6ac2764cf78a1141
# AUTONOMOUS_TELEMETRY_CHECKSUM[1215]: 8337e5ac9df2af72398bc5787c45d1b710985259868b6257e37967b3072a1f49
# AUTONOMOUS_TELEMETRY_CHECKSUM[1216]: 721143e188aea55135c92438502be124072ff1b96590d4b33a5414d58d56b605
# AUTONOMOUS_TELEMETRY_CHECKSUM[1217]: 1523a364f6f7342fe1b5a1b5e1c655a29e757bf66722e4739f4263e693a410ee
# AUTONOMOUS_TELEMETRY_CHECKSUM[1218]: 20a747d62f57984cc872f01ddb65c6772544a9a6a0b22f0bd528d0a7c0b3cc6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1219]: 2f435c2a2d77e22b21a8373e6953834824ea0957305f08c774ac494cee4254ab
# AUTONOMOUS_TELEMETRY_CHECKSUM[1220]: 1e8285a2bf4cdfa0d03ed4432223432a48c5974605579dad99d89c9d1ead872e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1221]: da7d47b37caa3a9ba5b2cc6daa733d492dcf8bf154dd7b2231bf99b92779dbae
# AUTONOMOUS_TELEMETRY_CHECKSUM[1222]: 06e623d4c4b3560929fb94fb7042db467678674d07d7ba1f6891312f61247eed
# AUTONOMOUS_TELEMETRY_CHECKSUM[1223]: e7ff02b0c26016a1dfc3efbad369c2cf986e078ab7e8ad57f618b6f1828bb31d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1224]: a28468b924a2a32fd1490dd9368b485ab7917ab254869fc48588c13c572d44d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1225]: 36a472418e76490615d786362197e51feb63736fc48d24e9c82079015a953259
# AUTONOMOUS_TELEMETRY_CHECKSUM[1226]: 41975b1e325701355a715a9ad974716c060811ac0d45101178fa7ab882de159e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1227]: 731075a2d61312ceafe907e8ec42f44bddedae3ac0a7a2266021455bec006668
# AUTONOMOUS_TELEMETRY_CHECKSUM[1228]: 382947b12c2e5534e07068ddc59982d759473425ce12fb2c3f3a2eecdda67e98
# AUTONOMOUS_TELEMETRY_CHECKSUM[1229]: 3ed6e29fcb3254fb83c06a1dfb292c73ef07a838939b9c8b3ac0807917f85be7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1230]: 76adecb62b2e4054894191f3ce952ddb617cf7878089910b7a7c20ecdaeadfa2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1231]: 1599caa6e4668538078af027d2de25d90b1565b5c5014fbb2a7f9f55436555a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1232]: c6898842021c3d5d627e699699c1d7b3aa662ede7edcc96ca8fc4c544dc73daf
# AUTONOMOUS_TELEMETRY_CHECKSUM[1233]: caf3ce2b1dd1fe01b795e2461b0b71500d9c47fdc622922ac1cb86b368b9ce07
# AUTONOMOUS_TELEMETRY_CHECKSUM[1234]: 2a0d10d57c2f49261604ac8120022db12401a3718e7600fa7250a185a1095474
# AUTONOMOUS_TELEMETRY_CHECKSUM[1235]: e465c24c43f3d4b6bccb92591f20009c530a5206438585b4ca66083465a1e44e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1236]: 46200798f887d9c73bc0b8956b9d7dee89d5ef281add12dbfbe57aee9df3ab4a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1237]: 5a2e7d7136c5594297786571e20f49d5932f7fcc63c2c001b0ebd278d9e88288
# AUTONOMOUS_TELEMETRY_CHECKSUM[1238]: 7969df74cb343a2e480aee84f86890e664a13593ede8806c83bd69356ebdcae1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1239]: 9717783350da0f32d3a22954788eaaf1dd4e56742d205c958ddb1173f51c92a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1240]: e90e15c79b6f0358970b8f61a615e0fff7095c86f98d1510932d018d5acd2bd0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1241]: 21713ea52c175c20b7887017a629c6d0e5055bc71e791ab78b5c546c4d4b1f68
# AUTONOMOUS_TELEMETRY_CHECKSUM[1242]: df0840fe812af7e99b4be9a017c3cdba7e04e92bccba2c0942bad82cd7ee397c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1243]: a95002ef1c0b14e5cc397722a60278e2632569c7bd2750679e9a25c5c4a57506
# AUTONOMOUS_TELEMETRY_CHECKSUM[1244]: 70c3c36f217e378a8208257db030b430758d2318917e8e0b74b4d10f140b96ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[1245]: 8e6d29f49873698ff7102ee388d236c8feb8d513275042e599d96af1678d07b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1246]: e287a614954bf77bc876ea5c1b81d9008252632669bbd68600b0f8d09670c530
# AUTONOMOUS_TELEMETRY_CHECKSUM[1247]: ed279c71a99104ce7183f4fc9fa2af8672ae0a5bd35978009fceb30ae71fbe21
# AUTONOMOUS_TELEMETRY_CHECKSUM[1248]: 5cccf2ff809a9bac7e6dd4f21aad7b273601e23ce34ff90047d63670095c881d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1249]: 93a8e3234e2284583ce2799576f776b41a7ee291c6483c0df584d85e03f375cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1250]: abd2231cee0762bb018d41a25284f0446aa6e24de5742f4ce4dd3dd14b70b034
# AUTONOMOUS_TELEMETRY_CHECKSUM[1251]: 6e1f57b4125ec04ea48b5bc6fb85335ad3ff795d8a03b28ba12991ce4b2ad29e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1252]: 92bf0f537fb1d617257728f97f006e8428dacda84b1e969bb09b6860b0a9e862
# AUTONOMOUS_TELEMETRY_CHECKSUM[1253]: 5895d574ae038d84b5e7f985ca1a05033eddd33bc42e4f1d4974fb930ce6bea6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1254]: e591abbbddabf710b064fb4bd246f137f4762b4aa1cda715672cc34aeabacc16
# AUTONOMOUS_TELEMETRY_CHECKSUM[1255]: 94efbfbc8e3c0af5d6142325a0179e06869d55e742b9e7b169a0db5b0fa35b74
# AUTONOMOUS_TELEMETRY_CHECKSUM[1256]: 39327b1ea877bf0e67fbfd683fdb77b5ac2f4b1b64f727010febb504e0c26ccd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1257]: 36a7cf3732bb9655f16a276344a6f12baad4e3d649fb8763fea53e7db5baf59f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1258]: f5c4408f6ec871925824b9f9a314cff6fe3ab8ebab1fa45738ab5cdb309b9d53
# AUTONOMOUS_TELEMETRY_CHECKSUM[1259]: 061bfe235639237b2f439add8daa173b5d4c4338b508703df73772c3af6644b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1260]: 3816d812d4dc4c4f7ae0b878d6fc088bf05e24e2ffa23bc7675a01cf18739d2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1261]: 8917ac804d3551885d3a61965ca4a8eb0c77fe1f544e5ebce78563a8d7b436f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1262]: 90028809249ba710df5b68444c84f53d4b113539ae9d8a86e7f68a38cf1ed289
# AUTONOMOUS_TELEMETRY_CHECKSUM[1263]: 79592b59f47acca4d942b60ceaf7538c49551dc921cde493b21ce7f7509624bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1264]: c897dcec0858dcbbe21f589259cfabeda5b422d35e9c15d0a8507b226fab563c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1265]: 7c069784ad63cfb24830ef0967fb054695777b3ab35724a2ce598043f4c2b7d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1266]: 966ce1ede8af3f24ba748e74d1c1b924075b1338f568603021dbf58e5b02212d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1267]: 074de7e84b545bc7e9e11619b8bf40f45cc85ab0c02f005532e8b1da6b2bd130
# AUTONOMOUS_TELEMETRY_CHECKSUM[1268]: e442a9d293ee9ef5a19a138a8d42b476c08d261966f719f4c16b0d4a09fccc03
# AUTONOMOUS_TELEMETRY_CHECKSUM[1269]: 88cc2e06c9a4992452711a81b3b4a7bd563b9de822b7b4f20ab4f5087c9294da
# AUTONOMOUS_TELEMETRY_CHECKSUM[1270]: 77afedc4574e73bf5f2fb66842680e85e405722924b0f8cf7fba451896aede97
# AUTONOMOUS_TELEMETRY_CHECKSUM[1271]: 3fac0c3f66394d0b4dc27503027a5b3901bec6cf6425920660c1df048e82d69d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1272]: 058519d67211f1902031d837500d5da3d4dcd2df49dd19e4a342d37220439251
# AUTONOMOUS_TELEMETRY_CHECKSUM[1273]: e5c380ce8aa2fe341664830b9b2303892e38b534e1b82cb40a76e933e19961ab
# AUTONOMOUS_TELEMETRY_CHECKSUM[1274]: f54520e9164979427b4bfc228a2b86a94db9684f764bd1237d6948b3b2955765
# AUTONOMOUS_TELEMETRY_CHECKSUM[1275]: a324a13180628a0a2e3166922ccb42a3c03c97c21ebe41568027e999f34b57a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1276]: 5b0dba6ab9ca7fa93eec7706fb637b82a800a9c4f5ce28b79ae2113c8747ee65
# AUTONOMOUS_TELEMETRY_CHECKSUM[1277]: 6610f34c157fffed82d225a7782489c010701ef9213dba79d860e4911140a9b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1278]: 4bbe789b1f593a2d44f40c5515cb0aad1f2dd4379d3324173c758b8852656ba6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1279]: 504bc2c95ee072b2535a29d6fe1174975328b81b4f182b36dcf9e056e5d53805
# AUTONOMOUS_TELEMETRY_CHECKSUM[1280]: 30424af810a8dae9d99dc820ff7312fe018a739500807df92d52c769aafbf8fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[1281]: f986898ff8c953083d0483d6e41bf961e206e233ec188421ed3cb6045a587621
# AUTONOMOUS_TELEMETRY_CHECKSUM[1282]: 3d78c49de07bd23064049e813d34e1d439a4cb2b62b0a31c5f706ecc2634997e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1283]: cce52f265f15a4a59ad5fa71adc4e66d9374b01037ea4f6d46d3aa3295209553
# AUTONOMOUS_TELEMETRY_CHECKSUM[1284]: 11619f41db2a74a3a1bf51d84af0d033d602ecf88a9a7bc5ff142ae3a0678d73
# AUTONOMOUS_TELEMETRY_CHECKSUM[1285]: 23b16264aa473ff96295c112c24ac1d72728a6cfe3d1c09bc76ff79fef958aef
# AUTONOMOUS_TELEMETRY_CHECKSUM[1286]: 66bee184a9c1b51046bc1b4d8d5a989c71455b391f74751de79a262076bac536
# AUTONOMOUS_TELEMETRY_CHECKSUM[1287]: 2950c8a4cbfcd403b1a81eb7c8dd98b4868827c11ac6c83ec4fbf6609ef17c3f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1288]: d30860445b3800330c063f8e465e0500640f7570cae1ac5286036c8910e83867
# AUTONOMOUS_TELEMETRY_CHECKSUM[1289]: ea6f3ff61b8c0580c3a3af51fa34bf50465f641321bcbc72489f6fc11486c9fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1290]: 6f8f76fdb37c3b9f18a38588d1e0745d20bb73ae426255987df93c8d442b497f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1291]: da9bdf9cadc626585522364588185e3930abbdc1c5eb663bdb59a2a0a01d2466
# AUTONOMOUS_TELEMETRY_CHECKSUM[1292]: ab84ce6ebef1d8e4ce9ac83e9f023bdaa0802dac224341488ce156c0dda64b0e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1293]: f18f696e7280d7280e70bb5a3a2e46152809ae7d4dd3f51d9ec22ea27c58cbeb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1294]: 0f08f8108920e5333f507fd15f68dd8427cca8e9f7bc19199f9f13ebda5e23c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1295]: 685c5308cf3522b6c8654979b29dd9a439c20d3cf288089471da0628310fbf49
# AUTONOMOUS_TELEMETRY_CHECKSUM[1296]: 89ba2329bf3924bfcb369ef50ffeae46c22c456a0657ffdb509788b7d54086ff
# AUTONOMOUS_TELEMETRY_CHECKSUM[1297]: ac0b4443f9ca7cfc6cf3797636abc608e0d32335de451a60c8b8264311b9ed9a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1298]: 26b836a57f5045a60ada29e1f8ee8028921a91d28c13d7979a7c8d9b0960394b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1299]: 0ea022e4f19483b3ce835eb240bf256ee9dafd8980a32a5a9dc30d90af1e77a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1300]: 6688a3ad87dad909e3bf653558fe39a7c7549f39990e3130a9e2671f27e764cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1301]: d54084626e7c2a62b1d6a6f2f583a8df48e1dbbfe8cd977a9c5011d9ca7eaf5d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1302]: d2a70f393449039ab8d71eff6cd9ce26d71530e70ef09ed21574d6d90dc88707
# AUTONOMOUS_TELEMETRY_CHECKSUM[1303]: ef8b45d90403cac57a86887e54d383c2bc79abb6ac3f580ae9ac43de43b0f173
# AUTONOMOUS_TELEMETRY_CHECKSUM[1304]: bcb63c736b5d68fd53ac5e394a96a6e9e21e2eb74bbe5cc2a9a84e0242caf694
# AUTONOMOUS_TELEMETRY_CHECKSUM[1305]: 37a53c04df310abb458519ffbc3665b104ba0d1218f0a12e6c86a26288e6048a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1306]: c801d36a8339fa56d81b46c5115298ace2dd042a3aedb2d83601930f4f751d5d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1307]: 838d9631de1160a7ac640c96ee680ad73e187dd7c5a464625675b266ecf80e2e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1308]: c43eda1e2407199fd1d43458d35993b34a81090779775fe0e4478f2a3b18afab
# AUTONOMOUS_TELEMETRY_CHECKSUM[1309]: 352b0e3876c6fb259a0b4f6018cf36af14d1384bb4f7d01e71a3b7d0f1b99932
# AUTONOMOUS_TELEMETRY_CHECKSUM[1310]: 722c8c844ea8eaa7f38a0418a22cc150cc6e24b0067785cad3176e184c290719
# AUTONOMOUS_TELEMETRY_CHECKSUM[1311]: 0bfa7b2e78d653c06c61f0e9b2e9620aa46f8e80f461b8bf409d052f1545a734
# AUTONOMOUS_TELEMETRY_CHECKSUM[1312]: b8006a4ba63d48689a21fe2fe1648f502ce48b9661b56fff4719169e68c093ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[1313]: bd0f0177a4255783bffccfc43a777fa000f1399b48568d0874a42cbff9ef830f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1314]: 3ec8416f33b214469ce0f565380ef478eddc4b868ccc6618feb33cf26c45cd4a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1315]: aab4845bb83a90b2e0bffb1e2e4d4257e7cfe14bad79e56aaf6f993f35b2452d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1316]: bf4d8bd73ce66dcce2eea249c6e81971b54b556baed4d69c21cb5c6814baada1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1317]: 09fe9c149751b43dc28911d703d9734a18c58f553215fbf748571d11fe2934eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1318]: bc335f3f0e038559a503602edba50ae7b4c5a2f4ab8153b73782ede6939e5db6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1319]: ab0c6e5317262715b8946f2d7e18aacbd56ef0884c0528b31d981e74163d4ee1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1320]: 661eb119f2a309574d06e2f34295f2435047989a7f3bdac52444fc013204277b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1321]: b787ffa0da0230792e83a7f9b580c9b99dcb75db5db7f4bea213177089c96d2e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1322]: e9a6cffa5686d114cea9a11a1c1a943b9d10bea63856f483f30189ffa896ab52
# AUTONOMOUS_TELEMETRY_CHECKSUM[1323]: bbee4985bd9f4763e3e89d1fbcea3bff9b1b52dde0471c7e1027e5a951a0446f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1324]: 3b2b0230eea9f9687c53f77178273c86a7f14c92643db78462e603e8cf2d15d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1325]: 8a2aa203ca7a5c0aba193aa1adb9063de360a034caad99d7b92076593f15b753
# AUTONOMOUS_TELEMETRY_CHECKSUM[1326]: 5ba35e22a2cf98248761aec0b03d356a50708417c46839347099870c00358f49
# AUTONOMOUS_TELEMETRY_CHECKSUM[1327]: ba202bbe92b363333421dceb67873c702cde271622364018728e64462d72b2d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1328]: 7ce3b84bd45f0c588bf190f46cb0eb5dfbdccfff3b980a6f75468081c2a47d10
# AUTONOMOUS_TELEMETRY_CHECKSUM[1329]: 176ec477a599f6283ead7d1304c0d753d176da1a7f40d9db8e7eaf290af46782
# AUTONOMOUS_TELEMETRY_CHECKSUM[1330]: 1c2840900e67a612d16fa1c0b69fd0aac596d9a8615faca7b617290f3d6c99e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1331]: 24711cc2cff7cf84885c3525532e5a6d1997e699326195fbc0dfe1efc2009933
# AUTONOMOUS_TELEMETRY_CHECKSUM[1332]: 0fbe4dd13ad9e0412c8189b8691179be6a23622076e0204a633ee4a1ffc00427
# AUTONOMOUS_TELEMETRY_CHECKSUM[1333]: e8691b8db6555fce55c5b6490850a587d25cd9c27e09396428d8e2d2475fa7dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1334]: 9e922506a9039d49796c2822b954af8902d13edbaad484ca05fe6b58656aaf1a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1335]: aa566ad18be6367b58100ed1049f41c6b59643a8394198388a6904f10b54b048
# AUTONOMOUS_TELEMETRY_CHECKSUM[1336]: 4d0474044aea5b1b1da6e09ed6495f768ca96cdc668cea455cd9b69e7c7a4ba3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1337]: c4f63f83e156f61bede68b52eae7cdec9a7f888378538e62d5b02f89066eca13
# AUTONOMOUS_TELEMETRY_CHECKSUM[1338]: c72420970afa5ad13b462f2750cacfbd0f5eb5179e54ae6bae54a1628c9c2111
# AUTONOMOUS_TELEMETRY_CHECKSUM[1339]: fde9eed0076f7c52579242b55fd3cb8ca8ce97b4893e1bd486971584d7147d6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1340]: b066f47c26e0401282661696f2eb423ef59bbfb51b21d7602f2a031d66b8b462
# AUTONOMOUS_TELEMETRY_CHECKSUM[1341]: bee140dc4a6787a6a117889761bc72cf768c84da7810092ec7a036f05b54efdf
# AUTONOMOUS_TELEMETRY_CHECKSUM[1342]: 2980876aeaef3c2f6418e52a540c854ca57d53c4fd551ef7be3fbd0c5fdd0fe1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1343]: 09ba725ee95081a18fba44e114ff723eb2073bc49335fa0c8f6b12d846c274ed
# AUTONOMOUS_TELEMETRY_CHECKSUM[1344]: f4e7bf5fc8d927904a49f85f226fcd3862e0cc6feb1f2ec6240897b8b5114b2d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1345]: dcb6863ae00969dd2b2f9310168fabc031a9d07a8dfc197c67f1bf7e2e52f7eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1346]: 523904f55813f1f8adeba045b97b9f772c5e695625ace501003bef135e92c327
# AUTONOMOUS_TELEMETRY_CHECKSUM[1347]: c722186432929ff936406a72575f8a130950fe9130e813a3f527733a95b10396
# AUTONOMOUS_TELEMETRY_CHECKSUM[1348]: eab1bb1d237cd8c6e0e8f8fc076ceffac7a4a882c01bc706e434de8fe1eb4785
# AUTONOMOUS_TELEMETRY_CHECKSUM[1349]: 811503dd91b95a5d717ae910aacf2932296c0217fb167e91a8f85072758ad43b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1350]: bf1b82706733c78c8d2a4a35b4216f494f7f6eda34cd231cc12e1ab9603ef6be
# AUTONOMOUS_TELEMETRY_CHECKSUM[1351]: 75608de48830429299574c3ea58d07532f59962b3cc355838116f6ee25a557fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[1352]: e15a3a7bb9f007a0250bc6d8e4f601d534b4a1344f01f1c16109b02a815241ea
# AUTONOMOUS_TELEMETRY_CHECKSUM[1353]: 382124bf2794cee6d58956849c08a8486baeaf856ec05c61ec379a7c47250103
# AUTONOMOUS_TELEMETRY_CHECKSUM[1354]: 12ebb67b809ff0796ff3fd38ced6b172fc44aa9b247e0a69f65b03e1004db22c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1355]: 22fcb28bc78a86f3d50a8a797c8d59d9f623e8c846494a7791b6277558a266e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1356]: 4af1796afaedffd9129a750871e092f839adfba5a77c8b3e732e3d23c75a0370
# AUTONOMOUS_TELEMETRY_CHECKSUM[1357]: bebb4298875839cb6067d1c0140b575d92a0548ccc62ea5cddd15a45f72877d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1358]: bb6408c164c4f87c44b9e1a6b68c2b919c67625d0ce5f85b89c1d67e78ef0224
# AUTONOMOUS_TELEMETRY_CHECKSUM[1359]: 8f74212a6fbf3cf9350d152dbe427fa612ccb27edc643ed03bdf58b68dbb872c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1360]: 5e1eb58182a0b2125562fc52b69d833b644c700cb11744a066294413c7432c50
# AUTONOMOUS_TELEMETRY_CHECKSUM[1361]: 46e8d818a83610c15431ec64b00f8bf718307ab9f187dca00dcd80264cae71a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1362]: 5809b8da7e4bca5bcf867cc4e2f51e51378b708eb116b02aff84adb290bc9bb5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1363]: d5cbf4d8946f8917f47ca48986b3123797ab6cdc3e84d69f955c447b6259a0b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1364]: 05848af234255640f6fdd02fe6f770719c1a6331c06d8f5722c53ca3dc4ba33c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1365]: dcbc395a0a73ab6af7a0bbec9dd13a8718b4b76f425f26b555c4375c32e33f9d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1366]: 789d1e62c8e07f6a8ddc3236e0cf5f825e0feee185e49db6b9b472aae8b53f5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1367]: 31522642321a8a2a62dbfe77969f7bb2305ee442d8e9e07bb520733bd1b7299a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1368]: 4a4f1a025037a449c028e225090cd7df5f2eb92124b181ef1e613f0cb78f310a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1369]: e110de1afef96cc046368494a3959a082fad7c6e8c55d12c4ae9fe0633c7e290
# AUTONOMOUS_TELEMETRY_CHECKSUM[1370]: 74454115570d8ae36b0b0ac0c721790b37027f0246863e110ec4fcd6257d5182
# AUTONOMOUS_TELEMETRY_CHECKSUM[1371]: 22ab994667b710f4c7af2f4ff85cc9cb9e69e4be875f9352e0e3b35d6f063a14
# AUTONOMOUS_TELEMETRY_CHECKSUM[1372]: dab125b3794aeb3c6c9321f1b86c68bf53247c39644ba63afbcf3cb0b7302552
# AUTONOMOUS_TELEMETRY_CHECKSUM[1373]: b3f5eb77380cefca1fbf0e8be7702815ceb258d0d71756e7e9a6030e4766cd81
# AUTONOMOUS_TELEMETRY_CHECKSUM[1374]: 798a13c6017eff83692fe2d3ea9137964ee2b4bbc496d8082d555b414ff4e22c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1375]: 69c1e25729814e9bc073630e60d7c7d0e09158fd5be33998394dfa1d2f9dbf2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1376]: 5a29102e76930b798f59c1d7b13337d5f4f64f6642382054982e01d1a07329cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1377]: 7139bc6682eefd50501f8669dd68e233830520a88a5bcdd7f9646ed5378f117d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1378]: b0740fd6018365004a7f896bb91f42b08256a2fa22ff02e5a578d9458c77463b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1379]: 1e6aa2e24d6ff8b319e46d0215f193aff6df39c19978c45c0752ce4ef5e71944
# AUTONOMOUS_TELEMETRY_CHECKSUM[1380]: 2cdbc3dedcc28e02766e511667c3dc46e531df5f6d8ab36e8c3a0afb7f7f18ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[1381]: 784a8bfd17a9c0587e54010a8983d2bb3b7e5896bc4f597788af1d3aa7c99893
# AUTONOMOUS_TELEMETRY_CHECKSUM[1382]: 15f871add1314ed1b978cf6769c46eb997d3f1d17c982975ac0e28ab5320960d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1383]: f429bded38c1d17b1c3b702bea907090d6a520ad471df8e1440992b01969f4b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1384]: 467495a696247db80745e1528395d5117352cc6aead9ac4f3807743a3dce8b35
# AUTONOMOUS_TELEMETRY_CHECKSUM[1385]: 4832b629a10734c26514cc4056d61d0dcb50ac7378d6d5a1c6fa5e903e620b19
# AUTONOMOUS_TELEMETRY_CHECKSUM[1386]: 9b42ec19c8d2821e4ba934dac92ee9e9d670170e2bdefc4319017ea93dbfb030
# AUTONOMOUS_TELEMETRY_CHECKSUM[1387]: 064bdbfbc943f8e1cc4f6696521d49eab06726a94fb5f73d382668108135dec3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1388]: 54d65677e98b1b0fe1bdb4f606b9c9dee54f4ceb0f97b87d90c6d82fe9996c09
# AUTONOMOUS_TELEMETRY_CHECKSUM[1389]: 1bd1d3bf1714916a73c4c68a2aa894cc39a73fc4ee129587fe614c2f94cec3f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1390]: 6373ba10ebe8f615695cb8b278e1c1f3eac799c537107c4f8f2eb1a544129b38
# AUTONOMOUS_TELEMETRY_CHECKSUM[1391]: e1b36466cb187fa15f4efad4703409f436b8a76d7b3a7688debc13442ebd7dc7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1392]: 9bbfc330dde5172b6b056cc8f9a27410d92cbe9b9ba64cfcf623c73e61746fae
# AUTONOMOUS_TELEMETRY_CHECKSUM[1393]: 2bcf6fe042bf0399c294390ed7e1c5ed012ee9231de99d44dbf18ab16c65f0be
# AUTONOMOUS_TELEMETRY_CHECKSUM[1394]: 4e00034a3619c18c31976da2a05b5d0d741e7608af8d95e96f879668bdac2ce7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1395]: 22a53ea086e716cb264e22f5ec8d27a975f6b79eae9c925b46c555be9e947e06
# AUTONOMOUS_TELEMETRY_CHECKSUM[1396]: 5130b8f10ab26cdd7c4078d337fec5e25a621d271295d6425312a3d270350a59
# AUTONOMOUS_TELEMETRY_CHECKSUM[1397]: 93a1d9f6342abb561e8922041c9f13b81f9120859b5169e582d899a19e01a581
# AUTONOMOUS_TELEMETRY_CHECKSUM[1398]: 49700ea0c9a0d4f94fbe1830b33d4b661d22408d55b448baf30abc112bd98691
# AUTONOMOUS_TELEMETRY_CHECKSUM[1399]: 98885398eb0c4b1ab88fa63aecdd863cf80e2743d064fa88b95b21b60531ac12
# AUTONOMOUS_TELEMETRY_CHECKSUM[1400]: 5ed957fda46f3934f1c11a779ed717531869afa27d4444309b0ceb8b06ad7ac6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1401]: b004bebbc4514bbb822aa8927c0c4d8160779a45e24a59d88cb050f8ee1b699a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1402]: 5c1555de4ebc29fe059e5c5bc52c931c90c817ec322ab958891f35337842a884
# AUTONOMOUS_TELEMETRY_CHECKSUM[1403]: 5eb4894ea7a756545309f3fbf0b80d3f598ffe9e0d23a2790ecf49f272009a45
# AUTONOMOUS_TELEMETRY_CHECKSUM[1404]: f3e95d036f3a7b0ebe72e3a577128c7122f8456dca44af8e2f0748c07900f953
# AUTONOMOUS_TELEMETRY_CHECKSUM[1405]: 9be10c0d23e236f5cb5d2494ff402abb7eb051f4a18fde09e620966083b23462
# AUTONOMOUS_TELEMETRY_CHECKSUM[1406]: 437072d066b9e0918b9de8403335119065ba010eccfe8f2324b08217714d5f6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1407]: 0c131f19b3538af208cefb02a54e2835b5332c45ca436e9fc2616fb2dbd90321
# AUTONOMOUS_TELEMETRY_CHECKSUM[1408]: 027f8ae3f1a998faae1d5d256071c5704d308d5f05680787dce9ee5531681166
# AUTONOMOUS_TELEMETRY_CHECKSUM[1409]: 3190e1865bec61ec8a162e33c84e06df5db88855eb513c9391d33e0c3c2a949c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1410]: bf7edc311cef89c77b67a7e8799ae9807ca1a5a039b9a35563398991a2f35414
# AUTONOMOUS_TELEMETRY_CHECKSUM[1411]: 6b93661cc9365a7427f3ef0972dcd471904ed2cd90a224567379a01ef9c38d3a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1412]: 3b803e367a13300db1274cbba981861bdae0933152088ba381d3c1a150cbf673
# AUTONOMOUS_TELEMETRY_CHECKSUM[1413]: 090d15bc7bbd6b6c306b2cc6215a681347a3ba962258a53cd229c82862436322
# AUTONOMOUS_TELEMETRY_CHECKSUM[1414]: 8c5fe37340372212ba02d14212fe9e259ee75ef6da8cba63acb04a1d4f02a48a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1415]: b97275779752579d1110f094f51748dfa89386aa1104e46cc12771fd958e9320
# AUTONOMOUS_TELEMETRY_CHECKSUM[1416]: 2a126f6a9614139acfe1e83873defb1329a14b96ff124ea9b9b7bb10f8de7590
# AUTONOMOUS_TELEMETRY_CHECKSUM[1417]: a39b3fc782a39f2653c71af2eb3eec648b3d21992789d842c3af3539a86bb4dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1418]: 19f1beb390a8e406dd83cad2cbea6ea2299cb6e1186ad5e994f6fbcb48e7c6db
# AUTONOMOUS_TELEMETRY_CHECKSUM[1419]: 4d79cf5773e232e798f2518db289654852fd67ed744c2c0cdc3e8edee68dbc8c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1420]: 9ba2834927d6a49041f5940a4b04b94d8174d3d2836bbd3f85397a98281f1f8b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1421]: 09b95e5acac3a6d55e304c2387755b16eeb6ed396336943d313c48ada5e055d6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1422]: 893bfa26c1c4a71db6f3a9fb7123f3ffb56c23acc6393f4e94813c264c4f0aee
# AUTONOMOUS_TELEMETRY_CHECKSUM[1423]: abb114e57b48be092562aeca1d6951dcdd38b9a31eb6a3b33dbfc99115235880
# AUTONOMOUS_TELEMETRY_CHECKSUM[1424]: 80ed392d11f87110c9d1e80dda034acfd2f41c5c41ed5f26e1150b000b823217
# AUTONOMOUS_TELEMETRY_CHECKSUM[1425]: a421aa20fc931b7d06ada9f9d00e28006fdf6650a208614ef23b60f464b89835
# AUTONOMOUS_TELEMETRY_CHECKSUM[1426]: cf078a8550d759d6d06fdcf2dc921388e0ec246e6be56867becdf9bb7cf9aec3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1427]: 4f0a6e4ee4a97eaf7481f78e3da228f35e6bde5fabd209515b4efe733f07681d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1428]: 8ad57cd4662eeab128ee91358df0cdf7448da416e5b66c8d5cfc5b133703c76f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1429]: d52ab2590d63b7dbc0f79903d3cdde8c376cdc33a5f45aad7ba53e7922514b83
# AUTONOMOUS_TELEMETRY_CHECKSUM[1430]: 76dc1d78dfbc8af9ea0cd47a49fbf179b7a288e555eacc05344e341004c55ef6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1431]: d937bc4f7730707ff88ff4c78dae2ec4c830ef3448179aee0fe3a9dcac2d1d0c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1432]: ccfc9eee681106594abff8521653f77c11841ee3861c22b30703357d1940a258
# AUTONOMOUS_TELEMETRY_CHECKSUM[1433]: daba2ac6db38241c7f7f82c8165750c907675b6c47b3513864dc4cf091db04cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1434]: 004db5481034eecca187e3fd46b73407892f3319563077b093be951c07afe3e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1435]: 7091528c4a8d748581ebd229243d0a41da5cdd390c971f3f7e26addd89eac544
# AUTONOMOUS_TELEMETRY_CHECKSUM[1436]: 546392b5dbf4850c8a59073931194b77794439f75bfd94f3419ae9fc12f418d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1437]: 6f4042bd7835636a0aa97b99fda825cd7610066afba31244e96aad2fcfa30028
# AUTONOMOUS_TELEMETRY_CHECKSUM[1438]: 786563bfbdc5ec46247e2ddc02f9d1b65665edc5c7b43a782cd8648bb06ddfc7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1439]: 48cf2b23cee384999faba0c5735984981a1fe3e86a0b3bfd1b3b644b691ee183
# AUTONOMOUS_TELEMETRY_CHECKSUM[1440]: 9e984218c2f6122f1f59a41e6ee2c269655b9f92ceec9e607f8ab304b5c1aa5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1441]: 22efb8dabeff8e3ce6f2a88afccfddd06ac4dc1c6ca47db3e90103c6b2e730d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1442]: 33531f7cfd22c06fa811b958fef456143cde7ad0be86982700143aaf3b8f6800
# AUTONOMOUS_TELEMETRY_CHECKSUM[1443]: 5f3ec6f31a3c3a030936ba5ac6de000d2da28ae1b6de182a872c2c9cc5aed2c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1444]: 1ac3e2cbdd4e020d455b0a7016e052377c1a0c5fc5dbc61a06cabeb64abb3092
# AUTONOMOUS_TELEMETRY_CHECKSUM[1445]: 65a4a5eda34b5c236618fde1693bd4b39c4eceeb0cb21b69fae8c499b8d79006
# AUTONOMOUS_TELEMETRY_CHECKSUM[1446]: ea849f8f8b4193adbfc4a843ae714d59171e5ece0862ee1f32e41f49e542c915
# AUTONOMOUS_TELEMETRY_CHECKSUM[1447]: cdbf376e2d7d5c1d5dfd86db3fc0ad2b6335738111f0dcf5b483d119cbc7a6b9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1448]: afd2da74caeb071e5295be1f7ae5728c66c83bafeb645f99da319385400584a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1449]: 92cef189c8fdc4aabe29e6b34b1a8680756c4d3ea1dee51c2f4467d5a147413b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1450]: 1d7a7bb9cab1b32f5fd111b7578fde1c6b2aa83da131bf0ee9b213ebf65bc7cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1451]: dce7e54b3e5095b8ddac41954c33f3bb0ab868e2556eb992d6743e7f7ad6f111
# AUTONOMOUS_TELEMETRY_CHECKSUM[1452]: 1c37c40b2677065319a9b5595d272a41ce68c47ce26243cdf0d3825af40810c4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1453]: 9bfe218e4e7a4c4a3845446eec51b094fad4d81ae45e7fdd60f39ae8015dad18
# AUTONOMOUS_TELEMETRY_CHECKSUM[1454]: 4f110f3dc272dedf5887e0772358d34c117e3c9ba0eef6123fc70cc81cffae09
# AUTONOMOUS_TELEMETRY_CHECKSUM[1455]: 8aa63a7992420ee2c0fe39c93b1c8d5e0328bcbccd53d49ebeb3213d91f695a1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1456]: 05d87d59b41694cc368f24f495303f7d6b33f2f6dc3462019452b8bbf798d36f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1457]: 5023433a988933d1f2ac0cb8bc811fa8d8691231458e35d1546419e68be35096
# AUTONOMOUS_TELEMETRY_CHECKSUM[1458]: 79768102d26c67065fcd24eb50b5300d95f6c41afbad471e97f6237828c8f115
# AUTONOMOUS_TELEMETRY_CHECKSUM[1459]: c64f7ae58a169527d36da10013cca2429710f363126ce977ea991c3d0fada396
# AUTONOMOUS_TELEMETRY_CHECKSUM[1460]: c29bc7c8c4dbbf290e3611fb8e9abc0c6d1a8e7978297d851d095db5510229eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1461]: d97486895cd5f104300e49cb23d1e6e36269aa6999caea761944cdb1083a8a5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1462]: 09c41968565aa8c85c14c6f9c389c5482ccdf5c59c525a8115035bbc7f22bfac
# AUTONOMOUS_TELEMETRY_CHECKSUM[1463]: e857d3da3e7aa64d78ba3519a6da9cecd11f963dd20b731286f9bdfc1805ae3d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1464]: eacdac122e6f5fd506099744913c0e4ba38d2256435f38caa8e444ee1799e772
# AUTONOMOUS_TELEMETRY_CHECKSUM[1465]: c08fedcc4efa4f1febc18e98cdc735e108ba4ce5380a805eb88aacc0d1f8e8bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1466]: f08cd71df40463a11f7c35150c241dad7861829111020466398547c6ce11dc1b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1467]: b4b04b192bae098c772390d0f0c1f875b0e3d2208b1dee41bd5c40072d0416b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1468]: 73e9af6b361cf82bceaf9d8f4d2a5cee56bb30cfb6abcf0cb9c0bc55c34e8247
# AUTONOMOUS_TELEMETRY_CHECKSUM[1469]: fdc92619f8163cbeafc7822710ff6a4ca802b35a0e902b7d54f952ede330da57
# AUTONOMOUS_TELEMETRY_CHECKSUM[1470]: c12429b2bdf149b50632e16010999fbc32eb2c062e6c9d098966529849e6abe2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1471]: 0d3bbcc5cd6de0dafab3bd9ce6fd41af63de21b242faa240eb6fade24da5ceaa
# AUTONOMOUS_TELEMETRY_CHECKSUM[1472]: d078b9ab08552ca1ff09e41700d1fd12392a904d0ed943a6e3419151d2f0098f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1473]: 7de4e8a4ffa6c3eb03b3908feed0a5a9ccb3146842e3d14c165b90549553b5ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[1474]: f28b7e3a7dd1f8107a22ff681ddd7cf960d59fd4230d782f3a71b18923c10469
# AUTONOMOUS_TELEMETRY_CHECKSUM[1475]: 3eb09c7fea4c6c0cc84c519767a270044bac3e80427ab96b7659b755d3bfa9fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[1476]: 90df48edee14ab6c6ff31d17cde91d7fb1c2866a37180e2770e7489fa3bcab42
# AUTONOMOUS_TELEMETRY_CHECKSUM[1477]: d5b64f33a30cc8382119106ee3a89f509c04b6a5d665e1accd07223e2bf6b4d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1478]: 09ded94f4a5b780bbc7e03c617516a8d4ff6d2cd3e7cffc33634a8392d427003
# AUTONOMOUS_TELEMETRY_CHECKSUM[1479]: 458888b9226f2045312f4b9cc30178521b29f1db8bbf714922bab08904dc04b9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1480]: c511df2b0a4ae97b1f03cc441c3a346912779d102e5a877a054518c9eabf6b3c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1481]: a85d4e9f85fd7373bdb19437ef25065880e86a86154fd339d7613b8cfc407bef
# AUTONOMOUS_TELEMETRY_CHECKSUM[1482]: 16f943e532681f903d9e74904a5fbb166879deba7d9c9beb8caaccb4a66c6491
# AUTONOMOUS_TELEMETRY_CHECKSUM[1483]: 038caba421a64e1936392a328283d615567c94d54e004c6e09636ed098e546b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1484]: 5ea29e1653d803ba2af8127c6f548b3533df899e5bec6e4d8389daed3b8493ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[1485]: 8591fc5d14d31270c1694fce85a3ad7688f64bcd77a730331cc825ba3f8de6c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1486]: c55750eed9c01990be233985b8557c963f66e74a052576a916f7477b03224b01
# AUTONOMOUS_TELEMETRY_CHECKSUM[1487]: 5961db0f3543673bf79056a396d314dbda3494affa8e89a30016b9f3464c3516
# AUTONOMOUS_TELEMETRY_CHECKSUM[1488]: 81da035c0a92b1f125b90634c86c36f0ce4f6ab2f7c59ac868e174d817d794c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1489]: 05e136f422c85db0d563d9c76b061447d1729b7e64fa7be68e33476747ed13d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1490]: 90fd9136433c1995bb7591a0db8101d16f9fb6d8d311a2c242b182143f8dd880
# AUTONOMOUS_TELEMETRY_CHECKSUM[1491]: 57c9a0e954b4c8f2b099e0ccb3775873e528e6a86b67c8550fe7ac36e91fb9e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1492]: 302af105c8b366d30b66b0b10373a83197a414b0c91c0aeb9b1e301e10a02c15
# AUTONOMOUS_TELEMETRY_CHECKSUM[1493]: de25bfdfed7b30dc261ce79a3a1a4e0dcaa4179a3724dba9d47a7848c37f38ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[1494]: 40df8aadb530ea59f71add860038f1c322a59fa80f151101ede067da5c98da8c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1495]: 3fcdf04c89bd31a51f6daa3025872796711198c3a4fd7f01a115ba1d2e93e3ef
# AUTONOMOUS_TELEMETRY_CHECKSUM[1496]: 6b32da8ee2d20cac6a88f9ca42dfceac00afbae818220d4274be50afbcbee95a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1497]: 34488a6bf9e6a8311e90831c9f7ed1d698c5df07ee51c26aaffca39503d24a37
# AUTONOMOUS_TELEMETRY_CHECKSUM[1498]: aa81e8686f4c62a088e638f0e42bb1c86f56bcec7ece70f113525d9bde6c7818
# AUTONOMOUS_TELEMETRY_CHECKSUM[1499]: 26c99d98dcd82243170d46fe6290092f78e286e8c507dcdd1dcea3182d69cef5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1500]: 1b2116ac77252934da80dea4422054825e3602d3e61bbe18cf43174a44bb876d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1501]: 8ad0a5a5200dda838b9073c4ac3a88c65d76f7dbae042018a5ea2d7284dcdf98
# AUTONOMOUS_TELEMETRY_CHECKSUM[1502]: 17196cf04d349edb0d80b54004ccb1b2bfe50b5175f0a6e2331fa5f6ef5141fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1503]: 8712ecffa6b2dfd2a52e98dc77445f1973367105c5f28d4e58003cdcdb0751bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1504]: 51021f656f985a865e4301ecbf464e6b9d73f7b262bc599b5cbdd15d96d707e1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1505]: 884c3c1bb4e0f5ed5ad6e5495abc48c0341640080a0328897d2a054055a34237
# AUTONOMOUS_TELEMETRY_CHECKSUM[1506]: 256aec4fde61b73fe83c94fdfd9dd782b92905283d55f5b1501696bc2301554f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1507]: 7d7ac181533feb2298c150904396d2052d4e4bffd5958f457a07da184e8c902d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1508]: efbfdcabfc8555ce00cf65216a86ab24d961c25697cd3193074a7f22ddfc13fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[1509]: 5cc339d114fac637da8f345699cfb122b36b2fe9e481f105e2930da73708285d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1510]: 3f0f87550b3b1b0e50e8e7ad4e07168b182427acc176c45953b893a74bdb24c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1511]: 6c304e003de66eae4fc2f6848d7b8a2d514def6924e0f9e5dd48bfacc68ead5e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1512]: 8121747d39a4a90238a55607e5906846bbed64f8976db260074415c5e2874dbf
# AUTONOMOUS_TELEMETRY_CHECKSUM[1513]: 867f99bb8696afea38d0ffcd5b36c1652d70177ed343a992b73db17963b45b8a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1514]: 8afebbc053434410ce961d4d02a238e40913c8412a1090879f75938acaf29021
# AUTONOMOUS_TELEMETRY_CHECKSUM[1515]: 5d9f5344cc754a46ea33b79e5dbdd4c1a9f082f56dc6c3792d5aaf8bf04128a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1516]: c4edcf6f874f436691b374e73bc6c142770854fd536d0da93a33cbd4e1d20fb1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1517]: 8a1a872d1e6141d9502656a88eb7c7a3e9be3eec3fe67ad1d0fa68c2ef52b2e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1518]: 233cc3cf89352bae44d7dbf2d8fcd57ff5272c6e525abdba223fdd74f326fe8f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1519]: d21979725d6e8e8d549ee3c4ad5327e38617aa680ae087e6431dc2e3b94ffdd7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1520]: edfae471df813a5c1c203d7af62896dc245f412b766408c853a5390e765b4ef9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1521]: ecb3a89f7b82a1396096621489a93d15b92fcf8519aace97ac87e9f20744f05c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1522]: 6480a7a04b2d05f09c047d2142f67aea2f802cea908031c9ffaa4ba3ff49c00f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1523]: 522281f1532d02286e90597f490511070b62eff2de04644960f96cd3d8f021a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1524]: fbea1fc08c8c0a1ea47966b777c426022a82997d6f69d56a5bf8bfd7d1a90ceb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1525]: 4d05f387a18f1764fd797ac1920532244be5e1284212b968c6e0f5cb4ede3edd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1526]: 2c75f64e2fec20d85c9869b778e1b448ffa4c031b4fc1b5a8490a3b11ac7e053
# AUTONOMOUS_TELEMETRY_CHECKSUM[1527]: 42a1c7cca053b31437db80573ef93022d0cf0fcf4ed1985b7c4a746239f7ba0c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1528]: d68ead91bf46d960c2e9d4b4fac655ae3d527a2522f29b9e9dac35cbddb6dfbe
# AUTONOMOUS_TELEMETRY_CHECKSUM[1529]: dc294333147a8f72475a04ffae32be7f0cf4def361b1cfda886f434f8ea194fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1530]: 7c9f4794bbad691c42f1b7f2a6ebac745c64847d01c7bfd50efc0bc1e10178a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1531]: 6259b7e4842d6970e5d9949ed9e8f869c80a0cfcdb1f265052978c9764e4e831
# AUTONOMOUS_TELEMETRY_CHECKSUM[1532]: 59b891fdd3ce4ffa4dbe93b98946e94011d675673b6d1ca0e2cefb730c899c8e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1533]: 2dd89c3587e37b0c2282309a09300e4e342275e523ab5e2929b34cd0e0a19314
# AUTONOMOUS_TELEMETRY_CHECKSUM[1534]: 8d40b09480eb6484df83971f7ae0d54beeec623dca36b89f92024a37b74448d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1535]: a9398a3e75a67c7abe5f973a29225c86fee412cc82436d34f79a93389abe7c0b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1536]: 7ebfbfb4f251c7a51d18d4ec1fc33a3ab107144bdaf594eda901c3234c1952bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1537]: 1bc95f44f21209f0dabcf3b2cfaa6638a68465c48e33a9598117cfd94365f520
# AUTONOMOUS_TELEMETRY_CHECKSUM[1538]: ce43e5e8a4085a6ac8aad1b2d87337a2c34de940994499f9f5066da9f7d75ce6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1539]: 013cba0546cc4702d516e437682d89d038f79fb935df8369aba8fdbb33d87345
# AUTONOMOUS_TELEMETRY_CHECKSUM[1540]: 9cc35cf20d8b80dd63f67adb6fe9c791bd740f802e1e2226bdba6c9c60311d87
# AUTONOMOUS_TELEMETRY_CHECKSUM[1541]: 8152f7f837453dbfc36f2fc50bab15861a2e6945489fdbf241da52f2297f4972
# AUTONOMOUS_TELEMETRY_CHECKSUM[1542]: 27356fb9faf170da160c12a360af1245cc71bac9cb953ae2d948417f69beaf26
# AUTONOMOUS_TELEMETRY_CHECKSUM[1543]: aebcd568dad9d47f1a3859d9e5b48fb4839967fd7de8d8e4f8c2bf3902cfdd03
# AUTONOMOUS_TELEMETRY_CHECKSUM[1544]: 3f07e6f2beff1433f4462c582f263d2fd2c21355af1f188770de7e526c61d895
# AUTONOMOUS_TELEMETRY_CHECKSUM[1545]: ba335ac7b9d14ab0435cfaa6388a108e4c53892e5f22ab946397ace39bec3266
# AUTONOMOUS_TELEMETRY_CHECKSUM[1546]: ad6c91313d8acfaee325d12e5a9cdadb20149d52c87a5594903f87091595bbf7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1547]: 8970f6fdfd98667573b8dbf3ad4807e310249270a461f78d830304bd4b282057
# AUTONOMOUS_TELEMETRY_CHECKSUM[1548]: 6a61db68d54ef891f65d9abf050a2917364de271940eb5623cc6f55d09cd850c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1549]: 10d86c34f59774a8777e0563e8e8767d2e12638b502c29c988205617d51eff7c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1550]: 9f40afc1d6e4c2e55a6391f17697ca2912a247f132b84bdbbac2e79c034d5ae2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1551]: 69920005c9ea384bf1d1f8047441f570ca0b1af10752e456f66c4cbd0448618e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1552]: 18f2a538237d2fb431da573c054e3631c54f30df746c7463fda0c7029cef52b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1553]: 9a9baacb9e653879e13b383cf6e767168a528604133e0b928c930afcadd25795
# AUTONOMOUS_TELEMETRY_CHECKSUM[1554]: 831d6aa5042b7bbf0f429a0d7213d56518aae85dce1123ab938067899f064d50
# AUTONOMOUS_TELEMETRY_CHECKSUM[1555]: 3ea0e747d446f16f17f71b3212a0e11df08c956cacda924c93ac3a11955ae06f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1556]: 0f9e171c0cfcbff7011b276b9295a40f7868167908d6ab8f58a7d2f400971ac3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1557]: 26c330c6fcd0d70b8494cd0c6dd3fa61e50f5027927d7f9644d0b52e7c12ea1f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1558]: 7edf1c517d7e5d19efce1f518f2ee2bc44fa58b63b36bd2211982b184fa305bc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1559]: bf6958cd9d6f96d1f60b97b7044078541d88a0b46bb0b6e63770fac1905a3adc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1560]: 1fa023d6a9c584799c0c95b6c7939a29b1b2148a9d231bf0794283e99511978f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1561]: 4a26ba8ee8c50581325a9c53d0a22efdb190fc8075c482d68b5ac7450a1171ff
# AUTONOMOUS_TELEMETRY_CHECKSUM[1562]: 218438c67168c7d8d6316e05cd2494536ae12460d3e5f12cf9680583114a97e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1563]: 3e374e6b4e79f96d3a284a380b7fdc5bfb8ca98b668a9727793ab5b2b52c90fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[1564]: 1758727986481c91e0e8351aa154b37d8ff8207621ae71ae1f93d2de0db2a514
# AUTONOMOUS_TELEMETRY_CHECKSUM[1565]: 400b2384dd1807b883af968b616051b2607b3ac272ca38bd66674f9c3c40a04b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1566]: da696958f23a3753c957cb754fedf664f1e8f9dedd6282892f2b1e8056222cb9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1567]: 662342b93cc278b73fdfd87e9560668c0bc333c3cbaf443dc40344adf6debba7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1568]: 66fd06bd603d741e6eb1945e97620677635d825f7b7dccf9413a7edcb3d00e6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1569]: a42849adc6f4cc3142a4e027d6bc41a3b36f412872ab7d727c81db54ff922add
# AUTONOMOUS_TELEMETRY_CHECKSUM[1570]: 5ebb47b1452a12f43e241f6d1570cf0a96e36458b81848d004455ae9b81abd95
# AUTONOMOUS_TELEMETRY_CHECKSUM[1571]: dc1db1cdb32a4ee9364fadb5af55d7624c2aafe8666f4f0329aaef045f54dc60
# AUTONOMOUS_TELEMETRY_CHECKSUM[1572]: 9d082327126b189067869ee0b144fa425e3dbb94d54974c2bc568dcd5d698415
# AUTONOMOUS_TELEMETRY_CHECKSUM[1573]: b16d676a84e07affb6884c485e1b58f8ddf2fecc7d6d86934256e1a229bb7af4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1574]: 3b3cbc6eb804f5b863f30ea663b37ae8879b672f96b08ff047d4815c2a4c1300
# AUTONOMOUS_TELEMETRY_CHECKSUM[1575]: 79e7437d4c08ebde3636e6329e4473c6c556caa8a3974ad6ce8b590b43164216
# AUTONOMOUS_TELEMETRY_CHECKSUM[1576]: 82c19bae938f5a9d32138a5d1f65ad20dc08f78610bf35298e0017799397f8e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1577]: 54cffdd30dcce1076a860362a60b1d2259bc1662b7a208b75b3f6ee0bb551312
# AUTONOMOUS_TELEMETRY_CHECKSUM[1578]: b13de2dca90ac4b08fab6025948b920c56f3c221c1b6791ed9efc3299b323922
# AUTONOMOUS_TELEMETRY_CHECKSUM[1579]: ccf918e2b2c6ddfe8c668ebe3297812198f405c36ca114abcd87a0b4978af276
# AUTONOMOUS_TELEMETRY_CHECKSUM[1580]: 9b889ba87accbc9cac0da56f5314a6bb9c0e190acb9a32ff5c0a98c3e2f5d664
# AUTONOMOUS_TELEMETRY_CHECKSUM[1581]: 7559e057ff9851f061b6d56b054f3e62280e826f0aeb6f939c356ac59257258e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1582]: fc9ff3eee56f40f416187f4f252c827eb5a1f20795058e9b5aaf74c9cdb40315
# AUTONOMOUS_TELEMETRY_CHECKSUM[1583]: 08ca486d8fe1405f32c81a6690cbd42ac7e0ba2139747e839a3f164fe58444b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1584]: 5f7889a8b73d510123f165040ba03ef2298ae6f07b8510655e6a067243d718cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1585]: fa7b9d2f6c835b9c173585b617157b80efd5868fd48d9f8cfd80ebb7a1163f7b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1586]: 99f3f68fec8a7dc66447e3b9f7c4fafac124bf71a9261c8cc08fb3f8220e5fee
# AUTONOMOUS_TELEMETRY_CHECKSUM[1587]: 14ee376a1b6d7ba58150d9e501e0f150c89b569e20e62f7f60812d7c820b8df6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1588]: 5fb8639662a7eb23f502b44d14cd8935f3b1f04cc3151be0019e4a7ad42a50c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1589]: 5b47d6528bb14d18c66cbba4c59b18f29e63674a82caba73f940f145bc0d3c58
# AUTONOMOUS_TELEMETRY_CHECKSUM[1590]: 8102268a942e89861e491ef55b6b911bd2df546cf852c34b944350cba3bf22eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1591]: e89e6c3f58b360eef4b0d90abd6ef0751db01417ae079e53c55baa4a53d6a46c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1592]: 6e6bb9cbde892bada5efa5ea6e3e0efdc99be35f50b0f7f30f1372b5fc275f01
# AUTONOMOUS_TELEMETRY_CHECKSUM[1593]: d94c6c598ab56ad34aa9046654a34460cb3844a55a49f6db783ec219fd307085
# AUTONOMOUS_TELEMETRY_CHECKSUM[1594]: 46dbf9691663b322e96f14e535522e5a39ce66e9ed333e373b3f968b6e49b46a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1595]: 5e03bedc6d75f28bbea017ca742690a7a115efc7011f8c2725eb1a999a83fb8e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1596]: 438e6ff22440c835894ae1ed64f61e0a3f89315d681292c2a23f5869abb97021
# AUTONOMOUS_TELEMETRY_CHECKSUM[1597]: 1c5dc2d853e90a7b05032c7db9a40964c8bfeb14fcfaa14da3cdc60964893a1f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1598]: 7c675af8604dbc104abfc352dc5dce1f265d5ac0f75263f1571f8e6b60c45f95
# AUTONOMOUS_TELEMETRY_CHECKSUM[1599]: 899022cada7342cfe85ef674fc78cb6c61bfc464ec6c8e6567e2a329d1a5f318
# AUTONOMOUS_TELEMETRY_CHECKSUM[1600]: 3989dc8385f3bcd3f4bd323d65c4bb3dce46bb374d8de38adfa5c66364b3240a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1601]: 40568295c0dc73580deed6c9255130603b5b40a2f08c9c06a54ca4ed102936d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1602]: c8670fed0bb7c66ffc4853e1edbc5d5b74ff128c5ddb8ef23bf58f16451e4a77
# AUTONOMOUS_TELEMETRY_CHECKSUM[1603]: aab97f5a4918725982cde9b05aa48b29280abcb88b0b3a92c051492d0efb23ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[1604]: 7661dd387cc65d5bf5f476fdb231d0bae9d3d936df50cb9393b4022486ee67d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1605]: 3a160db836c161ca7c5f5983c52ea0fb03db9a18c64368c61718fc8773d19f97
# AUTONOMOUS_TELEMETRY_CHECKSUM[1606]: db4b85fdf9d7edd5ae12a08b0dd638e5b174949e771127a8f823383979be291f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1607]: 91c9f2f210ac258b5ceeb39d3f05b3833f2a12a0a5dbbb5b9f9c9ea133a164f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1608]: 0af662ff5ee9d46ee9c5a5cea939e8c85ac022b3a60018b95337cc68844d8be9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1609]: 5bfc3b9b88734ecff89932b6b3b069d2726126f0fa0a4cc6e7109375b8d87ce5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1610]: 6d85778be0a5083d1e0f1e565f668bc0c334edaa99de2c72a3eeecc9d4d57d92
# AUTONOMOUS_TELEMETRY_CHECKSUM[1611]: 3c894646bc6681ecc1be50784ef0b1a99b4e7661a1d19f72cd7dfbfae2d48c6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1612]: 98b6c521ac863788ac5f74e50120f121a9f6e2af76c9fbdbd7dd04261da0f14a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1613]: e8f3c684b92a4a62f5b7956308a87c4e375d93129ea83668ab9d31affc3348e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1614]: 62679c12213c90e8a038be5df955172d2bcbaa5261ff01c540480bf3a301800f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1615]: 20ac804e5e8071bd033dfe0d97c39c938c653af60104d3a29284efa3ccc94ec2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1616]: 17d7edb572a5ecc6db8f1230a5a7e8279d06740ffbf2d05f4e394569a3ea01cf
# AUTONOMOUS_TELEMETRY_CHECKSUM[1617]: 7e4b25a829edf07da7a0ef6df226ff0589346da3b228f139fb95eeb118950c76
# AUTONOMOUS_TELEMETRY_CHECKSUM[1618]: 395fa8ec12b00a44792eda9c9b6b503998e0e4a0fbe96cbd1174c8f78c541290
# AUTONOMOUS_TELEMETRY_CHECKSUM[1619]: f4510f1adf6530f51c1ad2063546a7ce9a079d2ddc507924d9b3ba5204ae01d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1620]: 16899ea7c33d387d8c6b4f2640393f8a4efcd42b5d163788cfc499da4a2b4619
# AUTONOMOUS_TELEMETRY_CHECKSUM[1621]: e9c23861b0ea72fbefd4e802951407805e69623f67019882dbd33a0874ef42af
# AUTONOMOUS_TELEMETRY_CHECKSUM[1622]: a8caae8bf527cd9fed4ca181825d0515114d81c1c3d7569cd4c67c5b59e11289
# AUTONOMOUS_TELEMETRY_CHECKSUM[1623]: 9b2a2519a9596eb5c9b5b1013eea467b7fa2d438bd6855436f5c9abfbb5a4790
# AUTONOMOUS_TELEMETRY_CHECKSUM[1624]: 49870dc4509fb8541a1b45f11cf36a14f0fedefde56f9492b8d6667628927f6a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1625]: 53757fd0a6f34a6d4f1f6f59359530ec80eb9476ac79642e8d84c0a23f66844e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1626]: ee6590abebf765f6e35184b2c657537275ef28182b503ff5ed2555c8151b8014
# AUTONOMOUS_TELEMETRY_CHECKSUM[1627]: 2d5d6bdd00f7be3ded79e24f3535798b900e84e9c43a0bdb3dfacf5200ff4b67
# AUTONOMOUS_TELEMETRY_CHECKSUM[1628]: a47af5835d98f4acc0978c6a5d49ff3aff79fda606053a3e31b40a4335e4a38e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1629]: 5f8a3ed2b6c007ba8663b97fbbd8a36105c755edf59327948d7c78d0661306d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1630]: 86c9254754025f21c8958e0b57c706667e29850dff2992bbde76757c45235b9d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1631]: 26096bb78d46e00a259378982efcbe81612b03f58d7caab398f28a487896e9de
# AUTONOMOUS_TELEMETRY_CHECKSUM[1632]: 4a2c8ea85324c5fa3cc8761e87d3fd7e9ff0123763177522a4e9fb63ce2976ee
# AUTONOMOUS_TELEMETRY_CHECKSUM[1633]: 1d496fe2d0474bff309bdf89dc52967e624475069ad337327d37a58dd88cae5b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1634]: ebd21e761513e25e239f873e26c694928ed7d44dd514a7664519a2ba6f68ac66
# AUTONOMOUS_TELEMETRY_CHECKSUM[1635]: a257fb78193d585be6b7da475f40f0ac37cef4289e51bffa5fdd7887cd4544e0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1636]: ef58a3c698834fd856b46b9e058abc453569f52cf55c7f206d47faccadbc687d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1637]: e3ebc1cfbe2199f1ab2b1f5398256913d25acd013f600111d18b65dc9f94d650
# AUTONOMOUS_TELEMETRY_CHECKSUM[1638]: 1aff4d7df19c9bed836579d3057871616b7a17e62de51f74e9b83cba65817c0b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1639]: 367f0ad12d45095af842c02a4cb1577db45d154b6bc2dbde567124aff381c9a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1640]: ece9712542508e97999dffb8654cc488564092c421d93d59730009a15e23c8f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1641]: eec808c19fec8eca617f2b037bb4ef0b7477fbfbb09f5a1784c86941e1a1b22f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1642]: e3cf45a35d87ebf1d7b7df4bb57fe61b47514ad1b70ff003bf023725a5e29229
# AUTONOMOUS_TELEMETRY_CHECKSUM[1643]: 6d07fbcd0d242fa04b0de66518d0c505824fc7cb52036f44d2f6fa41649dc9f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1644]: 1ceff9228c1a2ebd481ce3937a61328f0b9da3bf1fd81368d0f40cff462fdce0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1645]: f5ca4bd136f5e816eed8c2c6cc1322b1f0bc2d795a83341e7e60538c4eb0dbfd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1646]: a6f59f795d15acf7aadbb11be24f3581e0e609c82c5c1855fbda4ce7b59f2cce
# AUTONOMOUS_TELEMETRY_CHECKSUM[1647]: 92335723496618cfa22db37534ef94b6a11ee7ed8f1e03196994dcc697c76b7b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1648]: 1c4dc997d023cc9cb35b5784067a8a415c0a16bac12d3f1895f0e57bad039922
# AUTONOMOUS_TELEMETRY_CHECKSUM[1649]: 874b60d1265435ebc9cc8c1024a8cf95c9b96737be353ce2f4e6b44b94809c72
# AUTONOMOUS_TELEMETRY_CHECKSUM[1650]: 2e7de8403954cf0f5547946bcc278c3dbe656b6aa38891621d380e183065bf40
# AUTONOMOUS_TELEMETRY_CHECKSUM[1651]: 426eb3f681bc29ca7ac665f33a24b6dcb2cb4a30a2d760644b24cc6d55a35e3a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1652]: 2478941d471193fdeb612301170fb732a5cb4b39b952df3823a8ff97ef0d2d8a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1653]: ce07caee307bcf5216f990e56308224ba64f2299a9f9fbba708492d44ee55e68
# AUTONOMOUS_TELEMETRY_CHECKSUM[1654]: d4b69b5fc159e30e2277180ddbd81e96e482afd222a64a4463123b7767c3dc55
# AUTONOMOUS_TELEMETRY_CHECKSUM[1655]: e2065afde0d9ce994b16301208c34324db197cdd1349b68c862dd39a7d7acf50
# AUTONOMOUS_TELEMETRY_CHECKSUM[1656]: a307a61bfc547b7e41fbe0aadfcac2a1c42317b7aa22e2835e4ac06bfbb6d26e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1657]: 646aacedc1990147d2de90fe0f4bc8729be3fe317ffbbb3033030940b3546f99
# AUTONOMOUS_TELEMETRY_CHECKSUM[1658]: b3941b230b73289e172b12c571f2fcb027b6ba38bfd3363f21ee9de63da075d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1659]: 79ac8f41b9183d152bea78af2b8335426e3b672f51dcabccfdf4034400c9286f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1660]: a7815f4fd161cc70c61b5686aed89a9926c0e6b214cce99b597d27ce19cd5325
# AUTONOMOUS_TELEMETRY_CHECKSUM[1661]: 323865806ddc9b0e732f14a5be6a2dfd549698a1d91b2a0e80208e8242676b61
# AUTONOMOUS_TELEMETRY_CHECKSUM[1662]: d6109e0645c52ccd5ead27716b5bd969132a8a6c52263230658b424b79825740
# AUTONOMOUS_TELEMETRY_CHECKSUM[1663]: 83a7a01ba1334c58cba2eac9f96f9fd17b83e19d06c1c0c9ee4d062784ae8690
# AUTONOMOUS_TELEMETRY_CHECKSUM[1664]: a7f68681f9a8e91427bdfba77dad463a07fbe41589873872fad1a1b52101f5e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1665]: e6c749a429e172768b42e4b66fe2994bb8875d5f51b03dd99be7a49a08df11f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1666]: 40cc9af0418a6a6e6a644dbc588b3d8b96e4a2f9aef4c6ca27245c530c51bbbb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1667]: c23c5eb20e7c22a9c578e3165f067ac2c3420e7b17af8e4acca7a6fca65ab6e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1668]: 442c19fe86f957d9a91c942e10d0f99360cf9b7cbbc8af6b6ac402962a389cdf
# AUTONOMOUS_TELEMETRY_CHECKSUM[1669]: 06f7a934e38bdeac28d525dc69baf5fdde8588192c1bc33b9c78a632889152d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1670]: 8586847e8ddbc7d589f6f847ac9b62a6e47abb07aa336eb8d7a2c2fd0183db6a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1671]: 5ca8b0096a8605b720db26a19958684f4c4351a55b90f9f5ad31b57fb1fdebbd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1672]: 20ad3c29260b67222eb764db1c8576de2e91a85b402db613eba10270b76b60e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1673]: d9d8e5584811262f59ea004b06e9bf0a82458279bbca1f447978a77149e53b44
# AUTONOMOUS_TELEMETRY_CHECKSUM[1674]: 7dd1e37ba203129152eb7c695f0bcba890d998bf5cdc059d606bfe852a33b626
# AUTONOMOUS_TELEMETRY_CHECKSUM[1675]: 516adfb09587611a35803413e6963c07064fdbaebbb1623d5b77366b41999344
# AUTONOMOUS_TELEMETRY_CHECKSUM[1676]: ea1f400134af6c414c8ff949846acda5e7689830167f3f17e8fdabe2bcf5407d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1677]: 323e57100baf400bf75956c3e7e01478e2d41cb945bebde0253177646057613f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1678]: 06fe068aeaeea429fe679651a7d0c2552dbd5be086e405fba7f3adccb9f8293b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1679]: 78b1b20d88690c57241d28387dc11d8e8bc9a1d003f763a16cc04efdc7ee6dea
# AUTONOMOUS_TELEMETRY_CHECKSUM[1680]: 8840fb1663f16246869082ccf4fabf22b02459af576eccb0c6ac4c2436d6e7bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1681]: 0eef52de1fa09b1a06f557a956821b5e5260a5416612ccc97b26bf5d3654e614
# AUTONOMOUS_TELEMETRY_CHECKSUM[1682]: 67c0992eb0081dd17cf2c71c8bff2ff3193632266cc1f8860b8ebca53c4ec92a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1683]: 80101ad1b484cbd9821c916ab33a649a7559ef5b0cf37f01fbe27c16300ccdc9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1684]: e90fe52585372473aef98ec49df7e51250a9f333486a540104fcc41e085dbafc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1685]: a54968039f90fd1217b0900bb90421b9b7ab1b2a9b83ba1615f3505635f0f7db
# AUTONOMOUS_TELEMETRY_CHECKSUM[1686]: 1e2eebcdcab39964db2641f6c14a20c611cbbc9b775e5d4db93531bbe2c6926b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1687]: 6b7dab3f4f082840f370d99eb061c1529c90c33bfded8391eecad09702541a9f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1688]: b3ccfe0906c6ead2ead5328485b75a9721e6b9915a26f5fec58341a744f63360
# AUTONOMOUS_TELEMETRY_CHECKSUM[1689]: 69bca297830c8b0f9f4ea36a4d38d5a01a32050b018f553dd09482d5877c6f33
# AUTONOMOUS_TELEMETRY_CHECKSUM[1690]: 5c35407ad3633613503b5609e7b9420bba6d12782cf5267aae0cc10d5c5d3a18
# AUTONOMOUS_TELEMETRY_CHECKSUM[1691]: c0d615a990154f1616a8ed26c7527a96c8a8323ada8e929b879b57dd5f752037
# AUTONOMOUS_TELEMETRY_CHECKSUM[1692]: f0934e985fbf2f30654105510ebc9051003d729a83dae985cb8d9fc4216a20f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1693]: ffa91925bdbff49b7b58fd2afdb058cbf3b84fee8244f88ab437d4761bc81bff
# AUTONOMOUS_TELEMETRY_CHECKSUM[1694]: 7ad80eee86e1f832f52c3d3c5da37b071e26fccc2c42a91763b812282aa3e9d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1695]: b3f9559a57dc1a89b7e70c22aced215ba39ae48a3aecf6f14133b80d4a6d11d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1696]: 5691ec9e62ceb1222370a3eb8e2c0a6a45af7d1d78b46aae33b91b82beaf69e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1697]: 4f233a2af5fbb0afed768217751c11898d2eed68c2bdb15a81cc2808e2e4c761
# AUTONOMOUS_TELEMETRY_CHECKSUM[1698]: d94082d07ec2574f2a3c0826af8c7c4625c6f3d9a9dcec77e468863b280b72f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1699]: 38da0d91b6638f8115638c756262e427325d7b289a07427efccf3e23f1caf240
# AUTONOMOUS_TELEMETRY_CHECKSUM[1700]: 01bbdcad9b304874962a98a3b8404cdbcf38f23b013f8a912418229e7353f2c5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1701]: d440817aa1c8304be64cf98c2a99e506f8998c8fbd153adf7304602d549acb58
# AUTONOMOUS_TELEMETRY_CHECKSUM[1702]: 8f01b7a391dea4cb5f34a116276fda957f9b2b90e0d1c4f8ebf02af66ecfd71a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1703]: 3faa56aec2ff8c4237870889fcf77e20503e4c7a640f05733802dd73df193905
# AUTONOMOUS_TELEMETRY_CHECKSUM[1704]: b8f6e08db27293e1f9a642cac8a10d275ad6e2d802582679e762c17d59229ed2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1705]: 303a29c91d6d9b81770f3c67b934f4154ff59e34e06cc306cd0b50ecd7667044
# AUTONOMOUS_TELEMETRY_CHECKSUM[1706]: 09edbb4b2662ccf3ff0edd707e013435ebace019156b60f4f1d62b6bb8cde82f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1707]: 30c03546f42184cea0c4f207be5686bd2cf1ba9914f042378213cecc9dd129a5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1708]: 38f00eaff62fd640b86717b3eddab946b8b1fbb4b1bd52a80f070ba6b77f115f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1709]: 137ab898db6b5b1c6c83500cd6795a0f61f413de4c67b3fb9a475b8e727c01b8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1710]: 87f87e2342d75836875790bd0f87ee4f9b0a2d6f7e0709d661c85114f46a3fec
# AUTONOMOUS_TELEMETRY_CHECKSUM[1711]: e794c73046d1ac83aff39c18a39ba4ff7591e62638fd260eef8afbbc3d6ca227
# AUTONOMOUS_TELEMETRY_CHECKSUM[1712]: 7f0eac02af3c308794e5cbe64987e85724667c75fe9839b3b5229b62ee1def1f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1713]: d29e253ea6ee1668d0228deb697f67a93a1d388b5b1d83320e045c3df66270fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1714]: ffc0952b5c92702da1e3adf72ce318cb9e0846cfc1f362359ee2b3d95f7a26b5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1715]: 2157faa39505d96badeff653c58763d991dac542a8b54b001cdcda279eb0a065
# AUTONOMOUS_TELEMETRY_CHECKSUM[1716]: b8d206625aff18f05d5bb2b385582b4f16bab4b5d709a2eb8ec4e41d4ac1ca1d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1717]: 333baddcc004d7bb9094fc0081f282f9e2b691f7e4ce53eac069cefd814bc4dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1718]: 49e5aad3844ee91fb08446aa73b7e9a06b30820e1b81d10bc885508843b60e56
# AUTONOMOUS_TELEMETRY_CHECKSUM[1719]: 2857e02c3d14fe8b9396d50b46f3ebf9a8971d203c92e87ab61dfefaf87df132
# AUTONOMOUS_TELEMETRY_CHECKSUM[1720]: f3f360d63fa0f49ef4ee787df1e794100634ce00fb47024bc7fe96a196093d69
# AUTONOMOUS_TELEMETRY_CHECKSUM[1721]: 5aba60b4eaefd352bb3c2386a93e412a433151ed0ff537286d6d35d64335a459
# AUTONOMOUS_TELEMETRY_CHECKSUM[1722]: 5864eb677d516932840e50f819019cfbd1ee380b535d101935f9783c5e64c421
# AUTONOMOUS_TELEMETRY_CHECKSUM[1723]: 1fe314456adc0a4abcd9c68bee338d3de160f72c7bf1c64eacf4da26e98d51f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1724]: 5302f17fd422added3f3c7e283062b802b13c60b27fffbf1c0da65e68d2b6ec2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1725]: 2126ec9bfa9d7fd27fe57f5ca010d2d1a79069965ae02e779516f45a23dda6c4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1726]: b6577a3e44cf5f28303cb37545cdea91b6fdecc03cef1056881c3fc16dbbff4c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1727]: 2304e4b0e8324abfa1c497148377f0d6eab9980785089a54f76384224b6bb82d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1728]: e4d8700b749126508e59e4c88675cf368d78a5dfdf1d0f10344a7c91cce38492
# AUTONOMOUS_TELEMETRY_CHECKSUM[1729]: daaaca74a7cdfe61b26eb34f5a4bbad7b43f5924f57bcd0c9549caa3bda3466b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1730]: 64f5e9188479c11a9f14d4b47b627acb87934ac6f2b1349e01f0557eae0aec85
# AUTONOMOUS_TELEMETRY_CHECKSUM[1731]: 1580093ab3b07a65f7480370e5cf9b7718191dbd111260507784491211565731
# AUTONOMOUS_TELEMETRY_CHECKSUM[1732]: e3650c7168767a701373f4c436ecd70f5c84537ffe72c6df40d7a49df7768a29
# AUTONOMOUS_TELEMETRY_CHECKSUM[1733]: 4739dbb52565a93626cbc9073c9290a3f7ba3da3d962516a3ae093104924c6ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[1734]: 5c9d2567d2ac9a45c2a6dd69df23a41410c49d35f55f39f3b5c152f51e28fe73
# AUTONOMOUS_TELEMETRY_CHECKSUM[1735]: 2f83067ce4f5aa47179d0db77d7bc1c57eec626f9dc09ab3002a8aea87c5a783
# AUTONOMOUS_TELEMETRY_CHECKSUM[1736]: 330af7d3c17c9bbb1f392d53524cdd11f1f4c2603f519880999d1e0f08bad4ed
# AUTONOMOUS_TELEMETRY_CHECKSUM[1737]: 91a87aa1dfff01b95c894b4e82b549068ec4a6a57e53ef3cd1125798fb3dce17
# AUTONOMOUS_TELEMETRY_CHECKSUM[1738]: 903df874dd33395aed9d969cad7e40a27a83c2e826d0d9536f103f975f53560a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1739]: 14fb4773143eb9065cdd79cdd07c67e252921b1f3219acc248a6e187ff822fe9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1740]: 3a26511e9ff6ea0fe2fe104435bdec25011f03e21df7b8a0f802c128cbe13845
# AUTONOMOUS_TELEMETRY_CHECKSUM[1741]: d537b10497f892b56b84642ff6615a65902278777b0c1001a8178d5e96291c55
# AUTONOMOUS_TELEMETRY_CHECKSUM[1742]: accbcf224c1d6df36e8ddef7dc1f82c7d91b8a40a1edd3ef45d11416b1a402c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1743]: 77967287fa9687dca119e72cfd7ebc0c753df648529f832cfe4ab0ec316ff58f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1744]: ea6f469cd25cd578f22943b44c43158cb91144f21e7b2e059b0d2b041d9bea55
# AUTONOMOUS_TELEMETRY_CHECKSUM[1745]: 31a57844d24d16ca79085e95d89e56bcbe2125462ae31ef0c9fe8b03a18a7ea0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1746]: 817841239201be667c8e6b5a5cb6132ba97a08b1a8fb01381271a39d7a141a6e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1747]: aacb4813a38afab3ac3060d962c2050348d80b45a65971886d8a379925c16f4c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1748]: 12f7a2a91dd3ec4401a4da56220351e7e2e9aa4505644845a1ea616038aecd01
# AUTONOMOUS_TELEMETRY_CHECKSUM[1749]: eac6c009092b8edd7d1d0bac8dda109c62e298c5507faccccc8bee6e505691f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1750]: df802267cc7f9a7a951d3280b5a3eb3edbdf904f79363c2c7815c7bd4ba7d140
# AUTONOMOUS_TELEMETRY_CHECKSUM[1751]: 14894381451a05e0afd74e9442ee32449a4d02c9a20913c7fd148d12b242ea20
# AUTONOMOUS_TELEMETRY_CHECKSUM[1752]: af68dd431f0d12d62882fd5bfef9a71b4386736464ae12db033ea3d5214d6369
# AUTONOMOUS_TELEMETRY_CHECKSUM[1753]: a1651cd2576b908de0196059552f752c360431f9cc2b8daad0990130cd4df52d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1754]: b58d22be169f4a21be6e7f8ccc5c8e19dd57612b47f565794405f70d4d630132
# AUTONOMOUS_TELEMETRY_CHECKSUM[1755]: 570975787ea66bb6e43aa8dfcdf2bf56f7aec02d2cedf3b5637a0446e9a1f09b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1756]: 6389c5a1cab415362a9dd95b41699272e01f7eff38664d656539164ca9610fe4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1757]: 4317f250f3f19caa57eb003ac26e68463a3a782c47619d6870c782abf3c7cf89
# AUTONOMOUS_TELEMETRY_CHECKSUM[1758]: 0d288b1fed41d4e29853789f8d37e52ada9cd42a06a6752d764a22f461e36b03
# AUTONOMOUS_TELEMETRY_CHECKSUM[1759]: 73eed8f7698f9544bcb89b2d292d07e21671b27fa234b3c2cacb0d36a8ca64ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[1760]: f34d141c1bd5adc704b4ee905a27d24458d3e01ee11a8153a175a2c886558102
# AUTONOMOUS_TELEMETRY_CHECKSUM[1761]: 0c614a0b6e755836f910c867dc9be176bb85bc1b667cd04468df1fa1c6d84dfa
# AUTONOMOUS_TELEMETRY_CHECKSUM[1762]: 00b77bfc5feec29df62bc338fbf733984ab847469ef928b9ac9cba78d35d5e3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1763]: 92ae354b1d0b92f9afdf2fc2efa8a4aaaae2ce41873206108bf292d29d386a30
# AUTONOMOUS_TELEMETRY_CHECKSUM[1764]: e3eb4392bc5935e74db01b1b0a12c88b6d6292b10da899d1c5f826463196f562
# AUTONOMOUS_TELEMETRY_CHECKSUM[1765]: b86f6dc19c69f3e9f0cf4c92af3f877e3dd91f82f86c8f8f5cb3e5e3183a5d77
# AUTONOMOUS_TELEMETRY_CHECKSUM[1766]: e5384c11e985de890c742a73e65d7dc5c53ebeaef164bac9be0ef31f4e043e13
# AUTONOMOUS_TELEMETRY_CHECKSUM[1767]: 5f6e48cf7e7ad5e344ed085418f66251323ae6fd065dad9bba2f9ed295b95d77
# AUTONOMOUS_TELEMETRY_CHECKSUM[1768]: 8aeaff0569f3835ac9d80f0379d481a8156aa21df6adbbf294ec49f7c739bc8a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1769]: 2069c69eb8b72d06c30435a838a674468a3cae03eef879333600f5ce9f499633
# AUTONOMOUS_TELEMETRY_CHECKSUM[1770]: b563305f782779757fbca6e5c723d923c96446c933b03e438d78f797cd410c7a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1771]: 7c886396267ef495f725510f96a7a4cacf937b4f7fd978f506b65d9688747fbc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1772]: 0fc2b257b6bcc0628efde0eca15e6863cd2ec5e088bcf5be81fd98f60cfbd745
# AUTONOMOUS_TELEMETRY_CHECKSUM[1773]: b5ba998a312990319762c243b3b9d0a059f0adfb8f3420a35290089a6d658e73
# AUTONOMOUS_TELEMETRY_CHECKSUM[1774]: 77f257f89490cd0e3721decbcc274a17c73998b99566cfd7143c8d70f8e90e93
# AUTONOMOUS_TELEMETRY_CHECKSUM[1775]: 83191761acfd3197420e7542c6397da28cb517452a356447d88634bf0573697f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1776]: 30a36278bd4016ea7422e430a66a3c7a219ffd0b0f2e5a41e8213f94b19de517
# AUTONOMOUS_TELEMETRY_CHECKSUM[1777]: b4796c5203a89eb910370a5913450b484637ff19210cb6988f5dd0ca1789566d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1778]: a6688050a516a6e47931f0cae2cfc7f114696dd92b9b5322e474d1d04743f0c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1779]: 51af820f6fd2521c83b0f306dfb9a1f6b1ceeb3d4ece1b70d01f77b56dda0be5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1780]: 96a7603c5ccbf71846f43a4a4a4edb6c9f6c1410915bcfe4aa17a036dffb9342
# AUTONOMOUS_TELEMETRY_CHECKSUM[1781]: 4b14b6eb064b253a54d29f34985d96159a3d736b8f625322b9533b18fc4a2be5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1782]: 1f2a51ee6358f87cc945ef0043426eb36e81bc30210851c792bdbc01c2644d63
# AUTONOMOUS_TELEMETRY_CHECKSUM[1783]: a44be74e137436a2d938504220eaf774e062636d623011ebc23482fc46e820da
# AUTONOMOUS_TELEMETRY_CHECKSUM[1784]: 578a8c67409042658ea7fbf04c1bd8f5fb8ac1ace4012ecdaa20df9d763689b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1785]: bb74b26fcf02c3d0be6514214d12d56f532ed5b82d1773105ad293cbe8fa8c19
# AUTONOMOUS_TELEMETRY_CHECKSUM[1786]: bb6cc7bcc9460c93cbbfa61a35a2094f0e33c08e2630bf3b19f2f180f9718d00
# AUTONOMOUS_TELEMETRY_CHECKSUM[1787]: 6d804b9049843120918a6bfcd084fa660dac8b2bac46adc04fcea9d81d6e0c61
# AUTONOMOUS_TELEMETRY_CHECKSUM[1788]: 6ad69720ba8e4f00631df20653a684b4226f057d4a9159e68a1dccb2ff77c24e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1789]: 0c346ae81f99b871054689280a0b4f1ab9a0663abd03721fe9f69c92f048e5bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[1790]: c33ca8440d1e622f0dc903ad9166137a6515b5f4cf4ea10c35316f76e672eaa4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1791]: 5cf2f6d66e91565da96babe4683d5501f96c4ef0de94548f419f03c6c8a46cf7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1792]: b1f7a311c68deb52a45b47b35cdaa3c1ad632ddd027480722476aac3020a8586
# AUTONOMOUS_TELEMETRY_CHECKSUM[1793]: 74c4f3134f76f94537848c6bfbeddb5f35c3cb38e129b06019eee83d0d85f553
# AUTONOMOUS_TELEMETRY_CHECKSUM[1794]: 0cd5892384c7dfbc7057cffd6ffc2c90a1260e5b66196cfed2dc095f910c6ab2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1795]: f8f585624f9c17de78ddda8a8922dfdaded4ae7ab7a373f64b42c3f942434649
# AUTONOMOUS_TELEMETRY_CHECKSUM[1796]: 26d593855e5bc6e4af70e4c8f17b9468f5728a5d717b425501beafb3b8cce009
# AUTONOMOUS_TELEMETRY_CHECKSUM[1797]: 7686dad6cd24292419c2c11e9d17943fc121221e617e9e8d67434fbef01b9ff8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1798]: 3c51caef49e0077af33447b1fe3ecbeb2955de77dbaf7298744f4e0f7628fa04
# AUTONOMOUS_TELEMETRY_CHECKSUM[1799]: 7d2dad3773ae2e616921fcc9d57178112ff8866eb696e3df80c89ddc7e588142
# AUTONOMOUS_TELEMETRY_CHECKSUM[1800]: dadd3e9ac21e62c15fbcb08aaa935b3ea4e28c9128e4894310b4f8702ddf6a2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1801]: f773da8de1ec2c890fe731880e0614995f0016b3680cc75624073088293ed955
# AUTONOMOUS_TELEMETRY_CHECKSUM[1802]: 1a3f6baf27fef8c63345ad1c5b42a21d0570774f34f81e28bcf8111f19ebe687
# AUTONOMOUS_TELEMETRY_CHECKSUM[1803]: e74908514680679668ded4494dd6c37ee250211fb2698c3b8904bbf36c48cf75
# AUTONOMOUS_TELEMETRY_CHECKSUM[1804]: 16c9ec404a6aa54a548ab6bf5ffb4e52369db3fee9e73260798b65952e721f2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1805]: 1d552deaa838f4adeaac636dad7fdd7e4d93f4771c9e961fdf2af011a9141ddb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1806]: 3e11e1c7b85d670fe3905de941d8999a0546659f2acfb285b6dc4867ece07ce5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1807]: a415295e964cb015b6f7cd380402e0791b001de621d85e528fcea5984e8d1a87
# AUTONOMOUS_TELEMETRY_CHECKSUM[1808]: 1f6cf6c5bd271360818f8932d4351600491d01a8d78f96e7dc2f2bb831c6eae7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1809]: 1404898865745b337708630b275ebd7b017540166b5dfbd81ffe962e4094c117
# AUTONOMOUS_TELEMETRY_CHECKSUM[1810]: b8130c283479a84c83bc7ce680eff605df342e423d8e000348d61cbd94feb965
# AUTONOMOUS_TELEMETRY_CHECKSUM[1811]: eaf1551053417d8d29c997dd3ea0d7deb53fba3902d775b03edb25040f435364
# AUTONOMOUS_TELEMETRY_CHECKSUM[1812]: 17157130f83ffeea02d36a23dba1d13022621e23ffc34eacc0f242c347e3e832
# AUTONOMOUS_TELEMETRY_CHECKSUM[1813]: 0a143cb3c699ac8f5855b8d469fd391245c6d6b2c025a30a5bcbb8ed28c39e34
# AUTONOMOUS_TELEMETRY_CHECKSUM[1814]: adbd9a1ea379e2d4612c2a4ce8f6718ccca7c3f1be4e1b710dd98f4ac71075e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1815]: 5c22f579936fa7dc9cb43e26785a12f71ce37d27b54169eec1073f9d90bd81cf
# AUTONOMOUS_TELEMETRY_CHECKSUM[1816]: 2c8ac359aaec1ffd4cbc16bba24d642fb518953ed1319d7696f51b02fb1e5846
# AUTONOMOUS_TELEMETRY_CHECKSUM[1817]: 2477236d54fd33820bbff1d10c0f604fccf301df37499d08152cc985159ff55b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1818]: 29f030719b9ec9755bc7f30540516c8f4269a2083413e4d32f8d16c6a227720b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1819]: 6c13065978c98be483f8678479b7b3435f8cfeee53509ea356a62efa301890f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1820]: 35dbffec9f92a5c7b7fd8436e5ef0a81efec2adc9f8ae9880eb47ee7fa49432b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1821]: 45fbfd58fc7a3f5a298be3b2161f53a6e67d4a03c722e6b2f7f282a705e90ed4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1822]: b756400ab7ddb0bffdbdbfeee1f573f681b2ddf4c2e2080c7ef2d7a468bd1ff2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1823]: 9e2ca6f8da5ebaa61420ceaf479986cf58fa6caa79710c56fc11c9eeb8e66835
# AUTONOMOUS_TELEMETRY_CHECKSUM[1824]: 4db3643cb2fa5cd1fc27f7866ece4a2149fb78b3de06d2bfacfc626903c7c0f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1825]: 17913769ac1d2881e55155bc49f9ddbb6e66a3a6b1d2214184f7308715c3b815
# AUTONOMOUS_TELEMETRY_CHECKSUM[1826]: 233fe4636ab380979e51f345c781ce1e33cf04d7583e1f432f33b597a17f8f4c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1827]: 93cdbff1d614c34543d4f48387277b48448249f9dea0e8ea43b4f4fac2560949
# AUTONOMOUS_TELEMETRY_CHECKSUM[1828]: a8b51039f58c75a33db5fd1aabb0e9b3bcd6b88d6d3774284a43e78a1d56b1df
# AUTONOMOUS_TELEMETRY_CHECKSUM[1829]: 2f2959ab448a7aeceefcb16dbb5f34505a41e32946ffce78a34a2483560191ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[1830]: c0ced1297bc70951d4061201a2a0a422a77fd059704d716e15a59ea88c1a57cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1831]: 778e1535a7035f8c54f236468e9b63dfe0f975f17532ce1d8cf78f49ea2a0268
# AUTONOMOUS_TELEMETRY_CHECKSUM[1832]: 27c8311a1e395d3ef2e065e66fcac6758a87302626291798d70cd68e41ed5a75
# AUTONOMOUS_TELEMETRY_CHECKSUM[1833]: 8e94abad393056220c175daa6c5f8c4186a82fa016f8ca4b1831dc5f3f38da63
# AUTONOMOUS_TELEMETRY_CHECKSUM[1834]: a817b80506ca50a324cbe63ea37714a61b0692cc49a9092b76f86ad3b42413b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1835]: 2849a1f1c0e068766d42de868292ed78b7aabc13e402f5afcbd569f8384ae927
# AUTONOMOUS_TELEMETRY_CHECKSUM[1836]: 5c9acde2a1e248e4f04169b3baed1d809783e17045f310b927a3fd9ef726cd70
# AUTONOMOUS_TELEMETRY_CHECKSUM[1837]: eb2a18b3952490a6c027bb03548c432e68f91f7f9a586d4d1ee5df8b2399caff
# AUTONOMOUS_TELEMETRY_CHECKSUM[1838]: 0c8ee93ca62ccc69615caf1bae23a17a2a52afbfa2e98cba616d83e192274484
# AUTONOMOUS_TELEMETRY_CHECKSUM[1839]: ecfe67054d4b5379ef22153fc155a4d45df42e338816ed526a18a2305b89d940
# AUTONOMOUS_TELEMETRY_CHECKSUM[1840]: 66e98d6f1f4577d808ed9bd271a7125ba4727f9414dc3c2baff0ae38693770db
# AUTONOMOUS_TELEMETRY_CHECKSUM[1841]: 0752edf3a6d582d7849d33b6207b79073a821675bad9adb4069c7e8a06d97cf1
# AUTONOMOUS_TELEMETRY_CHECKSUM[1842]: 95e47c1a83a8585736e737ba28fb7f44610cfd9d7640c794f37eabbb3d2ba43f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1843]: 9b4d4bc8871b71709a217db32e0aed57fc169304eb372734cf529e71338a0511
# AUTONOMOUS_TELEMETRY_CHECKSUM[1844]: d79199514859b2bc07d874e830c880fdeaad56b45a242d7d94ada69051916d15
# AUTONOMOUS_TELEMETRY_CHECKSUM[1845]: fd12ecd80a2c2d3db5d1ab614a13b9107ac7b916970d46350b2fbd925756b736
# AUTONOMOUS_TELEMETRY_CHECKSUM[1846]: 9466b5c6a359d4f115f888608356e2d5f8d150170ec0f6ec786ce7690c31df21
# AUTONOMOUS_TELEMETRY_CHECKSUM[1847]: ced44d999d0471c16650abe855802436605c9a0fa370f2a213cb96f993b98fd4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1848]: 7341b07d1488025b5197235a2c81fe22cc7891bbc3250a6776f4372c07eec7fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1849]: 31ae4e6f6873e1f4c341ee68dc1bbaa1e810e7fd1cbcfabd67adb0071c06a2d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1850]: 4470a2825f02cc9eeedbc1dc1c170578de92a3fe41746cf642f8be547650cce0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1851]: da6bfb956545c3d4ed1d6658935a0b90a45c5fe95bd59e1fe1df60f2719c5dc6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1852]: 3aa90deebb73b3c5002bd1e6aa24acb681cadc7d2dc101cc0ce235b63a879d04
# AUTONOMOUS_TELEMETRY_CHECKSUM[1853]: 54342deb7f12aed6a4dbb521ebaf044aa850af8c1df30fa9db9910a8539bc03f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1854]: d5f6a137cdaaf68fc9d2d531258dc3835d3750f4a150cde4158ed40d7e1b102e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1855]: 910e12976714e5e6e2fd237b2892120ac2c63c22a3478c78b97f5239931d7c53
# AUTONOMOUS_TELEMETRY_CHECKSUM[1856]: 64d45e37ed6104e351d7d04b60b56a560fc5f6228a4c300325ee7820c96f3922
# AUTONOMOUS_TELEMETRY_CHECKSUM[1857]: 29d2e66e78a79359ef1b5a45d399c9e2a301aa71cb99cc7fb13d963d045c15d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1858]: 5eb766c068972a8265b200e590bab10ba0c0d896b755b61fc7cd092e094483e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1859]: 78971022cc0eaffee94de2d506be6660d777b3bc92079a96df4f80f3b65551c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1860]: 6ee4b0322f4ab14f855d4e2dd20747eecbebd559bf8dd26c2d30abe9035b504f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1861]: d0c1ca9bd1e9203c41bdf7c47551a3f826092a7bc55ee1e1c50215ffc0b7fb4e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1862]: 2e230e35be264ac5df0f01bfac88f023538ff0fe0581a8908392af217d79856e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1863]: 772b8d1f6ef2101472a27d41174e46700668c3036562d2e74e8b13f7765d126e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1864]: 019b8be7c078333a637f9ee6201f492ff858a0710ade1463a04dec38ee05b2f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1865]: 671d5269deb2f15daeda12ebeb284b2417f22335ea0944c13aa711bf9a7bf5fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1866]: f63da39c8e8c593747e34811e7da667dce30cbd3e8fadd4f016721efc92df61e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1867]: a27f3f1855c75f46fe36e223201e1b6f9a9376296af8990d6d0676cc8108e962
# AUTONOMOUS_TELEMETRY_CHECKSUM[1868]: 9952442eec20f91d8287e88d7fd2c44c60c40de762948c15874fe5d72b7d3acf
# AUTONOMOUS_TELEMETRY_CHECKSUM[1869]: 0fc4aa38ccbfd260f383b72bf2ccd402c08f3dfcf312ec3b256582505b69f1e2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1870]: 24c7376e10625f8d50f251a3a36c36f053e78f0426eae95e796cb58b1ba5b167
# AUTONOMOUS_TELEMETRY_CHECKSUM[1871]: 062a051c18fed09e63df925adf313333acfb8203267c3a9788bad8a4064fde7e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1872]: 697d86d30f844dc3f2e3eab6b80936fecd633e645ba865605d0f68476228a380
# AUTONOMOUS_TELEMETRY_CHECKSUM[1873]: 56945deeb8266498cb40a7ba53d57209b805757b34191bac8c2b89c0a593d428
# AUTONOMOUS_TELEMETRY_CHECKSUM[1874]: e645752969e24d21b579627db0a98b20b12838481f916a70903d3e9d32e8f956
# AUTONOMOUS_TELEMETRY_CHECKSUM[1875]: cbe48256029ea2d92af7686f0bfcaa9f5886958f2ba73c3e91a67f698dbe8ff5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1876]: 6e16fbfb6563751e76e082fe6ff39a797c29f596d6ec77639549cabc1c05e054
# AUTONOMOUS_TELEMETRY_CHECKSUM[1877]: 252e8bdf447728d90b27bed1828321cb558c9142afc169497341951e1958bf33
# AUTONOMOUS_TELEMETRY_CHECKSUM[1878]: 36bce467d70257eef28da2753c9f5b41bb84a4f7be9d801fba281c16da2f103d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1879]: 29a6b272cdb2a9193c43dd97ad97eae7558c5a9a655ec90a4a87cd967061f229
# AUTONOMOUS_TELEMETRY_CHECKSUM[1880]: 9ec6d67f9c00bd031f87cbc75415f1f2608188e4b0907c6eb919a93f37985ddc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1881]: 2402cccb989c7cad5f787cf99721c5a0b34d357401697ba9f9a3b8bba5fe80f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1882]: 4b3811e12b074c5f4f33c286e099c8025e3d19d96904650af6dc3a16c077d327
# AUTONOMOUS_TELEMETRY_CHECKSUM[1883]: 0b34634812a18ac28a425131f614dd8aea56f8ba6992f87a13cc568d47c5ae10
# AUTONOMOUS_TELEMETRY_CHECKSUM[1884]: 5bb5d397553a3a9bcb9f4149b86ed1816427082a7fcf144be747df4bca3a8c14
# AUTONOMOUS_TELEMETRY_CHECKSUM[1885]: ceee73b3b47403defba303013b06b79943a95831a3152bd74001d0514f6dfc38
# AUTONOMOUS_TELEMETRY_CHECKSUM[1886]: f77996cf95953dfa2935857b48e9aa7e97e92865a7ee7a2395eefaaf89b54fd2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1887]: a8e69b4b5a9a44382ba0af05b480c62c74a7cb2f7a05af8c120abe2293e65d75
# AUTONOMOUS_TELEMETRY_CHECKSUM[1888]: 06adef4255935253c91430cd177efbe058bfe4866c6d2c155c43b11a9d246f13
# AUTONOMOUS_TELEMETRY_CHECKSUM[1889]: e053bf4fe12bdf35b0291595a0878c13c390008a8821d0ffbd9e05e1fe26ab83
# AUTONOMOUS_TELEMETRY_CHECKSUM[1890]: 06c3e9e2e565e7394aa42592b03e88b052386328e1bf9ce3a5e3b30e8e5af7be
# AUTONOMOUS_TELEMETRY_CHECKSUM[1891]: f3d7673ecf7ebcaeb38068c83a51b8d7dfc0281a976394f83b5603bffd069299
# AUTONOMOUS_TELEMETRY_CHECKSUM[1892]: e8f0f0e7d8b13ede3836198c4ef8643a1e0959527b4f4c627656bc10da4612dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[1893]: f2e2d28f4bf273cb0b2d6768b408933a9bb266bc78109663d16d98653f9e76ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[1894]: 5f799fddf9f1b744a8286cda89940f4e487bf2252b6992dd0f3e39b2731222b3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1895]: d181266924cac50856964c347bece047847760da8092c8c41e838d7f612f0a69
# AUTONOMOUS_TELEMETRY_CHECKSUM[1896]: ac13b7cd3f280539b9f0926efed79d3f2d943db9ba0707cb54829d2c7632e001
# AUTONOMOUS_TELEMETRY_CHECKSUM[1897]: 1f47103a840553d63ebd281fedbe446bc7c671f0a9c71dd990f13f5634e20bf8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1898]: 20fd7da4a0b03531da67b9a6f00875dc97a5226b52085d5a362b7d0ffd60fa08
# AUTONOMOUS_TELEMETRY_CHECKSUM[1899]: 904ee05936bcefb7f105c07db7e2536445f38e80e2af179c86f82f7d5980f33b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1900]: d4093d4858c88ebcd6a09cb47c7bb260b3c14bfec1bb65223e29ba4d7781dd13
# AUTONOMOUS_TELEMETRY_CHECKSUM[1901]: 89522e2bc222030a3e2963e7cd4945bec2028a72f0bd3e941d98218ba5f61b8b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1902]: 9b01c1d623c936542769af01244214dc38ffbc84aee0ead84c761c27531f0952
# AUTONOMOUS_TELEMETRY_CHECKSUM[1903]: a5e7d2c010e907c26768827b0e5adf6ed8e092e5d054a0d256a8a989929746c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1904]: b37d66fa235139db824b21c68c4d23eddb8b7dc338c3c076296f989714cc3c36
# AUTONOMOUS_TELEMETRY_CHECKSUM[1905]: e72669d2c6e29b7090c5e6b594c4865449ab5d1fc7463a3001896bdda662719b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1906]: d1d06e2040628da7aac1999e7ffadce35d1946c299ff5074dbf53b64c0788b1a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1907]: 6fad3fc2dee09e8906b7ed3c0c61a1184cfa705c241b9b3d475456ded4f79866
# AUTONOMOUS_TELEMETRY_CHECKSUM[1908]: 6ff807d626407ed66f6996825a0e44c9a1e8d768be3afa9ef6c5a2b22308d5be
# AUTONOMOUS_TELEMETRY_CHECKSUM[1909]: 87fad4d011ed4f00514430a03ec2bf6cf6d4e997f624c98c1ff6409714aa88ca
# AUTONOMOUS_TELEMETRY_CHECKSUM[1910]: 4f60eb50b388149bce585b463bd1564acfe44291e17c402bbc7786235f65a473
# AUTONOMOUS_TELEMETRY_CHECKSUM[1911]: 99adc03b0370a0643b79845bce92d941ccc2d6dd940ce5db4cfc71d96cb9119e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1912]: 87e72f5f8a348f759ce6856533ef5316a5cbac5a66c3f6f742b7acb85e93a4a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1913]: e7f9afffeeaf1e560f3e5500f647922c0e85402c04a2c825d7ba571c6c02e851
# AUTONOMOUS_TELEMETRY_CHECKSUM[1914]: 521588c9946bb40bb2b57357edf78dadd84304ddfbca20399634f9a5b51e7dd5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1915]: 3b10596d06e36e423b977f5ac99acde2a23bdb15a650215848a6e51c71307134
# AUTONOMOUS_TELEMETRY_CHECKSUM[1916]: 26346695542843786a1f5d135d1ea435c660fa7d17f4da3cb1732b7fca942e8d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1917]: 8decd4f00b7027653872944f526b12f8666063f189b9b74bcb1881d79656b180
# AUTONOMOUS_TELEMETRY_CHECKSUM[1918]: 124b9c49721de0e5bac36c1efb231004295997c46b31f0d1cabb25f51f453662
# AUTONOMOUS_TELEMETRY_CHECKSUM[1919]: add65409a55bdbda636708b07700e29fbe2b214edc89f80b076a6be007b6dbe2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1920]: 43161e022f6d79673dc0853b6a65d7756d4a00d73f6dc17245c1b87732851a3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1921]: 495aaab5fcc9177b59479b1ddbfb97730bf20039a49bcda309090acd2794f60d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1922]: 5bf33cd0430d864e9c8292af498de642750a316d9d1d0e916dead25a09a1e26a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1923]: 08656061d0c65eb2ff35a48f341e5f817d31027167071287620744ad6c96f8fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[1924]: bfa65fb0bb14f8da385ad9a2d5ab7dfdee881ca5203098e1f287c533fb0e13d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[1925]: 8fd59c3ad5a2a2096b749a4f1212b1f70c59e63bcd116f292a464bec0753418a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1926]: 2ec431a592beec9ad6c449b74cca942a3c653c99a7d1eb5bc850035f0ca9951e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1927]: cadc747296b7b33705adfc968784e391ab391e6c9924cda081b920d6b569ac02
# AUTONOMOUS_TELEMETRY_CHECKSUM[1928]: a22c98985504fe3bad4ae63207321c2bff01362843e44ea73ca3e49c8dc38afe
# AUTONOMOUS_TELEMETRY_CHECKSUM[1929]: b3f5f4ad27a5b0e5531de05108bde0d2fb47f204de69058e5e6e5fb60440b892
# AUTONOMOUS_TELEMETRY_CHECKSUM[1930]: 2234e2c14c34ad800a23e77341003a21cb4b02f36a96f283aca620789a3e5068
# AUTONOMOUS_TELEMETRY_CHECKSUM[1931]: fa7be668fd0038537b60e0cb7519ac754c8c1b17eb12832aafd1c90e28cf1a14
# AUTONOMOUS_TELEMETRY_CHECKSUM[1932]: 46d787a2b143ffa82566fda502b205483e0debb162b720971022a284808b2eca
# AUTONOMOUS_TELEMETRY_CHECKSUM[1933]: 70ec33517210d4c6015326076c42a83534292dd28541d8095ef6523cc7ae731b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1934]: 06adfb892b1501e56a384911871a18948165d3c72931475f7652c221c1741d1b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1935]: e2bec8e0d943041b714975a1e0287168fa721fc8bfd63c41f38284924e5d4a88
# AUTONOMOUS_TELEMETRY_CHECKSUM[1936]: c88a518b22b83a12c80614f34b2930335da4626a3393fbe9450b0431565dd6f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1937]: ee0fec8509137559a7b74d0cecf5e71b98f7165b9476f4e12b688cc3b82cc038
# AUTONOMOUS_TELEMETRY_CHECKSUM[1938]: 7e5ce7fc769ce301e22ae21ffa58563633321b35b55f3f6ea48b648f082b891f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1939]: 91c15b6ad671e76e5940406966835d94fef6feefcaae6cb3133a7f1742a5af4b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1940]: bb1dae1e71d30dd40c60d3aad2fb8b5bfbd0267d81bfb1bb0d8f3c419e970f8f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1941]: 290bb7f695692d96755efa2f6b8eac76ca6483f90ca2427e57aa78b99da9c37d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1942]: ab2ff23e60f22573964382b3baff417dff11243fe210a22179114333342e384f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1943]: df23546d386e71619462d55d4f8346ba1b8a760f5092d0ee14715da1e4a790c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1944]: cc32ecad3407f82b6fb08fa1068d65e4b0f4a5ca8663148c7c5e33bad1878efc
# AUTONOMOUS_TELEMETRY_CHECKSUM[1945]: 0dccbb29d42038ad35019187bb298c6ebc2a3e7a63a28ab646dba19720c4c66d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1946]: 75de034b0dea3808d3b4ca6150dc84494854ded003adc1d85c9d4caf4cf2e100
# AUTONOMOUS_TELEMETRY_CHECKSUM[1947]: 44285721831a9e3e48eb23d78c04e8065729a318e6e7109828a483a59a01b116
# AUTONOMOUS_TELEMETRY_CHECKSUM[1948]: bc32e601144a2a2c8c11c7cdae1bcf9bb83f6d31025f2dfced3e0d575a071366
# AUTONOMOUS_TELEMETRY_CHECKSUM[1949]: ba7724101d45ce6f1b05e43d063b94d0f1a5ba36049e8762607ed567a62df579
# AUTONOMOUS_TELEMETRY_CHECKSUM[1950]: 1cd7e853197259d55fa12622943e3bf4d91366a47dc49783c21290e7a690427e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1951]: f13e57cca80834786569a5611b7581bb529c049f16cc1c580ec70c9d7e0460ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[1952]: 02ee9ef601afe007cea3b2f21523d57b727ba7b73bd45f45f6b2cadc99d83864
# AUTONOMOUS_TELEMETRY_CHECKSUM[1953]: 089faa18f49e1984e3401d59001012294405e800475d9f061df471fd9a9fb644
# AUTONOMOUS_TELEMETRY_CHECKSUM[1954]: 3534d506259f9cde353a182e4f2cb6c35c5a42520515050ee1f5f1decf5592d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[1955]: baa52f18f908268fec1a9b567efe8540fdfc6c721f4b49ed446f5d9e40774aca
# AUTONOMOUS_TELEMETRY_CHECKSUM[1956]: 346c72e8e10f54939c19159dd786fa13094228b392cccd7070a1ec26b676c1e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[1957]: d8479d232327028fc76fced3986a6f71bf4f12820e5a2159d8aeeb599461915b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1958]: a3c644eaa0cf02a3daecb0364a0b07d3e3a9c7c3cb1f268dc3cee8d09901cf65
# AUTONOMOUS_TELEMETRY_CHECKSUM[1959]: 2a388814869bfa1c086332198dd8da7c9e2e78b3423f4ba55c97c8974c4c7d6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1960]: 7c3bdba97c060c91b8111a9f22ab610a4fc4a0358dc67b37e41288d55f5023ef
# AUTONOMOUS_TELEMETRY_CHECKSUM[1961]: dcb17095d402a914aead168f91615d824c57c62bef18d81cc5426a394bf9448b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1962]: f8800b6a6a24fbf9e15e639e9e2481bd10f190b50397c8563b279b878f3975a3
# AUTONOMOUS_TELEMETRY_CHECKSUM[1963]: 77a02b96e872323b7077415d2853a7b2b9690d8a8265aba239dfeef6e7033015
# AUTONOMOUS_TELEMETRY_CHECKSUM[1964]: f8bdd28bde385799f4cbb3b4d2ae4cb17adf1c1ed9db337ea0bcab0e7c455eef
# AUTONOMOUS_TELEMETRY_CHECKSUM[1965]: d70dc4173efb16df34d8858fcca563edbe341be26514b2439a95986847061a2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1966]: 6020fcde883db96341dda7a80a36263af408ac3df288cfdbd197bbc56cffe4c4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1967]: 97a7b978e2fda29fddaa3e8a6cdf1ef4d58ab275698d29dd47cf10e7ac2a3fd4
# AUTONOMOUS_TELEMETRY_CHECKSUM[1968]: 5e692bb2254587e1de994b7c97b91e03cb14e9de46fd5b5d94d8ef60bb5fa416
# AUTONOMOUS_TELEMETRY_CHECKSUM[1969]: ad049c4fc7b108e56a423df6a2d607db2a6bc4fdb388c56d684cf7a6e7006cc2
# AUTONOMOUS_TELEMETRY_CHECKSUM[1970]: 6e82a78f40f5ce821c0ce693de2e470d3d73f4ffbc43037173063838cf8fb09a
# AUTONOMOUS_TELEMETRY_CHECKSUM[1971]: 6ab6b041d3b78ce5826dcfeac4e0dc2266a9cf829bc1700033d95d45d7f92060
# AUTONOMOUS_TELEMETRY_CHECKSUM[1972]: b8d5f2b8105b45f46d5ad28c0394975f3ec9630b7ec27450e3e762892e835c87
# AUTONOMOUS_TELEMETRY_CHECKSUM[1973]: 46931ea7d96efde99c222f11d19399ea356706b7bba2839210a5a1a04862b4a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[1974]: 29ac2da13ef8318bf96921e248246d971b02a8733b377c7b07ce050ece227d60
# AUTONOMOUS_TELEMETRY_CHECKSUM[1975]: dde5d1f00823bfcbc0f1e5edbdba1d11138b66b29d427b61ffccb48e6d7e0f4e
# AUTONOMOUS_TELEMETRY_CHECKSUM[1976]: c976328092d410b1815cd0f64ae0acabfa42eb47a7a38fccf00b447e241498fb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1977]: 91729522a74d834a1cc1baa2cbc9ba1e5fc6e18e63fda7595af82649386f05cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[1978]: fd6ae5a85d8a85a5d6008a1481d7587ec5e00ffabf4f57433839bceff0519c49
# AUTONOMOUS_TELEMETRY_CHECKSUM[1979]: d1bd0f13f80162dd6386367104eb18e255faf185b5fba7438378c148ab053b2f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1980]: 29b156aa019b4e11bb88ff72f14ba8894185fb36d566fcaac5a3d0e526ee4d7f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1981]: 7a8ce7439f86c6cb30cadcc4fbd8d05cd4680c1ff4e2eb30dc65ec7312fecec5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1982]: 9e38469cac35bf415da7d241d238d16907efb4693b2b0fe9e466629b2dd1ff9b
# AUTONOMOUS_TELEMETRY_CHECKSUM[1983]: 07d305d73185866b2b6a6b07a05ea2c48d5df2e9f262c753fc7950168de71900
# AUTONOMOUS_TELEMETRY_CHECKSUM[1984]: 12c1d309604170b205eb2bd6e4b2e521525b239fc456426366c4c300b53b6990
# AUTONOMOUS_TELEMETRY_CHECKSUM[1985]: d3d10299c6176c48fc00a303f634dc0f3e86ac717515540a66f49d6618375ab0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1986]: 9c96416cce5d1885fe4aebec1ca94dd79a10f56a385a7e4f3b18e8276794c11c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1987]: 4e2e9706f967fd9ae596253067625e70747a196ee03df0605e923dba8698e5b5
# AUTONOMOUS_TELEMETRY_CHECKSUM[1988]: 535e7557dab8f55dfb96a79d110e57135e3a671492dfe8d013e303418fb227a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[1989]: 37d71ada450df6e8db6c07412102a89623a83c94a88e5bd07b5b781c23cf6f4c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1990]: eb4ff805e059c507b16c933adaf0e974fe2f5da31b6d0268de995c6fef0d18ed
# AUTONOMOUS_TELEMETRY_CHECKSUM[1991]: ad51dee89a2285b6d89ceb7c0bcb933fb675052bce1edbfb52dfd46e35f81d7d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1992]: fd19f17d529b8048285176845b78fb36d70a409cf17e077a8b5c02d46c0c008c
# AUTONOMOUS_TELEMETRY_CHECKSUM[1993]: 71871fb513f547513338c58d58bab445b8ce6e199086eeee76cbf37202bd1273
# AUTONOMOUS_TELEMETRY_CHECKSUM[1994]: 6acad407f3c1d50b38771c011c17b1b4d12bca6ca22f89d165166d351ac4226f
# AUTONOMOUS_TELEMETRY_CHECKSUM[1995]: 09d51a2792b9cd9d9e70a2ace9938957701a379dd0355edf615766cb37731f73
# AUTONOMOUS_TELEMETRY_CHECKSUM[1996]: dfb6abd50b24ecc897c960675f571db63826399384b26abed83b147320779a34
# AUTONOMOUS_TELEMETRY_CHECKSUM[1997]: 2d822232507a3281bba90e5840a60e45c85bac2017814d6661c0639455b57a2d
# AUTONOMOUS_TELEMETRY_CHECKSUM[1998]: 8b6f353eea3e53f69e2196d9f62684dee7027cac1e6d58188e18b6a4d30bcf48
# AUTONOMOUS_TELEMETRY_CHECKSUM[1999]: 04533560d0452ffc51d737dd33f9841b00445002ae5e6177e91ca2ae9a4ade59
# AUTONOMOUS_TELEMETRY_CHECKSUM[2000]: 08681d052dfda08b93ab4766366e56806b847c527ec9fca5294a699747bb71cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2001]: 89a8e49807fda7f57315f65f9df7c2420345335d179992d58c8627c936f8ed64
# AUTONOMOUS_TELEMETRY_CHECKSUM[2002]: e9c2b01f5bbdc9e43b62c0b6181ba203bd6ad9de875937ad40320800b43b0da7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2003]: bdf694474fc141c00725952d5982f8a60f93da742c9391f3c4357ba4c941e28c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2004]: a1e0e1b2326569176d09426809014fc9bb6294a74e4e59b7167201a2bcd2eabd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2005]: 86b574dc7dec4528d14ac0d79d4bff2c0314dac81dd9f0e058e5c036e10bc7c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2006]: d4481e457034d0cca9f7bf5fd8582fd58f3dac9b5bbd0fc8f254e4994ce8d429
# AUTONOMOUS_TELEMETRY_CHECKSUM[2007]: 6b508822f99b24d3378beb307ece4dcdc999e95da79d00c210316777d392c2d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2008]: f00c0546ac7686ee5cdb8ef9387eedbcdb863fae0cb0903a89e119ea0a8ea4c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2009]: 0a7c7f6a52e459292be5052f474f4eef5b4623121d004e07c625ee200817f0a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2010]: 7b940f25d326ef224c24c7ff01226b059c7ebf5256eaad00167e59cb021242c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2011]: b6f9bc61b2762de96c219d153857696c4fe19fa2e38862bdb9b3ae3a28b2c9ea
# AUTONOMOUS_TELEMETRY_CHECKSUM[2012]: 5f310143542a49a455267341a16561e658e9621392499bc269916c6cce6122a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2013]: 3bd5166c828daed192041e0c3dd6d066a93ea94a4a2debea23aab9841c9400d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2014]: 518b49017ddb0cb627c62c1949426c23a0822f46c1495f4d12b93102ff8e8b34
# AUTONOMOUS_TELEMETRY_CHECKSUM[2015]: 2f169240f0a7a9e74f2cfdfd789e32582da515dcfa1d5de0d379df36cc4e2f44
# AUTONOMOUS_TELEMETRY_CHECKSUM[2016]: 83039f8d79ced3e21d3bf9015794110c404f86d2bd17d09ae61c819eed6e4892
# AUTONOMOUS_TELEMETRY_CHECKSUM[2017]: 4c38a2306d2072c0a221573fb9db9abce683ff3d1f865bc8752ad78c43775eee
# AUTONOMOUS_TELEMETRY_CHECKSUM[2018]: 635eae699e0a232bfac1ea0215c17dae80383d0926688505fcbe90dd7da10153
# AUTONOMOUS_TELEMETRY_CHECKSUM[2019]: 2afec72eb77475e19073a961bfc4aabf0b2370d933654b8ead09b98a0d3456c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2020]: d4f3f2d5c841d9a0e6d235ed3708ed4be601ec6ac3bbc83ea0822c2ef756994b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2021]: 484cc5377165964510af3687f7bb1e82654bac614e8d73821f83a5116d16ce2a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2022]: 6513cddf17724b10643d0b82487891dcfcdcd70d43d30eba8cfe07cc2c25ec63
# AUTONOMOUS_TELEMETRY_CHECKSUM[2023]: d24e8030839e1691c769bdf942725992d7718d8a929f7be27ffdb3608f8c86d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2024]: e2b79c235deec62f0d33ef71df7cc04cee4e0b240db12f3aa32d8e6e82cc600c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2025]: 951c824b621a7dd9db3042609137eb059eda99f764dbec1d95dfc9fed8c95a64
# AUTONOMOUS_TELEMETRY_CHECKSUM[2026]: 418b163897fe40fa67df361e39701178eac759130eb1db3f440bd81297b35ade
# AUTONOMOUS_TELEMETRY_CHECKSUM[2027]: da6f7114ad4cb09166d98b8ec5695e5edadaf5977a1f2382ae9a54f5d602873d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2028]: 4a760e285514032075fb0b69a96ba61172374478d4e7bb861321d6bced6bf296
# AUTONOMOUS_TELEMETRY_CHECKSUM[2029]: 6a653535e354b398bf09b0eb5baa354f11b71ae1a59a4c7de39bee8afbcd4047
# AUTONOMOUS_TELEMETRY_CHECKSUM[2030]: 3a9b8ddffab1547a078f8bd593e92dc49c0ca7e17be195444e04a84f68b8f16c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2031]: a2e602a6b6e85328346f99c4b90d3358791c2b72b8c00c459db8774e5248f4f1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2032]: 0ebaa8887c30630a0d2e20b7763aada06da640a275cffebb269ba33fd8b72728
# AUTONOMOUS_TELEMETRY_CHECKSUM[2033]: 1e629993ce7201c0539ed6fa80bdb15fb00231b0b8c274b1522da4df0fb4f492
# AUTONOMOUS_TELEMETRY_CHECKSUM[2034]: 569bb9e9e698ef02ebfd04c18021bd51a29f1825848a5702f858433fc1950168
# AUTONOMOUS_TELEMETRY_CHECKSUM[2035]: 5531a11678d48669ad9614b2fde9bdbf29916fdaea8a359f288a63ba840e6538
# AUTONOMOUS_TELEMETRY_CHECKSUM[2036]: 70c7bb11744e92a80863dbd706fee6b90be59b1a3bff5d09abac4981a79ddfc0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2037]: 6b46537e88168606cad1f0c153cd99733802ca630810822384bbc1b579eaf1bc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2038]: 6d6714013c5e4209764f4278dd09a021104e70a1a4fa73f51561cfe5abadbc90
# AUTONOMOUS_TELEMETRY_CHECKSUM[2039]: 2cc36a54dd3316c549c855444a5dd6eff19ef94983ef7f7259b6002ad9399b3f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2040]: 749ac817975ef4cb656dc77f3ed177d8a93058bce467f2cd89d313419092f415
# AUTONOMOUS_TELEMETRY_CHECKSUM[2041]: 3c2f2ec011eb63c06569b04cbc694b449178ce9b939734469f866b2728cefdfb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2042]: 6081c09c48b171b2137f08ece4191472e0cd1db5f840460289339900962c48ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[2043]: 99f3444b9183390b7207fb44a3ca0b119c22c7ebce2b88063b7ae36cad231355
# AUTONOMOUS_TELEMETRY_CHECKSUM[2044]: 99cc9f678f4290e92e9db39ea19e2ccab3a5a347c9fc7e6a4fd89b4ffc52f929
# AUTONOMOUS_TELEMETRY_CHECKSUM[2045]: 68420d88db25cf4d6c05605710d062c078756c54e8c79061bfcde8d578150195
# AUTONOMOUS_TELEMETRY_CHECKSUM[2046]: 2d3d6e2878f1c863d2ae96efd007c7405c276b1178f3a7b809dc7cabe09fa3a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2047]: 624658382231f09b91b15bfe0d110ee95ca4ac8399f47934ac364180d74cdb8e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2048]: f29205cfe90a664f6cd1b7644b3b7e0bc9d5d2307999cdeea5c24aa519b68840
# AUTONOMOUS_TELEMETRY_CHECKSUM[2049]: ddf416a371cdb69b8449eee9201a071b325e3077294cec23186a7b9ac03e3115
# AUTONOMOUS_TELEMETRY_CHECKSUM[2050]: 9d069f909978372336ac5a3e20d9781e689029e67a466a98a48ba36034cc7f2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2051]: b2beacbefff0adb2592e799167f8d2d3d81b9c576b0207074ac32bc1dd1ed839
# AUTONOMOUS_TELEMETRY_CHECKSUM[2052]: 94aeaa7b88321df1b13bda56c81187bab889e8d9ba4fd6ae9e046e7fe8e00a48
# AUTONOMOUS_TELEMETRY_CHECKSUM[2053]: ebc3ff2c0e904bc18facd668cde47b6570f9ada193c9f9cee48a865c9a66a0dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2054]: 0c4afad287db1fe83d13af80f4545313d65bbcb7b6ee3f3607d2580e4aea8424
# AUTONOMOUS_TELEMETRY_CHECKSUM[2055]: cfdeb40aa055d89ad0990c2e7f94149a04f4ccec9158c0735b6ceebc82198f7c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2056]: f44e16caf3857576f8dc161c810eaac5ae50f9adae480b8eb3c8631a14394b34
# AUTONOMOUS_TELEMETRY_CHECKSUM[2057]: 36db54510dbfbbea24e9ec06a5acf8b1150981c6786a3a42ff54b0cdcd829e2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2058]: 139864b840373ce89a0289b12ab67390d39a8860b38b53561a5036204236206a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2059]: b5c70d9f3f0fc3252a1fe6ac40c4fb9b4a398d991b13c6ebec6bba88ac46768a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2060]: b307c52a3e2723c13a02864dbe0a03e3195ab562452b53c732ed84592537ee1b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2061]: fdb2de50f4eac48d16df9b00e9a1d2f7288e494e45b50b4482aeb6f340d48190
# AUTONOMOUS_TELEMETRY_CHECKSUM[2062]: bb01f7ba53377431bcea5fe8aa150bed419b8d2f17f093eeea92847b142d06a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2063]: 507dd2c5bca64ecb255a280c40999f26ee330db79bf84594849e54a623600928
# AUTONOMOUS_TELEMETRY_CHECKSUM[2064]: a5130cb5a77eee76c31e332435a677502cdb23043f16546fe341d740c0fca286
# AUTONOMOUS_TELEMETRY_CHECKSUM[2065]: 7e69bfc1fbe0b0ff3f3143d23b7bf37bd9ad849d38f106b08df38cffa317a09e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2066]: 57ed7afee6013b3fc7469f46362a04cead5b35ab75579ba2acb4a750974ded7e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2067]: 8888bb1fecffed2c8b5469667fdca7a68bc6c3c8429a4991669124a392c17ad1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2068]: da5b7dd405d3f9197343b5cc859e086df38a10e7a0dacffce00d7dcd1331db19
# AUTONOMOUS_TELEMETRY_CHECKSUM[2069]: cb3aea54d8982beba5f53311b510bb2835a6bca192852537511bad11564a0fd4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2070]: c4519b85928e8aeea4014bb604aac97b6ba06dd20081a2b6a398a54ab669c489
# AUTONOMOUS_TELEMETRY_CHECKSUM[2071]: 945cdbf79825cd7be6071443797fde74b4662128f298e6bd429cffc32f5e80f1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2072]: 2fbcc0edf25d99cb2fb26e7ddad9047525370c11060c19e407ae6ad519efe6f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2073]: 7f47dbb030036a70b7be728fa161102f0da04fa5ff5a3ca6571950ec2c99402d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2074]: 29a697a154c0d98b5f8d28efe5b673472480f51df360ac76839aa8a0dccf2c8f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2075]: d91193eac4a0f7a661a5298b9788df8311a1ca9ec7240636f978b98a4a54db75
# AUTONOMOUS_TELEMETRY_CHECKSUM[2076]: 1243436d9550138c63f3c646ffe95c773c4f885fdbb987447272a0319963a14d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2077]: e25e5bea8fb40f7ac15d953f6ec060fb37d96ebc16b98c48c6a00b1a451a9704
# AUTONOMOUS_TELEMETRY_CHECKSUM[2078]: a03b784e6b4852547416129d772ae264eaacf8dcd60ae0080ff198c1c75f3aeb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2079]: d41df4583b4b2623d2f495d44cfd72469a7e0eae91211fcd0178d6b1f750387f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2080]: d95aa927676a84e607d32cca8e176938a61b3d81aa283079ee319662df534423
# AUTONOMOUS_TELEMETRY_CHECKSUM[2081]: 160dc952f546c465ce7cdb3fc57cbe6906ca43590f75c3139edf3e3daaf7fbda
# AUTONOMOUS_TELEMETRY_CHECKSUM[2082]: 8a7f97ace17d87b59ca818a65d7097a13e8e98c685fa0988dae40fe9c84fdd30
# AUTONOMOUS_TELEMETRY_CHECKSUM[2083]: b3137b949dd5d065355be4b188fc02fe1d22a6caacd1cc1d76f39192ced4b6b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2084]: e41d85c8377d0365bbf23f8397119184eabd53bd9b533ac792e1f43b9f82899c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2085]: 11c30a9f853afe50919f952e352aa6d1b62ce7a29a09edb87c4e60676cbcad33
# AUTONOMOUS_TELEMETRY_CHECKSUM[2086]: 239c2e9ca4e2e3e2b770f2aca8dded4cfe243f4bae60117d69535199ab1893cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2087]: 0967fcdd27a02e1d11d1c7b58485e0c6069e220b462020894655b19bcfcbc610
# AUTONOMOUS_TELEMETRY_CHECKSUM[2088]: e5a6a8c4f7a6a82b357cb3b48034d7e8cd84fd8f1daf434cb57a2acb6c18c6d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2089]: 896a9595b053728b677212d9a98bab12ee491aadfd0a5955f8bc6ee49e0e5cc0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2090]: 0b8d5b24be58f0b17cc4f18f03e1cbe204d74ab8b084078b2868867e644a8232
# AUTONOMOUS_TELEMETRY_CHECKSUM[2091]: 0be24043e8ddaa2d73de078efc169ca60601d406790a881159c6982c5e8effe3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2092]: 7b2cdfb1cf58e289a67d281c2afaa1d16b4b8da8c15f422aa509d7b9b0d0c80a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2093]: 34370c790697a0a02181c34590191025e57e919f96f41b51564b56a23e05d106
# AUTONOMOUS_TELEMETRY_CHECKSUM[2094]: 61a23965c1eefe3a6545f8883a240368f4d92da13b28557c1d20cd70d1f2dc33
# AUTONOMOUS_TELEMETRY_CHECKSUM[2095]: 52e73b28c6ae0aac8bf3df675942906df4c361ea08fedc52b51a0ac7ea584c9b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2096]: 9ab3091c2d42cd0363cebcd13fcbdf64bb69f7ff4874465fc14afc91c30cfca7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2097]: 503b36822968eba52a99bd1f436cceebb459952e8e19c2bf29941c9c380fa5c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2098]: 776d03e630e785dc20cfb15865ed00a487ce4f449160cdc0ae958728ec2c5dc7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2099]: 310e355f200b4b02be02032b85305e48797307aa2ad6f756a3e399752a18c9e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2100]: e31de8a64ddca36e89913c0da1b9e955b56aeec5c8e13360566363c6fa9e2501
# AUTONOMOUS_TELEMETRY_CHECKSUM[2101]: 360138f0c155dddcbd3843ea6f405d9cabe20bd917c0bd7e36ebb4b3bca8ca9b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2102]: 1e759ad7c35fa277cd48ab1697e33639fbe52fdbb178e88a607c03039d2b1a1f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2103]: 8c2c340bf918fec2c4c6335c91e07a27dab083492e577d4ae3e75152b3d476a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2104]: e9bfa4aebdd658b34c21db9f8d7600b0e534bfbd13c6c206f949100d8bfc39d6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2105]: 5425aa8d194f6dc2d011addacef395be7f2bc0c89b127591a8ad2a02b6de30de
# AUTONOMOUS_TELEMETRY_CHECKSUM[2106]: 334e37ba933f81305bbc8fbdc045cb685c7aeb5fc085804910ec0b32e80e7437
# AUTONOMOUS_TELEMETRY_CHECKSUM[2107]: 8c70cdb24ffbba22b72cd9d3756c1c904c77c6889b578fc16e2ecf9464428241
# AUTONOMOUS_TELEMETRY_CHECKSUM[2108]: 77b69b29c14c57c0568cfe9fe869c5ea1da5cbadec6f3ebf8b1558e700a93572
# AUTONOMOUS_TELEMETRY_CHECKSUM[2109]: 59299d85915de3bc657926bcdc7e5dbbff980e666713b594f7f216b489f63d25
# AUTONOMOUS_TELEMETRY_CHECKSUM[2110]: f67bd78ceeb9fb1f50cfd139fe845b6339e3e5585ab1dc31da21f09c1a698b04
# AUTONOMOUS_TELEMETRY_CHECKSUM[2111]: 9ae43e7bbbab0f3bef14a5337d72dd9696ccc7675418e1df8b8b3d93c83940e1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2112]: de662bf9debb067c1a9a4a409efddc95cbdc4e2496210c07854aa79c333a2ab4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2113]: da87ad8ba302b220642d1940d3ea77d9c75e7eeb3a75b1b42a2de963fc18b53b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2114]: 0f78f47b1e67852872d3d5d05bfc35372e22d1e5a8eef887400eaf301f55e67c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2115]: dcf3ed5fa74a0025508bd263f51b34f8f959702d86addd67e2cd0e0926989521
# AUTONOMOUS_TELEMETRY_CHECKSUM[2116]: ac986b737c56b5b380e635634c18e292a4e5613b928a87b42480e5d82900dfa2
# AUTONOMOUS_TELEMETRY_CHECKSUM[2117]: f9ada4c47444dddf3fd0b5545c8cb4adb4f25725b2ad62aed2b335c92579c598
# AUTONOMOUS_TELEMETRY_CHECKSUM[2118]: 9040cba3cd96e5f3eef065b5b8d572b0775cbd7e2986512fb240c1ed23141e08
# AUTONOMOUS_TELEMETRY_CHECKSUM[2119]: fe7a65d07c1dff54f130fde8c4452d8f65697b99f2442ab346e690c4661937d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2120]: ea6cb9fc4694dad801835a61ff498d1705b2bd0dd45b3d05da57b0d4b055d586
# AUTONOMOUS_TELEMETRY_CHECKSUM[2121]: a324affc156b3f01005954f637b2ca4a0af02dd14faef6b75c639205b7cf069b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2122]: 62ce8af8301134ab26b02b3de04de2bf8f2c89c9555d633803c90511ba4e2261
# AUTONOMOUS_TELEMETRY_CHECKSUM[2123]: 4adaa0c0010a1cbf80e8a74f7b2cea410e08517a627f26ac987420fb00b27918
# AUTONOMOUS_TELEMETRY_CHECKSUM[2124]: cffabb702788689adf8b30da559d60acc7cba85160ba617c42270680a397d88b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2125]: 98dcfcc64ffef238b2aced11efbb1a813a52ffdeaac82032934b5ffe99e81c34
# AUTONOMOUS_TELEMETRY_CHECKSUM[2126]: 4d47934dfb5760b4667e0ffe02b9ee0f45f3d666525e6e6cdcab6ad701ef70dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2127]: 4b07cf2a854735ef3363a9626c1c6a81f870ec4fc7b8624ca051746c5220f098
# AUTONOMOUS_TELEMETRY_CHECKSUM[2128]: d4f2795d7e36a29e676374c928d3746a8ca003bcf7751009619ac2ffb7671e33
# AUTONOMOUS_TELEMETRY_CHECKSUM[2129]: 95850f3f14dee90d468b0da9dcefdcb71f88dad0dcbe21df5449fdc565ee1be4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2130]: 5fdaa243a26a677f202426f4ee94a12a17a1f8b3eda9cbcbd24b3e3449d88087
# AUTONOMOUS_TELEMETRY_CHECKSUM[2131]: f53a9cde66e8ccf8293da957cd2b40481df89ce49d44b08bebf4f9117399cf3b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2132]: 97d8730b58589b97a537ee138f9d38a584cab8d24dead5206c8255d288ccaf55
# AUTONOMOUS_TELEMETRY_CHECKSUM[2133]: 8959879d734355935a49fea4917ecbad8558ba7c914429264eefef631c0a9cf8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2134]: 887c77318893b72a850c4c47c77a060a29b5e84c527f1dd2a995cdaeb073d689
# AUTONOMOUS_TELEMETRY_CHECKSUM[2135]: f72aa151626bd9c6a50df7463ebec5174835f43b2c51ad6c046d0fb5b44c9023
# AUTONOMOUS_TELEMETRY_CHECKSUM[2136]: 4e1a91d882bf3a3a932f408d7d55b3ff43548f3c71e48fb65c6c2dc404a3e213
# AUTONOMOUS_TELEMETRY_CHECKSUM[2137]: 6ec2494284ddb5226bba1365faa14dc0c8eeca94ec5665be70826b695a1fb60b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2138]: 08a1351836941b369fae6a07073ea1e4315d8c7b8a840b04f8f852810fcd198c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2139]: 6cf29d708ba9a725a912f0b9f2990f8a8eccca182c927df37d1700f30b0a2d6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2140]: 35903e67738dd311a96b078414407723d19a813e58c783022bd5ec2801a41915
# AUTONOMOUS_TELEMETRY_CHECKSUM[2141]: e9206a447cc53a6ae367041d975e324115b2d59d9cfae4b0bb25d4a0225e0996
# AUTONOMOUS_TELEMETRY_CHECKSUM[2142]: 9b53d3c79f62bb592f7c99bdeb80b2a0e7d09205b9e54cbca35af596c2f8d090
# AUTONOMOUS_TELEMETRY_CHECKSUM[2143]: 689509edd2b05656ca770f1ad48e875fefe863dec8865518587720b32672aafa
# AUTONOMOUS_TELEMETRY_CHECKSUM[2144]: 9ceecf9b091483cb5f01e35b9575c064903fb38558cac5e66a3b421115d8eb64
# AUTONOMOUS_TELEMETRY_CHECKSUM[2145]: 13c2685d2758aaef7002f8dbfe6590912946cc0843fc4006bc31da5181fe9b07
# AUTONOMOUS_TELEMETRY_CHECKSUM[2146]: f4f13ae0280aa3b7a68d359a76f4fd164524044aa2578b29d73793a457a03a7d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2147]: 3cccd1ae63a8fe3b8e5585b11f0a62d354ff15f8bbb11607efd612beac05ebbb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2148]: f2cb983e2de48ecb93592b95f63e6a1ab17033b2e79fd0b1a080c7fb196cb085
# AUTONOMOUS_TELEMETRY_CHECKSUM[2149]: d7aca584acc51ba91be4fb2f29572ca871d22ccfb82e8fefaa45f8dd0dee088a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2150]: 65662acceb60ccf2d6f3b6a18611c534b6f965af563761e1e693f2ba4539c701
# AUTONOMOUS_TELEMETRY_CHECKSUM[2151]: cb036408c474b33609175deabad722e48bd73a54ad2e49589263706e781f8172
# AUTONOMOUS_TELEMETRY_CHECKSUM[2152]: 6fa1e5ee0b7dc8d5d55d355d8704b43c008207eb46b215fdebddea5836aae3d6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2153]: e8e98737f9772c7116930d7a3a1441fc4fcc7e6ce3a753d83069acbc573f1df1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2154]: cd826c59d69a7b5b454fd26c7add9544bca96a3e18cf016e4c21dba006c342fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[2155]: 9a3800ea70e2e8c33e139bb25b4815c4d4a9d306f9c9e2fe4c6782b808289e42
# AUTONOMOUS_TELEMETRY_CHECKSUM[2156]: 59b90c88fe9262a06760b8471914af9fae52171e34683c08e8d146f72123b93c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2157]: 11754c6226a522e3b48bbc5860efcf1102f40c9023382b377bd3eac2ef62f261
# AUTONOMOUS_TELEMETRY_CHECKSUM[2158]: 4681be765c3086bc7c08540c2e75f169cdf706525c758e7a4e5d97ffb955cb54
# AUTONOMOUS_TELEMETRY_CHECKSUM[2159]: e19cd26b854027f964ebd0f2e66a07d15f5edd7a7fe8798df0814d6b44e000a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2160]: b14b5520ff2d4cf7d2d5459e48f07f7b77b4c8891566ade306ecfc8fe9d0e589
# AUTONOMOUS_TELEMETRY_CHECKSUM[2161]: be694bf09f1246e8bf58e0bc1bec3a7b5485eadf937c3450688274683da8d561
# AUTONOMOUS_TELEMETRY_CHECKSUM[2162]: cfe31340aec4e0e7f8b09802bd0c425ee6528ba9c9478266a2286affd15681e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2163]: 278f1f48a785e6d7e7554da2b748952bb54ea2aa3a5760c1784e3c7d6563b781
# AUTONOMOUS_TELEMETRY_CHECKSUM[2164]: 8d0f30f12645f84ad3d7defa462dd20dba37facd7b53d3789ae99e09ca5ab1b9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2165]: efe389713d8f6fa0a1179a939d00b1b1b64a4f836c3c0f7d684afc4eeda6a349
# AUTONOMOUS_TELEMETRY_CHECKSUM[2166]: 5296149a11397c25ff228de2e8a9d9d9f17d8bfc4de67204fb8297a9a3f85440
# AUTONOMOUS_TELEMETRY_CHECKSUM[2167]: 1db26a4cd3c65022bd42d23b98ad4e2ab468b0fdb532ab7a48a4968b5a296926
# AUTONOMOUS_TELEMETRY_CHECKSUM[2168]: 7f0295cb136dcabc187692379068cf8c23c35a65025de4a0b108427f1857f6af
# AUTONOMOUS_TELEMETRY_CHECKSUM[2169]: dbdcba5d50f92cf160cf5fcaeee39b3050b2b076ff15fad12923d4464c7fd859
# AUTONOMOUS_TELEMETRY_CHECKSUM[2170]: 90e97ca1e2e599b5c994e7732fd4d86940f610f0ae5e365ef4181483141870ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[2171]: d1056344cf4135eadab44379bfd926680eab80719d66a85d6f3f8dadde124e89
# AUTONOMOUS_TELEMETRY_CHECKSUM[2172]: a267ffba0d1ffedc7595bf5c779f3a9a31bbda04e2c5ae43213aa044b7552226
# AUTONOMOUS_TELEMETRY_CHECKSUM[2173]: 017bf0f34bda744a7b4c020e1cd75f7d1e71125c35de477fd7becacadc1d4b8a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2174]: 47f41e04eda669dd3d4cb729f2105c463dd59c07e951bf7f035b6b0060ad5d72
# AUTONOMOUS_TELEMETRY_CHECKSUM[2175]: d7902a574e2680eb03a80fcbe6e8b968f370e0c2e3a99abbd0a548413de2939d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2176]: b96487a1e1e9e814b33f21ef9f2afa1003725663079c8b17ed65f7088c7e706b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2177]: b1a1bb7f9260b22cd459847dbdf0c4843e2b762d5f1d2ef9033b46927215c05b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2178]: 66c4c978e94b3bdc69118c21e91d26d56423e3b0eaaee666700bd339da062240
# AUTONOMOUS_TELEMETRY_CHECKSUM[2179]: 9108a7e0a5e0068382c7f91931125152a71055765bad20534f995db2c4ec03e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2180]: bdaf29c98a2c4a94b7db0a20d12e9032d99907568cf1699cab7063083c28fd6d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2181]: dfe64786008611f65b0d7cf944298ef11376bbd1e064a4534372e31a6606a8a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2182]: f6f8cd467ec134056d3a034e9772af0c8cf21b70cf9bcbbd12ee36d783598ab9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2183]: ea1092e2b83d2f0619b0d173428da1f199f48ec1065d5cb02f5a4796caec1213
# AUTONOMOUS_TELEMETRY_CHECKSUM[2184]: 520d22c556310c80c3b87b3046945a565805c958d387b2d16b5ccf8e42c80c92
# AUTONOMOUS_TELEMETRY_CHECKSUM[2185]: 4ef3d5b7971d59d3999d494af03e624eb954f493aabc7bb1e448e4e2434078a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[2186]: 719c3f8db4d222fee88365a473b853403bb58641c49207352074ba1afde37916
# AUTONOMOUS_TELEMETRY_CHECKSUM[2187]: c7f0a4c323ec4b27cc9f2304552d5e2756933a78ddfd639c7ef75a04bb32541c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2188]: 84bcc1e9fb6158f3e316044bded58b813cf0a8a9ef948165b096c5e83b69a3e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2189]: 5739322a14d9c8b1a59a8b5f533bbf3db8e1bde6a42cb086c7414723c32282d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2190]: 6975028dbed745a724bb51f1bddc06a0f37f119fbcee1ea4266d56819c95a1e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2191]: 12ed064b94710752bdf821cca6b77c2f34e8fab299c1111ae4e8f42f3f017b80
# AUTONOMOUS_TELEMETRY_CHECKSUM[2192]: 953e88ee22afb471a5e37b7b93fa5aec2b5a9c39c812bb3bc46ec5ae619e9b02
# AUTONOMOUS_TELEMETRY_CHECKSUM[2193]: a53ff683ad1e2ef04fcb88db2b947376efde092e9149cfef79cc781230856fc0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2194]: 81ef70ed345cbece65b8de048ab0f085a8f49ffcfe546db567c3f2e5ff82426d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2195]: 456b6bbf647e7c1aefdbc43a7a621a712cce361cd6bfb199af37c1e25b5e8af4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2196]: 95cafa1bbfd9091b805e40bfe0aa7f3a9404fea8d49ef4f7aa5ac2c92376ca46
# AUTONOMOUS_TELEMETRY_CHECKSUM[2197]: fb52ef808783315e44ce286939e506bb8b67b210d9ff86d6bdeb1a1a852a3d13
# AUTONOMOUS_TELEMETRY_CHECKSUM[2198]: 59ed07a435b2e6d0c3623020fdf30749516f6ef03163852668750f2ce03af2dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2199]: 8658938e4ccb173cd17f42043f64c8d78bb92c0fc02383307d8c4ccbc543532f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2200]: b14871680f7ceb573db9500782cf7f1016efd148e5a57dcf975f122070365081
# AUTONOMOUS_TELEMETRY_CHECKSUM[2201]: 84cd0be74145bf3abd1cc35a8daa32826a4458039337877ecd458134c4cf3ada
# AUTONOMOUS_TELEMETRY_CHECKSUM[2202]: 13fdfa2957c0fe73b2aedccc15754e0f60321b41cbb7de7fb54c51ec7407eeeb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2203]: 7b2c9d6c0d3416ba28517b18b7525d0435e761a3bcfb8d90ad4df27ebbd3c363
# AUTONOMOUS_TELEMETRY_CHECKSUM[2204]: 07027c05c1eed2b1c861a8baa8c48c210ee9ab46d55a38984096d19f2b7479a1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2205]: 5ab9df303ff7913e324b74811e620d2cac5af21c5cee6ee12f29ffadc1dce6f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2206]: fa32fbdcd79e2231c2eff6cc072595448d7b473893c3b3c27ac3d8492d67f3e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2207]: 2f003b0f088cfd11c2db192dbca05612f514a9f7a6e090161ac80bb5408cbe2d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2208]: 1238883bbfd81df0e35c8e6edd93a23076f44f8be07de70270427855c8eb0f52
# AUTONOMOUS_TELEMETRY_CHECKSUM[2209]: a5853cb348f72a4fbe8ffa5a85cc3e59991cc01df2c579246fc1809504479876
# AUTONOMOUS_TELEMETRY_CHECKSUM[2210]: 68818fbb1f6a33c4a71281b7242f0b2b292f559df85998da09462c48d503132a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2211]: 0237809bb6165255f8f2c73a78c26108b9acb5f3a5b7e611e9a809af5fab2dd6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2212]: cb3955ab127f95852680e06f41f45d98fd4b563e789aae04508375cfc62b67df
# AUTONOMOUS_TELEMETRY_CHECKSUM[2213]: f59a9f7f19570031cfeb009b7de3fd223fc751c393532da0228c2ce31bd02d6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2214]: 1f26a1d351cede16f0501d34d8a3e789538a7c8ae84ecc9e680890e505e40e8a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2215]: d52682b9555ddcfb33a4b27806124339255c92d83c602fb5743277d44f1b06e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2216]: 4cbc1faa0c89e7caf9f143f2e32859c2d0258e6bac8f2eba0c2895cff04057b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2217]: 485a2ec01b19e5dcfd5b64352cacccf32eacdae8de539b0e275cb562eead17e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2218]: 5ca98eff07029067c9659f4ae33005f8e5996b51a02e261db3ff8f4006d96b94
# AUTONOMOUS_TELEMETRY_CHECKSUM[2219]: 414bab3d09b43f96c6f67f02959e2e496945ea091c8885302420296af4bbf62f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2220]: 3ace31a67f847189e7af5691b6095ffb1f60af247188103a92393e23dd334ce9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2221]: 9ec4cdc707ffe196037cdb0d77924aeb2be51c5e928aca6a83fda13b3848262b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2222]: 723cfa50541ccb1a8a805e5ee81dc360949a8a4d2beb58015365fcb699a02de5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2223]: 4d526e0a15f37c1947139d6246211bd1dcd407b54985a46104effefb39f86354
# AUTONOMOUS_TELEMETRY_CHECKSUM[2224]: 439a8be01fb356445d8a1b698676f62cb736d8bea63f8eb1503aee8d55745355
# AUTONOMOUS_TELEMETRY_CHECKSUM[2225]: eadcf9da018815aa9da800a52d4b1b4b5081760887d449832a691e7d75ceae64
# AUTONOMOUS_TELEMETRY_CHECKSUM[2226]: a350ea5f5568f368f46d4174455508c53f6557d25f62227015eb33c43addd088
# AUTONOMOUS_TELEMETRY_CHECKSUM[2227]: 6d435dfac18944bc09b8e3cea4dd03f39acb24e9e242f00590b834a81a3111ff
# AUTONOMOUS_TELEMETRY_CHECKSUM[2228]: 78af7777759a548be809e335b2c27d081c55f5c33c2bb8283af676606db956c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2229]: b826e0ea81754c21ff1e1ad6a421bb459694fcce90bee60553c18f2e7d991d5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2230]: 1f213406718765a9fb1f30a71786409d9e8a9fa5c41395605e2068d742a68807
# AUTONOMOUS_TELEMETRY_CHECKSUM[2231]: 9ef40df6dd409f374daf3ca670e60d1050b3ac69328feb6fb84ff995c42abc7a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2232]: e92a369e2ae72dd34d7f5e43cb9eec86c6c6b9d43652665c7e06e23c86c38895
# AUTONOMOUS_TELEMETRY_CHECKSUM[2233]: e30e37f4240c0d05b59589e0e5b43ea93167bec2db82d514716c8dd6e46d2b9f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2234]: 152986ad512624b0cbf9639cf988c69e7cf6b4b732b13fa157a29fa7fe958200
# AUTONOMOUS_TELEMETRY_CHECKSUM[2235]: 9948e43ac97776076ffd740088c0f39b62ab7407bfa9b04ca2da6f48aa710252
# AUTONOMOUS_TELEMETRY_CHECKSUM[2236]: 280e5bbc7461473870abbafe0744fb76d1d807672bc5f69d5e42e1f9bbe1cba1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2237]: be0c41e10cdacefa87a0ec0bce3176806b6eafb06e50b9483bf706cc5d2ba2b8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2238]: 3c7f754261b5827504ed61cdd1db58bf8675207284a0310189b5daa8bc5f22b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2239]: 3bdc98148edc64a2440dc1aaa03daa007982fe2448b335bdb4e71a3799e20212
# AUTONOMOUS_TELEMETRY_CHECKSUM[2240]: 68592cd9b28efc5bb58b6717d967ad253f6f4ac74019dcff1a0906d41a57ebb6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2241]: a286aa3c6a320ae3143310533275341fc657ccedc13048b2a72ddc6b201393f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[2242]: 45bd84c038fb9eba4235d2d1f70a3bb407689eaad6612c752b087fa7c1a12f6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2243]: e950ec46ae7e2eea14de224baea5ac5d80f46b34a35a79207221619e23e58e13
# AUTONOMOUS_TELEMETRY_CHECKSUM[2244]: d9841e468118b4d3dff31e3bac00f60059c2ea9587b3d01cd5b9a527f4d46613
# AUTONOMOUS_TELEMETRY_CHECKSUM[2245]: e21f21b1915f2b9f890a059039415a06b0629716ee9f62c3f8ae49d3b2790cb0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2246]: ab9382148b72c2b4c591bdd184b583f90ae3d8aa3a619a47ee0e56313cce9382
# AUTONOMOUS_TELEMETRY_CHECKSUM[2247]: ccaa3b94c723e42bb50fd42e61ee487eb8551551e9efe72fe4e81374e44e76f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[2248]: 011815ead33799d52997c162ff4775875385655f02995feeb964a0363cf0ff92
# AUTONOMOUS_TELEMETRY_CHECKSUM[2249]: 9f4d54abc5e6dbf3915a338f17298332f4f5b6cebdeb88f673536baf5b73e87a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2250]: a31c80401f81f00632f2d655d8f171d99b6a40b4f14882070947f47b5fd05429
# AUTONOMOUS_TELEMETRY_CHECKSUM[2251]: a51b778a94b513ef587bd90f41a69f99271367070101935753e27b86291055c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2252]: 57bf71f488b5473ed478de45b65acfbd261db208fe74130e33fc373923feecd9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2253]: 008d824c1643848e79279c1849c443ae88036c1728b3ed54bfa04dc8d5773dd8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2254]: 0330469bc809e2fcd87c5c06a4dd8808e76c8183d84692be008612763e8f2bbe
# AUTONOMOUS_TELEMETRY_CHECKSUM[2255]: 4b295226d9a652a603b4e6a36b123e632f4f8f35f37ec926f94c41cd3edfb07a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2256]: 8a9a1a0431d99986a30ed0703a6bf6c12069db13b4053a9d990b037796c90f65
# AUTONOMOUS_TELEMETRY_CHECKSUM[2257]: 97c317cba1f36f3d1e0ea4b740d66ebf9701afa9340ba6882ebe5e2251ad4167
# AUTONOMOUS_TELEMETRY_CHECKSUM[2258]: aabdbd32ff2817c05b0d9a473d41b8b0c17af1647363476662f7d268c7a01d88
# AUTONOMOUS_TELEMETRY_CHECKSUM[2259]: a0882c867fec8fe43ae7c8cecc552e4c895bc71cd81e3e06de34c0c23bf78531
# AUTONOMOUS_TELEMETRY_CHECKSUM[2260]: 098fd4321792744bc76f7b0fe5d1cc76916079d12b1c7d6c660167d9a3796103
# AUTONOMOUS_TELEMETRY_CHECKSUM[2261]: 7f715c8bdeb17e735488186984459c0866ae5615bbc82c63ade8612d22a8df59
# AUTONOMOUS_TELEMETRY_CHECKSUM[2262]: d584756a8ba4a7535c1d00bd8b93598eccd20f234dda0e56e65c6f94dad70592
# AUTONOMOUS_TELEMETRY_CHECKSUM[2263]: 225f032dbd76df8c79446aa163892766b48b52672aa378cfc550303fa95ae3e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2264]: 0b228527a065b2fb0ad1462b0058a87c31fb274eecd07c24c1a3e8514cfc2ded
# AUTONOMOUS_TELEMETRY_CHECKSUM[2265]: cbc0fa713b38ab4129ccce863ddd86739adac78f01ce3b2f98dd02fc9e3276d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2266]: 4ae79d9b39b3a5fcd4719ecd994c138887c72a21d69a472ddc7f39be069198e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2267]: 72b949ce8324a9de72c41c74d45a09dc58397a3631f4a3773b6f33617873cb54
# AUTONOMOUS_TELEMETRY_CHECKSUM[2268]: ec779c6d20145b45ef49173cb329c502164179f93fe2081780633b2987d224a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2269]: 92ad30461ecffb2028f0b31c424f3fc3ce7993741f28e0ff303050d2afe5c735
# AUTONOMOUS_TELEMETRY_CHECKSUM[2270]: 6601706a129c6f20f7fa01ac28da900b454860e3449b3adfdd2a0781ed7d369a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2271]: b0b114d3c93f293e4d15dc8397814bd03ce26eb578e40dfb060b217cc5372f3d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2272]: 6d42f0e810c349dfd4eb6111bd2c058785917e68034b2bdeebea125958c8bba2
# AUTONOMOUS_TELEMETRY_CHECKSUM[2273]: 5562d1ab8a081e21679d1e29cde272192854ecc3a37e3dff23ba5c346eb08f56
# AUTONOMOUS_TELEMETRY_CHECKSUM[2274]: 5c38c9f9d9db47934c6544efab31a335f97c697aedaafa31b20ca52ded72cc78
# AUTONOMOUS_TELEMETRY_CHECKSUM[2275]: ea5690190d2fa6dd863d9a8cb2c3b6795c49bc8bd14d1a62a645b879a8652915
# AUTONOMOUS_TELEMETRY_CHECKSUM[2276]: 7dc495e23d89382cd502757407b4a02d9e169f2eb80373815f77b5ad7401ce21
# AUTONOMOUS_TELEMETRY_CHECKSUM[2277]: 3a380904e0f7f1b1e7a01764b009db74b094db6d19bd907f937b56afb0377a74
# AUTONOMOUS_TELEMETRY_CHECKSUM[2278]: d57533e58254533b4ee2fde6778015fb31d72dc9aceff28f152c3ad4ba21b447
# AUTONOMOUS_TELEMETRY_CHECKSUM[2279]: b4af3f77e2894e5ee88830ad12f5fc8aed2f9996f528424e6477b45fee49706c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2280]: 6abcbb7c20898a28760a5d939bea0734f434043e9af559d2ad73d08b29219fe8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2281]: 897374f4831be5fa8f22828f4bc3d167ecfd946a38307305cd988de78f496106
# AUTONOMOUS_TELEMETRY_CHECKSUM[2282]: 8c03fcbd8d1f0e3924a8c4901d8007989edee77009eb94c5f6bc7156447a809f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2283]: a0825a8b6549756cb0c9944056faa597419ce0ed77c9b8162a87babdc12c41cf
# AUTONOMOUS_TELEMETRY_CHECKSUM[2284]: 83da7fefec325d73f506664a876acfb1ea2259c2c8f755011bb6d019e91de7c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2285]: 625953c90679c87d8a07cdebd8721754e6a780ab78cac2e600b8be86e018154b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2286]: 6613fa3aae4f87109882e0e04657d88385922311ff7e1425e5e13177003652ca
# AUTONOMOUS_TELEMETRY_CHECKSUM[2287]: 86262244c274d40f746cbedbb9a9585e8c14a44fd1445961d71eeaa2514573be
# AUTONOMOUS_TELEMETRY_CHECKSUM[2288]: bea00be6b66134214e8ed329c5ae9c9dd07c0f14ef9bf7663f709256f4fef84c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2289]: 612d2614daa0694ebdcac04fff693812547f09914269fb6fb3fbf156b6908704
# AUTONOMOUS_TELEMETRY_CHECKSUM[2290]: d259dcd01f0d3de53541639526b35933993b0e7a32b9a4c267b14993feac09d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2291]: fae9ab1ab521f093b4c352c4676dbbf7f054f3ff56f2ba867e91fcdb54caecd5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2292]: 9aee50d353a36f70c4635d0c94af27058f8ba04146760d9eabfb80529e89107e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2293]: 34bf255d86ab7b0082458eeb382cb98658730c29b7df727e11d9df3b1c142c8d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2294]: 39398064c1e72009c0044dc27157610504b28206777a31d9992b2ade86eda6ec
# AUTONOMOUS_TELEMETRY_CHECKSUM[2295]: cbc8468b0208d7d4afb5d4e62a35b7908613ecd8eea9f5d56f369e9c214331c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2296]: 66f5d6f6cabad0501b571c34c410dea7adba1c876b1ac8e022135e7faca94533
# AUTONOMOUS_TELEMETRY_CHECKSUM[2297]: b8682bab6e9ad5ed0478c9289ce70402e3a6dfdde7b764b11924baa481969910
# AUTONOMOUS_TELEMETRY_CHECKSUM[2298]: 12f7b99efea75ef21b00239df957cfb421b51070e93689487eb79bedf63871bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[2299]: d25c07c028b25f00bc5f8ac7b3aee7e8a1ba67cae1422dc3172d9e7087993c6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2300]: 8d636e6f38fcf8618b2b06d0341f45bf96bfd39205e9b561a1de67b6e5275749
# AUTONOMOUS_TELEMETRY_CHECKSUM[2301]: 8eb3111014110c980df261f2fb3fc13204cf32b119f61120ba580da7ef4f9a09
# AUTONOMOUS_TELEMETRY_CHECKSUM[2302]: 5f21b7f6556f941539ab80329adde3913f8144acd3953a77ca930f8972f8cece
# AUTONOMOUS_TELEMETRY_CHECKSUM[2303]: 9b6504d3c6af66f2dae2e7e8db24ad598532c600e56deb329c074ca754155294
# AUTONOMOUS_TELEMETRY_CHECKSUM[2304]: 0de142ae57beecc8acefd72189f658d59a7a6fdb11193e8ebe3a27d1ffa51a05
# AUTONOMOUS_TELEMETRY_CHECKSUM[2305]: ba6fcd86d7980b28d24f12a0d83e239f52a2a56c191fa44a52e871ef821e43d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2306]: 65596599f6bd3ccb425bb066d62d59c5b49a536901f740b47201bbc52affd1f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2307]: ba204d416121cc60c3ccfe22f29128781001fdde89fe74a54b71a8f857d3436c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2308]: 735470751a82f5270a32084505d3de406bb3921d0eb31ec9c2f5bc1783215035
# AUTONOMOUS_TELEMETRY_CHECKSUM[2309]: 1e37bd12c171df478bf7d283cc20b80c64e1f35e0060615931460d8c9afeb2c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2310]: a32aa4a6acc8e430f338b2b2688084888d56cbb153e398d03794fe16876e1d7a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2311]: da4686efa8813bbc352fee0457daf919415fb8e2601411dde2e4e0fd37d862ca
# AUTONOMOUS_TELEMETRY_CHECKSUM[2312]: dedcb4af0de535a2c3c4c37343ad0eb068f39ecede9a9c8aed2a07d5e96a0e0c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2313]: bca706aa7954033c75fcd0d8db87a4e635a73f8e9760bd7dc0f0097eb8b58cdf
# AUTONOMOUS_TELEMETRY_CHECKSUM[2314]: 3d4eb4406179cf8c852c89ed312f5c12a5c98545f644806c6a2d38d72ed955e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2315]: 3d402512963aa9e5e22966aaeed7a487aeb165d6023e7fb644df24aaa11daf58
# AUTONOMOUS_TELEMETRY_CHECKSUM[2316]: d2ccdb2f92ec5335bf04795084e0f8d6632280476c49c8b13176044de668ca6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2317]: 880e314f9793fad066fa03a2174707f623a48616d3df8abc01cfe4671bc06c59
# AUTONOMOUS_TELEMETRY_CHECKSUM[2318]: 83d241b08a8af99be24f39855cfef08a91b51e8f7c4467d520aedee1f85e99eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2319]: 90127f6ef610c75698bfe994cc22134a5806b6a7a2e4b3f840d3e8e7f428d857
# AUTONOMOUS_TELEMETRY_CHECKSUM[2320]: fec77d794f9b3d86d41f226253fad6f5a8df97cca57cc00fdb081b7638773c1f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2321]: 76c625f393eb3d03bc9e40ee1240faaacdc100570f6c0d28e84da2dfb172a5b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2322]: 3eb02400b9e6294ddd77c893b3e5ea759536721a6fc5387f1f2941f1c1d799fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2323]: 6601f0f7da67b5ac66fa42c42e7dff1ce00659c74af66a64b8ee0aba799b7165
# AUTONOMOUS_TELEMETRY_CHECKSUM[2324]: b34924e1b343cb5cf56674836aa1c5469629fc04a85ea2cc69645ca31719c458
# AUTONOMOUS_TELEMETRY_CHECKSUM[2325]: 0bcd7b8e3582082e28a15fe38ed6fa7c5eac771e5886a4535add40262880b1da
# AUTONOMOUS_TELEMETRY_CHECKSUM[2326]: 027a9bb7cb72d441a3357d6c3ee887a9198396d42dbf2158745ed33a751113ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[2327]: 9f51317e1cb333105eeea1a58a67a241d67477b634a26ef7f8fe3722bc019afe
# AUTONOMOUS_TELEMETRY_CHECKSUM[2328]: 08e3e5488747b26e6c81f36fa5b6af21ca18c3bdc1b9fdb65745155b3b7efa16
# AUTONOMOUS_TELEMETRY_CHECKSUM[2329]: 9374d5866e47d22df0e9412ea9b7246d77a677802940540445954c764c5a0b05
# AUTONOMOUS_TELEMETRY_CHECKSUM[2330]: 1eda53924a69b01b6c7a1bd998ddc9612bce7dd0359ea1fae1f6ae4e5ddb0f86
# AUTONOMOUS_TELEMETRY_CHECKSUM[2331]: 53a424e7b6c6b711d6f5dd58803265efd3645803e39e82fcd464c8080f61b34e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2332]: cba1a43e23f9ae6c6a07ae1c425540b31ff162dcfd33d74cd6230187a4c1c114
# AUTONOMOUS_TELEMETRY_CHECKSUM[2333]: 67511a94436e040efa856eb1a56afae5493d572aa5f4e23f7d049623fda004f1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2334]: c84cba9ff8ec84044d025d06f1e8e2e04efef9709b611357cbdfd2160605312b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2335]: 0c7c3ab27ca0a68d751e97fea778c34d4e6d50f0623e8f3333fb84b466aa00ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[2336]: 7824cc0f1f8833e4755d464d492cba269efa8eec6e00d7bee44978285031e1e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2337]: 42488394c6baad6dffd5ebe12cdf112cef82feae32ac06f3b0b729d98c37ee47
# AUTONOMOUS_TELEMETRY_CHECKSUM[2338]: e56ebc3b0c7f1432e55e019b2d5d46a45602692f812b902d9c6819ec90e6b0f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2339]: cb7656c7d551d362cac8536e8bccbc1c5618311b3e04ac9d75962fc0e347518c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2340]: 4a4a109469a35c9cf1fe07bc60e8919b330208a00bb3ea556ecfd3bf766ca652
# AUTONOMOUS_TELEMETRY_CHECKSUM[2341]: 56a05e6d5ab477606168be85ca092259ae2ab98db9a74a993bf50e97f69b2d6e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2342]: ed640a6f898e86beee14616c4363ff0c243e5652a4c9b9d8f36ee1649ff7e511
# AUTONOMOUS_TELEMETRY_CHECKSUM[2343]: 4efa8fe11dd85f56f39da82d32dc48ca67893ce33df3b953f9ec2d6c78b27b87
# AUTONOMOUS_TELEMETRY_CHECKSUM[2344]: 7e2c4cccc906075527cfc807e1fb242b7d4d995c6404ecd3a6884566fd92ff6c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2345]: cff95c6bd099cdfae28a826dfa0b3a093daa06171ea979af22cdd175c867e11b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2346]: 85d798142ca6412cf5d68b937698c1bc1f6577f204954e429bb4fef48cf171a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2347]: a05b363c6b88fcba0762861dc5fd7bb299cd40199539a50a94f50ecfdeae7dd1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2348]: 82f0f2de3f08907384d8a48dcf7fc22bdd587785fc72b0527117c7da2944951d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2349]: f9dd0ee2e263b5dec0fee213d612419842b502483dae2ff09274161ed1ca8091
# AUTONOMOUS_TELEMETRY_CHECKSUM[2350]: ac884650f24ba7a5ed7f96dda53cef54765a3c9cb6703208b3764bcfc730faff
# AUTONOMOUS_TELEMETRY_CHECKSUM[2351]: 5ac0875ee5a12c46eada3349be0b4defaf49b50ff56c3793c07d9103a0257dc5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2352]: 79a31ac299d2f57cac7b109093bc2e745de3900afb04faae6c5e2b94a83c4c45
# AUTONOMOUS_TELEMETRY_CHECKSUM[2353]: 98b812a2ec874b73e00067035eee5b4939f4b600cc7285b48716225444b2b8e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2354]: c73f1af399340c911a700389acd0de7c3aa00c59686f5fe7b559ab3c78b07dde
# AUTONOMOUS_TELEMETRY_CHECKSUM[2355]: bcbe9a0af403990f504bdb862e621ec2c909bda840f3bc04a0d270cee7ae6288
# AUTONOMOUS_TELEMETRY_CHECKSUM[2356]: a1d145896ebcfb6aa6aedc90491db1dcecb09086734454dfedf37c39262581d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2357]: d85c603cd7b55ffe05781584ccb95d09525e0b7b54e948c4ae4ea53cbbb05d80
# AUTONOMOUS_TELEMETRY_CHECKSUM[2358]: 0dc53422b985c9448dd1110214ab2e8d57d1e0d424642911a840ec78e2341b6c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2359]: 71baa3c85308e6a2d7cd161be770a8fcca5627acd5eaec5c828020bb0aea15f1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2360]: 48b7b42d67d86f95a08be86f83a88cb927d729f866d3e87a85be6d80f2ef2df4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2361]: 073c1269ac48cd2b036716237262c9479d29b902cd58b9412eef9fd4e1e89809
# AUTONOMOUS_TELEMETRY_CHECKSUM[2362]: f3e08b4dcbbb94c03ac34cc32f959afc31e7d8e762eed01392c4b64f1cc64930
# AUTONOMOUS_TELEMETRY_CHECKSUM[2363]: 949953d2b77872d6b44470abfa1e4e47dd544efb8d680881528f98e95a37bcac
# AUTONOMOUS_TELEMETRY_CHECKSUM[2364]: 404cb9f0fc9979aa879a8beb237636ebca1d4d4c55b0ce4c05f7e11d411c101b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2365]: 6f2e7db4677b58857e264466ab4c8382e2b11533a925a63f80d7b13111e58fb6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2366]: f730b997b312cd6c42e389a19dcd9eb31379debce84e512d0e281a1b1c3882af
# AUTONOMOUS_TELEMETRY_CHECKSUM[2367]: ae9eca0da856122ab30c58cc9029737222a7e98c446f82d1302ee4a079354dcb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2368]: 4d078b34c3a77582bf36cffa374db7d689b7a727284617cb368ff2516435e09f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2369]: 898c6b241273c215bf547846cee2c733b58dd9f8973c366f5325257cc20d6724
# AUTONOMOUS_TELEMETRY_CHECKSUM[2370]: 0b258e9588e9aec49afbd46294b0fd3a297a47005835d691eebb270afcec4502
# AUTONOMOUS_TELEMETRY_CHECKSUM[2371]: 6188eb5821e416b8c0e9437dd24a387caea021155ba61d1f139261cb66d1f090
# AUTONOMOUS_TELEMETRY_CHECKSUM[2372]: fb617c2ae803aece1a7e4f23ce35a6c05671453c32b26e268185502d0737a397
# AUTONOMOUS_TELEMETRY_CHECKSUM[2373]: 076894cf362a97c1ec77ad295fd8b6aef24124e2d2bfa0514ed7b43d6236085a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2374]: ec11ee6d5365c875a0c327e82084c8890fa2c6a185adf7967ed00aefbff2000e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2375]: 41d564fc3f61b219a8bd296ae6eb4b8bb91537e9ebfe9bb3d645bd177bec942a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2376]: 5362323c107a2ad63333c9c330b864b08d4f5af055c71f393f2730edc91baf6c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2377]: 3e6ad7ea2e58b9e215436bcb5bc050f8c5675e4f61f0044bdc74cecd6cc37721
# AUTONOMOUS_TELEMETRY_CHECKSUM[2378]: e6b1215ac034bc6730cae6d3b5e6a957fabbaf22a0ff8de0b3e3ebc87c06781c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2379]: 10ef537e0e4a506d2e52a2a30b42e8a8b895f1074698b9a19015fa7f3d716298
# AUTONOMOUS_TELEMETRY_CHECKSUM[2380]: d355d61f248637865d4c277e07bac9682504176cf7080376570f28e48eb716f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2381]: 6cf7d5940814253db0fdd7caee82714782ac83d76c9f42187f1911ffa217d7fb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2382]: 93d71ea973326071f8a4ea40cee8ba08bfc201885f3fc5b8648d2c0ca1e545d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2383]: d4d71016fe8677cd018622b9475c1b7e9d2459b68d551d1b697a13747b2a0bd0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2384]: e503687cbf80ada52f70c997eaab5e18202343a26e55264084029a7d0b4e59aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[2385]: 937ecf0d9565c19de511d2dab0e705adf9623151c7ed29858ab522dbc5461076
# AUTONOMOUS_TELEMETRY_CHECKSUM[2386]: a9fd1996021f36e113fe06141697b49c906fc0f8c63b31862a671af03f297082
# AUTONOMOUS_TELEMETRY_CHECKSUM[2387]: 415af9df11622ac7ffa2feea696ad49f16c0293afca1d401987df5b98baace6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2388]: 22d80d2623213be9013584f7d8f1d46bc4e7244d769e715dc893c4a699a8174c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2389]: d82296bfc83adb82cbf5ca96f14cde1f7344aadde6822c48e89cd55a6cf54310
# AUTONOMOUS_TELEMETRY_CHECKSUM[2390]: 94ed791cb3fa04f66212b3ad69351c34d2e8ae2333b0fb8aa26713a4e90d7a40
# AUTONOMOUS_TELEMETRY_CHECKSUM[2391]: ac91859cc3181718a6b635d471386e59718b1850df7e85a6112edc4397c95bed
# AUTONOMOUS_TELEMETRY_CHECKSUM[2392]: 4afd6e546f514b75f4b2e279dfb496b054380a86225adaac2d06100dee21663e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2393]: 24e3c32f9f77016f931ad7b64f5cbbf24f4d80cd4005b21ba96446b398bcfd81
# AUTONOMOUS_TELEMETRY_CHECKSUM[2394]: 30400a9eb0e4dcb04c299be76e3142f7b08048d4585d340c3faff0f7573cf906
# AUTONOMOUS_TELEMETRY_CHECKSUM[2395]: 3d09de5853efa2b32db6843d6ccf38d0f6cf7fd51de85b84e684b7836005727d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2396]: ce3db80366d576513f2078116e666fff2b2a87598647ca9366007110b84601b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[2397]: bdd7876c9807a67b36865520444fba6d4e1a678ab62baf765dae15f1e744b2cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2398]: 0bca3002dcea570619d97ac7be2e8ecdf1702015a18591e4a146597486d2a151
# AUTONOMOUS_TELEMETRY_CHECKSUM[2399]: 8a2a2a8dcc6363a46e881e764303bb12cd4c95b6c045ff930391629a3e2b7b1d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2400]: 12549c2b35de80d85fb5de68e7fa1dc20f1554661ed43d38748366622601399c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2401]: ac7952d4b3b84aaedc3f100330af91dc9eac1c4687cbfe6a8d95d8e7ccdc4520
# AUTONOMOUS_TELEMETRY_CHECKSUM[2402]: 52597895ea8d1e8d139822350d7ad54a50068fc7e17c323f7f40dd0b508a05ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[2403]: 29ee972c6aa86d85651a955d4bfb3627d64b5034b2aa26eec55f2ac7e22ed114
# AUTONOMOUS_TELEMETRY_CHECKSUM[2404]: 0014921d9820ae1ba0aebf98aae31eb3fdc90749173923e9862744b4d8bd0cfa
# AUTONOMOUS_TELEMETRY_CHECKSUM[2405]: 4b9577409cbff82254e664b6eb05cc9dd7cbeb82034096b5958f6dec1708ef3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2406]: 38bef8a0351d50220524305ae9f6e50b165c7e791dfab263aabbabcb88f08cf9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2407]: f2b693f46795592bafe6fd21c229f8753b6de1b76eac1bcfbd43c861a7ec6798
# AUTONOMOUS_TELEMETRY_CHECKSUM[2408]: 31873c9037e2b3c58c59f52fe847db71207de7c64dc050639b364d4db79f758f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2409]: 7c9196bc346a2a0c30fbef85586fcefaea2505a2be9ac4b0f995087daa2da2b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2410]: 66ce37e39cab782674022338f198c31cea9996f8534c992486b2e8b4a3768888
# AUTONOMOUS_TELEMETRY_CHECKSUM[2411]: 1152a6257d7a5f4dd0c3fe1895a03a6802a57d2df0b91ace1cc06c585d2b0c00
# AUTONOMOUS_TELEMETRY_CHECKSUM[2412]: cc17d74e85101567e1d3cae3756c9a3caec43d964027ee688e908abc7c81f957
# AUTONOMOUS_TELEMETRY_CHECKSUM[2413]: f4a8db77f16102d323fcb7940f001efc48dcca2fa379d95ed12c03de27cbfe4e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2414]: 118193d1a0d08f8a380836f8f710c68805065d0e6b9ffd2d1788bec5efe56a5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2415]: 5686729151fd8afae88866af54b94861a8e0fc085be62b5d002afc8c052f48e1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2416]: f2b1cce6a08246019f52d6416117b32bba4bc8be913d71cdd4991c8d636d8958
# AUTONOMOUS_TELEMETRY_CHECKSUM[2417]: 1a6dfdb885cf9352c5fa00557e8d56fcc2984aeeb86d96ed8bf0dc8d0c81a65a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2418]: 9708bb380532352c349264fa767e58e7c7480d6b33ddac39cf23951afccee3fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[2419]: eb0d2120f151a535822772ae2b15fcbceb4a204a981bf5d63f7d16fe7d4404d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[2420]: 3b0bbdeb245e2943abbafb1822fea8bc4ecb90e640bd7935a6a7af603c893ee0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2421]: fd660dfb668ec0ae23e930f88cc299c1eef2b85da0aa881956585cd48da297c4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2422]: b64643322e0274337a4fb501a552eb5d2df2e1882b37ffff83698bebbbf9d3fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[2423]: a503ecbf45b8bcc923126947ae1ce749e96b3c7506f559732470e2af97b15425
# AUTONOMOUS_TELEMETRY_CHECKSUM[2424]: 5db7786c0ddabaec02381002ab95c3db9503518e507589a3555402ad800a9115
# AUTONOMOUS_TELEMETRY_CHECKSUM[2425]: 596187ad654653d60604fd518b8fdcd39a8aa95f459806e244d80619feec13e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2426]: f43ef5aec9fab2f3657ff2e69d3701685565f4852508c781560f99beda82c176
# AUTONOMOUS_TELEMETRY_CHECKSUM[2427]: 31c216d517307b5bd512bff5014cec1d26f544c81dcd0c4dbf9d61b118f284e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2428]: 9886ecc853cf8edeec700ecdaca90b87389f507b3cd1445cd3b2988073535123
# AUTONOMOUS_TELEMETRY_CHECKSUM[2429]: 01db6f249fa56fb930ed447666edafbc13fe4434693bcd1a612d798347683f00
# AUTONOMOUS_TELEMETRY_CHECKSUM[2430]: 48663c0e035790b8dfeeb377e76e2859aa7757ff12b04c1bbc83be1702c624b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2431]: d9b0a3dc6193f3e7bed1d8f64bb21842ec21b91b15ea19033088cfef2aa6a4b5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2432]: f730b92d96b1cbb63d72fb092247ce564f2e6e11a65f1fd69888341ef04ccb76
# AUTONOMOUS_TELEMETRY_CHECKSUM[2433]: 7965af29c5ff1c7024afc884a32cf87342a119ab593ca9a76f4b593720b0237a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2434]: e00518944cc709a9b98e155eefdb71108fafa4289e2fcf2f1dfbf7de8467ec7b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2435]: 2a02b6b3be20f7b3bb96ae2008afedb32c0a1dd42b2ccee55d2d7926e3761258
# AUTONOMOUS_TELEMETRY_CHECKSUM[2436]: 0914a78bb5da4a4f069e83bfd894e4e94b8d4dece3bbeaec06b7c1774c4444bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[2437]: 037bc07d60fd833b5c1a5d8239a66dad6b6b756b412764da3d85902d33d5e026
# AUTONOMOUS_TELEMETRY_CHECKSUM[2438]: 3eeb7dbd0dd030f410d2de02831fbc1d0dc291848cb0c337675d1d1f2235ce4e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2439]: 0cf2cc195dd1a91413ebcb053d9f35c7f30dd6dd62f8d526030ebd726cbedf85
# AUTONOMOUS_TELEMETRY_CHECKSUM[2440]: 11713cdb41734946e296b306b5f0803260d40a6f95ce29b0996bad851d0cf1a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2441]: d04972a9741a5287e58c3e19d6c50a93f0b8840519bde4d57c9663f07041948d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2442]: e6a454d88a64b88fba79356e2de616c09ecd99a6c4cc0689d4c71f6f1f4ed4f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2443]: 1f78ec65cef17b6210b77cd3879001168cd37d8398b45dbd792d0c7ea83ef1f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2444]: 7ace7a0d2f501b33b0015e27232ce51d8bcb159b9818c54c65ec581d3517fc8d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2445]: 3eff8dfecfc77085142aae87998bb1ec0906e64f7de6365ae75eab34510d60c4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2446]: 4cf4b4fd36ac71444e6f80408e39e593c7d70ac0992b11924909333236b4f730
# AUTONOMOUS_TELEMETRY_CHECKSUM[2447]: 5c872910d9c0a1445fb253abb0d39eca93fadfddcbbbad284c0645025f3d965a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2448]: 786bb8e43c277b1201fadb214da70bf6d8987a6637fd1c5d7e31b3e95f651a6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2449]: aa10b76ca7fc3a1cf67347be4e5d08bde4ed3bd676bde014c6244c3df56e36fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2450]: 060b85db11a5438ed6e6ad52baae6b311afbcabdcea414fd8c4db278d351886d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2451]: 2728235d04c7c0dda0f09959fbc993484542e1a75cf649b8687515ce0c342349
# AUTONOMOUS_TELEMETRY_CHECKSUM[2452]: d6422141b0b183883ba19ede3504bcf479ac8481534ef7cdd6312237df194799
# AUTONOMOUS_TELEMETRY_CHECKSUM[2453]: b94f46f8a956161470925e72f0f078c38b73917de7c2f1d369902bb183529925
# AUTONOMOUS_TELEMETRY_CHECKSUM[2454]: f48844330fc5b4437c18e69b357040c49444ac4232787c2f7aa181c767996df4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2455]: 771f1ca0cb6e39e8fb67ed65471297a2439a52c801426e0036bbdcc30a55413d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2456]: 2a68f93a69c2bae1f6b4f87c4957d5127faf553b3f889c81ae6706b931748ade
# AUTONOMOUS_TELEMETRY_CHECKSUM[2457]: f15f3a64b15eef53a72db616d4ab5d0f9f2b61b27866b7f60b9049b4bbed220e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2458]: 541b2189c66f79eb6c479fc1e0b69066eb9e8a28ea9ba2b4347c5b4b4bf26a11
# AUTONOMOUS_TELEMETRY_CHECKSUM[2459]: e361732c4aeedd309793bd0eca2b9ef8157565e0bd2b186da6e6bbcc2dc77a48
# AUTONOMOUS_TELEMETRY_CHECKSUM[2460]: caef54c8bae997a650062616d460555a9e95ab4de8d9e976092b2f67f68d6582
# AUTONOMOUS_TELEMETRY_CHECKSUM[2461]: 3e1d93b236e030e5200c6a5853646405a1492b7e254956f8697c5ebdca28c162
# AUTONOMOUS_TELEMETRY_CHECKSUM[2462]: 7fc37da9111a70b6a82cd924622a84b2b7e0eee8ff53bf1a579f34489b1f3eb6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2463]: 2cdab4262bc89de0b27cf02d181df03b8849859fa1c4bfe6de72891d04cf57fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[2464]: 1219273c914e03a24426c23ecf9934cfb37269b3141489c88a157e2bfe460b9c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2465]: b8612f5e45456eab6a6a780519228426c494f2e2910a01189c200da20e74f921
# AUTONOMOUS_TELEMETRY_CHECKSUM[2466]: e80354ef8e4c24126bad2bc6de9fd475b373a92d216fc3f78904c62c34c1a509
# AUTONOMOUS_TELEMETRY_CHECKSUM[2467]: 11b6c066156ace04711ee1ac69ada40f3571c6e460f18cc439e48e9902868a79
# AUTONOMOUS_TELEMETRY_CHECKSUM[2468]: 4267a34c04b8c0a9d976e2508ff4a6f32b588a4569134e5e0a86ac4a618f9f17
# AUTONOMOUS_TELEMETRY_CHECKSUM[2469]: 78b6e216ae16687667a49ea2e2cc66a4ce482b84fc2400cbfbe70107bce77258
# AUTONOMOUS_TELEMETRY_CHECKSUM[2470]: 7c9732347cb0b73722b536c0e2cbd9b4b2157e8520a1c82df673339155e12e2e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2471]: 72e182f79657358c1e22887be555a321f249ae993bcd761aa9c3ad3c48bdccf5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2472]: 8d613b7f18bbd25aa025e0b987112df60b386209c01f69fc75817429684a1d52
# AUTONOMOUS_TELEMETRY_CHECKSUM[2473]: 6a55e9705aad4f0dde55a2121b9f380f66c037d0a75ff4c3e6e8596d883ba06b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2474]: 05af1bcd1daf6d16c0be270e6cee3f170f2cf0f796e2085b9b24e090a00793ec
# AUTONOMOUS_TELEMETRY_CHECKSUM[2475]: e1cf741c929520ce29a42b49d912eb2b018b6f065f56bde2dfd88eb483abca2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2476]: ce440fe9778aa34963c61d2ea0547e7926e4d7ae73c22a08734179b4ebf94cae
# AUTONOMOUS_TELEMETRY_CHECKSUM[2477]: 1af22ebbf6b4b996feb485b01ecd37ff44ceb490195d3001bf11251bd6e162d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2478]: c39aee48a19935516e7591d690b451be7d40cf288f4ab7596ee5dcf8f8ea1e2a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2479]: e71160a8f5f93e18de1ee2b4ff88eb82c84fbe9606f9c17a6e622e698fa1489c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2480]: bc1b904c3505602596c126c228d88af126ed3711351385cd8e222bc15a07b316
# AUTONOMOUS_TELEMETRY_CHECKSUM[2481]: 96ac6ccc5ffa6975a7d4291248a6c4962840d3919bf0523bde6f590509a09a85
# AUTONOMOUS_TELEMETRY_CHECKSUM[2482]: dc1fe8d229dd26bd47131f82131db4eb821fae7b2597cd153a1f6ae63a49a04a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2483]: f9fbc328887e1024b9b69da9350465658485188e0f61127c2eb9a5e81062249a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2484]: 13770056bcee29bfa63603aa3029884c57b5dc5e9a2bfb92c704b9aeb872f982
# AUTONOMOUS_TELEMETRY_CHECKSUM[2485]: 22f3c048fa4d63df99cc12d209fe379f97571fa4aa4faf0606494f2c753b5032
# AUTONOMOUS_TELEMETRY_CHECKSUM[2486]: 1150a8e4e458ced56090754e619bb93cf8acb8c5c27f129a41ed571ab61cbe38
# AUTONOMOUS_TELEMETRY_CHECKSUM[2487]: 41353bc70d9088ade2fbcfd4c4eb2d39faf25647c07067f05f087322a9e2cc8f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2488]: 688d7b6179608e98fc031527aba5ba92e751b1c7f2914ee4b23d3ba254af75ed
# AUTONOMOUS_TELEMETRY_CHECKSUM[2489]: 2426a46ecf4f5c2c011896f9180b536cb9d613c5dc5ea2590515f6e4d02ae3d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2490]: a7413d934801d8a11904b8a18651e36f624bc26c612e5ca6167081ef7f3c315a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2491]: 834cd60372716735560b860d70e3e697f5bd56cb8ac801e703f353ca0c251bd9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2492]: adef3bedfc3c3f35cf8b18fd509bbecb1e9ce977a122ad96a6e4a68bf794fe3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2493]: d5f78b3e9f4f277278e10595bf287bed6de18127df8ac6c2e05df016f8c9d225
# AUTONOMOUS_TELEMETRY_CHECKSUM[2494]: 5fd4a4c8bc6bdcdfc749ecf26985d7ed8da1eb21462eaf93d8f18c8ff7c28553
# AUTONOMOUS_TELEMETRY_CHECKSUM[2495]: 39e3faeda36c637739e6583d8310bd47ae83904dab56fc7fc9fd394c3cc555e1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2496]: bf8fd8f649509406e01b64d080857eee10912a825e77823c4a52ebc555aab672
# AUTONOMOUS_TELEMETRY_CHECKSUM[2497]: 75a86489ae1e208f3d70c5f5fb6d44d31c2d12c0d785320616cb73f3047e9744
# AUTONOMOUS_TELEMETRY_CHECKSUM[2498]: ee04676d10f32b7d68f7d866e3104c2b4cd5578cf8a332830b408e5e47c7bfa0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2499]: b6e07713c10462074c62dc8771981a568b650e813fc9f9dbdf4908951a02fed9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2500]: bd95867196a7266b2d763a406e8029ccd9e38842ead10b2a2d50ebf207339a72
# AUTONOMOUS_TELEMETRY_CHECKSUM[2501]: d7f75a4e4ad8a59425f067e07d0ba2848bde05e202da8c34d79fdb37f1425c9f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2502]: 26faab88ac62c4bdb0c81f735e375c93fe03707505db04e606c607ee9461c438
# AUTONOMOUS_TELEMETRY_CHECKSUM[2503]: 493f3bf706effbfc6088507b492a1cdcf6c7cce2d04be709266e508e08399e5b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2504]: 1b770dbb18c399c26276da9e39b07f8236d6b17b06b9db0df1092eb486ce62bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[2505]: 6dcd3783b31274a9ab2a280a7a9bc16932637e9e9008fe6e56eb118be2774766
# AUTONOMOUS_TELEMETRY_CHECKSUM[2506]: f6cad225ba6ddb3d342762aeb22283e38cb06468616ba3df4b93a75eb66ed467
# AUTONOMOUS_TELEMETRY_CHECKSUM[2507]: 26372a0c9aed8a23f14f604aa88a223ffbf06bf2b1695689408d12c51f0ce966
# AUTONOMOUS_TELEMETRY_CHECKSUM[2508]: c6c0545d6f4d627576d0c9b80e1b32e847e5e11d938f8d35c3c2785b84d6ce51
# AUTONOMOUS_TELEMETRY_CHECKSUM[2509]: 456f1bd591c3ef1181b841e31f060b5c91a501e33d38b090c94cfd4b62cab38b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2510]: faa893506e23725412440281573aa9791926d2b3ca4d1fe088de00da696e2df5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2511]: eedd3e3b3829896b2f075049be1003e65185ef5081c47d6190fdad1a5a608ad8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2512]: 06d2a6ee23b7cb23eeea8e664d1bd945cbab4c38bc08d35a2cf33e0f3020e206
# AUTONOMOUS_TELEMETRY_CHECKSUM[2513]: 5bcfdf31895fbce9c3ac851d5741326d674c3efea732b74ab252174d703f8c3d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2514]: 23dca4de3a91383623d097f87244b4f94ab81eea6c0691851c32e2759b246747
# AUTONOMOUS_TELEMETRY_CHECKSUM[2515]: 882e1d779e99ccac010e9569e34e668fdc99a3a30aa175010281d7d65922762f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2516]: 87862c9f5ab22bc214ebc23ec6f5d24e1e8fbbf765117b43fc511c9a528c09aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[2517]: aa146bba50b4c0d76f050356035b392239fe63f69308f09d98b29168da581d97
# AUTONOMOUS_TELEMETRY_CHECKSUM[2518]: 6abc55c30638b4481001293a7ac60684494e642b72c5940c37d867ede56ae2dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2519]: 22dadc3221584ff834c108dba1bf4e6daba73fe358ee42f3c9b2225207f31196
# AUTONOMOUS_TELEMETRY_CHECKSUM[2520]: 3fd7254e148f5d7c944f8614f590d62498a63c74dee46db44b59efe3347686f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2521]: 3f8adb23de733354170f01596095ad59e2e55f6cf6f0b0fcd4a9a626860d5462
# AUTONOMOUS_TELEMETRY_CHECKSUM[2522]: cce4a7578f1f22085ced591860604785120cbe89d9f9a765604a12f56be6a681
# AUTONOMOUS_TELEMETRY_CHECKSUM[2523]: 246c170b22ce53a6889c010003c2412c7569979497fcfe85a1267c49fa2eb822
# AUTONOMOUS_TELEMETRY_CHECKSUM[2524]: 17b888949afbea1d35e2039e78ccec6ff57f226c8b1d6f50b015727037f58722
# AUTONOMOUS_TELEMETRY_CHECKSUM[2525]: 82dbdb379c56082ea4724035bcd8b84418df6fd792ec1eaae0d236c38be6c12b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2526]: 72eeb0ce060558b49e6751c23d15c965f474f47631bf71c3392ba11c4cec22cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2527]: 3de7729e8b8bbf0eadf87ee58fa54f2a6c705e2aa54be129af94373009f3b93e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2528]: 914fffcbc93c0e0271044994cf4986bdd626bb29adfe60a25cb5357aa0440ec6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2529]: 1f14d0dbc87820ae735247c454b9c20b4e56fbf914faecd63d2f639d6dbd318d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2530]: 0d2cbf116c49fb4c02934719581556963fab7b99f3b4d8d3b5559e71be9ea682
# AUTONOMOUS_TELEMETRY_CHECKSUM[2531]: bdabee1d6fd44352e108d7498e13722bab649c02c6a1b7d712d9c7cf292f806c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2532]: 8f0c09f7a7a0eeecb14350c5f684591ad3d9f04e9153012599b897f40326d9b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2533]: 402a806e4cf78042f28eaa6a11d45cf6a162835b467d62e9c92928c53ad71ca1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2534]: 7d72f9bdd4f3ebdfcfbab61d6f99b4c7a652c79f99e16153bcec800185f636a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2535]: 65d274253b1ff8d52e99d39fd0fea292104116abcaff2889abba98b367ff620c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2536]: 47f5c9d389b51d0c3debcb649e59b71c70e06d6600a70473972b0750711e33dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2537]: 8773a29566228593a18a0cf600fcbdb959da56aeadcc84080167048f0bae4e45
# AUTONOMOUS_TELEMETRY_CHECKSUM[2538]: 921cdde303343835cbc3fdf1cd29d83b44d6d43e5b57c55b9ef2649c82d58951
# AUTONOMOUS_TELEMETRY_CHECKSUM[2539]: 00f91c0e63b2b976e7c720509ec7c1550215fb3927753b11ac0111962ce68843
# AUTONOMOUS_TELEMETRY_CHECKSUM[2540]: 4c46ae0949c3bf298e94064324f67d9def1c6d081f55b534094157fd13ede3f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2541]: 19a8426611a7c0f9fda07d957c31fdeefbbf08677103600355c96be867eb6449
# AUTONOMOUS_TELEMETRY_CHECKSUM[2542]: b3cad2c8b5fe59b15d1fbd48bfc5d7e1ef5114c283dbf50111e7f7bc907dde6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2543]: 6fc028d7f8da24d1fa2eeead6baa59144df27e4a65e44678d0f6a16c1d6bc336
# AUTONOMOUS_TELEMETRY_CHECKSUM[2544]: f4f22368cc65d7c337c61046e41adf1c6ee02e3bfd55f7171923a123b7c43306
# AUTONOMOUS_TELEMETRY_CHECKSUM[2545]: 2f261ad5662941d1ca4b19e9a85043b8c44c4ad8a846c847314c21854c769dca
# AUTONOMOUS_TELEMETRY_CHECKSUM[2546]: bf6f5e5a17e76d9c934136edc6a77a51e4d1c896b3d135300ec7cccecd221c83
# AUTONOMOUS_TELEMETRY_CHECKSUM[2547]: cf242890db57b879d1b1c309f5afebe83c7204805726f50565c7a07a56ce7e9a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2548]: 2e23d1ef2d413349ce670d2471d414b489305bbc7d5f91e5986e9430fe5a579c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2549]: e2d537f268e2d57474c025a348d7bf8f949aa0541b83062ce152f12bcf7193ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[2550]: 99c06f36cdfbb89c227177078a7007037a56c3fc6dd10b8b9491485c5f7c4335
# AUTONOMOUS_TELEMETRY_CHECKSUM[2551]: e8811788a280792576c591e9e96be5e86474a4810ff19e94e1b73fc39aef2558
# AUTONOMOUS_TELEMETRY_CHECKSUM[2552]: 36b8518b3f09ab71de72ac5ebcdf9878d531875d9c57802e9c4247f349c0d484
# AUTONOMOUS_TELEMETRY_CHECKSUM[2553]: ef37299e4dfe9351dc2314371120358626d45957d4558178356b87a6507d1e5b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2554]: ab187bef9695bb59bac2ccc102fe31a006f1d70934984ef6751517f89a78f162
# AUTONOMOUS_TELEMETRY_CHECKSUM[2555]: b099118507db2baba75eba6c6dbc5c5d0b1e932fe6654b454ae14a1a7e155540
# AUTONOMOUS_TELEMETRY_CHECKSUM[2556]: 56f08e31aaa61a26980662cf5d951d0a3dc12abb34864c9df9965b0a48f46500
# AUTONOMOUS_TELEMETRY_CHECKSUM[2557]: 9ffe88a78c33f3b99668b77a4047302d7e9e40fa02ad05c5e0fb8bea78793ff1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2558]: b0049312c26fd3fb2866b375c5555a0dbeb62f9c333baef6f554ddf97ab0e0bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2559]: 210aa64a94b2b6e1efab9506e49c4c7122ac03ff459949370ac5242171f65db1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2560]: 381fc12e5e60db52c783d7c5e5b449590db511e348ba3ead11f0d8849366c3e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2561]: 623e4a030d6b30d57f9f06f90311aeb86aca34ff48995c14fae191b1bf68b64b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2562]: dbc3e57eb65082e47023f4930b865eeb121ed54c36069bdf2688beb1dc5995fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2563]: 06fa0a4ccdfaba23775beeb259084dfe50216a89fdccba4b5837cf105d2df22b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2564]: e54c31b091fb94fc7e7b05df5bac23703395b27e954182cc501e3a70b36035b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2565]: 173ce5106f6dbd7bf745f49aa63c83ca12d140b06acc6b8683aca093e1cedade
# AUTONOMOUS_TELEMETRY_CHECKSUM[2566]: bbb8a3774a6735b59279d86a655ae996b6a90883cca75e0b25d69de60d85df51
# AUTONOMOUS_TELEMETRY_CHECKSUM[2567]: b55d3ce279a343c7810ee1385cad5daf614ddf507e7e187677906bba17e4dad6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2568]: 3bf61ad9818e6c56603b681bf13bf5166a57851a2a6926ae88d67305e966836a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2569]: f9d759f6bda829e24cb7862b69bd379e95df2326eb0656fcde3723df1c53863b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2570]: 1ab56359e0f44e998ae2d40029f0afde51c6aaaa7f9eae03aeed6d60399acc0f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2571]: 306048425c3c901b35e0fbd84ff9c18985d5c0b81f3695ab6d826a1a7dc9afa8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2572]: 9cef6aadf9689bf70aa966870e5b96f27a5e8aee093fd9b61377811f1512c5e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2573]: c849717c04bbfa24c2721f7b175dfecd20f5bb904a91655230499f64ef1c9445
# AUTONOMOUS_TELEMETRY_CHECKSUM[2574]: 2f995d4cd8f824388a8e5ad897b2c766497eeb896858d7d7c179ba15bcd3c0bc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2575]: 30edd8026d1b54bdc0665c7c7cc9d16bb90c49eda061ac7838ba9c0802cee395
# AUTONOMOUS_TELEMETRY_CHECKSUM[2576]: c91916ac5ce0bc2a89e652d0713d89d26ff261460e6dae837bbcd0e6af8a5bb5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2577]: 0a3d2dec4848771133c46979f70ea47d1d416f7f7c4f68973d0309b2a6ad3924
# AUTONOMOUS_TELEMETRY_CHECKSUM[2578]: fcf490084725bea73a3e1b22c0ad9722e0fd52c0eec01dacd0c1719175a3a991
# AUTONOMOUS_TELEMETRY_CHECKSUM[2579]: c58020e0219a2a7af30c42ee65de1faa878bfc138cb339455caedba11d24eeed
# AUTONOMOUS_TELEMETRY_CHECKSUM[2580]: 07ebf556a33b4d1fa0688f4c9f35b54d64730cebddf06c3f3c547337e2aa0dbd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2581]: 21c092b65c2fb4ef05c9b5250bf31fbd9cef04770d015b6ce120bf39daf0b6c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2582]: 852555ae3c8f8043cbc2e27640fc362e49cbaa660b3447af556c0bf59f20bf3a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2583]: 33e47870372f89103195bb30bde061e95309573650c735678c21a2444290166f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2584]: 839ee8965123f144c0332fdf282c9d4333331f83fbd19d9a0e1923db60a74eb3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2585]: 97529113b9746985f3e9d17351f613daf0c94d06df5ddcf4bb5e4bdd8895d938
# AUTONOMOUS_TELEMETRY_CHECKSUM[2586]: 599b5767d3bee105915f09d5523ec0eec917de1082106ff1f6cbd77fd84ecf80
# AUTONOMOUS_TELEMETRY_CHECKSUM[2587]: f2b41cff496d3e3a020f2ce57fa0065c472bc55861825b6d6f4b461da9c18748
# AUTONOMOUS_TELEMETRY_CHECKSUM[2588]: 31f956b01c000666adfe6c528ed33b7078d257cfcb5ac6bce7b1f6433135eb58
# AUTONOMOUS_TELEMETRY_CHECKSUM[2589]: d56b5505da73bd1143535cf0c341bab051bce83c4c982f6a1b8b2b5d2f674947
# AUTONOMOUS_TELEMETRY_CHECKSUM[2590]: 7104ec1514100659640cde5d27e81610b8553783fa7654ddddcd3162c7da6756
# AUTONOMOUS_TELEMETRY_CHECKSUM[2591]: 864e58c392640cbd135eaf36cdd02b443ad39c98bc9f12c87e0678549146fcae
# AUTONOMOUS_TELEMETRY_CHECKSUM[2592]: ab142eb4bd34ac57d2fea3036b1e146e3ab9d25474f7511e6c74f0291c74f2aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[2593]: 5c47dd08c0c8d212e6645d58436a1632561100d1441eee4d47d27f4e14c9ccdb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2594]: c53a0a6bd8eb0db1e738b1058f5b22f6147aff15713cb12470aefce3ab268246
# AUTONOMOUS_TELEMETRY_CHECKSUM[2595]: 75b159e0906f2ce80806ed3381cf3ac45ff96ffd98199801bb1735a63b35fdc1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2596]: 0521c40038e0a41b4754cdd4cf39734f6ca1ad99b43e77e3a8baa32add71aa5b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2597]: 835a1af639a4628b3578223e3386c3f84ecb46a5808b177ec8778ab64652a606
# AUTONOMOUS_TELEMETRY_CHECKSUM[2598]: d91f562131db479b31e67f27a7a8e650aba6b0f37f88911e9e2724041811acf3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2599]: d2a3bf841c5494358e04f12baab2c749b2188715f5bcf28b1a023b1508320c9f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2600]: caa7079958d7696e3b00d97043b67a04151d60992a91d08e69c6483862b5edc7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2601]: 98d727239e8a7879d557e8fa884bad42b6f89a9f13c1f925e51160dd5a5b33da
# AUTONOMOUS_TELEMETRY_CHECKSUM[2602]: 1efb30463f179a6f4d63b3d6b3a686edd5106c930abcc75d17b8f5a686ea3688
# AUTONOMOUS_TELEMETRY_CHECKSUM[2603]: 11fb07bbeae7edcb7ed7b84fccd6bf3f5dbaa963e955ad4475f8a29b6fc32b67
# AUTONOMOUS_TELEMETRY_CHECKSUM[2604]: 805d20be325a7957830af45c02252965331e2f6fbf73a03edc2765324a71e8dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2605]: 697cbb71c01ff2c44aefee20aeb982e422e551403b9efdba789f6d3b46f23df1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2606]: 5fc7506091fbfd6aa24a69621e62ff0b7a13fd01a8e381f8154f11046cb68e21
# AUTONOMOUS_TELEMETRY_CHECKSUM[2607]: 19e7b61644f0a6eba2987c016c78506b6debe826f00d7ea9b485f9f905be19f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2608]: c97ccddffb2a7c13539bedb8483dab2e9102acfdc1dd78bc21ac1e76aaf4bb19
# AUTONOMOUS_TELEMETRY_CHECKSUM[2609]: 5d75ea08495490b5674ea282440b1a08014f0cd3b18a6284bf866e8f4ee2189b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2610]: 20ff2c3f9060470c1a67717199b556aca4ed423b8fcfe32d34e1bc9ba5556932
# AUTONOMOUS_TELEMETRY_CHECKSUM[2611]: 7e2e7c9f6913dc933d936cb4709a9aafbeaa40018eeb8758c29733d31b5c89a5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2612]: 75714f191a0ad86f48f67d09693849ca4c8cf922136300b5bfcd8fcc7bca8895
# AUTONOMOUS_TELEMETRY_CHECKSUM[2613]: 0118dc4e05325fec601499aeab6009fe961807166714d4d0ddb356041022b6ee
# AUTONOMOUS_TELEMETRY_CHECKSUM[2614]: 47046816f62bdfae8c5f82d9c0fb385ab59e6f037b4f113b2765a8aabeff2d37
# AUTONOMOUS_TELEMETRY_CHECKSUM[2615]: 6a15d1804b1c210b8db798ac301aaa5e24428954e0ff894204dd01ddfc00aafd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2616]: 4826574534501baa55e07330440045918845f0fa5d6d2049436a1c68ba5a1f18
# AUTONOMOUS_TELEMETRY_CHECKSUM[2617]: 5380036569f94a0a62ea95bb1a4607dce26b934261f3de31afabc33108e2da7b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2618]: 2f8a342297d35e221d5270d0b9c90e4dfbab1a834a3ef6650d6d77bcdfabd98c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2619]: 1eb021e2f883935ebed335e3da9b60691ccc73667ac7b3d4bb65c382471378f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[2620]: 374ff603bda68c9a88c7188f5450851bb41219841349fe84784fe891b15bef1e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2621]: fb12a786ee91a15ec5d97e8ac0ae12e4fd919ece911bfbdd1b37120084d712a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2622]: 9a4ffba6a86cc48dfb62119f15ef9fe77db9255d1d50b29e32da27ae5aa67d10
# AUTONOMOUS_TELEMETRY_CHECKSUM[2623]: e8ad6806dbdb6d74ddab87c0f695d4fc151d4abe14e4e7b0e5f9ca4570154e7e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2624]: 39a3edc973c83d4681620b3c6f9d12d2acadc7dd4fca0206d5b6ef72efa92444
# AUTONOMOUS_TELEMETRY_CHECKSUM[2625]: c12c6cf9e8e64515106b66a42f8d6680042cce9526c127815399f501a40355d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2626]: 035d25f503fab53d992e455a817be4ff77430ee6055b16b758027713c72c4cf1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2627]: a5cc6c73a8e9efbf2ae87cbe835761f01b3447370eee45d106437fe02692f2e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2628]: bef7e29542479f89d4407bd3ef502ec9303385b4605a52ea5e821fc78c76be91
# AUTONOMOUS_TELEMETRY_CHECKSUM[2629]: a761bb5a6517f668508246bbb15cc5528cbda8bffe626f54b06ead3e8b4a7bdb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2630]: 4746f718c581f3f56544c7ac871b1ea54cdca3c1d7c1cfceee7d855fa0ea041b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2631]: c90c7c0ac21ab7a8335d4ed8eaee4a6acb4a85ab466a913f74571c9ef3d300f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2632]: ca80e74dda575265a0b89155f4a1b561279f1deaa3ec8460e13c7556b0d507dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2633]: daba65820b3dc8c9b293cd75b73150dcc44755363b05b42c96a3da292409652b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2634]: ce7a710a970e2a275f3e797a89cbd9c5d8502dccfa6443c7a2168c436f7f56c5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2635]: 242686c8d5f88e3ffc4081bef7b467ff56b0c27fa49ef6b7eec393c5e77ba07c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2636]: 58bc77908bf1e7e9ce6529f2de19686002e30016540222c6e73907860e1bc290
# AUTONOMOUS_TELEMETRY_CHECKSUM[2637]: ea5d63a7201a69cd6a295660d661f4e3bb4a99a1cee81ef8c6e22fdf1897bb0f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2638]: 587b5315dbf37c2faea91abcd757f82d37916f7f3b3f757e9228c39f29911ace
# AUTONOMOUS_TELEMETRY_CHECKSUM[2639]: c39c7f63ed3d5b775649f6eedc8d8c4a8ba2b4e589d45b352a53126bcd3a86e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2640]: 152b9049dbf435259b886a9ecd2a5784c2dcca4db5acb18685be0957c72ce168
# AUTONOMOUS_TELEMETRY_CHECKSUM[2641]: f815f55e393ee88a1cf9bce4808fad105d7d5fb83b82e12e4044ce8f5718ce85
# AUTONOMOUS_TELEMETRY_CHECKSUM[2642]: 24705193cfab0375b3b37af505494e3adc9e2844732a3e279c7dc795b7a45b06
# AUTONOMOUS_TELEMETRY_CHECKSUM[2643]: 525df8a782b92f29cd91c8f2097dfa3a451b0f810b7c826e80437bd7399585bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2644]: 750c7bd6af9cac4423b4df4f2fa6cee067732e10ecfa9b15c3127a91ee105f4b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2645]: 77f375b287a32275dffdc3d4dadaf69a6a914ce6d8eb4e4353fe502e66a08027
# AUTONOMOUS_TELEMETRY_CHECKSUM[2646]: a3509f20d4306ae8c91e130200f182cfa4a648ed31ec9ef3cca558a805d91107
# AUTONOMOUS_TELEMETRY_CHECKSUM[2647]: c068f8debe536139ec2f83ace3ba3167dd84ced96c9003c97b809ea55b4786c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2648]: 01288d0a5d596408203fa6e1c2dd1d5a94ee42b0edfe52c1524058e07bc6b10b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2649]: d288b00704863453a49ce88e27d9f2dded1d01deac6f7d330208128db4931116
# AUTONOMOUS_TELEMETRY_CHECKSUM[2650]: d4174cafc6d190deed8c720b807f8aab2c27ac3a2e773b3db18269cd028ff887
# AUTONOMOUS_TELEMETRY_CHECKSUM[2651]: 5712ce06c98e39a907ec59457b90ebe6e303676e523e16b4fa9bfac881892d0c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2652]: 9e01d6a40996d189d6aefc52b61ee8b07364b6e12e6d7186e41a9b36a92fb205
# AUTONOMOUS_TELEMETRY_CHECKSUM[2653]: 45d4918e2c4ed05c27f8e60b74ceff484525c19b960998c514afcc81200470fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[2654]: 6dfb1b6bf9ab721f56fd213a52830021ec45ae159f4a4dcee8552f2d69cf6a23
# AUTONOMOUS_TELEMETRY_CHECKSUM[2655]: fd1aa74c17fa7fa3d2eff11fb3f2b4821c7bdb0d244aa1ee2e568439b203d02c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2656]: 55e4af0e1111b39e4047f4054d25d6e85ef02cb439511a2e38ab28985b3b6892
# AUTONOMOUS_TELEMETRY_CHECKSUM[2657]: cc0cb26d1e8dea925bc136e65bd040b94b9aad8f84c8dd8032b85fa09040d69e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2658]: 81173d75d1002d13280e3ee3dd6448a79a8a3a80aeacb693f8a3d97e64c8f049
# AUTONOMOUS_TELEMETRY_CHECKSUM[2659]: 4a375ca37b4fe98d709e6a24b6f15ffb2a52ffbf1bc70d31a60169a1e6575b84
# AUTONOMOUS_TELEMETRY_CHECKSUM[2660]: 7ac5e757dcf5d24e1d45e2fdc84a3aa3ab0f8ad00020cd7a6c0d755264656b8c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2661]: 010435902b3792bdb14995821eed6b75100b186597544672984fef58b7ac17c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2662]: 81aa258e685c8ae1f1ebc0c9f702c2fc84fc9e5ba571c486e1baca6c02f3eb64
# AUTONOMOUS_TELEMETRY_CHECKSUM[2663]: e3dd154d9f90deaac95bd629f3e55bb0d58ba067198a534828c54c9b1491b12f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2664]: c8e58da22f667d739e9dba484bd4d1636a4734edfde089bf8e8321804892e899
# AUTONOMOUS_TELEMETRY_CHECKSUM[2665]: 33be6a85cbafecb0e9d16747d5223308d88f6f959feeae2c571eca41cb146ae8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2666]: d577361f23c41eb40d62a8fd5c16325f949c4a4f72e06d92633099df2e68b139
# AUTONOMOUS_TELEMETRY_CHECKSUM[2667]: 4e9d1f3b37097a7d7dffd920daeff211f3fe085990a4cb721b91b22f6ac2250e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2668]: 81f8e3b27160c39dc90eb52a771c983c415846b7afd759864dad24605a79ad6c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2669]: 97ff91e2a93c0ac4ea851089b5cddf95235fa68c2f0107ff5ecd33bbcbd1f837
# AUTONOMOUS_TELEMETRY_CHECKSUM[2670]: 3620a74b72f1b9c1e47f413ab96652af26fad2d9d6ca0fd6defd974ce2145de8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2671]: 990fa7939e968223d7214de909348d9ec80a18f44394f586cf940325c395d5ee
# AUTONOMOUS_TELEMETRY_CHECKSUM[2672]: 6ea20ea46b1ae8a4881cc57affbc59423510fcb4e1ad972df116ef66b1213d62
# AUTONOMOUS_TELEMETRY_CHECKSUM[2673]: 46f22195012dfe31732851269ce57c1d88b3be8964b270c5e5149263e6d755d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2674]: 8677891f0df7e7c1a4f21629c7cc584872e333b211ccb8305f07574176c1b688
# AUTONOMOUS_TELEMETRY_CHECKSUM[2675]: f44ef70fdc83a1bce5b322e5c3b0d35fede50f6bf1c6f1abf1c61550a2eb54ff
# AUTONOMOUS_TELEMETRY_CHECKSUM[2676]: 3d1a66ccb0ed06b6945df1b153170605cf261265425d9b35b32bd261242e56f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2677]: eaf1b7a78b0b889ab7d9026e58e9b96f9ba27761bada3cffba97cf002cb80a1d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2678]: ef26f7d1ebed3ac211c57c326ddebaea7de7a8ded8157ec7a78309a06c413637
# AUTONOMOUS_TELEMETRY_CHECKSUM[2679]: a904c4a00b198722cba879dd485a501e74853344e654c795bb6713813423f01b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2680]: b2c9c2e241afe67aab2c4536a1f7a64d1c4fec8e3cb610df4ac2bd60efa01995
# AUTONOMOUS_TELEMETRY_CHECKSUM[2681]: ab004f6734dfc71b31a10c16747f21700ff802da5f019a59fdde9b33c3713e87
# AUTONOMOUS_TELEMETRY_CHECKSUM[2682]: 34cef7ef918a2616eaa9fc5f129186ee45269c44b41d0e05b136bbd232daad87
# AUTONOMOUS_TELEMETRY_CHECKSUM[2683]: 12f50e28b26087e6f3a3ba25707961f3e0bd3c10e7fa81373b4ee62a05e64e12
# AUTONOMOUS_TELEMETRY_CHECKSUM[2684]: 053bfb5b6e3674bd4fb3c30aaa2e82f762a3fcfd53b09d8021d671d16254b2fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[2685]: 5d88c6edfdbac6c84b486f555646b7ea7063095aee32a501e18033d716ee0242
# AUTONOMOUS_TELEMETRY_CHECKSUM[2686]: 4ac7059f9ae80e9a5f85661b866aa6bcfcdf3aab9f46e857aac02131c5d7865a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2687]: 9b3fb28ba2f43fe16cd2ed46d6eb8ebead63dde83803153958a4f01f71e96324
# AUTONOMOUS_TELEMETRY_CHECKSUM[2688]: 78800388537e006d40e9562e453e33da8d7ba08f460cc0b86e151b08f51d4d16
# AUTONOMOUS_TELEMETRY_CHECKSUM[2689]: 91f38d78742d9a1df0139709572fdffa610f425d9947e3c6e255a7391fdd9245
# AUTONOMOUS_TELEMETRY_CHECKSUM[2690]: 1377a4e9fef8c18a2a39b1e5f85558ca2b461740584b1626ffbcc9f47a8d22d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2691]: c93de8ec5e85a10676ef9a810db9cc2c5514bd9b2334a870290b9d0d184fd3df
# AUTONOMOUS_TELEMETRY_CHECKSUM[2692]: 2d031a67f4602758ba9775b86ea464e45e655be4fe2f5f2952623f742e709911
# AUTONOMOUS_TELEMETRY_CHECKSUM[2693]: de420b8007c0ef22ab2322f2fa3979819ba98b207b18b545056b51da4007752c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2694]: f35ecc380f0840c9579b0107262c674d8d72ef3c46d5b3173c7b61e31e277be0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2695]: 36ed2e0f4b39f50703ad1592544a7e9950bf7842c53f89c24d2397e262a6ff62
# AUTONOMOUS_TELEMETRY_CHECKSUM[2696]: 2bf5dd6fe7e28e2021877176383f9518359fdd5cd8a3e7b2a6c8aea597da868f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2697]: fa773cb035be80ad72b4d6d7f8bf84e911ce5760def9e09722c66e2ac680d341
# AUTONOMOUS_TELEMETRY_CHECKSUM[2698]: 051e0fc2f42634e09f75ea525bb9aeed8c40a7294d00a95906a2410ab6ce6c0e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2699]: cb2cf75942655a73f9bc0b596ecf7732d31eb512767822dbec8ed588a8c1c6ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[2700]: 0782e2b37217c7107cbe3045993bea7e82535a4522f004b42b83705f986b6f82
# AUTONOMOUS_TELEMETRY_CHECKSUM[2701]: 2984d7d9f0d313123bcb8de3a956aed24d61092ca5ed2d304e26237533d84334
# AUTONOMOUS_TELEMETRY_CHECKSUM[2702]: 45cb5885a49ef3360787e1a208dd892822f81526bb194c198b9a28db28a6dc0c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2703]: c2ae07d0197473e2290e8542e58f4d4d7246fc2d4f602fdae2e8178dd8b0c7f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2704]: 967fe512776ad669508158fa7194129e2aec3f75c93cb7c0d821db205001e4d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2705]: 1e826b411c30988c895b7ee78feb5490bbe34a517ffcabb5473e0471a0024c80
# AUTONOMOUS_TELEMETRY_CHECKSUM[2706]: 696df0d028310619fc1c1578812f197349ee64fb2ab6d908c39cd3bf587fc31f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2707]: c99e7cfbbd452d1a4c85e8a75e0607b37f4a271d1943152333f3845507f55780
# AUTONOMOUS_TELEMETRY_CHECKSUM[2708]: 4c6b515646157af546d0281e48db615b409a98d9bee7aec91d6acce377d63944
# AUTONOMOUS_TELEMETRY_CHECKSUM[2709]: 7bfd89ca6457d5988a0f8563935daa99d8247dd711ebbf019167e4d70efca833
# AUTONOMOUS_TELEMETRY_CHECKSUM[2710]: 70e55d09d6e4a2552f1fcc113423cc6c27024fc68fa36a22edf134dbe0de31b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2711]: 1d1e9da9170b0ee892b147591dbdc76cd9086e75b4d4b73578ab9b4dbdb2673c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2712]: 32c77a178964ae6117ad761e38d5a4203f7f303a262172b3ca5ebf700b5da16c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2713]: 693d55e04f8aac3ccc2c86f9c1e5325b1ea00a66fa2b149d2347c34b3bedd9e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2714]: d9480c8731a004c259ae7ae6c3163472a43c46d0a2ad9eb7ceeda47e946ec5fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[2715]: f391408d60e0639eb307b5e00675228395bc3654a1863c55837ee2c18d3b835f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2716]: c5fa2f367e6793b507f821745ac6e1c3eea25c9be0a4c743c236c5033d7578cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2717]: 9b542cfc3ec898c71b3cb455b84918f18559a4819410fa67d02faa7eda08e977
# AUTONOMOUS_TELEMETRY_CHECKSUM[2718]: d1827c7fe0b2a014c4d7766ebd557c8797770b08d9bf373620da28707aae7669
# AUTONOMOUS_TELEMETRY_CHECKSUM[2719]: 5a14c69d9bbd36df5993eefcafeab86a8621b7f0bbeab5d762cff5be44fe1c78
# AUTONOMOUS_TELEMETRY_CHECKSUM[2720]: fa84102c3fd877370a34fc0ce54e242b53bdf074df9aa3b4c5242519a83e22a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2721]: 89e0ec75985199e76636b771a51d20efe11bd3e2be8043ef240ccf1249b378aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[2722]: 6038362f1c8c2973abe42f33d54d3174aa1bd6180568480dd4c2d533d6325c91
# AUTONOMOUS_TELEMETRY_CHECKSUM[2723]: 524fff64c9a806a3ad16b3177d4961a235c1059446337223e35e6802d73683b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2724]: b46adf11368f5e9555251a5d6e5a4a916162b3fb7eed3309a0f34c9705bce118
# AUTONOMOUS_TELEMETRY_CHECKSUM[2725]: fc5ca98d480bd58035511c7a181ba35f3bd007f9e23fafe556e34f9001301e03
# AUTONOMOUS_TELEMETRY_CHECKSUM[2726]: 87cd719c014041229899f47b5389a323e59a29030b0311aa99ff35d479ce6c47
# AUTONOMOUS_TELEMETRY_CHECKSUM[2727]: 21b518e555569a648e10137c7c44cd8993d8329c24fcd0fdf1b4dca2fa501a82
# AUTONOMOUS_TELEMETRY_CHECKSUM[2728]: a617b47b4390528bfdcc16600ef01d1094cc409d93ad408c1c3c760e124079cf
# AUTONOMOUS_TELEMETRY_CHECKSUM[2729]: 2cf01c36222b69464d1f70b8f4f9c897a3222f20d7351deb27581ead6eee5f09
# AUTONOMOUS_TELEMETRY_CHECKSUM[2730]: 6a6d630a1c74ede861eb61daa563c02ff967abec08e40fdbd9cbbf5a6992ccb8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2731]: e9eefe6e29ebfaa38042499af0b648e0be4c1b7d219c6acf2235dbbc81adcd38
# AUTONOMOUS_TELEMETRY_CHECKSUM[2732]: 6fdc2b16851b70452301c789972a02dd4e4c62374df01bef57a3d77d34ac169e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2733]: e8985db807d358096fdaf264571dd435d9224bc167e11655b007af1131468e24
# AUTONOMOUS_TELEMETRY_CHECKSUM[2734]: 9e7e261ef8b13cd0aa711a01ce46b992aed39277acddccb15726622d8529b922
# AUTONOMOUS_TELEMETRY_CHECKSUM[2735]: 1584a8f2bf94fd2a521f10a2bc332857c5286ea75c66ae61624bd64344918c29
# AUTONOMOUS_TELEMETRY_CHECKSUM[2736]: 71f1a437bca109cec8d8852c3f138a291f74d94a1035abf01711ed0a0cc0f73f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2737]: 6b6500dcffc394a4134d31c276d641875aac440a7ccdbc6324d25827db8ff328
# AUTONOMOUS_TELEMETRY_CHECKSUM[2738]: 8c0f6a8c67d9d66a8728270a1be706b7d2ea0f976ae661f3a4793927f79ad131
# AUTONOMOUS_TELEMETRY_CHECKSUM[2739]: 6f864a52243de48e38863471a25bb2280840bfddf7112106761c08f5de32124b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2740]: e3760f7459c77ac64010536d4817e23b7c7ce86bb3aaaa0bdcdfba564ee4d3a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2741]: 39df91f86b9cd03b89767adca3c8f1d507a90d2a1bd359f9a101a1f7ed844dc0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2742]: 11517aeeafe7b38a6313b76a12b5ef07cd375d211fc08d5dd157d8dc7fa614d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2743]: 2cb8bd2307b3ad0f8100e5327e92409da07e5401d4be381a9ef21eb685d841b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2744]: 5bd762e329f8e52e1d76a3a7c93e2edac81e236b61e127dd4202d01f714f487e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2745]: 85af031ede612b2f64fdca3022461d6d3ded62931cbb1b928dc3e03517c74ec3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2746]: 3d61d91c6d9837e4acbd36314e4bb2f1dfdcb1772cc848085feb1e8568639171
# AUTONOMOUS_TELEMETRY_CHECKSUM[2747]: 861b68e65874c2375aefbc5cf80e0c0bfd55824f6dfc69cc7f3283969baa9432
# AUTONOMOUS_TELEMETRY_CHECKSUM[2748]: 7b82bc771c1483d8d270aaeeb542cbc330b791cec0ea7c6c504106efbdf21310
# AUTONOMOUS_TELEMETRY_CHECKSUM[2749]: cd941c283004973bddcbf465da4c0bc65de8b8563011582fd1451256580b06c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2750]: 8d12d4c54be4d57cb13bb15e4014dc316879b12b86926c69140698e5132b3de0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2751]: 24a78457a382bc585e235eb7156fa4a0fdeb9452561271079324424e6ea88feb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2752]: fbfb57490d69316d9c77ac7fe309e493bef7d0132eb727eebd4206b9ba2fe3c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2753]: 295a347bb0a0eed4dd49854deb921e976943022165bc6a362288748d86072717
# AUTONOMOUS_TELEMETRY_CHECKSUM[2754]: d2c9ad2bfab6ce3b772be8f93761dda0222d4562c204e6a36953b23fea4c12f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2755]: ec344e7d19a28efc1e95fd0757e4d8428083bcff409c8cf4b4be870cbe6a3ce8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2756]: 449e8d599004192dfc711c63b5c0de3e125d9ac4da7a639087057a980a411a67
# AUTONOMOUS_TELEMETRY_CHECKSUM[2757]: 36b51e51d8c6d38b4cabbe445ed7058b04ff24735887ca4b651ca4aa3e6238b9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2758]: 8ea1217d4d9b9ddfab0d3550ef9516e768c77486758f6fb24e904f6db62d1e47
# AUTONOMOUS_TELEMETRY_CHECKSUM[2759]: 3e8353ed26e9fd4846f634bd3ec3933ffcd230a2f9ad6753609a8ee6f286bc50
# AUTONOMOUS_TELEMETRY_CHECKSUM[2760]: 4499c63500f04c9b68a2f0567aa9f163eb3a2dc5054bd8999f014149c3eb488a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2761]: 73f8ab038ed0804de4673db604d5c6ed34b95f5a64039d68ab7be754514363db
# AUTONOMOUS_TELEMETRY_CHECKSUM[2762]: affcc268f498cea80af259d1faebf5540f52876303d46fe7ebe8868fb56fffe3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2763]: 043688e5627a681f71854693c5168092968fb8f77484211a029c118de02e1831
# AUTONOMOUS_TELEMETRY_CHECKSUM[2764]: 076149e78fcddcf97734d0967de2229a0cf2fd784f05d77ba81989125e8b48ca
# AUTONOMOUS_TELEMETRY_CHECKSUM[2765]: c6d742c727373349a3c2768deca05f3c19ddd4d988eb58f468c5db54b1a1ef22
# AUTONOMOUS_TELEMETRY_CHECKSUM[2766]: 6afc748177f117608ed186c66cd0063016df036cb7b4c2cbbb9b0c48e8bba3cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2767]: c60f6fdc325a797fc170c4fa563c81206919ccfdc4207a0a42d6114ac9a0d7e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2768]: c6634a80b202e3c97f8baa4359ae82446baf7f2575a774c60707dc87933906c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2769]: 386593bfe0c145133e3fee5aaf01b242d23ceddf8be1bff8d6292561248ad74e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2770]: 64933a96b2575a2e39432942cec68461f30061b27205a4c87649efdde149116b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2771]: c48e722e03acef8a0ccdd2bc4a09e851a908d0b2fddff0a67338d6b9f1b69b36
# AUTONOMOUS_TELEMETRY_CHECKSUM[2772]: 92968372e6b5c7e28c5f18a1078ca9278759fc16ab5c956deb4866ea84dcf36e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2773]: 744da5518a5954cc76f1f916433944f570c5d535d45a25ed2badff859af99b85
# AUTONOMOUS_TELEMETRY_CHECKSUM[2774]: fb04f8de217e85bbb119bb8993007eb9b6e878c5c3bdbb10a83a85a2ea5651d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2775]: 5eec19bd8e35babb0430054cdbdd3609a2fb3b849a5363d28e499792bb369893
# AUTONOMOUS_TELEMETRY_CHECKSUM[2776]: af1299f602f75939a27c111957c95ae5defc32b6bd771908b5f1c2dc9cdc3c4f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2777]: 4bd0e02e9897ecd614f77b0364a74cb19fe61a332c7b4740f98968924ddd530d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2778]: 2be39544f691bd7f95e66eb5536a8ceeb60ba64a8e45772aa4a710b359881655
# AUTONOMOUS_TELEMETRY_CHECKSUM[2779]: c3ee6fc9dbcb29aea3248a3f40cbdb469fed3147cfac5a646649e64b222d7f58
# AUTONOMOUS_TELEMETRY_CHECKSUM[2780]: 9f5722330272c7e94f7433b8a6222f6b4ffcbf20021b0a3983bc6a344402144b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2781]: 0d791872bff2088c9107cd1be88d0aa47c6ad3294b0a930d996995ccfa57967e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2782]: b25b7a8f40b1ded9c105b9732ff2e39832cb73a0f7e42bdebc18aa4335d2fb70
# AUTONOMOUS_TELEMETRY_CHECKSUM[2783]: 480a20132b3691aabc8e08c85c2e9a1d6c8a4e1cfad44a39d5e8c2dd1c031dce
# AUTONOMOUS_TELEMETRY_CHECKSUM[2784]: 1e0fa787c1753c64691598d634b08c3bbbe26e55d2573f782f36ea2ea0818396
# AUTONOMOUS_TELEMETRY_CHECKSUM[2785]: eb4c17b060a041808b82ff7d66feb3ee19b619e20fc3be9d69897470f3202d12
# AUTONOMOUS_TELEMETRY_CHECKSUM[2786]: ef310db6880e0879b2900724194bc627c3e808071dbecd83df0f9b3fe5faa0f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2787]: 675ed6b4efbe412268cd4f068aaa8ea4350a822b59dd9439f91e27f2d4ae0845
# AUTONOMOUS_TELEMETRY_CHECKSUM[2788]: aaa573632b138d70459dbe44e302acc9acb02a0e8060c6b90996ba880bd64888
# AUTONOMOUS_TELEMETRY_CHECKSUM[2789]: bc1477287379f2701ca1a609320069effd5f92119a4324cd2b2733da2ef3cb04
# AUTONOMOUS_TELEMETRY_CHECKSUM[2790]: 5eceb423ae369ff7f38a90342b4a3e990dd13e21cf79611fac8398087fd2a5fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[2791]: dc9c9b3b129592967400c6c7ba373e88109168e1394a8791aa3bb1d5564e497f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2792]: fd2d5ed281ed1f2aa0cc4016fb0af3dfd3bbda4e523d67f15e5ed9be54e68093
# AUTONOMOUS_TELEMETRY_CHECKSUM[2793]: ef807d685280684ae8f93b97e7e83e85b9db1d23f4098679a6ae584cac685800
# AUTONOMOUS_TELEMETRY_CHECKSUM[2794]: da6238833286b5b1a8307605993e72fb76cac4fe7837e8333678fc7b725fcfa8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2795]: 297514b9e3950634fc8e579ff01e34123666b5f5439d9f5dd9ca0d8601a57c34
# AUTONOMOUS_TELEMETRY_CHECKSUM[2796]: 2ff8fa96669f2f3590352437e9da4e4f370afc72b57712eb5939f1e145caa1ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[2797]: 65d66fa9f29c152455295277b195460fa9cc1eda7237eb24de59bcc1398fec7a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2798]: b02fd625a78f97becd8925b4526e0fb303bba7a8f8ad5f960ec645a0da62f708
# AUTONOMOUS_TELEMETRY_CHECKSUM[2799]: d3e8dfe0c748ff4b1f309ce6e454b50fe4df0a08002c0c2278cd25da37dbf9be
# AUTONOMOUS_TELEMETRY_CHECKSUM[2800]: bc070bb837864cba907c3f50cc56c2d955342d335c840e88d29a0c4c688aeaca
# AUTONOMOUS_TELEMETRY_CHECKSUM[2801]: e91141ba85234a6fed6e8cac1fa4a8e71d7fef459376ebf1d059d5580fc0c46e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2802]: d02cc905cd6b04a7deea02b9b2663352b3ab9150191ff8140ee7122c389c7611
# AUTONOMOUS_TELEMETRY_CHECKSUM[2803]: 389f7d9c10af51e539674acb4ad701cfebfb09b94e3b5382244ce8a72afb150a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2804]: e6ce560322786b6d5e7aeac7c9b5268f10e20fdb6a94f17ac0f53cd137555fc2
# AUTONOMOUS_TELEMETRY_CHECKSUM[2805]: 940e9982911d1773224987165cd12db8b8af2c624c6942b268b715b7af0c4a02
# AUTONOMOUS_TELEMETRY_CHECKSUM[2806]: d6955da04525842c81a23222d1ff161067fdeefe966deb8cada72c3bd2dbb3f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2807]: 3c96a05959df5dd20dec12118374c984b9a3859d0748c029ef3b4b9bfacf5597
# AUTONOMOUS_TELEMETRY_CHECKSUM[2808]: 0aa0ffa4f405ceaa5ded98fa2d8f1644474a2b4e3a2008a5a6336c883e45d120
# AUTONOMOUS_TELEMETRY_CHECKSUM[2809]: ccb5a4755f5582462c142e980ffc61b69880470315ddc3dac304ff300a6ec919
# AUTONOMOUS_TELEMETRY_CHECKSUM[2810]: 665dcd73c2d6641817526c8c7187853de4eae045faff15df744ee8225e965bc1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2811]: 25031b1e9bfcbc61142c0cb495764111b50d07e596747280492b5c47835ac82a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2812]: 390230f80d8ffaea450865427d1eb49c2ef78d1979c669388c27412d088c204a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2813]: e0f5e6a6c5ad3fa6e2088ba7e5cc049e86a4ef53801238994949bd4b02a24517
# AUTONOMOUS_TELEMETRY_CHECKSUM[2814]: 23fdb303eda9ce9de31d8e6c14753944588f058a65b83701b7ce55f8b7a52f58
# AUTONOMOUS_TELEMETRY_CHECKSUM[2815]: 097132a8183eb1af5c7162641b79fb7e06bc59fad68a9f9d240b87ac0cdbfe90
# AUTONOMOUS_TELEMETRY_CHECKSUM[2816]: 30028b9e81c4605f2c0d4fae7d2c19e9be4e5749df7abff102dcb42206dcdae3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2817]: ce983c6831381821677d1e9b500492637b5d60e1e3d8dc955e838968bfe27f39
# AUTONOMOUS_TELEMETRY_CHECKSUM[2818]: 3e991e8324e206fc490590bac1d380f11a378235e2c50c9e62c58dbbc3b4f8a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2819]: cdc8dd8ae94c4238f28a58eb1287f34119a01c3c8751a7ae8c3961330622750b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2820]: 7a1170172c84ac7dd3e648ace62fe5d1e431882108b1e1dfb50499d1eb73ab37
# AUTONOMOUS_TELEMETRY_CHECKSUM[2821]: 6608063b58bc59cd03e1406747ea426febbd878aac7eb431d780528f9719f631
# AUTONOMOUS_TELEMETRY_CHECKSUM[2822]: 7c550d59c2e7861ec5d6dc6651a9c764bed8a745233a9e526d46093684e0fd3a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2823]: 1b4a9187e5df955f955d13bf1b5d21836bf6d30401e1e21073fe61fbaeb38f37
# AUTONOMOUS_TELEMETRY_CHECKSUM[2824]: 11a830e657e66091862d6a72696e4fc7311d6589404c3f0e98bcf2eb6de6f033
# AUTONOMOUS_TELEMETRY_CHECKSUM[2825]: 5e0f27f55ef95347213746a133b2ef81be72a000388791c897147a7238557023
# AUTONOMOUS_TELEMETRY_CHECKSUM[2826]: 041deb7b736cd5905dfe40b9136c7344cee2b919a0e4f37e4528d281a663a25e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2827]: 0b4c01e5a4b20487aa8514e04697b4a05ed0dd0b69518f658903a3b6128d1a89
# AUTONOMOUS_TELEMETRY_CHECKSUM[2828]: a54ae77199432108669615df076a4b7d4466476dccf5b5d5ef969edf527880fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2829]: df8b36eca9e2638725f736e225820a636a088d5f25f93043f4a7f3531a7587ca
# AUTONOMOUS_TELEMETRY_CHECKSUM[2830]: 9aeb047c5a0c82798af6843ed0de3556ba1adc35091c4e699cbe940abd781b2e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2831]: e2c47814d62f89372568f6ade8fa34eae132c4436b63358b947d0b0a05a89927
# AUTONOMOUS_TELEMETRY_CHECKSUM[2832]: 04321154e036b9daa0857cb556f06743121613ec6b965e30e3af0dc96babba7e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2833]: 634725bc4621275d3719c154e64a608ea19686cf45d8f2e86a35c382fb011f7a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2834]: 83ed554a8d265ecd304f511d1257061a9f3b647639a344fe7e9153f091549eeb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2835]: fb0af8b6cda2f68c244db12b871b62f0e8de2c6d8121ada5aa3b23e6fd774a20
# AUTONOMOUS_TELEMETRY_CHECKSUM[2836]: a077285eb4d7a96c176968f8ee19cf5f0552a2f47ac757bd2a4c9c39b6166403
# AUTONOMOUS_TELEMETRY_CHECKSUM[2837]: f020f0cb9f7951c78c06c6d9cf857976a6d253bd40abfb6d7b8cac9ee5865c2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2838]: 935438e6187a9c21fd40b9cb38cbf7b95507abfc58b1e968b138727f012544c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2839]: 0037361a0456e560e17598e651c63d35fa8910525a0172c40a52d0b21c55ef31
# AUTONOMOUS_TELEMETRY_CHECKSUM[2840]: a967a198a02932e1a15ba0e058bb0a48d3c9e4a47dda50e309ec768e2f630562
# AUTONOMOUS_TELEMETRY_CHECKSUM[2841]: b006829a093782fce5ba5a8471b48deeeebf97dd8c26db1ce249a0d33fb9dbba
# AUTONOMOUS_TELEMETRY_CHECKSUM[2842]: 11b4fb3973eeb4ba61a6f8cfc7f63608790219f9de48f2e654b37d06d3a0bf87
# AUTONOMOUS_TELEMETRY_CHECKSUM[2843]: d931c5a82ae6678b2710dade9b6ceedfcf0630e6ba3a15ac5cfb71d8698a767c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2844]: 6e543b150309a2b47cabd1154c41f01349318fdb36ac275e653ab5f368b6f02e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2845]: fafa49295270e557452e40d9c56be8e4af4ba6c00a2e9ffa342d8e49046c2a60
# AUTONOMOUS_TELEMETRY_CHECKSUM[2846]: bb90869d374212146314bd7c2f28e5e557380d1795d0bc0f2f3f194ed59a493d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2847]: 9dd197167b0f5b2b92625a6e9cde73b524e7ab7c27e9d983906f54b3a534d08f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2848]: c327aa63ff765a8889c28332fec1d418c509c763314d2e380f39c0f358d3fb05
# AUTONOMOUS_TELEMETRY_CHECKSUM[2849]: 94637995d84f0fe8dc998502b5f12e88bfd4e1fbabeb05028d042701cfb3d5c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2850]: ce0be4d60c7ae147c40d5657abd3543ca46faccff44b4f9e20941660657b3e39
# AUTONOMOUS_TELEMETRY_CHECKSUM[2851]: 839e33ec9f34554b15ecf58a8b1485ccc6a0e347d5c4bf6cd37dda4488200995
# AUTONOMOUS_TELEMETRY_CHECKSUM[2852]: 8973c6886190a7f7500eba7c558e431978ff16f1f7381de41bc51d48209bd7c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2853]: 7ac8689ea532b2ff0150d62d89ec8495ccef08f44d9cc3814f1594e802a41c94
# AUTONOMOUS_TELEMETRY_CHECKSUM[2854]: f444a238fec5a40361b0947c595247ef71e21473a346d487197247ba493955b3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2855]: ccc99c68e0f8dc2940953889a03c07d27c8193b3f8e8f212164376ee0307a313
# AUTONOMOUS_TELEMETRY_CHECKSUM[2856]: a8260aa5a2c4ac41d0e90a3e5cc02357b8b58801d1df30c9e46f7769c72ce16a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2857]: bb9882f35952ec6aec0c34edd47db47d64ff125098ffd30597942fc0e5a62a46
# AUTONOMOUS_TELEMETRY_CHECKSUM[2858]: 7049bd0987516d8b6fe66832d37fb9926412ad099c0317f09f785352619f5f16
# AUTONOMOUS_TELEMETRY_CHECKSUM[2859]: 7ee0eb5b5211f1c9508e5dfa6ce3f51a2e64d1f0c9c766f2abedc6d002636f7e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2860]: d8f7fcf67452428890aedf36316657ec906c1f32f15a1938aa99f052f5545792
# AUTONOMOUS_TELEMETRY_CHECKSUM[2861]: 0255988deb27eec306c6e743eacf190bb358af42373019d350d76ad869bfc173
# AUTONOMOUS_TELEMETRY_CHECKSUM[2862]: 0a613e140e0963aa6a71da80e3564ac6dc281964af10bc18577a240e3618f82f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2863]: 6403ebc9e073c6e387445f0faae8b7ffb16ca49129051fb5f2c50924a7bbc6b3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2864]: 1ccedb8ad45c5f2d5e9ff537223334cb0499a531b4511951121fddf2b0e79531
# AUTONOMOUS_TELEMETRY_CHECKSUM[2865]: 4ae49842b7ca3755236e814708ebd29388e9a5dea94585e202de89ab0faed153
# AUTONOMOUS_TELEMETRY_CHECKSUM[2866]: f1f10cb472c476ec43a480a9a0ebff7ab09075c859dfe95b5391e347a9a019d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2867]: 6d3d5d6217b61c8c8d7ab3ccb0a3a00028876acc3c6c0df499e56f8e4ee9b7df
# AUTONOMOUS_TELEMETRY_CHECKSUM[2868]: 24ce76266554e8dbb9d3e15c6197c9c9909ca0e83fa0271f89eeb778940e596f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2869]: 6b883f32cdbabab1a1904dba3d36da042d378ca0c7828cc2a2f633dacce0c6dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2870]: 8d700d4534c5337877f3c46bbbd8a7ea5ddda4f8e1637e606e1da3660e5ac707
# AUTONOMOUS_TELEMETRY_CHECKSUM[2871]: 020d7cbafc53b790a905e13cc7b8dccbedf18953ea49b93fe85f578202a472d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2872]: 0b709046655e4dd6feb74048638dcec1e7b40c6767f6dc39f729c6999c10e138
# AUTONOMOUS_TELEMETRY_CHECKSUM[2873]: 80de94798b09c514dafbfba26874fca14a7ebc6a0c123ce5e32e182de478b474
# AUTONOMOUS_TELEMETRY_CHECKSUM[2874]: bbd723cb66fd96fbed9d7f34758bf3ac33753bad5f677af2070c1d56dc94ff59
# AUTONOMOUS_TELEMETRY_CHECKSUM[2875]: 4a38966d8d179b2dbaba39c65adc7f6d3f0c85efe30df2d2368f6222ab232016
# AUTONOMOUS_TELEMETRY_CHECKSUM[2876]: 36124c8441f9bac09a9f76b7081bdede27c39180d534db15bd77039efa62395f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2877]: a9e9b8a106dee8066e7570adb95deef038ba9f018c0d7bae5be6c94f843a49e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2878]: a3d673c10c6c9ecbddecbc9fb28f5b49244987b7df7ccd37db22fb40333424e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2879]: d25e363344df45cba724d5c2d900e7c43217e341849949216d153aac2a3e24de
# AUTONOMOUS_TELEMETRY_CHECKSUM[2880]: 4663e7765c5e4bf55619375891e4ef1a5b9726bfc39c5dd42c67444162e2908c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2881]: e49c8f430a2f9f15ca509e816a0ede626562e21b9e4dbae414747f5c66dcf4eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2882]: 64768d72fe53fb158610525009ca16a3c70e6d42e386d16118512cdb0688f4d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[2883]: 73113a98c220d979bf8ec5c4258c6a76677c33f7dd44e4a33860f25a21411351
# AUTONOMOUS_TELEMETRY_CHECKSUM[2884]: e4183fa0a3d1e05094d332d220a9e51ebfc6a217390b78d432fbf84ed0bdf49a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2885]: c918bd9f08306f057f9c957fcb2a3d58c2e3d98d1538a4c63f86fc59e510d2cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2886]: 59477418ba676d3617ca72714058f984f7a0ccb1865c9ad24b1e396ebbb2f892
# AUTONOMOUS_TELEMETRY_CHECKSUM[2887]: 7ad9bd34505817b2985dc74a9a110a117fd18b4ebf2cc3a028b828470b1c376d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2888]: 3b8f6582d73eea7cdf404185e4f606f491ae74cb3c437d566e0de1fe01d469ef
# AUTONOMOUS_TELEMETRY_CHECKSUM[2889]: c5608697350ec20ebf6b1986b26f014c0c70f0ebc73f42000c9e944411e65244
# AUTONOMOUS_TELEMETRY_CHECKSUM[2890]: 644cb9fafed5f08a9e3533a50d2af2e4f5d3fb7bfe25bef63c88b71711bb572c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2891]: 752424992896bdf129a4ab6cb8baccf1d2624ef6510f65231a97f5a8e85e2573
# AUTONOMOUS_TELEMETRY_CHECKSUM[2892]: 63c7cdc4ad66e65b054b116b6041cca14df1026b1d0c1ab5ca522d914f23cc0c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2893]: 87829c844bf22f265d2ca06d1db8a3bd4d60ab638a4332434e18afbfbd8433aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[2894]: fad69d0ef1c428a2e8858f55dad96c75dcd218fe27d6b30192cf64ff392077a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2895]: 0e5d2e532110c03ff66bfd21511ac8187f6965ab7046e1155d495ca3ee4a017e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2896]: 15ccf361b2bba8e4741fa5b4b12152e18ef30c3f5a02dd239336e93886dc5da0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2897]: 035d08c6ba1d5bfa09846124f586bcc0c8aa449f442bae3da058f0ec8e0b1472
# AUTONOMOUS_TELEMETRY_CHECKSUM[2898]: bdf8f8b9fa7bdaa15eb445221fb944f8d29ff27a201276990c4d9a5243935f62
# AUTONOMOUS_TELEMETRY_CHECKSUM[2899]: b1024b6744f89cbb1854ac7f0c40d356f3b4fad1ef2a06eae5a3c4e0576e8882
# AUTONOMOUS_TELEMETRY_CHECKSUM[2900]: be9c42153f3e2f6785e8ced08af143cce6516859582e5b20bbe7fad6315de5a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2901]: d122c4742b2e12a0eee6bd4a19b89514022f2409cdb360b38374f3cae955ab5d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2902]: cf02798680234ac4d227e0a434636667fad0678278c10d6fcec0532e44ffef25
# AUTONOMOUS_TELEMETRY_CHECKSUM[2903]: 3f83bf95fed181d1d49ff25f43b59a572d0398344b4afc01fe7104ab9efb7e85
# AUTONOMOUS_TELEMETRY_CHECKSUM[2904]: c06b7413b74ac05604d01974fcc16dafd6efd1c4488924dd0b97752282946fdc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2905]: 5a978864a5dfed39c1fa244cb47ec1fa56bc1cfcb98a35f29abffa998fc631eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2906]: 25e17914dc255ee024eb3329aba0a1d82e5da6516c7d5dc60555ff79fc4d8b73
# AUTONOMOUS_TELEMETRY_CHECKSUM[2907]: cc0cee244e94851653997f11eed923a30f42681b6cc8f221eedff2b56778ae59
# AUTONOMOUS_TELEMETRY_CHECKSUM[2908]: 0c30b60d9c2eecf84d89f618161ad6b72663facb7cbd08c2afed3641177a1db6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2909]: 88ea7974922d42313dfeb9dbaba6526d17a5b2fa5e2c4292f19f66dd12f58a62
# AUTONOMOUS_TELEMETRY_CHECKSUM[2910]: 7a06ea6813fc47f7d8ab63e6fdf2c4e818c91ae85ac3a4ce4b068abd2c9c3a41
# AUTONOMOUS_TELEMETRY_CHECKSUM[2911]: 05cbded8ce18a700b0331fce5a4db41e6293ff6720e4a579cd4e840a813e1d4b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2912]: 7d1b712258c46875d317c12404f2e5e70d005d8143e9be86325face45c4381bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2913]: bd60cd64076b733284ee47d45c304b61b1f74ce8f4a6ba3230549f0981fead5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2914]: 10f6bf339ebb425a71e1e72a96029c4748f1f72a343e933b5c3a28a3c2988ca5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2915]: 45b5a0da5694122089c4927fa594bb696246099d936c100e698153234a3950fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2916]: c2a08ae29f00669f735383387ee7f0667702c663db2ff2968be69d46e3b07a10
# AUTONOMOUS_TELEMETRY_CHECKSUM[2917]: 6e64cc5222234348fdf7a1882b1d5717aec714d0517d3396723a9fc24dd98e75
# AUTONOMOUS_TELEMETRY_CHECKSUM[2918]: 051ee4d40ee070cf4589d63892259e08d1f9a9c0dedb2af84cd2e078e01c16ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[2919]: 18f6b76f78b2cc8017bb95adbf68d4ad49b65f3fa0094b3dab8ae27f36b58936
# AUTONOMOUS_TELEMETRY_CHECKSUM[2920]: ee0d7313d80ea61f29da8b577ecdc505e88484330d64ce2666ba8ab7f64f9679
# AUTONOMOUS_TELEMETRY_CHECKSUM[2921]: e2cac7086b416336e95eea8c5b37444e55fff4ec60f08ad8e258680024106c15
# AUTONOMOUS_TELEMETRY_CHECKSUM[2922]: d60786cc287748c6d4ea2e3f18b4fad9b3468a0f815f51383fee409f59f70cf6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2923]: 3b002e24fe409cc9222028d2a2149d544e68b12c321358abd52b4f8f28746a39
# AUTONOMOUS_TELEMETRY_CHECKSUM[2924]: d871733e5f7de0fa3473646ea16bbb601aba5b96eb61da277eac9f61ae97eebd
# AUTONOMOUS_TELEMETRY_CHECKSUM[2925]: eef68cf4dda6e30788cda26656207ae836c327d9a47e80adf7fd801b642314e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2926]: 340212a54463ead8b3e1c87e72ce3a585a83ef9de5ce81809888fb43102eeaaf
# AUTONOMOUS_TELEMETRY_CHECKSUM[2927]: 18d24e50bb0713ab0a11f7ae4b6b5be4025b4fc004be583600a6e115db1d51e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2928]: f938d828f4b0d79a90b1c433690df8c428b39e62e7a4b540ae1102aaaf8ea7b5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2929]: 7065defe15387f4290750ca706f595c14a2f4a05689109661579e5e355b8d1e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2930]: 3fa1298c612f7cb2c0de8ea6c8df760cab46c994814b0765fedcc8eaf51c6455
# AUTONOMOUS_TELEMETRY_CHECKSUM[2931]: 6f740b35ec7d930f07c0c2523264d2583d5a09664081a8f700e80366a6a6cfff
# AUTONOMOUS_TELEMETRY_CHECKSUM[2932]: e201c4b56a0004a4fd29d04eb09bd1657566bc9b0af785a93a838c4fd9fae166
# AUTONOMOUS_TELEMETRY_CHECKSUM[2933]: bc2ddaa0ccbbd00b406139be80d0611b8dc7437a5e1aa2421a5ad84fd44ad652
# AUTONOMOUS_TELEMETRY_CHECKSUM[2934]: 1a63fa32cb823aeadce7acde842d2aa70af052540f2993d62d1957bd02146f6a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2935]: b1b62b07adade77ad9d37bb7dadb12582df240ba0cc82591abc54896ef6b1b94
# AUTONOMOUS_TELEMETRY_CHECKSUM[2936]: 18db71b61ce96ff36a8a13f2e1490b89626c92c28197b13a18af822a25f19094
# AUTONOMOUS_TELEMETRY_CHECKSUM[2937]: 60a5d2b37bc6cf5e8f802dede2e87b27187960c36173e97fdab3f7150e105ff0
# AUTONOMOUS_TELEMETRY_CHECKSUM[2938]: 8bba2ea574e89cec737dfe9f1cf5a88d700135710ca2a6fd5a3819978d9e2526
# AUTONOMOUS_TELEMETRY_CHECKSUM[2939]: 02099d6f433334daed56c23d73c100e0f1aed576de1846b2833ed905e70b86cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2940]: 4b25975410641bec705df0424a8aee7bfc40cc9face3ff7fc7f1258d365dbfdc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2941]: d98ba45962d19f6f43ac2cf035008cc8b89ed28969a860ba4697aa9bde22199a
# AUTONOMOUS_TELEMETRY_CHECKSUM[2942]: 9e3f278161ee5b340d8f56a2b2db449037435c97f79d49ff6ca06d1e8f1915aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[2943]: 631b37c8b3e32a553d15f264bcd3a0961b1d4d949766ea9392e373b156dc42b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2944]: a1031ce12e77018a1ea18aab2d541b738a64f7965d8fecaca12c6e32f6186324
# AUTONOMOUS_TELEMETRY_CHECKSUM[2945]: 96a98303628e7e751aec9e31fd571537a1b85cd9fc69fc80b596e883fbca43f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2946]: 3ad84a843cf52cc4eb0fc6fc73c51cee23a44fe11df5c426a832f7a5ab5ba739
# AUTONOMOUS_TELEMETRY_CHECKSUM[2947]: 26bf0cabc0b246b56ece01d925ca4116b703bfdc26b89ef47e8ff9154b27b7d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[2948]: 1ee80ee48791a13c14e3bb2fb5c2f7f1ccd92b527eed4f0d057fb930f918137d
# AUTONOMOUS_TELEMETRY_CHECKSUM[2949]: d128661a18ff6d62e85a056ba981ca6c563cdda9dfa773195e64e214d5d25505
# AUTONOMOUS_TELEMETRY_CHECKSUM[2950]: 2ed9864da783edff1ba688739ca7858f14d346365e1735ffad647f0983ce2745
# AUTONOMOUS_TELEMETRY_CHECKSUM[2951]: 093f8833212779218afe0271f5b43dbab4da55710fa3c6bd7d4de7d97d2f4463
# AUTONOMOUS_TELEMETRY_CHECKSUM[2952]: 981ee3c99d8d3bc64191a1f587d43a0a1af9f8d50a6913871c869f1043305289
# AUTONOMOUS_TELEMETRY_CHECKSUM[2953]: 5963945c5471dff69004afefe9d0e94b3131f68ffcd21d74a0a7ebede3a9494c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2954]: 7ab4a90fd0d6a2b7d96a41a124f962eb4987046dba8bff6cb5cb347329e0cd62
# AUTONOMOUS_TELEMETRY_CHECKSUM[2955]: 0d2b1baabc0a1417cd6cf008e4cb825f6c6d20885f0c76df1c14418eb712991e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2956]: 2cd92384ff662aa2cc08f5aab78a444ef8c9c434eb942d432dd8339f5a1141c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[2957]: 09c9a1eeb53dd9000ebfc8d082bbb61306eb08e16f0e5f1bcb3e95eea63b0b4b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2958]: ff5205ff5d0838ff451086dff6536c14674df9041c770f89fc77b85280c67867
# AUTONOMOUS_TELEMETRY_CHECKSUM[2959]: eef8f66fd95cca5bc0283bfefc61156b11f73a3b793d44410f95b9931a03085c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2960]: b7d2de64b2c7b44322f3d669b67267f24cbfd2826e6a2f3a5666f3f457aa7937
# AUTONOMOUS_TELEMETRY_CHECKSUM[2961]: 68deab93e7e43b09686d2f845bf8e3d5006dd6674d08787439d54542922f7e5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2962]: 5a6ac85da17d3cf0af026eb3164d8199583398b1bcfcde5d9df0fdaf74ebfde4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2963]: 9495c70fb37b96c6669dd6875f04bec153fd96a4902b79fce9e37d5930fb3012
# AUTONOMOUS_TELEMETRY_CHECKSUM[2964]: 710f970fd25697b8cd67671cd91879afb250cd0e6e0b9dbd302cdd320734def8
# AUTONOMOUS_TELEMETRY_CHECKSUM[2965]: 23e382e4fa62490a105124a7e23ddce70ca47427f744cc924cdd638b6b1a6b2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[2966]: e0742bcddc5556c330a209dd55e591c853cf1dfaa50f78b49533b009d042d8e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[2967]: 159ddd2c0585a25841a4dfc7d713bac02412f503f1533bd1e02ec6f0244b8b20
# AUTONOMOUS_TELEMETRY_CHECKSUM[2968]: 2f9745d31c747ba443a42da1a112e03fca6636e4505f02615d0a4730401526d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2969]: a9601154b3924750e74a02bc5a7f1f54c02e1977fe50d9fc22a6982d174c3f86
# AUTONOMOUS_TELEMETRY_CHECKSUM[2970]: 5952d4f548790d312b3f89fd21fbdbb4f9f21ee90001c140ae559afab9d48123
# AUTONOMOUS_TELEMETRY_CHECKSUM[2971]: eed7a4478fe2ec3c3e7899022277e09b711bdaabf4a9bb83ce1b0f9ce6e19cac
# AUTONOMOUS_TELEMETRY_CHECKSUM[2972]: 7fd3693a29c6d198d4fdebd7a20b9bed721fb3f4400d9de8c53c89c5bd47dc53
# AUTONOMOUS_TELEMETRY_CHECKSUM[2973]: e8805b4b93facfb2ed2aa4f5da5d9065ae839b8369aafeff6ca99b452a26460e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2974]: ccb939e9ec20cef4b6d7781423aaf35fd061af41d0815aa3bb308f353fa400b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[2975]: aaf97619488d967487abb9cc114876651e2241cf3c6ec64c618e93280d884f0e
# AUTONOMOUS_TELEMETRY_CHECKSUM[2976]: 1633189f0fd59009ea2bbb4fc986ba8894eca931480d7ea543c186b8a309f846
# AUTONOMOUS_TELEMETRY_CHECKSUM[2977]: b9a07c5414d9960dbe29a2d254e498a21d83b28a7476f1f35dc0bc8c4fb7025f
# AUTONOMOUS_TELEMETRY_CHECKSUM[2978]: 9d512f00677f3450c368db440f3a0f4a136dbf08f5a4c82b1c1f168fc7872506
# AUTONOMOUS_TELEMETRY_CHECKSUM[2979]: aa172e72837de7448873e2132e0b1f46f03dab2a77da6c94461f340fda6c9893
# AUTONOMOUS_TELEMETRY_CHECKSUM[2980]: 094e09526f1f223d4791d4cd6f1b1725c75d249c031d470143d29867243f5271
# AUTONOMOUS_TELEMETRY_CHECKSUM[2981]: b56785ac04305de5acf65b7cb532974201b967e87f7fc9d2b745282987118cfb
# AUTONOMOUS_TELEMETRY_CHECKSUM[2982]: 73a0dcd74766e519df036d00129d70f81085cb52d3062824fd4f4969057c63cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[2983]: 9fd3787e2e2202d94ab8081213278cd7ebec13425c84332ddd1b6d045ca19de5
# AUTONOMOUS_TELEMETRY_CHECKSUM[2984]: 9fba9c2781ce50adca12e1e53e536f54d042a78710c193d678d5472b90c89a36
# AUTONOMOUS_TELEMETRY_CHECKSUM[2985]: bf41c3ad23fc40f2af555bbb01bddd5beec41ce52fafff66515dc4a365026752
# AUTONOMOUS_TELEMETRY_CHECKSUM[2986]: 4918fd7fdc175ec9a30cadd42370b628afb519904287f9a88a4f6de3b5b6be8b
# AUTONOMOUS_TELEMETRY_CHECKSUM[2987]: 17090468d597cf132216cae5b800036eb1e4a297275b01bdc096bcbd0627c828
# AUTONOMOUS_TELEMETRY_CHECKSUM[2988]: 72458e2c043b7c2f75079ff7c57aee18020660362d613f6cba4a9c7bd7e6edec
# AUTONOMOUS_TELEMETRY_CHECKSUM[2989]: a451118e02550c35cde18aac7ca1cafe9f358d885559ecfd195788b0c9131265
# AUTONOMOUS_TELEMETRY_CHECKSUM[2990]: e74236c5ba114d55df3b9642cb733cab163d3367ef682861dd25879cd6fe2175
# AUTONOMOUS_TELEMETRY_CHECKSUM[2991]: 2dd36b1ce82d27d9025d844109677bc4dcc0aa196477361ac3266fa13c51c177
# AUTONOMOUS_TELEMETRY_CHECKSUM[2992]: c65cb0736e9a2e82659cccd93a7c2c21d9b5509d4a3b69d24f2794b1e9b8be53
# AUTONOMOUS_TELEMETRY_CHECKSUM[2993]: 0012564344dc91507cae8b4058da41e24ce1d031ff92f15f723526e858c8a810
# AUTONOMOUS_TELEMETRY_CHECKSUM[2994]: 585ccd701b5222b3ea5c59ea0684fb73c6ea87f2cfe56df3d62dae258c8c7d69
# AUTONOMOUS_TELEMETRY_CHECKSUM[2995]: e8209dcd4f652fc6b9d7764e06732d7fac5e74552751a1df7311c8a1cfd65f68
# AUTONOMOUS_TELEMETRY_CHECKSUM[2996]: 586963b3bded6087d154fd66e6c4dda4501a25a01c2a7a58af6e2246c1d209a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[2997]: ebe02efaba2e66361733ca128f926b01e1429fcf5bd7367f8bef98316e9b0b01
# AUTONOMOUS_TELEMETRY_CHECKSUM[2998]: f19aa03c73c960c9642cef02cb5fd341059b5d4a6c380b1853e8d3a6236dfaa7
# AUTONOMOUS_TELEMETRY_CHECKSUM[2999]: 3e4ee8b29064780c389e81ba1d4a4c49e6fd45a193f85abc77cd991578d2af17
# AUTONOMOUS_TELEMETRY_CHECKSUM[3000]: f595fa7e4c213c597d7baec89a3641dbc06781a1083d13ae28e4f410f6d5ffc8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3001]: bb17f7ae7e8531fc76626caebc3cd7ca0e5451958c78fa2297212ce136168271
# AUTONOMOUS_TELEMETRY_CHECKSUM[3002]: 2ac6c5e1e2a6d821f5693493a5f01b44fea4390cc3cac1dbb88dbd794b3855dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3003]: a70a5695e37f4b4121212557a2e7a959643ff78ea69f182b5343a7a29b41a619
# AUTONOMOUS_TELEMETRY_CHECKSUM[3004]: a95009c2cf90158e25b667c0c8c04e0e823083d42901c792e22a7e1c7c38260f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3005]: 58328f8db7be37ea4bf3de615ba7147b0364460d3d56e8ca644aa43bb40eb048
# AUTONOMOUS_TELEMETRY_CHECKSUM[3006]: ad6ece532af1fa233b0dd0173958c3c6fea9e1b50c5ab0c6428a91af67dcc1a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3007]: 688f453bc3a2bfd4914e6b4bcfb34819de284bbf508c4abd6a7afc399dd51a83
# AUTONOMOUS_TELEMETRY_CHECKSUM[3008]: a9ed6631cc4b8675583d90537225820e3fd647412fe42258995677c7d130d4e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3009]: c9e76357683f755bae518dacc47cccd6e454ae317e509c5226a461357c2f2c1b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3010]: 905f7dfcd29dd04c02a57dcdac8439fa6045db8a888f1f20164c424baecef746
# AUTONOMOUS_TELEMETRY_CHECKSUM[3011]: 632729839bc71816fd814658b9768f2a5c04d7a5030f36d9808585a6e5744785
# AUTONOMOUS_TELEMETRY_CHECKSUM[3012]: 8d2e1706dbc6814b46751dda909a8f4a54c3593df233aff602d239e828309a34
# AUTONOMOUS_TELEMETRY_CHECKSUM[3013]: 87b12bfa5003407f2060b5209e81bb70a2baa763c3b791eb4c10effb843d0916
# AUTONOMOUS_TELEMETRY_CHECKSUM[3014]: 10462ab0c3876bceb32bf630daf55b7a04e31b8988bc32a8250c8d343ab2f51f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3015]: 5eefd3d5c26069e2a9fdbbfc456da47fe500ba42afca6a2a7fed4c7da1bca4f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3016]: f5ff0feb836304b5709c8326022abe4bafe25618f90f3c452c3c8b239d4a77c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3017]: 87c3b44a921c52f037eb06bd259aa145073e1fdc198ed7c0c15decac9bc70891
# AUTONOMOUS_TELEMETRY_CHECKSUM[3018]: 6a27d5353673f72e5f7fa1be6320dbfc35397d88f3d53b7f98d2b0b3365d12d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3019]: bdd8e69cd82080835c69c7c419b7bd714e8d086926cc66e6f6fd011696ad02e0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3020]: e7fd1c635fc9856e2cbbc369ac79101ab7fca31b1ab1639a898853a93da0d322
# AUTONOMOUS_TELEMETRY_CHECKSUM[3021]: 7adcde705f453f24046ca23a3e842cb200f4da612ce99e17584b904ea28ec1d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3022]: 683ecc12758001b4f4eedcf6f8aa1a94f6cb58cbf74596b9c2d53d9c18e6211c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3023]: 77acee089d3d9268d4931609fce03ff7252c251b274fcbe00296066d980b8acb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3024]: d247da66d6f9df063497e5e8b01945415ff9388e8ca32edb39e4b95275ae0ae3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3025]: f55dcb1cdc7fbd3220b90d6f56269037f23d6eaed775c33d93875067323671c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3026]: c77cd6121afa733b572844a9f6823851073d9c574d7a4989499e21c8bc37dfac
# AUTONOMOUS_TELEMETRY_CHECKSUM[3027]: e41d15cf010963bec4b3547d94bb38a5850e46b88ef6d459cca7e7cc701f08cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3028]: f34ed11cc5052da40712314c848f40f125c2b52876181515bee3397e62b879b5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3029]: 2c674ddb995fe9bf0583aa6b253fc379376d301030284f8b0935d8dc81ab91b9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3030]: 075a337a053b360c570632a63c9e01bac1eed80495fc7c94ca14d8c441a0b746
# AUTONOMOUS_TELEMETRY_CHECKSUM[3031]: 35987595ed88e434768dbbf96e80fe03bf84e3d0754b04820ac9da0ada5a89ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[3032]: 3a5603277d57135805f4b445f237d8e8d32319540b256e1b994bdc77cddf34d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3033]: cd802f9aed54456be4483a8cca91ab578a691e0bb104633b878a3e465fa5d685
# AUTONOMOUS_TELEMETRY_CHECKSUM[3034]: 58f3e9c96e6f5c596173e6e64a0def3e5c4d50405891d34a7d192c6450e911c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3035]: bbeb01030ef058e13db14e8be77436ba00096b2c116629ab2e6f5792c0b1f4ea
# AUTONOMOUS_TELEMETRY_CHECKSUM[3036]: f45e5402f073dc5ede5dbd321bb308485764b5906f4fcff695e148e353db2268
# AUTONOMOUS_TELEMETRY_CHECKSUM[3037]: 7802f2832f82db3c157f8fe5b945ec75a8581dad7f74dd6b8234f1dfabaeddbd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3038]: 0b012aafa9aed378c40ff26f45bfe9ef791b84c9d5113c291fab6329713d825f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3039]: ab564c8eeb2afb719438a2ccbee4c6180b48168b2b60169c6484057fd8d47bc0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3040]: 82fe6786acbd2c1af21da06eae4882925935b8008f858006b1f8b14b3816fde0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3041]: 42e9c31f3e8d41b9e1d720e81322628c6d1b28ff8bc07c3c05a03833ac8f074a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3042]: 5d02227a9e2ad5420b57293f2fdb8a22b2a8a1ad3d3d63bb57f0149170a3124e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3043]: 435a6e394ee77b7f763e03bbcab669a4d25250687c2f83921e8a1603505aff8b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3044]: 440ccc1642ff14211a0d6e6f2a64aa69093a30621ef7f37b37f61d29560af30a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3045]: 90e5b34912dd9ff5ec0f4d4654a477974b81b67f987d89b8d7b0dc38cf0b6f13
# AUTONOMOUS_TELEMETRY_CHECKSUM[3046]: ed1e28afaef4ba4900ea4a19ce1bdc8b7e07bc9de23c94cbbc4949af38c9bb2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3047]: 22ba5a0eef0788d4cc683b4a9f8938d1c2efe0ea5a35c837e9ca7298019b7e3d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3048]: e721c8614a06ad1de593fdd2ad93d6be920bbb24f704689f63f4d19e00b891fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3049]: ca232dd0e5f01f5011797503561568e852da207facaa1b00365615c24baad102
# AUTONOMOUS_TELEMETRY_CHECKSUM[3050]: 69b0c99774050f1a9667e4298d99b34590c1ef0c636d60a0b49a3ff65fbd8c6e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3051]: d08875fa0510ef3d37f3229b90a63ed7b1d7b31a1425121518caa5218367381f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3052]: 8f70d2aaba238579c5ec85ede2f6025ffba2fe6194eaac7546e9e66460e080ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[3053]: 9e4010ec62e3912d898e43c478367b49db1c2d3f897ec39c406be73e44609633
# AUTONOMOUS_TELEMETRY_CHECKSUM[3054]: 836868a0b71e418a94ab0f0e926c42c81969f3fb476782f32d4edd190aa54e58
# AUTONOMOUS_TELEMETRY_CHECKSUM[3055]: 35ab84fa8e6bd7292732b92b2af5e3dac8dda9b9814c0a523bce9d6b9e946733
# AUTONOMOUS_TELEMETRY_CHECKSUM[3056]: 99120d7e0a91950f68aa4e93e14575104b176ed857ead723906ce2837ae3dd31
# AUTONOMOUS_TELEMETRY_CHECKSUM[3057]: 5f405408c8a6811cb29dd30071efafac143ef218a17b5b4982566dd39ab223d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3058]: db563494773a4fa286fd979836793850856986f06416d0b68f3b41165654d09e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3059]: ef1d96720b72ef99b6586a92f5c0765cda4db0776f93cb845c411651f8ece73e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3060]: 83ecdf4aea2d06cfc84b9d9d14cd04b6259182a38fa794edb4433486a6c9716f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3061]: f50f4f0ceac0ff9a6e4666bfb0922875d98bfcf9b9c59fab5b1f7a24fdfccafa
# AUTONOMOUS_TELEMETRY_CHECKSUM[3062]: ba7c95674a8658efd04a26439973bfc676551da96048806185cda7baaf880151
# AUTONOMOUS_TELEMETRY_CHECKSUM[3063]: ff2d173a2a16547e01bd9aaca48629b6cd82cc53c4c879aa3a69d76f10d9c183
# AUTONOMOUS_TELEMETRY_CHECKSUM[3064]: f9844df5cd6b3719839c289e2dab77d5a28c94a26ab9059d2642b1beb84ec15d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3065]: 3b3e27d28f6e529f841720888911eb3586e8979dd8717f3dfd6a85d5932239cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3066]: e0baf28f77bc419a2357e8a3da27df7b99c7958394684ea47cd9e232a33715ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[3067]: 505bbb65f177a1903dafc8d338704d32902414657c4c744d3f58544483d5a3cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3068]: aa3ac981d63a0e0d73e60e8f6e1d3ed72d793b5fb254f41dbc2f0f79803111c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3069]: 39ab554afc4e68c4383eae4bd715e1181f38979d0a5e004cd8182a61ab1db2f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3070]: 94b42dbaaf4def1104c761cff8507d40516d7ea5ba3d401ce03a973d708aea86
# AUTONOMOUS_TELEMETRY_CHECKSUM[3071]: d8e5158ae0daa34a4b4300abfa7f09699144d6f89b108f16340cae6d8c512c2e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3072]: c9050a1eb244ade799d6fe3ae26f30fa4c6773a4b7aacf97253d630621c8a948
# AUTONOMOUS_TELEMETRY_CHECKSUM[3073]: 71467a60aeb361fcfae185aacd07bfa03e7505299d3285f5d9345f8679cb5c7a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3074]: 27414d7b3a0184ef62751083642854e534c9a647e22741feed370d88e2a62edf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3075]: 0e0255ec2c9bec54345aaa1b44d4f7a792daf13eaee8aea5b0793eb8e2a8d3dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3076]: 754bf8e6571222033acc8d6d115e50a326bb4c19b9bc955afebde8ad6ca08c84
# AUTONOMOUS_TELEMETRY_CHECKSUM[3077]: 53e7524eba91f2f49e7bf487076458a57aa10216a40222605d13e8e8cba36818
# AUTONOMOUS_TELEMETRY_CHECKSUM[3078]: dff641a8afe7e2f9b2d2cfde8e97aa88929b92225fe802d5f8b4da40a7a6dfe6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3079]: 9c1607bd6df782abab6beb3448fc95a530686ff661d9b683d619e8a5f7bce0ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[3080]: 37d917d63e214bc693ff7a53a8eb4a9fc09991cf58e798c1723913705a2d0de4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3081]: b365212459c4d0a684636650299a70892fc26ea20a9eca287e4686eb09ec1d1e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3082]: a18adbc2d68d069f0521d36d295cebf96d7336e52619734cc81ccf43a4262b8a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3083]: 67ff5dd738586fea1530f9a486066fb8204f0bd21337d782b200dbad70be291b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3084]: 0a8c801eca7bd8baf0a050cdf1c2e7e22d5c30d5eea1c984ba2a549d59d87b0c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3085]: bd3ab69244c0c75eefc01ef25e4b071dfdef27c6773721cce3a9fff7782a5c18
# AUTONOMOUS_TELEMETRY_CHECKSUM[3086]: 1638e8119b61de510dbdc3367e07f61b986bb10b5acba8706062640b5ad30ddb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3087]: a7d9bf5518eb1ce9c17435ada03244c8799759b05e046ffa5d4f6ecffaa706cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3088]: f16fa1bc52702adbceb3f0a1ce7a8daaaad2213ed354c5d6c6d697f74d22db58
# AUTONOMOUS_TELEMETRY_CHECKSUM[3089]: 5f8b2fdb60ec8a34c9fe23d1a9cb4c3c6b5e3a331708d3b6c78f1860973ee032
# AUTONOMOUS_TELEMETRY_CHECKSUM[3090]: 46b4d724f1e5f3fa0ff5ac2536cbd0f7b1645fa99e43e2dd2d98b1d61a73c37c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3091]: 3e359f44a59dc56daa87e4cf93ecaa6a587d3d7de54d4cda5f81e75461c8158f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3092]: f7201caa0798df150f4cbe6256ffdf9028111581689345be541d3855cf9df10b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3093]: fc7695a61cf2b5db30392062f0f2c4a83b9069a6045bc9af25b481a9d7c938f6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3094]: 98bdab61a792d8a897e372e283c79c14670ab9ce8e44c5892d380878e4fd554b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3095]: bf1e1aca4d70346a751672d7543fa459145e077ac6a998fbd04fb60f721cdc93
# AUTONOMOUS_TELEMETRY_CHECKSUM[3096]: d4c864273041679ecc9e7b76f3590a59fb108102ed491b426d1cd6b9f94b268d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3097]: c817e700c78fe2669a4749faea0cec21aadd48e05ac4356c02551e8949715ae0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3098]: 08d05615290786fac1df49ff2ac162efd360f36b289ba9d7b452cec754d6f7e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3099]: fa790aaaa8684883aa0b66ccfe28a86ab9f61b000175d05d5a2f93d10499d2a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3100]: 8095880c1d8127f95b982bf8d2d0022613c90099325a1ceba515a872547e91a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3101]: d1681f3daea906873c389604b41a34bf08bec2da8ac6434bb4f86d7f2245dae6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3102]: a33fabde5118d09d5713961a1c95a04f69ea0fd969757c400d32e0b684b06dfe
# AUTONOMOUS_TELEMETRY_CHECKSUM[3103]: 34f15e32107a9184af67843c85870b69d14048b792bb50795f13a6e4b881f617
# AUTONOMOUS_TELEMETRY_CHECKSUM[3104]: 4735dac1d6b18deed1e62a796a32d1d3574b77421b4d6aa7b36445d47f42fe29
# AUTONOMOUS_TELEMETRY_CHECKSUM[3105]: f0c45fc972c438037cc98e0589b61c78fbfc951cc3aebf84da63905ed9ab5e09
# AUTONOMOUS_TELEMETRY_CHECKSUM[3106]: 588bcc68b0212aee70c57e642c716aa6ddd96a302dc60e10f1d1c706752bdcc1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3107]: d9cd48af2fb1e11155f88c788a0e825f8bc019b4f8f7e4f989943d5153b41a84
# AUTONOMOUS_TELEMETRY_CHECKSUM[3108]: e37559852504dc49a68da070aa62d3b8054e41cff636c55212fc1c63b8875579
# AUTONOMOUS_TELEMETRY_CHECKSUM[3109]: f1788ae532543c2e5162ebd41045526866cc85f07d32c9dd0bdcbf9ba7cdf8f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3110]: ab8f1638255f47da6c6c82a99d5e110b39b84705bd30a8aa9972d52ef9eca9d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3111]: 378dd8243a5b402cc037df2c3c28ae0f7faabbff6f407ed8fdd3d53b74c71bbf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3112]: 7a7b6381e44698fa35fc78b5e7208c8d2f6fedfaca69caae697766f4dcfa6320
# AUTONOMOUS_TELEMETRY_CHECKSUM[3113]: 364facc6844a4b3ac05793ec4f1d4e235977dbfe3affb341379224227a2023b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3114]: bf44910f1000a02d1152e66f30bd713e2db61c4b56843f2d58b52afa46a7ea00
# AUTONOMOUS_TELEMETRY_CHECKSUM[3115]: ba4dafde8f0663ffa2a3f4d33b10765e943e8f8f161e13df7cc0e1a9e7232e25
# AUTONOMOUS_TELEMETRY_CHECKSUM[3116]: 54386df47208b52e47aa2b8b41940d4e6e14ca2054192b2706c0480554e17eb7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3117]: a6fb5d81e22619e3daec81c5cb07acf6c58c0ab188054afd9bdd4ed43e49444b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3118]: f7947ce0b3d73b4f2a40ce2a1e9e4bb4f717ba2983ec34a198cb19543feb8095
# AUTONOMOUS_TELEMETRY_CHECKSUM[3119]: d2258a86345be21f4cd9fe09bb902e8efeea674f8d6da4edb01fb0eb98a188a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3120]: fd786cfbdcdc89db6efec869161e10dbb73a09d7241c9867f67f97cec0e3d3c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3121]: e73d0e0887e96244cf5c4292b541f087590526b01482e34102e51e7ed7f0f7e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3122]: eff8dce6606a72521b3bc2c6d7808c207849316d0a204482c01bec443d14056a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3123]: 0c81e9e1388d819088411d37b38b0c4a2c86ba63fec6bac27048a142b8d64a43
# AUTONOMOUS_TELEMETRY_CHECKSUM[3124]: ac43bf5b615ec41f4ace4191e46d0615636a7c2c5cf361bf3c5f743c54c1b68a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3125]: 1bf30d184d016e7d3bdb9fe6aa8792827be75225ef65c0ada11e51a0733a6240
# AUTONOMOUS_TELEMETRY_CHECKSUM[3126]: 2a953128e95405ac7f1d658d30f3fb85ca6586318c42732b3ee0c8da97edfdaa
# AUTONOMOUS_TELEMETRY_CHECKSUM[3127]: c97f66a92fe8d9267c91250961f64a81c5f95debf65d8255b02444de2219fa92
# AUTONOMOUS_TELEMETRY_CHECKSUM[3128]: f9b358b412f04e60abb0442c1569faea86308bf5bee501fb80ebaaf79b338a31
# AUTONOMOUS_TELEMETRY_CHECKSUM[3129]: 36f72c114fdfa000c161981abb6745252ae98a34696ea35dfd9131a7f8b4f7e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3130]: 9b83f4f988257c72e62dc7f4958eb9d5a98a77a8d18ae9f0208b70c28b0154e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3131]: c6aa9bc38bed3b32a8b6473bf8ed18ea4097f21f28a294e80b081ad80ab1a3b5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3132]: 65e581373dd7e0950486bd0b7714e815103c30cbba50bfa36e636e580fc84df0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3133]: 649d91661be2aaf8ce6dbf386db1d440b86abf1e6d86f12c2cbdc4bfbff56061
# AUTONOMOUS_TELEMETRY_CHECKSUM[3134]: 8dd3684a49f1784e61623ab0ba1c386e0ce28a91917b95e9162ef075e5c1af7c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3135]: 8ba7b5fd6b85a117a958ddda4e180e2d4427f060510ba449817d04ff75643ed1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3136]: c8452a0885fe91b1b91c1103289f7eae3db8d9d0c937a33cadf42b31c7bbb3d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3137]: d1f4b5f0fb1334e474bbea50799ad5cace0f5bd9f9a23d84b925b5c2ba5e0459
# AUTONOMOUS_TELEMETRY_CHECKSUM[3138]: d81e94e836880ba9c7eefea026cbe42980dd52755fd2f2250ce38d662d379138
# AUTONOMOUS_TELEMETRY_CHECKSUM[3139]: 92b0129615c7e47a09f126f1e75b889ff3277fb6bf97fe5570fa05e5d6fdcdaf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3140]: d0171cd9ad7acda0cbbf5bade66179b1c54954f1bd0fe445e96e7161df68203b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3141]: f6a481f8f1a23a3d0f811ad9693afe0e64e1c8a8ccde03137b021f9f3d220e2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3142]: 8d6519977ac52d9dfabd6b7e5d0ad94f0a0639cc1d49f4b29780d6655ee9ac06
# AUTONOMOUS_TELEMETRY_CHECKSUM[3143]: 186108cbf26f329447822076471f2929d71ae411080d061566051f63c43bddf3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3144]: d37770f0a8c0c26c7280753a7cd718afbc86af098de730ab7f81dc94c3a7f1da
# AUTONOMOUS_TELEMETRY_CHECKSUM[3145]: 79796d0c3a730db83d9ce1180853404d91330af6b5a80c5c19b80741a276a9cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3146]: ad0b73eb0f7da9265e458e6c308af5204d789461dd7ae260edf81bf7f6d9bb97
# AUTONOMOUS_TELEMETRY_CHECKSUM[3147]: a9ee5b74dc078edd6053044fabc4102a41094a77b4eadc646d5b3839d0bff3eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3148]: cebe5ce35c60889acec7cc6d93c77527318f87ef4e5ac20433ebc5f925f0c780
# AUTONOMOUS_TELEMETRY_CHECKSUM[3149]: 5bda02e780f3dcbada6ab9e2a7eb7945bf6445a4a9bf187a8712644a6f808754
# AUTONOMOUS_TELEMETRY_CHECKSUM[3150]: 1b300adf4fb97ac2fedb7fa888504a2bd321763c6393e96434666d79d7d082fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[3151]: c817ae20f9f1adaa1f1068814ad3c0b6a5d49febf1ba6d7e76690f87e66bc583
# AUTONOMOUS_TELEMETRY_CHECKSUM[3152]: 98ad2653b4257a802a36fc3b6cc89a7072e5afd20842cac370623bdab1212800
# AUTONOMOUS_TELEMETRY_CHECKSUM[3153]: 7a8dc2868a9e7f3727b544f5122bd21b29ad8aa2b261c7b39c1742fac1572a27
# AUTONOMOUS_TELEMETRY_CHECKSUM[3154]: 89aa6115529bb103328e829b496c45ae5e97a437e5c8a2d297f491b7eb51f8e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3155]: 09fbbdb035901bc2751532f6fd54f46ef5bb5b75fcdee59777b4764432bca903
# AUTONOMOUS_TELEMETRY_CHECKSUM[3156]: 365a4d4b340b7c9a23e18e53c8c9d61f9653ddb2e87415ccc7220d065cd3011e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3157]: 2f1f537591954ff3f16f65ae08f5ff05fc2b38d5a1e459a54b15576071dcfdb0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3158]: 606d388b120c0d5bc0de57d0125185a9ba5daea2737a693b2afe1ada36ffe31e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3159]: 66875c762022951bc2e26573648b04615daf1d527c36f55a1348857d77a5b0b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3160]: a9d4b347802bac34af9501d4fa3580f0797ab15b3c2438adee382a98d84fc588
# AUTONOMOUS_TELEMETRY_CHECKSUM[3161]: 3a23453c01f17488bd41343f4c122b9bbac620f4e80c5b5f94d376315e9574e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3162]: db57b1950aa0d8cc1b0fb83586079f99fbdfe9965bd779e0f989259a23142e36
# AUTONOMOUS_TELEMETRY_CHECKSUM[3163]: e8422d57e1d9ef63d1ff2415c10e5617a6847114d69ead338a93613486858629
# AUTONOMOUS_TELEMETRY_CHECKSUM[3164]: 371b73095ffbe11f2d694018081a7fe982cfc1e40f03184537397f472dba4ae3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3165]: a91bbf44e645f64337b0d49f545f864ccb2ce1cee2d1c4dc133ca62fdae5bdf2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3166]: 4db31ef83e3383d9ed44c46d8de4dae14df56921a7913d8e3c35019754af2aa5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3167]: 7dda2015961a34d8c149cbda8f8d4d5dc04cb7a551bef19d12e49f3e79e94857
# AUTONOMOUS_TELEMETRY_CHECKSUM[3168]: 095967b702ddc4df2c0ba3d072cdf01c4f04114a96a02e6555a5cf498548a9e0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3169]: abd447702e5b9735724075c3410fb33526e2a4d85230b56279910121f5959794
# AUTONOMOUS_TELEMETRY_CHECKSUM[3170]: 88e39c30dcac60b1cb6f774c8fa6922a19a1c64520a1b0d8a0928b829d2f2369
# AUTONOMOUS_TELEMETRY_CHECKSUM[3171]: 37161e1acaad57e0a969c5d2e7f9535781de5b3b5c3d7460937cbd6ed3cfab12
# AUTONOMOUS_TELEMETRY_CHECKSUM[3172]: 110ea8c7ba037c40428a8c416194199392c84eb8ed279e39911225b50452c23d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3173]: b6e07deefa0b2f0dbd1ef27be121156895e89f6ed3985fda5d1d1963c70b1160
# AUTONOMOUS_TELEMETRY_CHECKSUM[3174]: a4dd3518d422b3fe22f34698a4c305eb382917d450939ab554b7033c1e4fd4b8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3175]: 6e8fd09b6a144c1f6517266684a78079b2f817f3e9e654de12ed5cc770a7da84
# AUTONOMOUS_TELEMETRY_CHECKSUM[3176]: 2eb992e68febd39ec48084a38411dcb613a79fac4b4caccdabbda56992f2670d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3177]: 3981d69bcc8c70feaf481ed08f9663e41eba5745b45d82f96a96f6daf82edc05
# AUTONOMOUS_TELEMETRY_CHECKSUM[3178]: fd530adb93a5e1ce9df61151d148289ba8f438d4d72c92db77e7ce4f2ce940d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3179]: b869761957bd17b4af1c41cdcf72dba2700d0ab2e503477b1015bb9e9fb11761
# AUTONOMOUS_TELEMETRY_CHECKSUM[3180]: 82db1bbf9c2c080c7496a1a30efc3dca8370f730fb2a8e3fd31c60e54c69f541
# AUTONOMOUS_TELEMETRY_CHECKSUM[3181]: ec59d3b5f0060a75304f8f72821eea6db4f385d474fe8a193c0f56d3bf632bd0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3182]: 23eb1697aa78922c8d1e92db7692da68dced98e94d37eef914bf829c3478ac56
# AUTONOMOUS_TELEMETRY_CHECKSUM[3183]: 769ebea6221721d1b0d06f806401bc4c690c02fe71933afa62a2f5dddc4962e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3184]: fb306caefd9d8b59d6c338368dd8c1fc0796ea43bec2f23466eaf951999df687
# AUTONOMOUS_TELEMETRY_CHECKSUM[3185]: cfa2f844e4844cde821567d132803eb39269b45bbce49fef9ee44051733aa28f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3186]: 028b49b205d24643bdccc8ceb561a8df4d73895c8d87c2632d85741135d1f4a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3187]: bf4439bc99e0a1dd2a82c0ec85119bb6dc7eb98862b4ae584e78932077a68811
# AUTONOMOUS_TELEMETRY_CHECKSUM[3188]: 7ac22a8f9b1df17050876e8350570041e7e2e3e42f0ef131587cb0e458b2c524
# AUTONOMOUS_TELEMETRY_CHECKSUM[3189]: cc3b23b4fc33eae7c5e03ac265e46fa9ab95229a2b84c2044691d670401d323f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3190]: 007e15e2ab5f2cea8abe120a489e39cadda9791ada7b5c172da46d0af45b79d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3191]: 9c6480712b0506bf3f3df20c0f8dc82819ed65e1518a1b62b6b67dfeeec62007
# AUTONOMOUS_TELEMETRY_CHECKSUM[3192]: dbc43476f130b32d4467374c5e998976c7c078a9290177fcd664cef01c15f62c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3193]: d466b31909a74837e2953b7b7a5707f94fb3bc2616d6349eda2e2a3aca8f47a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3194]: de10318b624209b157fea6cbba1ffb8eebda4cbf98b35f3cadcd2e42d7897720
# AUTONOMOUS_TELEMETRY_CHECKSUM[3195]: c10fc499294f563c3621e33e7d7dc8052099868e6066f65d8f8ad7a1a0713007
# AUTONOMOUS_TELEMETRY_CHECKSUM[3196]: a570bce646cef05fd0ea9db6437ea54a891c2442fade2fdd1124922d61aff2e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3197]: 6e2b48853003bae2ea60271c7ac4dc491dc5540d15636f864af60212ce4711f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3198]: 8175d4c43123e7d6c77d4226990ab76248512cc918a9436e4eae7f90809bbfd1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3199]: 43c8b641a53861b72be099370c1e369c07bc0c673552f53b05c2f826ed8cc85a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3200]: 498d078428181e039dd0f80c294ce6ef75839d32cfafb103d65317a2de85c88c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3201]: 2b918cf1cc27e84075cd7f008d9a9989a8a139ad919406fb9171fa90c381b56a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3202]: ab43852bcd1ffe1426b3034de7a179c34cdc2aabddfdbcdc8660f228366679f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3203]: 332b16808f0aa979ca044f0aa2a8fdaca74e3572144707c2cf8699d5a1d3d54a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3204]: 8dbee7dcc7038485d2516f9aba31e064e6e0c4679d7c66cce868faba42b9343a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3205]: 5a35c635099f4b223337a69e08eb656d45873a52af480912eb355727d59293a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3206]: 380ba8d6e56d164690e3230d04f8a9d26692ae18263947999200f4e924527fc2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3207]: bd124e68a928b3b9c96b9cd9d3c6cfd6c70161198dc0cbe2d4304dadc8ddafb2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3208]: 23144006cdbbbdc4393421d86836ca6cd43b187d0add980612b387324f206af7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3209]: 0c3931fa0802dfcadf4fb0428a5028fab9e0e97773867a7ce5f42b8d3746754e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3210]: 77a922b9332b0c7f6c9354dbb0a11e55c727e8c2185aa06b025c1edafd649274
# AUTONOMOUS_TELEMETRY_CHECKSUM[3211]: b5a91a404f477ce01e4c1d3c3c05aa446c5c49d1b03d0288d1282a8b394724a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3212]: 0f8937204a6ff013b43856d93b34047547017cb0fda82fed1ce6f8c28f15f6af
# AUTONOMOUS_TELEMETRY_CHECKSUM[3213]: 56ad0b28b86de3709328c1fd23560bc3fa89f9e9a130b38ff51ce2ba5562b749
# AUTONOMOUS_TELEMETRY_CHECKSUM[3214]: d11072e917fd5dc694240e31d12ee0d4f2ebe65436a62a536929bfa4c11e8b83
# AUTONOMOUS_TELEMETRY_CHECKSUM[3215]: 9bb1ea187ab8af537715659ff75a3adcf6e8dd24e60e88fd39b515f882ed5cb2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3216]: a49efb0d2627f8e7b3f2efe017b01ec47cfaf9928786042378f5871f93adb1df
# AUTONOMOUS_TELEMETRY_CHECKSUM[3217]: 88b33e3ef7f9a2a2ce03b6567be9d254ba632e34ff96ca31eea4753dc0d5f64f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3218]: 9b9759422745999ccf5dfc81703f7d032f3d7884215f380c389e1be8a78c1f5d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3219]: 8485370ec07b795691b6a63e1906ff3efe7380017009625ca7d1fcd78793a158
# AUTONOMOUS_TELEMETRY_CHECKSUM[3220]: 01955563215b5a2e2ee2d23fe30e8a0e9dcbb9390680dcf0a9a198cfd0b4ff8d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3221]: 556950ebe4d9507ff9ae629c73133fd3842132c11bebcb02b120af1159097548
# AUTONOMOUS_TELEMETRY_CHECKSUM[3222]: 8bfb21c1dbe154f941def52a11a75f4b11ee49e17241efeea6583728e7318bac
# AUTONOMOUS_TELEMETRY_CHECKSUM[3223]: 34f6a9e439fdbf036f46da1a4406f4c86a0a7c2a1827bce66579861cff83120a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3224]: dfd61375b5dc05746e05024231631979be2f3cb8cc5f43b6ca6be7bb716b9938
# AUTONOMOUS_TELEMETRY_CHECKSUM[3225]: 2ff8ce5580cc5a0128b92500caadedeb68eb4adb2ea98863411e0c310ab2f91f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3226]: 484d76610fd999301f374a845c716ecab57852cdb54da9086a5fb216f42cee42
# AUTONOMOUS_TELEMETRY_CHECKSUM[3227]: 51f985675cb77cd8affc047f8055889d83cdea3f12f6572ae8dd882367f4f001
# AUTONOMOUS_TELEMETRY_CHECKSUM[3228]: c3a0bb116ed97e15ee30b29c5024fb024b01fb2618515a2e51b595a8b5dc9f86
# AUTONOMOUS_TELEMETRY_CHECKSUM[3229]: 4271488d14217e3c3a3fd38636bd6ddce3f7e5227c8577f2f32a909102ed3be2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3230]: 0ad4df4046afb3d8a2e23472bcdc7349bf5c4994e388c80679799139d4ca411d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3231]: 06c1b190fd510f0b9f40787be1ef901f15bbcf28dce85707e2a19e45982a6a40
# AUTONOMOUS_TELEMETRY_CHECKSUM[3232]: ed2e799c54c393e5cf9cd6cc153ca4c0b99de8679b85ec41e76cd64ee514ab24
# AUTONOMOUS_TELEMETRY_CHECKSUM[3233]: 01b863b9bc4809eeae5474911542e3916075761a60746e457e402d27dc665a40
# AUTONOMOUS_TELEMETRY_CHECKSUM[3234]: 32ae7c1309a2af73046b74df3d420b660c9c602f315143ac0417e5e008833870
# AUTONOMOUS_TELEMETRY_CHECKSUM[3235]: 38b95a6ea068966df2f214b090bf72ad83a8dcb3cb2f56b9b8fc9133ce3ab588
# AUTONOMOUS_TELEMETRY_CHECKSUM[3236]: 0ba9562fc06a9632ecf1a124fde0df99303d68f968f86c0931cc030ab1f3f731
# AUTONOMOUS_TELEMETRY_CHECKSUM[3237]: 54928b5be1351fe2f8907d94ad742cc9542fa93d46794be93cfb1612cdfbc2fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3238]: 6f0861528cefac119db30bce7d1906c7e84b82d38c90ed86a433814f2aa4ffed
# AUTONOMOUS_TELEMETRY_CHECKSUM[3239]: ba6b1a444d76f43bfffba8b14369b7303536d2178feb311dba61189488446f2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3240]: 1f0460962f4b7e6e8ad4531edddaee37dfeac97fa4a276dc24d0eab423219ec8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3241]: f4f7ef8886d9a7b0cd4daee26d10b84061395b61da549d859d30d018c32d7fa2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3242]: 5581f197e9a35a2e9aa9c26a7820a7129913dfba9dbd406bab530dd29e882fa4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3243]: f5f54d62711c91dacd0c7f8a38d7a519fb23012402512dbd6517cdddb6f32b81
# AUTONOMOUS_TELEMETRY_CHECKSUM[3244]: 0d3db87febf6c9dd886078aafff0a12d6a7f4cd9b6fe8158542fc0b9769bd510
# AUTONOMOUS_TELEMETRY_CHECKSUM[3245]: ea888bdc22d7eb7d1c34003dcb948663e21a7cac3e19106c16c0bfcdc21868ef
# AUTONOMOUS_TELEMETRY_CHECKSUM[3246]: 4fa5fd878f3dfddf9227e8051fb6178d458db8e14a1f223f021596aeaeb14add
# AUTONOMOUS_TELEMETRY_CHECKSUM[3247]: 7b7af6480b1510f33407b53aa10ed6ba5db5f09b1b2544cdd7faf96e09e03154
# AUTONOMOUS_TELEMETRY_CHECKSUM[3248]: 434390f819b82b86adaaa79e64e367d7cee8e13a20c0e7215145e1d8c6594c1b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3249]: 468e94bd4395083b221a98b1726e2335f27fcc537d52e9386a801a7209feb87a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3250]: 9835aea0b8333a1a6a0dabd2e489b653b87fd2327dcebfc28dd0fb8e06c11c51
# AUTONOMOUS_TELEMETRY_CHECKSUM[3251]: 20f56a4f3bb7eebcfc990431737434042ad35aa4ec96ed7add7d437ae2b64ca9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3252]: ee00f494cffaf1a76be12d6026c6ae3d590de978ee9f022fec3219fa37694816
# AUTONOMOUS_TELEMETRY_CHECKSUM[3253]: a50d40e67670fce38e7215f13f571514647df56ed1d4739b248c8052562a898c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3254]: 2bc63418b9963bd556110464a74329a976012ff1ec26f978936397c946771373
# AUTONOMOUS_TELEMETRY_CHECKSUM[3255]: 7018f4b9ebef6f321d7cb26adf27a10b59b24f12d0b20af452ab2294c50bae4b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3256]: d3712169dd6173eea1ba1df46a60c95edbae1e72451b3a904bcbbac14d99d258
# AUTONOMOUS_TELEMETRY_CHECKSUM[3257]: 3960601c33ce33e02a27d95b3d1bab4bf724dbb33ffdeb34c18114a95a3c12a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3258]: ca9e00d72780ebb763eae953ae19cdfecb27dc2dd45d5807bd9aad54ae3d4bb0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3259]: c5e2fe91aae7b6bc6d1b66770d810935359d6d98656d1fb51d5fbf7a8d4f3972
# AUTONOMOUS_TELEMETRY_CHECKSUM[3260]: 9bbeb66636cb5eced920d81afe96f3f7c88969be4cb80a2171ab6fb45e0e15ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[3261]: b1309999fd82f77a71e923f0e4f4dc04ec1ce03cd96d3fc91ca6a99225cefa0c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3262]: f658934fa87227474ffa0f2e8f3f214d14e18d01aa0088235c0666aa592505c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3263]: 33ca6508ed55ddb2d458f36a9892f678a45b8f4791856d219b46b46188c2825d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3264]: 33f23d4d2ed8f478b52ecfe32aeba9563095e2c0e0456df35da87a519e640c6e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3265]: 78aece3008c15a0ea4897b1fcd98ef694692fe37e196148e35d99fa06064e863
# AUTONOMOUS_TELEMETRY_CHECKSUM[3266]: 4bf37890f3af2b32ef557d231a38caf517d798031b94fb8716286f0bcb743ffd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3267]: 2a3885169cce0a992c02f86b19c813a066b4250ea611fc80a7b0fc4aa46ded01
# AUTONOMOUS_TELEMETRY_CHECKSUM[3268]: 7d5af5e6a0354e6d1e3d88cea5e00ab8638c7cbfb20537616b37d8adcfca645c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3269]: ac60e89a186fd24aea1aac4d76a2c6c9486efdc45826df6c38f4c6a8f1ac5404
# AUTONOMOUS_TELEMETRY_CHECKSUM[3270]: a7a2504d14c415ff607c45155321aa0e3dcd8f58c3a9a3b54eba8723a68959e1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3271]: 13609f6ea674c185cf936ec08a9131be03626ccd178846a412951766d02e188e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3272]: f1655111a36fd5c289ee2180503af3637be8b47aceb9749ed7018b89c99d8340
# AUTONOMOUS_TELEMETRY_CHECKSUM[3273]: 1c2daa8c1b4ce9ba64e6229b936c0e00ea46a3be4e51b44ce4529ad0346d59be
# AUTONOMOUS_TELEMETRY_CHECKSUM[3274]: f61226e7bdf3f2ce62f9f765aa66151f16e09c42866c7e4daee6e7a15ec3f178
# AUTONOMOUS_TELEMETRY_CHECKSUM[3275]: 2d8ff2e9402a30878bbf50c2368eae1ed104707b441d25a194ff81afda0cb6fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3276]: c0979baf1eb4261923df17ef5ff72453486756f2a188947dfd5a61a6bfdd4929
# AUTONOMOUS_TELEMETRY_CHECKSUM[3277]: 6cad9b3fc5386d92dffa9e1954cf6fae541ccaa76acad03c93bda418c6134162
# AUTONOMOUS_TELEMETRY_CHECKSUM[3278]: cac7b9816039afbf30b82399000e199437d6a8bbb89231db65f1094658c10d15
# AUTONOMOUS_TELEMETRY_CHECKSUM[3279]: 17761f1a8e21e73b17817b5a24064f2ece11562bc93c882dc24e0dbc5ea96dd4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3280]: a4213ef775171158918ee312a4aa44378aee8b713d240f196a9561c3d6eb02e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3281]: b37d579f042025cf6779d06e4a01ceb10f3dc478dc29265628cb441dd93a9d50
# AUTONOMOUS_TELEMETRY_CHECKSUM[3282]: c4ecb770b537ae5a29e3a2eea183d3a29cd05c507445b0d8033af3ca644c95b9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3283]: 4e317c614f5da051972f400722b41c015161aef69e09234684d24c4c8166ee58
# AUTONOMOUS_TELEMETRY_CHECKSUM[3284]: 29b1a61a2e03b37fa3326fbb1b5781a160ba52e43ff9393917f644954f5452b3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3285]: 997d03ac74cae4e83513cce87c734d6a3cd73f53b0c2215eb234e47ab125e6a8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3286]: 004ab99dc0bb585cb7ab3075b74f11c3d6c3402e9046337c39e088124e4a21e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3287]: 3de98cb9c53c7426a13f5dbae88522257566c15e200358f6391236c787d3ca51
# AUTONOMOUS_TELEMETRY_CHECKSUM[3288]: 782cbe917f6d518a10892e7f653d7fc1de8e2f159dddd077dd495ef66a10e1a1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3289]: e5b68394b71ceac68b431f80fb7c55591bcdaecf5b5216def7d7ad8892c94562
# AUTONOMOUS_TELEMETRY_CHECKSUM[3290]: 0d29a4cf964c2cd0c7e43968bf3c899fec3a1e8f6684659b81415536b1496734
# AUTONOMOUS_TELEMETRY_CHECKSUM[3291]: 1753935da7c0642fe4cc916e15803ea07405166b7e4d1a8a67ff9e7a32b23db0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3292]: 13837ff1633582a83fe298167a8028004d31d8d394f3346af0fb3d2bf0c967af
# AUTONOMOUS_TELEMETRY_CHECKSUM[3293]: c22230ea0ca087b6557291c332319c0a266d2aed33e4b37eb6f1930bb0b6bcad
# AUTONOMOUS_TELEMETRY_CHECKSUM[3294]: 9cbe8e54e4e4160cc51b19661743b26b627d850cb1cb32027925f0f61e58b56f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3295]: 4e51021207805276dd9f999a96b30a994b9056010c0919d3d282a756d8a7470f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3296]: c5d22e82992ba32fd5ba51a10843b3902082a32d4528a2f4362b3142b934b33e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3297]: 0cac999febf1088152f102b287e7d16206ca9a36a12293d8856fc9d2236c146c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3298]: 02b8dc69c06431d6c1e7185730e67a9bea672c4114e2f2c1aa5619c4f2d95c33
# AUTONOMOUS_TELEMETRY_CHECKSUM[3299]: 0e9bf473933635a6f2c368d11cd64e022e05badfea86bf06bf24635d333eece9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3300]: 5c583e2c53aab8371578478a4e04abe447983355ca999104ad1caa01bbb55c29
# AUTONOMOUS_TELEMETRY_CHECKSUM[3301]: 6bfa9cd5de720b5794c14e1b510e1208bf1fb06632cf2364b16f0dee29a29443
# AUTONOMOUS_TELEMETRY_CHECKSUM[3302]: 3ae1a0048409019621b871c53eb620f732b32a4113218657cabd830e67dee206
# AUTONOMOUS_TELEMETRY_CHECKSUM[3303]: 78bd619a327239af0bd3607b542417b835f143ea7542299c7e6665ae1f0c82a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3304]: 744b98fa70142d789a3da7182cf6a9a71f686ce1dcf56fc7ec997d72a03b9a16
# AUTONOMOUS_TELEMETRY_CHECKSUM[3305]: af5e949cbe54487b494854050fa3786db9a7141486a7ecacd3be8d639e6c57f6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3306]: c2aab12b9c499507cb100d8fa977aba640a95f77fdae8dcf48ef92b0569397c4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3307]: 31fd58fb0d4669b6bfbebebab409b9430bbcd958851b6411f6cd22bc0b936994
# AUTONOMOUS_TELEMETRY_CHECKSUM[3308]: e43c2004a27ef072bfb1ddd142b29cfbec6d3f8c95b282de06343c8fb6f9b74a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3309]: 98cab8c711b4027804e10791991dd1c00fda6bcf3667dea885623e82da609f73
# AUTONOMOUS_TELEMETRY_CHECKSUM[3310]: 431d205e07d02843e24e3fd1efab35dee4f34a87e934b732596acd82b5efb1d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3311]: e41bd0613f0c61e06da31e456849840cdb94bf71f6d56d4faabffca8b3b3537c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3312]: a6132e09b78330f2218764f10f8ccc2c3ac3ee9d6f0f2489284770414f2d84f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3313]: dbbada935dfeb5779799923a00a80ab003ec14230f452ce93240abb043272a11
# AUTONOMOUS_TELEMETRY_CHECKSUM[3314]: 9f57947c9baf0623d4a01091b0aeeb468af06432d413ad43682994ede5da3b9b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3315]: 442bfc251fd888309c2a2b9a553e594da8b492576fbb599b0f9b0c2f4936e68d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3316]: a909efd45ae69157df25a7006503236a559aecc53503e504e2dc149ac3c59e95
# AUTONOMOUS_TELEMETRY_CHECKSUM[3317]: 4ebc1f1339de0fd39b8f1c7975be5230572f01179c4cdedb45e500e652fa6d38
# AUTONOMOUS_TELEMETRY_CHECKSUM[3318]: 5c6790e276c5461d80414c816fb0cb2ab290a27649d8bb6ef14540d712afe3f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3319]: 0a88417363fe57629655634884930fa26d9d8fc13ef143819d18239277707812
# AUTONOMOUS_TELEMETRY_CHECKSUM[3320]: a7ac9bd699bda6ff7874f17a253bc43bd5d4fdbb9dc8b75896128150eae0a516
# AUTONOMOUS_TELEMETRY_CHECKSUM[3321]: e954a9cbd5c372072f337a5b922ffb4c3ac024874c5c7c4d7e164985fc711160
# AUTONOMOUS_TELEMETRY_CHECKSUM[3322]: 595a1307bedadeeaf248e004e128c712f382c6f2f42ab5be6aea55b530665e64
# AUTONOMOUS_TELEMETRY_CHECKSUM[3323]: 781d7444c29523eccfd1f554127c5ee8a86de2a0b4c0f0e257acf633cfe24e20
# AUTONOMOUS_TELEMETRY_CHECKSUM[3324]: 9ec6dfd3a7313926f72b8ca40157d13338c9c69c5c7b016bd31aeb9e63225d93
# AUTONOMOUS_TELEMETRY_CHECKSUM[3325]: 553dc726fdde54fdf36b21c4bd76c7a6aad4f307869e6e77b5aa9263ec6cae4f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3326]: 8c3db22fe855a458a8b3cdd4d87bee7f8e22d24ebc6fa550bc690c2167f83c69
# AUTONOMOUS_TELEMETRY_CHECKSUM[3327]: 028efa8369760ffea5bb99083db9f92a10d4c7a3f8885b1702c8b5bdc2bc9b26
# AUTONOMOUS_TELEMETRY_CHECKSUM[3328]: b651819b068c73d1f31249cb11a3ac85b65f06f6a69bd6989281376fe97a6ded
# AUTONOMOUS_TELEMETRY_CHECKSUM[3329]: 57d3125904d59cf6ca8ee22c03e1f4a64d9aee1d2c20c4a93df25c8cdcfa84bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3330]: f0b810ecabd07edfccb8e23acea7d7ce7092d820e1ceb65a7322f61f27d9c536
# AUTONOMOUS_TELEMETRY_CHECKSUM[3331]: 9e2d68bdfe70598ffb19f8850e60b70699da9f18f767bc6c624fbf30417f87be
# AUTONOMOUS_TELEMETRY_CHECKSUM[3332]: 59739b88d213404765812d47da49893d0badd8998c15c18c7ac05a09864eba98
# AUTONOMOUS_TELEMETRY_CHECKSUM[3333]: 728a8d8d2762da9ca62bc344e632bdea5cf1219d1578e4465ac83749c7d7fdab
# AUTONOMOUS_TELEMETRY_CHECKSUM[3334]: 80c5b729a68835bddf4359d6d0b271e39d2b088c44daca1191dc95090145637c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3335]: 764987cffa7111140121f9cb6176eef274d3f2fcd7b3bdf5aef1cb84b4d81bf5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3336]: 17a2d93ac4313bd1f721079113afa4cabbb04b864c9bf6d7416c20394e83330e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3337]: d196e92b67e22b46e0baad9422ca7a6cadfe7b7372d4a87b7e596eace6bd69b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3338]: ce8114a9c90dcc466ea366b738d8b456bfa6c1ee39b0232096ff8a655dbdc85d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3339]: 17ce3eea4946d099c1bedeecf2f3b6e07c2904206d6f207cd178e138050d2ac4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3340]: bb909127647a940bf1ee1936b349b3e3008be078af2659f991e404d438be16ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[3341]: fdc3cacc71c1524b73ac66772c94e3116af54b5e60b55d7b7ddd8a2125b365f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3342]: aaa7ee6776f93d9fbd5c35ca5d8e37b62203cf767865991d7f1b54eebe03c5c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3343]: d6131fb4017a5329c7be88d7cd38669797390ae2cfc0b6664fbb1b022a636475
# AUTONOMOUS_TELEMETRY_CHECKSUM[3344]: 002286475d69cb4af35c707ee603c9ad131378931610dae5ff27304932bef723
# AUTONOMOUS_TELEMETRY_CHECKSUM[3345]: d4004f0764def56e7176307702c2e0821ee497f146dc4e7bb132165624df261f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3346]: 11ca71d97aec33e0bb651dc889e30cb3a7fbd8d5198a04b650d1920184ef1b9f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3347]: b444899b55cd20ba8996b0068edac24de5fa591b51f3b630306aa030b682b0a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3348]: ec7ae66a70b4018e23cdf7f9ff13c73dce9720924d3437afd55d7462daa76062
# AUTONOMOUS_TELEMETRY_CHECKSUM[3349]: 90252dfad6c7818de5b1c546391d29a070bb3735c4269b9eff7cc93294dfcff9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3350]: 77029584801563ab7b91d32fbde1296526cff79bbe18ff52819b48e3cd2b0dec
# AUTONOMOUS_TELEMETRY_CHECKSUM[3351]: 79d3ad30b2ce5b21e68817d424ef98c9504ac92f7e0a99f69979730676cbf271
# AUTONOMOUS_TELEMETRY_CHECKSUM[3352]: a265c7736e724f57f37e1bb965dc8648c0a3a6293a99eabd2b59236068854ff1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3353]: 91a65e7b86fc9205156c138b9d760c3d76920aa0372856bbf63f179a7f4e0e6e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3354]: 63620f80e868ca9e660aab096b30e73bf70edc7b031a803140f6358f7f362401
# AUTONOMOUS_TELEMETRY_CHECKSUM[3355]: 0196264c6d1432b7b953ad1284bfdbda221f9e204d57f7c887ad5aee85b5a71e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3356]: 219b21cce6532a0e373be92040ec2f55db8fbc1cb4bd1b79550b22bd05a35a76
# AUTONOMOUS_TELEMETRY_CHECKSUM[3357]: c86b9ab3f96855e31ef21876edf8ef93679ff32c6a437a268c4b1fa60e892ca4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3358]: 328a166c4673bc82e882fb89fefc21851fa254ac90d160eb65efdc0590659732
# AUTONOMOUS_TELEMETRY_CHECKSUM[3359]: 158175f41fbeda8807922ac46b9ec9a7e1a906bfc1cab80dec12ccc7d153d120
# AUTONOMOUS_TELEMETRY_CHECKSUM[3360]: c5ad51db57f7ca927cf921d27e7da09d840fb8d26e6006dee0f22e29b9bf31b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3361]: 8a5b16317361f21297a5a5bd3a5a25066eb986229e9cc396bea4c2f2203386ff
# AUTONOMOUS_TELEMETRY_CHECKSUM[3362]: 5f959eb3187956e14e0d366b6615a0d1afde10907584bf9c3b2a72b0a622a037
# AUTONOMOUS_TELEMETRY_CHECKSUM[3363]: 2552898a71e0fb7a0735242bb408db53d933e93ff3d21b9b182b32349af59d02
# AUTONOMOUS_TELEMETRY_CHECKSUM[3364]: 7d0cf09246c148f11a94be0583d3e4d5f68b42bdaa7095886a1fe574099af947
# AUTONOMOUS_TELEMETRY_CHECKSUM[3365]: 1a563ef75edf7c39563575efca91f61baaa4ac60a409ee2a671fc3478401cb6a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3366]: b33f313bec7bebcd208b813f8ff15900a37d17000fac66c62fe087954a3cfbfa
# AUTONOMOUS_TELEMETRY_CHECKSUM[3367]: fb1ca13a5af2e86f18f32e527ad9d1c94e81c0203ef70e7aeb19498c2e4956c4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3368]: 2a14d57e9a76c5f855ccd23118d6c95e7826dc00fac0dd3dba7bf556f1690b77
# AUTONOMOUS_TELEMETRY_CHECKSUM[3369]: 7c05a87a4d94053a7e002595cc934a1663c820cab9ff5f595a966ad080f8ac58
# AUTONOMOUS_TELEMETRY_CHECKSUM[3370]: 78ce0d7b4f822484779ca8a791174cd8268dd4fbcc6bedfc31b2084229ae4509
# AUTONOMOUS_TELEMETRY_CHECKSUM[3371]: 90aa5e836196bd906c592980951b9c3ab14f7c366980557eba2940c8735f98d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3372]: 2a2b6b58ecabe012de643648baf3b2cd3f3ac4d3958344a444aaf47c5acb0878
# AUTONOMOUS_TELEMETRY_CHECKSUM[3373]: febf5e93170fce01e2c2a7f51343c65bb3dda8aeec4742c21ab70f029a92e27d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3374]: 9fa23a827914e900c39f508eae05b46cb497cc116a5c36bb732cc20ace7f768c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3375]: df2f7f2a5be53d246862b8babd0b773bee3c5c09ee83c3e4faa4e8654fc3d2b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3376]: 96b41650a494b51746c305f39e99fba5fab60b293bbcfc296e95dedd72ed1847
# AUTONOMOUS_TELEMETRY_CHECKSUM[3377]: 301802bbea2051140ca345af1c20a8dadb0b054d212e8cd3d6b7b98ac00c9e78
# AUTONOMOUS_TELEMETRY_CHECKSUM[3378]: 0a16f3c4f5688945806da1fcb4a50a8746a28266cfb13497e2a80af736a82723
# AUTONOMOUS_TELEMETRY_CHECKSUM[3379]: b86db00f18b1985130cc50ddd71130ba6ef21fda63c383f0dab55f097e1718fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3380]: 227e9e52314af5b3d9a0a672efe4e15154ef07a899445dc654a43edb70cb102e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3381]: 64fb6a1753953b01719e253ab6202e7e767a3ce5a233516039b4fa535ce76f0d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3382]: d5fd2bd65efd38437ff38f7c8bfdecf66a1955f5708c2d739889b080a2611d24
# AUTONOMOUS_TELEMETRY_CHECKSUM[3383]: 742cbbf54939707381b74cd7ca9e7d5e08a39cc5dea7560c4d34938ea3d40491
# AUTONOMOUS_TELEMETRY_CHECKSUM[3384]: 01cd153d164cd313fb825f617b27e6e348835b7aaf2b1de26323f9bf19dfbd2a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3385]: c9e8397ef0505dad9d0d1fe629d8071e2db5314a457c80c12473d3114c4589d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3386]: 80744517c8f4641efa1719c182d18f3a81bc85edde36d010aa61bfa1f8668092
# AUTONOMOUS_TELEMETRY_CHECKSUM[3387]: 508d6f45da28c69fc6bad695f50322e71c12c42bc1d91b8f66300b4241a4f7bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3388]: 5d92121c44c8cbbe7f02d8bc559d414e5f3223ca53471d38160e56d4a6f5244f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3389]: dc065d5d9ed01fb82cbcd9d8cc3db837f3a18358f22ea047a163dff024027c76
# AUTONOMOUS_TELEMETRY_CHECKSUM[3390]: ce84503c6390de740ea2b47f74c98e9f11afe8d6b7356041fcc66784437b4df1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3391]: f5ac6c02dab20792d52eade471fb55ff8c7f579fb071fcdf801f6807caeb3e6e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3392]: 1c97889dd6b42c5caeca8db7302ab3a08af71021b5932ee66114bc0a9cd008dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3393]: 4431725df359ec4d831c083505589aa9d113e3455c35221aeb31a8f2da91b1c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3394]: b8440863c4004d220b126d0a78dfb24f79214e23b0e9dd0446ec0be6a7cf1756
# AUTONOMOUS_TELEMETRY_CHECKSUM[3395]: c3bd7479c72c7804e7d34eb83af47360528dc880c4cd1cf29895bdf824f0aa9f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3396]: 92245e08df703ff86b5e947203124825b856e5cb329b40992eb66af836d22c37
# AUTONOMOUS_TELEMETRY_CHECKSUM[3397]: ec7e9fb22b003734ad0b35ba38710d81c2254f4bfad0a027c407e09a19899d6b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3398]: e9b2437cf2fc18d37de8e3c8103849edb9e260de93c8048442c87839b428494e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3399]: a4fed3b790afc7a3818affa01cbf80abcdaa9a6ab142768d3b2c506e52f86fde
# AUTONOMOUS_TELEMETRY_CHECKSUM[3400]: a4dcc7ea62c5ce391ad8083f003283886fa0553e70b34320caf5c4a32bfaedd5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3401]: ee0f2bb418ef6c779282ca8b2a531873f9a675b669be58d977a8dad2fcbe82e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3402]: 1df78338ff72632201266b3adb5b0d50b864bd740266a29774c4a0b4d2a6d3ec
# AUTONOMOUS_TELEMETRY_CHECKSUM[3403]: c8393ab3f498d5f604f16daa8f3ba4a5c98ca1e3e39078fae8766677badd3d4d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3404]: 5a818b12843150a311bfd42bfeb9a1bd46b04683bde8bd067cfbe69920769b5e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3405]: 130d67ded4eb699fe0513f061137e00f2d92b8e53e0b3d9d50d84b87da589ff7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3406]: a90c938dd4fcd56dd6f88434828cd30f1e37a5a60a0f60ded091c56db15d7c8d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3407]: 0a2960cbb9c347d98d04ab711c0af6b350241d8bee9e60b2bb2378b997377395
# AUTONOMOUS_TELEMETRY_CHECKSUM[3408]: 41fbd0c32b34d28cd1bed6f7e460539b20daf0fb4cae91fcb6f8905418b436ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[3409]: 6a18caad788d24b287cccabf974c7fdfd135989fe32dce8e82ee956fba43a19b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3410]: 50d1ed951d0254309ec8de8dfd106c0c0a87d64b4067fac928c3c2a662dc5c08
# AUTONOMOUS_TELEMETRY_CHECKSUM[3411]: 38c517784793bba820588df7311ba16768646a629d94bf19d229b31fe7317ce2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3412]: 0af0f2a5074ccba5a1dfabb8fbb524b25b19cdd2c4ef94439f8a0831b1b6052c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3413]: 8a285976a881d18fd839c300d0d14a530ad73f4a7ca104a723f074100db96f52
# AUTONOMOUS_TELEMETRY_CHECKSUM[3414]: 6146a0872fb914ed62be8d821791ac5b95045dfc072c0314c9d5c240b01307d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3415]: 2bed17466c73e73cc495f983fc42db6038a74e74fc5ad8b4216642ec4d973b41
# AUTONOMOUS_TELEMETRY_CHECKSUM[3416]: def898f4d94ae7161836583d8bae4c6ead1617f169537d253e381290e1ad6505
# AUTONOMOUS_TELEMETRY_CHECKSUM[3417]: b414ace1a4b301473f84e728201d4fe374f1d7290589a64aef800b2061913298
# AUTONOMOUS_TELEMETRY_CHECKSUM[3418]: c99b84f485729ffae5c563fd3203fefe9c44f052f71c47ed52e656d5896785ef
# AUTONOMOUS_TELEMETRY_CHECKSUM[3419]: ed4dc891cd12fb8e0d8a8f7807c71b25466342e53b388e8aa4456d950351298a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3420]: 3dc523d32d555b2be5a766ca3569c62365f41a2785bd730674bf34eab298b608
# AUTONOMOUS_TELEMETRY_CHECKSUM[3421]: 41eed67884ab7626c0d4b23a13710a8ef9df541fd97fcd48d066019310d9a6a1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3422]: 69a81c88c6147b2f9c5ca990cdf958bc519d9e2559683ea63f897774b7ebcc2f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3423]: c43c7c5edbf474e3b6cc66a63c9a995ee3b3caf82b215078f03e4bd28f1d4cdb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3424]: 3dbb13c11104ab6d504efcd3b1ce938dc8ee500c7e9d51d738a9e4cee75079cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3425]: 661405355a5d187afde42e9c1717a3d46f709a49febbe59f8267c485a8b0eea1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3426]: e9f22e2c6dbb2e63ef31f140213e70f997c72d81925213ce1704fcd4319dda75
# AUTONOMOUS_TELEMETRY_CHECKSUM[3427]: 98e4555c37b1d9f05f758e34168169fadb2d5705c3d684d4cc4ca6eac4eeaae2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3428]: d62544e31c10dfba8e667764262c7c04d6dd68ddd389651468412a883bd8b24f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3429]: 11949875b4f044876c82c91afbb890113678a3c58c1228e9b64803317f697d9c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3430]: 145aaa787a23fae660ef2368e52306df80752b4baafb8ae80bd2ebc60b380c24
# AUTONOMOUS_TELEMETRY_CHECKSUM[3431]: f9a3b1b0acfe23666e0c474c56cfcf6bba9613c91e02c164f2292c4f964b15fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[3432]: 0759550cb719f1f78e3d7704781dc9bcc7d2a773113dc3a372f97f0e0a2d3e1b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3433]: f9382c14b42bf8ba5f2fc571f32fb0d834f137236b8e5fad55aebc7593626aff
# AUTONOMOUS_TELEMETRY_CHECKSUM[3434]: 2f13e90b4ac01e5297d980ec5cf66352ab2385f009ddc62584a6e201126be248
# AUTONOMOUS_TELEMETRY_CHECKSUM[3435]: 22e5650074e6cca211e73dec449266c0284c53336633ddb22518039c9bcc1373
# AUTONOMOUS_TELEMETRY_CHECKSUM[3436]: ff954552106412e4e0e5e3ffc9d7f35c7a9009b4d716054292f1d9f4449fe490
# AUTONOMOUS_TELEMETRY_CHECKSUM[3437]: c84ffc90433bdf52ef4505978dc959b51847084635ce7366b8ecc14c14b23bbb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3438]: c7581fa1fd4fb829133208faa398b694257ae93a9bc9236deb368571fbf06eb7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3439]: eedd50844f63bc4e154f7ef4b079cbfb27636c2024213a3204d1e42689bd9712
# AUTONOMOUS_TELEMETRY_CHECKSUM[3440]: defc836ef530e6618f63a2f4e34fa1cfb20c201df0c0776d9b6be7440dc53d20
# AUTONOMOUS_TELEMETRY_CHECKSUM[3441]: 3edc2de2c5dea97566ddd0b51990b6ebd2730cb0412fe38a56ce7ad422d082c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3442]: 1384fce31f5c9a4ed0286a1cdcb9ae5ed84cb0e342226e7f998423976245e550
# AUTONOMOUS_TELEMETRY_CHECKSUM[3443]: a9ac187a8d06379ffd309bd69907282650d85443dd6163769c19e8e962a4611a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3444]: ef31019e38cbc9d85aba8b1cb7e0f5fd781e63b40d73debc705dc9244619ccca
# AUTONOMOUS_TELEMETRY_CHECKSUM[3445]: 1c20f0ec2cf2c59ddb7af2c3b03b53485202a9b7b33ac837acd28a1860179029
# AUTONOMOUS_TELEMETRY_CHECKSUM[3446]: 75a2c9c980be6b52a55cdf6ec4073eb5ef1f4b3052c4d4493c5f957b51e0b747
# AUTONOMOUS_TELEMETRY_CHECKSUM[3447]: 4366b4ef3b665f9602ee36f2dbbb6ad8170ffaa117985c957dcefd8cc0a2cea3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3448]: 158789ac4e20f0cceac11e3fc27ae19600ea631ff07b396e33cdb250f7af2bf9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3449]: 8c03fb371d941dbb2b23c2cfb46088f8300cf26714f686de0b370a3c67126674
# AUTONOMOUS_TELEMETRY_CHECKSUM[3450]: f1e5aadbba09e810a136c330d08e8bd2374cfae7f0cdae0639da2d7b71236211
# AUTONOMOUS_TELEMETRY_CHECKSUM[3451]: 847908a41dd9e4e5db6573b354058c9f0c12a350647f14744cfa845751569861
# AUTONOMOUS_TELEMETRY_CHECKSUM[3452]: dbad8a0920e08c0866e77f7da6f623b728917ee6c7806549bdc0d8508ac12410
# AUTONOMOUS_TELEMETRY_CHECKSUM[3453]: f501374f7faef8379c9dd6c8f8b4530b064ea88692a2e9955f6e9a570bf14f11
# AUTONOMOUS_TELEMETRY_CHECKSUM[3454]: c42bb0def6d22c8c81a54e737581394d6d9ecb783f36d459cd6d3f5a7e45d2e2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3455]: 14c075b4ec5e21246fe1fc7cec05ceda88b72aba9fb1fb0769e492d01873e584
# AUTONOMOUS_TELEMETRY_CHECKSUM[3456]: 5d9a62252c7a46f61670d82742ffb812d36030cddbd1be621dd94031d0b550ab
# AUTONOMOUS_TELEMETRY_CHECKSUM[3457]: 706bc73b43d40e11fb231d3598e358a72685d5577d199fec6a7ff6e246e40b37
# AUTONOMOUS_TELEMETRY_CHECKSUM[3458]: 72cc7ddd5521ff5d82a7bc9c9b5ec5ac6b657dcb09f7fcf9600eaa4419a7edae
# AUTONOMOUS_TELEMETRY_CHECKSUM[3459]: 1e7859f1749b3f2e76a19376f9233e857ac15b199e746959075f9bc8792ba875
# AUTONOMOUS_TELEMETRY_CHECKSUM[3460]: 72d8da8ccfa87d26b8dcad3c2781e3d398485defaddd95e1310b4babc6d6212f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3461]: 7a53cb56fd2e495e75577c7ef11d63d44ed989f05ac81bee47ccf6407d4e2bf9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3462]: 2c031747fddad4148adb01029000f4f617428c19da0364485348505427a64ef5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3463]: 89aa9683afe4fe62ffd5d69becd09a9aa6b4a9a6d6d3ef308703da4d54680fee
# AUTONOMOUS_TELEMETRY_CHECKSUM[3464]: 3e6a6d5cefb402c5bb25c303bdd503fe4c420d80f798dbaf13c1a8f1083766c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3465]: 004b2e2415db1ac2c87be0f937d6af41a303b9fe51a42cbbf11071f9f2f959eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3466]: 1a2af4bc93d084ba189609e112bfff969903b5bc2e5dfba75b85f743544cef77
# AUTONOMOUS_TELEMETRY_CHECKSUM[3467]: c0c1fc079129165f6bb1a456dd95d79f44c19e8d700b8a2b184fa2836111a40f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3468]: 24083bd60ed73510f27f23fc26a63637b71e0c09052f9bf151b0fa6e229341b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3469]: fbb2fc6e73336849f835bed6cd0d9e780addfcc238aaf662cc72cf174367c6f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3470]: 10cc7178acba97ecefb5c9c0159ab3e31da1690c0d63ec91204633602a72fa3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3471]: 4fbdecd7c9e56308e930f06d43e544fe77ccd31ef8fd9992c71f8e9edf311eaf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3472]: d8bc7c861fbab37b8985c3e4449129a970516a5d2dfc490daf2225f34143c223
# AUTONOMOUS_TELEMETRY_CHECKSUM[3473]: 7bb42abe79789b11253d39e6f4e21d28462a1df081831ca59144c95b9e177f11
# AUTONOMOUS_TELEMETRY_CHECKSUM[3474]: 8cca171eddc006551a06a162f8606744ac4831e81f23c8672562fecdb8680d8f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3475]: 732852232e5d54590ae7369f37d6d6a14307b94cea4832df67b9fe29d769755c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3476]: f9f488b85030416ee6c03eafd0e31dddbb6fab4a897df4cc6469af334d868d09
# AUTONOMOUS_TELEMETRY_CHECKSUM[3477]: fa609283a3b90fc27406b405ec39ea488a7ca0a34f374243d72544c0378b780b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3478]: 4736a7154ff26828fe68a98ef1d04a6a7b4ed38b0b24f1e67b7040d88db8998a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3479]: ad117802660ee5487f54bc836614e701cb4f662bb366562de84dfc20a1882b98
# AUTONOMOUS_TELEMETRY_CHECKSUM[3480]: c75e8ec8646d4ba652430a7e5560b558e7b176078a4afb8a97a0df4b33ca32c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3481]: a7fdf495c6f7b2730c7702317212ba6187c7a59da2bbd78786a731e54cd5d0f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3482]: 16896024e29eee6f88b966d9ebcceec06e2937e329315900d02d7e7dd1abb7b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3483]: 225e8aeb324f197938931d3f571a07b9c8b4a3e4f498e69b9f60065f9698ae89
# AUTONOMOUS_TELEMETRY_CHECKSUM[3484]: 16e3b847821f4294636ab4c3232f55e50655b30183f1153715adc04c1540da27
# AUTONOMOUS_TELEMETRY_CHECKSUM[3485]: 098736a7e131b35755ee0db1ab31dfa11e56722564aada1f3bb68c870e1ed240
# AUTONOMOUS_TELEMETRY_CHECKSUM[3486]: 18b2274e74a9c308e75e54424eaa88d2ac952f366306cc4e720170be7664abc6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3487]: 09311f8f3033592c7e53973da4ccbe9426b703fec681612af9bf5f7e65e2e802
# AUTONOMOUS_TELEMETRY_CHECKSUM[3488]: dd74571be9f1f4c7c4cd55a4fd152b11990d98b07a0af1885dc8b0939945a254
# AUTONOMOUS_TELEMETRY_CHECKSUM[3489]: 33d2b2e6feeec5186993e75a79b4aee7144c7e6f90c6b75af8cdaf9ad86a5afb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3490]: c1a7140a233cbdda7320915e6f5ad033b95d4847cb76d97ab4e52abe6ee77f90
# AUTONOMOUS_TELEMETRY_CHECKSUM[3491]: fd811958512c761a77ca08d2da189f2047297a6f3f3078d98d3f64753a650518
# AUTONOMOUS_TELEMETRY_CHECKSUM[3492]: 7338d12801aa175ba606862139f65bdb528d78aac9a8f13eb52cfe27873dd36d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3493]: d5ab850655808317cfa338abca1f28d971f593275e906fa622f2dd97b36b72bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3494]: 30f5db163447b4eb1356c203315fd5c1e423516f0796a0d6652d57837d32ca03
# AUTONOMOUS_TELEMETRY_CHECKSUM[3495]: b334dbd626ee520969757cc5784d38ee85f9f6e349e0ce7cbac4590e932fe02a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3496]: a0be17bc14bd893a4935b0be5d9086f19bc14169d2f97d725b8f75f90de1bb71
# AUTONOMOUS_TELEMETRY_CHECKSUM[3497]: d0ba1273ca36554c5eac0da7abd9d3ea5707816ad9e7ebe2840f7cb1012cf77e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3498]: 3cbbc41433f91b96ce0d95494f1c4ffd22cc735e1f76c9acdeb9024b0413b2aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[3499]: e43708b23f458a791544c2f10c82e426ebd72a3c6b7c900c94cdf86bcc83c7dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3500]: c8f06d1100315a65081613bae682c7204e82bd271a88a830c67f3974f66780a3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3501]: 6b0ee6a8d9e6e0a54bf1e0fde90bd2c90790d4536d67db1323180722fcd6f13b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3502]: fbce33997923e4ffbc7aa0fb6c06d5e57db067e7ad7e702dafb9575572287827
# AUTONOMOUS_TELEMETRY_CHECKSUM[3503]: 65d269cded25d1cae792d441fb89402219bc20d336d1668e39dd139cdfa91e01
# AUTONOMOUS_TELEMETRY_CHECKSUM[3504]: 50c74051ffff47f43c0d9b2f1420f0082981b8ac162881fdd32d39f8c7f39917
# AUTONOMOUS_TELEMETRY_CHECKSUM[3505]: 40d14e3998587215eedb8bbb66f3f876273ac6f18dc7ef7ea0cefff6cb50c560
# AUTONOMOUS_TELEMETRY_CHECKSUM[3506]: 26f854ad213776e819fe28b7d08bbeff9a2ed0a03945576473d72cc2d5402376
# AUTONOMOUS_TELEMETRY_CHECKSUM[3507]: da8dbd137ca352e87d81c5feae9a4afac897d64dad17b4285152d8917ece9642
# AUTONOMOUS_TELEMETRY_CHECKSUM[3508]: e0b05c55252a8bbf016ada96b394bad71c9d67285483a71b411dc68a87bcc5fd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3509]: cf4172ac7362f62afdb6f221d63eb998f3d873972e9c45c39d3492d65ccf0197
# AUTONOMOUS_TELEMETRY_CHECKSUM[3510]: 90b1287a9d7f8aa5ef3ac8f64c40006ae879721baaed648f85798167e4cd9b1c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3511]: 57b428f1dd259e5561ece1631e9b2e2f6eaa7c78ad2d76e272b8de7aa74c6ae9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3512]: 65c24c313a63d72f8a02019773c7f2c33dc6a3e4530e93173da28d979509151d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3513]: 64f2c0173ee1efb75d5fb7bb80c349d001e65aeb408b181570b4a9c90aa22388
# AUTONOMOUS_TELEMETRY_CHECKSUM[3514]: 083901ea530080b0b6a86fe3606eec5eaf2a0b16ee5890ffca7ebedeff5ef88d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3515]: f2edbe8537e6cf5c2ce0ba733c0fe793290db1f0787b40df7cf931b5591e3256
# AUTONOMOUS_TELEMETRY_CHECKSUM[3516]: 7546dbe7892ebe50718ec8ccf960a18cf664a7bf3bdfebcb3ea2fcd17a1d8ee6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3517]: 0adcb52f7bbda11b9c6a188e17e77a0aa0623260c553294a96b497ab020a1c83
# AUTONOMOUS_TELEMETRY_CHECKSUM[3518]: c2920bb72960be0bd214b22e45ecd629406c8b50fec8b5327fd9fbdc316d310f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3519]: 7d1a49a66ecc29764e81aa61f65f71b948283f1d9e66f4eabc9c47b4b2c3a341
# AUTONOMOUS_TELEMETRY_CHECKSUM[3520]: 5f30afb3222a1261bdbc3743f43b0644eca49e351b4538c70e522aeedb7de451
# AUTONOMOUS_TELEMETRY_CHECKSUM[3521]: c7d548a60a78b8f5c1f3c5906359aa2b2d2a31394bf18d27a1866dd83afefa70
# AUTONOMOUS_TELEMETRY_CHECKSUM[3522]: 983b821d16c710f40dacc3e1af8e8107e6b70771d8133f2cb66692ce8e8ef73d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3523]: 1a1e3d94236f5d2aa8f5401c6331f0d601890acf174a2f1e930574cc6c952309
# AUTONOMOUS_TELEMETRY_CHECKSUM[3524]: f841b90d42622719422ec4eff02d9e0567c51bb90deb76f9193e9a4eb039c4ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[3525]: 958c7c705e197650054218d21d1fa7a33d1d9aa588701a71e9cb61173047adfa
# AUTONOMOUS_TELEMETRY_CHECKSUM[3526]: e56703f6bf792df005d9f954fb8cf41b7078b44b1f9cbef149960bf8c7bba661
# AUTONOMOUS_TELEMETRY_CHECKSUM[3527]: fba16d23dc3913a3c0469f067a324497a0fc552facd77d18119303965b854dec
# AUTONOMOUS_TELEMETRY_CHECKSUM[3528]: 2158ce97cd198b5659cefb755d0eb066b2b055c3b1d1047af544587be64e18dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3529]: 468ef75e6705e50f5b3792ebbb2b057787b7e8b6b158c741441c55638e17ed35
# AUTONOMOUS_TELEMETRY_CHECKSUM[3530]: ee64d9d9a5b38c8fef0385ac0daaa8b9ba5128b1cd51073f9354c00cac242797
# AUTONOMOUS_TELEMETRY_CHECKSUM[3531]: 73cb54854ec62b94c7157c04c2a2a9f193f67464b75ec9ed838ba57e60a7dd17
# AUTONOMOUS_TELEMETRY_CHECKSUM[3532]: e7ff7d3c70ea5cb39c3296a02edd27ad537a7171a7b8b42faf40126c97b4fa02
# AUTONOMOUS_TELEMETRY_CHECKSUM[3533]: 9e148588bfe8cdbc67118f7e30113e20e3a4031c4d133dd77a9f95f2fede4bc7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3534]: 91d0582282c198cb60a4d2cf8e6f62bbf5b2d7c3bca7b7f28e97d4348a0611a3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3535]: 4540ae94bd1cf80fe27af4baa05010ba87179f9c77577b54d700f3a5aed6941b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3536]: 676c63440f32c38a9b097b5aceac4a35ed192d7040bc0fa46547c8f2d49a8662
# AUTONOMOUS_TELEMETRY_CHECKSUM[3537]: 31c1314a97b6f21f04cf0fef3b8c300f9a2e0d35db92daa25f4cb7895a5de61f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3538]: 2a038a9bf9cc4407690efe3b9fe684953cb92ecddebc0c470b5538d619ec4f1c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3539]: c76e6fdd96a0c139096f21968e552ff7e324df9fa6aa5603466378bcbbb5e113
# AUTONOMOUS_TELEMETRY_CHECKSUM[3540]: 57a8d59b9b64c20b89623a66906fd6b32c9a06eefab884ee72d092e7e14d282e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3541]: 7bad79f3afd555b38b96ffcd128b7e13882c3c686ee346ef49de2d3e83cec423
# AUTONOMOUS_TELEMETRY_CHECKSUM[3542]: 1d72297c560f6c0429d33cc19799432eb3bd9c5ada389ad418226515ba8e87e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3543]: ac08a7036104ddff33c30290784bd20f2946ff39602961e4d3b2b178cb7ef284
# AUTONOMOUS_TELEMETRY_CHECKSUM[3544]: c23a384b86df221dc7cecde5d5a4ed7cb92f550506a0e04b1c6c2fb67d8adff5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3545]: b9c2a54f03de1269a4c18a60c0f042fa3f837b7b8a90a56f14d0172f674b7c32
# AUTONOMOUS_TELEMETRY_CHECKSUM[3546]: 084a317f3f4df595344420b8ee2420ff6429c2330a7579b7b58dab14cb7ed9a1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3547]: 4c02106734beda7659bd6111a1fd91371b37d14ee2fc26565a701faeb45bcbb1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3548]: bc09f5e384f75ecf45f2559f169a896b266e30a113ac7a765f10f7e3728e9fb4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3549]: d5c2668928d2144cd7a70679b307a6c6757f7fa0841ba1854eb2034d5ad025ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[3550]: cb7936fea8fcde62147a19e2005ddc3b8debf9b90bf76b76b3ad82fa558a07bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3551]: 9aa38c178db7c17d5649bd1bb7cbebde203831c3a0c98ad0a9724fff043cf617
# AUTONOMOUS_TELEMETRY_CHECKSUM[3552]: cbab93464d817c5ce9f67b1f967db83eeff875b9306fb39e6eb4d4bae1f1c045
# AUTONOMOUS_TELEMETRY_CHECKSUM[3553]: 4605ae8fac21425c0e3770fb7bbabde902754c2f4647ceb94eaace81ea5faf99
# AUTONOMOUS_TELEMETRY_CHECKSUM[3554]: fa48d0db7fb6792d7be9e5e589214dc3327c4bf594a01393952af4e4147dba8b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3555]: 87c6e4737cd098dd126d7aa38b3c52f36a7de03350be2b7d3c958e5c890c78f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3556]: d012575c742aa71ec8b46a3d6e929273bd1d16e49daaf76d20b6f146a6883b3c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3557]: 5c6ced17336d24d0b79a1aa76eb8966c1bccacc047b42c36a4076f17d03b690b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3558]: be8674f041581a6d658d827648342b567f904b3287deb7aed8489bc7c0ce8033
# AUTONOMOUS_TELEMETRY_CHECKSUM[3559]: 33ee50c7fa617eaad83fa94761ab26c9f14f8792b124af73fb15b9293ab06bcd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3560]: a1f26706e4723ebc6ce9d26cec5cdb136d6c68dd5d76098cac4070ae38b4a7ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[3561]: edaf7a64ab16e1d6cdc8540e315e716800aaf00e37d865b837eef99c002f755c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3562]: 19f68d99274196498d94640fbf9b45017eab7ea6049078a54de50dc78ec05538
# AUTONOMOUS_TELEMETRY_CHECKSUM[3563]: 46544d542c4a05427b82babc5df3b04a6254cb37faf48c1e64f26d44b329e8bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3564]: d495ed85a84c5a388201a35e5f9f96136c1f50040d82233913c4074e878b8b5b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3565]: e93092fc87e1418740be495cae887873d6f2e03bff6a2d0b7e81ccd4c98d5bb7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3566]: 44adafaf61d093a8bc5ed52f4e5c657f205b789318f8d80e7c980d27164c2459
# AUTONOMOUS_TELEMETRY_CHECKSUM[3567]: a76fe82409d09c393ce6f96c580bb2bbd8b1251029a0a37ad16da324df41fb4a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3568]: 8a1ae5b4073582025890dbc44c5f6bcb4d0c1ea3d7e83731631ff36f11c3f0c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3569]: c3e54a1610fc8200468f0b4bfe691aa1bdec67ce559406862f9cbe22fb5e4f1e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3570]: 610e55f6b4fa668b45c6c2b5a0cdc0ce5e1eada675d222072f08e3c421d82c97
# AUTONOMOUS_TELEMETRY_CHECKSUM[3571]: 26eeda64bb5a2821da1a630c431d9bcff7d1333ed5522430eaaa255f237ee413
# AUTONOMOUS_TELEMETRY_CHECKSUM[3572]: e45eab690082e4d76dcad5f5752e0f2b32abb838735d9b54f66504a2b55bad59
# AUTONOMOUS_TELEMETRY_CHECKSUM[3573]: 2c2f4231e2933eb847b116bfae0032a32701b741068488d36d934d589f539b70
# AUTONOMOUS_TELEMETRY_CHECKSUM[3574]: 0ab56a59d9ccc22d67c1fa71d12e3a5ee562845ae9b94ab1a3240e3381acc444
# AUTONOMOUS_TELEMETRY_CHECKSUM[3575]: 324e8bb46bac401337a19ebeea1bf85c20045d772ccbbb46fdf3afdc410daf80
# AUTONOMOUS_TELEMETRY_CHECKSUM[3576]: 49aa387d73a8137acd29e90f9163a8170053e06b7879f40f5d2ceddbca051a58
# AUTONOMOUS_TELEMETRY_CHECKSUM[3577]: a28eb484f8f84b0bf71146335468da666da2206a8628e759062e5f5182b44a77
# AUTONOMOUS_TELEMETRY_CHECKSUM[3578]: 95c41e758439cfc35d35390da1ea33c7b801b19f9f7b3d7580d91ef00cff6d96
# AUTONOMOUS_TELEMETRY_CHECKSUM[3579]: 8e5c77d9fdec14c0228a8a778526b012647174c4c41359e99c8e77e24fb9e308
# AUTONOMOUS_TELEMETRY_CHECKSUM[3580]: fe60b65678721c9aa1714d8144f17c6a528a3b297ff471d4679f3dd4285f4e73
# AUTONOMOUS_TELEMETRY_CHECKSUM[3581]: 095ba2764003ea31a7131f52bcb9441bcc045ead68068c54c5b315f91e252e56
# AUTONOMOUS_TELEMETRY_CHECKSUM[3582]: 7704f1b6d7801a02b94cc1be0f2d91eb3ad752daede76de76abb36b88af158fb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3583]: 569f0da66d671a3c41c4e54e683f1bf900a04e4d663e54eb18f03e234e468eca
# AUTONOMOUS_TELEMETRY_CHECKSUM[3584]: 6a50c286626ea8109bc2171a23f70e15749ca2fb72b829b23a6ec3b7f4115f54
# AUTONOMOUS_TELEMETRY_CHECKSUM[3585]: 1be2f7c821aefce08182d4ce69c7872f8365796e435ec3397c331e510492937a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3586]: 74713e6ca55a5bcee87786beb69766619a87e42acfba54dc4600aedd14ca03d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3587]: 3fc5c127f21f2a6ca92908aafca27750e9fc2696459f5bbb1bb893482e7a250a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3588]: 4f115273d8a322f3a43cd307507312c348e05e13ea60e8a01a79309b5138445a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3589]: 24f8942fc2657be40996c9d7dbcb870e3e19fd7ca6138b5523b836623188cfab
# AUTONOMOUS_TELEMETRY_CHECKSUM[3590]: 417f91d391f8f14e05269fa98b2c2de8c9dbd9d94e7748ac40c965985b5cbe95
# AUTONOMOUS_TELEMETRY_CHECKSUM[3591]: faf34007a6d5bf977b10d74d11f4f4942ed9d35ce3fadf8b373ec53d559ac582
# AUTONOMOUS_TELEMETRY_CHECKSUM[3592]: 1c80c39f73aaf656c85dfe141733e846abaa3ae7192eada9e4c6f0b2f00ada82
# AUTONOMOUS_TELEMETRY_CHECKSUM[3593]: 84758a92d91e4edcee7a9eda7d13a25576054e07cbb25ecbde3ae3ccf3870876
# AUTONOMOUS_TELEMETRY_CHECKSUM[3594]: 88af85580ad000cf0734841cd1e47f40c563b2db8b1e52e30477bac538ac0fec
# AUTONOMOUS_TELEMETRY_CHECKSUM[3595]: b090c218d40cf5682f9c643ed5df46dd6f91a36429b4107fc8b63a5b284fb030
# AUTONOMOUS_TELEMETRY_CHECKSUM[3596]: af11c75a7bd93fd468a402dfc84a7f712274f8d81b2d1982754a022f68a53875
# AUTONOMOUS_TELEMETRY_CHECKSUM[3597]: 19d239c9517305e3fb3a9af605ae1c6ad0f4c023483f940c92de7fd17d275fdf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3598]: b01e5c05ad7b78a70bf9395c8eb79ec1e9fd87bcfb6d1f6bb6f9318c7c617748
# AUTONOMOUS_TELEMETRY_CHECKSUM[3599]: 9a9cfb18225fe2bc8be311b967eae7a0d953903e85e80f06b73fe0507beb2526
# AUTONOMOUS_TELEMETRY_CHECKSUM[3600]: 496f564d8baeb5631fd49d18a631d39920af689222074f26286c29b7da6233f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3601]: ed812e7e9f1cc7baab3013b8dc1a4f30998630f0e8c76c44202b6bee51ad3378
# AUTONOMOUS_TELEMETRY_CHECKSUM[3602]: 27093b744dccce5c9cbb39234b07cd6e1a4345f5ef8789b200a061cf29c8da35
# AUTONOMOUS_TELEMETRY_CHECKSUM[3603]: 47c637a1700375faf1040cd08d90f938e2a078ac39f1b84f0653b58ee47c1387
# AUTONOMOUS_TELEMETRY_CHECKSUM[3604]: 7450702a4a6d4a2ef8d3587d3919ee6ef018058813a3be3b828d25b3815fa1bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3605]: 20c825dd14c91ceebdb949bcd05d706a650640c99443c5831cea877e0920030c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3606]: 9cf23f209149ade07155ad9bb51b4ba70b02e962f6b824ff046fab8252c66822
# AUTONOMOUS_TELEMETRY_CHECKSUM[3607]: e6ed5a37e7e389777403cde9053bfd78bb44de312e45523c0de1118c8122b04f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3608]: b1df191c4b8a30876a9acb0bc0c272ebf0dcf88563eb21e78130da37f449071f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3609]: 18c13b58d794bc9ab3198a96c515be2f13c0182f17a15c26893234a4b0752065
# AUTONOMOUS_TELEMETRY_CHECKSUM[3610]: 12012cdca6d740ba52a8bd90ea870b5fbb1c740baadd7920f69a3a9875eca4b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3611]: d45bdb3e519989d7a789d9280ea082151bbcf484bbf4adfd1f3b15087111dd64
# AUTONOMOUS_TELEMETRY_CHECKSUM[3612]: 36ee718eaa4ac2b06e69ac8cd181d233d711bc72be29126289e9cfb71fb4038c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3613]: 247bb9223f0bddf37d56bc173a662e95ad2f71dba55fa0dd1481f5aee8a20152
# AUTONOMOUS_TELEMETRY_CHECKSUM[3614]: 37aaf99c773443b2cf125a68a1fe7c894a8fa54b77afe1c25b7afb1c576d61dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3615]: 8fb8c3cb1dbcc8a0e44a164733344924062dcf57041a60fdc4d972b2c261783c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3616]: 9746e45203bd45ee79409e202b51f86ce5d940ee04b87ee9372a72599b211276
# AUTONOMOUS_TELEMETRY_CHECKSUM[3617]: 9e92f722e3d5b79b5ba1e3b2c66eaa4e684929944a71cd4c534def06f145c459
# AUTONOMOUS_TELEMETRY_CHECKSUM[3618]: 7a477470815b223606c366b4673b4538dc2daaa6decf5443777cee53b3692f20
# AUTONOMOUS_TELEMETRY_CHECKSUM[3619]: 2b4f20a6604279a10359442b9c5d103d52c5f5f73a70fd2f5abc9de8359a0945
# AUTONOMOUS_TELEMETRY_CHECKSUM[3620]: 898eaa72f80832b1b033aeb1cdb5a662cba8af2828a9b5e8aa8e68f4319b2a45
# AUTONOMOUS_TELEMETRY_CHECKSUM[3621]: 1eae3d9342aa0b8ff7eeae11b08732ffe7cf016a2cc91b16ead2c07c3452294c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3622]: 61f0fbd3f2a26ede8778a005a8e5d0c1e77516bb7724b4a3899738e70ac7e985
# AUTONOMOUS_TELEMETRY_CHECKSUM[3623]: 4d98fd40cd7958b3166e4072411f397355875e4232bba1a55c0d726c616a48ca
# AUTONOMOUS_TELEMETRY_CHECKSUM[3624]: cba300b29016166e5ebb3c043447bb953e20e68df8c92a675bb1c4f80fa1fcf5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3625]: 41fc6fa5a81f7865439e85191b33b35963c5f8f03dda8e530e00979b44935d21
# AUTONOMOUS_TELEMETRY_CHECKSUM[3626]: 37e0cd54eba2e5d85b5001becee9e23611f5aaaa23cab4aed3f51607f77bc861
# AUTONOMOUS_TELEMETRY_CHECKSUM[3627]: 2f34d8ccabe006a6f8cc5aee4ab12dc2199816810cea42a9cb75caa67e033ff4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3628]: beb734cb9b221a8f7330d8e71871091b6226e2fe649921374a2f9dcbb6e070b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3629]: fb55a570639720f5bf893db5603c36c6b20515acea40dc979918fd6dc1598c5a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3630]: d9e381e68e63df0fd43b6cba6924f296a98e02d41f5aca5fdf70531bf0dc7eca
# AUTONOMOUS_TELEMETRY_CHECKSUM[3631]: fd1ed432c409ef0390afbcfff8c3570a4e7c892564d832751e13e73661729774
# AUTONOMOUS_TELEMETRY_CHECKSUM[3632]: 63a848f037566a79066c53fb70ccce8b4678621805a88d48257f07a44da5b97f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3633]: c6d906c115109d9d70b701500ed089a7330eb439332ff050befef6ad9ec3d85c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3634]: 29e72f09a5e008477849617cf988b52ca6add3c1cd088e93240b0af6ca3f0fe0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3635]: 4cf52493d49de4ee4c57b02a39f448a756e7d0e5060ece7a99ca2b72a38b0c6a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3636]: 19af78f55616ad6644917e99f8fbcdc72186c9c37a0309a6e759b9c598f1cd33
# AUTONOMOUS_TELEMETRY_CHECKSUM[3637]: 5e06ec574c575d21c2fba052a435ec0be736a35eb017973ff6a5cf00dc3ed823
# AUTONOMOUS_TELEMETRY_CHECKSUM[3638]: 1128fa16648f91c5a6c51db8719d0e22972bc7b29ceaae8c2b9f5d914e93b30b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3639]: 423565f26f9ca8eb7acdb0d398a7431ffaa03dbd648783e75bb374da9aacd4e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3640]: 35ce87f3fb2c11d7de38ad2c047f1dfd3cceb0723a7eff7f873ea801e4d2e402
# AUTONOMOUS_TELEMETRY_CHECKSUM[3641]: 911f6993b8c19760c08d1e4ec0e8daa0dbaa824cf2804ef8c1963ec6cf68d97b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3642]: 9b412cef19616509985dbcc43336c40d3249afdbb6245ab232e817aa3fcdf19e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3643]: fde35944f9a787ad137d33db930589bfb502e4b0b063e39958bbd1b6cde5428c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3644]: 987704bf3c7bd051774f48fe39f9941710dedd28be673f7b5342cc0a643a0685
# AUTONOMOUS_TELEMETRY_CHECKSUM[3645]: ae827d6bc7a87ff2b0b158d64794dd237447ca540d736b2c535d49f9bed351d6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3646]: 4d9807f0bb02980a1a725fdd355a57cfe40c542082e45b09aee60112b0f66e25
# AUTONOMOUS_TELEMETRY_CHECKSUM[3647]: dec50cec144d881c87a825671f6549c5efb99df3361a8d9f3863708149df6070
# AUTONOMOUS_TELEMETRY_CHECKSUM[3648]: e537bfa73b6d5a22d81b07997671a621125fe84feacd8c70dcf3313082ba8992
# AUTONOMOUS_TELEMETRY_CHECKSUM[3649]: 07f1743ebaf473823fc5d9606f88cf3e4505c6bf769022d757ee7999be55b408
# AUTONOMOUS_TELEMETRY_CHECKSUM[3650]: 7b6b773d870906163c3cc6817d66107e64dd607e71b50b7e62e50ea2f2d54fa1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3651]: 4cdbe69925b235abd0cc3ad305b4ce62f05760a87f2b8173e3799fd43a64680d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3652]: 5a3132cfcc0ec285e31bb6832839c342405b3334bad8d77f7acd6fde2153dbec
# AUTONOMOUS_TELEMETRY_CHECKSUM[3653]: 28ae4b09727bf911730faa7a600cd9fdcc70c417c5ba43e5fb0f9ca8c31ed8fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3654]: 9e18b3761d0c81161d0b2874a05aea633781a33627adf7986630d0f17e3d0dcf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3655]: 4202fef5c22d446e8f49699929f94a0bdd1a1c17979d45a963f8578351c2a7f6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3656]: a08f5fdcc3d6292e0cea63db5124a7ed4e3abe56827673bc000f9f1c49b13bf0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3657]: 9ba414212db0e0169696c2ac7910c026bd80d8312716a6c5a041ea4d8dd755d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3658]: b767da9b8078aa38aba53f9d2e7261018741764ae9f5a8916148ec0e9b871ea8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3659]: b1b9724a240372d90201d92a16d92f852ec0f4d0e454a2a72b8f65d58c280adb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3660]: 066eea0dab1ced250ed9ced90d049be30e37703f2079d85ba0fa3ecabcc84e24
# AUTONOMOUS_TELEMETRY_CHECKSUM[3661]: ef19e35d7a74b5f42a0706446c1d6fab919a88fd7c6d4e64602b010232604a43
# AUTONOMOUS_TELEMETRY_CHECKSUM[3662]: b1262c4bb1010d1429041cc4ed692e9351f9d0e26d6888b139692bd8c2cb401f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3663]: da6aef93884e66f092707c15d7fe846b1ede0c7aa9d4fafc1c0e9ab11b3bfbe2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3664]: 7a1268938a15f45a5f8788b53dd35cf70b46c641effc060a49dfbf5f52990e81
# AUTONOMOUS_TELEMETRY_CHECKSUM[3665]: 3973ac75796c31f81861061e83bfb30bf4520bca775480d6cf327df8e4b3400c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3666]: 26f379ee56bd971d1f8db7bf9890c9b5e689ede1342e7ad5f90dd0a2d3fa1c61
# AUTONOMOUS_TELEMETRY_CHECKSUM[3667]: 8276eec3f1510feeac26bc7778d687a0792f7892c490a256be9817aa47ed79ec
# AUTONOMOUS_TELEMETRY_CHECKSUM[3668]: 50ee831f78ec9950ca1cc6c1ed9dc66c87ecdb097d8c27299efa0ae15eb3b108
# AUTONOMOUS_TELEMETRY_CHECKSUM[3669]: f5eb4c3ce5649387ff62d14d380a0b3923bc74403c88ba743def815a73c9b4a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3670]: eabceed00c42fc0ac46177f08f47da6f706099903a3c0d27cdb2534bfc311855
# AUTONOMOUS_TELEMETRY_CHECKSUM[3671]: 2771a55f355eb9c2a6a6a999101d64b642a445504e8b912738278cfb34ba30c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3672]: 64949d1136e08e0586360cd20e25f68229924c504f74c6aed429ff1604f14fe8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3673]: 97ec82e45a01a1e1a6db19684eed936b60662e67d8658417f7acad892401479c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3674]: fb8935912da38e94bf2a7959cb19372bc8bdf2d2d7e05b3938a0614c3bc05db5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3675]: 51877f652789291e93f5f90e3a3f9904424d5e60ac578c7a61849323a8f7146a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3676]: d2244d2fc8e23f2d51294e539469c902f739baf75313ce39a7e71adc0979b203
# AUTONOMOUS_TELEMETRY_CHECKSUM[3677]: a6cc3d3491371d7217b7cd3df0cdc19b3b504cc85b11645e7ad57ac184116321
# AUTONOMOUS_TELEMETRY_CHECKSUM[3678]: 8a4266bf0bc2b4187a9a3d215571dc609647e7e11a126d77ed52d0d8d250bec1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3679]: dd11e9b51e5add481a1ebefa19d5aa8a1ff6279f84b331cffab570126b09da9e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3680]: 7af9be0365ca44821c9ff1a138202a96357b3dba33d4e3880f9900b49e4cc134
# AUTONOMOUS_TELEMETRY_CHECKSUM[3681]: cead878e388ae923a69f9fa4fff48ce81dce6747c80598f6005c247ee4f2d984
# AUTONOMOUS_TELEMETRY_CHECKSUM[3682]: 74d2a074c58dc224dc2266140c59c3374b416f33edc35d5dd5de1239d412830e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3683]: d703176d0c2cbfc7a322cb4e41828e6dfb4f4afebf0ac5b5196f8d2ef8046940
# AUTONOMOUS_TELEMETRY_CHECKSUM[3684]: 841cea08476c371184382918ed6251772cfe5c3d6f989d967c8d2e2e127d406c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3685]: 57fdee525c3bb0e8104cf8915310c373d203accb7587055566908e04a8656f64
# AUTONOMOUS_TELEMETRY_CHECKSUM[3686]: ae9c2c23f1bee40d7840ad8a48a8ffe30b695ef48ca09acf137b26cd3206bc05
# AUTONOMOUS_TELEMETRY_CHECKSUM[3687]: e1c409d5918aa2019a3a94daea4e1c3774f880a9883fb901b8de143067d02345
# AUTONOMOUS_TELEMETRY_CHECKSUM[3688]: c8050c8f660ef0c3713c6208dd817a4757bbe6adb9bd5bdcfae41bd2a3f259f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3689]: 1f1123a7e0e7bf5f282ad2441273f1721e19b1e0590c2bfa553fb08c1f094c77
# AUTONOMOUS_TELEMETRY_CHECKSUM[3690]: 7cd7c081781f5c4a27aaec5ed60b677454abc983711271cf88166214ff6b6c91
# AUTONOMOUS_TELEMETRY_CHECKSUM[3691]: e40ee6688e77d060b5d5f53e8eff65d457d873e6649256d41dc6718cf5c0ac2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3692]: af76553930c4416ff905863a1b092a5d047be042038c27567b4d572a617f02e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3693]: 695e8ccb2cd2b37964e0419e9a167536ad38ca796df79e0bd45297b1dc72af49
# AUTONOMOUS_TELEMETRY_CHECKSUM[3694]: 6eae096fbe2e2b6e5a0b6cf0f3b4ce7744adae7e6aac7124d4484f2e774a9684
# AUTONOMOUS_TELEMETRY_CHECKSUM[3695]: 33aa1f43a98accd029057264bfec9cbfc72f45751242f750725a7ab6f5081bdd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3696]: abe5d5bfd27c0be738524bf14bf7b7efa268774a1106ffef3a68be6387097447
# AUTONOMOUS_TELEMETRY_CHECKSUM[3697]: 48a585414cd4292223678ec719b9340b55d36aab37ff40e45579e95b2cefc562
# AUTONOMOUS_TELEMETRY_CHECKSUM[3698]: 26b71b06912fdbeff3263307ba20828726ce3b5ab3f8f1db8bbb16f566b5f874
# AUTONOMOUS_TELEMETRY_CHECKSUM[3699]: fd9b59085533e953a9c5423ca4ecce8c5b581af75342f75ca5033dec9b30c74e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3700]: 3a068d9899460a7acd8f9b89a558330167fe4c9233c8fe747b5b9e79952938e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3701]: 275da088e0fe3f9082564702a12b06eb7600718417b29ee1e53ff23959a8bffa
# AUTONOMOUS_TELEMETRY_CHECKSUM[3702]: de2b9654356c295f2f83436d8f99f594e035d05282c3cba86b6ff0a3390feb96
# AUTONOMOUS_TELEMETRY_CHECKSUM[3703]: 97e6f1653cd8a282fc226d682b823b656e747a02ad312c246edcb411b850562d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3704]: 904ad98f48c99c19488c79df1001b13c5d96a744182ab8be30adc078b11bbfd2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3705]: 96ffd82288e85009ddc3ee4a424bc8438f84d6787ab54a9f39cfa815f56860ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[3706]: abd4fa17536ae7dbac37b476a37eba95a647728d10380df3b1152a6616458959
# AUTONOMOUS_TELEMETRY_CHECKSUM[3707]: 45477b994b9f19e0dbc4e7188defc94489dbaff8eed0fb1289ad1599fb5e10ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[3708]: 6f1580930d1d9ca4de504bb29d49b024352b491f5324d05c5e7e8b527b672d8e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3709]: 1a6359124e3d8fbfa7c526629bd2ce927fdc5f6731116810764090a4d01ff4a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3710]: ec8fab4117efb0595fcd57df4bf1af54084ba67f0263fac58bfe7f7d0d39842f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3711]: 7369a39e6f40f5b5588c2561228299647364ddb549171668f3fd8c28f51a9cc7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3712]: 59d895a235a09689efc0a962df38c189bdc09e35d7be61b7ed3453f699e6b968
# AUTONOMOUS_TELEMETRY_CHECKSUM[3713]: a64c23c00bcf1fbf864d9d132955c3f4f0b455e96f4a61c59cdcff71992e0968
# AUTONOMOUS_TELEMETRY_CHECKSUM[3714]: b8575f473b0446e2495aac5620178f4d6be37be586027d5f707f455049977992
# AUTONOMOUS_TELEMETRY_CHECKSUM[3715]: 77c5db0edbba19db1a22c09b640f6712c9c036aa5dfa5c6fcf5a6cc5097104e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3716]: fdaf06ec193e8421d6f475affc9340a503f26c40a7add42773e65011be48b817
# AUTONOMOUS_TELEMETRY_CHECKSUM[3717]: 7ba6cfe172478efdf85a28f773990cb10fb9835c83d6c9414b043077e66b0996
# AUTONOMOUS_TELEMETRY_CHECKSUM[3718]: a877b465a3af4e6275d648180acf321a184ed5131fe40a1afc99dbe87fe27fee
# AUTONOMOUS_TELEMETRY_CHECKSUM[3719]: 498326c479f1c9bb31ce3584e21a10f7b9193122215b8901ff5dc0c427b56ea0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3720]: 15b273cb6f2935c379bf2b2b6ae4be8f63bae76f3e9685154647885499df3e06
# AUTONOMOUS_TELEMETRY_CHECKSUM[3721]: 88fd73780858da03483d0db43b992e7afdf4ce1babd8bb50609d584b4558cebb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3722]: 4f2b356726bd28286d78ecbc21bada2dfe04bd6406990377d81e74cfa89fa3d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3723]: c4656d8a85c6cfef1795aa4f746254e1bcfef36ccfa873982e14f1b637d45671
# AUTONOMOUS_TELEMETRY_CHECKSUM[3724]: c5522344b7a88960971415ba9e342c226bdc836b2c42feee3bb1b4623a8d4b73
# AUTONOMOUS_TELEMETRY_CHECKSUM[3725]: c01b55b266b05c3861bd300efea2d987266a4f785d48866cb4dffe9aa4fc267d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3726]: 1a69ffe911477e40f3bfef582a78eba28345e91e981d193b38ffeee8d645bebe
# AUTONOMOUS_TELEMETRY_CHECKSUM[3727]: 2d36d5d57146c9340343202c1f894f1fffdc2f8bcd9d71b6228590356d5f0937
# AUTONOMOUS_TELEMETRY_CHECKSUM[3728]: 4df1ef55bf38da1ff98c0bda31b17880c92da9a11447727afb7a39dbee6a6a64
# AUTONOMOUS_TELEMETRY_CHECKSUM[3729]: 34a17b9e50ed02f7aac26c1f212980cd8661e30e21f47e8a55dbfac6404c0b0c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3730]: a803d4c77825f355558d1a9fad1243231bb73ca082a0c6523af6d8b006f60060
# AUTONOMOUS_TELEMETRY_CHECKSUM[3731]: 373b1e74fabc1a935bfb9f582a531bc735c813340ef179ec2e4d6926c1304fc0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3732]: 24768567cf810292cf75e2b64c5e3c75e08088fa989e4979ca072da6bb1d616b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3733]: 8ce89da76d3363ac5492179eac32ab908668694b87d4613a216ac9da3098ad46
# AUTONOMOUS_TELEMETRY_CHECKSUM[3734]: e3d11c2a212721e37515d1ebc1c1639fb1937a0a16dca1ba6003c32195e86985
# AUTONOMOUS_TELEMETRY_CHECKSUM[3735]: d015bb0e005274d0a550aabb50a4009aa2e0f7f8b531b51313e02e86ed677f6e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3736]: 25e183f22bb3ec72ad16479988e7acf17851ae715c1052e342f74551678fe556
# AUTONOMOUS_TELEMETRY_CHECKSUM[3737]: 435f09cb5705156a45e23fe1de3484ddcf5aea17ffbb5b5a7805709efd936ae9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3738]: f7d139955398d45fef286930ea0e0b7730068c91041f4fc1022111268d392de8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3739]: 11ecf30de15c17f07078da8e687fc8ae72f657088b6c1c8c18f2d62a3b116caa
# AUTONOMOUS_TELEMETRY_CHECKSUM[3740]: dc9cc70fbd0978b57562596b956ad02026aa4d52b340c7b2f87b69d6f50d4913
# AUTONOMOUS_TELEMETRY_CHECKSUM[3741]: f433edab6c1c4e0d00072ae7f3e00d9e35ab5d1c6a6593a96eb5dc269f5a9e0a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3742]: a8f1d3461f12c29789dae66474982ba5d70f2e6a8493fce9c0991a8f4b31e9a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3743]: 5c0f57c99b6dd36f2f3d509719593221d5ac70aed56edde6f84454f7fb8b29fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[3744]: 5b9b590d20121d700de022bf2a3fbda182b43c64764c4358185f48bb6c262631
# AUTONOMOUS_TELEMETRY_CHECKSUM[3745]: 9f4c94586eb787c29ed126b118d4a04d007a11225f489b1d37ee275dddd6b7f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3746]: cbd553e755d9e6a7cb671dc32a96605c9e3b73a0480245620d747878ae6e238e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3747]: 5b1c9d6a786c406db7e265777485a1db9cbc58cdfbb312fd5e7eb7dce2eaab83
# AUTONOMOUS_TELEMETRY_CHECKSUM[3748]: 2b84c832d14808a638a832668a60b783662c317f1826587df3693cb6e71dc127
# AUTONOMOUS_TELEMETRY_CHECKSUM[3749]: d915f5b2c651b772ffdd2b4638eaa198461028739643f9b6b887dc0d75769428
# AUTONOMOUS_TELEMETRY_CHECKSUM[3750]: f89f62f58e6fb7992c1df8eb739000878a3e441a30055e855f1364ff1f9d1c5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3751]: 1c0e3bb0401605b123845230be59e0cf24fec263bc3e63513ab2745fc10990e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3752]: ac4e004064286d55685e7cca9b404d285596b522c771d98c4b43bc6251779e7d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3753]: 6a541ae426c3a28a6c27503cef364af45e8b0f5c082b5d311d44d4ac650aeffe
# AUTONOMOUS_TELEMETRY_CHECKSUM[3754]: 4cbaa8530de28efeb5ebc0920f82be35e1ecd6d35c9791ffc560dc59479facdc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3755]: 40c40f8809933b2e063fb86a239c9483150a7f2ae4760dc573a29a6462aea81e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3756]: 46d8b15d06dc01833209b32621ce95fc6d83f34c42557b11dd619c5dcab4381e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3757]: c913ee84ee309b33a517200922711f270fbaa048fd0f4a329f1a2003b8905874
# AUTONOMOUS_TELEMETRY_CHECKSUM[3758]: 1b5229cd70fba0e99f8dd560f39945f2f97d941865b952361d266269e311308e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3759]: ab8dc526f0560ba11c0c1fa8bc8480d9b7dc37e08513c21763be19e07b2d7f01
# AUTONOMOUS_TELEMETRY_CHECKSUM[3760]: 8623d6cab889b9fa25586ec7f67fad4443eaddd3452bd3ad475ec9ef0443b6a3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3761]: b402164f70f97ead9aa2921bbfe275827bb1235d59fbdf81c2c20a3efa4a699c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3762]: fb1807129b9957392f4ecc93a21f20bb0daefe0139053e85006af3c88e873aa9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3763]: bf1d946e498d86e977418f7ef8f97ef1bd2e209618e2b072fb872e1103517fa8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3764]: 3e29d5b00704aa17f42be90f8f8457c619275730341d489efaee7c4724482d50
# AUTONOMOUS_TELEMETRY_CHECKSUM[3765]: 0c9539cbd6511351a6f56e731003d6a32e1b4d4c6f32a8d84dfb1b85d1491a0f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3766]: f0c30d79873dff928ee6c8ce97f5f6de57c24c54b72e7a41fb16b8552b5a6483
# AUTONOMOUS_TELEMETRY_CHECKSUM[3767]: 846211b80fa7976ebb5f73ab16f51efd7bfd0ddc17fae3470ce14a749ceb9283
# AUTONOMOUS_TELEMETRY_CHECKSUM[3768]: efca8d5c1cd0c77555d6c3c2ec5aa73a7cfc132cc458f934f734ecf1d7337ea1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3769]: ce71e1c5924a9b094af19cd2ac52af4262beb30f04cc07fef478ba2384dddac4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3770]: b513de34e1850a88f5bf4bc17f2605c7aead32c9916925a3f7e4ff41f43c2dc8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3771]: fdc3d4f7143f8da29ca27b9f0e6a58d60f612029c5772bfe042840433ba5f8d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3772]: 606d443371d6f4c9d1635310bd4b293f51304cb751f90f2353c4ca984ef28b97
# AUTONOMOUS_TELEMETRY_CHECKSUM[3773]: 194216e72b7d8b81d949f0fc17df9417da1d4dfbad6c6c4574bc06b73ae77ebd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3774]: cbe3f18d14ec64fdef6cc167dd030e3b7358c465b87c43be915d4f4df4df8fae
# AUTONOMOUS_TELEMETRY_CHECKSUM[3775]: 0bca8c0f195a20a3ae273ab4be2f3d06482ddf7c05f36803181a79abc71cf4d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3776]: 5b202dd9837e0d67075e2e96ac937226c4aac35931177bc4edfa714263940ed0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3777]: d7e9d7a249d8fc6515fff49d4bb29b23986c0d58e3ea9435bb814785c5bdc709
# AUTONOMOUS_TELEMETRY_CHECKSUM[3778]: c2bbdd52da235195a1a01dbddfb5333158a527c1b49770fb26f299024d18f9da
# AUTONOMOUS_TELEMETRY_CHECKSUM[3779]: a1f8a34a8e657c0f5eabf60f24237ebc06bde37f20a4cb3ce1868cae5b19f831
# AUTONOMOUS_TELEMETRY_CHECKSUM[3780]: 7d88ecc378bb8556b00ac885735be44d98f64dcd76dd29f5a06f8b121333deec
# AUTONOMOUS_TELEMETRY_CHECKSUM[3781]: df997eb67c2e4443775041acbbd7d6f47486d9609d04f41a4a144a5171c0090b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3782]: 2729a38980fb63a38a1e6c49a6ab97684b79585e53cb4678573986a1b4087826
# AUTONOMOUS_TELEMETRY_CHECKSUM[3783]: d7f1f4f8048400d8d8b902dcd29a0c9a8af0741520f83674972cbe6af4957507
# AUTONOMOUS_TELEMETRY_CHECKSUM[3784]: 09536e2a29bfbcb5c62e39a7964b26aaed19de6008f22ce86330dd7c43915ccc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3785]: d6e41635dfb65a4fc449a93008a66892709919f9d730bd586a3a6cb8bf86d9dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3786]: 6172e8f741c786aeb0b332d20063476325427606be4f6cc190e95e28e325f3f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3787]: b7f7515a2724d6eaf27b654d89ab186db4d5f5303a5ada407850e1b803d60658
# AUTONOMOUS_TELEMETRY_CHECKSUM[3788]: 452e3984028f2e93784e18e6e98fc698f5166c0caf980fe71ac8969c1c7406c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3789]: 4785cfc581d6ded1fc336e5e7fe1d5a1e3918a112d8bfc486e69676e7e79f25f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3790]: b55f4831e918db51be162491512ded8bcd993ba98fd67189a170b52096601171
# AUTONOMOUS_TELEMETRY_CHECKSUM[3791]: 38de1156aeb4ef93b0263b404f1263e0a44a47f6e8bb36754fa73713db86f480
# AUTONOMOUS_TELEMETRY_CHECKSUM[3792]: 61549e66698cafd1325ea39da95e37c4f711d2852410b572e397d54920f955ff
# AUTONOMOUS_TELEMETRY_CHECKSUM[3793]: bbde3609b273fcdc7813e5d192bc308c2f8cd61ac8691ae39c8ad66387703998
# AUTONOMOUS_TELEMETRY_CHECKSUM[3794]: 0e3c1262d78200dc59ca2dc89c4dd6984c634b4b59364a66be78647a76934f6c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3795]: dd47c2292c4d8f463ab39d9e6ecf59bd5a565415a2e89c59b0e2abb34ee2a345
# AUTONOMOUS_TELEMETRY_CHECKSUM[3796]: 9b1654ba5bc84cf6ff9c8e76232257a2e93334b642591549b03f211b2c97e7c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3797]: bd9308ae421cf27a36548698e654f7cd9a4b978de968ceb16eb38bb431ffb704
# AUTONOMOUS_TELEMETRY_CHECKSUM[3798]: 29d539d49a691f050e7b5d77f9d97deb6c3ff218a3557d86855ff96b772067c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3799]: 25195dd6bd3ff74e30e27ced258d7e142d1a7fa7dfda1782acdc50558c228445
# AUTONOMOUS_TELEMETRY_CHECKSUM[3800]: 0856c61aa5c6569add675957350ced5fd52cd602cb8d874199e3640d93ff86ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[3801]: 1798126c8b41962a4c2591b3bfb0e7566b924fadec16020160ee8d4aafd68d3f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3802]: 6c629d77e5dab47018ae8811fb0bbcb5e5a02b0f3d811c3ae3912b9f2c8909a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3803]: 49a9ec5abf679c6156dd65c195772ac5e69c894637d72a091ff6b7f386b04bda
# AUTONOMOUS_TELEMETRY_CHECKSUM[3804]: f66064c7aca4ea778259a406f3b9d61b99e2401556f10986aeee37bcfe6be873
# AUTONOMOUS_TELEMETRY_CHECKSUM[3805]: cb3a0c518dc046b4ba824facb6df7bb81fbb0d99a8a9287bfa4ca54235d6cfcd
# AUTONOMOUS_TELEMETRY_CHECKSUM[3806]: f754f1baea6414100f907693995f36a7d5dab410dc9815202d315cd48665d0b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3807]: b66636256734cbf4a03f30b0131faea47a5c9e9d8d05034a903b0b2be8bda517
# AUTONOMOUS_TELEMETRY_CHECKSUM[3808]: ad60878a848548b6e0faf2b1db041722ac1052955f8675bc940da27df5e8a778
# AUTONOMOUS_TELEMETRY_CHECKSUM[3809]: b48995962e40af7147558063e50ac1b857d03cc5cdbe1a513d8cf4136561bb99
# AUTONOMOUS_TELEMETRY_CHECKSUM[3810]: a79eda0dd9675874ca5347634210b0dbc7db8b492469a5f01915788bae636a79
# AUTONOMOUS_TELEMETRY_CHECKSUM[3811]: b48fda9eff9b84a1d0d9b06c3243f9a7c433abc24404dcdbf1a33c2d77c79e95
# AUTONOMOUS_TELEMETRY_CHECKSUM[3812]: c57e940bcb79f865aa3cb7e1c641463a545094fe2b4c8f05f78bebc90997914b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3813]: eb8b357bf2fc0901a2d2961dd648a7bc162b6cb748a9f351478df96f7efc0ddf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3814]: 6f6732a598f854b67a5ee7ed779c6ab099fe775a476ef59ff78f1cb14bfc28fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3815]: 564651bd137a69b6bea7b07638003de5e34d4393ffe0ce97b3d87e443bea9c26
# AUTONOMOUS_TELEMETRY_CHECKSUM[3816]: 46ceb2c357906bf26c20e8d0024cabcc116e878ae6778dc0e4802e7fb6142dfb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3817]: 5e6c95e520d14240cfaf1d9cb3626d2791546fdecd21cc8401d37c33e7b4436a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3818]: 88bfee1c86bcab07479cb7070e894c955a154e74bb6b700b9726ddbf31681677
# AUTONOMOUS_TELEMETRY_CHECKSUM[3819]: 9e6c6e770934febba123b3c1ed57296b53ea32d2e10d487f8b43cb22f815de75
# AUTONOMOUS_TELEMETRY_CHECKSUM[3820]: 13049363e213ca7c1fc4fc2060fcf38e7653b1f5c9080081c63394c3f6ade8d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3821]: cd8414463b2ab03eed7c46952e665cae6fadcd0a40bbce380ce2b5fc6988b8a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3822]: 59da9fcfb49abd0ab4daea0801b98cd13cee269c6b37d06fe18de2b24e4dee15
# AUTONOMOUS_TELEMETRY_CHECKSUM[3823]: 7230afdf9bff25e7a9e429041f3cc6ec7da28e1185c2eccb1f74fa0326be40c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3824]: 297a7c7eb8eeef9872ad19f42095603d1acf5fe4b2fe5b902a531c51bc505d9a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3825]: 70cefd346bff9a352447e89babb3a7cf4a71baf0195f0f587aed53f001f491c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3826]: d39e4769dabcbec450dec8948af3428daf30a4ad6ebdf00f973dd5f4769194e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3827]: 179c872b881a5e0b2d5f0c71a740f3981b31d938d8e839f0b2394a4127c97c0d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3828]: c273c00fe9d0a07d5cb1184388158b5e5464cbb9c6a3d2f32d869f41b891e069
# AUTONOMOUS_TELEMETRY_CHECKSUM[3829]: a1b8632c340e6e51bb619734b63aa2c85d85d8931e16dab8fefec52f2b7a6dbc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3830]: a299047c90835f50dd3c6e56c991d19c449a8ce8301edc67bc421bc821112d13
# AUTONOMOUS_TELEMETRY_CHECKSUM[3831]: d5f29cc87494f42b013460e5afaac67f47c8527cb6c448bfd0680a1e7720ccea
# AUTONOMOUS_TELEMETRY_CHECKSUM[3832]: 714e4ae1378ce4a4f557cdb2d316aac3402562790ac9a394d676772e10f9a953
# AUTONOMOUS_TELEMETRY_CHECKSUM[3833]: b96b5911a851a76d5c33ef8dc03156946d2b27c9eb3de76a495163db159628dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3834]: 52be83b9cc657c4c6135f4b61a2ad2a11a1c81b520239d890f27a348a3841944
# AUTONOMOUS_TELEMETRY_CHECKSUM[3835]: c03ed6a7ed3f3c312815e363f2ecb981d6395aa3f1cd89ae460aa408b7c3672b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3836]: 50073ad8f0f300727a2ab673102b55c2c1ac8982b01d718dc5578cacefd4ecd0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3837]: e0238d1c847fd1822735fdb0291dd01ff18b2a5bdea923908fed0bb496a101c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3838]: d7d496b9902634504e1c0487b4b7f13fcb9d1978579a429b02716effbc3047c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3839]: 474825138db3e7a81b5a4493607ec2cf45ccb3ba2eb87befb118ca16f9a36858
# AUTONOMOUS_TELEMETRY_CHECKSUM[3840]: a0d9aceee2944c7eee3b965a707e756383bbcd086af710e0097d8e6179b83da4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3841]: a4beddcf6a960e0cfd30cbb6674a0b34ba17db866cf748f6500c7078f783b434
# AUTONOMOUS_TELEMETRY_CHECKSUM[3842]: 78b68bdce8b80fcc5dcca9ea955c83de63dcf6e670c126f45336826d362ad767
# AUTONOMOUS_TELEMETRY_CHECKSUM[3843]: 64b15da00e8c10f94fabc245abf6eb2971657658323e50959550c2fa07ca0c23
# AUTONOMOUS_TELEMETRY_CHECKSUM[3844]: bdca30bab42bb21798ffcaef32b2f35aac36b9e0a0c8650be9302e67c99ac384
# AUTONOMOUS_TELEMETRY_CHECKSUM[3845]: f01fa088b063d0abf5cba4e46f7d4380cb97501eb5ebd7c82a5e473cb86c1f6f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3846]: a30abde8ae538ab789ada6034976ab874a58018e88e3f82679a84f59d6bae8ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[3847]: 77a332ca2ffba6c94a07bc46028a5c38cdf86f891472fbcab8c92f4037be381e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3848]: 1b823445d39073189af585cd3366c601ce4f135e3aa2435b3b37a0aa96cdf62b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3849]: 439f6e92b27ab81bc95c9f20ae49c2feda89ec93534ef852fcdcbc5d541bb7d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3850]: 2023cc1834e81e212027550a6db65cf01e43071011a187e35ba8075ac76b5d53
# AUTONOMOUS_TELEMETRY_CHECKSUM[3851]: e79d111998f04fe6379d308665cb4412b7b449ee3db2b77f73995d2e32bbea3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3852]: 25a635f1ca2eb3bd2b352d8abf327ef50b306f6e1b3b35132c2cf631f3ba529a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3853]: 7c82ae05040efa1af423bc8b3cda0d6e159cd3f4a91854a6be377ea7dd917a1d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3854]: 827eac8ae10a01594bbbca8af20a2ad14e83be708ef8d5802716e602f2b1907d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3855]: 3faa90c2961ef60eb3dee398f11072c15e9f48e28417c070bea2ca9981c28ef7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3856]: b7dcbc93e6599833288e4987f5b6d012b282258a3942409cacced2cb0b4f2c1a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3857]: 78dc5156fdbb75d1be033333d0d5e50e9645c2d1afd6066262bf13751530dd87
# AUTONOMOUS_TELEMETRY_CHECKSUM[3858]: 01fa41197f11c4fac05178d64d5686033a9818c05a78b663d9cf5fb0c3433d52
# AUTONOMOUS_TELEMETRY_CHECKSUM[3859]: 09a2446849b474a21f93b8b264fc10942d0152ff92a73b716ae64b47cfe437d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3860]: 362938737cf90d46a639fec93695465a1e2a511d0230ed07b3a5b396fba98eff
# AUTONOMOUS_TELEMETRY_CHECKSUM[3861]: f4d98ed52f9fedc72473b7aa64b3215f2c6ba9d7f3be43b15cd01312053c1e88
# AUTONOMOUS_TELEMETRY_CHECKSUM[3862]: 8316d4545d1a2d7d761b6edf65d9b122e76e4d67d335f71536f9b6920d5a6779
# AUTONOMOUS_TELEMETRY_CHECKSUM[3863]: 83984c3480b44fefaf660685dc6e263f35e0674816feba4d8db02d30196b9916
# AUTONOMOUS_TELEMETRY_CHECKSUM[3864]: 04ba8ed0e5c6e5807bd82ee783715760507cc807bd3a326a35f0a546e381f307
# AUTONOMOUS_TELEMETRY_CHECKSUM[3865]: 1869e2a37c961cd15ea211c755a1f9633d7518483e77f65280289b104f212691
# AUTONOMOUS_TELEMETRY_CHECKSUM[3866]: dc4539c5a2289e1880fa20b20a50f467567498d1b495178efde78bce4a52d3e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3867]: 245ccb112202dc612d3b9ed5f1758653380a859e241caccff1dee90fba39825d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3868]: 607be302b0bef12fb48d720f0fbef6f6ca72a116cf9487e4c5b32d4ddbe55cad
# AUTONOMOUS_TELEMETRY_CHECKSUM[3869]: fe75d5500365d3509af4dc05c5bd150d797a403eb45a9b47b799eee053057f87
# AUTONOMOUS_TELEMETRY_CHECKSUM[3870]: 201b7a0849bd3902e7d99280fa456f02bd3cd1f35992e8ab756e216609efc5b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3871]: 351277f439b6005c7a9d01efc0dee16e8894589c8b385aff31fa350cfc5d6510
# AUTONOMOUS_TELEMETRY_CHECKSUM[3872]: af843a87029284945a886b50405fc746833bc9d9211b4818d9329ed84da50b7e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3873]: f8c29dda18147cbcdbcf50eb6811fd43db3f76059a4592d1edc36257f4d36238
# AUTONOMOUS_TELEMETRY_CHECKSUM[3874]: f006ced9ef56070175c7f86196b42bab7aa09732986a0a0ad4e9904c7fb5b5c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3875]: c4a8d8635b42658c4a5973681c596774afa1129afe5b1db80cfd570c0e849397
# AUTONOMOUS_TELEMETRY_CHECKSUM[3876]: 70779beb7c21acc14b4d153c0a0c469cbbecedc5ff305a4d7159750575519793
# AUTONOMOUS_TELEMETRY_CHECKSUM[3877]: 406e2a197311499adc14cdec73b09379a9a7e867c4a35d1cd7e2050b296c6d11
# AUTONOMOUS_TELEMETRY_CHECKSUM[3878]: 3b8e9d8ecd9fff0b5cbf6c8ce9615936bac8dfa70bbe58f32f0fb14162f37cde
# AUTONOMOUS_TELEMETRY_CHECKSUM[3879]: ec4cddc7a6132bdc438199d88e6be08db64d52ff9a1a58436480f1f7b9d2b850
# AUTONOMOUS_TELEMETRY_CHECKSUM[3880]: 9b20e839ca4ad223558acc27e616032ca030ab91d7fc48961c09540879291da5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3881]: 67a1c4fe4c62ecdf1c57752b1d13975f634aa59038dc0a832f621c582acccd67
# AUTONOMOUS_TELEMETRY_CHECKSUM[3882]: 202a418976c97637f36c8a6192de5a745202aa68000b445764d278aaaaa4bc19
# AUTONOMOUS_TELEMETRY_CHECKSUM[3883]: 0ee9529e6a836c1b2351c78d74dee239e079b56bb20c1972c20ff2f41ebeae9b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3884]: c9835fb7f8ae36a2d70d3d8969ba13d0bfc21521db9564ab2fd9823d67b5fdbc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3885]: 4caa22dd9b9e1bd88ce1702bebf25642380d1f5829b62680846917628352a4db
# AUTONOMOUS_TELEMETRY_CHECKSUM[3886]: e821654a9867d53ff500b2a651a2c182b1887ea96d7785dd2cdac55fa8633d24
# AUTONOMOUS_TELEMETRY_CHECKSUM[3887]: bbc328eab33f89b705f1b9bc2b77d2a06bd39a1a78a698e2e62685de84c43e93
# AUTONOMOUS_TELEMETRY_CHECKSUM[3888]: 51126989aa747d4db9e060806b44319f475d7d26e62aae4c9a857ba8feca579a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3889]: 14876616a3aa1cfaf7b1a04eeec15eee76d93acca303219a0dec21946ef578d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3890]: bd995897a4e7b59597589e5167432252d48bfb1fe269a5a387dae60e4273a561
# AUTONOMOUS_TELEMETRY_CHECKSUM[3891]: ef5ea0658275bafea9e6fdc7f3b1d95ed324c35c1298e446a710db6c9f9fa7e1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3892]: 3be1157023dc434a43fb14c5deaabb28c512bbbe45057b7999f0457f8bf829da
# AUTONOMOUS_TELEMETRY_CHECKSUM[3893]: 9a4e06f685e89e01107af3fcc714b73fe9cd108ee45d041e531d3e3ce9d1f53f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3894]: a6454ae2f5b498b175ed4ac1e2265d554b9bf9a33c1498f082267cfc7d1c1103
# AUTONOMOUS_TELEMETRY_CHECKSUM[3895]: f51061e8ab66a7a1c7b362005073b0b08f00281f74ed2fdafe933d64282b25bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3896]: abbf82983971b351ad2ed54e7eb623bbccaa0e4f085d224925f7110dbbef775c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3897]: 94eda17c616078130b011719d02120ace64d780191f973e80206f420dec1d2df
# AUTONOMOUS_TELEMETRY_CHECKSUM[3898]: 7ccdec656205e67b77713689169247fe154fafb42ebc4a0bd83e8e71ca1451e2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3899]: 89322642a151eaef102aed994efe3aa1542508e030cd09e0f1afba8cab619ebf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3900]: 4a093e66ebf9bc1c25ec7d6ef530050ae594b7870da585cb67df493d31c3d2ff
# AUTONOMOUS_TELEMETRY_CHECKSUM[3901]: 18504ac53a57252438d599e953674b4211e4d528acc27dbee3a95df6b918e7d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3902]: 0f90543e2f34c75cfff5353eee2dbb71fbf7b2c36371baa2bbf168e6462df04d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3903]: dff542cc8ac19c5a335861f8b10efb817e7d204395cdac76c997cee96d8985f6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3904]: 98c1e0da589eb344aeec152eeb99b8bdc8f0cd8799abeb07b1f59171c93c0f53
# AUTONOMOUS_TELEMETRY_CHECKSUM[3905]: 8f5b502bdbc927c4579ada5b205fa28a4ae66cad59126bd1ee7b292bc2123aa4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3906]: a67bc04c7214e14ddca16000c2084b9f29a50f3df643ba9e0bb23c7cdfbda772
# AUTONOMOUS_TELEMETRY_CHECKSUM[3907]: d27ad7614611dd56952b2340a8418b4196893deb0b84759454cced15e6acd275
# AUTONOMOUS_TELEMETRY_CHECKSUM[3908]: dd93b09f8126abb89ad8b41374aa02ebdb0896026a53147172dc574e92586926
# AUTONOMOUS_TELEMETRY_CHECKSUM[3909]: c760b6aa1dd9af0153497f8f4be2da65b218703dfb320aef3a3613015d8de953
# AUTONOMOUS_TELEMETRY_CHECKSUM[3910]: 11b1a593954df3337102ca87224a4b7ac5e117c73dfa9aac683666f272bc9b08
# AUTONOMOUS_TELEMETRY_CHECKSUM[3911]: aaaee5ccfa36776353b6941c394dff887048271dd7915c3f455cf9c8488288d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[3912]: 816487622feee091f60b0ce7f77249e1c52d56e080367de0174cf9a045aef424
# AUTONOMOUS_TELEMETRY_CHECKSUM[3913]: c14df979fa2b80fce1088085c9577d505fa2b49004b4451ef63adbef5319dedf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3914]: 78f9e5d1f0c4e10717133a819df43bd5a96b8ab13081a5c2c26579c61d7e8471
# AUTONOMOUS_TELEMETRY_CHECKSUM[3915]: f29709c7f2d4aec3924e54a5b29af1e6a237635af37169bfa408f8cbfc9d8a93
# AUTONOMOUS_TELEMETRY_CHECKSUM[3916]: 2ba4822c27b79c972545ca51503e084ff5e7836ae4e80153074346e9d87195b9
# AUTONOMOUS_TELEMETRY_CHECKSUM[3917]: 2c564409dcebcfa43f9e5fdfe7fb976a8d8b93cb93170c28c3933beddab6a70a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3918]: 36cc6f3f4bf103c76ebcf9109f51a564b82b587c9352c79bb05273420cbafaec
# AUTONOMOUS_TELEMETRY_CHECKSUM[3919]: 53ac8fb81bda9f5053bb5fbf5ef0b7fe1993d136677fd3b2a4226eef97184bab
# AUTONOMOUS_TELEMETRY_CHECKSUM[3920]: 059950e05902e0a24dde9b3f935381909f91f26cf0b514b78431779b701a417a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3921]: f9284a8cc960d282eba3f16df53396e189ad21245784b51af06447c214f6b0f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3922]: 735933452cc6d0fa49ef0babfa0b61c64ec3513ed2b6e814f31af28fc49fa075
# AUTONOMOUS_TELEMETRY_CHECKSUM[3923]: 506dbdc77f05058fd4ecc74543d049fd203f81ba88b45db465b65a1c191c5e77
# AUTONOMOUS_TELEMETRY_CHECKSUM[3924]: 8c47047b45e8b1cc93e4de7a2fb05d49d37217dbf28f4e48f18b865e1cd82632
# AUTONOMOUS_TELEMETRY_CHECKSUM[3925]: cf1494fcb71dbf91f3f0a6a5a4ed0ce12866a61fdd644a652b3f2cbc5749661a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3926]: 5e35b33643736aa5e747ba81ce56fda1931e835f91ddb5d1dc5c68cce9192c2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3927]: a02b9829ac2412cec4a3f6cf9ce4cbda1a41eadd17237b3537fe7c0e2a0618eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3928]: e940c053774f4b0adfb30719fbacf4e2ea9fefbcbe1552058cab128aa8ffa503
# AUTONOMOUS_TELEMETRY_CHECKSUM[3929]: ece8fcaeb5a6dd90c60a2c492c6c328da9d449d15d95c82bac328cf93ffc4f77
# AUTONOMOUS_TELEMETRY_CHECKSUM[3930]: 2cb91cb1a96793f06066965d305fe85fef2d70551e3a54017d7d8581c946e803
# AUTONOMOUS_TELEMETRY_CHECKSUM[3931]: 096550926e415e38c4b7f8af8963d28108b41a0cda2001da69a03c87cdeda079
# AUTONOMOUS_TELEMETRY_CHECKSUM[3932]: 0d4809f7a4bf63bb20cd3a398ba7497fd822b524dbb49ce576d2882b7faf7a46
# AUTONOMOUS_TELEMETRY_CHECKSUM[3933]: fa1af300a1a289a8266656bc27c4a7184c52d78acbe70892ce06ff7ff60ff50c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3934]: 235fe837158e66f1dba0c3cec798034c09388894fb3531d9b1da3f664d2dcf0f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3935]: bbd517c510332431ba10fa23acaa9d75d7b7c017a8533726722444fa4bbc6a32
# AUTONOMOUS_TELEMETRY_CHECKSUM[3936]: fedc769b0a65f6110ebd6787f30da644ac48b3ac0b5f7943dc71db9aaf9495da
# AUTONOMOUS_TELEMETRY_CHECKSUM[3937]: 2e24ad24cd753f991cd2add3b80651163fe8ddb1780dcf841b9840dc393f9524
# AUTONOMOUS_TELEMETRY_CHECKSUM[3938]: 3cedc096c9ca54cc893d1bcfa0bf8bc36aae32a7b767f6603ac33bc28adcc4ee
# AUTONOMOUS_TELEMETRY_CHECKSUM[3939]: 1979052b32e8684476695465fa5594b1c2e5d8132c0a172e2861d5b0f08637fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[3940]: e870dbf76094e58e3700c4235f26c678b8ed11aca7da3df376629ff8b2319eff
# AUTONOMOUS_TELEMETRY_CHECKSUM[3941]: 7af8e1ba8a50d8e2d9bf5b0013ad257b3b36ebc6f09150a894add2081637e1d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3942]: 6ea2037e32de8e899befea217c499c7de3943888e43cece993bedca198b9b158
# AUTONOMOUS_TELEMETRY_CHECKSUM[3943]: dfbc14994aabd296aec15de1c48d1795b6976f28ae57df81fc6914305ecd4734
# AUTONOMOUS_TELEMETRY_CHECKSUM[3944]: c6667cf58c915c56808c786aaa7b0f8dae951cfcb87e8548624a8a1951b2f356
# AUTONOMOUS_TELEMETRY_CHECKSUM[3945]: ad7bc58c22f01b8fb9a2a0897ea09cecb3fa0cd0e2156f7cfad3624ea80331d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[3946]: ed517658c271948517977e6fdf44d8d04ef68856c4d688cffa4335a940c97509
# AUTONOMOUS_TELEMETRY_CHECKSUM[3947]: f8cdc31b7f599047a4ee0ab2c3a450662db6bdc84a3d38692b374ce3df6a3359
# AUTONOMOUS_TELEMETRY_CHECKSUM[3948]: 4f3dc2b1d184e2ad5b2263a4c05e71e3f2cc9836ea9cecb31f0756f44e441336
# AUTONOMOUS_TELEMETRY_CHECKSUM[3949]: 8b238554985b9924b4b0d9b3918cd5ad57b85d689d7bc805abbe4023ec6aa372
# AUTONOMOUS_TELEMETRY_CHECKSUM[3950]: 699f7a6fb9aa2d45b848eb5e5c706cb0685f2f29df0145899a9190e8564e4f2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3951]: 7d552415ebaf9184b2212f5db037fa9b78b7205934a9bd42b00368fca15d9235
# AUTONOMOUS_TELEMETRY_CHECKSUM[3952]: 7935aaa41ab30f4e0d14c4eab633cf536e1618e7bde8c32e9675996a7dc9603a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3953]: 431de94ff1a3d438ceea72cbfc76e3844f17b46b0e4fd8f725f239ebb21cb4c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[3954]: dee7b0e8fc8c5882e7238e6a68f837eae2894f000006479e453d069710427426
# AUTONOMOUS_TELEMETRY_CHECKSUM[3955]: 97b47bdd4b352437f97b2627e0fd1ac36cb43efd1f3ce5d25f3200220ad4b4f8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3956]: 5a1a4358a1d4a8ff0b6339a6650e9bd7166fb1ce69087f2c84c96d3ad7aaf09e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3957]: dd4d3bc8b8e13d1aabf643cfb9d0400504309b6ba91a7c5ec40ef2b0c9d3de33
# AUTONOMOUS_TELEMETRY_CHECKSUM[3958]: 2be9b1df20ca075ff1cd55dab11e113a7a7331ae3e088f67781291bd5fcf4efb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3959]: bf2a224786286d58f00aca6594dcc70d56a6bc1a8f8276c71e42f994c5c8564d
# AUTONOMOUS_TELEMETRY_CHECKSUM[3960]: a435acfbb9b8719b9a4eb787a97d904eab11fd6aa25cc8a22c0330bb4336b9df
# AUTONOMOUS_TELEMETRY_CHECKSUM[3961]: fc56acca056948d36ef5dc47ba5d9aedbe9b528f238314707e9165867453eaf0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3962]: 0930fbf9e08b9819f69daf079c4d3d5f96d9262cf417a16d2db830ad691a89bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[3963]: ed8a96287f0db88ec6e182915f85300c6f2fcd16faf27c5815c0fd9d8d923106
# AUTONOMOUS_TELEMETRY_CHECKSUM[3964]: 7694222a0990aa1914639d30daf7b211647767875fbde39d3db51162a2791a04
# AUTONOMOUS_TELEMETRY_CHECKSUM[3965]: 96ee179ead6071551c03786e5367486c005fcb26be29bf68078e56c6de95b4c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3966]: f0ebc0c962e13e7405f16c5c0cf2c321a37006d165557e161b1efb90aa99ed0f
# AUTONOMOUS_TELEMETRY_CHECKSUM[3967]: ae16b94a53a3c5495d326be1731cfc9eb97670abb05350ecb8499ab499e393f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3968]: 5c24a90953687dea965d0a48f446657c7ca41851e5fa53e6b82bf080d8c664c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[3969]: fa94dbb87f0a1eb251ab588f7afb603e871ecad01174fc7bcdb46bff5b4cf1b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3970]: 98ad18a031e91d9e760a92a64f2628b854c62c84a65ef017f97d5d350b166239
# AUTONOMOUS_TELEMETRY_CHECKSUM[3971]: 8cfc6bc6b636fac2c2d9bf7193b57726dc6d0cfc8e09840a3b1e2fcdee5532d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[3972]: 2571679dbb21742807ce53d60d258cabfca67129ef360566f4cd080e94a73a0e
# AUTONOMOUS_TELEMETRY_CHECKSUM[3973]: 8ef2740ae1c36011fd254934951c533643b92d1c40ff559792181ac7dff12701
# AUTONOMOUS_TELEMETRY_CHECKSUM[3974]: 97f928eeb6d6a54ca0d186cd28260e316c043ec822c737574a318ccd9d0e9393
# AUTONOMOUS_TELEMETRY_CHECKSUM[3975]: 379ecd29cb50e96894dc0075711f9d5ddc77dcdc0cb804908f459cb6ec6d77a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3976]: 5fede2ab8281ecd771cf96f66650252ba98aeb71b60986bf4ac894811af90ead
# AUTONOMOUS_TELEMETRY_CHECKSUM[3977]: 24a20710b9ce7896d4450ce98c8fc0ed6a4162e8a43606ee5f8032736e012e96
# AUTONOMOUS_TELEMETRY_CHECKSUM[3978]: 91b5f9fd78d8597134914282ef0d5aa67d35f701c864d7c77aa87cb5eec6f360
# AUTONOMOUS_TELEMETRY_CHECKSUM[3979]: 997e5ee289bc8b4dce8b475866e7e543f6cce782416433ee5274554ba08cee38
# AUTONOMOUS_TELEMETRY_CHECKSUM[3980]: 76b531c2ce34cecafe3f5b7114e2210fd7227246a301e6f5757a9caffcca155a
# AUTONOMOUS_TELEMETRY_CHECKSUM[3981]: 50dbb5ae7c0d2f4fc95ad146087d35844c185e8610b516217e063baaefe3c241
# AUTONOMOUS_TELEMETRY_CHECKSUM[3982]: 04ab3814e4845d7da7f78cd003494182854114c1fc93e6881d82f2544ce997e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3983]: aefa3cb1bd03353e2e850b498ae636f037d01c6f2d16fa8b9810cb0566ff1638
# AUTONOMOUS_TELEMETRY_CHECKSUM[3984]: f59b9ec506bacd8291562e6f505245e095b50d34b931e3da3d2552505291cfda
# AUTONOMOUS_TELEMETRY_CHECKSUM[3985]: b2816eece855277f6bf850b979df87629b3daf88cadd8cbcecf94e0d3fac5db5
# AUTONOMOUS_TELEMETRY_CHECKSUM[3986]: f73a37c42bddb4d28e4af4d23edb1fa49264f33a497d1655f7f4c20e4c7a682c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3987]: 7fd5a01835410783c2bd214f6826b683c6ca914287ec7d9d85aef5e27118f6a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[3988]: 6096b870fbad378073620dc88f3bbd45aa1c865a07068774f2f90b0a659367a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[3989]: dbf19aa92b29c8983d287c91e1eb19e43d7251c85e556f5e48723c1c6ed8f6ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[3990]: 29491263a6c05035b097ecfbe396e51bfa5382a9ca5b0d0c3c1ff415115f251b
# AUTONOMOUS_TELEMETRY_CHECKSUM[3991]: b020bc2200b1177dedb4b35514a2b8868b04f7408f7324498838c65bc00b1c08
# AUTONOMOUS_TELEMETRY_CHECKSUM[3992]: f8cb780ba37e6d92dca62581f2f9461f2a59803b1cb12a3c679061c9cf083f83
# AUTONOMOUS_TELEMETRY_CHECKSUM[3993]: 856d605915de7900f30096564946eca7180b12597bed498f7e7a3ed7c6815477
# AUTONOMOUS_TELEMETRY_CHECKSUM[3994]: 2d9f45340bbef1c92cbfc790c0e9bc51e3a492bc0ed30336a2cf15a9a9992df1
# AUTONOMOUS_TELEMETRY_CHECKSUM[3995]: f9f031174e77fbb3bfa2480e2e0c7d1957a310265e2e20bf1523fd0f9a457d7c
# AUTONOMOUS_TELEMETRY_CHECKSUM[3996]: 0251184cb48f328da9586f1eda1b8f14c9c58f172bbdbbb11dd067a90631abdb
# AUTONOMOUS_TELEMETRY_CHECKSUM[3997]: c60fe45ee55acb761c314b046dfbb10775829f9e8e9e2dcd04e6c3c8e91ef741
# AUTONOMOUS_TELEMETRY_CHECKSUM[3998]: 358fa905bdb07736eb4c31b1d0861bf3403a1889b05ce1abafb0fbf9aab57770
# AUTONOMOUS_TELEMETRY_CHECKSUM[3999]: e8fc9693fb2afd89e8beb2c0b086237c5ec9daad8bb60784baebcd069b41995c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4000]: 673e84fbae8253377fb12c8ce98527b88ea15c2bf20a4dda1ba589a03a5e2b10
# AUTONOMOUS_TELEMETRY_CHECKSUM[4001]: 12c4350d0ca53729ee07cb5df77f0e74f5a9670cadc77262af2f690560dcbef8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4002]: 5cbab757a016948cd55e9dc1b978100d7426f5e1ab6fae8943b167448c1354bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[4003]: c55c67a181a8fdb1d86c607745ab52285e705eea3d92d025a1c5321590ca8910
# AUTONOMOUS_TELEMETRY_CHECKSUM[4004]: e92dd21cae762e20e25ae82e8a7d24639d03f9b456d028c709836551ed3ecea1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4005]: eda91a24b4a8772d88324cc63324a448ad8eda0e1da29a611d7195bed212f826
# AUTONOMOUS_TELEMETRY_CHECKSUM[4006]: 29ef76891f8983bfd9d23c2b49081a162dee5039b890b8fa05bba4633075e3c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4007]: d14e4d4eafafebd51036619a1713dcba58acd0e43ad0fa845efc9ced1fc84f8d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4008]: bfa79c9be341395a6f8890493250d3cb9477c81cf85accee84a96383fe5a7d3d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4009]: 66211366864a112b71cb8bd737c00c5bff21a1274a915fab5b543e2b6536dd31
# AUTONOMOUS_TELEMETRY_CHECKSUM[4010]: 05934e01bd6ec9672ceb9c661f263bcd7f0b0352cc18028cc4acbd71a377a2b8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4011]: 84c1933477ec060cddad069c92a6024f492e8aade750e5bcbbe6c803b291037c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4012]: d72585b8026ec293177c899ddde0341a517b6073988a450d14248594873212c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4013]: 946476b8ed33e7c13d8e87d7916bfb39aa2608273444ea2791034e8b6d88e3b3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4014]: 1b350d517a94b64ee6e57337147abc94fba07754596de395c4e29a253cad8084
# AUTONOMOUS_TELEMETRY_CHECKSUM[4015]: f65244dc2a7d281e2e278b9345c83f3ef2e81f8b5bf60ea425ee4be3e0a82c8b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4016]: 192be955a22a4587063ceb5c7de0623aaf7d83b6e26ad0e4d5634b5f880a9d43
# AUTONOMOUS_TELEMETRY_CHECKSUM[4017]: 94bede6e2a506ac7b1d1bcf3cb46b15d0f240791cf8756f428cf47d075233b87
# AUTONOMOUS_TELEMETRY_CHECKSUM[4018]: 3a95f7854551028dd6a9e2b15b275164494ee87858327eb9a5c0ad706cf28b12
# AUTONOMOUS_TELEMETRY_CHECKSUM[4019]: b81333a43147059609281c7c40a60bae51a3684cc83b11234d376acd05c88403
# AUTONOMOUS_TELEMETRY_CHECKSUM[4020]: 3965a84754f0d60d7404c1558c04164429bcfc7aa25ce526b035300e6e44a97e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4021]: 6dff0f2e6dbf573e6d44e5fa2392d9907d852c330bb09aa2247d77416088106f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4022]: fd023a1e85b37ea8b4e6ec1512b5df0af71a955d95a5cd1fb5768bf7a32712a1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4023]: 0bed2da17ef1d046094eeb76268ba0209888646ab6cabd8e6b1217bdd9c55e53
# AUTONOMOUS_TELEMETRY_CHECKSUM[4024]: 1f65c6b21a447930804f8e08016e1a3eda9405e1e183c28b4d538595a72068c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4025]: 4e07b5f898e62048b05e441297d44863b718c5c789b24ec8ef6083d3a514afce
# AUTONOMOUS_TELEMETRY_CHECKSUM[4026]: c29af17d82b93f2844768caee19c5294fd9e4087122c2bcd38bf6dbd767da6e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4027]: c1e9a6fb9a0c1bd21ee2392259ac0cf0554559d7dbdbd0e38ff7a49411a75552
# AUTONOMOUS_TELEMETRY_CHECKSUM[4028]: 931ae5167c496b44de7cf944289f68a382894c441a915ea781e16bf123ccffaa
# AUTONOMOUS_TELEMETRY_CHECKSUM[4029]: e87a6f087f4dce26d3486097c8a6bda3e04f35f3f702f2bb201cf30cf4ec831d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4030]: b625b72cb415173c6707f7764b6971c398df27abe603e70fe5dfac8440e8fcea
# AUTONOMOUS_TELEMETRY_CHECKSUM[4031]: eb53d6d44f8e178508cba3f950c8948040663e406ff53cc8f7c5c954e92e299a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4032]: 0d26a24db1f28425eb6e182144f70352f4118a17975b01870fa8be5290d6b76b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4033]: f4ac0f419d6e3ca10c5f3c3233fa8ac2a5fa7d89e647666a40a42fb32c9a7f38
# AUTONOMOUS_TELEMETRY_CHECKSUM[4034]: 441f8cb72493254f5621dc95def3f1fd0bd6feee28bf4d77a4eda2be77b491c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4035]: b90e0e2b84a4bb16d937ff14374fdd200d92736c170b71cfc4728432be1f4674
# AUTONOMOUS_TELEMETRY_CHECKSUM[4036]: d7d52e0867b31b2feff2dbfe6bd7f2bbb6efa5953eee966dc7a598fb2aeeed1e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4037]: 34405f948c44393156b70d0c00b45e9b001cd8fa04ded7c7175d686e0d2daac3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4038]: 1944b783cea2e14d2f8a3d41c0ec52c1d5b291341bf02140b20c710d273494b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4039]: 7a9b607522290a8db07e236c783e8971ab2dba73c3be85d92e4cf398973e5851
# AUTONOMOUS_TELEMETRY_CHECKSUM[4040]: cf50c9d2fd3a0fd8d8348099e63e80057b9c5cda2044f96a2e0defcf5485225f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4041]: 1572947f17a480f608505181a608acdb8483d6c37ceedb2ca5eff9705f91fcc8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4042]: cc6bcb944a53c8fef728aacc9c0858936a4bed2edfefcc7d9d89bcd9a66322a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4043]: 936c5136d72c676ab77b79086fc20360c9df0a75de77eb399ba1478a7c24ffb6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4044]: 31b9948f827282c54e7834629246f218a711b3625d5fee0fae872f2f952ed516
# AUTONOMOUS_TELEMETRY_CHECKSUM[4045]: e724f16c41b39e3dfed9cda3c57fcda3ad1ac390fe0bb009a944202cc4f31ced
# AUTONOMOUS_TELEMETRY_CHECKSUM[4046]: fcc1d8caf2a51019dc48ec325e6d0ec86b3a8111560678bf8769538bf7b403df
# AUTONOMOUS_TELEMETRY_CHECKSUM[4047]: c6065d81c0f4cd096c419ea78b80f0bf2f205f4c2658f58e9bdfce002cc7cf68
# AUTONOMOUS_TELEMETRY_CHECKSUM[4048]: 76b76786f8e0f19b7bab632288df462c5371c1fc898178baaf1deff29e78b086
# AUTONOMOUS_TELEMETRY_CHECKSUM[4049]: 865cd514afe15197768bb67f839a72475dc47b3dc18d613a087d31a6ee68ce7b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4050]: fb394df1d1983da11eb6a3fa71a1df49956afa6e8407e0e5e684330423102046
# AUTONOMOUS_TELEMETRY_CHECKSUM[4051]: 6548ab6b1658815ec4de4defccd2685ea767d70249cb380f41c653a9a674cd31
# AUTONOMOUS_TELEMETRY_CHECKSUM[4052]: 8377a120adefec9790f1a683000555b0e841271a523e07576341fae29af99105
# AUTONOMOUS_TELEMETRY_CHECKSUM[4053]: 845b2dd2525ca410b51529256ef288a39747cac9efaf7990d7e6c5453413a2c4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4054]: 0a4c80efb5ccb109e5c709d2bf2ab7d1747a00ebc59cd469c1c2854b4778803e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4055]: e9b4576344770ffd01beef024a34d4f01de17e8daba0e4504a46f353f60ebce2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4056]: e21a755954097c91096d86ee99884fcae951bcb80de2c408ee9ae497c2c8e45d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4057]: 75078b3e2fc3f84467eaf883b3455ad1b4e1c528dd976d0e82e63a5360329ff4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4058]: 383814923bf42edd0a6b9e8d390e7d84a1737a30b782c8f905bcd00604f746ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[4059]: 26ddd71269ad77cdff5bf003501b81b7147c3c888254307173b39199709e6443
# AUTONOMOUS_TELEMETRY_CHECKSUM[4060]: e69ded11597e1c60c5e807b9c4feca9ee8876515def6292b858bde356221f32d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4061]: 766288316256f85e964155c979ac8b8682089febfd5058e3f9bab2cd693e0331
# AUTONOMOUS_TELEMETRY_CHECKSUM[4062]: c405f785cd2152a205bdca09807b4621d9419faaccdb26698657958fcaf4e3ed
# AUTONOMOUS_TELEMETRY_CHECKSUM[4063]: 4b4a13dab12a4c17970fb65ceb6cbcf717a69183157071f4e6aaa7156499917d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4064]: e2ba3d47152ce256bf93ae14667582286c5242d628227bd99e7c2500b97f0501
# AUTONOMOUS_TELEMETRY_CHECKSUM[4065]: 18c352cacac69b16b6fb34a0537c2390ad8d9b6d708ec18c9d85bac0f3a94a70
# AUTONOMOUS_TELEMETRY_CHECKSUM[4066]: bc16021a7bceeda9187133fb3de680d3a0cdd06355ff3aef6f3a59980dfdbac9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4067]: 289e2e9370522536bcae4d56536f0c662c7852d9792b14f9394466b021bff6de
# AUTONOMOUS_TELEMETRY_CHECKSUM[4068]: 07e39904f8174ed4749662f1d9ac417107c3949f79747330af2547fb43db9d66
# AUTONOMOUS_TELEMETRY_CHECKSUM[4069]: 2641b2ffccff27dc66ecff6495e12b8d370a165e4b6d691c6a6ece8d847307e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4070]: 597bf971cf3c5cb8cb54288ba60cae1073c1108b7e5e013203bfbe8d7f05c54e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4071]: fc74243f3da032eeaf94cdba3bdadaa52a2651ab72d04a6e91b5750e3e3ba798
# AUTONOMOUS_TELEMETRY_CHECKSUM[4072]: 626b52920c0ba7747868f666d5747f78a0607a891554d406732aec1cda0419d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4073]: c6c4aa65acd9e82478a3a5a973378220a3715ef3ec254df28fb1cbeb6e986fcf
# AUTONOMOUS_TELEMETRY_CHECKSUM[4074]: 3da831d1593b3dda96416e4c2f1cec8882a5969f997d3356e3b1eb461865b59c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4075]: 8e800eab82e5ed002be1aa9be5d0e32624d98f831f34815fc17e4e7fff227ddd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4076]: 35d6555fa160e0dd60c1719e30c06fe20b9302e099f4dde7c634548ba295c5fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[4077]: d9f7f487145b25d9012f8b02c31adaa7c118dd6226f4216e4635d12c67a6bb99
# AUTONOMOUS_TELEMETRY_CHECKSUM[4078]: 62ef4715988dde5a9b9b9f5a3e60ba5e90d053a28b44646425802e976d9cc2d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4079]: 054d816a5f338843fe103fcb145f6bc08d64c76cab034aa5b8a59af6afa5dc45
# AUTONOMOUS_TELEMETRY_CHECKSUM[4080]: 12ab7312f6b0aeb7c218dcfb211ec6f38362ba19e61d4b331e48dd15d9422c71
# AUTONOMOUS_TELEMETRY_CHECKSUM[4081]: d6234a6ea2fbd027b74d89248ef5ce63f522c9bbeed5e07fc27a71273adb00a3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4082]: 717d759609690d27a775447e141bc8b277276205603fa8c6cdb2f971d8c2f4f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4083]: 237301dff43b5bb78222b7084ff82b1a4e41301398c04161c9dab349e6f94a60
# AUTONOMOUS_TELEMETRY_CHECKSUM[4084]: 9459516fa25e8cf61a7b762e5dea1cfa4a9eebb8f71b10548e2eca4204308712
# AUTONOMOUS_TELEMETRY_CHECKSUM[4085]: ffc54400062914e7af0b032b52b34b45c7f04ae98cade3b63810dd83eba5444e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4086]: a2d419b901154255b43f5e9f34677ce8907aea0b51c5984f303705f878d98648
# AUTONOMOUS_TELEMETRY_CHECKSUM[4087]: f11fb0438d69d7efc701b791dd816de429ca53ce6c228c2ec3a5c956686cfa92
# AUTONOMOUS_TELEMETRY_CHECKSUM[4088]: f7f3ca8b32f25fc7660ea1190fbd72f211790dbc279c8fc8299dc4e407d0ff71
# AUTONOMOUS_TELEMETRY_CHECKSUM[4089]: dbf26e33a5dbb99659cb3dd1b3f835d4ecdb518dbc91f409cbba4245186adcb6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4090]: 53b7cc281144b16d0d49517548b5387f55ba656c98be1e63f30fa2163bf2dce6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4091]: f071a58b46b57d6a35319856fbf740bb4f6c8f87b5b8c8c325ad684d2de74d50
# AUTONOMOUS_TELEMETRY_CHECKSUM[4092]: d9e913e9c0fcc434c6b6d6eba7d27933128ecaa31d6a49446e5c4e64fefff5f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4093]: 2e9887bcca2c1a413ee62c19b3fa18c59d004fe3a586b4d07be0e23fe282d53f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4094]: 667977a2c2414135005d7dda148d18fd11bbc20ef10ced3d84ec3919d7507334
# AUTONOMOUS_TELEMETRY_CHECKSUM[4095]: bd9c9719569ebb33537f3dc76a295ee12de85f1b40c67b513cd745b9f897b12b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4096]: 7ded472a468eff39baec88a55ad42d5ed89bc944a547f07487ff99c01cad6fe0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4097]: 3633052a605f3c571192e4ed0971fd807f429126e8aa9a9ed35840cea4f6bf89
# AUTONOMOUS_TELEMETRY_CHECKSUM[4098]: 409f2a2f639307080b3ae5b28f19da48047ea7cb2047c49688e9d2635b21ecb7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4099]: 96cceee99208b17b0daa816ac76aecd309bc7b3c85c417967ccf2508649ed6b8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4100]: d9494e9c7b8191f79ffd5e00cbb03cce79b10dfecedf79c21cb95e3da75572ed
# AUTONOMOUS_TELEMETRY_CHECKSUM[4101]: ca5ea0cdb8b0ddf2e271863970f1534eedcaf1be417e432a3c4431f9c87b6aba
# AUTONOMOUS_TELEMETRY_CHECKSUM[4102]: 5270d9d28431efa6388f36e753af69e10992dec56c54432ceb428f7ccd5e92a3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4103]: fb8f7b1f473222b0d7eb183f49a03ef98a7e5f4a8edb80276a3d780283db983f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4104]: c979ce84a0cb9bfe53058dd21ecf4e95d815d7fa7e9791a96bb8bd970277608e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4105]: 28a48b19e61093b46dd3a11d329e35c8a7f174d13300793cabebd5b9ca9834ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[4106]: 5604f21e5370c68e89d517f55cec3d8e2240ad34a4bc9f8fe1ef959a6b86e26f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4107]: a32cfe1e42af7bf75135ff23dc0d07f1560098604f537c2eaa7fbb25426d91da
# AUTONOMOUS_TELEMETRY_CHECKSUM[4108]: 346bd9b2ae43beb3c2aaba098424032ff1a58578ecfed5c76e8c673ca27f2618
# AUTONOMOUS_TELEMETRY_CHECKSUM[4109]: f51f48e6f9769483c80235b100b7b7e411be5d31f6fcbdb20c21dbae313f6c7d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4110]: 1f3e10c53f0b8fc1ba758b8ff7e6e925fa031c275a82959141894649ba43e0c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4111]: 992a6b8578001978c4b1ecd6b8dff796a0ca34c52fdbfa622a98e374b2097f97
# AUTONOMOUS_TELEMETRY_CHECKSUM[4112]: a329109a75e7acccab0bc1b1ab3a7bc56baf90b5ffe70bbb55b549f383d99e33
# AUTONOMOUS_TELEMETRY_CHECKSUM[4113]: 7593ac363f6315adeb31b94a6a43894718d19aaaa204b0815204d5ceee4354b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4114]: 760c4e3dd0ab9b733688be52876fff9a99f941e81243d5dad95d2e522a96f04f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4115]: 9d29528489a5b7bdd496404260675ae92f33e0dc2cbba44d11f9dcb9ac9b97f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4116]: 9d2e24f1762662cc2d258f351a4c26a3ed3ed043c41aa67038bffe0fe40ff149
# AUTONOMOUS_TELEMETRY_CHECKSUM[4117]: ac695dbde135f5da659b881c2da31740e9a99c45cba4ad33c3b7746b01e9cc4e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4118]: f4b5349c5d7ea8b942c7927f42f6db464bcc2e67ee202de0153d79ba86c180e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4119]: cfcb3ea55624e4e0b4d8f28450d2adfe1449b9fb20eeca9d8f59617741d466f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4120]: 4730fb08b81b25381cefca818318e750c629b9039f84c0d4cf57d09fcf68f9bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4121]: bce5929c7af5f17ca1a46ffd4bdae41124c1ffd7e666fed2ff54fc14c5b4ea38
# AUTONOMOUS_TELEMETRY_CHECKSUM[4122]: 340eb806f5f2042f088ae12deae909e6ccca052153bc8429552e88b42a3f1e01
# AUTONOMOUS_TELEMETRY_CHECKSUM[4123]: fae675b9830c27d96c6660b0fe64863658b0b343adf01aaf63ea611b3fae701e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4124]: 4ec0a3d27ac7ec1bca55ddff4fc2499aac4d9b8bc1e514bf77e7869bdfd29dd1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4125]: 657d5a030868c136b66b95d60f6540aa7251d078b6b218ba439c6107a1cb7262
# AUTONOMOUS_TELEMETRY_CHECKSUM[4126]: 435ed2db74e45d78969fe88f9a825c12c11dcba8f3867f2dd257e0974acba587
# AUTONOMOUS_TELEMETRY_CHECKSUM[4127]: 4c5d68f67321a085eef7076f730070e342def0fdf577dad9039dd2ea7a2263a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4128]: 593162a1196111a4637be56f2d73c11cdebf96dda001d31fa029cb3c53fa86e4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4129]: ae5ad98a0a71ef80a9dbd3c9d9e3b8cbb8087a1ee179d8a37f9e36b88fc2b3fb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4130]: 04844cacde2a5052f37d89ccb7568ac1a61396c6a5c3795457835e403a88a283
# AUTONOMOUS_TELEMETRY_CHECKSUM[4131]: 3f37c6ec75c6b89bc343f627d8ef41583b83a796bbf95193a1fe53fe1472371e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4132]: 467e2f5304a132aa264d3232bc016912c7440b9726bd4fd18d94b7ee2301dfa1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4133]: ed8e4f2f851ae4c589a345a96836ce9f195f956b2ad1172cf87d2d12e2261a95
# AUTONOMOUS_TELEMETRY_CHECKSUM[4134]: ca2f010df3e82e3391b7e3022c1ed66478219b5b8b159246a75a4b42e5ff59f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4135]: 4c164944cc9b3a0bdaac324b29f05b7b4f9dc231c629729f27343feb5d8374f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4136]: f5aee23c4c8ebaa09c0f2137868ec62598af81a7448a8e4bf34e42face4215cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4137]: 8edbda0f93d407929607db401ece6f513ae25b134c0d1de7c80a693e4de58e50
# AUTONOMOUS_TELEMETRY_CHECKSUM[4138]: 4d575ef950be64ea933a4a0b5d29b2acf8d0c2daf2d9635443c078e3fc1167d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4139]: f02f7a1e4255a5f3690b60e74c514ba6004746076d1ae936280c4c02c4836fde
# AUTONOMOUS_TELEMETRY_CHECKSUM[4140]: b5d7d1e70252f13d2d984d3504196ec4d8d5cc3ec572132944e9ae37d6c4e8b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4141]: a98f0499b28c09fc3e7eb543cb0f77531e4cf4940d05090b2c1a02903dc195ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[4142]: edec6818f7b4a2fc41186e0803eb3da74ded64d4d505c5b6b22deec71423867e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4143]: 2f18e18a680f4e74e4f966c0e66a2109c304ae7fd9b7ce3361974e7a5db7d04f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4144]: 37352732ad73453a344ced124e15e1bd5641a505ab4e718a64bdd722a6bdd205
# AUTONOMOUS_TELEMETRY_CHECKSUM[4145]: 15c106d848d1abf918a6ba8c58debc510fc92e0527ebbe40ed8193cce72d1d7e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4146]: 2bf473c2edb0910719b7194bea980ce197c468522ddc4c1fd7a47de693a13477
# AUTONOMOUS_TELEMETRY_CHECKSUM[4147]: 12f1ac8b37aefd054e903974f8129ff06e434197940bd82fe6cc2c4ad20ec0d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4148]: 7b50418bc99a7ffd1b617a36e4f386c94b9252b62af2b19f6d0a9bdb438a4c17
# AUTONOMOUS_TELEMETRY_CHECKSUM[4149]: d64de3821e9b466ba006506f6b55d73f4e911431fde10559f9ec72748b818ca4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4150]: dab6dde6935933ca72264d20b7e6786621dcdd380668aa1b52aa44b9fb37fa17
# AUTONOMOUS_TELEMETRY_CHECKSUM[4151]: b55765511527ecfe4459b16d7acd4312331233ab42d55a312ed1d5eed47bbf49
# AUTONOMOUS_TELEMETRY_CHECKSUM[4152]: 9fd924c09b02192d4865e54aead727be19dcd1f341e609f738c4fd7be0ed36ed
# AUTONOMOUS_TELEMETRY_CHECKSUM[4153]: 26cfabcff249bb86c7d49cd70e8a00910a0623a1ec0b74a0f4d5355691fe58c5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4154]: 0403ad3dc81b305792dc2ab1b3102046e74400471114272c5f4fc0d33ed90fa9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4155]: ffc54ce4da77b8a714ef0fb0170d7fc9587a57064293f6db582e4a961fa06a04
# AUTONOMOUS_TELEMETRY_CHECKSUM[4156]: fce5d9b8f7ea99db9da9e20ec9f0d5364eba50bd2efc27ccc4d1a6717e1f52dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4157]: 20a1ebe2629862bb7bcb12ba09f2af8b5d13949c23e67b915d031a2f138d21e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4158]: c411b79faefeeecde90cd46761c35165101236ff6d31c5b4d5b33b0c95fa899f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4159]: 201e04fd5d05495e37b3c1bbf20513bc810fa70c60175368754098f1861f008e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4160]: de96f4241a0007582466be58298ee8227e55ae5c42d1ef1a53a8ec0420f27991
# AUTONOMOUS_TELEMETRY_CHECKSUM[4161]: 7cc50a14e3fcb3b2fa231d63c1b61f9937f2531d1f782ee7bce4bd679aeff2da
# AUTONOMOUS_TELEMETRY_CHECKSUM[4162]: 0b6885f957fcaa5001c619c5ff6a26b5dedf7adacf2097ac7f3b144fc6017fa0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4163]: bdebe127a888d29a79cc8cd841f7d3197b48bc032dce4c5b62a8e5dffca24be6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4164]: 234d4e90e86db53278f3b7700042dec183fc9ea970bccedc675443571a42dbb4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4165]: 89798a5aedbfa3cbf368ce3520e646208465e7a736b0491e62e0a503d0ba89fb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4166]: 479886b58f3ab2e33fc7c812777146c9238e9040358818954b2c2b6967861e64
# AUTONOMOUS_TELEMETRY_CHECKSUM[4167]: 4392d67449640108ab4ddffc49931e5d457bee7e2a660c1d3f7b72ee86f97e70
# AUTONOMOUS_TELEMETRY_CHECKSUM[4168]: aefe1a636bbba728671c1c80bcf14cda8960089a322b563679f118c979ca4563
# AUTONOMOUS_TELEMETRY_CHECKSUM[4169]: 14e66ed9d41321573f85d151cdd7d61445c03e8e35c1db77054741489edc10f6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4170]: 9f39a914048f241c1a9390900326df811c4650568ad730a18a01aad007bbd476
# AUTONOMOUS_TELEMETRY_CHECKSUM[4171]: 00f065e96c1b1d97f641ff59c2c5d3cef736483e1aac6843d83161793e6cd43b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4172]: 84def494be1c0375e0a813d271ede3a25926e00b3cc9ead610a21ce34e7daa61
# AUTONOMOUS_TELEMETRY_CHECKSUM[4173]: a969fbeae12ea6cb46ed1d03f24eac8611c3f95e7508249f2801ebabbc9c72f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4174]: 3a1ec675d2b3b3bad2d43bb08e25edbf3a627898f05c442932e9203a39b11cd7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4175]: e905d6aab25bced8a731a3ecd48e23458ce1d8d6df6553b3a7ff874abeb51db1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4176]: 9c006facfbf02f3f9e6271dec2a0ff32a6ff705c32ae97084c014b19f9441e53
# AUTONOMOUS_TELEMETRY_CHECKSUM[4177]: 967ded21d023948ff3e3e109916ea513d234ffb9c35fe6c6314e1fd066f3df4a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4178]: dac49dc259b44bd40c42cc0e14739a5cf26b157f74ef65c037273d08b436a542
# AUTONOMOUS_TELEMETRY_CHECKSUM[4179]: 2a92ef8dc81e42acf8d18f0e96c229f5148930d9f2a5c808aaa27a4237214c77
# AUTONOMOUS_TELEMETRY_CHECKSUM[4180]: d04f2a4546676fcb9e8054cb135e7c914b13f07a983a004a9fa2ae9686084104
# AUTONOMOUS_TELEMETRY_CHECKSUM[4181]: 57c8c1fa294fd7c91ff5cc594c4125553ed08c5a73351bcb257c630f1c3ac9bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4182]: f0c94269084fa59767276d61b1232ae8d3b2d4b8c424e96b843be97a79414db4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4183]: 56dac1f9ca5bd9429e6a706a85ab46134bfa26a346a0c210be95accd36720d7f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4184]: 8598b2b5f87acecb05a5c3c50a990894ba66e9ebf2a70dce3bee05fb19d6f6e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4185]: 8e00600c218addab34fa1256dcf7710d2c6e9129f76c79daffd67f04047548c5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4186]: 04412627563b8c7b3d2e46fee5872a1ac67b07df33961109ae8f3f014cd65f4d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4187]: c50c4e99ee6642d82b0414eecf74511b761572ee0d25f0f23814f827d1f91dc2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4188]: 3490437f2c7a53793d8b5de34bbcb8e13826d7fc9a71779ece2e4cde3c85d8c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4189]: 817d8691248b62efd8b8e6183baf5f63ce731c6c2ae6fceac20ced46bd207abc
# AUTONOMOUS_TELEMETRY_CHECKSUM[4190]: c6fc29afeb18e1ec8d592744e2602b80bfc501597fc8597f279db3fe9c094266
# AUTONOMOUS_TELEMETRY_CHECKSUM[4191]: 5cac2fe72f45aebf1eb40df107674ec5ea7c356920799e3f5f6faf03906c2c52
# AUTONOMOUS_TELEMETRY_CHECKSUM[4192]: 273e74346ff1b390ce69c0dbfe18f846771d18d5244cb6cfd1b2e271257157a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4193]: 5b0103c3ee61362f23def9c0eee8ddd25368540fb87a939c12b3fa41862533e2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4194]: 5955c698f4a77643e312d68ec24b6996f68483d31337f942c07e52bcf34e7160
# AUTONOMOUS_TELEMETRY_CHECKSUM[4195]: 28201b49f03f9599fdc0ef0a7ee034bdcc798725ec6d2c64a8510bfa85abbfc6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4196]: 63036d355cb76cfee3d7d68764fe1f746cff4d79854b0b1e7dc7dbb01ebd68d7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4197]: 2e473aa8ca58e3f78a5e692555bb7c71fe29ce6bf5eed686308bce8935cb1b21
# AUTONOMOUS_TELEMETRY_CHECKSUM[4198]: 16964d7b1379af4e729fbe1e8727325641546eefd1e68fb7e3c3390a66120f51
# AUTONOMOUS_TELEMETRY_CHECKSUM[4199]: 75b758ff9288a86e8c736e1cc93b53af894d7018ac09a0908aa9caa39cb8ac99
# AUTONOMOUS_TELEMETRY_CHECKSUM[4200]: e35ec55d6d499aa9f636bd59a18b6f6bd99d01f0eae73691051bb20e0a6f9fc4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4201]: a3f8a6db661bb23e01da201bf350dcda2299a3f48d132f2c4908b9456de3d50e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4202]: c1b51678eac1ad537e7e99047854dad7fd6e5b4864f0ad07bafaa85406a2bff8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4203]: 6465e98f40eab49e49aa0de901cb984beb953cd4de5689073df33c95cd156dfb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4204]: eafcf55d9fc2ea68a52a8a26c04f42316c350c89f89b20fbf32ad915d6652751
# AUTONOMOUS_TELEMETRY_CHECKSUM[4205]: cba54607ec0d7883465ba1cf13f832d740358e1e1a96573efbe5c124b4972155
# AUTONOMOUS_TELEMETRY_CHECKSUM[4206]: 31566ca90e525493a0ff51c1385de39000800c76f031cb3f3c28fdffcfd723f6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4207]: 2e42cc202e7f91a66c8930caafd342f3ad8bc13cff5419398f3e2bb1c5e54b09
# AUTONOMOUS_TELEMETRY_CHECKSUM[4208]: f40c53499ffd5379f31eb60a69d06ebc919509e4594e8295c718b85f1a224cdb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4209]: 26f64ae7ffdd121db68c40727741006c52c15fcec9a6cd8db71cbb5a741546ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[4210]: 11a3d97c3acc3f81d6dffd2beeac3564445ff165d56d85d3e0585f555fb8d917
# AUTONOMOUS_TELEMETRY_CHECKSUM[4211]: 04d71c3d6c7275052b91cc6beb5ffc3dd2265df83c87ff2385f332c840bdb99f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4212]: 82b9f43d30a28939165a51d743e689080fd189c145d1608dfe13fcb7fdeaebba
# AUTONOMOUS_TELEMETRY_CHECKSUM[4213]: 3bd013aa78250cc072bb71c05d8d1afd46833fb7ba29d5a3ff3a387a6cd13b0f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4214]: 90a02882d8d759b4bf9eaae8fcdabb74a0ea917af949aa64f07700d7185e2fa4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4215]: 7061c741e9141c147ad77b158e5ff93f91f7fce9ee4f36558cedb8e9b474ce07
# AUTONOMOUS_TELEMETRY_CHECKSUM[4216]: b9d36351445353564d75758f6c2680634e4936f59d230b44ffa049cbf347f0f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4217]: a75728d5d2ae14e173d20db328dd0cede52f383fa0131c88c903a3f03ff10b01
# AUTONOMOUS_TELEMETRY_CHECKSUM[4218]: 8efcba93c10e1168bc810d11bbb05b3b644490740438a9a6275cfbce8ba512cf
# AUTONOMOUS_TELEMETRY_CHECKSUM[4219]: c8efd9988a380b39249c11fe8f6b90f08ebf8e8f1fb5247428d468005271e733
# AUTONOMOUS_TELEMETRY_CHECKSUM[4220]: e6f922d26a6edb5d64de5d979eed4240ed47809cc5caafc7e7e623abb8ab2713
# AUTONOMOUS_TELEMETRY_CHECKSUM[4221]: d103eecd44155f9a0967abc6f4412b9fc2b8a66473ebea8e5ce75d9f827a49ea
# AUTONOMOUS_TELEMETRY_CHECKSUM[4222]: ceecd5e83c7cfc7a43fe2a29a9fb3b0eb63db24854f4e24a75eb53b3ca6b8727
# AUTONOMOUS_TELEMETRY_CHECKSUM[4223]: f9e4fb54176800fdc952cf49934486c2a89d3e2976e9e59785c18ed4172fedde
# AUTONOMOUS_TELEMETRY_CHECKSUM[4224]: ddea2a8b401fc59362fed5ec322b31e93b496f1f8bce24a468afb3b35aa4c9d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4225]: 20bcb399df289bdb3bb463e42fa04422fc8d6e5b4984b6e43bc793103b0dc3ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[4226]: 278e18a0ecc3f8e2b9eb8e1eb5365d365c0e6b3595b04e71c3ff016bb182e078
# AUTONOMOUS_TELEMETRY_CHECKSUM[4227]: 9600fd53e2f6af68692bd9e49190015943eb693f0015adbc83409698523bb46a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4228]: 7ead8e2b241513d0f37f28c87340a1b9aad7ff33e2f98eef4461606331b83355
# AUTONOMOUS_TELEMETRY_CHECKSUM[4229]: 4c2e468a26205e2b717dbf13a128be95947a66f920e31a3734662030f0de53d6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4230]: a2820e22db8d68a864189003fb4d5028534207eec5c567dcf64b8a0e806888fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[4231]: d9b6da6f0a27e299afc72e7848b6dddaadff736fb7ebe442af662b42823597c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4232]: 3967e16a922d9f083d8136625fe6bdc61e6f7546fc61ad05e985ffd03228c891
# AUTONOMOUS_TELEMETRY_CHECKSUM[4233]: ed07f2c3823e90d9c714d62231779895a4b896875ae0e2eb98cfe034507433d3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4234]: b7de8a4da398ac960f4310f814c5fc3b9d50aab2654cd0d98e3b119472691b66
# AUTONOMOUS_TELEMETRY_CHECKSUM[4235]: 827eb638cfb8578ca6aa142f0a7f0c52da48a7188f3881323750ee0be7cfb95b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4236]: be3fe9fece1800f80563ebe3697c0747b1fff40b219d7eab433d54ebfb22a1a5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4237]: 29c422b300332fc71841df1cb3402a9efaea26e4f861c3e92de8eb1b15f3790d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4238]: 9666af07406196f488ebd7fc3825d80d257a67baacb8dfda9958194a847a9258
# AUTONOMOUS_TELEMETRY_CHECKSUM[4239]: 7c961611eb2962c487d671bf50bccf60ba86637809fbcdf81c5c96f625d8c5b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4240]: 9aa86215ea9f2bac033e55279b330f34a89d0bdbca0e139d1dc4b632a2721044
# AUTONOMOUS_TELEMETRY_CHECKSUM[4241]: c7e75ce4d5253a6d6979e93af95f5129f9694802b28af9a16953fc4d19ebad74
# AUTONOMOUS_TELEMETRY_CHECKSUM[4242]: 628326b5484740f0cc57974a1502e40bbd27df692595998ecbd0ab90b91eec70
# AUTONOMOUS_TELEMETRY_CHECKSUM[4243]: 90800e1e749f3086ec6558473bfb006da704bc2a6644bf5a735b3be99fd2b00d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4244]: 2ffb797b198f22dbfcfef4e0933f498cfcecb288bf0214b3ea565c27121a1bf7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4245]: 92cf296e758a8e08669c04ddad26587ce9cbef2d2cdb48654550cde1184c2382
# AUTONOMOUS_TELEMETRY_CHECKSUM[4246]: d0c0d51a473fa7b42969344507004bd79be86bef03dff8cf8b0d3683c843c69b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4247]: 64d598c221938daa502da68b12895499e965e915a6a3303427f3ada50aa39d3d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4248]: 4428da8ae2e2dc2e22cbed8cc36616d77ff3d447838f8a1c26cb323b9cde9816
# AUTONOMOUS_TELEMETRY_CHECKSUM[4249]: 0bb648114a8d9c2d4f161ccb7ccc9f90a3b1c584e48e8bd1aa54db23c488c26d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4250]: ee4b2d0d27fbe2f809033cea08f78ac9f007cd3fcf3fe0ca1c7ac06a9baa3254
# AUTONOMOUS_TELEMETRY_CHECKSUM[4251]: 569f5e2b7252c0becc848a034ee0ffd0e5ccf2e8326ef6bff64ae208e3fadf2d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4252]: e2505aa46f57f993dfd59494a9db4da44e7fb94fa2441a64c056f935823b4067
# AUTONOMOUS_TELEMETRY_CHECKSUM[4253]: 59560eff1aa0d3d2d0e629d1605aabbbc0eda0b13883a4c347cefa7dd95d9134
# AUTONOMOUS_TELEMETRY_CHECKSUM[4254]: 79fc222e1c497a79afb9b7145d4adde49d68960496f35f26577f29cd62ea913d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4255]: 7d5add815a9349fe6260fa63faebcc433b371554572312cce19875715496f1af
# AUTONOMOUS_TELEMETRY_CHECKSUM[4256]: f2ea63fb6a3092ae7cdb3d6916a92ed3b74981f5b3987e018bf684666c7e8cf8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4257]: c91e548935391738575e4cf587bd7ae20299b4b82118f5e262d5b8843d378267
# AUTONOMOUS_TELEMETRY_CHECKSUM[4258]: f97a29d74f7312d4229a89c1823327301274484166ff22bc71dadc8ca143cb1f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4259]: d6bd0df2edfdb70e0085f4fcd12dd5b81be9d0c28f5b92bec383ae05ba2576d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4260]: 8285f43152a33d41fe105895f40aaaade0aa001bd3b62f7f0ce2b4b9d2e6741a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4261]: ae0ab1fcb479e61465f75c742fbef9da71d54558e07615e50ad785953ba782b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4262]: 89788a2661a171ef3f51bfb39df5399154da95d1c37f382f949b0aefdc6fa620
# AUTONOMOUS_TELEMETRY_CHECKSUM[4263]: 6b01510b2314c550d8af837e93aad7e0fa7d3ad8d8fa0483ac767acc012b8c15
# AUTONOMOUS_TELEMETRY_CHECKSUM[4264]: 976f27bf0e40ac052323053ef0bf9bc2f39c311461c6508a512f3673b5ee3637
# AUTONOMOUS_TELEMETRY_CHECKSUM[4265]: 2ecbf9709f273a69876be9004128d38f7c3be90fd0a4dae159d03932bfd86e1a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4266]: d95d81c09c48ec9de555f1b45ac7ca6a56bb171246c68782571d822adbc02010
# AUTONOMOUS_TELEMETRY_CHECKSUM[4267]: 5d6a39db63e921a628257a9cd25f77ec916fbc377370caded2a51f379e5aab25
# AUTONOMOUS_TELEMETRY_CHECKSUM[4268]: 86dfbb33ed08508f2abbc7c8e9cce79835eff0a9c7b7a5bbe5924682c89bd396
# AUTONOMOUS_TELEMETRY_CHECKSUM[4269]: b8ffc20da89d9b618294abe5a7ff8a15f6e42e309d2c456b482b0a607d583fa3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4270]: 5730a570689e9dcefbeffe3a5ca0dc42ae40910f5451d0a4a901c7118fb82bd4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4271]: 2e51833cbb203c040df834b20620da0421a79cb067f2095d64a1e702f48ccbba
# AUTONOMOUS_TELEMETRY_CHECKSUM[4272]: 716e090ea14c888c529580d71198236fa342de6b96cf5ae2c7749a581c09611b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4273]: 2510e426619be03ba4cbd9448132e5371fb6e9684bab43498d6c26b78f3250f2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4274]: 9e616b8e3771d1ef4d0729137951415790af80f28c499779124df32f4d7a128e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4275]: de26564692d8c8189df2680f204b0724882b4619ac1d0f2bd9fd0f4f2410e345
# AUTONOMOUS_TELEMETRY_CHECKSUM[4276]: 9b014437ecf6512b8c741bee538c2369e7df86c18e9a1f786bdfaf749d455a29
# AUTONOMOUS_TELEMETRY_CHECKSUM[4277]: a0b07f7d3147e6cb3ded073b5e8bc83bb5801ed4d7a83c56beac3bec0822b143
# AUTONOMOUS_TELEMETRY_CHECKSUM[4278]: ba93fc2d89d00f1e086a67224431b497cbfdec625d1b5d8667a36f5007cad967
# AUTONOMOUS_TELEMETRY_CHECKSUM[4279]: a4aa4b35e776d81599a1315194d46a8e80b87ad49f9d57e813194d8c1f2902a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4280]: a575b8c8824eb0c5bf2b801c888020d9c4e55d3625992f324ee54eb7f27ab36d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4281]: 0b698f684e0fc51c3d85904982605311ac906b3913381266bfc65c8b2238b6b9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4282]: f5b95b97c0c98f98540e372c0b5fd3432196836365656a828f42ab16b88f6932
# AUTONOMOUS_TELEMETRY_CHECKSUM[4283]: aa337050536d3f98f7aaf55ef93b6839b4c0bdd4eda63bf9872bb4308f30ac9d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4284]: 075655a2806b0e6f88830c785ee2860a80ce9342279e3355152839bfb221424c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4285]: 5e94b950483d9a8b35d59fa38ec44ba77c52cec6e48555943aa6c9ce77dfb184
# AUTONOMOUS_TELEMETRY_CHECKSUM[4286]: 2382b5d62f107647238f5648a42a500e8f2807ed3e6b78e8c90ae3104ceb2a0f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4287]: 854529c6ea3d5766cf1f1956030cce001cbe9184ada2e51888aa40e207a92371
# AUTONOMOUS_TELEMETRY_CHECKSUM[4288]: bce9973f190864887924d093960c3b8279695d4c8f6a5c8a22aec1eb632cf4a2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4289]: c53232b265263e9c09536bc0dd373444802d417dcaba8e38cfd85551c156fba8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4290]: 87d214304fad7f6de87aa180493bdd537eb9e21926219462f642decf26022ede
# AUTONOMOUS_TELEMETRY_CHECKSUM[4291]: 2868fd54d8d90a477277a4939887dfc255f82750f977944cdf1cee9cf2bf4d8b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4292]: 8e0becc6174795b1196655d3240838391146d748a8dd05885d29bdc6df17be33
# AUTONOMOUS_TELEMETRY_CHECKSUM[4293]: 51e0f1e45be6c5e415c75692701d3dcedb493cad6d33f3ae960e159795ae97e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4294]: 274d12a693ab5848f8466a0aa3de2d5af563b7505e888bdfb7c96581cb83c79a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4295]: 6340f0e5542d1077fe922b2fdd3b087dcce6c218906ead68c03b770562f5ee09
# AUTONOMOUS_TELEMETRY_CHECKSUM[4296]: d070a88ccce3790ecc4393ad675ee31bc79f23432637764f771ee7859139c9da
# AUTONOMOUS_TELEMETRY_CHECKSUM[4297]: 6ecf0c1886f3130227796a9d2d4f05fae890e951244979f09b334c89f3fbffc3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4298]: df03636a04e2e0ad320be020bc9849179a2cf3b61539836df943128135b732c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4299]: 1ffc5ae42b7e1c96b00caaff0a79b8c3131fb666a5a00c33c871794b7e4e06d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4300]: 379dbec4e5dc936359ed3424fef09e2b240db9585f673045a36b434198305ea0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4301]: e9897d9b59c3e80426053a84d88a105f1ef5b777c9e003852813abf2b4d0ca25
# AUTONOMOUS_TELEMETRY_CHECKSUM[4302]: 21cbf01b273a71ee66c477df0c64a514adbb46b943b07330c39de038bec6be2a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4303]: 54b99d00c05f25f21cb1b9979c9ab06c7bb533c84be057d16437b72294543c2b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4304]: d8b7b9f13a3a31538043d0fb8332897bc60b024f1d3a3e2fb0dc74baaa9bf1f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4305]: c9ffa103040f49d02466032401429afb3a560805423091c8a6351d72d7a81ca9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4306]: 39cd5e9fd9f6abe098496ab655c490e4ca9c80ae0e39e4bd789b80be069ea1c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4307]: a65c31170f1c412b0a0793e3608037fa1357518971beb796d9813e2d08efbf3b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4308]: f8a69adfe3bf96e9e9d10894a60aed6123f4a0977e647a87e48a4169395404b4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4309]: 0883aae68151fae4acc5c7f8471ce269742d7be1fa9883c1eb7d93aa3eb42c70
# AUTONOMOUS_TELEMETRY_CHECKSUM[4310]: f4d69c5ba9b0d279ccaf9fdb842acdb9d2bd9471ee258830f4955630428ddc95
# AUTONOMOUS_TELEMETRY_CHECKSUM[4311]: c7b5f9bda9c7fe66d249166c46311326dfec9508bd0926561c2782fd04abab5a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4312]: 773609a7612c81fce8bbda09e07f33574eeff5a14298baf7008036450ef121de
# AUTONOMOUS_TELEMETRY_CHECKSUM[4313]: 6ca9016cfdd45cb5fa0c29c44199c1bd9d5eaef050a57afcc9f52b2aaec7852c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4314]: 4e6579d2358489a70f6a13e4459e49bedaf766c39a3e3a38684c14ae759eba1c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4315]: 154b466f567dc5c808e4653d0f441055e030f555a3bfeb688260b100f60766c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4316]: 3f09eb5d1f93f88c353d6be124f124f5f2c6f91abf59bdd8429263c64c283c68
# AUTONOMOUS_TELEMETRY_CHECKSUM[4317]: 6e785739504f8a7d8f836b9a9e01d8b053124f7abb598cd3929dd6e2aad4d72b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4318]: ee4486a561a61ff409880bac52d2b76ce8559e1a09a2af7167526c4b42c69c10
# AUTONOMOUS_TELEMETRY_CHECKSUM[4319]: 33d1b3e4dbed8aaeab91a80043c345f37795434e086086cd27aa15c3e416b833
# AUTONOMOUS_TELEMETRY_CHECKSUM[4320]: a26e9c77c66cc238c28bdc8f6be0afbc5b11e16486684aed04e8c3b9d3a44d03
# AUTONOMOUS_TELEMETRY_CHECKSUM[4321]: 5779521f6f6a3bff3f0ae421a923755e4269c1591c414244ae302bd12f04b4c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4322]: 8d2a0b0af9e714c1fb448a6c13d99c736c7f1de92b10c25ed2bcce4b1b1c392f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4323]: c4cac4d03c37a348b17117e63e851ab6765ca6dbfc32803bb0fe2a18004fcb9f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4324]: a3421898b5f84826e78a74402722f40ef2c3fdab6941cf250d16b06fe4a9f23f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4325]: 67f3249a1037223bb039d75acfea67a034f30d7d7b7608e3bb493f14e0202d09
# AUTONOMOUS_TELEMETRY_CHECKSUM[4326]: 878a7adb53d3c0c654cf56f51edbaa2dfd30d4d0c91d7cd882fef19947f76312
# AUTONOMOUS_TELEMETRY_CHECKSUM[4327]: 1838d088c3169535b7335f42b295bbccb146211e47415f39a00391fc2c5b41ac
# AUTONOMOUS_TELEMETRY_CHECKSUM[4328]: 6ee312d634108bbd8c3477b4df7c003c6b6f2eda067e892736918371cb03eb67
# AUTONOMOUS_TELEMETRY_CHECKSUM[4329]: 778f06959177dbab22e2abc6a3b972094afb010e149d7890440306ff132892dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4330]: e060fdd382fafbbb81380d81db638f667924d8f24996c505dd26b6f47e849684
# AUTONOMOUS_TELEMETRY_CHECKSUM[4331]: 95c89bd5e48642da52522d0654159a3412ac2aea8b93c569bd789b3e80d9733d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4332]: c4e824bd756c481a69ea47a5dc01a8de7363f529a7f31ec177cd75e80ed5b6dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4333]: 7be12699e2cba377d93220b9d4330bbab7d8c7a811a3f5ea17b3833597af6608
# AUTONOMOUS_TELEMETRY_CHECKSUM[4334]: d642f8bd5cd861a87e6ce7d29094e307f6d23ff9d0c3d2a5aaaf5349fb3d08a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4335]: fecda021f5b9bb6269873bdf10890398b8ab62fd3dffd5c985f6ae975ed9ce97
# AUTONOMOUS_TELEMETRY_CHECKSUM[4336]: 0cd48098d791309e4b78103cdea2b837085b02445a1d8256a0c9f4e8029a9f91
# AUTONOMOUS_TELEMETRY_CHECKSUM[4337]: 5fc14bdfa6ba0572596e10290ff87fb05687c35bb89f084a768ff80076b37ac8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4338]: 7d851d92268b6525ea8892703a9139d1d244b025f877bfa35d9951084292eff5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4339]: 3a1a703196a60cac7e8ece55b3c008e7d5faa1133eba85ce80cb595e4d36d27d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4340]: eb534d0ed1ca7a25f901ec5af237f1176b47661a5a030d1804998d3763d8c705
# AUTONOMOUS_TELEMETRY_CHECKSUM[4341]: e060aa5ad172684c801743fbd08d81a2662f67f0151fbaeffafa4cacd61a1ff3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4342]: f078f8ab31a24f7927ab462f2a1fd38f52593d98b182b24bb116082c564295dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[4343]: 7ac9e61b9f5301aec6464d6b803aedb55861208100f1c78709c8b7ccb375491e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4344]: 01d5a25747d01dae8b75e44b38109321040cf49e365347e6848d37b51c0043c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4345]: 9fa1b271259c453786d564440947c5eda3df5cdac711d6c662fc2deb1e021403
# AUTONOMOUS_TELEMETRY_CHECKSUM[4346]: aa491ad1d644a7ca587476415ebc40603a60d40b091de57e72eff99e1f7495da
# AUTONOMOUS_TELEMETRY_CHECKSUM[4347]: 755397447514bb2ff41efe926dc704a733697c5481d3e5608606c739e6162113
# AUTONOMOUS_TELEMETRY_CHECKSUM[4348]: b8aa02e6e6e86a77af6a1da594b476b6eac8e09859c0abec92cfed22bbefea4c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4349]: 329d07644355054bab98fda725ef7eb3acb2b6d115e5ef42e5ff3fce1f1486d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4350]: 36be0ffd209527fe4b85e879a65214e679a01b200ce79a103af0fc2bc4057c06
# AUTONOMOUS_TELEMETRY_CHECKSUM[4351]: 929541f72a1c898dcd401c28470062cc41b94fb26d3f8022fa6683ff797c0e70
# AUTONOMOUS_TELEMETRY_CHECKSUM[4352]: b999a349d6afdfe98fea626153328cc8bbb9e5e85c461603143e9a35e11d6a33
# AUTONOMOUS_TELEMETRY_CHECKSUM[4353]: b4b84052588f6181dd9f9181d9b828c9eb388bf9db22467ea659c5211e7aecdd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4354]: b8526fbd972acf392f7b18be315766b1d23a75f82d0181749241d06c1c774a3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4355]: 5d04b13a61a51d39e8195579c4767c0cc167eafd9eabfb120c7f08b40bef5dd2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4356]: 2903595f60c8c473443d07c3a990cd7ba4e2743ef5f5c79eb5a2e5d406093b19
# AUTONOMOUS_TELEMETRY_CHECKSUM[4357]: 4821f5133dc283a419b7bef03210ed22ae34989353c513768f79217552f834ed
# AUTONOMOUS_TELEMETRY_CHECKSUM[4358]: 69a558e1b5b40a56fcca6a470b0c6083823ff8bf7b20a9bbd7324a5a6f0de010
# AUTONOMOUS_TELEMETRY_CHECKSUM[4359]: b8657075a6654b2609a72e1c79642e5e074c687757b344a6ce8cc82183447e00
# AUTONOMOUS_TELEMETRY_CHECKSUM[4360]: 1b6dc19e052d96bdf83f72c537b893d694fde08956f935f6f75ea3758302b119
# AUTONOMOUS_TELEMETRY_CHECKSUM[4361]: 0621954365e358a3edd2929e6d25c24ade1e9c8f00db6131ae956274c07d3025
# AUTONOMOUS_TELEMETRY_CHECKSUM[4362]: 551b417b11e588749e2b0cd7cf19a10b855955b9d39676143a406fd40da8d150
# AUTONOMOUS_TELEMETRY_CHECKSUM[4363]: 6949f5faa7a6d4faa1e904acb0c972b00581c4eddb3fe98faff3fe1584730972
# AUTONOMOUS_TELEMETRY_CHECKSUM[4364]: 4a7f563f679b416b73c80278a39361abd4b8c32a046c3a38756d8c1ee6df6809
# AUTONOMOUS_TELEMETRY_CHECKSUM[4365]: 420595881b59ae56967090245d67b0f3cf9851e6de25e015b089ee204771f780
# AUTONOMOUS_TELEMETRY_CHECKSUM[4366]: 61135be01cd56a6704cbf0a0a1a17cb86b7b15db0d81045e7379eaa5c1b398e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4367]: 410089cec632dfcc7f32387d8d923a53e02dda79846fb4a154f3af4a23cfac11
# AUTONOMOUS_TELEMETRY_CHECKSUM[4368]: 811f3626fb24aa881d19c0d89a0c3b3721a668ef174897ffa67a2cd2148f8b4f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4369]: 8c81044feff4fe163b17d9f6134973d64b749b76566e118fe05edc8c42731216
# AUTONOMOUS_TELEMETRY_CHECKSUM[4370]: 2e59425e558b16aeb02890745a169957fe0ea8da27897293c5ea1cce5c8f66d0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4371]: 607abb1b053a65e71ed3a7ce22630a8b0fee694b1dfa1148914ee3b32e0a811a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4372]: eb45a08ec6d91218d34c22d688dc7fee978baa32fdbae6c10e34beee141681a7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4373]: c02396ca965ac57f8d5e440e20865076424876b3e695929caf9770c31f6f4c3c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4374]: 7e3fdeda66e3a24d1c68aed9cff74505c84e2fb91754fe5f73eba3a6250f3353
# AUTONOMOUS_TELEMETRY_CHECKSUM[4375]: 1046533ca9463f06f4d9bfcff90e5c5b544e0cfa3e6d8fac8a405716119f3ea8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4376]: c4074b5450e34af3dc71ef292537f249ed4bfb0489175f64b9e0e99d2f64d68f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4377]: 8fd203227ed5e821ed61f6055ba724d906790c614f716bd0f9c850f3e21766df
# AUTONOMOUS_TELEMETRY_CHECKSUM[4378]: 3df158743789478b794a5d2e96759bd1cccec1dacfdcdb6df710eeeb7b31a04b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4379]: 88a1dd1ef01fb8c9d9773b2b23cf16e7c8709965364cf9217f2d5425cbdbcd4b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4380]: 9ef4f92885c3b0e1fcb159927c863d39d84d110f46cb2b346a28b39557c635bd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4381]: 2e4de6e5371d045f152dc628fcbd72af09236141707d2c9f6c12a83ed38685c6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4382]: c376781edfebe71862747bfb8985790e268d9f353e8d51370902d64583d95a37
# AUTONOMOUS_TELEMETRY_CHECKSUM[4383]: 108c73fdaa3ebe8473bb12ab175b11da70f4a22b8ab50b1672be59b2912d3c80
# AUTONOMOUS_TELEMETRY_CHECKSUM[4384]: 8b5aa4a8e860bda832dbbeadc4f95a4244f15e5777ff645c92200ee65130653e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4385]: b5e092dd36f889ecb0c67ac53721ac004435f8d515fdb6bb1ab359c75534a5d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4386]: d2cd893ffe60ea8522bfd847eed4f45723bb6c6df19470b3931c3c86909bac68
# AUTONOMOUS_TELEMETRY_CHECKSUM[4387]: 5be69f59a74268544fc4e8cbd43cb70c535e0fbef126a607db2e6488c315683c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4388]: 292c251070caa8e3c6361444f2d43bd6434898c5644ccfcb5b9999fcf00303d1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4389]: a4b354ace099e1a2ca14c71ddfb3becc64df6eb934fbc1d51d4f6eba3191bf7a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4390]: 3aa54318b392ea9814f0929a02c6804c91546577ab57c6af6fd3c89f249a3a43
# AUTONOMOUS_TELEMETRY_CHECKSUM[4391]: 7ab18530f69fd28ca3e69614bc3643cefd424ae706ce07a6f1b8f52b9a4374ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[4392]: dd2ab6a14ab47c3d066a3c708382c7790c2869b1e8dc00e7cde7549289fb9bc9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4393]: 57892150d03d38dcae45fc3ad7ec5304f6452071eb29d35ba70a308fcd13ddcd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4394]: a9e3bda9330b7ce609c6176e48c0d9c8391cfb59cde22f7cde986b60fb5ddc6d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4395]: c35fe9ffe959616aca4e42e9384a3294c10fc788c6251749d49a0a040330b42b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4396]: 40c6188e029731c12a260aee91485b5dbd9dccd5fb0af55a3a84fa6ff0dbf9e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4397]: 5ca1e58837e8534b9e1483bc43d6bff58e8282a271f88db4730e7fabd318d4c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4398]: 975dcc24506c079ed3d1a1713c808722e71dad04287e99ef7eb608bf6a430b5e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4399]: 96be4214d3edb18fe520cd3d95316aa7f2f05167501937d153ae54743443e7d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4400]: dc0d09362a3d8009a412949fa4730316002321565206e3c05e963af428071b2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4401]: a685cfbec0a3a1b49b201171e5d27f4b9ba93b61df6eca5507cb5e8f1ef670a1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4402]: d0506754b68314df538ac17b2fc36b05099e46c0593a7f049709b58da84ce9d9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4403]: 52bbde0cc38cbabaef72e3db7077434ce51be67d9951b6009aaaef2723c7e29f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4404]: 42d1924bc227c4aaf3191de6abbe7a3b73c3524767486cb709b4f00c62a21435
# AUTONOMOUS_TELEMETRY_CHECKSUM[4405]: 222caf7de669e368bddb41946ebb23a67b962312b10a9767b58fe89945288d53
# AUTONOMOUS_TELEMETRY_CHECKSUM[4406]: f21f8cbfeabce17d9a60e52ffb39689e5f558a48ccf4a0c8ce4c41941445314b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4407]: 30d9a003bd81ec50ee659b92a38e130fc03553141efb5e6e837069fa4ca58e47
# AUTONOMOUS_TELEMETRY_CHECKSUM[4408]: 7407996daddd268e3f0798b920ad8228aec8635085767e69e49d1a37f1d664bf
# AUTONOMOUS_TELEMETRY_CHECKSUM[4409]: 89cf7ffc8866261108ac97b3f9ece70e9ccb0f30fc53dd602b8c47616b1c2c79
# AUTONOMOUS_TELEMETRY_CHECKSUM[4410]: 99b5c8e4b5f102b3129bd294bdabc4047c88c860f7016ef8eb6ad5c88b8907ee
# AUTONOMOUS_TELEMETRY_CHECKSUM[4411]: f5643b03c8b9ff4b4e4c6022d9802ed08ce1d9015ce20e468d5e53081429a528
# AUTONOMOUS_TELEMETRY_CHECKSUM[4412]: ca15512045456b450244a53908ccc994504a23d6c804546b9c224164658fe9a5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4413]: c33a35c760e8bcf778206279ea135e3ae88cfaa2a4af5f8a69010ed31c06ba0f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4414]: 6cb39e047f8490204bf35203ca04402db271285a449497e5420155011db268b8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4415]: 6641d6ce01d7ce81f35ac696ae3724b9e9405625ed42739bb5fcdd8e4b769d18
# AUTONOMOUS_TELEMETRY_CHECKSUM[4416]: 4cdf9c796b729308a938a49d29bb6b69050524e64af0d3e2481c3793090be1b2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4417]: a4c3a84d2dadd78605fb4b69dd4b9a5d050eb52217b985039e35e8adb05d91da
# AUTONOMOUS_TELEMETRY_CHECKSUM[4418]: d7582ba4a95f6f5a433cfded514e53d4cb998285d7fa44ec46ae390142db6fc4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4419]: fafdb1299e9dfaa5c750cd859d7c86ffba923a98df864fac34af3204935eb25a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4420]: 526b756c59bf2b1b5762871b302afdf5378de3999e6f21d4a1429ee14b238f53
# AUTONOMOUS_TELEMETRY_CHECKSUM[4421]: 9eb2005286dc9cdf207275589b0b2ea5834c32dcc08385f800c8576c60ab5d61
# AUTONOMOUS_TELEMETRY_CHECKSUM[4422]: b55dfab15792d9aa1862a3b9389ea687d99ce0329cd7ff328b28d8ed0742e24d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4423]: 576eda28f82c86e7ebd6cc3f97544d8666184f0ce433d8bf6a4696741913d58a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4424]: 4ad6e9a488ef02b2a8e154a5a49c64d446b59d81a3a1c49c0612b3e86304322d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4425]: e94d8a64dbf86204942f70ef5d9299edc39e4318907201059a02a3a485f4aeed
# AUTONOMOUS_TELEMETRY_CHECKSUM[4426]: 3dfcc2ede920117e2edc90ef4fb2c0f62490c83ec8786b5d6652740ce2e33849
# AUTONOMOUS_TELEMETRY_CHECKSUM[4427]: 04ab69bbc7f53749e86ef86fe1e2631c7eb2818f11d1561f3733bc51d27b4b56
# AUTONOMOUS_TELEMETRY_CHECKSUM[4428]: 16381557b59c72458ab2b17a0b220d0fe5f7c09f4e5844e753bbb70f93edac6d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4429]: f6484cf87d0f2ba394845ab3eb96e9558010cf24b5b63d7ba22abb70469f51a4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4430]: 871baa4751066e8806697d755a31fd3f0a56bf777ecefdadb7944886b7d9264a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4431]: ea5e278fc644f19e46590cdef29b0a5dcc903d5201ce9c8e1fc798859c3bf64d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4432]: 99bc4605c491f51ae040cb1d1cfbe26b4b81b92c0f167f114f05c56e36157a51
# AUTONOMOUS_TELEMETRY_CHECKSUM[4433]: ada076d380cb6228ac37aa459e36e83f397d71e51b9c9880913b93077b3dbead
# AUTONOMOUS_TELEMETRY_CHECKSUM[4434]: 2057f51082a95b51143ce45708fe97d90d2e7f2070f515f2cc7b9fe6a7214797
# AUTONOMOUS_TELEMETRY_CHECKSUM[4435]: 4e739796d9f05126fac3008fccccbe443cc05e11ace21702b1baa1a435b71595
# AUTONOMOUS_TELEMETRY_CHECKSUM[4436]: 9f507bfbd3bacfe395a7989ef97d0b4608817ca3eebec490baa43191d6a9a6c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4437]: 60345026abff4f12af19c7af50553b053e82df52d5b58599d07da357cca1c1ab
# AUTONOMOUS_TELEMETRY_CHECKSUM[4438]: c893ccbb610ba8ee395f4dc4ff9e32b87cd873794350b3238abe97c465d79f08
# AUTONOMOUS_TELEMETRY_CHECKSUM[4439]: e4a5a46b78f32fbed424888b1f5f90f0c3a7d82b4b3ea21212e3372c56762fce
# AUTONOMOUS_TELEMETRY_CHECKSUM[4440]: 2a4d98148ff0542dadf390176997f3dc2d6d98e1d443f8297a375a9bc1c2184b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4441]: dba77d0509cc55da513cea058688e566b44d6c604cd05b94a89ccae04c33aea5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4442]: a564a11dea169965d8a5e74124e8f6cfdef003bc6bb39f68ca1c77ae215ee56b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4443]: 0a4387f355cd0606819468479eecbf25813e1a012d156dd64d14dea7de80cffe
# AUTONOMOUS_TELEMETRY_CHECKSUM[4444]: f71930034c01a9b728e37699905b704201339ccbec854050adc6e9dd6303b494
# AUTONOMOUS_TELEMETRY_CHECKSUM[4445]: 7aa3e4b3d97c6d2d7ca12c971122ed950b1429578e26fac2776689cd9821ae04
# AUTONOMOUS_TELEMETRY_CHECKSUM[4446]: 8f43d708f7327fb03a977baa0790f4f93d7a8a6cb55e74d1edaa6413c86517c1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4447]: c28dcaece482bd675303714a520d7c46ad723cf714b5f1672ae1e7fdb3a931c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4448]: b3039187f98244fa6a26bab48908faaf31f398e5a08e64b4d3874eba196392ef
# AUTONOMOUS_TELEMETRY_CHECKSUM[4449]: 32e7f912024b8d38a65b53683bd6e4aca05e5e1bafa4b8b6649a96aa137e4515
# AUTONOMOUS_TELEMETRY_CHECKSUM[4450]: ed78d126a59bba3e8c480d878b2546123de4665f61ed6e76df7fa690b975197f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4451]: 7443670fe46b170176abc9e66e2a478d1998dd4fa04885509039de41c8e87372
# AUTONOMOUS_TELEMETRY_CHECKSUM[4452]: 3777fa0996bd48360a30409c0aa939e1a89ae63319ac7465c8d7c115cd3efd3f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4453]: 1a90ce54328c1930cb61a681d57d5cee4a676eecb5f4924820ad0d3cdd97e56e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4454]: 5eb312b79762551ca12ec0e9af07e0c1fce0714986685e927a8aa9d0f70254e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4455]: 0ea7da136818ac36c73d1ebeae8294c99cd66f04bcfb577b94cb065226aa9b11
# AUTONOMOUS_TELEMETRY_CHECKSUM[4456]: 8e65251515c1667e57c83d2a6d6857f753b47c999dc80e2267e6f92784dc9d8a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4457]: b27f96556ae2af14c85baea4561ef02edf0ba81037bd463dec19f1e73cd550ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[4458]: 77f6294686287e6e699f6b452147f63f66f7b4b84e7f4c3252cc73bcd514d8dd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4459]: 212303f24f2b6f3b091ee6993e50fc63f5b5e0bed90d1f835bfebb4929f079a0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4460]: 436bb33fbb63c362b6a4715bfbda1d6c0cdeaf6533dbd2495e78771af7e51c08
# AUTONOMOUS_TELEMETRY_CHECKSUM[4461]: 681590f5d6398d8ecadd1b5dcbec31684aacf6f9ca8a0a9757c0f0dd1c05efc3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4462]: d5880598755b778b33058d42ce365652d72813fb4fde7d0b1e5f03c2b4a53ffb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4463]: a447628965ebe72f77f8c47fd13cb6e138100cfa7ea4c55fe37a914155ae103d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4464]: 3c7f4943e68dc41044ec2d5d823a2ad2ff1bfad7a0f0f65172c0f360d9267414
# AUTONOMOUS_TELEMETRY_CHECKSUM[4465]: 2f1084785f165b1eb106a8c7e912f91692ade26e2eb1485863fb58e29de95dda
# AUTONOMOUS_TELEMETRY_CHECKSUM[4466]: 1847204be4d4f9de15b02f7c11598053dc0baa8fbb47accbab74d8d773a3ebd3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4467]: 294d7f3aaa77394c90e389bbbd6f507f7e55ff4144fb09a19e846a2bed88fc3c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4468]: 58dc2e361cc2a1538ca76a503dec4fbd9bce05d4aa9f1b9820f0c7b041476b2f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4469]: 32a87da37e05a5111fcfb2a96f02db36f1420d516bab3e70ce64a933dddd60e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4470]: bde9f0508bad0eee112c6027bbe05f1528f3e77001d1a0caa5b7c2fc9b88eeea
# AUTONOMOUS_TELEMETRY_CHECKSUM[4471]: 93e5c63d1a806c79dcfb2525b4524f822c024770ce8984aa82f470ea8d3508c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4472]: df08a1492088c95976b11be134ace4dbb5b9e2c8234edcb4c992040217c5e2e3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4473]: 7a709b3825317ad0e78b7e1db82be49add26e926c7dd527b97f4fc093bd544db
# AUTONOMOUS_TELEMETRY_CHECKSUM[4474]: c4219db151afc76b8a3c29ec10d53c13fa2adf6bba9e757aa9acd7ae6443a3a3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4475]: 04c79a2d7cf2cd042504b586bc1046f401a438773ceae4e936b5d676c0c96c3a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4476]: 5d6d319bb5fdaaecf8b743d279319208f4bdb8a203e51537186bba5d8cca2959
# AUTONOMOUS_TELEMETRY_CHECKSUM[4477]: 13f86e93300535a60a7966f8b1b9e8f990c1e55673ac46361253430040e3ad56
# AUTONOMOUS_TELEMETRY_CHECKSUM[4478]: 8a84bccce9c69b237f08c74e517b0958bb3d9557d6da59400bdc30f1aeb22015
# AUTONOMOUS_TELEMETRY_CHECKSUM[4479]: 3f215934b7a306f805d6a930f73b011acbc43e8b8905413f2780701292b2e638
# AUTONOMOUS_TELEMETRY_CHECKSUM[4480]: 6327ae1cefdf69a8270616ec0c050840e9ebd3c277c747bb792f67969eaa8f18
# AUTONOMOUS_TELEMETRY_CHECKSUM[4481]: 09b5b66b3b3b98e0976c39437d4800d02c2c5ce1d42c5074f74bd510e4353fa9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4482]: 7d8f9703eb3c5b2778812d92b08d16edf106ee59ff81b6a23ffc25165c6a1b8e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4483]: 0ae8d4213b24e8373b234074761444b37aa38109f2582336a3352195077fb292
# AUTONOMOUS_TELEMETRY_CHECKSUM[4484]: c7286119d3350c6281569217861d97622fe5387e2841f8562b0ba8517726f770
# AUTONOMOUS_TELEMETRY_CHECKSUM[4485]: f201f5b33793c361ca6b376772be5135687f2e158571cbc9cac8e7296a582844
# AUTONOMOUS_TELEMETRY_CHECKSUM[4486]: 2a36d00d8193a1ec5799b1eb0910fcd07811088fd5ff2f0a77163ebfe3ec43de
# AUTONOMOUS_TELEMETRY_CHECKSUM[4487]: be8dc6a2b053da135ba83c132dc181c375f2ae77b21ffbcc652a94d3eaab58f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4488]: 70fe92b86e5c11659fda048c2eb3af81d5173880c81e01dc4485b08a73eff677
# AUTONOMOUS_TELEMETRY_CHECKSUM[4489]: 03a84632b0b92323856e93d37881b7f8fa7e51c562a97ff08af673a9ca036640
# AUTONOMOUS_TELEMETRY_CHECKSUM[4490]: 6387f4cad57db40b0e16b642f1230c65c52c2dabc897fa21456bf0fb004eab83
# AUTONOMOUS_TELEMETRY_CHECKSUM[4491]: 0fa70bf0229a7e79c4e14121a52c438ac947ab4ef5e30ae8e15e80f161e3082b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4492]: 4ef84fa3a8734bdb6c3abd0564684cec3a5c3f781774f9d74fbabd0f0d899838
# AUTONOMOUS_TELEMETRY_CHECKSUM[4493]: 933320ac452b1cd6cc8c0f6dfc89f256cc2b4fb66ddce1241c3c0a69dc31fc83
# AUTONOMOUS_TELEMETRY_CHECKSUM[4494]: 1603f5d2d4495838ecd495840c79f1ed1029d5c0c86519ea7fbacd45b89bb5be
# AUTONOMOUS_TELEMETRY_CHECKSUM[4495]: d9cf80c169fc7de83fb9d78f7758f65b99324f1722153f9013f2255c3991547d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4496]: a8dc3f81afdfcfe335e22e8d2fee0dc877c7d923afe458cfc72b12585b3bdc6d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4497]: f8e5016ac89b17c41204ce3a5ae8964091209bb45101dac72296779b7d4c76ad
# AUTONOMOUS_TELEMETRY_CHECKSUM[4498]: e1cea68125ee0e0543cfbb8897092cd4aa9c24c4f07d7d2623a1e49d7a9d1a49
# AUTONOMOUS_TELEMETRY_CHECKSUM[4499]: d24ef26e66b62a38ddb0d5b9a7c337fe1823eb83b7cf109fb22b4c4a354b3bf4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4500]: 358f0f4a5edd89f7eba99f187d9ebbdb3f74efca607a57ffa750cbecaece7ccb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4501]: e4db314df41e2bf775f11c35d6d398ef5a9e78d2469345b5dc494c98ce9933ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[4502]: d92fb9d23c14088bd5dd1cffc1263af17fcd192f8ea470885b00c987a2c95a0c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4503]: 2559ef27e815251b3a90255774e04c05f8b5cba341732cf2849c033afc3955b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4504]: 01ede18b4109500ca804df55c2d331f22e4d2a3372ab590813f1e516c6a6f6ab
# AUTONOMOUS_TELEMETRY_CHECKSUM[4505]: 43e3025cb4d2274dc1b33a7fe34081761c23433d9c68ffd3781e68dcd761682b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4506]: 1fe4cf754808cb19ee0ea0f1c90c2e9ab4c3e6ffd55108810a6ae5c3c250a3f7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4507]: 9d7db77f8a728cabd6ae538357a891c6b34ee96180cdf2daa4fe979b192f5ef7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4508]: 18d82efb39d8b7159f42fe57cfd6a5de732c498b1f6a9df663ca79d4809d0b37
# AUTONOMOUS_TELEMETRY_CHECKSUM[4509]: 4ee2e82a11098fad10d9fbf64cfb30c43978289f71bf16fc97713ebaa263d0eb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4510]: 9926a2e4a31555bb68b690a1529b8c636efb5b5a530e09e73441b119b7d03fd3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4511]: 017b96a6cd98ceec6fc41108887999e7e467c4a356f1de75c3b76b645d07b3f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4512]: 4a5b64071a01ebbb873dd58a3cc6ce8e1328949e381908ad087a706b8010b5fb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4513]: bf91c4dcf953c0e066559f16d9340c3712bde25f044ad66116cf32a625d0a3ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[4514]: dddb848e3ed9fbc653ef72122bfebb9c9c6efc53a8510e3a0d57d268cc04de78
# AUTONOMOUS_TELEMETRY_CHECKSUM[4515]: 1c20b79e1a91240d0890baa704b15531d458145f30de95baba858f5ae7fcccbe
# AUTONOMOUS_TELEMETRY_CHECKSUM[4516]: 99d7eb28a6733d87473ce41bbdbd1a0cfb6bd8da1ca0e414819e0a9628392ec1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4517]: 8cda23bb555b3243ff25bb16525813cb7b7980019c5dc12a34c26e9dede808cc
# AUTONOMOUS_TELEMETRY_CHECKSUM[4518]: 5a8ecc4b8f18f982aa7db42fdec17b83ec9399a778130d2b21ef54795b3bb0f6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4519]: 986f74d05ff659e09b429e968f59d415013e981c745afeffca70feaefa254e92
# AUTONOMOUS_TELEMETRY_CHECKSUM[4520]: 31548c8582581f598754ea9bb687a74e863e8bed336af6df66a1acf9cc8dfcd5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4521]: 31c9812400961d2a2c270c601f6d246fdcd1e0f910bf72f2ad1a9b771228c0b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4522]: dc6508a985c62c5d2bef2ce07bcf3e1103d00e6045ec4c15e35b929235b83cdf
# AUTONOMOUS_TELEMETRY_CHECKSUM[4523]: 012e17a87602d470994a9d7c482e6880a475804d401ca8d9be073c2206d415fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[4524]: 9ffb8246b8896625b5148daa112fea647b16c670b03e1066316247ab910cb7a1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4525]: 3dee067d9f8101d9f0f3e362ef0dab0560485cd80594be49eb90c990d0dd9f66
# AUTONOMOUS_TELEMETRY_CHECKSUM[4526]: e092553bb60a58603c818115f0fc7ac4919138028ede7535a97a6935a597239c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4527]: 373cfb9fcff0f2de374bbf295f7c33ffc39af6c1f0252714a7c8f6ed6058b05a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4528]: 48435f2df8a3dcce30098f1c0feb33ee96c488caee1e9ec535f52acf70d6e9fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[4529]: 22e9a43d7842207f14d96f9cc28e7fb0c4e722f18e7d3b026731af5efefc80c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4530]: cf6d7174b1d00348686b489dfd044a05610c4b69bcb2efa2bc9642b152d7a935
# AUTONOMOUS_TELEMETRY_CHECKSUM[4531]: 3771fb317067ca56b638d11e7e1a9a512c06d2cf39e10cac0f9fa28487173e61
# AUTONOMOUS_TELEMETRY_CHECKSUM[4532]: a38b32e4db67abdb7db627076380f55a02725552e720e737938540869c58ab21
# AUTONOMOUS_TELEMETRY_CHECKSUM[4533]: a73d2e9cc283321590c44651aa418045d7f17198bd050209ef71b4147f81b808
# AUTONOMOUS_TELEMETRY_CHECKSUM[4534]: e77dbbb7f8b04670f1a8b611ae6feec5cf73b357ca5df5201839bc54c96090db
# AUTONOMOUS_TELEMETRY_CHECKSUM[4535]: a35b7b7c619ab01cd16ec864c9df3a38bdb63ec9f9d2875bde512d5e2fad7224
# AUTONOMOUS_TELEMETRY_CHECKSUM[4536]: ea988baa32163ebb7b261e0e2192cbfb03af6274e1d45e6f7e320ee6b5a3e68d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4537]: 640a82f71e53991a970c771a094667604a4e34279989d4d9cb866e8b18c71261
# AUTONOMOUS_TELEMETRY_CHECKSUM[4538]: f3b445fe77651f5568a870447d24be6118ead026c7f13fbdea0ebb7ddb14a75c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4539]: 45c6fb000cd42300f2f9a80c18da935910d120c0fe5a8dcc5df54ed940ba5339
# AUTONOMOUS_TELEMETRY_CHECKSUM[4540]: 2f308badb8eab3d418648293394c08ed5c4468fcb68e2c542b63ff564d964c15
# AUTONOMOUS_TELEMETRY_CHECKSUM[4541]: e2cc0611448f94236acca09d0b9993913b54b529bddfbe37eb34cdfa19bce4e0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4542]: 07dde32af7a9f46915b6da9f827987be7d443ba7c1e07ba17c3fca6e04c5df19
# AUTONOMOUS_TELEMETRY_CHECKSUM[4543]: 7d697ef4165c50bb57f5923a82c532ddf02a3add545b710b6563b4a3580ba3de
# AUTONOMOUS_TELEMETRY_CHECKSUM[4544]: a34dbf76f37da8e5af59867b8f9909bdfd473c7e5f64a011c4fa1e2deb4d84f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4545]: c619a169153829dcbe6a495c5234c08f96a958d7a2777c5519fe57fe3259514d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4546]: 309446e0b28823e3d53cc7518482141ff5b6ca13820d1508876277bcb062df04
# AUTONOMOUS_TELEMETRY_CHECKSUM[4547]: bc4c3422d495313d9d989b945e8b95725b780fb516de3c4157455b5c7f97d054
# AUTONOMOUS_TELEMETRY_CHECKSUM[4548]: 2ce8f2ccc3f2ba59fadefc25e6a857a56ba169290d07e46d55ad6f712038dc24
# AUTONOMOUS_TELEMETRY_CHECKSUM[4549]: b0070c0ae329b2810f1d2add64bb384605cadb66c3d228385dee43fbf613f2c7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4550]: 84e03262a868d3122a953bdc9c9e710a5769f93928df10a4d37fbf72fec0fafe
# AUTONOMOUS_TELEMETRY_CHECKSUM[4551]: 5971cbc6558f502d22f932c4997eb32a50065f602f29ccf9934f939c3148420b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4552]: f11197d13f8163fa4b88ac6f358e11ace132ff254ed7fde30fdedfc1d478a673
# AUTONOMOUS_TELEMETRY_CHECKSUM[4553]: 70a200fb351316b2a3730a3e4fb9580d14a5e3914b0232b50a3048c39745dbf9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4554]: addead66381a82d2e19896dd23baa18edce9dffacc07b359df4f794312ff4a1c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4555]: c60ac5abae272053f99e7a97195a0a2fdab19edb9cb1016e868253dc7da5795d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4556]: 64ed088022989fab06e124e0d4075b75b961034e2a17dbadd1ad2af6a208878b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4557]: 581bf74571da867dddf144903f928e61a31872eacbdd8403061237478a5f4f00
# AUTONOMOUS_TELEMETRY_CHECKSUM[4558]: 3a739ccc45840c08bc078de3dc1710e162fcb2ef39d98414b078c461104d15e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4559]: 834177d7e50e159fecfb838eb4550003c02013a18c467b1ed276cefc742ac86b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4560]: f7f12dd4bf1c9e49361c4a680bea199df25f57730c947bb7ad7dfe19236fe259
# AUTONOMOUS_TELEMETRY_CHECKSUM[4561]: 7ca0d7e3cd94a31720910b4b71c2992f8f9b59a16b30213e29454254d84c2cb8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4562]: 5765387a31ec0d1d04f6b8bf989580a094458cb1c5de64d1492bd2f68cb57dbc
# AUTONOMOUS_TELEMETRY_CHECKSUM[4563]: c3f2ba6abbdbdf8424742c5e632a96e58a37ba892e271da30cec532c1095218c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4564]: db410974b4da96c4eaa99bba473e18350f36aaed71057ab46b51ccff091ca0db
# AUTONOMOUS_TELEMETRY_CHECKSUM[4565]: 53f141e84469d45e06cb54ea3ccb6ff55f2df0de7b57d40cf7a6ce4d8c7677de
# AUTONOMOUS_TELEMETRY_CHECKSUM[4566]: 9cc090078d30e482d540c4207ba8adae4233155ed5d2917d0493d51df2c95fc3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4567]: 38e09eea4b20e7342a94c4cefb55b24c822740672a50bdedd716e3693380d914
# AUTONOMOUS_TELEMETRY_CHECKSUM[4568]: dab3191932346a4fa66edd9a36a8f02d10af34291933e09a2e949bd5a5ec2e96
# AUTONOMOUS_TELEMETRY_CHECKSUM[4569]: 215db997291d9380b067b79dd74e4c7c231dfa99f0a5f40233990d62b86119b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4570]: bafe8e031b1f07d05f65733bdf0080935c5eb754cd22f3fb397d09a05a3b72b0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4571]: 73ea3f65a595f03fc578d481f47b4acd7d709fda8101c709b346fe622f92ceef
# AUTONOMOUS_TELEMETRY_CHECKSUM[4572]: 16296b1632012b2aaa9eba05474f8cabf23fb5695f40ac5bcbeea8162c5dfcee
# AUTONOMOUS_TELEMETRY_CHECKSUM[4573]: 734542804ee9f26ee131d4947dddbc5a87ece8e966630f2701bd6dc5bbe4714e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4574]: 8444ef4720d56f3a5c5dbe67fcbcac2ac5f90f516f53249661b9165c73ecd372
# AUTONOMOUS_TELEMETRY_CHECKSUM[4575]: c582da269f3a1ab93a70fa0564496e8d2d1d76acc0048a7e822733411be763ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[4576]: 96afde83e1226ccfebff72953d46281cac38af04612037a2ab0a4e4ed09276a9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4577]: d6cd08cc23cc663e851c1f1ae0be033cac7faf5a6558801942fec3c9a526f282
# AUTONOMOUS_TELEMETRY_CHECKSUM[4578]: c5ee0800e457f98a716d97ed108a2c5f8c05d395550e80b95231ee079f7ef220
# AUTONOMOUS_TELEMETRY_CHECKSUM[4579]: 0ee4aba2ca0e6280f8cc9e99e4e528724b1e68f444adaf1555b3ac2f6b2f67e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4580]: 2b60654dd85cb381f1ca6e5c7724af65291a566980493d14e408acf297b3ebe6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4581]: ec29a9340eb916625b4c5aa41eea9f89a8d237414d519f9cb85db42e89d58b7b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4582]: 038d761deda2e85282f0df2876524a9e109f2f48006794feae8bb7f961815e68
# AUTONOMOUS_TELEMETRY_CHECKSUM[4583]: a9c890915a4167890f244b16b56e62cec889d70cf1e6528bbad055161b6fdb46
# AUTONOMOUS_TELEMETRY_CHECKSUM[4584]: 229a5bf02542c35a5bdf737e8163224f09f15659d4e4b7dba76188c42f5914fe
# AUTONOMOUS_TELEMETRY_CHECKSUM[4585]: ac0de35b683d5f8e84af2e12b77eb8ab6c7c59ffda32a136f6aa2160c69f6c2c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4586]: 9f58db2eb294bc9abefec398db68878e2b1d5b44335ddcfe8649b361160d25f5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4587]: c4a0864a71307ded22232f7e045174675af9aed37ec2ebc13b2554225f7f7528
# AUTONOMOUS_TELEMETRY_CHECKSUM[4588]: 071ad1ae522a227380821980cd6349b5cff3e02aba13dc648684866bca365044
# AUTONOMOUS_TELEMETRY_CHECKSUM[4589]: 994d4b51ead1cc638c1f851caca08a872c94820eaa7eaeab1f45805f30c5a136
# AUTONOMOUS_TELEMETRY_CHECKSUM[4590]: 452bc37a60694181d20776799f32b4c12da51e5c425b54ddaab69417f047e3f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4591]: ead572593416ba0979cbd7d86d2e1f9b0696d708f57010ac155930fe6c6a508b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4592]: 8d729833fc20428514cc541bb0dfd91c33048bbcb274640581fe903279e6acd6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4593]: e2cbb52ce4b9695facf0f5facd7e22a9347b9c02ab2d2d1f7342d8c1912f856b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4594]: aec78e30a6b11c4d441d34df25b2be2854e519a0bc2638448f848a4563661331
# AUTONOMOUS_TELEMETRY_CHECKSUM[4595]: cc5b26869cf7f0dbabfa9eb0d97bd8a360244bc4783cb95d7513d016c1ebcc20
# AUTONOMOUS_TELEMETRY_CHECKSUM[4596]: 4d5194c0b249e86f034bb05ebfe1ece0cba14c7a51469f26a4cc4a8948c60b54
# AUTONOMOUS_TELEMETRY_CHECKSUM[4597]: e5d34a52976bed4cb2673e17ede5ca8a1be14699104614a6e96a8c0a0e445d42
# AUTONOMOUS_TELEMETRY_CHECKSUM[4598]: 7e87f47e9014181bc3ad327871b438a8653eb77ed0411caaa8a2659eb9609e07
# AUTONOMOUS_TELEMETRY_CHECKSUM[4599]: 9fcf85412f7bd5346b10e663fdd5e7bb1c2dcb4fefdea73b82dd9c2fdb1cf9fa
# AUTONOMOUS_TELEMETRY_CHECKSUM[4600]: b6e3fa92a1b972f79d12004b44542db5836952465c54434cbeeb8bb607b2162d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4601]: 590342e76d3245d196c4b63e818a8d8828555a24608c91ddc011b9efc451f53b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4602]: bb0e8723ebb45d141581a9412fbfc94d1d57522f5a2b545b0cccf07377d2a784
# AUTONOMOUS_TELEMETRY_CHECKSUM[4603]: fd256a5b624df5a135aec3fb79b567d07c10ad35e8e8dc3736f5c3505dd24316
# AUTONOMOUS_TELEMETRY_CHECKSUM[4604]: 53ae984a9814c36d6e5470a94f6f3a2a0c0ae81e08f72eb2440cca424fb2f863
# AUTONOMOUS_TELEMETRY_CHECKSUM[4605]: bc11f1cf8d6fa8a7ea2a56dae76f38112d97e0a39ca5cfcf22a24f52dd4cf02f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4606]: e34bc734c1085a0cf6d72e9a7e794e056df371376710c6b7e59c6bb015acac9b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4607]: b24c772c163f01078b6cedb261f3701b2824ef81338cb28bbadd5af4ca57b2ed
# AUTONOMOUS_TELEMETRY_CHECKSUM[4608]: b6ef9f482873507612c21ce40fb1b4acaa51be70004d9a3ad1cf2eca510c6e7a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4609]: 27fb8086d35c5faeaea325f487d3e3f2233d427d346861f89455717f59771d82
# AUTONOMOUS_TELEMETRY_CHECKSUM[4610]: a5c4f0102254c15e3ca793c31b93eb14de2df90f3d2482bd030784fc58b9f9e5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4611]: b5a82be1c406754c40f89d0613b040804be5d236bbfcffb60456ac9c6f3103ee
# AUTONOMOUS_TELEMETRY_CHECKSUM[4612]: 3e925b4ee8062cbb7a44512cded049241b2e3beaa58d348ba7f7f513287db3ef
# AUTONOMOUS_TELEMETRY_CHECKSUM[4613]: 0eb73c83ab2d7acd048e2f0a7253f4083911d142b0cf238879cd21d9b37963b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4614]: 4e0b0d66c4d06243ddfb1edd68bb15ac8a94ee706cb7c80299d61d3b926807b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4615]: d77dd7d6699221890e03b0cf240ea523a3a30363b77329cf30062105492b6f5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4616]: dda133a7c780d004ceaaaeb64df67ddb1749069a9dea9c9c9eb75d013c5490c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4617]: 68dda2879f9d23481d6e61351e768a4ddf945d9aeaf4e031870c653ce9863974
# AUTONOMOUS_TELEMETRY_CHECKSUM[4618]: e7be371f15c366bdeb5cbdd0524a9cb45fbf99ece34d836b2276ac666acee12b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4619]: ad0a24d25dbea7cb31a8f8575ce5cef0588f721fc025f9ad900dfc85c499a752
# AUTONOMOUS_TELEMETRY_CHECKSUM[4620]: 64a4363ff7f8560a1911e39ea1a7092a136f1c53ef3ee537b930dc2476f936f9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4621]: a5afe1d4ae467e52593f60f007e3a6bca0cb50ab0a7ddf4da0157cb95b5bc222
# AUTONOMOUS_TELEMETRY_CHECKSUM[4622]: d91dc012c8f22f54fabc5e181f777131499a52446f7b7b565955f25bfcbadc62
# AUTONOMOUS_TELEMETRY_CHECKSUM[4623]: b36ccf15f15e52858d88487c2dd7197b9b7098b59fe560119f8fa0a5f9c911c0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4624]: 5269e5bf8500a0969680c9e5b719724cb05ea2b04f2534568aa2e041f801a7fc
# AUTONOMOUS_TELEMETRY_CHECKSUM[4625]: 41161e3afcc82c5929601d42aea3b6cef4cd8a2f298277fa7c6cd81884cb83ea
# AUTONOMOUS_TELEMETRY_CHECKSUM[4626]: e3dad4a40839ac5839de5d368cf895f123e3f8ae10399ebadb57106ffc28d0b6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4627]: 3bec42b53940614c2b5b4795c6587902d8212a1b9acd1ee278e7a773fa01d11e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4628]: bf2737b3ff27b68130dae7457720b27a3156a5eb776aa32553f8d3e768f2a04b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4629]: 7b9a10f537a22be91397f3235c9bb9dfcdbd786d529d4144e37007b8158f4513
# AUTONOMOUS_TELEMETRY_CHECKSUM[4630]: 2def552a7c1774fcd93f205c556d94fac160f58ae52cf24c6b163f7db93bd96e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4631]: 138a20c10bbbe88a80493f63f376242de4aad6bdb38b23e2c22eafe57b49af90
# AUTONOMOUS_TELEMETRY_CHECKSUM[4632]: c27e09d5e61a7871b5795d8bc73c5b70ba3d2f43c394a700c1c6cf34d60c5d02
# AUTONOMOUS_TELEMETRY_CHECKSUM[4633]: 32b580f08cca2238c9e11348af22ae37434fdbff5737330dba14e2e4025e4885
# AUTONOMOUS_TELEMETRY_CHECKSUM[4634]: 1f4a9aafad36eefceb8cb9e04a8422a13ad1665b722fd5116619a59c714175d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4635]: 3a628d063fda009eb334134359dceee4daaded583a9e252f4364c8c7ef1f8889
# AUTONOMOUS_TELEMETRY_CHECKSUM[4636]: 1f0afa914fac8ffdc581f9d64bc5544482e37fdf06034c08e3e491b4e277b702
# AUTONOMOUS_TELEMETRY_CHECKSUM[4637]: eecedf49f254e72d3c5fca7138daeefbae8aac1adbd7d8a5f2aa152b6cb72ac6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4638]: af6fab15d3f32fd9177132d3cf40c17273e02794de9b25ea996a6ce603592c3c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4639]: 7092050f634b3c75b0df2dd3f308260c0b1e0a2629a8935982cf034026c3ed7a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4640]: 687b033e0faefafa0f78cac1452876cc1c7924e92aff175d89a9d71fdfaca834
# AUTONOMOUS_TELEMETRY_CHECKSUM[4641]: 754598a05e6433092a5e08e80586dad5afdda850adad26d82804809e91c340a3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4642]: db698f3e93052bb6be29b376f98d99995932573eda2c2e1f1fc2bf70790b8029
# AUTONOMOUS_TELEMETRY_CHECKSUM[4643]: 64a7220d0ee299a34b410d0704b06c8d6f23d6d3f750854ad6a5be3d0683553f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4644]: 02ca0d726827dc77437e7ec0d05781db65f92646ca049a0550561e92d781890b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4645]: d97f85ef6e24ab4f07719736c8a8eda1d7eca052f12d9855f1a9dbc69e5fef0b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4646]: baa066a1a9abef2c789ce569a40b04a8a6e93c900a87d8697eab37c3265ba61f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4647]: 0fe040e112f6eba6c529768aa6e5ecf2f0cec4f208afbe73ef162ce7c1ce0bcc
# AUTONOMOUS_TELEMETRY_CHECKSUM[4648]: f088ae1bac5e09bbcd952ed27abd69af04a9dc48fc08e76ed133194a8e21b737
# AUTONOMOUS_TELEMETRY_CHECKSUM[4649]: a7da569a2d7d1e8b3e78722f6a283a7468b7fba3234ea1ff64023d495ce57e1a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4650]: 429b487c43bc0b72d45a819d4631645bfab2546849989ef51f5e7eef430d84db
# AUTONOMOUS_TELEMETRY_CHECKSUM[4651]: 5a3721507853618614d4bb1ae68a4225f821204acfde1bfe7c1bb9dbfe0299cb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4652]: d516feb05d248b2e77d94b0f2184f916e2d84b2cb610e11a3857c1ac1b54b5e8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4653]: c3261d831b5bb01ba2c4ff8faef2ffc7755b5802c9492c2342e8d486c2ffe426
# AUTONOMOUS_TELEMETRY_CHECKSUM[4654]: bddbaf59dfe4e12602c9100a5b121d13d1d7d957c9280b715d26013add9b60f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4655]: 36801b5f7956e5f106985fe88224f5a534bbc5694363cea2690ab16d3481d1ca
# AUTONOMOUS_TELEMETRY_CHECKSUM[4656]: 760a1492507210c3ddcf0a548d851ee18cbc825fc0b89c94751b03fa972d6562
# AUTONOMOUS_TELEMETRY_CHECKSUM[4657]: d1450448186e3c0538d994a69e6dc0b4f8b9f36dabcbd5689d3f1c493246a8c5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4658]: d41c44a4b65906fc8fc7d9fe286ccd4b0b6bf5c1631c611d2f8e33af33ff03aa
# AUTONOMOUS_TELEMETRY_CHECKSUM[4659]: b8cdf4ea42475b079a925f48001457ba57abdd35a60ca505ad17e66c79b1b1dc
# AUTONOMOUS_TELEMETRY_CHECKSUM[4660]: ec6f1de797da86d123f9d76e53dd9abde9291bb69620012b6e32bb4d96a763b1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4661]: 8906427998a27b7a806838e3c86aabdf7563f3b0ac568ff36febd54cb60fd63c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4662]: 1e7858838960ab2ad9dd0197007ddaec6ba5915eec51e384add459529d49bd1a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4663]: 6b40a3e02da7e98e337204edc19d383be1061a0ab9dd350812bc50bade8f9780
# AUTONOMOUS_TELEMETRY_CHECKSUM[4664]: 905c2d8a300f5ae1ece14df531e4f38e2958d1c0595898e24d638c6c0a880dca
# AUTONOMOUS_TELEMETRY_CHECKSUM[4665]: 7f5fd18b2702c6cd48dd18af24312c96d76bd71d9e12cc3dcc6b59efeb00c2ce
# AUTONOMOUS_TELEMETRY_CHECKSUM[4666]: cea612b109aeda9fa1132452cfb4e9e5d131e407b7a32562c43c1e2a629ca26a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4667]: f6c87c91a1674ccce0d71337a0802307a357fda2443aeafb1d3fdbc2289cbba1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4668]: 02ec3d8526aee823315c026cbcfaa5a094a21a6f989f9a397b21fa3e04ceaea5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4669]: 68670f5b8be7b6026dd322943e1d78d583802d61313cda6da9a87f79b17fb43e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4670]: 71355093cb1ce0408914bd9964072c0cc140c938b25af01b78182247a9c76945
# AUTONOMOUS_TELEMETRY_CHECKSUM[4671]: 4c54345b80d512b7d56d867ef2ec24b187b1f323663052910e3538e48aa29fe2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4672]: 158812bdc3efed21dec8c2892d022003274a7afd6922af39ac849fac8a73303d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4673]: 0c579986a6acca56dc1ebc7b8607104fd70cbc2b7b05a0b445d12e59fb10b715
# AUTONOMOUS_TELEMETRY_CHECKSUM[4674]: d2502e9a7e1b87ead6fe4e24250dc80754c2d3660dd02398723ddbdec55eaa3b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4675]: 6dfd1932a3756a872c25351d6d1e04b4e300cadbf860f61c0866bb9ef8dff99c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4676]: d09e4f0cec3810d131a7c850d49cba232d1d71f10ff502800ed33e098d902404
# AUTONOMOUS_TELEMETRY_CHECKSUM[4677]: a3df06fda5776b41782323a589c16a47a71f654bb5843e46551f3db0d6ceb943
# AUTONOMOUS_TELEMETRY_CHECKSUM[4678]: 6efe1885f04b16162cff1060a29565b762912b073116a2bb1b624eb879c7415f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4679]: c4d7d3b32f3bad3862023f222ede1aeb00b03cffa66278fff5cd235504c2f491
# AUTONOMOUS_TELEMETRY_CHECKSUM[4680]: 6246f371cf14f10685894db946a123bba3b121ab2644be85624554202ffe2e97
# AUTONOMOUS_TELEMETRY_CHECKSUM[4681]: 6da804c91c61b7fd028f12b4ee8d3f265e8a4788876832f7e3e3ff0978716402
# AUTONOMOUS_TELEMETRY_CHECKSUM[4682]: 33dc11641b29c01cb2180782a62b8d177061801123b6ccfa816567c7ab9d1933
# AUTONOMOUS_TELEMETRY_CHECKSUM[4683]: b974c0a9e470dc0bf3cf2430de7af76d74a4ee0d31184a5f41079edbba120dba
# AUTONOMOUS_TELEMETRY_CHECKSUM[4684]: 53ebd728270c2c9cbc275787c1b61777e5d67d788d645d6fd6a870c564778aa1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4685]: dfb9651d922431f64447ffcd9d5a37ae6cfa8c64ce96d1cae3766b0a2ced87f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4686]: 0377cb01c29970c48c98c572f6f7aa2c4833295d52592f6461182f73f10b4e5f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4687]: 06ba931c2547a745b20abeb90b5d0b02a18f417e93f84efb9313d56758e9b901
# AUTONOMOUS_TELEMETRY_CHECKSUM[4688]: 723fb8949d7513ec08663b18e3bf578a7908ac21863c375866bea290d59302e9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4689]: 11a8e08102dd2e5b0921060cae87dc3e53f2032f58c93a3d8e9f056ba33f9b58
# AUTONOMOUS_TELEMETRY_CHECKSUM[4690]: 6c7d80b9cc3ae54fed5b8b80a4c37e3625b3bb385687fa0f5d8b9336d6e0d002
# AUTONOMOUS_TELEMETRY_CHECKSUM[4691]: 2ee38c5942858a8f72675093fe57d33436a5a7d5a1eb31cebf51f3c3f2ad9435
# AUTONOMOUS_TELEMETRY_CHECKSUM[4692]: 97a494609d2e802be02c529b23fc005af810b4f94468b27aeb4c8c5d3a245862
# AUTONOMOUS_TELEMETRY_CHECKSUM[4693]: 5c971a65f582141f6a4d3be87153172c074087002ef6db3fe0073df02956424a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4694]: e5a39ac285d3613fc858207042d26679dee8b859124b68ac6608bf49cd1095ee
# AUTONOMOUS_TELEMETRY_CHECKSUM[4695]: c9db3a46c0c807a44a07c7b17c61d0cd9542e56b64a50f7a5b5442579719940a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4696]: 7f035f00c5c2ef284186a08ac40690a67aa483282ce32b72232a5593ea0db415
# AUTONOMOUS_TELEMETRY_CHECKSUM[4697]: 3cc6bec589e6f4f551e6b796ab8a8ccefae8cc53f2a54f75d5a918a378100b91
# AUTONOMOUS_TELEMETRY_CHECKSUM[4698]: 54cbcf989d42d5604568932de1a39fa1747bf0c6c5fee0a8cee51b24b370719d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4699]: 804a7beaf79bbefd012bef7951ddeedfc118397670c81e08e20377a5a879508c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4700]: 35f07f4f9da476117756498cb317eb93d3ae22e63042102765a6c6e5903de5b9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4701]: e3f812f8af59a944684c0cd9ac0c1723fbaf9b5a6fb99f432693255c3805eef0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4702]: 0372ce8ca9973e624dcfca07458da8a28e1a6e09578a96990369df4d9e5526f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4703]: bc1d4a689a8c749f28d734ec564454eeccf26491ff0dc03229feea675a09241b
# AUTONOMOUS_TELEMETRY_CHECKSUM[4704]: c2845a1e72271bca00480e57c80f8db5289ee1fa6380135e55a5791a1fd9bf1e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4705]: 758e2c4756a68eb469dd2c914ecbcdab33d39d5135ecada92f3b0e2c27adfe3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4706]: 3066f1f21e6fbb29a06cac70a99930ac0a63688d62d3559ff817da967f705165
# AUTONOMOUS_TELEMETRY_CHECKSUM[4707]: c1c9ceaaf332b3b5035cfd92cb1ff198b9ea8aa72affbedcb9418365c98b2693
# AUTONOMOUS_TELEMETRY_CHECKSUM[4708]: 754749e7d74c67b506544bbd4a838034035923d17e98546798c515fc56e7fafa
# AUTONOMOUS_TELEMETRY_CHECKSUM[4709]: 1209671482806d97a522ec27e1c80b8aec6b9ec4d218df3c11a873b7ff194532
# AUTONOMOUS_TELEMETRY_CHECKSUM[4710]: a7b081ac7eb2df34fb5649a71785ac3951f4b1645841f085b13d49e0ddf23846
# AUTONOMOUS_TELEMETRY_CHECKSUM[4711]: 7b64ddd4bd2165045a91bf2659b8f737b8ec40d5030c3a4357ff2e03fa354153
# AUTONOMOUS_TELEMETRY_CHECKSUM[4712]: d318539b254e462ef68bc046eb4afa3d183eb954da6a559b47e5e3ae14b14521
# AUTONOMOUS_TELEMETRY_CHECKSUM[4713]: 134d4df2a859ad4e20e059a90ca3290ec60788351f30cda850c2b7ab0490a6a3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4714]: 2c4091db690e501206de5849d1868312685c0108edfba28e989e5adebe72ceb7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4715]: cef632807efef5e00af26b1fd2e19680c1d8df33c39aac504b0ab48f34fb13d6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4716]: 1df7f7fc9347a2dfb4997c1f172a8aa8593e78f957c145ea2bf923734570a123
# AUTONOMOUS_TELEMETRY_CHECKSUM[4717]: 56e1bce3d67685a69383574764aa70bfcb78576a1a36f05616192a40f21282ba
# AUTONOMOUS_TELEMETRY_CHECKSUM[4718]: 5cd930e48b0de4594a5bd9822e2a5d45c9c9f902eca096bc015d9020d797de77
# AUTONOMOUS_TELEMETRY_CHECKSUM[4719]: c58ba607a3c1a118ae28af575e06a1de8368b206c0d2ac42782e2c2b0bdf9a54
# AUTONOMOUS_TELEMETRY_CHECKSUM[4720]: 30c4b39ba6fd7df4acdaf7f3d04ca222fc13fe9e8baa02c716f918ed1d7d9fee
# AUTONOMOUS_TELEMETRY_CHECKSUM[4721]: 9caec444c455cf414598d8b77ff36724f202d5d6d3bd665e7244b240a15ad5d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4722]: 10cdd5a561c90ee23e6b06bfc158b4d65949153c5a257138b4577edf4928e360
# AUTONOMOUS_TELEMETRY_CHECKSUM[4723]: 666e64ba9623bbb8044ed2fcc6ac861742ae5e632a67ca351f6a295e63260b8d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4724]: 31c9a5b97d8e6940f07cc77eec4b2a32d0a7a58df051141a9528ebfb68cb3add
# AUTONOMOUS_TELEMETRY_CHECKSUM[4725]: 955b0496e2abe2f854d1d0a296724d6706b25f7952d1e9957871215ecebf156a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4726]: 1365055c16b09b0ed3b01aa75c52bb3721284c61c21dcd1a0083e8e2d591ac92
# AUTONOMOUS_TELEMETRY_CHECKSUM[4727]: 720d4d64c5bfa2e369920d20b169567de3c36b234e38f4f56c00b21747240065
# AUTONOMOUS_TELEMETRY_CHECKSUM[4728]: f83c878aa1351b2da8c33df691635b62d9665603f405334ccbe4aaa7e026d447
# AUTONOMOUS_TELEMETRY_CHECKSUM[4729]: 358a67268ead87b9c51f99afc2d665e986c9211f8d3aa1182906a0a7286495b7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4730]: 6fe27f021de5e99cd53ef6046122bcced80a6c07deeec1e90dfcd396c720a61e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4731]: 60660eada281e393e64f8854ec6c346782fde570df53ae76bd4d86ce1d3436bb
# AUTONOMOUS_TELEMETRY_CHECKSUM[4732]: 46367be1df9516065221c9aa6080aac069a7625606f26b3b98d4a35cf521a830
# AUTONOMOUS_TELEMETRY_CHECKSUM[4733]: 405c5ed0ed14f792fdae4161925a9e51de6edbef5e5a99a1062b85c1646b5202
# AUTONOMOUS_TELEMETRY_CHECKSUM[4734]: 09cb291bfdf49dfb61b64b17f7281964d1bd4458ae186b449f649b486f8b54c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4735]: c4e131adaef6420d2447bfd3528fba33c960677f279e4a14ca6dc9f431ca598a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4736]: f110579bfa7af067f5a8c9c161b9f1241b2a5bfe581ade22e2cffa0542032bc8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4737]: 4915beb46be3f6467166b91bd252bd7937444410e1627e18bdb0c1e6798a84a6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4738]: 17221c27bde0096b2ca319ef0183bd57442dcc48ab446cd172b2cb41049b2f20
# AUTONOMOUS_TELEMETRY_CHECKSUM[4739]: c153b76b74ce6306203eec9f19a7d84a3585760a42e498443d7a7cfa405d0b8f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4740]: 505f7126d4e1002107b45491ff01329ea24493fb4a17b8b1a4b20014c9b41c3e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4741]: 8f0d5d1044e263d0dd50ce028c1e6bcc9e090a36566427d2874556568985ce2f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4742]: 3b4db8b3c8760d21219be59156c088a92a7ba75a7403f823c4e7751ba1372176
# AUTONOMOUS_TELEMETRY_CHECKSUM[4743]: 49f64111def8afd6ff64c337caec0a2dfe22977ca803c5de7ac2d7bb93e547cd
# AUTONOMOUS_TELEMETRY_CHECKSUM[4744]: 7b65b63fbd1a3af76b6fdd616d942685e7a5737c80a577224be4101168b82025
# AUTONOMOUS_TELEMETRY_CHECKSUM[4745]: f6770c632792b6559c22ddee25faab2026aaf6ddeb3dbd649e0959f534253951
# AUTONOMOUS_TELEMETRY_CHECKSUM[4746]: 54fc3b3fbb9dc1babe7ebce9e917c99db97cc647334ac39df69eaadc5b853edf
# AUTONOMOUS_TELEMETRY_CHECKSUM[4747]: 31b642e2241d9012453fdcccc66a7a277e85b0c5dd9f95b32d2a229da0c86828
# AUTONOMOUS_TELEMETRY_CHECKSUM[4748]: 8149033de6acf0fbcdae866013832e5c7c634a0ecc4c6d245354f9f71bae64d2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4749]: e94cbabc0607fa93607ccf7199360cd0f070451cb18e7fe4ae593ec7e05aa589
# AUTONOMOUS_TELEMETRY_CHECKSUM[4750]: 2b5669b36dcbae750c2cce0b6edddb13da8bc2d9c43523e59f8bc216d01df523
# AUTONOMOUS_TELEMETRY_CHECKSUM[4751]: 272ccb34cf03828be1c68fd64c2965df6d86d757e57825c6761d1cbc2fdb741e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4752]: fd1b236ac709cbd8c14244c8c52c732a7ddbecc01ad0cc8b5a2efbd64c74041a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4753]: 8ae1470f16aa51d79d7bc6efa1d7ad60b7bbd0c7b7106516c1e3be2aea32ac09
# AUTONOMOUS_TELEMETRY_CHECKSUM[4754]: 24361fc8a8f44601872f9218f3ebdebbd26dcb81c51d28f765e5ef7bc8d57633
# AUTONOMOUS_TELEMETRY_CHECKSUM[4755]: 3c3b3c4fe82bdf75c320df30ff9f86b0d2043492758940a57fd8feaddf3defcc
# AUTONOMOUS_TELEMETRY_CHECKSUM[4756]: aeccaaea9941e6519471e3f089fb6f3c66e47c7e279e269936f9c54ad8fcbf39
# AUTONOMOUS_TELEMETRY_CHECKSUM[4757]: e7c5a32d777ba48d73f4077071da01b9021bcf4c43a2460a26543c08a7909c83
# AUTONOMOUS_TELEMETRY_CHECKSUM[4758]: 02a9b204d4dcd14e95b3c4c9265ff32533adbc3407571cb98f0523ddd74228d6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4759]: 8181d14a698be1d04b241bbb9374fde003eea6ccb57c46c65a0034fe76514b04
# AUTONOMOUS_TELEMETRY_CHECKSUM[4760]: 18e89159d47f4a2a1eae6b815b829389839efbc5fd00f648aec762d85c357246
# AUTONOMOUS_TELEMETRY_CHECKSUM[4761]: 10d37ffffeeeccf4eb68cd65e7bc2fc6aea9d5ae7b7f9e7568f4fc5d1393df34
# AUTONOMOUS_TELEMETRY_CHECKSUM[4762]: c73cf55da83c04a5e3b75e567194586c3d33532034f5c7fcb60fda9d2f4fedb8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4763]: 0fa5d5feac2b970cdfebcb153e8fd1d400620b6be2513a74cfbbc7bba11e863d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4764]: 3aa7551be1c7ed6081236499b003554ac1ed61060f1a9841e66994e337644096
# AUTONOMOUS_TELEMETRY_CHECKSUM[4765]: ccd36b393531784e6231bddd5436a8fdd173928eafa21b77c1b2b38bbfb0439f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4766]: a588a03fcfa8b112d03c2afccb8a7443833245f0bd6ad7a430934003a0e0cc98
# AUTONOMOUS_TELEMETRY_CHECKSUM[4767]: 81bfb679659553121e6cca4f7a5f94a4a2950ad2b32a638df2f250893fcd082e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4768]: 77246df9aa8b6f01261e84a3765fa15c5872ed1e0c5389f7ccfd2e3a1d3497e6
# AUTONOMOUS_TELEMETRY_CHECKSUM[4769]: 11228c3a8ea0aba86589652333de84a2ea4ca8b45d2645fdb5c09da44ec4f243
# AUTONOMOUS_TELEMETRY_CHECKSUM[4770]: 9801bd08a771fa79371f76d25a37c15939941330d310b14890a380c83b332fac
# AUTONOMOUS_TELEMETRY_CHECKSUM[4771]: ab07eedc5dd6d21834c28d376cfd84cb2bab6c8e85181e8f1431526cba2c4440
# AUTONOMOUS_TELEMETRY_CHECKSUM[4772]: 0a758f837385851e09b3a98b886aa100951d9d508dfd78f22c2a370eeb40dd16
# AUTONOMOUS_TELEMETRY_CHECKSUM[4773]: 97b96d6f59ab8a28708207fc653bf890fdf8c665d635309df62ba9705d42decf
# AUTONOMOUS_TELEMETRY_CHECKSUM[4774]: 6edc4c57204f58150717a6d0e8d65851d46d00513d841139cbf5ccbc2af9fe33
# AUTONOMOUS_TELEMETRY_CHECKSUM[4775]: ee688001525e021fd5420905ffe5621e2827193838c4fe0cca41870502124243
# AUTONOMOUS_TELEMETRY_CHECKSUM[4776]: 052d25adad609cbf811d900864f0cab3d9a87ad25e39315dbaa6778d41e32196
# AUTONOMOUS_TELEMETRY_CHECKSUM[4777]: bfdeeabf0158275c0935f064c9f04a211c0b261d4ecb14d1784e757c8f14c2ae
# AUTONOMOUS_TELEMETRY_CHECKSUM[4778]: 35c30773d4bdebf1282e5e3827b363031910d58055afecae037c26e1ef4c5605
# AUTONOMOUS_TELEMETRY_CHECKSUM[4779]: 9c7825383d27f9bfbd499e100d130233c45b9d846f74fe308a3b6e5efa186bd1
# AUTONOMOUS_TELEMETRY_CHECKSUM[4780]: 48655f9fc25fc994c5c03637f2288fc21c46e56c810a3f0044be474ba3122590
# AUTONOMOUS_TELEMETRY_CHECKSUM[4781]: fb0e1f29354da58b2458d80366aa0cb948a10a67bbd93d0688e5dda370f59ad9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4782]: 49391ca20b46d969fb2029821279ec69977a997e6b9165ca33e5d4f6869b3258
# AUTONOMOUS_TELEMETRY_CHECKSUM[4783]: f1f41e59576fade998148a4d4dd6ec33361d1094fe6a078cb07f1f3a98d99bce
# AUTONOMOUS_TELEMETRY_CHECKSUM[4784]: 2caa2edac18c63d748a817f3321a7744c4957eed582887a45eb4aaba2ba88351
# AUTONOMOUS_TELEMETRY_CHECKSUM[4785]: ad4bde3e78ebe8790eed6e41f76d1e66904ca461137b3944ad975367e07ec516
# AUTONOMOUS_TELEMETRY_CHECKSUM[4786]: d40e542445ec1cea6c89edab57e74ca375e663a3ed3c5725391214c9463c3268
# AUTONOMOUS_TELEMETRY_CHECKSUM[4787]: 6e12baf244acaa75cc7214645b6874ae991da90ed10b6ff55d4b6d60693fb027
# AUTONOMOUS_TELEMETRY_CHECKSUM[4788]: d3e52c240c8bc5a922bef6e1fddb15751c244a9edc85577baadc5e88657b0116
# AUTONOMOUS_TELEMETRY_CHECKSUM[4789]: 35a28be040493cb1eb38647b2de8ed0822b12ec269809cdead5c593d2cfdfe29
# AUTONOMOUS_TELEMETRY_CHECKSUM[4790]: f164681d75c88e468fcc79e6d58bc47ab8d5836b808ede6be88b58d9d06c3c87
# AUTONOMOUS_TELEMETRY_CHECKSUM[4791]: 953d8e208b1a0bead17af2e6b3e92ba5b290f4bc6b8880941e62150841bd8663
# AUTONOMOUS_TELEMETRY_CHECKSUM[4792]: f28039d36a7c2646a7662368a3713f39e02a1c53e97be937acebdcaa8136e2ec
# AUTONOMOUS_TELEMETRY_CHECKSUM[4793]: 44029da9ddb9c7576afbfdccde71fb1f42938df2efea8dfe947b8ef7251cfd2a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4794]: 77b5ff605188e6184d91164693bb9ad3fdb92bcf9c9b0901437a4103fd456ef5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4795]: 7dd6ad1f6b9e62913a890ae8da4d1bc1171fe69132db3ce5cad624eb32c83d67
# AUTONOMOUS_TELEMETRY_CHECKSUM[4796]: a8b9af713f1a1259be47401c45df344b572a993fd6ca51f607ecde28c0316a0f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4797]: 1fac202d6df89cdb2163f30ac0b9ddc0daf210ee666c937baee78992b488d2f3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4798]: 32d53e6eedb7947ff54cef615cce6d3d16c537bc404518ba6c20a7586a27d40d
# AUTONOMOUS_TELEMETRY_CHECKSUM[4799]: 56e2a41ac7a8d455547bc17ed90d548cdde38ef2811ba59126b3f5072f890e7c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4800]: f991f2e7811cced9f80ca4725aa40915a48d00b2233e77a4a3c5be0c331d591f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4801]: 1a0f22e7145d0875c6945b96592f09324f80fc389c0a26a23847b40af9406e16
# AUTONOMOUS_TELEMETRY_CHECKSUM[4802]: 146b97869ded1223d7ee5739b4339f477ce584154ba1f67dfb2244198e6ff6d5
# AUTONOMOUS_TELEMETRY_CHECKSUM[4803]: c3c29ac38db53ab6a8f51e8b6e5f6e52b5c163de312d22ab53d4c7951d36e334
# AUTONOMOUS_TELEMETRY_CHECKSUM[4804]: 4fe99e33269b415bc0e6d7d58807994863de90bbecc844833ea84243b8791860
# AUTONOMOUS_TELEMETRY_CHECKSUM[4805]: 40b6a361157c7eb75a66fb66f99c1ab5c07c65bfd907d6f2c7838ab42b9ab618
# AUTONOMOUS_TELEMETRY_CHECKSUM[4806]: 7a75082aa6683e4a7ff27c9d742b61667bc84076959a32a0036656acef045401
# AUTONOMOUS_TELEMETRY_CHECKSUM[4807]: d7f2dadf89515d78aeac49d58183cde72032bd41e6a3e85f91b878feee523264
# AUTONOMOUS_TELEMETRY_CHECKSUM[4808]: 026de63a1f639bd152d790f2a8500df2361cf18fd568147e8c45163939cd591c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4809]: e795756f2f2e3888a5faa8d736ce71b02aadd6b16778bd6b5ce6c788fe755041
# AUTONOMOUS_TELEMETRY_CHECKSUM[4810]: 5af9c9ec79445fe1fdf645eee3748fac2b9aa97baac3b9b775e62745c9b46522
# AUTONOMOUS_TELEMETRY_CHECKSUM[4811]: df0e6678944631f3c8496ca248a3d01c206c739f7814d4a7b6c8e580798bd4ef
# AUTONOMOUS_TELEMETRY_CHECKSUM[4812]: a6ce905a68baad2721b43e026f26d04019e5fb80c2eb31e8dedeb8affc4fc52c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4813]: bf431e703b2db52e636d5a9dacb13905060b01e85a122200b6c2942dd340714f
# AUTONOMOUS_TELEMETRY_CHECKSUM[4814]: 02e5ce971e4327a2ef080e8355f43c97e7c4b90188856c2ee78ba49b3780f2d8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4815]: 145c5fecfcd474327f97331c6863882adfc9cb57512cd0208523d49ee9a74245
# AUTONOMOUS_TELEMETRY_CHECKSUM[4816]: 7b6c7fad191bdbdfb3036afe546b76890f28a76d022c9e6c2e5dabc7dc18c1c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4817]: fb74fa56d6ac69bf4b8e221135045ea960d1cdbc2dbd3a4c9b359d3eac7707ab
# AUTONOMOUS_TELEMETRY_CHECKSUM[4818]: 30c5c129c2a8e3e54b6e8947c122989e05802211d790a501d4812777895a71e7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4819]: 6cebda4aa803e3bdde7ca87f43df385f8a71ed683d9f07e94e0aad8386e170f4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4820]: b8be38247756616fc8e5e0a1a262442ae9cf52f7b5ac94406066e827e2be1778
# AUTONOMOUS_TELEMETRY_CHECKSUM[4821]: d6d65db9de6bb9fb4a6d8d144d5e71c50c132b1fe0e2d411e44cbad79d1dd8d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4822]: 2c22adf530c420b7c36041f97edea8c368071d4548923606ef966c7a84741cc3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4823]: e5c1c8b34c5484abf6b0b2453bfbbc20f72f3af4c1e60e3eccae25791391bfef
# AUTONOMOUS_TELEMETRY_CHECKSUM[4824]: 74f891f4926e50a057408d33d77e28443121d23335811045ba7a73f33a1c750c
# AUTONOMOUS_TELEMETRY_CHECKSUM[4825]: 786f946eb3fe555e8dab39365dc9b7891b135ca32ac4c4561c72f4de242264be
# AUTONOMOUS_TELEMETRY_CHECKSUM[4826]: 23654b04ddf801862b3e9fe2f787cf22d70b9ab35c4a48fd27249d100fc356be
# AUTONOMOUS_TELEMETRY_CHECKSUM[4827]: 4c029eacca2f355da8e529faf15265b9633c4e71d17f4c9a111eca9e4a4dcd5e
# AUTONOMOUS_TELEMETRY_CHECKSUM[4828]: 4690df138a234e371632f7afcd3d812c5a95d3b2c7753b4571027c59a2c99fd4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4829]: cc0d26ed487d913b5e38d47722b99f6fb853ee27fe2cb0de07df9940ce407f4a
# AUTONOMOUS_TELEMETRY_CHECKSUM[4830]: 77ac8ebbddb0062f770ef925a9011f9a2617d71e3bbde2762f9e1e453baeb9c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4831]: ef969f0a1a64a6c57d6566a48579869f0506a506ab94bbd7823ee2f8b0abb3e0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4832]: 18d9e982c24605bf05904208f0e5aaf4c88e6e57d3b81fc83bf913d8bc26f4c3
# AUTONOMOUS_TELEMETRY_CHECKSUM[4833]: 1441fe65a037b153d3e5b356b41cf2595b5b3bf9e06aece3823ff770c88b3958
# AUTONOMOUS_TELEMETRY_CHECKSUM[4834]: 145f917a1bbbd7473799975d90a8e964052604a7d9b7cc1cc566986448c14f44
# AUTONOMOUS_TELEMETRY_CHECKSUM[4835]: e7b3856dc3829b91af8b445679c770c3d5b89eb041bffa9998d907ccbbf37658
# AUTONOMOUS_TELEMETRY_CHECKSUM[4836]: 3e438f0e6a3eb58da519e0bf9b39a36e8beb3fded6d181674a89ab8a6c816842
# AUTONOMOUS_TELEMETRY_CHECKSUM[4837]: 068717918ad7050f4e117cdc8151e44ca273dcdf729fb37540625670005ea6f0
# AUTONOMOUS_TELEMETRY_CHECKSUM[4838]: 1b0de3029033384f8abecf2c05da3200d60fe7e1d61d28301e51aed97807bec7
# AUTONOMOUS_TELEMETRY_CHECKSUM[4839]: d8dad60791b4cef4d5b8cf815cf32e2215022ebd8746829b6084ace984a360c8
# AUTONOMOUS_TELEMETRY_CHECKSUM[4840]: eac19bfeb982bdaff09dc5b747f0a62568e355208a230e1e0c24dee2f505e4c9
# AUTONOMOUS_TELEMETRY_CHECKSUM[4841]: 7e747c225f48cd72c56c3eaff841ab2a275f73e271bf712c07f0799e138d63d4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4842]: 50115f97be6c37e18756760f54a8356a367257cd31f9588ddb3ec2c630ac24c2
# AUTONOMOUS_TELEMETRY_CHECKSUM[4843]: 20d611f2468c16f5777c66f8ae32242ddf86b51cfb568c30a395c1f924d0ddd4
# AUTONOMOUS_TELEMETRY_CHECKSUM[4844]: dbcf1ce292b66d7b0c80b9b2dc721f09405d0756963d07cfaa35d7b7ba5b5d63
# AUTONOMOUS_TELEMETRY_CHECKSUM[4845]: f95be7d090d7a1aeca89cead8bf79c8ffb250da2a194feeaba3a47800b53db53
# AUTONOMOUS_TELEMETRY_CHECKSUM[4846]: 9e02bc5af55e931f3623de11c4ba69f1d10221c11f876fb4b088249f5a86c52b
