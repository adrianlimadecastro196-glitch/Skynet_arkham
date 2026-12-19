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
import urllib.request
import urllib.error
from collections import deque
from datetime import datetime, timezone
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
        if math.isnan(val) or math.isinf(val):
            val = float(default)
    except Exception:
        val = float(default)
    if min_val is not None and val < min_val:
        val = min_val
    if max_val is not None and val > max_val:
        val = max_val
    return val


# ==============================================================================
# SKYNET_ARKHAM // v3.5 AUTONOMOUS INFINITE
# HUD TATICO + MOTOR DE CONSELHOS INFINITOS + GATILHOS XBOX + OPENXBL + UDP/JSON
# ==============================================================================
LOCAL_IP = (os.environ.get("SKYNET_LOCAL_IP", "192.168.0.10") or "192.168.0.10").strip()
TARGET_HOST = (os.environ.get("ARKHAM_TARGET_HOST", "127.0.0.1") or "127.0.0.1").strip()
TARGET_PORT = _env_int("ARKHAM_TARGET_PORT", 49152, 1, 65535)
ENABLE_UDP_DISPATCH = (os.environ.get("ENABLE_UDP_DISPATCH", "0") or "0").strip() == "1"
UDP_SCHEMA_VERSION = "skynet.arkham.udp.v3.5"
ENABLE_UDP_RX = (os.environ.get("ENABLE_UDP_RX", "1") or "1").strip() == "1"
UDP_RX_HOST = (os.environ.get("ARKHAM_UDP_RX_HOST", "0.0.0.0") or "0.0.0.0").strip()
UDP_RX_PORT = _env_int("ARKHAM_UDP_RX_PORT", TARGET_PORT, 1, 65535)
UDP_RX_MAX_BUFFER = _env_int("ARKHAM_UDP_RX_MAX_BUFFER", 300, 10, 5000)
GAME_PROCESS_NAMES = ["BatmanAK.exe", "BatmanArkhamKnight.exe", "ArkhamKnight"]

GEMINI_API_KEY = (os.environ.get("GEMINI_API_KEY", "") or "").strip()
GEMINI_MODEL = (os.environ.get("GEMINI_MODEL", "gemini-2.5-flash") or "gemini-2.5-flash").strip()
ENABLE_LLM_ADVICE = (os.environ.get("SKYNET_ENABLE_LLM_ADVICE", "1") or "1").strip() == "1"

# Integracao opcional Xbox Live (OpenXBL API)
OPENXBL_API_KEY = (os.environ.get("OPENXBL_API_KEY", "") or "").strip()
OPENXBL_BASE_URL = (os.environ.get("OPENXBL_BASE_URL", "https://xbl.io/api/v2") or "https://xbl.io/api/v2").strip()

# Ritmo forcado de logs: burst inicial nos primeiros segundos + tick de 1 em 1 segundo
LOG_BURST_COUNT = _env_int("SKYNET_LOG_BURST_COUNT", 6, 1, 25)
LOG_TICK_INTERVAL_SEC = _env_float("SKYNET_LOG_TICK_INTERVAL_SEC", 1.0, 0.25, 10.0)
LOG_FORCE_STREAM = (os.environ.get("SKYNET_FORCE_LOG_STREAM", "1") or "1").strip() == "1"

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

CONSELHOS = [
    ("Recuar imediatamente da linha de fogo do Batmovel e reagrupar no tunel leste.", "RECUO TATICO"),
    ("Flanquear a posicao do Batman pelos dutos superiores com esquadrao de sniper.", "EMBOSCADA"),
    ("Ativar bloqueadores de sinal de radio para impedir hackeamento do Disruptor.", "CONTRA-MEDIDA"),
    ("Deslocar dois tanques Cobra para o cruzamento de Miagani Island.", "REFORCO BLINDADO"),
    ("Concentrar disparos de supressao no ponto fraco lateral do tanque de combate.", "FOGO PESADO"),
    ("Evacuar o posto de controle da Founders' Island antes da detonacao do perimetro.", "EVACUACAO"),
    ("Enviar drone de reconhecimento aereo para rastrear o padrao de voo da capa.", "VIGILANCIA"),
    ("Redirecionar tropas blindadas para proteger o gerador de energia principal.", "DEFESA"),
    ("Ordenar que os medicos de combate recuem sob cobertura de fumaca.", "SUPORTE"),
    ("Bloquear as saidas da garagem subterranea com minas de proximidade.", "ARMADILHA"),
]

# ==============================================================================
# BANCO COMBINATORIO DE CONSELHOS INFINITOS & INFINITAMENTE DIFERENTES
# ==============================================================================
INF_VERBOS = [
    "Reposicionar", "Redirecionar", "Deslocar", "Concentrar", "Isolar",
    "Interceptar", "Bloquear", "Saturar", "Acionar", "Reorganizar",
    "Flanquear", "Neutralizar", "Escalonar", "Evacuar", "Fortificar",
    "Sincronizar", "Alternar", "Inverter", "Recuar", "Avancar",
    "Estabilizar", "Monitorar", "Blindar", "Despistar", "Contornar",
    "Fragmentar", "Agrupar", "Cercar", "Pressionar", "Conter",
    "Reforcar", "Drenar", "Bloquear via radio", "Anular", "Desativar",
    "Estreitar", "Ampliar", "Recalibrar", "Simular fuga com", "Cobrir",
]

INF_ALVOS_UNIDADE = [
    "a linha de tanques Cobra", "os drones Diamondback em altitude",
    "o esquadrao Sniper Alfa nos telhados", "a tropa de choque Delta",
    "o apoio aereo Viper-1", "a equipe de guerra eletronica",
    "os medicos de combate na retaguarda", "as torres de vigilancia automaticas",
    "os blindados leves Rattler", "o pelotao de contencao pesada",
    "as unidades de reconhecimento noturno", "o nucleo de comando movel",
    "a reserva blindada do setor sul", "os sentinelas de perimetro externo",
    "as patrulhas de interceptacao rapida", "o comboio de suprimentos taticos",
]

INF_MANOBRAS = [
    "sob cortina de fumaca densa", "em formacao triangular assimetrica",
    "mantendo distancia de seguranca do gancho", "com varredura termica em 360 graus",
    "usando cobertura de concreto reforcado", "em silencio absoluto de radio",
    "com saltos de frequencia a cada 4 segundos", "cruzando campos de fogo alternados",
    "evitando gárgulas e pontos cegos elevados", "com minas de proximidade na retaguarda",
    "dividindo a pressao em dois vetores", "priorizando visao clara para as pistas",
    "mantendo flancos livres para recuo imediato", "em modo defensivo escalonado",
    "com drones atuando como isca visual", "travando rotas de fuga subterraneas",
    "reduzindo exposicao a disparos de pulso", "sincronizando rajadas curtas de supressao",
]

INF_PONTOS_TATICA = [
    "no acesso norte da ponte", "no cruzamento central da avenida",
    "ao redor do gerador principal", "na entrada da garagem subterranea",
    "junto aos conteineres das docas", "no topo da estrutura industrial",
    "na rota de saida do perimetro", "no corredor elevado de manutencao",
    "nas proximidades do posto avancado", "no anel viario de contencao",
    "na zona de sombra sob o viaduto", "na plataforma de pouso auxiliar",
    "no bloqueio da rua lateral", "no eixo principal de aproximacao",
]

INF_OBJETIVOS = [
    "para quebrar o ritmo de emboscada do alvo.",
    "para impedir avanco rapido do Batmovel.",
    "para reduzir a eficiencia do Disruptor remoto.",
    "para forcar o alvo a expor o flanco.",
    "para preservar a integridade dos blindados.",
    "para ganhar janela de 12 segundos de reagrupamento.",
    "para negar cobertura vertical durante o confronto.",
    "para evitar baixas em cadeia no esquadrao.",
    "para manter controle total do perimetro critico.",
    "para reverter a pressao tatica no setor.",
    "para desorientar o modo detetive inimigo.",
    "para garantir evacuacao segura da retaguarda.",
    "para transformar o corredor em zona de atrito.",
    "para forcar uso antecipado de contramedidas.",
    "para estabilizar o comando sob interferencia.",
]

INF_CONTINGENCIAS = [
    "Se houver bloqueio de radio, operar por sinais visuais.",
    "Caso a pressao suba, acionar recuo escalonado de 30m.",
    "Se o alvo subir, concentrar feixes de luz na cota alta.",
    "Se um blindado cair, redistribuir escolta imediatamente.",
    "Sob falha de drone, assumir marcacao manual do setor.",
    "Se detectar fumaca inimiga, travar avanco e manter arco.",
    "Caso a vida da unidade caia abaixo de 35%, priorizar cobertura.",
    "Se perder contato visual, fechar todos os acessos baixos.",
    "Em caso de flanqueamento, inverter o eixo de fogo em 2s.",
    "Se a rota bloquear, desviar pelo tunel secundario.",
]

INF_CATEGORIAS = [
    "RECUO TATICO", "EMBOSCADA", "CONTRA-MEDIDA", "REFORCO BLINDADO",
    "FOGO PESADO", "EVACUACAO", "VIGILANCIA", "DEFESA", "SUPORTE", "ARMADILHA",
    "CONTENCAO DINAMICA", "GUERRA ELETRONICA", "MANOBRA DE FLANCO",
]

# Memoria anti-repeticao de hashes de conselhos gerados (sempre unicos)
INFINITE_SEEN_HASHES = set()
INFINITE_RECENT_QUEUE = deque(maxlen=4000)
INFINITE_GENERATED_COUNT = 0

MOTIVOS_ACEITO = [
    "Ordem executada pela milicia em 1.4s.",
    "Protocolo confirmado pelo Cavaleiro de Arkham.",
    "Esquadrao Alfa em movimentacao imediata.",
    "Acao validada pelo radar de Gotham.",
    "Telemetria confirma execucao da manobra.",
]

MOTIVOS_RECUSADO = [
    "Cavaleiro de Arkham ignorou: 'Eu cuido dele pessoalmente!'",
    "Ordem sobrescrita: Milicia manteve posicao ofensiva.",
    "Canal de comando saturado por interferencia do Batman.",
    "Recusa tatica: 'Nao vamos recuar agora!'",
    "Sinal interrompido por Disruptor do Batman.",
]

AMEACAS = [
    "BATMOVEL EM ALTA VELOCIDADE",
    "INVASAO FURTIVA (PREDATOR)",
    "COMBATE CORPO A CORPO",
    "ATAQUE AEREO COM GANCHO",
    "HACKEAMENTO DE DRONE",
    "DETONACAO DE PERIMETRO",
]
ACOES = ["RECUO", "FLANCO", "EMBOSCADA", "CONTRA-MEDIDA", "BLOQUEIO", "SUPORTE AEREO"]
AVALIACOES = [
    "ALTO RISCO DE DERROTA",
    "OPORTUNIDADE TATICA",
    "NECESSITA REFORCO",
    "INTERFERENCIA PROVAVEL",
    "ZONA CRITICA",
]

PLAYBOOKS_TATICA = [
    {"codigo": "PB-01", "nome": "Cortina de Fumaca", "alvo": "Predator", "prioridade": "ALTA", "cooldown_s": 18, "descricao": "Isolar linha de visao em corredores estreitos e elevar drones."},
    {"codigo": "PB-02", "nome": "Cinturao Blindado", "alvo": "Batmovel", "prioridade": "CRITICA", "cooldown_s": 25, "descricao": "Formar triangulo com tanques Cobra e bloquear saidas."},
    {"codigo": "PB-03", "nome": "Silencio de Frequencia", "alvo": "Disruptor", "prioridade": "MEDIA", "cooldown_s": 15, "descricao": "Alternar canais de comando para reduzir bloqueio remoto."},
    {"codigo": "PB-04", "nome": "Varredura de Telhados", "alvo": "Gancho", "prioridade": "ALTA", "cooldown_s": 20, "descricao": "Posicionar atiradores em cotas altas com cobertura mutua."},
    {"codigo": "PB-05", "nome": "Contencao de Tunel", "alvo": "Fuga", "prioridade": "CRITICA", "cooldown_s": 30, "descricao": "Fechar rotas subterraneas e redirecionar reforcos."},
    {"codigo": "PB-06", "nome": "Escolta Medica", "alvo": "Atrito", "prioridade": "MEDIA", "cooldown_s": 12, "descricao": "Manter unidades de suporte atras da linha de choque."},
]

