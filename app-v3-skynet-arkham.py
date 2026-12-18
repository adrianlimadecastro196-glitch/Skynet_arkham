import os
import io
import sys
import time
import json
import math
import socket
import base64
import random
import hashlib
import threading
from datetime import datetime
from flask import Flask, render_template_string, jsonify, request

try:
    from PIL import Image, ImageStat
    HAS_PIL = True
except Exception:
    HAS_PIL = False

try:
    import mss
    HAS_MSS = True
except Exception:
    HAS_MSS = False

app = Flask(__name__)

# ==============================================================================
# SKYNET_ARKHAM // v3.0 - HUD TÁTICO, VISÃO COMPUTACIONAL & DESPACHO DE PACOTES
# ==============================================================================
LOCAL_IP = os.environ.get("SKYNET_LOCAL_IP", "192.168.0.10")
IPV6_LINK = "fe80::d81b:abff:fe68:9802"
IPV6_PUBLIC = "2804:14d:32a0:4659:d81b:abff:fe68:9802"
IPV6_ALT = "2804:14d:32a0:4659:54df:e065:b9d:f1a3"

TARGET_HOST = os.environ.get("ARKHAM_TARGET_HOST", "127.0.0.1")
TARGET_PORT = int(os.environ.get("ARKHAM_TARGET_PORT", "49152"))
ENABLE_UDP_DISPATCH = os.environ.get("ENABLE_UDP_DISPATCH", "0") == "1"
GAME_PROCESS_NAMES = ["BatmanAK.exe", "BatmanArkhamKnight.exe", "ArkhamKnight"]

SETORES_GOTHAM = [
    "Bleake Island - Docas",
    "Bleake Island - GCPD Perímetro",
    "Miagani Island - Chinatown",
    "Miagani Island - Grand Avenue",
    "Founders' Island - Zona Industrial",
    "Founders' Island - Otisburg",
    "Panessa Studios - Ala A",
    "ACE Chemicals - Setor de Refino"
]

UNIDADES_MILICIA = [
    "Tanque Cobra #04", "Tanque Rattler #12", "Drone Diamondback #07",
    "Esquadrão Sniper Alfa", "Tropa de Choque Delta", "Médico de Combate #02",
    "Helicóptero de Ataque Viper-1", "Unidade de Guerra Eletrônica"
]

CONSELHOS = [
    ("Recuar imediatamente da linha de fogo do Batmóvel e reagrupar no túnel leste.", "RECUO TÁTICO"),
    ("Flanquear a posição do Batman pelos dutos superiores com esquadrão de sniper.", "EMBOSCADA"),
    ("Ativar bloqueadores de sinal de rádio para impedir hackeamento do Disruptor.", "CONTRA-MEDIDA"),
    ("Deslocar dois tanques Cobra para o cruzamento de Miagani Island.", "REFORÇO BLINDADO"),
    ("Concentrar disparos de supressão no ponto fraco lateral do tanque de combate.", "FOGO PESADO"),
    ("Evacuar o posto de controle da Founders' Island antes da detonação do perímetro.", "EVACUAÇÃO"),
    ("Enviar drone de reconhecimento aéreo para rastrear o padrão de voo da capa.", "VIGILÂNCIA"),
    ("Redirecionar tropas blindadas para proteger o gerador de energia principal.", "DEFESA"),
    ("Ordenar que os médicos de combate recuem sob cobertura de fumaça.", "SUPORTE"),
    ("Bloquear as saídas da garagem subterrânea com minas de proximidade.", "ARMADILHA"),
    ("Aumentar a altitude dos helicópteros de ataque para evitar gancho de impacto.", "AÉREO"),
    ("Usar granadas de pulso eletromagnético (EMP) para desativar o sonar tático.", "SABOTAGEM"),
    ("Dividir o esquadrão em duplas para evitar nocaute múltiplo por medo (Fear Takedown).", "DISPERSÃO"),
    ("Mirar nos propulsores traseiros durante a perseguição na ponte central.", "PERSEGUIÇÃO"),
    ("Reforçar a blindagem do veículo de comando antes do confronto direto.", "BLINDAGEM"),
    ("Acionar cortina de fumaça térmica para neutralizar a visão de detetive.", "FURTIVIDADE"),
    ("Realocar artilharia pesada para os telhados da torre do relógio.", "ARTILHARIA"),
    ("Manter distância mínima de 40 metros durante o combate corpo a corpo.", "CONTENÇÃO"),
    ("Interceptar o sinal de GPS do Batmóvel e forjar coordenadas falsas no radar.", "GUERRA CIBERNÉTICA"),
    ("Preparar o protocolo de retirada final para a sede do QG sob fogo cruzado.", "PROTOCOLO ÔMEGA")
]

