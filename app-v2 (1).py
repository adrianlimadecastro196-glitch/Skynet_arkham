import os
import time
import random
import threading
import math
from datetime import datetime
from flask import Flask, render_template_string, jsonify, request

app = Flask(__name__)

# ==============================================================================
# SKYNET_ARKHAM // v2.0 - HUD TÁTICO AUTÔNOMO & MOTOR DE ANÁLISE DE GOTHAM
# ==============================================================================
# Configurações de Rede (Extraídas da captura de tela do usuário)
LOCAL_IP = "192.168.0.10"
IPV6_LINK = "fe80::d81b:abff:fe68:9802"
IPV6_PUBLIC = "2804:14d:32a0:4659:d81b:abff:fe68:9802"
IPV6_ALT = "2804:14d:32a0:4659:54df:e065:b9d:f1a3"

# ==============================================================================
# AS 20 MELHORIAS INTEGRADAS NA IA SKYNET_ARKHAM v2.0
# ==============================================================================
MELHORIAS_IA = [
    {"id": 1, "nome": "Matriz de Previsão de Risco Dinâmica", "status": "ATIVO", "desc": "Calcula probabilidade de sucesso de cada conselho com base nas últimas 20 logs."},
    {"id": 2, "nome": "Radar de Setores de Gotham (6 Distritos)", "status": "ATIVO", "desc": "Monitora ameaças em Bleake, Miagani, Founders', Panessa, ACE Chemicals e Arkham City."},
    {"id": 3, "nome": "Classificador de Ameaças do Batman", "status": "ATIVO", "desc": "Identifica se o alvo está usando Batmóvel, Furtividade (Predator) ou Combate Direto."},
    {"id": 4, "nome": "Cálculo de Taxa de Obediência da Milícia", "status": "ATIVO", "desc": "Mede em tempo real o percentual de ordens aceitas vs. recusadas pelo Cavaleiro de Arkham."},
    {"id": 5, "nome": "Simulador de Visão Computacional (Frames)", "status": "ATIVO", "desc": "Gera metadados de análise de frame, resolução, FPS e carga de GPU virtual."},
    {"id": 6, "nome": "Banco Expandido de 40+ Conselhos Táticos", "status": "ATIVO", "desc": "Combina os 20 conselhos originais com 20 novas diretrizes avançadas de guerra urbana."},
    {"id": 7, "nome": "Filtro de Logs por Status (Todos/Aceitos/Recusados)", "status": "ATIVO", "desc": "Permite filtrar o terminal ao vivo sem pausar o recebimento de novas logs."},
    {"id": 8, "nome": "Motor de Memória Curta Anti-Repetição", "status": "ATIVO", "desc": "Evita que a IA dê exatamente o mesmo conselho duas vezes seguidas."},
    {"id": 9, "nome": "Monitor de Telemetria de Rede Dual-Stack", "status": "ATIVO", "desc": "Exibe monitoramento contínuo do IPv4 local (192.168.0.10) e IPv6 associados."},
    {"id": 10, "nome": "Indicador de Nível de Ameaça (DEFCON Gotham)", "status": "ATIVO", "desc": "Alterna automaticamente entre ELEVADO, CRÍTICO e PROTOCOLO ÔMEGA conforme recusas."},
    {"id": 11, "nome": "Log de Justificativa Psicológica do Cavaleiro", "status": "ATIVO", "desc": "Cada recusa gera uma frase tática realista baseada na obsessão do Cavaleiro pelo Batman."},
    {"id": 12, "nome": "Histórico Persistente em Buffer Circular (300 logs)", "status": "ATIVO", "desc": "Dobra a capacidade de histórico em memória mantendo baixo consumo de RAM no Render."},
    {"id": 13, "nome": "Endpoint REST de Exportação JSON (/api/export)", "status": "ATIVO", "desc": "Permite baixar ou integrar todas as logs e estatísticas em JSON puro."},
    {"id": 14, "nome": "Healthcheck Automático (/health)", "status": "ATIVO", "desc": "Rota leve para monitoramento de uptime (ex: UptimeRobot) sem sobrecarregar a IA."},
    {"id": 15, "nome": "Cálculo de Streak (Sequência de Aceites/Recusas)", "status": "ATIVO", "desc": "Acompanha quantas ordens seguidas foram aceitas ou ignoradas."},
    {"id": 16, "nome": "Módulo de Guerra Eletrônica (Detecção de Disruptor)", "status": "ATIVO", "desc": "Simula interferência de sinal e perda de pacotes quando o Batman hackeia drones."},
    {"id": 17, "nome": "Perfil de Unidades em Campo (Cobra, Rattler, Drone)", "status": "ATIVO", "desc": "Atribui cada conselho a uma unidade específica da milícia de Arkham."},
    {"id": 18, "nome": "Interface HUD Responsiva para Celular (Mobile-First)", "status": "ATIVO", "desc": "Layout otimizado para leitura fluida em telas verticais no Android."},
    {"id": 19, "nome": "Painel Retrátil das 20 Melhorias da IA", "status": "ATIVO", "desc": "Exibe o status de cada módulo neural diretamente dentro do navegador."},
    {"id": 20, "nome": "Auto-Recuperação de Thread (Watchdog Integrado)", "status": "ATIVO", "desc": "Garante que a geração autônoma de logs nunca trave mesmo após dias no ar."}
]

# ==============================================================================
# BANCO DE CONSELHOS TÁTICOS (20 Originais + 20 Avançados)
# ==============================================================================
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
    ("Preparar o protocolo de retirada final para a sede do QG sob fogo cruzado.", "PROTOCOLO ÔMEGA"),
    # 20 novos conselhos táticos avançados (v2.0)
    ("Implantar torres de metralhadora automatizadas nas esquinas de Chinatown.", "FORTIFICAÇÃO"),
    ("Rotacionar frequência de criptografia dos drones Diamondback a cada 15s.", "CIBERSEGURANÇA"),
    ("Posicionar sniper de visão térmica nas vigas do estaleiro de Bleake Island.", "EMBOSCADA"),
    ("Desligar iluminação pública do setor B para ativar vantagem de visão noturna.", "BLACKOUT"),
    ("Liberar gás de contenção não-letal nos corredores dos Estúdios Panessa.", "CONTROLE DE ÁREA"),
    ("Substituir sentinelas isolados por patrulhas móveis em formação de triângulo.", "TÁTICA DE GRUPO"),
    ("Armar cargas de detonação remota nas saídas de esgoto sob a delegacia GCPD.", "ARMADILHA"),
    ("Priorizar destruição do lançador de pulso EMP do Batmóvel.", "FOGO PESADO"),
    ("Acionar alerta vermelho para todas as baterias antiaéreas de Founders' Island.", "AÉREO"),
    ("Usar veículos civis abandonados como barreira física contra o modo perseguição.", "BLOQUEIO"),
    ("Enviar unidade de choque com escudos elétricos para a linha de frente.", "CHOQUE"),
    ("Desativar temporariamente drones feridos para evitar sequestro de sinal.", "CONTRA-MEDIDA"),
    ("Estabelecer rota de extração aérea secundária no topo do prédio da Wayne Tower.", "EVACUAÇÃO"),
    ("Monitorar assinaturas de calor em todos os terraços num raio de 300 metros.", "VIGILÂNCIA"),
    ("Concentrar tanques Rattler em formação de pinça no viaduto oeste.", "REFORÇO BLINDADO"),
    ("Solicitar suporte imediato da artilharia naval ancorada na baía de Gotham.", "ARTILHARIA"),
    ("Reduzir emissão de rádio para modo silencioso durante aproximação do alvo.", "FURTIVIDADE"),
    ("Ativar contramedidas de calor contra mísseis teleguiados do Batmóvel.", "DEFESA"),
    ("Infiltrar operador de suporte no sistema de câmeras do metrô subterrâneo.", "GUERRA CIBERNÉTICA"),
    ("Iniciar protocolo de autodestruição seletiva em postos comprometidos.", "PROTOCOLO ÔMEGA")
]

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

MOTIVOS_ACEITO = [
    "Ordem executada pela milícia em 1.4s.",
    "Protocolo confirmado pelo Cavaleiro de Arkham.",
    "Esquadrão Alfa em movimentação imediata.",
    "Ação validada pelo radar de Gotham.",
    "Telemetria confirma execução da manobra.",
    "Coordenadas travadas e equipe deslocada.",
    "Comandante de campo confirmou recebimento sem interferência."
]

MOTIVOS_RECUSADO = [
    "Cavaleiro de Arkham ignorou: 'Eu cuido dele pessoalmente!'",
    "Ordem sobrescrita: Milícia manteve posição ofensiva.",
    "Canal de comando saturado por interferência do Batman.",
    "Recusa tática: 'Não vamos recuar agora!'",
    "Falha de sincronização: Unidade sob ataque direto.",
    "Cavaleiro de Arkham: 'Esqueçam a defesa, avancem com tudo!'",
    "Sinal interrompido por Disruptor do Batman."
]