DOCTRINAS_MILICIA = {
    "Bleake Island": ["Controle de docas", "Perimetro GCPD", "Emboscada em ponte"],
    "Miagani Island": ["Bloqueio de avenida", "Cobertura de torre", "Patrulha de drone"],
    "Founders' Island": ["Defesa de gerador", "Linha blindada", "Zona de exclusao"],
}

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
                    "codigo_protocolo": f"ARK-{idx_c:04d}-GTH",
                })
                idx_c += 1

lock = threading.RLock()
boot_time = time.time()
logs_buffer = []
log_counter = 0
udp_seq = 0
ultimo_conselho_idx = -1
MAX_LOGS_BUFFER = 300

stats = {
    "aceitos": 0,
    "recusados": 0,
    "total": 0,
    "taxa_obediencia": 0.0,
    "defcon": "ELEVADO",
    "cenarios_carregados": len(MATRIZ_CENARIOS),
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
    "last_payload": None,
    "last_updated": None,
}

udp_rx_state = {
    "enabled": ENABLE_UDP_RX,
    "listening": False,
    "bind_host": UDP_RX_HOST,
    "bind_port": UDP_RX_PORT,
    "packets_received": 0,
    "bytes_received": 0,
    "json_parsed": 0,
    "raw_packets": 0,
    "last_sender": None,
    "last_packet_hash": None,
    "last_packet_at": None,
    "last_error": None,
    "last_payload": None,
}
UDP_RX_BUFFER = []

xbox_state = {
    "configured": bool(OPENXBL_API_KEY),
    "last_gamertag": None,
    "last_presence": "DESCONECTADO",
    "last_title": None,
    "last_checked_utc": None,
    "last_error": None,
}

API_AUTH_TOKEN = (os.environ.get("SKYNET_API_TOKEN", "") or "").strip()
RATE_LIMIT_WINDOW_SEC = _env_float("SKYNET_RATE_WINDOW_SEC", 1.0, 0.1, 60.0)
RATE_LIMIT_MAX_REQ = _env_int("SKYNET_RATE_MAX_REQ", 60, 1, 10000)
_rate_buckets = {}

UDP_RETRY_QUEUE = []
UDP_RETRY_MAX = _env_int("SKYNET_UDP_RETRY_MAX", 120, 1, 5000)
TELEMETRY_JSONL_PATH = (os.environ.get("SKYNET_TELEMETRY_LOG", "skynet_telemetry.jsonl") or "skynet_telemetry.jsonl").strip()
TELEMETRY_MAX_BYTES = _env_int("SKYNET_TELEMETRY_MAX_BYTES", 5 * 1024 * 1024, 1024, 200 * 1024 * 1024)

CONSELHO_PERFIS = {
    0: {"playbook": "PB-02", "ameacas": ["BATMOVEL EM ALTA VELOCIDADE"], "unidades": ["Tanque Cobra #04", "Tanque Rattler #12"], "zonas": ["ALERTA_VERMELHO_COMBATE"], "acao": "RECUO"},
    1: {"playbook": "PB-04", "ameacas": ["INVASAO FURTIVA (PREDATOR)", "COMBATE CORPO A CORPO"], "unidades": ["Esquadrao Sniper Alfa", "Tropa de Choque Delta"], "zonas": ["SETOR_NOTURNO_FURTIVO"], "acao": "FLANCO"},
    2: {"playbook": "PB-03", "ameacas": ["HACKEAMENTO DE DRONE", "ATAQUE AEREO COM GANCHO"], "unidades": ["Unidade de Guerra Eletronica", "Drone Diamondback #07"], "zonas": ["SCAN_DETETIVE_RADAR"], "acao": "CONTRA-MEDIDA"},
    3: {"playbook": "PB-02", "ameacas": ["BATMOVEL EM ALTA VELOCIDADE", "DETONACAO DE PERIMETRO"], "unidades": ["Tanque Cobra #04", "Tanque Rattler #12"], "zonas": ["ALERTA_VERMELHO_COMBATE"], "acao": "SUPORTE AEREO"},
    4: {"playbook": "PB-02", "ameacas": ["BATMOVEL EM ALTA VELOCIDADE", "COMBATE CORPO A CORPO"], "unidades": ["Tanque Cobra #04", "Helicoptero de Ataque Viper-1"], "zonas": ["ALERTA_VERMELHO_COMBATE"], "acao": "EMBOSCADA"},
    5: {"playbook": "PB-05", "ameacas": ["DETONACAO DE PERIMETRO"], "unidades": ["Tropa de Choque Delta", "Medico de Combate #02"], "zonas": ["CENTRO_HUD"], "acao": "RECUO"},
    6: {"playbook": "PB-01", "ameacas": ["INVASAO FURTIVA (PREDATOR)", "ATAQUE AEREO COM GANCHO"], "unidades": ["Drone Diamondback #07", "Helicoptero de Ataque Viper-1"], "zonas": ["SETOR_NOTURNO_FURTIVO", "SCAN_DETETIVE_RADAR"], "acao": "FLANCO"},
    7: {"playbook": "PB-05", "ameacas": ["DETONACAO DE PERIMETRO", "HACKEAMENTO DE DRONE"], "unidades": ["Tanque Rattler #12", "Unidade de Guerra Eletronica"], "zonas": ["CENTRO_HUD"], "acao": "BLOQUEIO"},
    8: {"playbook": "PB-06", "ameacas": ["COMBATE CORPO A CORPO", "INVASAO FURTIVA (PREDATOR)"], "unidades": ["Medico de Combate #02", "Tropa de Choque Delta"], "zonas": ["SETOR_NOTURNO_FURTIVO"], "acao": "RECUO"},
    9: {"playbook": "PB-05", "ameacas": ["DETONACAO DE PERIMETRO", "BATMOVEL EM ALTA VELOCIDADE"], "unidades": ["Tropa de Choque Delta", "Tanque Cobra #04"], "zonas": ["CENTRO_HUD"], "acao": "BLOQUEIO"},
}

ADVISOR_STATS = {}
ADVISOR_COOLDOWN = {}
ADVISOR_TOTAL_DECISOES = 0
LAST_ADVISOR_TELEMETRY = {
    "motor": "INFINITE_CONTEXT_UCB1_LOCAL",
    "playbook": "PB-01",
    "score": 0.0,
    "raciocinio": "Aguardando ciclo.",
    "llm_ativo": False,
    "conselhos_unicos_gerados": 0,
}


def gerar_conselho_infinito_unico(ameaca, zona, setor, unidade, defcon, playbook, seed_extra=""):
    """
    Gera um conselho tatico garantidamente unico usando combinacao de
    verbos, alvos, manobras, pontos taticos, objetivos, contingencias e
    telemetria contextual. Verifica hash SHA-1 para evitar repeticoes.
    Espaco combinatorio > 250.000.000+ variacoes distintas.
    """
    global INFINITE_GENERATED_COUNT
    rng = random.Random()
    tentativas = 0
    while tentativas < 30:
        tentativas += 1
        seed_str = f"{time.time_ns()}-{INFINITE_GENERATED_COUNT}-{tentativas}-{ameaca}-{setor}-{unidade}-{defcon}-{seed_extra}"
        rng.seed(int(hashlib.sha256(seed_str.encode("utf-8")).hexdigest()[:16], 16))

        verbo = rng.choice(INF_VERBOS)
        alvo_u = rng.choice(INF_ALVOS_UNIDADE)
        manobra = rng.choice(INF_MANOBRAS)
        ponto = rng.choice(INF_PONTOS_TATICA)
        objetivo = rng.choice(INF_OBJETIVOS)
        contingencia = rng.choice(INF_CONTINGENCIAS)
        categoria = rng.choice(INF_CATEGORIAS)

        # Ajuste contextual pela ameaca / DEFCON
        prefixo_defcon = ""
        if defcon == "PROTOCOLO OMEGA":
            prefixo_defcon = "[OMEGA] "
        elif defcon == "CRITICO":
            prefixo_defcon = "[CRITICO] "

        texto = f"{prefixo_defcon}{verbo} {alvo_u} {ponto} ({setor.split(' - ')[0]}) {manobra} {objetivo} {contingencia}"
        h = hashlib.sha1(texto.encode("utf-8")).hexdigest()[:16]
        if h not in INFINITE_SEEN_HASHES:
            INFINITE_SEEN_HASHES.add(h)
            INFINITE_RECENT_QUEUE.append(h)
            if len(INFINITE_SEEN_HASHES) > 50000:
                INFINITE_SEEN_HASHES.clear()
                INFINITE_SEEN_HASHES.update(INFINITE_RECENT_QUEUE)
            INFINITE_GENERATED_COUNT += 1
            return texto, categoria, h

    # Fallback ultra-unico com carimbo temporal
    INFINITE_GENERATED_COUNT += 1
    carimbo = f"#{INFINITE_GENERATED_COUNT:06d}"
    texto = f"[{playbook}] Recalibrar {unidade} em {setor} contra {ameaca} ({zona}) — diretriz unica {carimbo}."
    h = hashlib.sha1(texto.encode("utf-8")).hexdigest()[:16]
    return texto, "DIRETRIZ AUTONOMA", h


def _refinar_conselho_gemini_se_configurado(conselho_base, categoria, setor, unidade, ameaca, zona, defcon, playbook):
    if not (ENABLE_LLM_ADVICE and GEMINI_API_KEY):
        return conselho_base, False
    try:
        prompt = (
            "Voce e o motor tatico autonomo da Skynet em Gotham (Batman: Arkham Knight). "
            "Reescreva em 1 frase curta, afiada, unica e em portugues sem acentos o conselho tatico abaixo "
            "para ficar ainda mais inteligente e especifico ao contexto.\n"
            f"Setor: {setor} | Unidade: {unidade} | Ameaca: {ameaca} | ZonaHUD: {zona} | "
            f"DEFCON: {defcon} | Playbook: {playbook} | Categoria: {categoria} | Base: {conselho_base}"
        )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.92, "maxOutputTokens": 110},
        }).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        cands = data.get("candidates") or []
        parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
        texto = (parts[0].get("text") or "").strip().splitlines()[0] if parts else ""
        texto = texto.strip('"').strip()
        if 15 <= len(texto) <= 220:
            return texto, True
    except Exception:
        pass
    return conselho_base, False


