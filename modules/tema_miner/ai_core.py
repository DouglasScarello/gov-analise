# v4.2.0 - Blindagem Total (Cache Persistente + Fallback Heurístico)
import json
import logging
import os
import re
import nltk
import streamlit as st
from google import genai
from dotenv import load_dotenv
from typing import Dict, List, Optional
from pathlib import Path

# Carregar variáveis de ambiente
log = logging.getLogger(__name__)

load_dotenv()
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

# SDK: `google-genai`, não `google-generativeai`.
#
# O pacote antigo foi descontinuado e emitia, a cada import, um aviso dizendo
# que todo o suporte havia acabado. Ele também arrastava `grpcio 1.78.1`, que
# está marcado como YANKED no PyPI (o mantenedor o retirou por causar outage).
#
# A mudança de arquitetura: o SDK antigo tinha um objeto `GenerativeModel`
# com estado, criado por chamada; o novo tem um `Client` único que carrega só
# a autenticação, e o modelo vai como parâmetro de cada requisição. Por isso o
# cliente é montado uma vez aqui e reaproveitado.
MODELO = "gemini-2.0-flash"
_cliente = genai.Client(api_key=GOOGLE_API_KEY) if GOOGLE_API_KEY else None

# Configuração de Cache Persistente
CACHE_DIR = Path(__file__).parent.parent.parent / "data" / "cache"
CACHE_FILE = CACHE_DIR / "ai_responses.json"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

def load_persistent_cache() -> Dict:
    if CACHE_FILE.exists():
        try:
            return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            # `except:` nu capturava BaseException, o que inclui
            # KeyboardInterrupt e SystemExit: Ctrl+C durante a leitura do
            # cache era silenciosamente engolido. Ver AUDITORIA #9.
            return {}
    return {}

def save_persistent_cache(cache: Dict):
    try:
        CACHE_FILE.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
    except:
        pass

# Garantir recursos do NLTK
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt', quiet=True)

