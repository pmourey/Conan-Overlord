"""
engine/overlord.py
Modèle de l'Overlord (joueur adverse) et de ses créatures.

Plateau de l'Overlord :
  - Rivière de gems : jauge principale de ressources
  - Réserves d'ennemis : groupes de figurines disponibles
  - Deck d'événements : cartes modifiant le tour de l'Overlord
  - Tuiles de remplacement : placards secrets

Mécanisme de la Rivière :
  Au début de chaque tour de l'Overlord, les gems avancent d'une case
  vers la gauche. Les gems qui atteignent la sortie sont dépensées.
  L'Overlord peut payer des actions en "poussant" des gems dans la rivière.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .board import Board


class EnemyType(Enum):
    GUARD    = "guard"
    ARCHER   = "archer"
    SOLDIER  = "soldier"
    BRUTE    = "brute"
    SORCERER = "sorcerer"
    BOSS     = "boss"


class EnemyStatus(Enum):
    ACTIVE  = "active"
    STUNNED = "stunned"
    DEAD    = "dead"


class ActivationMode(Enum):
    """Comportement de l'ennemi lors de son activation."""
    AGGRESSIVE  = "aggressive"   # avance et attaque
    DEFENSIVE   = "defensive"    # garde sa position, attaque si adjacent
    PATROL      = "patrol"       # suit un chemin prédéfini
    RANGED      = "ranged"       # tir à distance, fuite si trop proche
    BOSS        = "boss"         # comportement spécial boss


@dataclass
class EnemyTemplate:
    """Définition statique d'un type d'ennemi."""
    type:            EnemyType
    name:            str
    sprite_key:      str
    max_hp:          int
    armor_passive:   int       # boucliers passifs gratuits
    attack_orange:   int       # dés orange
    attack_yellow:   int       # dés jaune
    defense_black:   int       # dés noirs
    attack_range:    int       # portée (1 = mêlée)
    movement:        int       # cases par activation
    activation_cost: int       # gems Overlord nécessaires
    activation_mode: ActivationMode = ActivationMode.AGGRESSIVE
    is_boss:         bool = False
    flavor: str = ""


ENEMY_TEMPLATES: dict[EnemyType, EnemyTemplate] = {
    EnemyType.GUARD: EnemyTemplate(
        EnemyType.GUARD, "Garde", "enemy_guard",
        max_hp=3, armor_passive=0,
        attack_orange=1, attack_yellow=0, defense_black=1,
        attack_range=1, movement=3, activation_cost=2,
        activation_mode=ActivationMode.AGGRESSIVE,
        flavor="Soldat de base de l'Overlord."
    ),
    EnemyType.ARCHER: EnemyTemplate(
        EnemyType.ARCHER, "Archer", "enemy_archer",
        max_hp=2, armor_passive=0,
        attack_orange=2, attack_yellow=0, defense_black=1,
        attack_range=5, movement=2, activation_cost=2,
        activation_mode=ActivationMode.RANGED,
        flavor="Tir précis depuis la distance."
    ),
    EnemyType.SOLDIER: EnemyTemplate(
        EnemyType.SOLDIER, "Soldat d'Élite", "enemy_soldier",
        max_hp=4, armor_passive=1,
        attack_orange=2, attack_yellow=0, defense_black=2,
        attack_range=1, movement=3, activation_cost=3,
        activation_mode=ActivationMode.AGGRESSIVE,
        flavor="Garde d'élite équipé d'armure."
    ),
    EnemyType.BRUTE: EnemyTemplate(
        EnemyType.BRUTE, "Brute", "enemy_brute",
        max_hp=6, armor_passive=0,
        attack_orange=2, attack_yellow=1, defense_black=1,
        attack_range=1, movement=2, activation_cost=4,
        activation_mode=ActivationMode.AGGRESSIVE,
        flavor="Combattant massif au coup dévastateur."
    ),
    EnemyType.SORCERER: EnemyTemplate(
        EnemyType.SORCERER, "Sorcier", "enemy_sorcerer",
        max_hp=3, armor_passive=0,
        attack_orange=1, attack_yellow=1, defense_black=1,
        attack_range=4, movement=2, activation_cost=3,
        activation_mode=ActivationMode.RANGED,
        flavor="Lance des sorts à distance."
    ),
    EnemyType.BOSS: EnemyTemplate(
        EnemyType.BOSS, "Commandant", "enemy_boss",
        max_hp=10, armor_passive=2,
        attack_orange=3, attack_yellow=1, defense_black=3,
        attack_range=1, movement=3, activation_cost=6,
        activation_mode=ActivationMode.BOSS,
        is_boss=True,
        flavor="Chef des forces ennemies."
    ),
}


@dataclass
class Enemy:
    """Instance d'un ennemi sur le plateau."""
    id: str                          # unique id, ex: "guard_1"
    template: EnemyTemplate
    hp: int = -1
    status: EnemyStatus = EnemyStatus.ACTIVE
    position: tuple[int, int] = (0, 0)
    facing: str = "south"            # orientation (pour le sprite)
    patrol_path: list[tuple[int, int]] = field(default_factory=list)
    patrol_idx: int = 0
    activated_this_turn: bool = False

    def __post_init__(self):
        if self.hp == -1:
            self.hp = self.template.max_hp

    @property
    def name(self) -> str:
        return self.template.name

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    @property
    def is_boss(self) -> bool:
        return self.template.is_boss

    def take_damage(self, amount: int) -> str:
        self.hp = max(0, self.hp - amount)
        if self.hp == 0:
            self.status = EnemyStatus.DEAD
        return f"{self.name} [{self.id}] reçoit {amount} dégâts (PV: {self.hp}/{self.template.max_hp})"

    def stun(self):
        if self.status == EnemyStatus.ACTIVE:
            self.status = EnemyStatus.STUNNED

    def recover(self):
        if self.status == EnemyStatus.STUNNED:
            self.status = EnemyStatus.ACTIVE
        self.activated_this_turn = False