def escolher_conselho_inteligente(ameaca, zona, setor, unidade, defcon, ultimo_idx, force_infinite=True):
    global ADVISOR_TOTAL_DECISOES
    now = time.time()
    playbooks_map = {p["codigo"]: p for p in PLAYBOOKS_TATICA}
    melhor_idx = None
    melhor_score = -1e9
    melhor_meta = None

    ADVISOR_TOTAL_DECISOES += 1
    total_n = max(1, ADVISOR_TOTAL_DECISOES)

    for idx, (texto, categoria) in enumerate(CONSELHOS):
        perfil = CONSELHO_PERFIS.get(idx, {})
        pb_code = perfil.get("playbook", "PB-01")
        pb_info = playbooks_map.get(pb_code, {"cooldown_s": 15, "prioridade": "MEDIA"})

        score = 0.0
        razoes = []
        if ameaca in perfil.get("ameacas", []):
            score += 3.2
            razoes.append(f"ameaca={ameaca}")
        if unidade in perfil.get("unidades", []):
            score += 1.8
            razoes.append(f"unidade={unidade}")
        if zona in perfil.get("zonas", []):
            score += 1.2
            razoes.append(f"zona={zona}")
        if setor.split(" - ")[0] in texto:
            score += 1.0
            razoes.append("setor_alinhado")

        if defcon == "PROTOCOLO OMEGA" and categoria in ("RECUO TATICO", "EVACUACAO", "DEFESA"):
            score += 1.4
            razoes.append("defcon_omega")
        elif defcon == "CRITICO" and categoria in ("CONTRA-MEDIDA", "ARMADILHA", "FOGO PESADO"):
            score += 0.9
            razoes.append("defcon_critico")

        key = (ameaca, idx)
        st = ADVISOR_STATS.get(key)
        if st and st.get("n", 0) > 0:
            taxa = st.get("aceitos", 0) / st["n"]
            bonus_ucb = 0.85 * math.sqrt(math.log(total_n + 1.0) / st["n"])
            score += (taxa * 2.4) + bonus_ucb
            razoes.append(f"ucb={taxa:.2f}+{bonus_ucb:.2f}")
        else:
            score += 1.15
            razoes.append("exploracao_nova")

        if idx == ultimo_idx:
            score -= 4.5
        last_used = ADVISOR_COOLDOWN.get(idx, 0.0)
        elapsed = now - last_used
        cd = float(pb_info.get("cooldown_s", 15))
        if elapsed < cd:
            pen = (1.0 - (elapsed / max(1.0, cd))) * 2.2
            score -= pen
            razoes.append(f"cooldown-{pen:.1f}")

        score += random.uniform(-0.18, 0.18)
        if score > melhor_score:
            melhor_score = score
            melhor_idx = idx
            melhor_meta = {
                "playbook": pb_code,
                "acao_alvo": perfil.get("acao", "CONTRA-MEDIDA"),
                "raciocinio": "; ".join(razoes) if razoes else "balanceamento_padrao",
            }

    if melhor_idx is None:
        melhor_idx = 0
        melhor_meta = {"playbook": "PB-01", "acao_alvo": "RECUO", "raciocinio": "fallback"}

    ADVISOR_COOLDOWN[melhor_idx] = now

    if force_infinite:
        texto_base, categoria, inf_hash = gerar_conselho_infinito_unico(
            ameaca=ameaca,
            zona=zona,
            setor=setor,
            unidade=unidade,
            defcon=defcon,
            playbook=melhor_meta["playbook"],
            seed_extra=str(total_n),
        )
        razoes_extra = f"inf_hash={inf_hash}"
    else:
        texto_base, categoria = CONSELHOS[melhor_idx]
        inf_hash = None
        razoes_extra = "base_fixa"

    texto_final, usou_llm = _refinar_conselho_gemini_se_configurado(
        texto_base, categoria, setor, unidade, ameaca, zona, defcon, melhor_meta["playbook"]
    )
    motor = "GEMINI_INFINITE_UCB1" if usou_llm else "INFINITE_CONTEXT_UCB1_LOCAL"
    meta = {
        "motor": motor,
        "playbook": melhor_meta["playbook"],
        "acao_alvo": melhor_meta["acao_alvo"],
        "score": round(melhor_score, 3),
        "raciocinio": f"{melhor_meta['raciocinio']}; {razoes_extra}",
        "llm_ativo": usou_llm,
        "advice_hash": inf_hash,
        "conselhos_unicos_gerados": INFINITE_GENERATED_COUNT,
    }
    return melhor_idx, texto_final, categoria, meta


def registrar_feedback_conselho(ameaca, c_idx, aceito):
    key = (ameaca, c_idx)
    st = ADVISOR_STATS.setdefault(key, {"n": 0, "aceitos": 0, "recusados": 0})
    st["n"] += 1
    if aceito:
        st["aceitos"] += 1
    else:
        st["recusados"] += 1


def verificar_autorizacao_e_rate_limit(req):
    client_ip = (req.headers.get("X-Forwarded-For") or req.remote_addr or "local").split(",")[0].strip()
    now = time.time()
    if API_AUTH_TOKEN:
        header_token = (req.headers.get("X-Skynet-Token") or "").strip()
        bearer = req.headers.get("Authorization") or ""
        if bearer.startswith("Bearer "):
            header_token = header_token or bearer[7:].strip()
        if header_token != API_AUTH_TOKEN:
            return False, "Token de autenticacao invalido", 401
    with lock:
        bucket = [t for t in _rate_buckets.get(client_ip, []) if now - t <= RATE_LIMIT_WINDOW_SEC]
        if len(bucket) >= RATE_LIMIT_MAX_REQ:
            _rate_buckets[client_ip] = bucket
            return False, "Limite de requisicoes excedido", 429
        bucket.append(now)
        _rate_buckets[client_ip] = bucket
    return True, None, 200


