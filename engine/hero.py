"""
engine/hero.py
Modèle des héros joueurs pour Conan by Monolith.

Système de gems (jetons d'action) :
  Chaque héros possède 3 rangées de gems sur son plateau personnel :
    - Mouvement  (vert)  : déplacement case par case
    - Mêlée      (rouge) : attaque au contact
    - Distance   (bleu)  : attaque à portée

  De plus, chaque héros a :
    - Points de Vie (PV) : morts si 0
    - Endurance : récupération de gems (perd si surmené)
    - Réserve d'armure passive : boucliers défensifs gratuits
    - Équipement : objets et sorts modifiant les capacités
    - Compétences : pouvoirs spéciaux passifs/actifs

Action "Se Reposer" : récupère TOUTES les gems d'une rangée choisie.
  Mais si endurance = 0, la rangée reste partiellement vide.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class GemType(Enum):
    MOVEMENT = "movement"
    MELEE    = "melee"
    RANGED   = "ranged"


class HeroStatus(Enum):
    ACTIVE  = "active"
    STUNNED = "stunned"   # perd son tour
    DEAD    = "dead"


@dataclass
class Equipment:
    id: str
    name: str
    description: str
    slot: str                   # "hand1", "hand2", "armor", "item"
    # Modificateurs
    attack_orange_bonus: int = 0
    attack_yellow_bonus: int = 0
    defense_bonus:       int = 0
    armor_bonus:         int = 0     # boucliers passifs gratuits
    movement_bonus:      int = 0
    range_bonus:         int = 0     # portée de l'attaque à distance
    gem_cost:            int = 0     # gems nécessaires pour activer
    gem_type_required: Optional[GemType] = None
    sprite_key: str = "tile_treasure"

    def __str__(self) -> str:
        return self.name


# Équipements pré-définis
EQUIPMENT_DB: dict[str, Equipment] = {
    "sword": Equipment(
        "sword", "Épée", "Arme de mêlée standard",
        slot="hand1", attack_orange_bonus=2, gem_cost=1,
        gem_type_required=GemType.MELEE, sprite_key="icon_melee"
    ),
    "axe": Equipment(
        "axe", "Hache de Guerre",
        "Attaque puissante : +1 dé jaune, -1 bouclier défenseur",
        slot="hand1", attack_orange_bonus=1, attack_yellow_bonus=1,
        gem_cost=2, gem_type_required=GemType.MELEE, sprite_key="icon_melee"
    ),
    "shield_item": Equipment(
        "shield_item", "Bouclier",
        "Défense renforcée : +2 boucliers passifs",
        slot="hand2", defense_bonus=1, armor_bonus=2,
        gem_cost=0, sprite_key="icon_armor"
    ),
    "bow": Equipment(
        "bow", "Arc", "Attaque à distance, portée 5",
        slot="hand1", attack_orange_bonus=1, range_bonus=5,
        gem_cost=1, gem_type_required=GemType.RANGED, sprite_key="icon_ranged"
    ),
    "light_armor": Equipment(
        "light_armor", "Armure Légère", "+1 bouclier passif",
        slot="armor", armor_bonus=1, movement_bonus=-0,
        gem_cost=0, sprite_key="icon_armor"
    ),
    "heavy_armor": Equipment(
        "heavy_armor", "Armure Lourde", "+2 boucliers passifs, -1 gem mouvement",
        slot="armor", armor_bonus=2, movement_bonus=-1,
        gem_cost=0, sprite_key="icon_armor"
    ),
    "torch": Equipment(
        "torch", "Torche", "Révèle les cases adjacentes dans le noir",
        slot="item", gem_cost=0, sprite_key="icon_move"
    ),
    "healing_potion": Equipment(
        "healing_potion", "Potion de Soin", "Restaure 3 PV",
        slot="item", gem_cost=1, gem_type_required=GemType.MOVEMENT,
        sprite_key="icon_heart"
    ),
}


@dataclass
class Skill:
    id: str
    name: str
    description: str
    passive: bool = True          # False = actif (coûte des gems)
    gem_cost: int = 0
    gem_type: Optional[GemType] = None
    effect_id: str = ""           # identifiant résolu dans game.py


HERO_SKILLS: dict[str, list[Skill]] = {
    "conan": [
        Skill("berserk", "Fureur Bestiale",
              "Les FURY rapportent 3 touches au lieu de 2", passive=True),
        Skill("fearless", "Intrépide",
              "Immunise contre l'effet Stunned", passive=True),
        Skill("charge", "Charge",
              "Dépense 2 gems mouvement pour ajouter 1 dé jaune en mêlée",
              passive=False, gem_cost=2, gem_type=GemType.MOVEMENT,
              effect_id="charge_bonus"),
    ],
    "shevatas": [
        Skill("backstab", "Coup dans le Dos",
              "+2 dés orange si attaque de dos (LdV depuis derrière)",
              passive=False, gem_cost=1, gem_type=GemType.MELEE,
              effect_id="backstab"),
        Skill("acrobat", "Acrobate",
              "Peut traverser les cases occupées par des alliés", passive=True),
        Skill("lockpick", "Crochetage",
              "Ouvre une porte sans coût gem",
              passive=False, gem_cost=0, effect_id="open_door"),
    ],
    "hadrathus": [
        Skill("healing_prayer", "Prière de Guérison",
              "Restaure 2 PV à un allié adjacent",
              passive=False, gem_cost=2, gem_type=GemType.RANGED,
              effect_id="heal_ally"),
        Skill("warding", "Protection Mystique",
              "+1 bouclier passif pour tous les alliés adjacents", passive=True),
        Skill("banish", "Bannissement",
              "Retire 1 ennemi de la carte si PV ≤ 2",
              passive=False, gem_cost=3, gem_type=GemType.RANGED,
              effect_id="banish_enemy"),
    ],
    "ymira": [
        Skill("diplomat", "Diplomate",
              "Peut parler à des PNJ sans dépenser de gems", passive=True),
        Skill("inspiration", "Inspiration",
              "+1 gem mouvement à un allié adjacent",
              passive=False, gem_cost=1, gem_type=GemType.MOVEMENT,
              effect_id="inspire_ally"),
    ],
}


@dataclass
class GemRow:
    """Une rangée de gems d'action (mouvement, mêlée ou distance)."""
    gem_type: GemType
    max_gems: int
    current: int = -1   # -1 = initialisé à max

    def __post_init__(self):
        if self.current == -1:
            self.current = self.max_gems

    @property
    def available(self) -> int:
        return self.current

    @property
    def is_exhausted(self) -> bool:
        return self.current == 0

    def spend(self, count: int = 1) -> bool:
        """Dépense des gems. Retourne False si insuffisant."""
        if self.current >= count:
            self.current -= count
            return True
        return False

    def rest(self, endurance_available: int) -> int:
        """
        Récupère les gems de cette rangée grâce au repos.
        Retourne l'endurance consommée.
        """
        needed = self.max_gems - self.current
        recovered = min(needed, endurance_available)
        self.current += recovered
        return recovered