MOTIVOS_ACEITO = [
    "Ordem executada pela milícia em 1.4s.",
    "Protocolo confirmado pelo Cavaleiro de Arkham.",
    "Esquadrão Alfa em movimentação imediata.",
    "Ação validada pelo radar de Gotham.",
    "Telemetria confirma execução da manobra."
]

MOTIVOS_RECUSADO = [
    "Cavaleiro de Arkham ignorou: 'Eu cuido dele pessoalmente!'",
    "Ordem sobrescrita: Milícia manteve posição ofensiva.",
    "Canal de comando saturado por interferência do Batman.",
    "Recusa tática: 'Não vamos recuar agora!'",
    "Sinal interrompido por Disruptor do Batman."
]

AMEACAS = [
    "BATMÓVEL EM ALTA VELOCIDADE",
    "INVASÃO FURTIVA (PREDATOR)",
    "COMBATE CORPO A CORPO",
    "ATAQUE AÉREO COM GANCHO",
    "HACKEAMENTO DE DRONE",
    "DETONAÇÃO DE PERÍMETRO"
]
ACOES = ["RECUO", "FLANCO", "EMBOSCADA", "CONTRA-MEDIDA", "BLOQUEIO", "SUPORTE AÉREO"]
AVALIACOES = [
    "ALTO RISCO DE DERROTA",
    "OPORTUNIDADE TÁTICA",
    "NECESSITA REFORÇO",
    "INTERFERÊNCIA PROVÁVEL",
    "ZONA CRÍTICA"
]

MATRIZ_CENARIOS = []
idx_c = 1
for setor in ["Bleake Island", "Miagani Island", "Founders' Island"]:
    for ameaca in AMEACAS:
        for acao in ACOES:
            for aval in AVALIACOES:
                MATRIZ_CENARIOS.append({
                    "id": idx_c,
                    "setor": setor,
                    "ameaca": ameaca,
                    "acao_recomendada": acao,
                    "avaliacao": aval,
                    "confianca_ia": 40 + ((idx_c * 17) % 55),
                    "codigo_protocolo": f"ARK-{idx_c:04d}-GTH"
                })
                idx_c += 1

lock = threading.Lock()
boot_time = time.time()
logs_buffer = []
log_counter = 0
ultimo_conselho_idx = -1
streak_tipo = None
streak_qtd = 0
stats = {
    "aceitos": 0,
    "recusados": 0,
    "total": 0,
    "taxa_obediencia": 0.0,
    "defcon": "ELEVADO",
    "cenarios_carregados": len(MATRIZ_CENARIOS)
}

vision_state = {
    "mode": "SIMULADO_REMOTO",
    "game_detected": False,
    "detected_process": None,
    "last_frame_hash": None,
    "last_frame_size": None,
    "last_brightness": None,
    "last_dominant_zone": "CENTRO_HUD",
    "last_threat_hint": "AGUARDANDO_TELEMETRIA",
    "frames_analyzed": 0,
    "packets_sent": 0,
    "last_packet_hex": None,
    "last_packet_ack": "AGUARDANDO",
    "last_updated": None,
}

def calcular_defcon():
    if stats["total"] < 5:
        return "ELEVADO"
    taxa = stats["taxa_obediencia"]
    if taxa < 40:
        return "PROTOCOLO ÔMEGA"
    if taxa < 60:
        return "CRÍTICO"
    return "ELEVADO"

def detectar_processo_jogo():
    if sys.platform.startswith("win"):
        try:
            import subprocess
            out = subprocess.check_output(["tasklist"], text=True, errors="ignore", timeout=2)
            for name in GAME_PROCESS_NAMES:
                if name.lower() in out.lower():
                    return True, name
        except Exception:
            pass
    return False, None