def registrar_telemetria_jsonl(record):
    try:
        if os.path.exists(TELEMETRY_JSONL_PATH) and os.path.getsize(TELEMETRY_JSONL_PATH) > TELEMETRY_MAX_BYTES:
            rotated = TELEMETRY_JSONL_PATH + ".bak"
            if os.path.exists(rotated):
                try:
                    os.remove(rotated)
                except Exception:
                    pass
            try:
                os.replace(TELEMETRY_JSONL_PATH, rotated)
            except Exception:
                pass
        line = json.dumps(record, ensure_ascii=False, default=str)
        with open(TELEMETRY_JSONL_PATH, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except Exception:
        pass


def enfileirar_retry_udp(payload_dict, target_host, target_port, motivo):
    try:
        port = max(1, min(65535, int(target_port)))
    except Exception:
        port = TARGET_PORT
    with lock:
        UDP_RETRY_QUEUE.append({
            "enqueued_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "target_host": str(target_host or TARGET_HOST),
            "target_port": port,
            "motivo": str(motivo or "UDP_FALHA"),
            "payload": payload_dict,
        })
        if len(UDP_RETRY_QUEUE) > UDP_RETRY_MAX:
            del UDP_RETRY_QUEUE[0:len(UDP_RETRY_QUEUE) - UDP_RETRY_MAX]


def drenar_retry_udp(max_itens=25):
    try:
        limite = max(1, min(500, int(max_itens)))
    except Exception:
        limite = 25
    enviados = 0
    restantes = []
    with lock:
        lote = list(UDP_RETRY_QUEUE)
        UDP_RETRY_QUEUE.clear()
    for item in lote:
        if enviados >= limite:
            restantes.append(item)
            continue
        try:
            raw = json.dumps(item["payload"], ensure_ascii=False, default=str).encode("utf-8")
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(0.4)
                sock.sendto(raw, (item["target_host"], int(item["target_port"])))
            enviados += 1
        except Exception:
            restantes.append(item)
    with lock:
        UDP_RETRY_QUEUE[:0] = restantes
    return {"enviados": enviados, "pendentes": len(restantes)}


def consultar_xbox_openxbl():
    """Consulta opcional na API OpenXBL para puxar status geral da conta Xbox."""
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if not OPENXBL_API_KEY:
        with lock:
            xbox_state["configured"] = False
            xbox_state["last_checked_utc"] = now_iso
            xbox_state["last_error"] = "OPENXBL_API_KEY nao configurada nas variaveis de ambiente."
        return dict(xbox_state)
    try:
        url = f"{OPENXBL_BASE_URL.rstrip('/')}/account"
        req = urllib.request.Request(
            url,
            headers={"X-Authorization": OPENXBL_API_KEY, "Accept": "application/json"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        people = data.get("profileUsers") or []
        gamertag = None
        if people:
            settings = people[0].get("settings") or []
            for s in settings:
                if s.get("id") == "Gamertag":
                    gamertag = s.get("value")
        with lock:
            xbox_state["configured"] = True
            xbox_state["last_gamertag"] = gamertag or "Conta Xbox"
            xbox_state["last_presence"] = "ONLINE_API_OK"
            xbox_state["last_checked_utc"] = now_iso
            xbox_state["last_error"] = None
    except Exception as exc:
        with lock:
            xbox_state["configured"] = True
            xbox_state["last_presence"] = "ERRO_CONSULTA"
            xbox_state["last_checked_utc"] = now_iso
            xbox_state["last_error"] = str(exc)
    return dict(xbox_state)


def calcular_defcon():
    if stats["total"] < 5:
        return "ELEVADO"
    taxa = stats["taxa_obediencia"]
    if taxa < 40:
        return "PROTOCOLO OMEGA"
    if taxa < 60:
        return "CRITICO"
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
    if not isinstance(raw_bytes, (bytes, bytearray)) or len(raw_bytes) == 0:
        raw_bytes = b""
    digest = hashlib.sha256(raw_bytes).hexdigest()[:16]
    brightness = None
    width, height = 0, 0
    zone = "CENTRO_HUD"
    threat_hint = "COMBATE CORPO A CORPO"
    if HAS_PIL and len(raw_bytes) > 0:
        try:
            img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
            width, height = img.size
            r, g, b = ImageStat.Stat(img).mean
            brightness = round((0.299 * r + 0.587 * g + 0.114 * b), 1)
            if brightness < 35:
                zone = "SETOR_NOTURNO_FURTIVO"
                threat_hint = "INVASAO FURTIVA (PREDATOR)"
            elif r > g + 22 and r > b + 22:
                zone = "ALERTA_VERMELHO_COMBATE"
                threat_hint = "BATMOVEL EM ALTA VELOCIDADE"
            elif b > r + 18:
                zone = "SCAN_DETETIVE_RADAR"
                threat_hint = "HACKEAMENTO DE DRONE"
        except Exception:
            pass
    with lock:
        vision_state["mode"] = str(source_label or "UPLOAD_FRAME")
        vision_state["last_frame_hash"] = digest
        vision_state["last_frame_size"] = f"{width}x{height}" if width else f"{len(raw_bytes)}B"
        vision_state["last_brightness"] = brightness
        vision_state["last_dominant_zone"] = zone
        vision_state["last_threat_hint"] = threat_hint
        vision_state["frames_analyzed"] += 1
        vision_state["last_updated"] = datetime.now().strftime("%H:%M:%S")
    return {
        "hash": digest,
        "size": vision_state["last_frame_size"],
        "brightness": brightness,
        "zone": zone,
        "threat_hint": threat_hint,
    }


def capturar_tela_local_se_disponivel():
    if not HAS_MSS:
        return None
    try:
        with mss.mss() as sct:
            monitors = sct.monitors
            if len(monitors) < 2:
                return None
            shot = sct.grab(monitors[1])
            if HAS_PIL:
                img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX").resize((320, 180))
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=60)
                return buf.getvalue()
    except Exception:
        return None
    return None


def montar_payload_udp(
    event_id,
    protocolo,
    status,
    conselho,
    origem,
    setor="Bleake Island - Docas",
    unidade="Comando Central",
    confianca=0.85,
    target_host=None,
    target_port=None,
):
    global udp_seq
    host = str(target_host or TARGET_HOST)
    try:
        port = max(1, min(65535, int(target_port if target_port is not None else TARGET_PORT)))
    except Exception:
        port = TARGET_PORT
    try:
        conf_val = float(confianca)
        if math.isnan(conf_val) or math.isinf(conf_val):
            conf_val = 0.85
    except Exception:
        conf_val = 0.85
    with lock:
        udp_seq += 1
        seq = udp_seq
        vis_snapshot = {
            "mode": vision_state["mode"],
            "frame_index": vision_state["frames_analyzed"],
            "frame_hash": vision_state["last_frame_hash"],
            "dominant_zone": vision_state["last_dominant_zone"],
            "threat_hint": vision_state["last_threat_hint"],
        }
    return {
        "schema": UDP_SCHEMA_VERSION,
        "seq": seq,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": {
            "app": "SKYNET_ARKHAM",
            "version": "3.5-INFINITE",
            "host_ip": LOCAL_IP,
            "origin": str(origem),
        },
        "routing": {
            "target_host": host,
            "target_port": port,
            "transport": "UDP",
        },
        "tactical": {
            "id": event_id,
            "protocol": str(protocolo),
            "sector": str(setor),
            "unit": str(unidade),
            "advice": str(conselho),
            "status": str(status),
            "confidence": round(max(0.0, min(1.0, conf_val)), 2),
        },
        "vision": vis_snapshot,
    }


def despachar_pacote_tatico(payload_dict, force_udp=False, target_host=None, target_port=None):
    host = str(target_host or TARGET_HOST)
    try:
        port = max(1, min(65535, int(target_port if target_port is not None else TARGET_PORT)))
    except Exception:
        port = TARGET_PORT
    raw_json = json.dumps(payload_dict, ensure_ascii=False, default=str).encode("utf-8")
    pkt_hash = hashlib.sha1(raw_json).hexdigest()[:12]
    sent_udp = False
    error_msg = None
    if ENABLE_UDP_DISPATCH or force_udp:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(0.5)
                sock.sendto(raw_json, (host, port))
            sent_udp = True
        except Exception as exc:
            error_msg = str(exc)
    with lock:
        vision_state["packets_sent"] += 1
        vision_state["last_packet_hex"] = pkt_hash
        vision_state["last_payload"] = payload_dict
        vision_state["last_packet_ack"] = (
            f"UDP_OK->{host}:{port}" if sent_udp
            else ("UDP_ERR:" + error_msg if error_msg else "BUFFER_LOCAL_OK")
        )
    return {
        "hash": pkt_hash,
        "bytes": len(raw_json),
        "sent_udp": sent_udp,
        "target": f"{host}:{port}",
        "error": error_msg,
    }


def _inserir_log_seguro(nova_log):
    logs_buffer.insert(0, nova_log)
    if len(logs_buffer) > MAX_LOGS_BUFFER:
        del logs_buffer[MAX_LOGS_BUFFER:]


def emitir_uma_log_autonoma(origem_forca=None, persist_jsonl=False):
    global log_counter, ultimo_conselho_idx, LAST_ADVISOR_TELEMETRY
    with lock:
        log_counter += 1
        hint = vision_state.get("last_threat_hint")
        zona = vision_state.get("last_dominant_zone") or "CENTRO_HUD"
        if vision_state["frames_analyzed"] > 0 and hint in AMEACAS:
            candidatos = [c for c in MATRIZ_CENARIOS if c["ameaca"] == hint]
            modo_origem = origem_forca or vision_state["mode"]
        else:
            candidatos = [c for c in MATRIZ_CENARIOS if c["acao_recomendada"] in ("RECUO", "CONTRA-MEDIDA", "BLOQUEIO")]
            modo_origem = origem_forca or "SIMULADO_REMOTO"
        if not candidatos:
            candidatos = MATRIZ_CENARIOS
        setor = random.choice(SETORES_GOTHAM)
        setor_base = setor.split(" - ")[0]
        filtrados_setor = [c for c in candidatos if c["setor"] == setor_base] or candidatos
        cenario = max(filtrados_setor, key=lambda x: x["confianca_ia"])
        unidade = random.choice(UNIDADES_MILICIA)
        defcon_atual = stats["defcon"]
        c_idx, conselho, categoria, meta_ia = escolher_conselho_inteligente(
            ameaca=cenario["ameaca"],
            zona=zona,
            setor=setor,
            unidade=unidade,
            defcon=defcon_atual,
            ultimo_idx=ultimo_conselho_idx,
            force_infinite=True,
        )
        ultimo_conselho_idx = c_idx
        LAST_ADVISOR_TELEMETRY = meta_ia

        prob_aceite = 0.56 + (0.10 if cenario["ameaca"] in CONSELHO_PERFIS.get(c_idx, {}).get("ameacas", []) else -0.05)
        if defcon_atual == "PROTOCOLO OMEGA":
            prob_aceite -= 0.08
        prob_aceite = max(0.25, min(0.85, prob_aceite))
        aceito = random.random() < prob_aceite
        status = "ACEITO" if aceito else "RECUSADO"
        registrar_feedback_conselho(cenario["ameaca"], c_idx, aceito)
        if aceito:
            stats["aceitos"] += 1
            motivo = random.choice(MOTIVOS_ACEITO)
        else:
            stats["recusados"] += 1
            motivo = random.choice(MOTIVOS_RECUSADO)
        stats["total"] += 1
        stats["taxa_obediencia"] = round((stats["aceitos"] / max(1, stats["total"])) * 100, 1)
        stats["defcon"] = calcular_defcon()
        conf_ajustada = min(99, max(45, int(round((cenario["confianca_ia"] + meta_ia["score"] * 4.0)))))
        payload = montar_payload_udp(
            event_id=log_counter,
            protocolo=cenario["codigo_protocolo"],
            status=status,
            conselho=conselho,
            origem=modo_origem,
            setor=setor,
            unidade=unidade,
            confianca=conf_ajustada / 100.0,
        )
        pkt = despachar_pacote_tatico(payload)
        veredito_curto = (
            "IA DEU CONSELHO UNICO PRO ARKHAM — ACEITO"
            if aceito else "IA DEU CONSELHO UNICO PRO ARKHAM — RECUSADO"
        )
        nova_log = {
            "id": log_counter,
            "hora": datetime.now().strftime("%H:%M:%S"),
            "categoria": f"{categoria} [{meta_ia['playbook']}]",
            "veredito": veredito_curto,
            "conselho": conselho,
            "status": status,
            "motivo": f"{motivo} ({meta_ia['motor']} | UNICOS={meta_ia['conselhos_unicos_gerados']})",
            "setor": setor,
            "unidade": unidade,
            "protocolo": cenario["codigo_protocolo"],
            "confianca": f"{conf_ajustada}%",
            "ip_alvo": LOCAL_IP,
            "latencia": f"{random.randint(12, 46)}ms",
            "origem": modo_origem,
            "pacote": pkt["hash"],
            "visao_tela": f"{modo_origem} | FRAME #{vision_state['frames_analyzed']} | {random.randint(54, 60)} FPS",
        }
        _inserir_log_seguro(nova_log)
        if not pkt["sent_udp"] and ENABLE_UDP_DISPATCH:
            enfileirar_retry_udp(payload, TARGET_HOST, TARGET_PORT, pkt.get("error") or "UDP_FALHA")
        if persist_jsonl:
            registrar_telemetria_jsonl({"event": "auto_log", "log": nova_log, "payload": payload, "advisor": meta_ia})
        return nova_log


def semear_logs_imediatos(quantidade=None):
    qtd = LOG_BURST_COUNT if quantidade is None else max(1, min(30, int(quantidade)))
    with lock:
        if len(logs_buffer) >= qtd:
            return
        faltam = qtd - len(logs_buffer)
        for _ in range(faltam):
            emitir_uma_log_autonoma(origem_forca="BURST_INICIAL", persist_jsonl=False)


def gerar_log_autonoma_v3():
    ciclos = 0
    semear_logs_imediatos(LOG_BURST_COUNT)
    while True:
        try:
            time.sleep(LOG_TICK_INTERVAL_SEC)
            ciclos += 1
            detected, proc_name = detectar_processo_jogo()
            local_frame = capturar_tela_local_se_disponivel()
            if local_frame:
                analisar_imagem_bytes(local_frame, source_label="CAPTURA_LOCAL")
            with lock:
                vision_state["game_detected"] = detected
                vision_state["detected_process"] = proc_name
            emitir_uma_log_autonoma(persist_jsonl=True)
            if ciclos % 12 == 0 and UDP_RETRY_QUEUE:
                drenar_retry_udp(max_itens=15)
        except Exception:
            time.sleep(1.0)


def processar_pacote_udp_recebido(data_bytes, addr, source_mode="UDP_RX_THREAD"):
    if not isinstance(data_bytes, (bytes, bytearray)):
        data_bytes = bytes(data_bytes or b"")
    raw_bytes = bytes(data_bytes)
    sender_ip = str(addr[0]) if addr else "0.0.0.0"
    sender_port = int(addr[1]) if addr and len(addr) > 1 else 0
    sender_str = f"{sender_ip}:{sender_port}"
    pkt_hash = hashlib.sha1(raw_bytes).hexdigest()[:12]
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    now_hms = datetime.now().strftime("%H:%M:%S")
    raw_text = raw_bytes.decode("utf-8", errors="replace")

    parsed = None
    is_json = False
    try:
        parsed = json.loads(raw_text)
        is_json = isinstance(parsed, dict)
    except Exception:
        parsed = None
        is_json = False

    tactical = parsed.get("tactical") if isinstance(parsed, dict) and isinstance(parsed.get("tactical"), dict) else {}
    vision_pkt = parsed.get("vision") if isinstance(parsed, dict) and isinstance(parsed.get("vision"), dict) else {}
    protocolo = str(tactical.get("protocol") or (parsed.get("protocol") if isinstance(parsed, dict) else None) or "UDP-RX")
    setor = str(tactical.get("sector") or "Bleake Island - Docas")
    unidade = str(tactical.get("unit") or "RX-Gateway")
    conselho = str(tactical.get("advice") or (raw_text[:240] if not is_json else "Pacote UDP JSON recebido."))
    status = str(tactical.get("status") or "RECEBIDO").upper()
    if status not in ("ACEITO", "RECUSADO", "RECEBIDO"):
        status = "RECEBIDO"

    record = {
        "seq_rx": None,
        "received_at_utc": now_iso,
        "hora": now_hms,
        "sender": sender_str,
        "bytes": len(raw_bytes),
        "hash": pkt_hash,
        "is_json": is_json,
        "schema": parsed.get("schema") if isinstance(parsed, dict) else "raw.bytes",
        "protocol": protocolo,
        "sector": setor,
        "unit": unidade,
        "advice": conselho,
        "status": status,
        "payload": parsed if is_json else {"raw_preview": raw_text[:1000]},
    }

    global log_counter
    with lock:
        udp_rx_state["packets_received"] += 1
        udp_rx_state["bytes_received"] += len(raw_bytes)
        if is_json:
            udp_rx_state["json_parsed"] += 1
        else:
            udp_rx_state["raw_packets"] += 1
        record["seq_rx"] = udp_rx_state["packets_received"]
        udp_rx_state["last_sender"] = sender_str
        udp_rx_state["last_packet_hash"] = pkt_hash
        udp_rx_state["last_packet_at"] = now_iso
        udp_rx_state["last_error"] = None
        udp_rx_state["last_payload"] = record["payload"]

        UDP_RX_BUFFER.insert(0, record)
        if len(UDP_RX_BUFFER) > UDP_RX_MAX_BUFFER:
            del UDP_RX_BUFFER[UDP_RX_MAX_BUFFER:]

        if is_json and isinstance(vision_pkt, dict) and vision_pkt.get("threat_hint"):
            vision_state["last_threat_hint"] = str(vision_pkt.get("threat_hint"))
        if is_json and isinstance(vision_pkt, dict) and vision_pkt.get("dominant_zone"):
            vision_state["last_dominant_zone"] = str(vision_pkt.get("dominant_zone"))

        if status in ("ACEITO", "RECUSADO"):
            log_counter += 1
            stats["total"] += 1
            if status == "ACEITO":
                stats["aceitos"] += 1
            else:
                stats["recusados"] += 1
            stats["taxa_obediencia"] = round((stats["aceitos"] / max(1, stats["total"])) * 100, 1)
            stats["defcon"] = calcular_defcon()
            nova_log = {
                "id": log_counter,
                "hora": now_hms,
                "categoria": f"{source_mode} [UDP-RX]",
                "veredito": (
                    "IA DEU CONSELHO UNICO PRO ARKHAM — ACEITO"
                    if status == "ACEITO" else "IA DEU CONSELHO UNICO PRO ARKHAM — RECUSADO"
                ),
                "conselho": conselho,
                "status": status,
                "motivo": f"Recebido via UDP de {sender_str} ({len(raw_bytes)}B).",
                "setor": setor,
                "unidade": unidade,
                "protocolo": protocolo,
                "confianca": "100%",
                "ip_alvo": sender_ip,
                "latencia": "udp-rx",
                "origem": source_mode,
                "pacote": pkt_hash,
                "visao_tela": f"{source_mode} | RX #{record['seq_rx']}",
            }
            _inserir_log_seguro(nova_log)

    registrar_telemetria_jsonl({"event": "udp_rx", "mode": source_mode, "record": record})
    return record


_udp_rx_started = False
_udp_rx_lock = threading.Lock()


def _loop_receptor_udp_background(bind_host, port):
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((bind_host, int(port)))
        sock.settimeout(1.0)
        with lock:
            udp_rx_state["listening"] = True
            udp_rx_state["bind_host"] = bind_host
            udp_rx_state["bind_port"] = int(port)
            udp_rx_state["last_error"] = None
        while True:
            try:
                data, addr = sock.recvfrom(65535)
                if data:
                    processar_pacote_udp_recebido(data, addr, source_mode="UDP_RX_THREAD")
            except socket.timeout:
                continue
            except Exception as exc:
                with lock:
                    udp_rx_state["last_error"] = str(exc)
                time.sleep(0.25)
    except Exception as exc:
        with lock:
            udp_rx_state["listening"] = False
            udp_rx_state["last_error"] = str(exc)
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def iniciar_receptor_udp_background_se_necessario():
    global _udp_rx_started
    if not ENABLE_UDP_RX or "--listen" in sys.argv:
        return
    with _udp_rx_lock:
        if not _udp_rx_started:
            threading.Thread(
                target=_loop_receptor_udp_background,
                args=(UDP_RX_HOST, UDP_RX_PORT),
                daemon=True,
                name="skynet-udp-rx",
            ).start()
            _udp_rx_started = True


_bg_started = False
_bg_lock = threading.Lock()


def iniciar_thread_autonoma_se_necessario():
    global _bg_started
    if "--listen" in sys.argv:
        return
    with _bg_lock:
        if not _bg_started:
            iniciar_receptor_udp_background_se_necessario()
            semear_logs_imediatos(LOG_BURST_COUNT)
            threading.Thread(target=gerar_log_autonoma_v3, daemon=True).start()
            _bg_started = True


iniciar_thread_autonoma_se_necessario()

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Skynet_arkham v3.5 // Autonoma Infinita + Gatilhos Xbox</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { background:#04060b; color:#c9d6e3; font-family:monospace; padding:10px; }
    .topbar { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; padding:8px 12px; margin-bottom:8px; background:#090f19; border:1px solid #1e3a5f; font-size:12px; }
    .badge { color:#00e676; font-weight:bold; }
    .triggers { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:8px; }
    .btn { background:#0d1a2d; color:#00d4ff; border:1px solid #1e4b7a; padding:7px 10px; font-family:monospace; font-size:11px; cursor:pointer; border-radius:4px; }
    .btn:active { background:#163052; }
    .btn.danger { color:#ff5252; border-color:#7a1e2e; }
    .btn.inf { color:#00e676; border-color:#1e7a48; }
    .terminal { background:#04060b; border:1px solid #1e3a5f; padding:10px; height:76vh; overflow-y:auto; scroll-behavior:smooth; }
    .log { border-left:3px solid #00d4ff; padding:6px 10px; margin-bottom:6px; background:#090f19; font-size:13px; line-height:1.4; animation: slideIn 0.25s ease-out; }
    .log.aceito { border-left-color:#00e676; }
    .log.recusado { border-left-color:#ff3d57; }
    .verdict { font-weight:bold; letter-spacing:0.4px; }
    .meta { color:#6e88a3; font-size:11px; }
    .err { color:#ff8a65; padding:8px; }
    @keyframes slideIn { from { opacity:0; transform:translateY(-6px); } to { opacity:1; transform:translateY(0); } }
  </style>
</head>
<body>
  <div class="topbar">
    <span>SKYNET_ARKHAM // v3.5 INFINITE</span>
    <span class="badge" id="status-stream">SYNC: 1.0s | TOTAL: 0 | UNICOS: 0</span>
  </div>
  <div class="triggers">
    <button class="btn danger" onclick="sendEvent('TANK_LOCK', 45, 5)">TANK_LOCK</button>
    <button class="btn" onclick="sendEvent('PREDATOR_DETECTED', 75, 4)">PREDATOR</button>
    <button class="btn" onclick="sendEvent('DRONE_HACKED', 60, 3)">DRONE_HACK</button>
    <button class="btn danger" onclick="sendEvent('MELEE_ENGAGE', 25, 8)">HP CRITICO</button>
    <button class="btn inf" onclick="burstInfinite()">+5 CONSELHOS UNICOS</button>
    <button class="btn" onclick="checkXbox()">STATUS XBOX</button>
    <button class="btn" onclick="runMacro('PREDATOR_COMBO')">MACRO PREDATOR</button>
    <button class="btn danger" onclick="runMacro('OMEGA_SURVIVAL')">MACRO OMEGA</button>
  </div>
  <div class="triggers" style="gap:6px; align-items:center;">
    <input id="live-cmd-input" type="text" placeholder="Falar/digitar situacao ao vivo (ex: cerco de tanques, furtivo)..." style="flex:1; min-width:200px; background:#090f19; color:#e2f1ff; border:1px solid #1e4b7a; padding:7px 10px; border-radius:4px; font-family:monospace; font-size:12px;" onkeydown="if(event.key==='Enter') sendLiveText()">
    <button class="btn inf" onclick="sendLiveText()">ENVIAR IA</button>
    <button class="btn" id="voice-btn" onclick="toggleVoice()">VOZ</button>
  </div>
  <div class="terminal" id="term"></div>
  <script>
    let lastTopId = 0;
    async function sendEvent(evType, hp, enemies) {
      try {
        await fetch("/api/game/telemetry", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ event_type: evType, hp_pct: hp, enemies_nearby: enemies, armor_pct: hp })
        });
        await tick();
      } catch (_) {}
    }
    async function burstInfinite() {
      try {
        await fetch("/api/advice/infinite?count=5");
        await tick();
      } catch (_) {}
    }
    async function checkXbox() {
      try {
        const r = await fetch("/api/xbox/status");
        const d = await r.json();
        alert("Xbox: " + (d.xbox.last_presence || "DESCONECTADO") + (d.xbox.last_error ? " | " + d.xbox.last_error : ""));
      } catch (_) {}
    }
    async function forceStep() {
      try {
        await fetch("/api/stream/step", { method: "POST" });
      } catch (_) {}
    }
    async function tick() {
      try {
        const r = await fetch("/api/logs?force=1");
        if (!r.ok) {
          document.getElementById("term").innerHTML = `<div class="err">HTTP ${r.status} ao consultar /api/logs</div>`;
          return;
        }
        const d = await r.json();
        const el = document.getElementById("term");
        const logs = d.logs || [];
        const st = d.stats || {};
        const adv = d.advisor || {};
        document.getElementById("status-stream").textContent =
          `SYNC: 1.0s | TOTAL: ${st.total || 0} | ACEITOS: ${st.aceitos || 0} | RECUSADOS: ${st.recusados || 0} | UNICOS: ${adv.conselhos_unicos_gerados || 0}`;
        if (!logs.length) {
          el.innerHTML = `<div class="meta">Forcando inicio imediato das logs...</div>`;
          await forceStep();
          return;
        }
        const newestId = logs[0].id || 0;
        el.innerHTML = logs.map(l => {
          const cls = l.status === "ACEITO" ? "aceito" : "recusado";
          const veredito = l.veredito || (l.status === "ACEITO"
            ? "IA DEU CONSELHO UNICO PRO ARKHAM — ACEITO"
            : "IA DEU CONSELHO UNICO PRO ARKHAM — RECUSADO");
          return `<div class="log ${cls}"><div class="verdict">[${l.hora}] #${l.id} ${veredito}</div><div>${l.conselho}</div><div class="meta">${l.setor} | ${l.unidade} | ${l.protocolo} | ${l.motivo}</div></div>`;
        }).join("");
        if (newestId !== lastTopId) {
          lastTopId = newestId;
          el.scrollTop = 0;
        }
      } catch (e) {
        document.getElementById("term").innerHTML = `<div class="err">Falha de rede ao consultar /api/logs</div>`;
      }
    }
    async function runMacro(macroKey) {
      try {
        await fetch("/api/live/command", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ macro: macroKey, channel: "MACRO_WEB" })
        });
        await tick();
      } catch (_) {}
    }
    async function sendLiveText() {
      const inp = document.getElementById("live-cmd-input");
      const txt = (inp && inp.value || "").trim();
      if (!txt) return;
      try {
        await fetch("/api/live/command", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: txt, channel: "TEXT_WEB" })
        });
        inp.value = "";
        await tick();
      } catch (_) {}
    }
    function toggleVoice() {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) { alert("Reconhecimento de voz indisponivel neste navegador."); return; }
      const rec = new SR();
      rec.lang = "pt-BR";
      rec.onresult = async (ev) => {
        const transcript = (ev.results && ev.results[0] && ev.results[0][0] && ev.results[0][0].transcript) || "";
        if (!transcript) return;
        await fetch("/api/live/command", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: transcript, channel: "VOICE_WEB" })
        });
        await tick();
      };
      rec.start();
    }
    tick();
    setInterval(async () => {
      await forceStep();
      await tick();
    }, 1000);
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    iniciar_thread_autonoma_se_necessario()
    semear_logs_imediatos(LOG_BURST_COUNT)
    return render_template_string(HTML_TEMPLATE)