@dataclass
class Hero:
    id: str
    name: str
    sprite_key: str

    # Stats de base
    max_hp: int
    max_endurance: int
    armor_passive: int = 0    # boucliers gratuits en défense

    # Rangées de gems
    movement_row: GemRow = field(default_factory=lambda: GemRow(GemType.MOVEMENT, 5))
    melee_row:    GemRow = field(default_factory=lambda: GemRow(GemType.MELEE,    4))
    ranged_row:   GemRow = field(default_factory=lambda: GemRow(GemType.RANGED,   3))

    # Dés de base (sans équipement)
    base_attack_orange: int = 2
    base_attack_yellow: int = 0
    base_defense_black: int = 2
    attack_range:       int = 1    # 1 = mêlée uniquement

    # État courant
    hp: int = -1
    endurance: int = -1
    status: HeroStatus = HeroStatus.ACTIVE

    # Inventaire
    equipment: dict[str, Optional[Equipment]] = field(default_factory=dict)
    skills: list[Skill] = field(default_factory=list)

    # Position (gérée par Board)
    position: tuple[int, int] = (0, 0)

    def __post_init__(self):
        if self.hp == -1:
            self.hp = self.max_hp
        if self.endurance == -1:
            self.endurance = self.max_endurance
        if not self.equipment:
            self.equipment = {"hand1": None, "hand2": None, "armor": None, "item": None}

    # ------------------------------------------------------------------
    # Gems
    # ------------------------------------------------------------------
    def get_row(self, gem_type: GemType) -> GemRow:
        return {
            GemType.MOVEMENT: self.movement_row,
            GemType.MELEE:    self.melee_row,
            GemType.RANGED:   self.ranged_row,
        }[gem_type]

    def can_spend(self, gem_type: GemType, count: int = 1) -> bool:
        return self.get_row(gem_type).available >= count

    def spend_gems(self, gem_type: GemType, count: int = 1) -> bool:
        return self.get_row(gem_type).spend(count)

    def rest_row(self, gem_type: GemType) -> str:
        row = self.get_row(gem_type)
        needed  = row.max_gems - row.current
        endurance_cost = max(0, needed - 1)   # 1ere gem gratuite
        actual  = row.rest(self.endurance + 1)
        self.endurance = max(0, self.endurance - max(0, actual - 1))
        return (f"{self.name} se repose ({gem_type.value}) : "
                f"+{actual} gems, endurance → {self.endurance}")

    # ------------------------------------------------------------------
    # Combat
    # ------------------------------------------------------------------
    @property
    def total_attack_orange(self) -> int:
        bonus = sum(e.attack_orange_bonus for e in self.equipment.values() if e)
        return self.base_attack_orange + bonus

    @property
    def total_attack_yellow(self) -> int:
        bonus = sum(e.attack_yellow_bonus for e in self.equipment.values() if e)
        return self.base_attack_yellow + bonus

    @property
    def total_defense_black(self) -> int:
        bonus = sum(e.defense_bonus for e in self.equipment.values() if e)
        return self.base_defense_black + bonus

    @property
    def total_armor_passive(self) -> int:
        bonus = sum(e.armor_bonus for e in self.equipment.values() if e)
        return self.armor_passive + bonus

    @property
    def total_attack_range(self) -> int:
        bonus = max((e.range_bonus for e in self.equipment.values() if e), default=0)
        return max(self.attack_range, bonus if bonus else self.attack_range)

    @property
    def move_bonus(self) -> int:
        bonus = sum(e.movement_bonus for e in self.equipment.values() if e)
        return bonus

    # ------------------------------------------------------------------
    # PV et états
    # ------------------------------------------------------------------
    def take_damage(self, amount: int) -> str:
        self.hp = max(0, self.hp - amount)
        if self.hp == 0:
            self.status = HeroStatus.DEAD
        return f"{self.name} reçoit {amount} dégâts (PV: {self.hp}/{self.max_hp})"

    def heal(self, amount: int) -> str:
        old = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        healed = self.hp - old
        return f"{self.name} récupère {healed} PV (PV: {self.hp}/{self.max_hp})"

    def stun(self) -> str:
        if HeroStatus.ACTIVE == self.status:
            self.status = HeroStatus.STUNNED
        return f"{self.name} est étourdi !"

    def recover_stun(self):
        if self.status == HeroStatus.STUNNED:
            self.status = HeroStatus.ACTIVE

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    @property
    def is_active(self) -> bool:
        return self.status == HeroStatus.ACTIVE

    def equip(self, equipment: Equipment) -> str:
        slot = equipment.slot
        old  = self.equipment.get(slot)
        self.equipment[slot] = equipment
        return (f"{self.name} équipe {equipment.name}"
                + (f" (remplace {old.name})" if old else ""))

    def has_skill(self, skill_id: str) -> bool:
        return any(s.id == skill_id for s in self.skills)

    def gem_summary(self) -> str:
        return (f"M:{self.movement_row.current}/{self.movement_row.max_gems} "
                f"⚔:{self.melee_row.current}/{self.melee_row.max_gems} "
                f"🏹:{self.ranged_row.current}/{self.ranged_row.max_gems}")

    def full_status(self) -> str:
        return (f"{self.name} | PV:{self.hp}/{self.max_hp} | "
                f"End:{self.endurance}/{self.max_endurance} | "
                f"Gems [{self.gem_summary()}]")


