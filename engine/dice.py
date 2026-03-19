"""
engine/dice.py
Système de dés de Conan by Monolith Board Games.

Dés d'attaque (orange) — 6 faces :
  BLANK     — aucun effet
  HIT       — 1 touche
  FURY      — 2 touches (frappe puissante)
  PUSH      — repousse la cible de 1 case
  HIT_PUSH  — 1 touche + repousse
  SHIELD    — 1 bouclier (annule 1 touche en défense uniquement)

Dés de défense (noirs) — 6 faces :
  BLANK     — aucune défense
  SHIELD    — 1 bouclier (annule 1 touche)
  ARMOR     — 2 boucliers (armure)
  SHIELD_ARMOR — 3 boucliers (armure lourde)

Dés jaunes (renforcés) — comme orange, mais 2×HIT et 2×FURY
"""
import random
from enum import Enum
from dataclasses import dataclass


class AttackFace(Enum):
    BLANK     = "blank"
    HIT       = "hit"        # 1 touche
    FURY      = "fury"       # 2 touches
    PUSH      = "push"       # repousse 1 case
    HIT_PUSH  = "hit_push"   # 1 touche + repousse
    SHIELD    = "shield"     # bouclier en attaque (rare)


class DefenseFace(Enum):
    BLANK        = "blank"
    SHIELD       = "shield"       # 1 bouclier
    ARMOR        = "armor"        # 2 boucliers
    SHIELD_ARMOR = "shield_armor" # 3 boucliers


# Dé orange (attaque standard) — probabilités officielles
ORANGE_DIE: list[AttackFace] = [
    AttackFace.BLANK,
    AttackFace.HIT,
    AttackFace.HIT,
    AttackFace.FURY,
    AttackFace.PUSH,
    AttackFace.HIT_PUSH,
]

# Dé jaune (attaque renforcée) — plus agressif
YELLOW_DIE: list[AttackFace] = [
    AttackFace.HIT,
    AttackFace.HIT,
    AttackFace.FURY,
    AttackFace.FURY,
    AttackFace.HIT_PUSH,
    AttackFace.PUSH,
]

# Dé noir (défense)
BLACK_DIE: list[DefenseFace] = [
    DefenseFace.BLANK,
    DefenseFace.BLANK,
    DefenseFace.SHIELD,
    DefenseFace.SHIELD,
    DefenseFace.ARMOR,
    DefenseFace.SHIELD_ARMOR,
]

# Valeurs numériques
ATTACK_VALUES: dict[AttackFace, int] = {
    AttackFace.BLANK:    0,
    AttackFace.PUSH:     0,
    AttackFace.HIT:      1,
    AttackFace.HIT_PUSH: 1,
    AttackFace.FURY:     2,
    AttackFace.SHIELD:   0,   # inutile en attaque
}

DEFENSE_VALUES: dict[DefenseFace, int] = {
    DefenseFace.BLANK:        0,
    DefenseFace.SHIELD:       1,
    DefenseFace.ARMOR:        2,
    DefenseFace.SHIELD_ARMOR: 3,
}

PUSH_FACES = {AttackFace.PUSH, AttackFace.HIT_PUSH}

# Sprites pour chaque face de dé
ATTACK_FACE_SPRITES: dict[AttackFace, str] = {
    AttackFace.BLANK:    "die_attack_blank",
    AttackFace.HIT:      "die_attack_hit",
    AttackFace.FURY:     "die_attack_fury",
    AttackFace.PUSH:     "die_attack_push",
    AttackFace.HIT_PUSH: "die_attack_hit",   # même sprite + push indicator
    AttackFace.SHIELD:   "die_attack_shield",
}

DEFENSE_FACE_SPRITES: dict[DefenseFace, str] = {
    DefenseFace.BLANK:        "die_def_blank",
    DefenseFace.SHIELD:       "die_def_shield",
    DefenseFace.ARMOR:        "die_def_armor",
    DefenseFace.SHIELD_ARMOR: "die_def_armor",
}


@dataclass
class AttackRoll:
    """Résultat d'un lancer de dés d'attaque."""
    faces: list[AttackFace]

    @property
    def hits(self) -> int:
        return sum(ATTACK_VALUES[f] for f in self.faces)

    @property
    def pushes(self) -> int:
        return sum(1 for f in self.faces if f in PUSH_FACES)

    def summary(self) -> str:
        h = self.hits
        p = self.pushes
        parts = []
        if h: parts.append(f"{h} touche{'s' if h > 1 else ''}")
        if p: parts.append(f"{p} repoussé{'s' if p > 1 else ''}")
        return ", ".join(parts) if parts else "raté"


@dataclass
class DefenseRoll:
    """Résultat d'un lancer de dés de défense."""
    faces: list[DefenseFace]

    @property
    def shields(self) -> int:
        return sum(DEFENSE_VALUES[f] for f in self.faces)

    def summary(self) -> str:
        s = self.shields
        return f"{s} bouclier{'s' if s > 1 else ''}" if s else "aucune défense"


def roll_attack(orange: int = 0, yellow: int = 0) -> AttackRoll:
    """Lance les dés d'attaque. orange = dés standards, yellow = dés renforcés."""
    faces = (
        [random.choice(ORANGE_DIE) for _ in range(orange)] +
        [random.choice(YELLOW_DIE) for _ in range(yellow)]
    )
    return AttackRoll(faces)


def roll_defense(black: int = 0) -> DefenseRoll:
    """Lance les dés de défense."""
    faces = [random.choice(BLACK_DIE) for _ in range(black)]
    return DefenseRoll(faces)


@dataclass
class CombatResult:
    """Résultat final d'un combat après résolution."""
    attack:    AttackRoll
    defense:   DefenseRoll
    net_hits:  int    # touches après déduction des boucliers
    net_push:  int    # repoussements nets
    damage:    int    # dommages réels appliqués (min 0)

    @classmethod
    def resolve(cls, attack: AttackRoll, defense: DefenseRoll,
                armor_bonus: int = 0) -> "CombatResult":
        """Calcul du combat : touches - boucliers - armure passive."""
        shields = defense.shields + armor_bonus
        net_hits = max(0, attack.hits - shields)
        return cls(
            attack   = attack,
            defense  = defense,
            net_hits = net_hits,
            net_push = attack.pushes,
            damage   = net_hits,
        )

    def summary(self) -> str:
        return (
            f"Attaque: {self.attack.summary()} | "
            f"Défense: {self.defense.summary()} | "
            f"→ {self.damage} dégât{'s' if self.damage > 1 else ''}"
            + (f", repoussé {self.net_push} case{'s' if self.net_push > 1 else ''}"
               if self.net_push else "")
        )
