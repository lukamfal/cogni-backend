"""Ache o Pirata: em cada cena há várias pessoas e um pirata escondido no meio.

O pirata é a única pessoa com chapéu de pirata (com caveira) E tapa-olho. Nos níveis
mais difíceis aparecem pessoas parecidas (só o chapéu, ou só o tapa-olho), para a
pessoa prestar atenção nos detalhes.

O servidor monta as cenas e guarda qual figura é o pirata em cada uma. No fim, o app
manda qual figura foi tocada em cada cena e o servidor confere: o placar não depende
do que o app diz que acertou.
"""
import random

from app.models.game_session import Difficulty

DIFFICULTY_CONFIG = {
    # figures: pessoas na cena (contando o pirata); grid: colunas x linhas onde elas ficam;
    # lookalikes: quantas pessoas parecidas com o pirata; time_limit: segundos por cena.
    Difficulty.EASY:   {"rounds": 3, "figures": 8,  "grid": (4, 3), "lookalikes": 0, "time_limit": 60},
    Difficulty.MEDIUM: {"rounds": 4, "figures": 14, "grid": (5, 4), "lookalikes": 2, "time_limit": 45},
    Difficulty.HARD:   {"rounds": 5, "figures": 20, "grid": (6, 5), "lookalikes": 4, "time_limit": 35},
}

THEMES = ["praia", "porto", "feira", "navio", "ilha"]
DECOY_HATS = ["nenhum", "bone", "palha", "lenco", "gorro", "cozinheiro"]
FIGURE_RATIO = 1.4  # altura / largura do desenho de cada pessoa
SHIRTS = 6
SKINS = 4

# Ninguém acha o pirata e toca nele em menos tempo que isso; abaixo é automação.
MIN_SECONDS_PER_FIND = 1


def _figure(rng: random.Random, hat: str, patch: bool, x: float, y: float) -> dict:
    return {
        "x": round(x, 2),
        "y": round(y, 2),
        "hat": hat,
        "patch": patch,
        "beard": rng.random() < 0.35,
        "shirt": rng.randrange(SHIRTS),
        "skin": rng.randrange(SKINS),
        "flip": rng.random() < 0.5,
    }


def _scene(rng: random.Random, cfg: dict, theme: str) -> tuple[dict, int]:
    cols, rows = cfg["grid"]
    cell_w, cell_h = 100 / cols, 100 / rows
    cells = rng.sample(range(cols * rows), cfg["figures"])

    # Primeiro o pirata, depois os parecidos, depois as outras pessoas.
    looks = [("pirata", True)]
    for i in range(cfg["lookalikes"]):
        looks.append(("pirata", False) if i % 2 == 0 else ("lenco", True))
    while len(looks) < cfg["figures"]:
        looks.append((rng.choice(DECOY_HATS), False))

    figures = []
    for (hat, patch), cell in zip(looks, cells):
        col, row = cell % cols, cell // cols
        # Um pouco fora do centro da casa, para não parecer uma grade.
        x = (col + 0.5 + rng.uniform(-0.15, 0.15)) * cell_w
        y = (row + 0.5 + rng.uniform(-0.07, 0.07)) * cell_h
        figures.append(_figure(rng, hat, patch, x, y))

    order = list(range(len(figures)))
    rng.shuffle(order)
    shuffled = [figures[i] for i in order]
    pirate_index = order.index(0)
    # A cena é quadrada e cada pessoa é 1,4 vez mais alta que larga: o tamanho cabe na casa
    # sem cortar a cabeça nem os pés.
    size = min(cell_w * 0.8, cell_h * 0.82 / FIGURE_RATIO)
    return {"theme": theme, "size": round(size, 2), "figures": shuffled}, pirate_index


def generate(difficulty: Difficulty) -> tuple[dict, list[int]]:
    """Cenas para o app (sem dizer quem é o pirata) e a posição do pirata em cada uma."""
    cfg = DIFFICULTY_CONFIG[difficulty]
    rng = random.SystemRandom()
    themes = rng.sample(THEMES, cfg["rounds"]) if cfg["rounds"] <= len(THEMES) else [rng.choice(THEMES) for _ in range(cfg["rounds"])]
    scenes, answers = [], []
    for theme in themes:
        scene, answer = _scene(rng, cfg, theme)
        scenes.append(scene)
        answers.append(answer)
    public = {"rounds": cfg["rounds"], "time_limit_seconds": cfg["time_limit"], "scenes": scenes}
    return public, answers


def count_found(picks: object, answers: list[int]) -> int:
    """Quantas cenas tiveram o pirata tocado. `picks` vem do app: um número (ou nada) por cena."""
    if not isinstance(picks, list):
        return 0
    found = 0
    for pick, answer in zip(picks, answers):
        if isinstance(pick, int) and not isinstance(pick, bool) and pick == answer:
            found += 1
    return found


def calculate_score(found: int, rounds: int, wrong_taps: int, duration: int, difficulty: Difficulty) -> int:
    multipliers = {Difficulty.EASY: 1, Difficulty.MEDIUM: 1.5, Difficulty.HARD: 2}
    time_limit = DIFFICULTY_CONFIG[difficulty]["time_limit"]
    base = found * 100
    # Bônus por achar rápido: até 30 pontos por cena, com o tempo medido pelo servidor.
    time_bonus = min(rounds * 30, max(0, rounds * time_limit - duration) // 2) if found else 0
    # Tocar em todo mundo para achar no chute tira um pouco de ponto.
    penalty = max(0, min(wrong_taps, 100)) * 5
    return max(0, int((base + time_bonus - penalty) * multipliers[difficulty]))