# -----------------------------------------------------------------------
# Factory : créer les héros officiels du jeu de base
# -----------------------------------------------------------------------

def create_conan() -> Hero:
    h = Hero(
        id="conan", name="Conan", sprite_key="hero_conan",
        max_hp=14, max_endurance=4, armor_passive=0,
        movement_row=GemRow(GemType.MOVEMENT, 6),
        melee_row=GemRow(GemType.MELEE, 5),
        ranged_row=GemRow(GemType.RANGED, 2),
        base_attack_orange=3, base_attack_yellow=1, base_defense_black=2,
        attack_range=1,
    )
    h.skills = HERO_SKILLS.get("conan", [])
    h.equip(EQUIPMENT_DB["sword"])
    h.equip(EQUIPMENT_DB["light_armor"])
    return h


def create_shevatas() -> Hero:
    h = Hero(
        id="shevatas", name="Shevatas", sprite_key="hero_shevatas",
        max_hp=10, max_endurance=5, armor_passive=0,
        movement_row=GemRow(GemType.MOVEMENT, 7),
        melee_row=GemRow(GemType.MELEE, 3),
        ranged_row=GemRow(GemType.RANGED, 4),
        base_attack_orange=2, base_attack_yellow=0, base_defense_black=1,
        attack_range=1,
    )
    h.skills = HERO_SKILLS.get("shevatas", [])
    h.equip(EQUIPMENT_DB["bow"])
    return h