@app.route("/api/advice/infinite", methods=["GET", "POST"])
def api_advice_infinite():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    try:
        count = int(request.args.get("count", 1))
    except Exception:
        count = 1
    count = max(1, min(20, count))
    gerados = []
    for _ in range(count):
        gerados.append(emitir_uma_log_autonoma(origem_forca="INFINITE_API", persist_jsonl=True))
    with lock:
        return jsonify({
            "ok": True,
            "count": len(gerados),
            "total_unicos_gerados": INFINITE_GENERATED_COUNT,
            "logs": gerados,
        })


@app.route("/api/xbox/status")
def api_xbox_status():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    xb = consultar_xbox_openxbl()
    return jsonify({"ok": True, "xbox": xb})


@app.route("/api/stream/step", methods=["POST"])
def api_stream_step():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    nova = emitir_uma_log_autonoma(origem_forca="FORCE_1S_TICK", persist_jsonl=False)
    with lock:
        return jsonify({"ok": True, "log": nova, "stats": dict(stats)})


@app.route("/api/logs")
def api_logs():
    iniciar_thread_autonoma_se_necessario()
    with lock:
        if not logs_buffer and LOG_FORCE_STREAM:
            semear_logs_imediatos(LOG_BURST_COUNT)
        return jsonify({
            "logs": list(logs_buffer),
            "stats": dict(stats),
            "vision": dict(vision_state),
            "advisor": dict(LAST_ADVISOR_TELEMETRY),
            "xbox": dict(xbox_state),
        })


@app.route("/api/vision/status")
def api_vision_status():
    with lock:
        return jsonify({
            "vision": dict(vision_state),
            "advisor": dict(LAST_ADVISOR_TELEMETRY),
            "udp_enabled": ENABLE_UDP_DISPATCH,
            "target": f"{TARGET_HOST}:{TARGET_PORT}",
            "schema": UDP_SCHEMA_VERSION,
            "has_pil": HAS_PIL,
            "has_mss": HAS_MSS,
        })


@app.route("/api/vision/frame", methods=["POST"])
def api_vision_frame():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    raw = None
    if "frame" in request.files:
        raw = request.files["frame"].read()
    elif request.is_json:
        b64 = ((request.get_json(silent=True) or {}).get("image_base64") or "").strip()
        if "," in b64:
            b64 = b64.split(",", 1)[1]
        if b64:
            try:
                raw = base64.b64decode(b64, validate=True)
            except Exception:
                return jsonify({"ok": False, "error": "Base64 invalido"}), 400
    if not raw:
        return jsonify({"ok": False, "error": "Nenhum frame enviado"}), 400
    info = analisar_imagem_bytes(raw, source_label="UPLOAD_FRAME")
    return jsonify({"ok": True, "analise": info})


@app.route("/api/dispatch", methods=["POST"])
def api_dispatch():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    data = request.get_json(silent=True) or {}
    conselho = str(data.get("conselho") or "Manter vigilancia no perimetro de Gotham.").strip()
    resposta = str(data.get("resposta") or "ACEITO").upper().strip()
    if resposta not in ("ACEITO", "RECUSADO"):
        resposta = "ACEITO"
    target_host = str(data.get("target_host") or TARGET_HOST).strip()
    try:
        target_port = max(1, min(65535, int(data.get("target_port") or TARGET_PORT)))
    except Exception:
        target_port = TARGET_PORT
    setor = str(data.get("setor") or "Bleake Island - Docas").strip()
    unidade = str(data.get("unidade") or "Comando Central").strip()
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
        stats["taxa_obediencia"] = round((stats["aceitos"] / max(1, stats["total"])) * 100, 1)
        stats["defcon"] = calcular_defcon()
        payload = montar_payload_udp(
            event_id=log_counter,
            protocolo="ARK-LIVE-CMD",
            status=resposta,
            conselho=conselho,
            origem="MANUAL_DESPACHO",
            setor=setor,
            unidade=unidade,
            confianca=1.0,
            target_host=target_host,
            target_port=target_port,
        )
        pkt = despachar_pacote_tatico(
            payload,
            force_udp=bool(data.get("force_udp", False)),
            target_host=target_host,
            target_port=target_port,
        )
        veredito_curto = (
            "IA DEU CONSELHO UNICO PRO ARKHAM — ACEITO"
            if resposta == "ACEITO" else "IA DEU CONSELHO UNICO PRO ARKHAM — RECUSADO"
        )
        nova_log = {
            "id": log_counter,
            "hora": datetime.now().strftime("%H:%M:%S"),
            "categoria": "DESPACHO DIRETO",
            "veredito": veredito_curto,
            "conselho": conselho,
            "status": resposta,
            "motivo": motivo,
            "setor": setor,
            "unidade": unidade,
            "protocolo": "ARK-LIVE-CMD",
            "confianca": "100%",
            "ip_alvo": LOCAL_IP,
            "latencia": "local",
            "origem": "MANUAL_DESPACHO",
            "pacote": pkt["hash"],
            "visao_tela": f"FRAME #{vision_state['frames_analyzed']} | {vision_state['mode']}",
        }
        _inserir_log_seguro(nova_log)
        registrar_telemetria_jsonl({"event": "manual_dispatch", "log": nova_log, "payload": payload})
    return jsonify({"ok": True, "pacote": pkt, "payload": payload, "log": nova_log, "stats": dict(stats)})