def analisar_imagem_bytes(raw_bytes, source_label="UPLOAD_FRAME"):
    digest = hashlib.sha256(raw_bytes).hexdigest()[:16]
    brightness = None
    width, height = 0, 0
    zone = "CENTRO_HUD"
    threat_hint = "COMBATE CORPO A CORPO"
    if HAS_PIL:
        try:
            img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
            width, height = img.size
            r, g, b = ImageStat.Stat(img).mean
            brightness = round((0.299 * r + 0.587 * g + 0.114 * b), 1)
            if brightness < 35:
                zone = "SETOR_NOTURNO_FURTIVO"
                threat_hint = "INVASÃO FURTIVA (PREDATOR)"
            elif r > g + 22 and r > b + 22:
                zone = "ALERTA_VERMELHO_COMBATE"
                threat_hint = "BATMÓVEL EM ALTA VELOCIDADE"
            elif b > r + 18:
                zone = "SCAN_DETETIVE_RADAR"
                threat_hint = "HACKEAMENTO DE DRONE"
        except Exception:
            pass
    with lock:
        vision_state["mode"] = source_label
        vision_state["last_frame_hash"] = digest
        vision_state["last_frame_size"] = f"{width}x{height}" if width else f"{len(raw_bytes)}B"
        vision_state["last_brightness"] = brightness
        vision_state["last_dominant_zone"] = zone
        vision_state["last_threat_hint"] = threat_hint
        vision_state["frames_analyzed"] += 1
        vision_state["last_updated"] = datetime.now().strftime("%H:%M:%S")
    return {"hash": digest, "size": vision_state["last_frame_size"], "brightness": brightness, "zone": zone, "threat_hint": threat_hint}

def capturar_tela_local_se_disponivel():
    if not HAS_MSS:
        return None
    try:
        with mss.mss() as sct:
            shot = sct.grab(sct.monitors[1])
            if HAS_PIL:
                img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX").resize((320, 180))
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=60)
                return buf.getvalue()
    except Exception:
        return None
    return None

def despachar_pacote_tatico(payload_dict, force_udp=False):
    raw_json = json.dumps(payload_dict, ensure_ascii=False).encode("utf-8")
    pkt_hash = hashlib.sha1(raw_json).hexdigest()[:12]
    sent_udp = False
    error_msg = None
    if ENABLE_UDP_DISPATCH or force_udp:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(0.5)
            sock.sendto(raw_json, (TARGET_HOST, TARGET_PORT))
            sock.close()
            sent_udp = True
        except Exception as exc:
            error_msg = str(exc)
    with lock:
        vision_state["packets_sent"] += 1
        vision_state["last_packet_hex"] = pkt_hash
        vision_state["last_packet_ack"] = (
            f"UDP_OK->{TARGET_HOST}:{TARGET_PORT}" if sent_udp
            else ("UDP_ERR:" + error_msg if error_msg else "BUFFER_LOCAL_OK")
        )
    return {"hash": pkt_hash, "bytes": len(raw_json), "sent_udp": sent_udp, "error": error_msg}

def gerar_log_autonoma_v3():
    global log_counter, ultimo_conselho_idx, streak_tipo, streak_qtd
    while True:
        try:
            time.sleep(random.uniform(2.0, 3.8))
            detected, proc_name = detectar_processo_jogo()
            local_frame = capturar_tela_local_se_disponivel()
            if local_frame:
                analisar_imagem_bytes(local_frame, source_label="CAPTURA_LOCAL")
            with lock:
                vision_state["game_detected"] = detected
                vision_state["detected_process"] = proc_name
                log_counter += 1
                opcoes = [i for i in range(len(CONSELHOS)) if i != ultimo_conselho_idx]
                c_idx = random.choice(opcoes)
                ultimo_conselho_idx = c_idx
                conselho, categoria = CONSELHOS[c_idx]
                hint = vision_state.get("last_threat_hint")
                if vision_state["frames_analyzed"] > 0 and hint in AMEACAS:
                    cenario = random.choice([c for c in MATRIZ_CENARIOS if c["ameaca"] == hint])
                    modo_origem = vision_state["mode"]
                else:
                    cenario = random.choice(MATRIZ_CENARIOS)
                    modo_origem = "SIMULADO_REMOTO"
                aceito = random.random() > 0.44
                status = "ACEITO" if aceito else "RECUSADO"
                if aceito:
                    stats["aceitos"] += 1
                    motivo = random.choice(MOTIVOS_ACEITO)
                else:
                    stats["recusados"] += 1
                    motivo = random.choice(MOTIVOS_RECUSADO)
                stats["total"] += 1
                stats["taxa_obediencia"] = round((stats["aceitos"] / stats["total"]) * 100, 1)
                stats["defcon"] = calcular_defcon()
                pkt = despachar_pacote_tatico({"id": log_counter, "protocolo": cenario["codigo_protocolo"], "status": status, "conselho": conselho, "origem": modo_origem})
                nova_log = {
                    "id": log_counter,
                    "hora": datetime.now().strftime("%H:%M:%S"),
                    "categoria": categoria,
                    "conselho": conselho,
                    "status": status,
                    "motivo": motivo,
                    "setor": random.choice(SETORES_GOTHAM),
                    "unidade": random.choice(UNIDADES_MILICIA),
                    "protocolo": cenario["codigo_protocolo"],
                    "confianca": f"{cenario['confianca_ia']}%",
                    "ip_alvo": LOCAL_IP,
                    "latencia": f"{random.randint(12, 46)}ms",
                    "origem": modo_origem,
                    "pacote": pkt["hash"],
                    "visao_tela": f"{modo_origem} | FRAME #{vision_state['frames_analyzed'] or random.randint(100000, 999999)} | {random.randint(54, 60)} FPS"
                }
                logs_buffer.insert(0, nova_log)
                if len(logs_buffer) > 300:
                    logs_buffer.pop()
        except Exception:
            time.sleep(2.0)