class AICore:
    """Core de IA para processamento de textos da Câmara."""

    @staticmethod
    def _call_gemini(prompt: str, cache_key: Optional[str] = None) -> str:
        """Helper para chamadas seguras ao Gemini com Cache Persistente."""
        
        # 1. Tentar Cache Persistente (Disco)
        if cache_key:
            full_cache = load_persistent_cache()
            if cache_key in full_cache:
                return full_cache[cache_key]

        # 2. Se não tem chave ou não está no cache, tentar API
        if _cliente is None:
            return None  # sem chave: quem chama decide o que exibir

        try:
            resposta = _cliente.models.generate_content(model=MODELO, contents=prompt)
            resultado = (resposta.text or "").strip()

            # 3. Salvar no Cache se funcionou
            if cache_key and resultado:
                full_cache = load_persistent_cache()
                full_cache[cache_key] = resultado
                save_persistent_cache(full_cache)

            return resultado or None
        except Exception as e:
            # Qualquer falha da API (429, rede, cota) cai aqui. O log importa:
            # sem ele, indisponibilidade da API e ausência de chave viravam o
            # mesmo silêncio, e era impossível saber qual dos dois aconteceu.
            log.warning("[tema_miner] chamada ao Gemini falhou: %s", e)
            return None

    @staticmethod
    def contar_silabas(palavra: str) -> int:
        """Conta sílabas de uma palavra em português, por regra.

        A versão anterior era `len(re.findall(r'[aeiou...]', palavra))` — isso
        conta VOGAL, não sílaba. "pai" tem 2 vogais e 1 sílaba; "água" tem 3 e
        2. O erro não era aleatório: ditongo sempre inflava a contagem, nunca
        reduzia. Como o termo entra na fórmula multiplicado por −84,6, todo
        texto saía classificado como mais difícil do que é — viés de direção
        única, que não se cancela na média.

        Regras aplicadas, em ordem:
        1. `qu`/`gu` antes de e/i: o u é mudo ("quando", "guerra").
        2. Grupos de vogais consecutivas viram UMA sílaba quando formam
           ditongo decrescente (vogal forte + i/u átono) ou nasal (ão, ãe, õe).
        3. Demais grupos contam uma sílaba por vogal (hiato: "po-e-si-a").

        LIMITE CONHECIDO: distinguir ditongo de hiato exige saber onde cai a
        tônica, o que regra sem dicionário não resolve em todos os casos
        ("sa-ú-de" vs "sau-da-de"). Esta implementação acerta os casos comuns
        e erra em ambiguidade de acentuação — ver tests/test_legibilidade.py
        para o gabarito usado. Não é contagem exata, é aproximação declarada.
        """
        if not palavra:
            return 0

        p = palavra.lower()
        # 1. Depois de q/g, o u não abre sílaba — vale tanto quando é mudo
        #    ("guerra", "quilo") quanto quando soa mas forma ditongo crescente
        #    com a vogal seguinte ("água" = á-gua, "quando" = quan-do).
        p = re.sub(r"([qg])u([aeioáéíóóâêô])", r"\1\2", p)

        vogais = "aeiouáéíóúâêîôûãõà"
        grupos = re.findall(f"[{vogais}]+", p)
        if not grupos:
            return 0

        total = 0
        for g in grupos:
            if len(g) == 1:
                total += 1
                continue
            # 2. ditongo decrescente: vogal + i/u sem acento; ou nasal ão/ãe/õe
            silabas_no_grupo = 1
            i = 0
            while i < len(g) - 1:
                atual, prox = g[i], g[i + 1]
                nasal = atual in "ãõ" and prox in "eo"
                decrescente = atual in "aeoáéóâêô" and prox in "iu"
                if nasal or decrescente:
                    i += 2  # os dois formam uma só sílaba
                else:
                    silabas_no_grupo += 1  # hiato: a próxima abre outra sílaba
                    i += 1
            total += silabas_no_grupo
        return total

    # Faixas da adaptação brasileira (Martins et al., 1996 — ICMC/USP São
    # Carlos). A versão anterior usava 5 faixas com cortes em 75/60/50/30, que
    # são as do Flesch ORIGINAL EM INGLÊS: calculava com a fórmula brasileira e
    # interpretava com a régua inglesa.
    #
    # RESSALVA: a referência consultada avisa que estas faixas "ainda não foram
    # conferidas com o texto original de Martins et al. (1996)". São a melhor
    # informação disponível, não verdade estabelecida.
    FAIXAS = [(75, "Fácil"), (50, "Médio"), (25, "Difícil")]
    FONTE_INDICE = (
        "Flesch adaptado ao português do Brasil — Martins, Ghiraldelo, Nunes e "
        "Oliveira Jr. (1996), ICMC/USP São Carlos. Faixas de interpretação não "
        "conferidas contra o texto original."
    )

    @staticmethod
    def nivel_de_legibilidade(score: float) -> str:
        for corte, nome in AICore.FAIXAS:
            if score >= corte:
                return nome
        return "Muito difícil"

    @staticmethod
    def calcular_indice_complexidade(texto: str) -> Dict[str, float]:
        """Índice de Flesch adaptado ao português do Brasil (Martins et al., 1996).

        score = 248,835 − 1,015·(palavras/sentenças) − 84,6·(sílabas/palavras)
        """
        if not texto or len(texto.strip()) < 10:
            return {"score": 0.0, "nivel": "N/A", "fonte": AICore.FONTE_INDICE}

        sentencas = nltk.sent_tokenize(texto)
        palavras = [p for p in nltk.word_tokenize(texto) if p.isalnum()]

        if not palavras or not sentencas:
            return {"score": 0.0, "nivel": "N/A", "fonte": AICore.FONTE_INDICE}

        num_palavras = len(palavras)
        num_sentencas = len(sentencas)
        num_silabas = sum(AICore.contar_silabas(p) for p in palavras)

        asl = num_palavras / num_sentencas
        asw = num_silabas / num_palavras

        flesch = 248.835 - (1.015 * asl) - (84.6 * asw)

        return {
            "score": round(flesch, 2),
            "nivel": AICore.nivel_de_legibilidade(flesch),
            "palavras": num_palavras,
            "sentencas": num_sentencas,
            "silabas": num_silabas,
            "fonte": AICore.FONTE_INDICE,
        }

    @staticmethod
    @st.cache_data(ttl=86400, show_spinner=False)
    def analisar_sentimento_llm(texto: str, dep_id: int) -> Optional[str]:
        """Tom do discurso via LLM. Devolve None quando não há como analisar.

        Antes, sem GOOGLE_API_KEY esta função retornava a constante
        "Técnico (Análise Local)", rotulada no comentário como "fallback
        heurístico" — mas não havia heurística nenhuma, era um `return` fixo.
        Como `.env` é gitignored, quem clona o repositório nunca tem chave:
        na prática **todos os deputados recebiam o mesmo "sentimento"**, e a
        interface exibia isso como se fosse análise individual.

        Devolver None e deixar a interface dizer "indisponível" é pior de
        olhar e melhor de confiar: admite ausência em vez de fabricar
        uniformidade. Ver AUDITORIA_2026-12-01.md #2.
        """
        if not texto:
            return None

        cache_key = f"sentimento_{dep_id}_{hash(texto[:100])}"
        prompt = f"Analise o tom (Técnico/Agressivo/Conciliador) deste discurso: {texto[:1000]}"

        return AICore._call_gemini(prompt, cache_key)

    @staticmethod
    @st.cache_data(ttl=86400, show_spinner=False)
    def sumarizar_perfil_llm(tokens: List[str], dep_id: int) -> str:
        """Gera resumo via API ou Heurística local de tokens."""
        if not tokens: return "Sem dados de produção registrados."
        
        cache_key = f"resumo_{dep_id}"
        prompt = f"Resuma o foco deste parlamentar em 10 palavras: {', '.join(tokens[:20])}"
        
        res = AICore._call_gemini(prompt, cache_key)
        if res: return res
        
        # Fallback Heurístico (DNA Parlamentar Automático)
        # Pega tokens únicos para evitar repetição e filtra os 6 mais relevantes (curados)
        vistos = set()
        top_tokens = []
        for t in tokens:
            t_low = t.lower()
            if t_low not in vistos and len(t) > 4:
                top_tokens.append(t.capitalize())
                vistos.add(t_low)
            if len(top_tokens) >= 6: break

        temas = ", ".join(top_tokens)
        return f"Eixos de Atuação Técnica: {temas}."

    @staticmethod
    @st.cache_data(ttl=86400, show_spinner=False)
    def traduzir_politiques(ementa: str) -> str:
        """Simplifica ementas via API ou retorna a ementa limpa."""
        if not ementa: return "N/A"
        
        cache_key = f"trad_{hash(ementa)}"
        prompt = f"Simplifique esta ementa para um cidadão comum: {ementa}"
        
        res = AICore._call_gemini(prompt, cache_key)
        if res: return res
        
        # Fallback: Apenas limpa a ementa (remove o cabeçalho técnico comum)
        clean = re.sub(r'^(Altera|Dispõe sobre|Cria|Institui)\s+', '', ementa, flags=re.IGNORECASE)
        return clean[:150] + "..." if len(clean) > 150 else clean
