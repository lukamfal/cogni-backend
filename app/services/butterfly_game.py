"""Pegue a Borboleta: reflexo e atenção.

Borboletas e abelhas aparecem nas flores de um jardim, uma de cada vez. A pessoa
toca nas borboletas o mais rápido que puder e deixa as abelhas irem embora.
Treina o reflexo e também o "segurar o impulso" (não tocar quando não deve).

O servidor sorteia a sequência e a guarda. No fim, o app manda, para cada bicho,
em quanto tempo a pessoa tocou (ou que não tocou), e o servidor calcula o placar.
"""
import random

from app.models.game_session import Difficulty

DIFFICULTY_CONFIG = {
    # events: quantos bichos aparecem; bee_ratio: parte deles que é abelha;
    # show_ms: quanto tempo cada bicho fica na flor; gap_ms: espera até o próximo;
    # flowers: flores no jardim (onde os bichos podem aparecer).
    Difficulty.EASY:   {"events": 16, "bee_ratio": 0.25, "show_ms": 1800, "gap_ms": (700, 1300), "flowers": 6},
    Difficulty.MEDIUM: {"events": 20, "bee_ratio": 0.30, "show_ms": 1400, "gap_ms": (600, 1100), "flowers": 9},
    Difficulty.HARD:   {"events": 24, "bee_ratio": 0.35, "show_ms": 1000, "gap_ms": (450, 900),  "flowers": 12},
}

BUTTERFLY, BEE = "borboleta", "abelha"

# Tempo humano mais rápido aceito. Abaixo disso é chute ou automação.
MIN_HUMAN_REACTION_MS = 150
# Folga para o atraso da tela ao medir o tempo do toque.
TOLERANCE_MS = 150


def generate(difficulty: Difficulty) -> dict:
    cfg = DIFFICULTY_CONFIG[difficulty]
    rng = random.SystemRandom()
    total = cfg["events"]
    bees = round(total * cfg["bee_ratio"])
    kinds = [BEE] * bees + [BUTTERFLY] * (total - bees)
    rng.shuffle(kinds)
    # O primeiro é sempre borboleta, para a pessoa entender o jogo começando certo.
    if kinds[0] == BEE:
        swap = kinds.index(BUTTERFLY)
        kinds[0], kinds[swap] = kinds[swap], kinds[0]

    events, last_flower = [], -1
    for kind in kinds:
        # Nunca na mesma flor duas vezes seguidas: assim fica claro que é um bicho novo.
        flower = rng.choice([f for f in range(cfg["flowers"]) if f != last_flower])
        last_flower = flower
        events.append({"kind": kind, "flower": flower, "delay_ms": rng.randint(*cfg["gap_ms"])})

    return {
        "flowers": cfg["flowers"],
        "show_ms": cfg["show_ms"],
        "events": events,
    }


def min_duration_seconds(events: list[dict]) -> float:
    """Tempo mínimo de um jogo de verdade: a soma das esperas entre um bicho e outro."""
    return sum(e.get("delay_ms", 0) for e in events) / 1000


def evaluate(taps: object, events: list[dict], show_ms: int) -> dict:
    """Confere os toques que o app mandou (um por bicho: milissegundos, ou nada se não tocou)."""
    if not isinstance(taps, list):
        taps = []
    hits = rejections = stings = 0
    hit_times = []
    for i, event in enumerate(events):
        tap = taps[i] if i < len(taps) else None
        tapped = isinstance(tap, (int, float)) and not isinstance(tap, bool)
        if event["kind"] == BEE:
            if tapped:
                stings += 1
            else:
                rejections += 1
        elif tapped and MIN_HUMAN_REACTION_MS <= tap <= show_ms + TOLERANCE_MS:
            hits += 1
            hit_times.append(float(tap))
    return {
        "hits": hits,
        "rejections": rejections,
        "stings": stings,
        "correct": hits + rejections,
        "avg_ms": sum(hit_times) / len(hit_times) if hit_times else None,
    }


def calculate_score(result: dict, difficulty: Difficulty) -> int:
    multipliers = {Difficulty.EASY: 1, Difficulty.MEDIUM: 1.5, Difficulty.HARD: 2}
    base = result["hits"] * 10 + result["rejections"] * 8 - result["stings"] * 5
    # Bônus de reflexo: até 60 pontos para quem toca perto de 300ms, zero acima de 900ms.
    avg = result["avg_ms"]
    speed_bonus = max(0, int((900 - max(avg, 300)) / 10)) if avg is not None else 0
    return max(0, int((base + speed_bonus) * multipliers[difficulty]))