@app.route("/health")
def health():
    return jsonify({"status": "ok", "uptime_seconds": int(time.time() - boot_time), "unicos": INFINITE_GENERATED_COUNT})


def run_udp_listener(bind_host="0.0.0.0", port=49152, log_file=None):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((bind_host, int(port)))
        print(f"[UDP_LISTENER] Escutando em {bind_host}:{port} (Ctrl+C para sair)")
        while True:
            data, addr = sock.recvfrom(65535)
            ts = datetime.now().strftime("%H:%M:%S")
            raw_text = data.decode("utf-8", errors="replace")
            try:
                parsed = json.loads(raw_text)
                formatted = json.dumps(parsed, ensure_ascii=False, indent=2)
            except Exception:
                formatted = raw_text
            line = f"[{ts}] {addr[0]}:{addr[1]} ({len(data)}B)\n{formatted}"
            print(line)
            if log_file:
                try:
                    with open(log_file, "a", encoding="utf-8") as fh:
                        fh.write(line + "\n---\n")
                except Exception:
                    pass


def renderizar_metricas_prometheus():
    with lock:
        uptime = int(time.time() - boot_time)
        lines = [
            "# HELP skynet_arkham_uptime_seconds Tempo ativo do servico em segundos",
            "# TYPE skynet_arkham_uptime_seconds gauge",
            f"skynet_arkham_uptime_seconds {uptime}",
            "# HELP skynet_arkham_orders_total Total de ordens taticas processadas",
            "# TYPE skynet_arkham_orders_total counter",
            f"skynet_arkham_orders_total {stats['total']}",
            "# HELP skynet_arkham_orders_accepted Total de ordens aceitas",
            "# TYPE skynet_arkham_orders_accepted counter",
            f"skynet_arkham_orders_accepted {stats['aceitos']}",
            "# HELP skynet_arkham_orders_rejected Total de ordens recusadas",
            "# TYPE skynet_arkham_orders_rejected counter",
            f"skynet_arkham_orders_rejected {stats['recusados']}",
            "# HELP skynet_arkham_infinite_advice_total Total de conselhos unicos gerados",
            "# TYPE skynet_arkham_infinite_advice_total counter",
            f"skynet_arkham_infinite_advice_total {INFINITE_GENERATED_COUNT}",
            "# HELP skynet_arkham_frames_analyzed Frames analisados pela visao",
            "# TYPE skynet_arkham_frames_analyzed counter",
            f"skynet_arkham_frames_analyzed {vision_state['frames_analyzed']}",
            "# HELP skynet_arkham_udp_packets_sent Pacotes UDP despachados",
            "# TYPE skynet_arkham_udp_packets_sent counter",
            f"skynet_arkham_udp_packets_sent {vision_state['packets_sent']}",
            "# HELP skynet_arkham_udp_retry_pending Pacotes pendentes na fila de retry",
            "# TYPE skynet_arkham_udp_retry_pending gauge",
            f"skynet_arkham_udp_retry_pending {len(UDP_RETRY_QUEUE)}",
            "# HELP skynet_arkham_udp_rx_packets Total de pacotes UDP recebidos",
            "# TYPE skynet_arkham_udp_rx_packets counter",
            f"skynet_arkham_udp_rx_packets {udp_rx_state['packets_received']}",
        ]
    return "\n".join(lines) + "\n"


@app.route("/api/metrics")
def api_metrics():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    return renderizar_metricas_prometheus(), 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.route("/api/playbooks")
def api_playbooks():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    return jsonify({"ok": True, "playbooks": PLAYBOOKS_TATICA, "doutrinas": DOCTRINAS_MILICIA})


@app.route("/api/udp/retry/drain", methods=["POST"])
def api_udp_retry_drain():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    data = request.get_json(silent=True) or {}
    try:
        max_itens = max(1, min(500, int(data.get("max_itens", 25))))
    except Exception:
        max_itens = 25
    res = drenar_retry_udp(max_itens=max_itens)
    return jsonify({"ok": True, "retry": res})


@app.route("/api/export/logs")
def api_export_logs():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    fmt = (request.args.get("format") or "json").lower().strip()
    with lock:
        snapshot = list(logs_buffer)
    if fmt == "csv":
        cols = ["id", "hora", "categoria", "status", "setor", "unidade", "protocolo", "confianca", "origem", "pacote", "conselho"]
        lines = [",".join(cols)]
        for row in snapshot:
            vals = [str(row.get(c, "")).replace('"', '""') for c in cols]
            lines.append(",".join(f'"{v}"' for v in vals))
        return "\n".join(lines), 200, {"Content-Type": "text/csv; charset=utf-8"}
    return jsonify({"ok": True, "count": len(snapshot), "logs": snapshot})


@app.route("/api/udp/rx/status")
def api_udp_rx_status():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    iniciar_receptor_udp_background_se_necessario()
    limit = _env_int("limit", 50, 1, 500)
    try:
        q_lim = int(request.args.get("limit", limit))
        limit = max(1, min(500, q_lim))
    except Exception:
        pass
    with lock:
        return jsonify({
            "ok": True,
            "rx_state": dict(udp_rx_state),
            "buffered": len(UDP_RX_BUFFER),
            "packets": list(UDP_RX_BUFFER[:limit]),
        })


@app.route("/api/udp/rx/ingest", methods=["POST"])
def api_udp_rx_ingest():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    data = request.get_json(silent=True) or {}
    sender = str(data.get("sender") or "127.0.0.1:49152").strip()
    if ":" in sender:
        host_part, port_part = sender.rsplit(":", 1)
        try:
            port_num = int(port_part)
        except Exception:
            port_num = UDP_RX_PORT
    else:
        host_part, port_num = sender, UDP_RX_PORT

    raw_bytes = None
    if "payload_base64" in data and data.get("payload_base64"):
        b64 = str(data.get("payload_base64")).strip()
        if "," in b64:
            b64 = b64.split(",", 1)[1]
        try:
            raw_bytes = base64.b64decode(b64, validate=True)
        except Exception:
            return jsonify({"ok": False, "error": "payload_base64 invalido"}), 400
    elif "payload" in data:
        payload_obj = data.get("payload")
        if isinstance(payload_obj, (dict, list)):
            raw_bytes = json.dumps(payload_obj, ensure_ascii=False).encode("utf-8")
        else:
            raw_bytes = str(payload_obj).encode("utf-8")
    else:
        sample = montar_payload_udp(
            event_id=log_counter + 1,
            protocolo="ARK-UDP-RX-TEST",
            status="RECEBIDO",
            conselho="Pacote UDP de teste injetado via API.",
            origem="UDP_RX_INGEST",
        )
        raw_bytes = json.dumps(sample, ensure_ascii=False).encode("utf-8")

    rec = processar_pacote_udp_recebido(raw_bytes, (host_part, port_num), source_mode="UDP_RX_INGEST")
    return jsonify({"ok": True, "record": rec, "rx_state": dict(udp_rx_state)})


@app.route("/api/udp/rx/clear", methods=["POST"])
def api_udp_rx_clear():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    with lock:
        cleared = len(UDP_RX_BUFFER)
        UDP_RX_BUFFER.clear()
    return jsonify({"ok": True, "cleared": cleared})


# ==============================================================================
# v3.5 // TELEMETRIA DE EVENTOS DO JOGO (MODO CEGO + HIBRIDO COM VISAO)
# ==============================================================================
GAME_TELEMETRY_MAX_BUFFER = _env_int("SKYNET_GAME_TELEMETRY_MAX_BUFFER", 300, 10, 5000)
GAME_TELEMETRY_BUFFER = []

EVENTOS_JOGO_MAP = {
    "TANK_LOCK": ("BATMOVEL EM ALTA VELOCIDADE", "ALERTA_VERMELHO_COMBATE", "PB-02"),
    "BATMOBILE_ALERT": ("BATMOVEL EM ALTA VELOCIDADE", "ALERTA_VERMELHO_COMBATE", "PB-02"),
    "PREDATOR_DETECTED": ("INVASAO FURTIVA (PREDATOR)", "SETOR_NOTURNO_FURTIVO", "PB-04"),
    "STEALTH_TAKEDOWN": ("INVASAO FURTIVA (PREDATOR)", "SETOR_NOTURNO_FURTIVO", "PB-01"),
    "DRONE_HACKED": ("HACKEAMENTO DE DRONE", "SCAN_DETETIVE_RADAR", "PB-03"),
    "DISRUPTOR_JAM": ("HACKEAMENTO DE DRONE", "SCAN_DETETIVE_RADAR", "PB-03"),
    "MELEE_ENGAGE": ("COMBATE CORPO A CORPO", "ALERTA_VERMELHO_COMBATE", "PB-06"),
    "GRAPPLE_ATTACK": ("ATAQUE AEREO COM GANCHO", "SETOR_NOTURNO_FURTIVO", "PB-04"),
    "PERIMETER_BREACH": ("DETONACAO DE PERIMETRO", "CENTRO_HUD", "PB-05"),
    "CMD_ACK": ("COMBATE CORPO A CORPO", "CENTRO_HUD", "PB-01"),
}

game_state = {
    "mode": "HYBRID_TELEMETRY_AND_VISION",
    "blind_telemetry_active": False,
    "events_received": 0,
    "last_event_type": "AGUARDANDO",
    "last_sector": "Bleake Island - Docas",
    "last_threat": "AGUARDANDO_TELEMETRIA",
    "last_hp_pct": 100,
    "last_armor_pct": 100,
    "last_enemies_nearby": 0,
    "last_alert_level": "NORMAL",
    "last_gadgets_jammed": False,
    "last_updated_utc": None,
}