@dataclass
class EventCard:
    """Carte événement de l'Overlord."""
    id: str
    name: str
    description: str
    effect_id: str
    flavor: str = ""


OVERLORD_EVENTS: list[EventCard] = [
    EventCard("reinforce", "Renforts !",
              "L'Overlord place 2 gardes sur leur case de départ.",
              "spawn_guards",
              flavor="De nouveaux gardes arrivent en courant."),
    EventCard("rally", "Ralliement",
              "Tous les ennemis étourdis récupèrent.",
              "recover_all",
              flavor="Le commandant relève ses troupes."),
    EventCard("ambush", "Embuscade",
              "1 archer se téléporte dans la case la plus proche d'un héros.",
              "teleport_archer",
              flavor="Une flèche siffle depuis l'ombre."),
    EventCard("fury", "Fureur de l'Overlord",
              "Tous les ennemis actifs gagnent +1 dé jaune ce tour.",
              "enemy_fury",
              flavor="Une rage primitive s'empare des gardes."),
    EventCard("trap_trigger", "Piège !",
              "Tous les pièges actifs se déclenchent sur les héros présents.",
              "trigger_traps",
              flavor="Un clic sinistre résonne dans le couloir."),
    EventCard("alarm", "Alarme !",
              "L'Overlord gagne 2 gems supplémentaires ce tour.",
              "overlord_gems+2",
              flavor="Les gardes sont en alerte maximale."),
]


@dataclass
class OverlordBoard:
    """
    Plateau de l'Overlord — gère la rivière de gems, les ennemis et les événements.
    """
    is_ai: bool = True                # False = joueur humain contrôle l'Overlord

    # Rivière de gems (liste de slots, chaque True = gem présente)
    river_size: int = 10
    river: list[bool] = field(default_factory=list)
    max_gems_per_turn: int = 5       # gems gagnées par tour

    # Réserves d'ennemis (non déployés)
    reserves: dict[str, int] = field(default_factory=dict)

    # Ennemis actifs sur le plateau
    enemies: dict[str, Enemy] = field(default_factory=dict)

    # Deck d'événements
    event_deck: list[EventCard] = field(default_factory=list)
    discard: list[EventCard] = field(default_factory=list)

    # Gems utilisables ce tour
    available_gems: int = 0

    # Méta Overlord
    kill_count: int = 0              # héros tués
    turn_count: int = 0

    def __post_init__(self):
        import random
        if not self.river:
            self.river = [False] * self.river_size
        if not self.event_deck:
            self.event_deck = list(OVERLORD_EVENTS)
            random.shuffle(self.event_deck)

    def start_of_turn(self) -> int:
        """
        Début du tour de l'Overlord :
        avance la rivière, calcule les gems disponibles.
        Retourne le nombre de gems disponibles ce tour.
        """
        import random
        self.turn_count += 1

        # Avance la rivière : les gems à droite glissent vers la gauche
        gems_released = sum(1 for g in self.river[:3] if g)
        self.available_gems = gems_released + random.randint(1, 3)

        # Recharge la rivière
        new_river = [False] * self.river_size
        for i in range(self.river_size - 1, -1, -1):
            if i < self.max_gems_per_turn:
                new_river[i] = True
        self.river = new_river

        # Récupération des ennemis étourdis
        for enemy in self.enemies.values():
            enemy.recover()

        return self.available_gems

    def pay_gems(self, cost: int) -> bool:
        """Dépense des gems. Retourne False si insuffisant."""
        if self.available_gems >= cost:
            self.available_gems -= cost
            return True
        return False

    def spawn_enemy(self, enemy_type: EnemyType, position: tuple[int, int],
                    patrol_path: Optional[list] = None) -> Enemy:
        """Déploie un ennemi depuis les réserves."""
        template = ENEMY_TEMPLATES[enemy_type]
        eid_base = enemy_type.value
        eid = f"{eid_base}_{len([e for e in self.enemies if e.startswith(eid_base)]) + 1}"
        enemy = Enemy(
            id=eid,
            template=template,
            position=position,
            patrol_path=patrol_path or [],
        )
        self.enemies[eid] = enemy
        return enemy

    def remove_dead_enemies(self) -> list[str]:
        """Retire les ennemis morts. Retourne leurs ids."""
        dead = [eid for eid, e in self.enemies.items() if not e.is_alive]
        for eid in dead:
            del self.enemies[eid]
        return dead

    def draw_event(self) -> Optional[EventCard]:
        """Tire une carte événement."""
        import random
        if not self.event_deck:
            self.event_deck = self.discard
            self.discard = []
            random.shuffle(self.event_deck)
        if self.event_deck:
            card = self.event_deck.pop()
            self.discard.append(card)
            return card
        return None

    def alive_enemies(self) -> list[Enemy]:
        return [e for e in self.enemies.values() if e.is_alive]

    def active_enemies(self) -> list[Enemy]:
        return [e for e in self.enemies.values()
                if e.is_alive and e.status == EnemyStatus.ACTIVE]


def build_overlord_for_scenario(scenario_data: dict) -> OverlordBoard:
    """Construit le plateau Overlord depuis les données du scénario."""
    board = OverlordBoard(
        is_ai=True,
        river_size=scenario_data.get("river_size", 10),
        max_gems_per_turn=scenario_data.get("overlord_gems_per_turn", 5),
    )
    board.reserves = dict(scenario_data.get("enemy_reserves", {}))
    return board