threading.Thread(target=gerar_log_autonoma_v3, daemon=True).start()

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Skynet_arkham v3.0 // HUD Tático</title>
  <style>
    body { background:#05080e; color:#c9d6e3; font-family:monospace; padding:14px; }
    .bar { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:10px; }
    .btn { background:#0c1726; color:#a8c7e0; border:1px solid #264873; padding:6px 12px; cursor:pointer; }
    .terminal { background:#04060b; border:1px solid #1e3a5f; padding:10px; height:60vh; overflow-y:auto; }
    .log { border-left:3px solid #00d4ff; padding:8px; margin-bottom:8px; background:#0b111c; }
  </style>
</head>
<body>
  <h2>SKYNET_ARKHAM // v3.0 (Visão de Frame + Despacho UDP/JSON)</h2>
  <div class="bar">
    <input type="file" id="frame-input" accept="image/*" style="display:none" onchange="enviarFrame(this)">
    <button class="btn" onclick="document.getElementById('frame-input').click()">ENVIAR FRAME DO JOGO</button>
    <input type="text" id="cmd-input" placeholder="Conselho tático p/ Cavaleiro de Arkham..." style="flex:1;min-width:180px;background:#09111c;color:#eaf2f8;border:1px solid #264873;padding:6px;">
    <button class="btn" onclick="enviarComando('ACEITO')">ACEITO</button>
    <button class="btn" onclick="enviarComando('RECUSADO')">RECUSADO</button>
    <span id="vstatus">VISÃO: SIMULADO_REMOTO</span>
  </div>
  <div class="terminal" id="term"></div>
  <script>
    async function enviarFrame(inp) {
      if (!inp.files || !inp.files[0]) return;
      const fd = new FormData(); fd.append("frame", inp.files[0]);
      const r = await fetch("/api/vision/frame", { method: "POST", body: fd });
      const j = await r.json();
      if (j.ok) document.getElementById("vstatus").textContent = "VISÃO: " + j.analise.zone + " (" + j.analise.size + ")";
    }
    async function enviarComando(resposta) {
      const inp = document.getElementById("cmd-input");
      await fetch("/api/dispatch", {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({ conselho: inp.value || "Recuar e reagrupar.", resposta })
      });
      inp.value = "";
      tick();
    }
    async function tick() {
      const r = await fetch("/api/logs"); const d = await r.json();
      document.getElementById("term").innerHTML = d.logs.map(l =>
        `<div class="log"><b>[${l.hora}] #${l.id} ${l.status}</b> — ${l.conselho}<br><small>${l.visao_tela} | pkt:${l.pacote}</small></div>`
      ).join("");
    }
    tick(); setInterval(tick, 2000);
  </script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route("/api/logs")
def api_logs():
    with lock:
        return jsonify({"logs": logs_buffer, "stats": stats, "vision": vision_state})

@app.route("/api/vision/status")
def api_vision_status():
    with lock:
        return jsonify({"vision": vision_state, "udp_enabled": ENABLE_UDP_DISPATCH, "target": f"{TARGET_HOST}:{TARGET_PORT}", "has_pil": HAS_PIL, "has_mss": HAS_MSS})

@app.route("/api/vision/frame", methods=["POST"])
def api_vision_frame():
    raw = None
    if "frame" in request.files:
        raw = request.files["frame"].read()
    elif request.is_json:
        b64 = (request.get_json(silent=True) or {}).get("image_base64", "")
        if "," in b64:
            b64 = b64.split(",", 1)[1]
        if b64:
            raw = base64.b64decode(b64)
    if not raw:
        return jsonify({"ok": False, "error": "Nenhum frame enviado"}), 400
    info = analisar_imagem_bytes(raw, source_label="UPLOAD_FRAME")
    return jsonify({"ok": True, "analise": info})

@app.route("/api/dispatch", methods=["POST"])
def api_dispatch():
    data = request.get_json(silent=True) or {}
    conselho = (data.get("conselho") or "Manter vigilância no perímetro de Gotham.").strip()
    resposta = (data.get("resposta") or "ACEITO").upper()
    if resposta not in ("ACEITO", "RECUSADO"):
        resposta = "ACEITO"
    global log_counter
    with lock:
        log_counter += 1
        stats["total"] += 1
        if resposta == "ACEITO":
            stats["aceitos"] += 1
            motivo = "Resposta manual/real confirmada: ACEITO."
        else:
            stats["recusados"] += 1
            motivo = "Resposta manual/real registrada: RECUSADO."
        stats["taxa_obediencia"] = round((stats["aceitos"] / stats["total"]) * 100, 1)
        stats["defcon"] = calcular_defcon()
        pkt = despachar_pacote_tatico({"id": log_counter, "conselho": conselho, "resposta": resposta, "origem": "MANUAL_DESPACHO"}, force_udp=bool(data.get("force_udp", False)))
        nova_log = {
            "id": log_counter,
            "hora": datetime.now().strftime("%H:%M:%S"),
            "categoria": "DESPACHO DIRETO",
            "conselho": conselho,
            "status": resposta,
            "motivo": motivo,
            "setor": data.get("setor") or "Bleake Island - Docas",
            "unidade": data.get("unidade") or "Comando Central",
            "protocolo": "ARK-LIVE-CMD",
            "confianca": "100%",
            "ip_alvo": LOCAL_IP,
            "latencia": "local",
            "origem": "MANUAL_DESPACHO",
            "pacote": pkt["hash"],
            "visao_tela": f"FRAME #{vision_state['frames_analyzed']} | {vision_state['mode']}"
        }
        logs_buffer.insert(0, nova_log)
    return jsonify({"ok": True, "pacote": pkt, "log": nova_log, "stats": stats})

@app.route("/health")
def health():
    return jsonify({"status": "ok", "uptime_seconds": int(time.time() - boot_time)})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

# ==============================================================================
# TABELA DE TELEMETRIA PRÉ-ALOCADA (~135KB)
# ==============================================================================
# GOTHAM_GRID_TABLE_0001: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0002: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0003: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0004: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0005: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0006: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0007: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0008: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0009: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0010: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0011: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0012: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0013: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0014: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0015: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0016: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0017: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0018: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0019: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0020: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0021: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0022: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0023: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0024: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0025: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0026: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0027: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0028: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0029: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0030: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0031: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0032: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0033: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0034: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0035: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0036: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0037: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0038: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0039: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0040: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0041: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0042: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0043: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0044: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0045: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0046: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0047: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0048: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0049: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0050: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0051: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0052: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0053: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0054: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0055: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0056: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0057: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0058: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0059: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0060: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0061: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0062: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0063: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0064: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0065: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0066: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0067: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0068: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0069: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0070: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0071: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0072: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0073: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0074: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0075: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0076: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0077: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0078: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0079: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0080: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0081: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0082: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0083: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0084: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0085: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0086: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0087: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0088: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0089: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0090: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0091: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0092: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0093: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0094: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0095: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0096: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0097: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0098: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0099: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0100: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0101: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0102: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0103: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0104: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0105: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0106: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0107: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0108: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0109: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0110: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0111: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0112: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0113: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0114: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0115: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0116: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0117: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0118: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0119: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0120: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0121: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0122: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0123: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0124: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0125: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0126: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0127: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0128: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0129: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0130: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0131: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0132: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0133: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0134: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0135: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0136: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0137: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0138: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0139: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0140: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0141: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0142: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0143: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0144: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0145: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0146: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0147: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0148: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0149: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0150: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0151: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0152: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0153: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0154: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0155: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0156: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0157: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0158: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0159: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0160: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0161: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0162: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0163: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0164: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0165: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0166: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0167: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0168: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0169: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0170: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0171: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0172: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0173: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0174: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0175: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0176: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0177: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0178: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0179: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0180: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0181: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0182: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0183: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0184: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0185: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0186: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0187: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0188: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0189: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0190: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0191: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0192: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0193: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0194: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0195: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0196: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0197: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0198: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0199: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0200: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0201: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0202: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0203: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0204: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0205: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0206: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0207: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0208: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0209: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0210: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0211: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0212: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0213: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0214: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0215: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0216: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0217: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0218: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0219: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0220: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0221: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0222: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0223: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0224: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0225: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0226: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0227: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0228: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0229: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0230: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0231: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0232: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0233: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0234: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0235: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0236: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0237: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0238: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0239: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0240: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0241: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0242: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0243: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0244: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0245: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0246: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0247: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0248: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0249: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0250: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0251: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0252: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0253: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0254: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0255: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0256: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0257: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0258: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0259: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0260: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0261: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0262: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0263: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0264: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0265: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0266: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0267: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0268: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0269: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0270: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0271: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0272: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0273: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0274: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0275: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0276: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0277: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0278: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0279: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0280: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0281: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0282: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0283: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0284: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0285: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0286: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0287: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0288: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0289: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0290: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0291: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0292: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0293: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0294: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0295: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0296: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0297: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0298: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0299: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0300: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0301: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0302: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0303: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0304: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0305: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0306: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0307: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0308: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0309: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0310: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0311: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0312: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0313: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0314: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0315: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0316: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0317: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0318: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0319: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0320: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0321: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0322: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0323: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0324: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0325: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0326: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0327: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0328: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0329: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0330: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0331: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0332: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0333: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0334: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0335: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0336: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0337: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0338: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0339: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0340: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0341: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0342: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0343: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0344: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0345: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0346: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0347: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0348: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0349: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0350: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0351: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0352: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0353: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0354: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0355: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0356: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0357: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0358: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0359: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0360: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0361: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0362: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0363: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0364: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0365: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0366: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0367: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0368: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0369: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0370: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0371: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0372: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0373: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0374: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0375: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0376: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0377: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0378: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0379: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0380: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0381: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0382: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0383: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0384: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0385: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0386: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0387: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0388: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0389: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0390: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0391: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0392: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0393: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0394: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0395: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0396: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0397: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0398: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0399: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0400: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0401: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0402: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0403: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0404: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0405: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0406: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0407: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0408: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0409: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0410: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0411: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0412: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0413: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0414: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0415: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0416: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0417: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0418: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0419: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0420: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0421: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0422: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0423: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0424: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0425: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0426: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0427: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0428: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0429: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0430: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0431: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0432: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0433: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0434: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0435: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0436: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0437: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0438: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0439: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0440: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0441: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0442: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0443: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0444: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0445: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0446: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0447: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0448: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0449: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0450: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0451: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0452: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0453: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0454: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0455: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0456: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0457: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0458: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0459: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0460: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0461: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0462: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0463: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0464: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0465: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0466: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0467: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0468: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0469: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0470: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0471: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0472: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0473: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0474: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0475: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0476: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0477: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0478: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0479: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0480: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0481: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0482: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0483: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0484: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0485: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0486: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0487: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0488: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0489: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0490: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0491: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0492: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0493: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0494: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0495: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0496: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0497: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0498: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0499: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0500: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0501: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0502: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0503: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0504: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0505: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0506: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0507: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0508: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0509: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0510: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0511: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0512: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0513: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0514: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0515: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0516: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0517: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0518: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0519: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0520: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0521: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0522: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0523: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0524: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0525: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0526: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0527: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0528: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0529: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0530: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0531: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0532: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0533: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0534: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0535: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0536: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0537: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0538: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0539: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0540: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0541: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0542: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0543: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0544: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0545: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0546: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0547: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0548: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0549: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0550: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0551: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0552: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0553: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0554: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0555: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0556: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0557: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0558: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0559: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0560: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0561: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0562: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0563: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0564: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0565: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0566: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0567: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0568: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0569: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0570: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0571: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0572: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0573: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0574: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0575: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0576: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0577: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0578: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0579: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0580: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0581: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0582: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0583: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0584: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0585: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0586: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0587: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0588: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0589: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0590: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0591: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0592: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0593: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0594: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0595: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0596: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0597: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0598: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0599: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0600: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0601: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0602: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0603: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0604: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0605: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0606: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0607: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0608: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0609: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0610: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0611: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0612: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0613: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0614: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0615: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0616: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0617: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0618: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0619: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0620: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0621: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0622: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0623: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0624: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0625: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0626: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0627: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0628: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0629: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0630: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0631: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0632: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0633: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0634: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0635: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0636: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0637: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0638: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0639: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0640: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0641: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0642: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0643: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0644: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0645: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0646: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0647: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0648: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0649: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0650: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0651: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0652: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0653: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0654: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0655: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0656: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0657: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0658: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0659: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0660: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0661: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0662: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0663: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0664: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0665: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0666: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0667: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0668: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0669: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0670: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0671: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0672: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0673: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0674: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0675: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0676: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0677: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0678: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0679: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0680: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0681: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0682: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0683: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0684: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0685: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0686: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0687: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0688: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0689: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0690: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0691: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0692: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0693: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0694: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0695: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0696: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0697: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0698: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0699: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0700: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0701: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0702: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0703: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0704: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0705: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0706: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0707: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0708: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0709: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0710: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0711: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0712: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0713: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0714: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0715: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0716: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0717: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0718: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0719: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0720: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0721: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0722: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0723: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0724: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0725: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0726: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0727: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0728: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0729: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0730: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0731: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0732: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0733: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0734: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0735: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0736: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0737: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0738: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0739: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0740: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0741: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0742: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0743: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0744: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0745: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0746: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0747: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0748: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0749: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0750: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0751: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0752: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0753: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0754: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0755: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0756: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0757: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0758: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0759: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0760: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0761: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0762: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0763: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0764: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0765: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0766: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0767: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0768: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0769: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0770: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0771: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0772: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0773: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0774: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0775: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0776: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0777: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0778: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0779: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0780: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0781: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0782: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0783: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0784: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0785: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0786: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0787: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0788: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0789: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0790: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0791: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0792: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0793: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0794: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0795: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0796: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0797: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0798: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0799: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0800: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0801: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0802: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0803: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0804: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0805: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0806: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0807: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0808: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0809: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0810: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0811: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0812: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0813: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0814: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0815: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0816: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0817: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0818: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0819: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0820: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0821: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0822: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0823: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0824: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0825: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0826: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0827: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0828: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0829: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0830: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0831: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0832: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0833: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0834: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0835: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0836: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0837: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0838: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0839: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0840: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0841: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0842: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0843: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0844: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0845: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0846: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0847: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0848: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0849: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0850: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0851: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0852: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0853: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0854: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0855: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0856: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0857: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0858: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0859: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0860: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0861: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0862: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0863: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0864: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0865: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0866: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0867: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0868: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0869: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0870: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0871: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0872: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0873: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0874: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0875: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0876: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0877: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0878: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0879: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0880: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0881: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0882: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0883: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0884: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0885: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0886: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0887: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0888: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0889: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0890: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0891: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0892: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0893: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0894: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0895: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0896: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0897: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0898: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0899: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0900: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0901: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0902: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0903: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0904: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0905: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0906: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0907: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0908: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0909: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0910: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0911: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0912: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0913: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0914: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0915: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0916: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0917: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0918: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0919: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0920: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0921: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0922: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0923: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0924: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0925: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0926: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0927: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0928: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0929: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0930: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0931: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0932: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0933: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0934: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0935: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0936: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0937: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0938: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0939: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0940: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0941: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0942: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0943: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0944: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0945: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0946: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0947: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0948: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0949: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0950: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0951: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0952: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0953: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0954: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0955: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0956: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0957: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0958: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0959: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0960: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0961: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0962: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0963: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0964: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0965: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0966: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0967: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0968: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0969: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0970: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0971: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0972: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0973: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0974: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0975: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0976: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0977: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0978: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0979: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0980: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0981: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0982: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0983: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0984: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0985: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0986: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0987: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0988: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0989: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0990: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0991: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0992: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0993: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0994: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0995: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0996: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0997: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0998: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_0999: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1000: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1001: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1002: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1003: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1004: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1005: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1006: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1007: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1008: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1009: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1010: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1011: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1012: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1013: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1014: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1015: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1016: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1017: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1018: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1019: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1020: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1021: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1022: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1023: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1024: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1025: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1026: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1027: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1028: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1029: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1030: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1031: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1032: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1033: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1034: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1035: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1036: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1037: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1038: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1039: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1040: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1041: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1042: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1043: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1044: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1045: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1046: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1047: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1048: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1049: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1050: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1051: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1052: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1053: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1054: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1055: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1056: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1057: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1058: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1059: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1060: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1061: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1062: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1063: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1064: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1065: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1066: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1067: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1068: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1069: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1070: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1071: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1072: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1073: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1074: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1075: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1076: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1077: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1078: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1079: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1080: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1081: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1082: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1083: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1084: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1085: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1086: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1087: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1088: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1089: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1090: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1091: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1092: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1093: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1094: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1095: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1096: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1097: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1098: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1099: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1100: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1101: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1102: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1103: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1104: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1105: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1106: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1107: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1108: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1109: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1110: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1111: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1112: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1113: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1114: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1115: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1116: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1117: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1118: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1119: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1120: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1121: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1122: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1123: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1124: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1125: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1126: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1127: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1128: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1129: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1130: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1131: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1132: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1133: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1134: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1135: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1136: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1137: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1138: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1139: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1140: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1141: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1142: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1143: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1144: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1145: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1146: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1147: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1148: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1149: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1150: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1151: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1152: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1153: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1154: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1155: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1156: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1157: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1158: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1159: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1160: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1161: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1162: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1163: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1164: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1165: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1166: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1167: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1168: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1169: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1170: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1171: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1172: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1173: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1174: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1175: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1176: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1177: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1178: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1179: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1180: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1181: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1182: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1183: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1184: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1185: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1186: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1187: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1188: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1189: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1190: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1191: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1192: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1193: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1194: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1195: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1196: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1197: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1198: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1199: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1200: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1201: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1202: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1203: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1204: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1205: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1206: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1207: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1208: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1209: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1210: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1211: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1212: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1213: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1214: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1215: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1216: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1217: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1218: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1219: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1220: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1221: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1222: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1223: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1224: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1225: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1226: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1227: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1228: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1229: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1230: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1231: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1232: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1233: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1234: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1235: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1236: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1237: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1238: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1239: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1240: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1241: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1242: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1243: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1244: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1245: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1246: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1247: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1248: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1249: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1250: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1251: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1252: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1253: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1254: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1255: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1256: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1257: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1258: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1259: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1260: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1261: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1262: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1263: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1264: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1265: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1266: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1267: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1268: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1269: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1270: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1271: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1272: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1273: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1274: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1275: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1276: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1277: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1278: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1279: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1280: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1281: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1282: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1283: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1284: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1285: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1286: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1287: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1288: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1289: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1290: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1291: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1292: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1293: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1294: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1295: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1296: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1297: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1298: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1299: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1300: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1301: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1302: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1303: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1304: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1305: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1306: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1307: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1308: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1309: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1310: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1311: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1312: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1313: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1314: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1315: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1316: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1317: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1318: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1319: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1320: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1321: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1322: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1323: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1324: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1325: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1326: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1327: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1328: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1329: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1330: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1331: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1332: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1333: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1334: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1335: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1336: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1337: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1338: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1339: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1340: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1341: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1342: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1343: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1344: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1345: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1346: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1347: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1348: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1349: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1350: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1351: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1352: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1353: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1354: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1355: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1356: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1357: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1358: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1359: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1360: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1361: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1362: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1363: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1364: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1365: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1366: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1367: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1368: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1369: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1370: ZONE=ARKHAM_SECTOR_2 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1371: ZONE=ARKHAM_SECTOR_3 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1372: ZONE=ARKHAM_SECTOR_4 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1373: ZONE=ARKHAM_SECTOR_5 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1374: ZONE=ARKHAM_SECTOR_0 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
# GOTHAM_GRID_TABLE_1375: ZONE=ARKHAM_SECTOR_1 | UDP_PORT=49152 | TELEMETRY_SYNC=READY