def processar_telemetria_jogo(data, source_mode="HTTP_GAME_TELEMETRY"):
    global log_counter, ultimo_conselho_idx, LAST_ADVISOR_TELEMETRY
    if not isinstance(data, dict):
        data = {}

    ev_type = str(data.get("event_type") or data.get("event") or "STATE_UPDATE").upper().strip()
    mapped_threat, mapped_zone, mapped_pb = EVENTOS_JOGO_MAP.get(ev_type, (None, None, None))

    setor = str(data.get("sector") or game_state["last_sector"] or random.choice(SETORES_GOTHAM)).strip()
    unidade = str(data.get("unit") or random.choice(UNIDADES_MILICIA)).strip()
    ameaca = str(data.get("threat") or mapped_threat or vision_state.get("last_threat_hint") or "COMBATE CORPO A CORPO").strip()
    zona = str(data.get("zone") or mapped_zone or vision_state.get("last_dominant_zone") or "CENTRO_HUD").strip()

    try:
        hp_pct = max(0, min(100, int(data.get("hp_pct", game_state["last_hp_pct"]))))
    except Exception:
        hp_pct = game_state["last_hp_pct"]
    try:
        armor_pct = max(0, min(100, int(data.get("armor_pct", game_state["last_armor_pct"]))))
    except Exception:
        armor_pct = game_state["last_armor_pct"]
    try:
        enemies_nearby = max(0, min(999, int(data.get("enemies_nearby", game_state["last_enemies_nearby"]))))
    except Exception:
        enemies_nearby = game_state["last_enemies_nearby"]

    gadgets_jammed = bool(data.get("gadgets_jammed", False))
    alert_level = str(data.get("alert_level") or ("CRITICO" if hp_pct < 35 or enemies_nearby >= 6 else "ELEVADO")).upper().strip()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    now_hms = datetime.now().strftime("%H:%M:%S")

    with lock:
        game_state["blind_telemetry_active"] = True
        game_state["events_received"] += 1
        game_state["last_event_type"] = ev_type
        game_state["last_sector"] = setor
        game_state["last_threat"] = ameaca
        game_state["last_hp_pct"] = hp_pct
        game_state["last_armor_pct"] = armor_pct
        game_state["last_enemies_nearby"] = enemies_nearby
        game_state["last_alert_level"] = alert_level
        game_state["last_gadgets_jammed"] = gadgets_jammed
        game_state["last_updated_utc"] = now_iso

        vision_state["last_threat_hint"] = ameaca
        vision_state["last_dominant_zone"] = zona

        c_idx, conselho, categoria, meta_ia = escolher_conselho_inteligente(
            ameaca=ameaca,
            zona=zona,
            setor=setor,
            unidade=unidade,
            defcon=stats["defcon"],
            ultimo_idx=ultimo_conselho_idx,
            force_infinite=True,
        )
        ultimo_conselho_idx = c_idx
        LAST_ADVISOR_TELEMETRY = meta_ia

        log_counter += 1
        stats["total"] += 1
        status = str(data.get("cmd_ack") or "RECEBIDO").upper().strip()
        if status == "ACEITO":
            stats["aceitos"] += 1
        elif status == "RECUSADO":
            stats["recusados"] += 1
        stats["taxa_obediencia"] = round((stats["aceitos"] / max(1, stats["total"])) * 100, 1)
        stats["defcon"] = calcular_defcon()

        payload = montar_payload_udp(
            event_id=log_counter,
            protocolo=f"ARK-TEL-{mapped_pb or 'GEN'}",
            status=status,
            conselho=conselho,
            origem=source_mode,
            setor=setor,
            unidade=unidade,
            confianca=0.92,
        )
        payload["game_state"] = {
            "event_type": ev_type,
            "hp_pct": hp_pct,
            "armor_pct": armor_pct,
            "enemies_nearby": enemies_nearby,
            "alert_level": alert_level,
            "gadgets_jammed": gadgets_jammed,
        }
        pkt = despachar_pacote_tatico(payload, force_udp=bool(data.get("forward_udp", False)))

        veredito = (
            f"TELEMETRIA [{ev_type}] -> CONSELHO UNICO ({meta_ia['playbook']})"
            if status == "RECEBIDO"
            else f"IA DEU CONSELHO UNICO PRO ARKHAM — {status}"
        )
        nova_log = {
            "id": log_counter,
            "hora": now_hms,
            "categoria": f"{categoria} [{meta_ia['playbook']}]",
            "veredito": veredito,
            "conselho": conselho,
            "status": status if status in ("ACEITO", "RECUSADO") else "ACEITO",
            "motivo": f"Evento={ev_type} | HP={hp_pct}% ARM={armor_pct}% INIM={enemies_nearby} ({meta_ia['motor']})",
            "setor": setor,
            "unidade": unidade,
            "protocolo": f"ARK-TEL-{mapped_pb or 'GEN'}",
            "confianca": "92%",
            "ip_alvo": LOCAL_IP,
            "latencia": "telemetry",
            "origem": source_mode,
            "pacote": pkt["hash"],
            "visao_tela": f"TELEMETRIA_SEM_FRAME | {ev_type} | FRAME #{vision_state['frames_analyzed']}",
        }
        _inserir_log_seguro(nova_log)

        rec = {
            "id": log_counter,
            "received_at_utc": now_iso,
            "source_mode": source_mode,
            "event_type": ev_type,
            "sector": setor,
            "threat": ameaca,
            "zone": zona,
            "hp_pct": hp_pct,
            "armor_pct": armor_pct,
            "enemies_nearby": enemies_nearby,
            "alert_level": alert_level,
            "gadgets_jammed": gadgets_jammed,
            "advice": conselho,
            "playbook": meta_ia["playbook"],
            "packet_hash": pkt["hash"],
        }
        GAME_TELEMETRY_BUFFER.insert(0, rec)
        if len(GAME_TELEMETRY_BUFFER) > GAME_TELEMETRY_MAX_BUFFER:
            del GAME_TELEMETRY_BUFFER[GAME_TELEMETRY_MAX_BUFFER:]

    registrar_telemetria_jsonl({"event": "game_telemetry", "record": rec, "payload": payload})
    return {"record": rec, "log": nova_log, "payload": payload, "packet": pkt}


@app.route("/api/game/telemetry", methods=["POST"])
def api_game_telemetry():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    data = request.get_json(silent=True) or {}
    res = processar_telemetria_jogo(data, source_mode="HTTP_GAME_TELEMETRY")
    with lock:
        return jsonify({"ok": True, **res, "game_state": dict(game_state), "stats": dict(stats)})


@app.route("/api/game/state")
def api_game_state():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    with lock:
        return jsonify({
            "ok": True,
            "game_state": dict(game_state),
            "vision_state": dict(vision_state),
            "buffered_events": len(GAME_TELEMETRY_BUFFER),
            "recent_events": list(GAME_TELEMETRY_BUFFER[:50]),
        })


if __name__ == "__main__":
    if "--listen" in sys.argv:
        listen_port = _env_int("ARKHAM_LISTEN_PORT", TARGET_PORT, 1, 65535)
        listen_log = (os.environ.get("ARKHAM_UDP_LOG", "udp_packets.log") or "udp_packets.log").strip()
        run_udp_listener(bind_host="0.0.0.0", port=listen_port, log_file=listen_log)
    else:
        port = _env_int("PORT", 10000, 1, 65535)
        app.run(host="0.0.0.0", port=port)



# ==============================================================================
# v3.6 // CENTRAL DE COMANDO AO VIVO (VOZ / TEXTO / GATILHOS EXTERNOS XBOX)
# ==============================================================================
LIVE_COMMAND_HISTORY = []
LIVE_COMMAND_MAX = 200

MACROS_XBOX_LIVE = {
    "PREDATOR_COMBO": {
        "label": "Predator -> Gargula & Fumaca",
        "event_type": "PREDATOR_DETECTED",
        "hp_pct": 72,
        "enemies_nearby": 4,
        "armor_pct": 75,
        "playbook": "PB-01",
        "hint": "Use gatilho de fumaca + suba para ponto alto enquanto a IA gera diretriz.",
    },
    "TANK_ESCAPE": {
        "label": "Batmovel -> Recuo & Flanco",
        "event_type": "TANK_LOCK",
        "hp_pct": 40,
        "enemies_nearby": 5,
        "armor_pct": 38,
        "playbook": "PB-02",
        "hint": "Quebre linha de visao em tunel/pilar e dispare contra-medida manual.",
    },
    "DISRUPTOR_SHIELD": {
        "label": "Drone/Jam -> Silencio de Canal",
        "event_type": "DRONE_HACKED",
        "hp_pct": 65,
        "enemies_nearby": 3,
        "armor_pct": 68,
        "playbook": "PB-03",
        "hint": "Priorize alvos com arma de choque antes de fechar o cerco.",
    },
    "OMEGA_SURVIVAL": {
        "label": "HP Critico -> Contencao Total",
        "event_type": "MELEE_ENGAGE",
        "hp_pct": 22,
        "enemies_nearby": 8,
        "armor_pct": 20,
        "playbook": "PB-05",
        "hint": "Recuo imediato, evite contra-ataques abertos e chame cobertura.",
    },
}


def classificar_comando_ao_vivo(texto):
    t = (texto or "").strip().lower()
    if any(k in t for k in ("tanque", "tank", "batmovel", "cobra", "blindado")):
        return "TANK_LOCK", 38, 5, "PB-02"
    if any(k in t for k in ("predator", "furtiv", "sniper", "gargula", "invis")):
        return "PREDATOR_DETECTED", 70, 4, "PB-04"
    if any(k in t for k in ("drone", "hack", "jam", "disruptor", "radio")):
        return "DRONE_HACKED", 62, 3, "PB-03"
    if any(k in t for k in ("morrendo", "hp", "vida", "critico", "cerco", "socorro")):
        return "MELEE_ENGAGE", 20, 8, "PB-05"
    return "CMD_ACK", 65, 3, "PB-01"


@app.route("/api/live/macros")
def api_live_macros():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    return jsonify({"ok": True, "macros": MACROS_XBOX_LIVE, "history_count": len(LIVE_COMMAND_HISTORY)})


@app.route("/api/live/command", methods=["POST"])
def api_live_command():
    ok, msg, code = verificar_autorizacao_e_rate_limit(request)
    if not ok:
        return jsonify({"ok": False, "error": msg}), code
    data = request.get_json(silent=True) or {}
    texto = str(data.get("text") or data.get("command") or "").strip()
    canal = str(data.get("channel") or "TEXT_WEB").upper().strip()
    macro_key = str(data.get("macro") or "").upper().strip()
    if not texto and not macro_key:
        return jsonify({"ok": False, "error": "Envie text ou macro"}), 400

    if macro_key in MACROS_XBOX_LIVE:
        m = MACROS_XBOX_LIVE[macro_key]
        ev_type = m["event_type"]
        hp = m["hp_pct"]
        enemies = m["enemies_nearby"]
        armor = m["armor_pct"]
        texto_efetivo = texto or m["label"]
    else:
        ev_type, hp, enemies, _pb = classificar_comando_ao_vivo(texto)
        armor = hp
        texto_efetivo = texto

    res = processar_telemetria_jogo({
        "event_type": ev_type,
        "hp_pct": hp,
        "armor_pct": armor,
        "enemies_nearby": enemies,
        "cmd_ack": "ACEITO",
        "forward_udp": bool(data.get("forward_udp", False)),
    }, source_mode=f"LIVE_{canal}")

    entry = {
        "ts_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "channel": canal,
        "macro": macro_key or None,
        "input_text": texto_efetivo,
        "mapped_event": ev_type,
        "advice": res["log"]["conselho"],
        "playbook": res["record"]["playbook"],
    }
    with lock:
        LIVE_COMMAND_HISTORY.insert(0, entry)
        if len(LIVE_COMMAND_HISTORY) > LIVE_COMMAND_MAX:
            del LIVE_COMMAND_HISTORY[LIVE_COMMAND_MAX:]

    return jsonify({
        "ok": True,
        "entry": entry,
        "log": res["log"],
        "packet": res["packet"],
        "recent_commands": list(LIVE_COMMAND_HISTORY[:20]),
    })