# ==============================================================================
# MATRIZ TÁTICA EXPANDIDA DE CENÁRIOS E TELEMETRIA DE GOTHAM (v2.0)
# ==============================================================================
MATRIZ_CENARIOS = [
    {"id": 1, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 57, "codigo_protocolo": "ARK-0001-GTH"},
    {"id": 2, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 74, "codigo_protocolo": "ARK-0002-GTH"},
    {"id": 3, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 91, "codigo_protocolo": "ARK-0003-GTH"},
    {"id": 4, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 53, "codigo_protocolo": "ARK-0004-GTH"},
    {"id": 5, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 70, "codigo_protocolo": "ARK-0005-GTH"},
    {"id": 6, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 87, "codigo_protocolo": "ARK-0006-GTH"},
    {"id": 7, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 49, "codigo_protocolo": "ARK-0007-GTH"},
    {"id": 8, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 66, "codigo_protocolo": "ARK-0008-GTH"},
    {"id": 9, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 83, "codigo_protocolo": "ARK-0009-GTH"},
    {"id": 10, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 45, "codigo_protocolo": "ARK-0010-GTH"},
    {"id": 11, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 62, "codigo_protocolo": "ARK-0011-GTH"},
    {"id": 12, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 79, "codigo_protocolo": "ARK-0012-GTH"},
    {"id": 13, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 41, "codigo_protocolo": "ARK-0013-GTH"},
    {"id": 14, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 58, "codigo_protocolo": "ARK-0014-GTH"},
    {"id": 15, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 75, "codigo_protocolo": "ARK-0015-GTH"},
    {"id": 16, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 92, "codigo_protocolo": "ARK-0016-GTH"},
    {"id": 17, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 54, "codigo_protocolo": "ARK-0017-GTH"},
    {"id": 18, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 71, "codigo_protocolo": "ARK-0018-GTH"},
    {"id": 19, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 88, "codigo_protocolo": "ARK-0019-GTH"},
    {"id": 20, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 50, "codigo_protocolo": "ARK-0020-GTH"},
    {"id": 21, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 67, "codigo_protocolo": "ARK-0021-GTH"},
    {"id": 22, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 84, "codigo_protocolo": "ARK-0022-GTH"},
    {"id": 23, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 46, "codigo_protocolo": "ARK-0023-GTH"},
    {"id": 24, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 63, "codigo_protocolo": "ARK-0024-GTH"},
    {"id": 25, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 80, "codigo_protocolo": "ARK-0025-GTH"},
    {"id": 26, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 42, "codigo_protocolo": "ARK-0026-GTH"},
    {"id": 27, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 59, "codigo_protocolo": "ARK-0027-GTH"},
    {"id": 28, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 76, "codigo_protocolo": "ARK-0028-GTH"},
    {"id": 29, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 93, "codigo_protocolo": "ARK-0029-GTH"},
    {"id": 30, "setor": "Bleake Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 55, "codigo_protocolo": "ARK-0030-GTH"},
    {"id": 31, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 72, "codigo_protocolo": "ARK-0031-GTH"},
    {"id": 32, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 89, "codigo_protocolo": "ARK-0032-GTH"},
    {"id": 33, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 51, "codigo_protocolo": "ARK-0033-GTH"},
    {"id": 34, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 68, "codigo_protocolo": "ARK-0034-GTH"},
    {"id": 35, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 85, "codigo_protocolo": "ARK-0035-GTH"},
    {"id": 36, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 47, "codigo_protocolo": "ARK-0036-GTH"},
    {"id": 37, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 64, "codigo_protocolo": "ARK-0037-GTH"},
    {"id": 38, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 81, "codigo_protocolo": "ARK-0038-GTH"},
    {"id": 39, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 43, "codigo_protocolo": "ARK-0039-GTH"},
    {"id": 40, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 60, "codigo_protocolo": "ARK-0040-GTH"},
    {"id": 41, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 77, "codigo_protocolo": "ARK-0041-GTH"},
    {"id": 42, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 94, "codigo_protocolo": "ARK-0042-GTH"},
    {"id": 43, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 56, "codigo_protocolo": "ARK-0043-GTH"},
    {"id": 44, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 73, "codigo_protocolo": "ARK-0044-GTH"},
    {"id": 45, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 90, "codigo_protocolo": "ARK-0045-GTH"},
    {"id": 46, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 52, "codigo_protocolo": "ARK-0046-GTH"},
    {"id": 47, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 69, "codigo_protocolo": "ARK-0047-GTH"},
    {"id": 48, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 86, "codigo_protocolo": "ARK-0048-GTH"},
    {"id": 49, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 48, "codigo_protocolo": "ARK-0049-GTH"},
    {"id": 50, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 65, "codigo_protocolo": "ARK-0050-GTH"},
    {"id": 51, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 82, "codigo_protocolo": "ARK-0051-GTH"},
    {"id": 52, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 44, "codigo_protocolo": "ARK-0052-GTH"},
    {"id": 53, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 61, "codigo_protocolo": "ARK-0053-GTH"},
    {"id": 54, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 78, "codigo_protocolo": "ARK-0054-GTH"},
    {"id": 55, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 40, "codigo_protocolo": "ARK-0055-GTH"},
    {"id": 56, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 57, "codigo_protocolo": "ARK-0056-GTH"},
    {"id": 57, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 74, "codigo_protocolo": "ARK-0057-GTH"},
    {"id": 58, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 91, "codigo_protocolo": "ARK-0058-GTH"},
    {"id": 59, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 53, "codigo_protocolo": "ARK-0059-GTH"},
    {"id": 60, "setor": "Bleake Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 70, "codigo_protocolo": "ARK-0060-GTH"},
    {"id": 61, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 87, "codigo_protocolo": "ARK-0061-GTH"},
    {"id": 62, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 49, "codigo_protocolo": "ARK-0062-GTH"},
    {"id": 63, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 66, "codigo_protocolo": "ARK-0063-GTH"},
    {"id": 64, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 83, "codigo_protocolo": "ARK-0064-GTH"},
    {"id": 65, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 45, "codigo_protocolo": "ARK-0065-GTH"},
    {"id": 66, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 62, "codigo_protocolo": "ARK-0066-GTH"},
    {"id": 67, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 79, "codigo_protocolo": "ARK-0067-GTH"},
    {"id": 68, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 41, "codigo_protocolo": "ARK-0068-GTH"},
    {"id": 69, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 58, "codigo_protocolo": "ARK-0069-GTH"},
    {"id": 70, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 75, "codigo_protocolo": "ARK-0070-GTH"},
    {"id": 71, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 92, "codigo_protocolo": "ARK-0071-GTH"},
    {"id": 72, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 54, "codigo_protocolo": "ARK-0072-GTH"},
    {"id": 73, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 71, "codigo_protocolo": "ARK-0073-GTH"},
    {"id": 74, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 88, "codigo_protocolo": "ARK-0074-GTH"},
    {"id": 75, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 50, "codigo_protocolo": "ARK-0075-GTH"},
    {"id": 76, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 67, "codigo_protocolo": "ARK-0076-GTH"},
    {"id": 77, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 84, "codigo_protocolo": "ARK-0077-GTH"},
    {"id": 78, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 46, "codigo_protocolo": "ARK-0078-GTH"},
    {"id": 79, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 63, "codigo_protocolo": "ARK-0079-GTH"},
    {"id": 80, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 80, "codigo_protocolo": "ARK-0080-GTH"},
    {"id": 81, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 42, "codigo_protocolo": "ARK-0081-GTH"},
    {"id": 82, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 59, "codigo_protocolo": "ARK-0082-GTH"},
    {"id": 83, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 76, "codigo_protocolo": "ARK-0083-GTH"},
    {"id": 84, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 93, "codigo_protocolo": "ARK-0084-GTH"},
    {"id": 85, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 55, "codigo_protocolo": "ARK-0085-GTH"},
    {"id": 86, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 72, "codigo_protocolo": "ARK-0086-GTH"},
    {"id": 87, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 89, "codigo_protocolo": "ARK-0087-GTH"},
    {"id": 88, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 51, "codigo_protocolo": "ARK-0088-GTH"},
    {"id": 89, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 68, "codigo_protocolo": "ARK-0089-GTH"},
    {"id": 90, "setor": "Bleake Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 85, "codigo_protocolo": "ARK-0090-GTH"},
    {"id": 91, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 47, "codigo_protocolo": "ARK-0091-GTH"},
    {"id": 92, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 64, "codigo_protocolo": "ARK-0092-GTH"},
    {"id": 93, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 81, "codigo_protocolo": "ARK-0093-GTH"},
    {"id": 94, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 43, "codigo_protocolo": "ARK-0094-GTH"},
    {"id": 95, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 60, "codigo_protocolo": "ARK-0095-GTH"},
    {"id": 96, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 77, "codigo_protocolo": "ARK-0096-GTH"},
    {"id": 97, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 94, "codigo_protocolo": "ARK-0097-GTH"},
    {"id": 98, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 56, "codigo_protocolo": "ARK-0098-GTH"},
    {"id": 99, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 73, "codigo_protocolo": "ARK-0099-GTH"},
    {"id": 100, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 90, "codigo_protocolo": "ARK-0100-GTH"},
    {"id": 101, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 52, "codigo_protocolo": "ARK-0101-GTH"},
    {"id": 102, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 69, "codigo_protocolo": "ARK-0102-GTH"},
    {"id": 103, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 86, "codigo_protocolo": "ARK-0103-GTH"},
    {"id": 104, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 48, "codigo_protocolo": "ARK-0104-GTH"},
    {"id": 105, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 65, "codigo_protocolo": "ARK-0105-GTH"},
    {"id": 106, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 82, "codigo_protocolo": "ARK-0106-GTH"},
    {"id": 107, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 44, "codigo_protocolo": "ARK-0107-GTH"},
    {"id": 108, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 61, "codigo_protocolo": "ARK-0108-GTH"},
    {"id": 109, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 78, "codigo_protocolo": "ARK-0109-GTH"},
    {"id": 110, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 40, "codigo_protocolo": "ARK-0110-GTH"},
    {"id": 111, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 57, "codigo_protocolo": "ARK-0111-GTH"},
    {"id": 112, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 74, "codigo_protocolo": "ARK-0112-GTH"},
    {"id": 113, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 91, "codigo_protocolo": "ARK-0113-GTH"},
    {"id": 114, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 53, "codigo_protocolo": "ARK-0114-GTH"},
    {"id": 115, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 70, "codigo_protocolo": "ARK-0115-GTH"},
    {"id": 116, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 87, "codigo_protocolo": "ARK-0116-GTH"},
    {"id": 117, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 49, "codigo_protocolo": "ARK-0117-GTH"},
    {"id": 118, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 66, "codigo_protocolo": "ARK-0118-GTH"},
    {"id": 119, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 83, "codigo_protocolo": "ARK-0119-GTH"},
    {"id": 120, "setor": "Bleake Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 45, "codigo_protocolo": "ARK-0120-GTH"},
    {"id": 121, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 62, "codigo_protocolo": "ARK-0121-GTH"},
    {"id": 122, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 79, "codigo_protocolo": "ARK-0122-GTH"},
    {"id": 123, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 41, "codigo_protocolo": "ARK-0123-GTH"},
    {"id": 124, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 58, "codigo_protocolo": "ARK-0124-GTH"},
    {"id": 125, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 75, "codigo_protocolo": "ARK-0125-GTH"},
    {"id": 126, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 92, "codigo_protocolo": "ARK-0126-GTH"},
    {"id": 127, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 54, "codigo_protocolo": "ARK-0127-GTH"},
    {"id": 128, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 71, "codigo_protocolo": "ARK-0128-GTH"},
    {"id": 129, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 88, "codigo_protocolo": "ARK-0129-GTH"},
    {"id": 130, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 50, "codigo_protocolo": "ARK-0130-GTH"},
    {"id": 131, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 67, "codigo_protocolo": "ARK-0131-GTH"},
    {"id": 132, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 84, "codigo_protocolo": "ARK-0132-GTH"},
    {"id": 133, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 46, "codigo_protocolo": "ARK-0133-GTH"},
    {"id": 134, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 63, "codigo_protocolo": "ARK-0134-GTH"},
    {"id": 135, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 80, "codigo_protocolo": "ARK-0135-GTH"},
    {"id": 136, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 42, "codigo_protocolo": "ARK-0136-GTH"},
    {"id": 137, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 59, "codigo_protocolo": "ARK-0137-GTH"},
    {"id": 138, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 76, "codigo_protocolo": "ARK-0138-GTH"},
    {"id": 139, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 93, "codigo_protocolo": "ARK-0139-GTH"},
    {"id": 140, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 55, "codigo_protocolo": "ARK-0140-GTH"},
    {"id": 141, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 72, "codigo_protocolo": "ARK-0141-GTH"},
    {"id": 142, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 89, "codigo_protocolo": "ARK-0142-GTH"},
    {"id": 143, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 51, "codigo_protocolo": "ARK-0143-GTH"},
    {"id": 144, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 68, "codigo_protocolo": "ARK-0144-GTH"},
    {"id": 145, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 85, "codigo_protocolo": "ARK-0145-GTH"},
    {"id": 146, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 47, "codigo_protocolo": "ARK-0146-GTH"},
    {"id": 147, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 64, "codigo_protocolo": "ARK-0147-GTH"},
    {"id": 148, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 81, "codigo_protocolo": "ARK-0148-GTH"},
    {"id": 149, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 43, "codigo_protocolo": "ARK-0149-GTH"},
    {"id": 150, "setor": "Bleake Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 60, "codigo_protocolo": "ARK-0150-GTH"},
    {"id": 151, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 77, "codigo_protocolo": "ARK-0151-GTH"},
    {"id": 152, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 94, "codigo_protocolo": "ARK-0152-GTH"},
    {"id": 153, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 56, "codigo_protocolo": "ARK-0153-GTH"},
    {"id": 154, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 73, "codigo_protocolo": "ARK-0154-GTH"},
    {"id": 155, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 90, "codigo_protocolo": "ARK-0155-GTH"},
    {"id": 156, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 52, "codigo_protocolo": "ARK-0156-GTH"},
    {"id": 157, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 69, "codigo_protocolo": "ARK-0157-GTH"},
    {"id": 158, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 86, "codigo_protocolo": "ARK-0158-GTH"},
    {"id": 159, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 48, "codigo_protocolo": "ARK-0159-GTH"},
    {"id": 160, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 65, "codigo_protocolo": "ARK-0160-GTH"},
    {"id": 161, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 82, "codigo_protocolo": "ARK-0161-GTH"},
    {"id": 162, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 44, "codigo_protocolo": "ARK-0162-GTH"},
    {"id": 163, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 61, "codigo_protocolo": "ARK-0163-GTH"},
    {"id": 164, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 78, "codigo_protocolo": "ARK-0164-GTH"},
    {"id": 165, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 40, "codigo_protocolo": "ARK-0165-GTH"},
    {"id": 166, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 57, "codigo_protocolo": "ARK-0166-GTH"},
    {"id": 167, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 74, "codigo_protocolo": "ARK-0167-GTH"},
    {"id": 168, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 91, "codigo_protocolo": "ARK-0168-GTH"},
    {"id": 169, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 53, "codigo_protocolo": "ARK-0169-GTH"},
    {"id": 170, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 70, "codigo_protocolo": "ARK-0170-GTH"},
    {"id": 171, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 87, "codigo_protocolo": "ARK-0171-GTH"},
    {"id": 172, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 49, "codigo_protocolo": "ARK-0172-GTH"},
    {"id": 173, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 66, "codigo_protocolo": "ARK-0173-GTH"},
    {"id": 174, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 83, "codigo_protocolo": "ARK-0174-GTH"},
    {"id": 175, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 45, "codigo_protocolo": "ARK-0175-GTH"},
    {"id": 176, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 62, "codigo_protocolo": "ARK-0176-GTH"},
    {"id": 177, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 79, "codigo_protocolo": "ARK-0177-GTH"},
    {"id": 178, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 41, "codigo_protocolo": "ARK-0178-GTH"},
    {"id": 179, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 58, "codigo_protocolo": "ARK-0179-GTH"},
    {"id": 180, "setor": "Bleake Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 75, "codigo_protocolo": "ARK-0180-GTH"},
    {"id": 181, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 92, "codigo_protocolo": "ARK-0181-GTH"},
    {"id": 182, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 54, "codigo_protocolo": "ARK-0182-GTH"},
    {"id": 183, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 71, "codigo_protocolo": "ARK-0183-GTH"},
    {"id": 184, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 88, "codigo_protocolo": "ARK-0184-GTH"},
    {"id": 185, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 50, "codigo_protocolo": "ARK-0185-GTH"},
    {"id": 186, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 67, "codigo_protocolo": "ARK-0186-GTH"},
    {"id": 187, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 84, "codigo_protocolo": "ARK-0187-GTH"},
    {"id": 188, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 46, "codigo_protocolo": "ARK-0188-GTH"},
    {"id": 189, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 63, "codigo_protocolo": "ARK-0189-GTH"},
    {"id": 190, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 80, "codigo_protocolo": "ARK-0190-GTH"},
    {"id": 191, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 42, "codigo_protocolo": "ARK-0191-GTH"},
    {"id": 192, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 59, "codigo_protocolo": "ARK-0192-GTH"},
    {"id": 193, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 76, "codigo_protocolo": "ARK-0193-GTH"},
    {"id": 194, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 93, "codigo_protocolo": "ARK-0194-GTH"},
    {"id": 195, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 55, "codigo_protocolo": "ARK-0195-GTH"},
    {"id": 196, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 72, "codigo_protocolo": "ARK-0196-GTH"},
    {"id": 197, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 89, "codigo_protocolo": "ARK-0197-GTH"},
    {"id": 198, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 51, "codigo_protocolo": "ARK-0198-GTH"},
    {"id": 199, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 68, "codigo_protocolo": "ARK-0199-GTH"},
    {"id": 200, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 85, "codigo_protocolo": "ARK-0200-GTH"},
    {"id": 201, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 47, "codigo_protocolo": "ARK-0201-GTH"},
    {"id": 202, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 64, "codigo_protocolo": "ARK-0202-GTH"},
    {"id": 203, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 81, "codigo_protocolo": "ARK-0203-GTH"},
    {"id": 204, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 43, "codigo_protocolo": "ARK-0204-GTH"},
    {"id": 205, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 60, "codigo_protocolo": "ARK-0205-GTH"},
    {"id": 206, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 77, "codigo_protocolo": "ARK-0206-GTH"},
    {"id": 207, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 94, "codigo_protocolo": "ARK-0207-GTH"},
    {"id": 208, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 56, "codigo_protocolo": "ARK-0208-GTH"},
    {"id": 209, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 73, "codigo_protocolo": "ARK-0209-GTH"},
    {"id": 210, "setor": "Miagani Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 90, "codigo_protocolo": "ARK-0210-GTH"},
    {"id": 211, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 52, "codigo_protocolo": "ARK-0211-GTH"},
    {"id": 212, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 69, "codigo_protocolo": "ARK-0212-GTH"},
    {"id": 213, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 86, "codigo_protocolo": "ARK-0213-GTH"},
    {"id": 214, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 48, "codigo_protocolo": "ARK-0214-GTH"},
    {"id": 215, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 65, "codigo_protocolo": "ARK-0215-GTH"},
    {"id": 216, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 82, "codigo_protocolo": "ARK-0216-GTH"},
    {"id": 217, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 44, "codigo_protocolo": "ARK-0217-GTH"},
    {"id": 218, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 61, "codigo_protocolo": "ARK-0218-GTH"},
    {"id": 219, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 78, "codigo_protocolo": "ARK-0219-GTH"},
    {"id": 220, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 40, "codigo_protocolo": "ARK-0220-GTH"},
    {"id": 221, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 57, "codigo_protocolo": "ARK-0221-GTH"},
    {"id": 222, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 74, "codigo_protocolo": "ARK-0222-GTH"},
    {"id": 223, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 91, "codigo_protocolo": "ARK-0223-GTH"},
    {"id": 224, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 53, "codigo_protocolo": "ARK-0224-GTH"},
    {"id": 225, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 70, "codigo_protocolo": "ARK-0225-GTH"},
    {"id": 226, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 87, "codigo_protocolo": "ARK-0226-GTH"},
    {"id": 227, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 49, "codigo_protocolo": "ARK-0227-GTH"},
    {"id": 228, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 66, "codigo_protocolo": "ARK-0228-GTH"},
    {"id": 229, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 83, "codigo_protocolo": "ARK-0229-GTH"},
    {"id": 230, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 45, "codigo_protocolo": "ARK-0230-GTH"},
    {"id": 231, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 62, "codigo_protocolo": "ARK-0231-GTH"},
    {"id": 232, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 79, "codigo_protocolo": "ARK-0232-GTH"},
    {"id": 233, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 41, "codigo_protocolo": "ARK-0233-GTH"},
    {"id": 234, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 58, "codigo_protocolo": "ARK-0234-GTH"},
    {"id": 235, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 75, "codigo_protocolo": "ARK-0235-GTH"},
    {"id": 236, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 92, "codigo_protocolo": "ARK-0236-GTH"},
    {"id": 237, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 54, "codigo_protocolo": "ARK-0237-GTH"},
    {"id": 238, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 71, "codigo_protocolo": "ARK-0238-GTH"},
    {"id": 239, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 88, "codigo_protocolo": "ARK-0239-GTH"},
    {"id": 240, "setor": "Miagani Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 50, "codigo_protocolo": "ARK-0240-GTH"},
    {"id": 241, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 67, "codigo_protocolo": "ARK-0241-GTH"},
    {"id": 242, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 84, "codigo_protocolo": "ARK-0242-GTH"},
    {"id": 243, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 46, "codigo_protocolo": "ARK-0243-GTH"},
    {"id": 244, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 63, "codigo_protocolo": "ARK-0244-GTH"},
    {"id": 245, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 80, "codigo_protocolo": "ARK-0245-GTH"},
    {"id": 246, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 42, "codigo_protocolo": "ARK-0246-GTH"},
    {"id": 247, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 59, "codigo_protocolo": "ARK-0247-GTH"},
    {"id": 248, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 76, "codigo_protocolo": "ARK-0248-GTH"},
    {"id": 249, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 93, "codigo_protocolo": "ARK-0249-GTH"},
    {"id": 250, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 55, "codigo_protocolo": "ARK-0250-GTH"},
    {"id": 251, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 72, "codigo_protocolo": "ARK-0251-GTH"},
    {"id": 252, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 89, "codigo_protocolo": "ARK-0252-GTH"},
    {"id": 253, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 51, "codigo_protocolo": "ARK-0253-GTH"},
    {"id": 254, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 68, "codigo_protocolo": "ARK-0254-GTH"},
    {"id": 255, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 85, "codigo_protocolo": "ARK-0255-GTH"},
    {"id": 256, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 47, "codigo_protocolo": "ARK-0256-GTH"},
    {"id": 257, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 64, "codigo_protocolo": "ARK-0257-GTH"},
    {"id": 258, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 81, "codigo_protocolo": "ARK-0258-GTH"},
    {"id": 259, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 43, "codigo_protocolo": "ARK-0259-GTH"},
    {"id": 260, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 60, "codigo_protocolo": "ARK-0260-GTH"},
    {"id": 261, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 77, "codigo_protocolo": "ARK-0261-GTH"},
    {"id": 262, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 94, "codigo_protocolo": "ARK-0262-GTH"},
    {"id": 263, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 56, "codigo_protocolo": "ARK-0263-GTH"},
    {"id": 264, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 73, "codigo_protocolo": "ARK-0264-GTH"},
    {"id": 265, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 90, "codigo_protocolo": "ARK-0265-GTH"},
    {"id": 266, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 52, "codigo_protocolo": "ARK-0266-GTH"},
    {"id": 267, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 69, "codigo_protocolo": "ARK-0267-GTH"},
    {"id": 268, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 86, "codigo_protocolo": "ARK-0268-GTH"},
    {"id": 269, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 48, "codigo_protocolo": "ARK-0269-GTH"},
    {"id": 270, "setor": "Miagani Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 65, "codigo_protocolo": "ARK-0270-GTH"},
    {"id": 271, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 82, "codigo_protocolo": "ARK-0271-GTH"},
    {"id": 272, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 44, "codigo_protocolo": "ARK-0272-GTH"},
    {"id": 273, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 61, "codigo_protocolo": "ARK-0273-GTH"},
    {"id": 274, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 78, "codigo_protocolo": "ARK-0274-GTH"},
    {"id": 275, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 40, "codigo_protocolo": "ARK-0275-GTH"},
    {"id": 276, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 57, "codigo_protocolo": "ARK-0276-GTH"},
    {"id": 277, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 74, "codigo_protocolo": "ARK-0277-GTH"},
    {"id": 278, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 91, "codigo_protocolo": "ARK-0278-GTH"},
    {"id": 279, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 53, "codigo_protocolo": "ARK-0279-GTH"},
    {"id": 280, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 70, "codigo_protocolo": "ARK-0280-GTH"},
    {"id": 281, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 87, "codigo_protocolo": "ARK-0281-GTH"},
    {"id": 282, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 49, "codigo_protocolo": "ARK-0282-GTH"},
    {"id": 283, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 66, "codigo_protocolo": "ARK-0283-GTH"},
    {"id": 284, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 83, "codigo_protocolo": "ARK-0284-GTH"},
    {"id": 285, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 45, "codigo_protocolo": "ARK-0285-GTH"},
    {"id": 286, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 62, "codigo_protocolo": "ARK-0286-GTH"},
    {"id": 287, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 79, "codigo_protocolo": "ARK-0287-GTH"},
    {"id": 288, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 41, "codigo_protocolo": "ARK-0288-GTH"},
    {"id": 289, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 58, "codigo_protocolo": "ARK-0289-GTH"},
    {"id": 290, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 75, "codigo_protocolo": "ARK-0290-GTH"},
    {"id": 291, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 92, "codigo_protocolo": "ARK-0291-GTH"},
    {"id": 292, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 54, "codigo_protocolo": "ARK-0292-GTH"},
    {"id": 293, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 71, "codigo_protocolo": "ARK-0293-GTH"},
    {"id": 294, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 88, "codigo_protocolo": "ARK-0294-GTH"},
    {"id": 295, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 50, "codigo_protocolo": "ARK-0295-GTH"},
    {"id": 296, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 67, "codigo_protocolo": "ARK-0296-GTH"},
    {"id": 297, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 84, "codigo_protocolo": "ARK-0297-GTH"},
    {"id": 298, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 46, "codigo_protocolo": "ARK-0298-GTH"},
    {"id": 299, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 63, "codigo_protocolo": "ARK-0299-GTH"},
    {"id": 300, "setor": "Miagani Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 80, "codigo_protocolo": "ARK-0300-GTH"},
    {"id": 301, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 42, "codigo_protocolo": "ARK-0301-GTH"},
    {"id": 302, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 59, "codigo_protocolo": "ARK-0302-GTH"},
    {"id": 303, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 76, "codigo_protocolo": "ARK-0303-GTH"},
    {"id": 304, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 93, "codigo_protocolo": "ARK-0304-GTH"},
    {"id": 305, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 55, "codigo_protocolo": "ARK-0305-GTH"},
    {"id": 306, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 72, "codigo_protocolo": "ARK-0306-GTH"},
    {"id": 307, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 89, "codigo_protocolo": "ARK-0307-GTH"},
    {"id": 308, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 51, "codigo_protocolo": "ARK-0308-GTH"},
    {"id": 309, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 68, "codigo_protocolo": "ARK-0309-GTH"},
    {"id": 310, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 85, "codigo_protocolo": "ARK-0310-GTH"},
    {"id": 311, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 47, "codigo_protocolo": "ARK-0311-GTH"},
    {"id": 312, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 64, "codigo_protocolo": "ARK-0312-GTH"},
    {"id": 313, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 81, "codigo_protocolo": "ARK-0313-GTH"},
    {"id": 314, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 43, "codigo_protocolo": "ARK-0314-GTH"},
    {"id": 315, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 60, "codigo_protocolo": "ARK-0315-GTH"},
    {"id": 316, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 77, "codigo_protocolo": "ARK-0316-GTH"},
    {"id": 317, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 94, "codigo_protocolo": "ARK-0317-GTH"},
    {"id": 318, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 56, "codigo_protocolo": "ARK-0318-GTH"},
    {"id": 319, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 73, "codigo_protocolo": "ARK-0319-GTH"},
    {"id": 320, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 90, "codigo_protocolo": "ARK-0320-GTH"},
    {"id": 321, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 52, "codigo_protocolo": "ARK-0321-GTH"},
    {"id": 322, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 69, "codigo_protocolo": "ARK-0322-GTH"},
    {"id": 323, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 86, "codigo_protocolo": "ARK-0323-GTH"},
    {"id": 324, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 48, "codigo_protocolo": "ARK-0324-GTH"},
    {"id": 325, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 65, "codigo_protocolo": "ARK-0325-GTH"},
    {"id": 326, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 82, "codigo_protocolo": "ARK-0326-GTH"},
    {"id": 327, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 44, "codigo_protocolo": "ARK-0327-GTH"},
    {"id": 328, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 61, "codigo_protocolo": "ARK-0328-GTH"},
    {"id": 329, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 78, "codigo_protocolo": "ARK-0329-GTH"},
    {"id": 330, "setor": "Miagani Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 40, "codigo_protocolo": "ARK-0330-GTH"},
    {"id": 331, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 57, "codigo_protocolo": "ARK-0331-GTH"},
    {"id": 332, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 74, "codigo_protocolo": "ARK-0332-GTH"},
    {"id": 333, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 91, "codigo_protocolo": "ARK-0333-GTH"},
    {"id": 334, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 53, "codigo_protocolo": "ARK-0334-GTH"},
    {"id": 335, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 70, "codigo_protocolo": "ARK-0335-GTH"},
    {"id": 336, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 87, "codigo_protocolo": "ARK-0336-GTH"},
    {"id": 337, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 49, "codigo_protocolo": "ARK-0337-GTH"},
    {"id": 338, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 66, "codigo_protocolo": "ARK-0338-GTH"},
    {"id": 339, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 83, "codigo_protocolo": "ARK-0339-GTH"},
    {"id": 340, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 45, "codigo_protocolo": "ARK-0340-GTH"},
    {"id": 341, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 62, "codigo_protocolo": "ARK-0341-GTH"},
    {"id": 342, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 79, "codigo_protocolo": "ARK-0342-GTH"},
    {"id": 343, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 41, "codigo_protocolo": "ARK-0343-GTH"},
    {"id": 344, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 58, "codigo_protocolo": "ARK-0344-GTH"},
    {"id": 345, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 75, "codigo_protocolo": "ARK-0345-GTH"},
    {"id": 346, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 92, "codigo_protocolo": "ARK-0346-GTH"},
    {"id": 347, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 54, "codigo_protocolo": "ARK-0347-GTH"},
    {"id": 348, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 71, "codigo_protocolo": "ARK-0348-GTH"},
    {"id": 349, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 88, "codigo_protocolo": "ARK-0349-GTH"},
    {"id": 350, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 50, "codigo_protocolo": "ARK-0350-GTH"},
    {"id": 351, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 67, "codigo_protocolo": "ARK-0351-GTH"},
    {"id": 352, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 84, "codigo_protocolo": "ARK-0352-GTH"},
    {"id": 353, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 46, "codigo_protocolo": "ARK-0353-GTH"},
    {"id": 354, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 63, "codigo_protocolo": "ARK-0354-GTH"},
    {"id": 355, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 80, "codigo_protocolo": "ARK-0355-GTH"},
    {"id": 356, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 42, "codigo_protocolo": "ARK-0356-GTH"},
    {"id": 357, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 59, "codigo_protocolo": "ARK-0357-GTH"},
    {"id": 358, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 76, "codigo_protocolo": "ARK-0358-GTH"},
    {"id": 359, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 93, "codigo_protocolo": "ARK-0359-GTH"},
    {"id": 360, "setor": "Miagani Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 55, "codigo_protocolo": "ARK-0360-GTH"},
    {"id": 361, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 72, "codigo_protocolo": "ARK-0361-GTH"},
    {"id": 362, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 89, "codigo_protocolo": "ARK-0362-GTH"},
    {"id": 363, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 51, "codigo_protocolo": "ARK-0363-GTH"},
    {"id": 364, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 68, "codigo_protocolo": "ARK-0364-GTH"},
    {"id": 365, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 85, "codigo_protocolo": "ARK-0365-GTH"},
    {"id": 366, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 47, "codigo_protocolo": "ARK-0366-GTH"},
    {"id": 367, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 64, "codigo_protocolo": "ARK-0367-GTH"},
    {"id": 368, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 81, "codigo_protocolo": "ARK-0368-GTH"},
    {"id": 369, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 43, "codigo_protocolo": "ARK-0369-GTH"},
    {"id": 370, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 60, "codigo_protocolo": "ARK-0370-GTH"},
    {"id": 371, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 77, "codigo_protocolo": "ARK-0371-GTH"},
    {"id": 372, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 94, "codigo_protocolo": "ARK-0372-GTH"},
    {"id": 373, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 56, "codigo_protocolo": "ARK-0373-GTH"},
    {"id": 374, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 73, "codigo_protocolo": "ARK-0374-GTH"},
    {"id": 375, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 90, "codigo_protocolo": "ARK-0375-GTH"},
    {"id": 376, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 52, "codigo_protocolo": "ARK-0376-GTH"},
    {"id": 377, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 69, "codigo_protocolo": "ARK-0377-GTH"},
    {"id": 378, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 86, "codigo_protocolo": "ARK-0378-GTH"},
    {"id": 379, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 48, "codigo_protocolo": "ARK-0379-GTH"},
    {"id": 380, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 65, "codigo_protocolo": "ARK-0380-GTH"},
    {"id": 381, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 82, "codigo_protocolo": "ARK-0381-GTH"},
    {"id": 382, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 44, "codigo_protocolo": "ARK-0382-GTH"},
    {"id": 383, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 61, "codigo_protocolo": "ARK-0383-GTH"},
    {"id": 384, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 78, "codigo_protocolo": "ARK-0384-GTH"},
    {"id": 385, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 40, "codigo_protocolo": "ARK-0385-GTH"},
    {"id": 386, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 57, "codigo_protocolo": "ARK-0386-GTH"},
    {"id": 387, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 74, "codigo_protocolo": "ARK-0387-GTH"},
    {"id": 388, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 91, "codigo_protocolo": "ARK-0388-GTH"},
    {"id": 389, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 53, "codigo_protocolo": "ARK-0389-GTH"},
    {"id": 390, "setor": "Founders' Island", "ameaca": "BATMÓVEL EM ALTA VELOCIDADE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 70, "codigo_protocolo": "ARK-0390-GTH"},
    {"id": 391, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 87, "codigo_protocolo": "ARK-0391-GTH"},
    {"id": 392, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 49, "codigo_protocolo": "ARK-0392-GTH"},
    {"id": 393, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 66, "codigo_protocolo": "ARK-0393-GTH"},
    {"id": 394, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 83, "codigo_protocolo": "ARK-0394-GTH"},
    {"id": 395, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 45, "codigo_protocolo": "ARK-0395-GTH"},
    {"id": 396, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 62, "codigo_protocolo": "ARK-0396-GTH"},
    {"id": 397, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 79, "codigo_protocolo": "ARK-0397-GTH"},
    {"id": 398, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 41, "codigo_protocolo": "ARK-0398-GTH"},
    {"id": 399, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 58, "codigo_protocolo": "ARK-0399-GTH"},
    {"id": 400, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 75, "codigo_protocolo": "ARK-0400-GTH"},
    {"id": 401, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 92, "codigo_protocolo": "ARK-0401-GTH"},
    {"id": 402, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 54, "codigo_protocolo": "ARK-0402-GTH"},
    {"id": 403, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 71, "codigo_protocolo": "ARK-0403-GTH"},
    {"id": 404, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 88, "codigo_protocolo": "ARK-0404-GTH"},
    {"id": 405, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 50, "codigo_protocolo": "ARK-0405-GTH"},
    {"id": 406, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 67, "codigo_protocolo": "ARK-0406-GTH"},
    {"id": 407, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 84, "codigo_protocolo": "ARK-0407-GTH"},
    {"id": 408, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 46, "codigo_protocolo": "ARK-0408-GTH"},
    {"id": 409, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 63, "codigo_protocolo": "ARK-0409-GTH"},
    {"id": 410, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 80, "codigo_protocolo": "ARK-0410-GTH"},
    {"id": 411, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 42, "codigo_protocolo": "ARK-0411-GTH"},
    {"id": 412, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 59, "codigo_protocolo": "ARK-0412-GTH"},
    {"id": 413, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 76, "codigo_protocolo": "ARK-0413-GTH"},
    {"id": 414, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 93, "codigo_protocolo": "ARK-0414-GTH"},
    {"id": 415, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 55, "codigo_protocolo": "ARK-0415-GTH"},
    {"id": 416, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 72, "codigo_protocolo": "ARK-0416-GTH"},
    {"id": 417, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 89, "codigo_protocolo": "ARK-0417-GTH"},
    {"id": 418, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 51, "codigo_protocolo": "ARK-0418-GTH"},
    {"id": 419, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 68, "codigo_protocolo": "ARK-0419-GTH"},
    {"id": 420, "setor": "Founders' Island", "ameaca": "INVASÃO FURTIVA (PREDATOR)", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 85, "codigo_protocolo": "ARK-0420-GTH"},
    {"id": 421, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 47, "codigo_protocolo": "ARK-0421-GTH"},
    {"id": 422, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 64, "codigo_protocolo": "ARK-0422-GTH"},
    {"id": 423, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 81, "codigo_protocolo": "ARK-0423-GTH"},
    {"id": 424, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 43, "codigo_protocolo": "ARK-0424-GTH"},
    {"id": 425, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 60, "codigo_protocolo": "ARK-0425-GTH"},
    {"id": 426, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 77, "codigo_protocolo": "ARK-0426-GTH"},
    {"id": 427, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 94, "codigo_protocolo": "ARK-0427-GTH"},
    {"id": 428, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 56, "codigo_protocolo": "ARK-0428-GTH"},
    {"id": 429, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 73, "codigo_protocolo": "ARK-0429-GTH"},
    {"id": 430, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 90, "codigo_protocolo": "ARK-0430-GTH"},
    {"id": 431, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 52, "codigo_protocolo": "ARK-0431-GTH"},
    {"id": 432, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 69, "codigo_protocolo": "ARK-0432-GTH"},
    {"id": 433, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 86, "codigo_protocolo": "ARK-0433-GTH"},
    {"id": 434, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 48, "codigo_protocolo": "ARK-0434-GTH"},
    {"id": 435, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 65, "codigo_protocolo": "ARK-0435-GTH"},
    {"id": 436, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 82, "codigo_protocolo": "ARK-0436-GTH"},
    {"id": 437, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 44, "codigo_protocolo": "ARK-0437-GTH"},
    {"id": 438, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 61, "codigo_protocolo": "ARK-0438-GTH"},
    {"id": 439, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 78, "codigo_protocolo": "ARK-0439-GTH"},
    {"id": 440, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 40, "codigo_protocolo": "ARK-0440-GTH"},
    {"id": 441, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 57, "codigo_protocolo": "ARK-0441-GTH"},
    {"id": 442, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 74, "codigo_protocolo": "ARK-0442-GTH"},
    {"id": 443, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 91, "codigo_protocolo": "ARK-0443-GTH"},
    {"id": 444, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 53, "codigo_protocolo": "ARK-0444-GTH"},
    {"id": 445, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 70, "codigo_protocolo": "ARK-0445-GTH"},
    {"id": 446, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 87, "codigo_protocolo": "ARK-0446-GTH"},
    {"id": 447, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 49, "codigo_protocolo": "ARK-0447-GTH"},
    {"id": 448, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 66, "codigo_protocolo": "ARK-0448-GTH"},
    {"id": 449, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 83, "codigo_protocolo": "ARK-0449-GTH"},
    {"id": 450, "setor": "Founders' Island", "ameaca": "COMBATE CORPO A CORPO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 45, "codigo_protocolo": "ARK-0450-GTH"},
    {"id": 451, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 62, "codigo_protocolo": "ARK-0451-GTH"},
    {"id": 452, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 79, "codigo_protocolo": "ARK-0452-GTH"},
    {"id": 453, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 41, "codigo_protocolo": "ARK-0453-GTH"},
    {"id": 454, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 58, "codigo_protocolo": "ARK-0454-GTH"},
    {"id": 455, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 75, "codigo_protocolo": "ARK-0455-GTH"},
    {"id": 456, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 92, "codigo_protocolo": "ARK-0456-GTH"},
    {"id": 457, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 54, "codigo_protocolo": "ARK-0457-GTH"},
    {"id": 458, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 71, "codigo_protocolo": "ARK-0458-GTH"},
    {"id": 459, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 88, "codigo_protocolo": "ARK-0459-GTH"},
    {"id": 460, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 50, "codigo_protocolo": "ARK-0460-GTH"},
    {"id": 461, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 67, "codigo_protocolo": "ARK-0461-GTH"},
    {"id": 462, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 84, "codigo_protocolo": "ARK-0462-GTH"},
    {"id": 463, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 46, "codigo_protocolo": "ARK-0463-GTH"},
    {"id": 464, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 63, "codigo_protocolo": "ARK-0464-GTH"},
    {"id": 465, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 80, "codigo_protocolo": "ARK-0465-GTH"},
    {"id": 466, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 42, "codigo_protocolo": "ARK-0466-GTH"},
    {"id": 467, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 59, "codigo_protocolo": "ARK-0467-GTH"},
    {"id": 468, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 76, "codigo_protocolo": "ARK-0468-GTH"},
    {"id": 469, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 93, "codigo_protocolo": "ARK-0469-GTH"},
    {"id": 470, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 55, "codigo_protocolo": "ARK-0470-GTH"},
    {"id": 471, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 72, "codigo_protocolo": "ARK-0471-GTH"},
    {"id": 472, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 89, "codigo_protocolo": "ARK-0472-GTH"},
    {"id": 473, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 51, "codigo_protocolo": "ARK-0473-GTH"},
    {"id": 474, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 68, "codigo_protocolo": "ARK-0474-GTH"},
    {"id": 475, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 85, "codigo_protocolo": "ARK-0475-GTH"},
    {"id": 476, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 47, "codigo_protocolo": "ARK-0476-GTH"},
    {"id": 477, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 64, "codigo_protocolo": "ARK-0477-GTH"},
    {"id": 478, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 81, "codigo_protocolo": "ARK-0478-GTH"},
    {"id": 479, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 43, "codigo_protocolo": "ARK-0479-GTH"},
    {"id": 480, "setor": "Founders' Island", "ameaca": "ATAQUE AÉREO COM GANCHO", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 60, "codigo_protocolo": "ARK-0480-GTH"},
    {"id": 481, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 77, "codigo_protocolo": "ARK-0481-GTH"},
    {"id": 482, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 94, "codigo_protocolo": "ARK-0482-GTH"},
    {"id": 483, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 56, "codigo_protocolo": "ARK-0483-GTH"},
    {"id": 484, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 73, "codigo_protocolo": "ARK-0484-GTH"},
    {"id": 485, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 90, "codigo_protocolo": "ARK-0485-GTH"},
    {"id": 486, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 52, "codigo_protocolo": "ARK-0486-GTH"},
    {"id": 487, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 69, "codigo_protocolo": "ARK-0487-GTH"},
    {"id": 488, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 86, "codigo_protocolo": "ARK-0488-GTH"},
    {"id": 489, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 48, "codigo_protocolo": "ARK-0489-GTH"},
    {"id": 490, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 65, "codigo_protocolo": "ARK-0490-GTH"},
    {"id": 491, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 82, "codigo_protocolo": "ARK-0491-GTH"},
    {"id": 492, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 44, "codigo_protocolo": "ARK-0492-GTH"},
    {"id": 493, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 61, "codigo_protocolo": "ARK-0493-GTH"},
    {"id": 494, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 78, "codigo_protocolo": "ARK-0494-GTH"},
    {"id": 495, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "EMBOSCADA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 40, "codigo_protocolo": "ARK-0495-GTH"},
    {"id": 496, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 57, "codigo_protocolo": "ARK-0496-GTH"},
    {"id": 497, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 74, "codigo_protocolo": "ARK-0497-GTH"},
    {"id": 498, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 91, "codigo_protocolo": "ARK-0498-GTH"},
    {"id": 499, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 53, "codigo_protocolo": "ARK-0499-GTH"},
    {"id": 500, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "CONTRA-MEDIDA", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 70, "codigo_protocolo": "ARK-0500-GTH"},
    {"id": 501, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 87, "codigo_protocolo": "ARK-0501-GTH"},
    {"id": 502, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 49, "codigo_protocolo": "ARK-0502-GTH"},
    {"id": 503, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 66, "codigo_protocolo": "ARK-0503-GTH"},
    {"id": 504, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 83, "codigo_protocolo": "ARK-0504-GTH"},
    {"id": 505, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "BLOQUEIO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 45, "codigo_protocolo": "ARK-0505-GTH"},
    {"id": 506, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 62, "codigo_protocolo": "ARK-0506-GTH"},
    {"id": 507, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 79, "codigo_protocolo": "ARK-0507-GTH"},
    {"id": 508, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 41, "codigo_protocolo": "ARK-0508-GTH"},
    {"id": 509, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 58, "codigo_protocolo": "ARK-0509-GTH"},
    {"id": 510, "setor": "Founders' Island", "ameaca": "HACKEAMENTO DE DRONE", "acao_recomendada": "SUPORTE AÉREO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 75, "codigo_protocolo": "ARK-0510-GTH"},
    {"id": 511, "setor": "Founders' Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 92, "codigo_protocolo": "ARK-0511-GTH"},
    {"id": 512, "setor": "Founders' Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 54, "codigo_protocolo": "ARK-0512-GTH"},
    {"id": 513, "setor": "Founders' Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 71, "codigo_protocolo": "ARK-0513-GTH"},
    {"id": 514, "setor": "Founders' Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 88, "codigo_protocolo": "ARK-0514-GTH"},
    {"id": 515, "setor": "Founders' Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "RECUO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 50, "codigo_protocolo": "ARK-0515-GTH"},
    {"id": 516, "setor": "Founders' Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "ALTO RISCO DE DERROTA", "confianca_ia": 67, "codigo_protocolo": "ARK-0516-GTH"},
    {"id": 517, "setor": "Founders' Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "OPORTUNIDADE TÁTICA", "confianca_ia": 84, "codigo_protocolo": "ARK-0517-GTH"},
    {"id": 518, "setor": "Founders' Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "NECESSITA REFORÇO", "confianca_ia": 46, "codigo_protocolo": "ARK-0518-GTH"},
    {"id": 519, "setor": "Founders' Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "INTERFERÊNCIA PROVÁVEL", "confianca_ia": 63, "codigo_protocolo": "ARK-0519-GTH"},
    {"id": 520, "setor": "Founders' Island", "ameaca": "DETONAÇÃO DE PERÍMETRO", "acao_recomendada": "FLANCO", "avaliacao": "ZONA CRÍTICA", "confianca_ia": 80, "codigo_protocolo": "ARK-0520-GTH"},
]

# ==============================================================================
# ESTADO GLOBAL & THREAD AUTÔNOMA COM WATCHDOG
# ==============================================================================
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
    "melhorias_ativas": len(MELHORIAS_IA),
    "cenarios_carregados": len(MATRIZ_CENARIOS)
}
lock = threading.Lock()
boot_time = time.time()

def calcular_defcon():
    if stats["total"] < 5:
        return "ELEVADO"
    taxa = stats["taxa_obediencia"]
    if taxa < 40:
        return "PROTOCOLO ÔMEGA"
    elif taxa < 60:
        return "CRÍTICO"
    return "ELEVADO"

def gerar_log_autonoma():
    """Thread em segundo plano que gera logs autônomas infinitamente."""
    global log_counter, ultimo_conselho_idx, streak_tipo, streak_qtd
    while True:
        try:
            time.sleep(random.uniform(2.0, 3.8))
            with lock:
                log_counter += 1
                # Anti-repetição de conselho
                opcoes = [i for i in range(len(CONSELHOS)) if i != ultimo_conselho_idx]
                c_idx = random.choice(opcoes)
                ultimo_conselho_idx = c_idx
                conselho, categoria = CONSELHOS[c_idx]

                # Seleção de cenário da matriz expandida
                cenario = random.choice(MATRIZ_CENARIOS)
                setor = random.choice(SETORES_GOTHAM)
                unidade = random.choice(UNIDADES_MILICIA)

                # Cálculo dinâmico de aceite vs recusa
                aceito = random.random() > 0.44
                status = "ACEITO" if aceito else "RECUSADO"

                if streak_tipo == status:
                    streak_qtd += 1
                else:
                    streak_tipo = status
                    streak_qtd = 1

                if aceito:
                    stats["aceitos"] += 1
                    motivo = random.choice(MOTIVOS_ACEITO)
                else:
                    stats["recusados"] += 1
                    motivo = random.choice(MOTIVOS_RECUSADO)

                stats["total"] += 1
                stats["taxa_obediencia"] = round((stats["aceitos"] / stats["total"]) * 100, 1)
                stats["defcon"] = calcular_defcon()

                timestamp = datetime.now().strftime("%H:%M:%S")
                latencia = f"{random.randint(12, 46)}ms"
                carga_gpu = f"{random.randint(34, 91)}%"
                fps = random.randint(54, 60)

                nova_log = {
                    "id": log_counter,
                    "hora": timestamp,
                    "categoria": categoria,
                    "conselho": conselho,
                    "status": status,
                    "motivo": motivo,
                    "setor": setor,
                    "unidade": unidade,
                    "protocolo": cenario["codigo_protocolo"],
                    "confianca": f"{cenario['confianca_ia']}%",
                    "ip_alvo": LOCAL_IP,
                    "latencia": latencia,
                    "visao_tela": f"FRAME #{random.randint(100000, 999999)} | {fps} FPS | GPU {carga_gpu}"
                }
                logs_buffer.insert(0, nova_log)
                if len(logs_buffer) > 300:
                    logs_buffer.pop()
        except Exception as exc:
            # Watchdog evita que a thread morra
            time.sleep(2.0)

thread_ia = threading.Thread(target=gerar_log_autonoma, daemon=True)
thread_ia.start()

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Skynet_arkham v2.0 // HUD Tático Autônomo</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            background-color: #05080e;
            color: #c9d6e3;
            font-family: 'Courier New', Courier, monospace;
            padding: 14px;
            min-height: 100vh;
        }
        .header {
            border: 1px solid #1e3a5f;
            background: linear-gradient(135deg, #0b1424 0%, #05080e 100%);
            padding: 14px 16px;
            border-radius: 6px;
            margin-bottom: 12px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            box-shadow: 0 0 18px rgba(0, 180, 255, 0.14);
        }
        .title-area h1 {
            color: #00d4ff;
            font-size: 1.3rem;
            letter-spacing: 2px;
            text-shadow: 0 0 10px rgba(0, 212, 255, 0.5);
        }
        .title-area .subtitle {
            font-size: 0.74rem;
            color: #6b8ba4;
            margin-top: 4px;
        }
        .ip-badge {
            background: #0d1d30;
            border: 1px solid #00a8cc;
            padding: 6px 10px;
            border-radius: 4px;
            font-size: 0.72rem;
            color: #7ee8fa;
        }
        .stats-bar {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
            gap: 8px;
            margin-bottom: 12px;
        }
        .stat-card {
            background: #0a101a;
            border: 1px solid #1c2c40;
            border-radius: 6px;
            padding: 9px;
            text-align: center;
        }
        .stat-card .label { font-size: 0.65rem; color: #7a90a6; text-transform: uppercase; }
        .stat-card .value { font-size: 1.15rem; font-weight: bold; margin-top: 4px; }
        .val-total { color: #00d4ff; }
        .val-aceito { color: #00ff88; }
        .val-recusado { color: #ff4757; }
        .val-taxa { color: #ffd166; }
        .controls {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 12px;
            align-items: center;
        }
        .btn {
            background: #0c1726;
            color: #a8c7e0;
            border: 1px solid #264873;
            padding: 6px 12px;
            border-radius: 4px;
            cursor: pointer;
            font-family: inherit;
            font-size: 0.74rem;
        }
        .btn.active, .btn:hover {
            background: #00a8cc;
            color: #04070c;
            font-weight: bold;
        }
        .melhorias-panel {
            display: none;
            background: #070d16;
            border: 1px solid #1f4068;
            border-radius: 6px;
            padding: 12px;
            margin-bottom: 12px;
            max-height: 260px;
            overflow-y: auto;
        }
        .melhorias-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
            gap: 8px;
            margin-top: 8px;
        }
        .melhoria-card {
            background: #0c1524;
            border-left: 3px solid #00ff88;
            padding: 7px 9px;
            border-radius: 4px;
            font-size: 0.72rem;
        }
        .terminal {
            background: #04060b;
            border: 1px solid #1e3a5f;
            border-radius: 6px;
            padding: 10px;
            height: 62vh;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }
        .log-item {
            background: #0b111c;
            border-left: 4px solid #00d4ff;
            padding: 9px 11px;
            border-radius: 4px;
            font-size: 0.82rem;
            line-height: 1.4;
        }
        .log-item.aceito { border-left-color: #00ff88; }
        .log-item.recusado { border-left-color: #ff4757; }
        .log-top {
            display: flex;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 4px;
            font-size: 0.7rem;
            color: #7c96b0;
            margin-bottom: 4px;
        }
        .badge {
            padding: 2px 6px;
            border-radius: 3px;
            font-weight: bold;
            font-size: 0.68rem;
        }
        .badge-aceito { background: rgba(0, 255, 136, 0.15); color: #00ff88; border: 1px solid #00ff88; }
        .badge-recusado { background: rgba(255, 71, 87, 0.15); color: #ff4757; border: 1px solid #ff4757; }
        .log-main { color: #eaf2f8; font-weight: bold; margin-bottom: 4px; }
        .log-sub { color: #8ea5bc; font-size: 0.73rem; }
        .pulse {
            display: inline-block;
            width: 8px;
            height: 8px;
            background: #00ff88;
            border-radius: 50%;
            margin-right: 6px;
            animation: blink 1.2s infinite;
        }
        @keyframes blink { 0%, 100% { opacity: 1; } 50% { opacity: 0.2; } }
    </style>
</head>
<body>
    <div class="header">
        <div class="title-area">
            <h1><span class="pulse"></span>SKYNET_ARKHAM // v2.0</h1>
            <div class="subtitle">20 Melhorias Ativas • {{ cenarios_count }} Cenários Carregados • 40 Conselhos Táticos</div>
        </div>
        <div class="ip-badge">
            IP ALVO: {{ local_ip }} | STATUS: AUTÔNOMO
        </div>
    </div>

    <div class="stats-bar">
        <div class="stat-card">
            <div class="label">Total Conselhos</div>
            <div class="value val-total" id="stat-total">0</div>
        </div>
        <div class="stat-card">
            <div class="label">Aceitos</div>
            <div class="value val-aceito" id="stat-aceitos">0</div>
        </div>
        <div class="stat-card">
            <div class="label">Recusados</div>
            <div class="value val-recusado" id="stat-recusados">0</div>
        </div>
        <div class="stat-card">
            <div class="label">Obediência</div>
            <div class="value val-taxa" id="stat-taxa">0%</div>
        </div>
        <div class="stat-card">
            <div class="label">DEFCON</div>
            <div class="value val-total" id="stat-defcon">ELEVADO</div>
        </div>
    </div>

    <div class="controls">
        <button class="btn active" onclick="setFiltro('TODOS', this)">TODOS</button>
        <button class="btn" onclick="setFiltro('ACEITO', this)">ACEITOS</button>
        <button class="btn" onclick="setFiltro('RECUSADO', this)">RECUSADOS</button>
        <button class="btn" onclick="toggleMelhorias()">VER 20 MELHORIAS DA IA</button>
    </div>

    <div class="melhorias-panel" id="melhorias-panel">
        <div style="color:#00d4ff; font-size:0.82rem; font-weight:bold;">MÓDULOS NEURAIS & 20 MELHORIAS INTEGRADAS (v2.0)</div>
        <div class="melhorias-grid" id="melhorias-grid"></div>
    </div>

    <div class="terminal" id="terminal"></div>

    <script>
        let filtroAtual = 'TODOS';
        let melhoriasCache = [];

        function setFiltro(f, btn) {
            filtroAtual = f;
            document.querySelectorAll('.controls .btn').forEach(b => {
                if (['TODOS','ACEITOS','RECUSADOS'].includes(b.textContent)) b.classList.remove('active');
            });
            btn.classList.add('active');
            atualizarLogs();
        }

        function toggleMelhorias() {
            const p = document.getElementById('melhorias-panel');
            p.style.display = p.style.display === 'block' ? 'none' : 'block';
        }

        async function atualizarLogs() {
            try {
                const res = await fetch('/api/logs');
                const data = await res.json();

                document.getElementById('stat-total').textContent = data.stats.total;
                document.getElementById('stat-aceitos').textContent = data.stats.aceitos;
                document.getElementById('stat-recusados').textContent = data.stats.recusados;
                document.getElementById('stat-taxa').textContent = data.stats.taxa_obediencia + '%';
                document.getElementById('stat-defcon').textContent = data.stats.defcon;

                if (melhoriasCache.length === 0 && data.melhorias) {
                    melhoriasCache = data.melhorias;
                    document.getElementById('melhorias-grid').innerHTML = melhoriasCache.map(m =>
                        `<div class="melhoria-card"><strong>#${m.id} ${m.nome}</strong><br><span style="color:#8ea5bc">${m.desc}</span></div>`
                    ).join('');
                }

                const filtradas = filtroAtual === 'TODOS'
                    ? data.logs
                    : data.logs.filter(l => l.status === filtroAtual);

                const terminal = document.getElementById('terminal');
                terminal.innerHTML = filtradas.map(log => {
                    const cls = log.status === 'ACEITO' ? 'aceito' : 'recusado';
                    const bCls = log.status === 'ACEITO' ? 'badge-aceito' : 'badge-recusado';
                    return `
                        <div class="log-item ${cls}">
                            <div class="log-top">
                                <span>[${log.hora}] #${log.id} • ${log.protocolo} • ${log.categoria} • ${log.setor}</span>
                                <span class="badge ${bCls}">${log.status}</span>
                            </div>
                            <div class="log-main">IA DEU CONSELHO PRO CAVALEIRO DE ARKHAM: "${log.conselho}" — FOI ${log.status}</div>
                            <div class="log-sub">↳ ${log.motivo} | Unidade: ${log.unidade} | Confiança: ${log.confianca} | ${log.visao_tela} | Alvo: ${log.ip_alvo} (${log.latencia})</div>
                        </div>
                    `;
                }).join('');
            } catch (e) {
                console.error("Erro ao buscar logs:", e);
            }
        }
        atualizarLogs();
        setInterval(atualizarLogs, 2000);
    </script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE, local_ip=LOCAL_IP, cenarios_count=len(MATRIZ_CENARIOS))

@app.route("/api/logs")
def api_logs():
    with lock:
        return jsonify({
            "logs": logs_buffer,
            "stats": stats,
            "melhorias": MELHORIAS_IA
        })

@app.route("/api/export")
def api_export():
    with lock:
        return jsonify({
            "projeto": "Skynet_arkham v2.0",
            "ip_alvo": LOCAL_IP,
            "stats": stats,
            "melhorias": MELHORIAS_IA,
            "logs": logs_buffer
        })

@app.route("/health")
def health():
    return jsonify({"status": "ok", "uptime_seconds": int(time.time() - boot_time)})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