def create_hadrathus() -> Hero:
    h = Hero(
        id="hadrathus", name="Hadrathus", sprite_key="hero_hadrathus",
        max_hp=9, max_endurance=6, armor_passive=1,
        movement_row=GemRow(GemType.MOVEMENT, 4),
        melee_row=GemRow(GemType.MELEE, 2),
        ranged_row=GemRow(GemType.RANGED, 5),
        base_attack_orange=1, base_attack_yellow=0, base_defense_black=2,
        attack_range=4,
    )
    h.skills = HERO_SKILLS.get("hadrathus", [])
    return h


def create_ymira() -> Hero:
    h = Hero(
        id="ymira", name="Ymira", sprite_key="hero_ymira",
        max_hp=8, max_endurance=5, armor_passive=0,
        movement_row=GemRow(GemType.MOVEMENT, 5),
        melee_row=GemRow(GemType.MELEE, 2),
        ranged_row=GemRow(GemType.RANGED, 3),
        base_attack_orange=1, base_attack_yellow=0, base_defense_black=1,
        attack_range=3,
    )
    h.skills = HERO_SKILLS.get("ymira", [])
    return h


HERO_FACTORIES = {
    "conan":     create_conan,
    "shevatas":  create_shevatas,
    "hadrathus": create_hadrathus,
    "ymira":     create_ymira,
}


def create_hero(hero_id: str) -> Hero:
    factory = HERO_FACTORIES.get(hero_id)
    if not factory:
        raise ValueError(f"Héros inconnu : {hero_id}")
    return factory()