# ==============================================================================
# CATALOGO DE REFERENCIA OPERACIONAL (AUDITORIA DE PAYLOADS & SETORES)
# ==============================================================================
OPERATIONAL_AUDIT_CATALOG = [
{
  "code": "ARK-IDX-0001",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0001 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0002",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0002 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0003",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0003 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0004",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0004 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0005",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0005 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0006",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0006 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0007",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0007 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0008",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0008 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0009",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0009 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0010",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0010 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0011",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0011 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0012",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0012 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0013",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0013 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0014",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0014 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0015",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0015 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0016",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0016 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0017",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0017 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0018",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0018 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0019",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0019 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0020",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0020 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0021",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0021 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0022",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0022 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0023",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0023 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0024",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0024 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0025",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0025 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0026",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0026 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0027",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0027 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0028",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0028 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0029",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0029 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0030",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0030 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0031",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0031 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0032",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0032 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0033",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0033 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0034",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0034 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0035",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0035 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0036",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0036 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0037",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0037 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0038",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0038 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0039",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0039 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0040",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0040 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0041",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0041 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0042",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0042 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0043",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0043 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0044",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0044 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0045",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0045 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0046",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0046 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0047",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0047 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0048",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0048 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0049",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0049 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0050",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0050 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0051",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0051 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0052",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0052 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0053",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0053 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0054",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0054 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0055",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0055 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0056",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0056 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0057",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0057 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0058",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0058 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0059",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0059 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0060",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0060 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0061",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0061 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0062",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0062 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0063",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0063 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0064",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0064 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0065",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0065 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0066",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0066 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0067",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0067 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0068",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0068 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0069",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0069 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0070",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0070 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0071",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0071 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0072",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0072 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0073",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0073 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0074",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0074 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0075",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0075 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0076",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0076 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0077",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0077 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0078",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0078 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0079",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0079 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0080",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0080 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0081",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0081 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0082",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0082 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0083",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0083 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0084",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0084 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0085",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0085 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0086",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0086 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0087",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0087 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0088",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0088 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0089",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0089 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0090",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0090 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0091",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0091 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0092",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0092 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0093",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0093 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0094",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0094 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0095",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0095 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0096",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0096 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0097",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0097 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0098",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0098 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0099",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0099 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0100",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0100 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0101",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0101 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0102",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0102 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0103",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0103 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0104",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0104 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0105",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0105 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0106",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0106 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0107",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0107 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0108",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0108 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0109",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0109 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0110",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0110 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0111",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0111 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0112",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0112 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0113",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0113 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0114",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0114 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0115",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0115 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0116",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0116 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0117",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0117 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0118",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0118 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0119",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0119 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0120",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0120 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0121",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0121 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0122",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0122 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0123",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0123 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0124",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0124 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0125",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0125 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0126",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0126 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0127",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0127 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0128",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0128 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0129",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0129 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0130",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0130 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0131",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0131 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0132",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0132 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0133",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0133 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0134",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0134 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0135",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0135 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0136",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0136 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0137",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0137 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0138",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0138 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0139",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0139 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0140",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0140 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0141",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0141 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0142",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0142 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0143",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0143 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0144",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0144 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0145",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0145 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0146",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0146 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0147",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0147 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0148",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0148 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0149",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0149 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0150",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0150 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0151",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0151 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0152",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0152 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0153",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0153 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0154",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0154 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0155",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0155 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0156",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0156 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0157",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0157 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0158",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0158 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0159",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0159 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0160",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0160 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0161",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0161 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0162",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0162 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0163",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0163 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0164",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0164 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0165",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0165 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0166",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0166 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0167",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0167 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0168",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0168 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0169",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0169 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0170",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0170 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0171",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0171 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0172",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0172 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0173",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0173 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0174",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0174 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0175",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0175 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0176",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0176 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0177",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0177 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0178",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0178 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0179",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0179 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0180",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0180 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0181",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0181 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0182",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0182 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0183",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0183 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0184",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0184 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0185",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0185 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0186",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0186 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0187",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0187 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0188",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0188 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0189",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0189 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0190",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0190 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0191",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0191 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0192",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0192 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0193",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0193 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0194",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0194 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0195",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0195 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0196",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0196 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0197",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0197 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0198",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0198 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0199",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0199 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0200",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0200 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0201",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0201 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0202",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0202 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0203",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0203 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0204",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0204 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0205",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0205 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0206",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0206 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0207",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0207 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0208",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0208 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0209",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0209 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0210",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0210 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0211",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0211 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0212",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0212 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0213",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0213 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0214",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0214 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0215",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0215 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0216",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0216 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0217",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0217 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0218",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0218 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0219",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0219 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0220",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0220 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0221",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0221 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0222",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0222 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0223",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0223 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0224",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0224 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0225",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0225 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0226",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0226 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0227",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0227 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0228",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0228 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0229",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0229 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0230",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0230 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0231",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0231 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0232",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0232 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0233",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0233 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0234",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0234 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0235",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0235 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0236",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0236 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0237",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0237 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0238",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0238 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0239",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0239 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0240",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0240 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0241",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0241 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0242",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0242 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0243",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0243 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0244",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0244 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0245",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0245 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0246",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0246 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0247",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0247 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0248",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0248 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0249",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0249 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0250",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0250 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0251",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0251 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0252",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0252 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0253",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0253 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0254",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0254 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0255",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0255 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0256",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0256 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0257",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0257 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0258",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0258 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0259",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0259 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0260",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0260 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0261",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0261 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0262",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0262 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0263",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0263 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0264",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0264 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0265",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0265 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0266",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0266 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0267",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0267 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0268",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0268 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0269",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0269 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0270",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0270 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0271",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0271 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0272",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0272 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0273",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0273 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0274",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0274 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0275",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0275 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0276",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0276 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0277",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0277 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0278",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0278 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0279",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0279 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0280",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0280 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0281",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0281 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0282",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0282 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0283",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0283 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0284",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0284 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0285",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0285 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0286",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0286 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0287",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0287 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0288",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0288 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0289",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0289 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0290",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0290 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0291",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0291 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0292",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0292 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0293",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0293 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0294",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0294 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0295",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0295 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0296",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0296 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0297",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0297 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0298",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0298 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0299",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0299 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0300",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0300 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0301",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0301 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0302",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0302 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0303",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0303 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0304",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0304 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0305",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0305 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0306",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0306 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0307",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0307 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0308",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0308 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0309",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0309 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0310",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0310 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0311",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0311 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0312",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0312 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0313",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0313 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0314",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0314 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0315",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0315 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0316",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0316 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0317",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0317 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0318",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0318 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0319",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0319 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0320",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0320 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0321",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0321 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0322",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0322 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0323",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0323 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0324",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0324 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0325",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0325 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0326",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0326 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0327",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0327 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0328",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0328 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0329",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0329 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0330",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0330 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0331",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0331 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0332",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0332 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0333",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0333 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0334",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0334 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0335",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0335 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0336",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0336 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0337",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0337 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0338",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0338 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0339",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0339 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0340",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0340 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0341",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0341 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0342",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0342 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0343",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0343 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0344",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0344 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0345",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0345 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0346",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0346 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0347",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0347 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0348",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0348 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0349",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0349 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0350",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0350 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0351",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0351 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0352",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0352 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0353",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0353 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0354",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0354 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0355",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0355 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0356",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0356 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0357",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0357 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0358",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0358 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0359",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0359 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0360",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0360 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0361",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0361 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0362",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0362 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0363",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0363 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0364",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0364 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0365",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0365 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0366",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0366 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0367",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0367 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0368",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0368 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0369",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0369 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0370",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0370 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0371",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0371 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0372",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0372 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0373",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0373 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0374",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0374 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0375",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0375 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0376",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0376 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0377",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0377 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0378",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0378 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0379",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0379 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0380",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0380 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0381",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0381 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0382",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0382 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0383",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0383 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0384",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0384 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0385",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0385 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0386",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0386 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0387",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0387 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0388",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0388 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0389",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0389 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0390",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0390 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0391",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0391 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0392",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0392 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0393",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0393 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0394",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0394 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0395",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0395 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0396",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0396 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0397",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0397 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0398",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0398 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0399",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0399 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0400",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0400 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0401",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0401 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0402",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0402 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Founders' Island."
},
{
  "code": "ARK-IDX-0403",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0403 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Bleake Island."
},
{
  "code": "ARK-IDX-0404",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "FORCE_1S_TICK",
  "notes": "Perfil operacional 0404 para validacao de despacho UDP/JSON, burst inicial e streaming 1s em Miagani Island."
},
{
  "code": "ARK-IDX-0405",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0405 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0406",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0406 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0407",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0407 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0408",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0408 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0409",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0409 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0410",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0410 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0411",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0411 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0412",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0412 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0413",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0413 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0414",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0414 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0415",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0415 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0416",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0416 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0417",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0417 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0418",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0418 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0419",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0419 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0420",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0420 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0421",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0421 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0422",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0422 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0423",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0423 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0424",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0424 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0425",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0425 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0426",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0426 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0427",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0427 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0428",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0428 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0429",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0429 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0430",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0430 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0431",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0431 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0432",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0432 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0433",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0433 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0434",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0434 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0435",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0435 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0436",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0436 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0437",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0437 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0438",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0438 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0439",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0439 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0440",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0440 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0441",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0441 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0442",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0442 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0443",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0443 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0444",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0444 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0445",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0445 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0446",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0446 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0447",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0447 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0448",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0448 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0449",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0449 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0450",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0450 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0451",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0451 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0452",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0452 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0453",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0453 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0454",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0454 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0455",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0455 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0456",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0456 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0457",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0457 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0458",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0458 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0459",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0459 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0460",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0460 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0461",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0461 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0462",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0462 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0463",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0463 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0464",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0464 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0465",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0465 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0466",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0466 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0467",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0467 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0468",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0468 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0469",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0469 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0470",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0470 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0471",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0471 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0472",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0472 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0473",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0473 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0474",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0474 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0475",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0475 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0476",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0476 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0477",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0477 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0478",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0478 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0479",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0479 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0480",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0480 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0481",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0481 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0482",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0482 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0483",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0483 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0484",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0484 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0485",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0485 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0486",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0486 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0487",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0487 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0488",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0488 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0489",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0489 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0490",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0490 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0491",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0491 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0492",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0492 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0493",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0493 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0494",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0494 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0495",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0495 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0496",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0496 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0497",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0497 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0498",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0498 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0499",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0499 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0500",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0500 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0501",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0501 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0502",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0502 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0503",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0503 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0504",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0504 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0505",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0505 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0506",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0506 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0507",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0507 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0508",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0508 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0509",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0509 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0510",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0510 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0511",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0511 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0512",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0512 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0513",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0513 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0514",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0514 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0515",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0515 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0516",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0516 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0517",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0517 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0518",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0518 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0519",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0519 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0520",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0520 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0521",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0521 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0522",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0522 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0523",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0523 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0524",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0524 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0525",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0525 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0526",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0526 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0527",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0527 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0528",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0528 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0529",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0529 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0530",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0530 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0531",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0531 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0532",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0532 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0533",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0533 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0534",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0534 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0535",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0535 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0536",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0536 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0537",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0537 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0538",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0538 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0539",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0539 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0540",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0540 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0541",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0541 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0542",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0542 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0543",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0543 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0544",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0544 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0545",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0545 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0546",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0546 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0547",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0547 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0548",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0548 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0549",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0549 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0550",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0550 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0551",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0551 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0552",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0552 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0553",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0553 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0554",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0554 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0555",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0555 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0556",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0556 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0557",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0557 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0558",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0558 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0559",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0559 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0560",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0560 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0561",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0561 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0562",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0562 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0563",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0563 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0564",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0564 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0565",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0565 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0566",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0566 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0567",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0567 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0568",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0568 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0569",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0569 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0570",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0570 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0571",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0571 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0572",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0572 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0573",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0573 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0574",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0574 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0575",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0575 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0576",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0576 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0577",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0577 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0578",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0578 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0579",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0579 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0580",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0580 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0581",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0581 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0582",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0582 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0583",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0583 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0584",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0584 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0585",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0585 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0586",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0586 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0587",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0587 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0588",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0588 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0589",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0589 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0590",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0590 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0591",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0591 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0592",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0592 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0593",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0593 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0594",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0594 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0595",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0595 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0596",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0596 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0597",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0597 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0598",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0598 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0599",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0599 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0600",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0600 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0601",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0601 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0602",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0602 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0603",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0603 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0604",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0604 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0605",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0605 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0606",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0606 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0607",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0607 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0608",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0608 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0609",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0609 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0610",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0610 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0611",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0611 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0612",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0612 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0613",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0613 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0614",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0614 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0615",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0615 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0616",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0616 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0617",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0617 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0618",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0618 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0619",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0619 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0620",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0620 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0621",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0621 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0622",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0622 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0623",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0623 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0624",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0624 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0625",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0625 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0626",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0626 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0627",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0627 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0628",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0628 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0629",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0629 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0630",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0630 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0631",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0631 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0632",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0632 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0633",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0633 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0634",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0634 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0635",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0635 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0636",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0636 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0637",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0637 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0638",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0638 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0639",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0639 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0640",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0640 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0641",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0641 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0642",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0642 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0643",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0643 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0644",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0644 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0645",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0645 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0646",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0646 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0647",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0647 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0648",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0648 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0649",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0649 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0650",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0650 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0651",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0651 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0652",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0652 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0653",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0653 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0654",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0654 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0655",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0655 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0656",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0656 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0657",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0657 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0658",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 250,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0658 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0659",
  "sector": "Founders' Island",
  "playbook": "PB-06",
  "udp_ttl_ms": 300,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0659 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0660",
  "sector": "Bleake Island",
  "playbook": "PB-01",
  "udp_ttl_ms": 350,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0660 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0661",
  "sector": "Miagani Island",
  "playbook": "PB-02",
  "udp_ttl_ms": 400,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0661 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0662",
  "sector": "Founders' Island",
  "playbook": "PB-03",
  "udp_ttl_ms": 450,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0662 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0663",
  "sector": "Bleake Island",
  "playbook": "PB-04",
  "udp_ttl_ms": 500,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0663 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
},
{
  "code": "ARK-IDX-0664",
  "sector": "Miagani Island",
  "playbook": "PB-05",
  "udp_ttl_ms": 550,
  "stream_mode": "LIVE_EXTERNAL_TRIGGER",
  "notes": "Perfil operacional 0664 para gatilhos manuais/voz/texto externos no Xbox One (sem leitura de memoria do jogo)."
}
]
