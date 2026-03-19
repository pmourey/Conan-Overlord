"""
engine/game.py
Moteur central du jeu Conan by Monolith.
Gère les phases de tour, les actions des héros et l'état de victoire.
"""
from __future__ import annotations
import random
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional

from .board import Board, TerrainType
from .hero import Hero, GemType
from .overlord import OverlordBoard, Enemy, EnemyType
from .scenario import Scenario, init_game_from_scenario, load_scenario
from .dice import roll_attack, roll_defense, CombatResult
from .ai import OverlordAI


class Phase(Enum):
    HERO_ACTIVATION  = auto()   # le joueur choisit et joue un héros
    OVERLORD_TURN    = auto()   # l'Overlord joue
    SCORING          = auto()   # vérification des objectifs
    END              = auto()   # fin de partie


class GameResult(Enum):
    IN_PROGRESS = "En cours"
    HEROES_WIN  = "Victoire des Héros !"
    OVERLORD_WINS = "Victoire de l'Overlord !"


class HeroActionType(Enum):
    MOVE    = "Déplacement"
    ATTACK  = "Attaque Mêlée"
    SHOOT   = "Tir à Distance"
    SKILL   = "Compétence"
    ITEM    = "Objet"
    REST    = "Se Reposer"
    PICKUP  = "Ramasser"
    PASS    = "Passer"


@dataclass
class LogEntry:
    turn: int
    phase: str
    message: str


@dataclass
class ObjectiveStatus:
    id: str
    completed: bool = False


@dataclass
class GameState:
    """État complet d'une partie."""

    scenario: Scenario
    board: Board
    heroes: dict[str, Hero]
    overlord: OverlordBoard
    ai: OverlordAI
    difficulty: str = "normal"

    # Tour
    turn: int = 1
    phase: Phase = Phase.HERO_ACTIVATION
    active_hero_id: Optional[str] = None
    hero_activation_order: list[str] = field(default_factory=list)
    heroes_activated: list[str] = field(default_factory=list)

    # Objectifs
    objectives: list[ObjectiveStatus] = field(default_factory=list)
    result: GameResult = GameResult.IN_PROGRESS

    # NPC escorteur (Ymira)
    escorted_npc_id: Optional[str] = None
    npc_position: Optional[tuple[int, int]] = None

    # Log
    _log: list[LogEntry] = field(default_factory=list)
    pending_messages: list[str] = field(default_factory=list)

    # Flags temporaires
    _fury_active: bool = False

    @classmethod
    def from_scenario_file(cls, path: str, hero_ids: Optional[list[str]] = None,
                           difficulty: str = "normal",
                           hero_mode: str = "solo") -> "GameState":
        """Factory : charge un scénario et initialise la partie."""
        scenario = load_scenario(path)
        board, heroes, overlord = init_game_from_scenario(
            scenario, chosen_heroes=hero_ids, hero_mode=hero_mode)
        ai = OverlordAI(difficulty=difficulty)
        state = cls(
            scenario=scenario,
            board=board,
            heroes=heroes,
            overlord=overlord,
            ai=ai,
            difficulty=difficulty,
        )
        state._setup_objectives()
        state._setup_hero_order()
        state.log(f"=== {scenario.name} ===")
        state.log(f"Héros : {', '.join(h.name for h in heroes.values())}")
        state.log(f"Difficulté : {difficulty}")
        return state

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------
    def _setup_objectives(self):
        for obj in self.scenario.objectives:
            self.objectives.append(ObjectiveStatus(id=obj["id"]))

    def _setup_hero_order(self):
        self.hero_activation_order = list(self.heroes.keys())
        random.shuffle(self.hero_activation_order)
        if self.hero_activation_order:
            self.active_hero_id = self.hero_activation_order[0]

    # ------------------------------------------------------------------
    # Navigation de phases
    # ------------------------------------------------------------------
    def start_next_hero_activation(self):
        """Passe à l'activation du prochain héros, ou au tour Overlord."""
        remaining = [hid for hid in self.hero_activation_order
                     if hid not in self.heroes_activated]
        if remaining:
            self.active_hero_id = remaining[0]
            self.heroes_activated.append(self.active_hero_id)
        else:
            self.phase = Phase.OVERLORD_TURN

    def run_overlord_turn(self) -> list[str]:
        """Exécute le tour complet de l'IA Overlord."""
        msgs = self.ai.run_turn(self)

        # Réinitialiser buff fury
        if self._fury_active:
            for enemy in self.overlord.enemies.values():
                if enemy.template.attack_yellow > 0:
                    enemy.template.attack_yellow = max(0, enemy.template.attack_yellow - 1)
            self._fury_active = False

        # Nettoyer les morts
        dead = self.overlord.remove_dead_enemies()
        for eid in dead:
            self.log(f"[Overlord] Ennemi retiré : {eid}")

        # Passer au tour suivant
        self.phase = Phase.HERO_ACTIVATION
        self.turn += 1
        self.heroes_activated.clear()
        self._setup_hero_order()

        # Récupérer étourdissement des héros
        for hero in self.heroes.values():
            hero.recover_stun()

        self._check_objectives()
        return msgs

    # ------------------------------------------------------------------
    # Actions des héros
    # ------------------------------------------------------------------
    def active_hero(self) -> Optional[Hero]:
        return self.heroes.get(self.active_hero_id) if self.active_hero_id else None

    def action_move(self, hero_id: str, path: list[tuple[int, int]]) -> str:
        """Déplace un héros le long d'un chemin. Dépense les gems mouvement."""
        hero = self.heroes.get(hero_id)
        if not hero or not hero.is_active:
            return "Action impossible."

        total_cost = self.board.path_cost(path)
        move_bonus = hero.move_bonus
        effective_cost = max(1, total_cost + move_bonus)

        if not hero.can_spend(GemType.MOVEMENT, effective_cost):
            return f"{hero.name}: gems insuffisants (besoin {effective_cost}, disponible {hero.movement_row.current})"

        # Vérifier que le chemin est valide
        for i in range(len(path) - 1):
            if not self.board.can_move(path[i], path[i + 1]):
                return f"{hero.name}: chemin bloqué en {path[i]}"

        dest = path[-1]
        dest_cell = self.board.get(*dest)
        if not dest_cell or dest_cell.is_occupied:
            return f"{hero.name}: case {dest} occupée ou invalide."

        # Déplacement effectif
        self.board.set_occupant(hero.position, None)
        hero.position = dest
        self.board.set_occupant(dest, hero_id)
        hero.spend_gems(GemType.MOVEMENT, effective_cost)

        # Entraîner Ymira si elle est escortée par ce héros
        if self.escorted_npc_id and hero_id in self._escort_assignments():
            self.npc_position = dest

        # Déclencher pièges
        trap_msg = self._check_trap(dest, hero)

        msg = f"{hero.name} se déplace vers {dest} (coût: {effective_cost} gems)"
        if trap_msg:
            msg += f"\n{trap_msg}"
        self.log(msg)
        self._check_objectives()
        return msg

    def action_attack_melee(self, hero_id: str, target_pos: tuple[int, int]) -> str:
        """Attaque de mêlée (1 gem mêlée)."""
        hero = self.heroes.get(hero_id)
        if not hero or not hero.is_active:
            return "Action impossible."

        dist = self.board.distance(hero.position, target_pos)
        if dist > 1:
            return f"{hero.name}: cible trop loin pour la mêlée."

        if not hero.can_spend(GemType.MELEE, 1):
            return f"{hero.name}: plus de gems de mêlée."

        enemy = self._enemy_at(target_pos)
        if not enemy:
            return f"Aucun ennemi en {target_pos}."

        hero.spend_gems(GemType.MELEE, 1)
        atk    = roll_attack(orange=hero.total_attack_orange,
                             yellow=hero.total_attack_yellow)
        defe   = roll_defense(black=enemy.template.defense_black)
        result = CombatResult.resolve(atk, defe, armor_bonus=enemy.template.armor_passive)

        msg_parts = [f"{hero.name} attaque {enemy.name} en mêlée: {result.summary()}"]

        if result.damage > 0:
            dmg_msg = enemy.take_damage(result.damage)
            msg_parts.append(dmg_msg)
            if not enemy.is_alive:
                self.board.set_occupant(target_pos, None)
                msg_parts.append(f"*** {enemy.name} éliminé ! ***")
                self.overlord.remove_dead_enemies()

        if result.net_push > 0:
            push_msg = self._apply_push(enemy, hero.position, result.net_push)
            msg_parts.append(push_msg)

        msg = "\n".join(msg_parts)
        self.log(msg)
        self._check_objectives()
        return msg

    def action_shoot(self, hero_id: str, target_pos: tuple[int, int]) -> str:
        """Attaque à distance (1 gem distance)."""
        hero = self.heroes.get(hero_id)
        if not hero or not hero.is_active:
            return "Action impossible."

        dist = self.board.distance(hero.position, target_pos)
        max_range = hero.total_attack_range
        if max_range <= 1:
            return f"{hero.name}: pas d'arme à distance."
        if dist > max_range:
            return f"{hero.name}: cible hors de portée ({dist} > {max_range})."
        if not self.board.has_line_of_sight(hero.position, target_pos):
            return f"{hero.name}: pas de ligne de vue."
        if not hero.can_spend(GemType.RANGED, 1):
            return f"{hero.name}: plus de gems de distance."

        enemy = self._enemy_at(target_pos)
        if not enemy:
            return f"Aucun ennemi en {target_pos}."

        hero.spend_gems(GemType.RANGED, 1)
        atk    = roll_attack(orange=hero.total_attack_orange, yellow=0)
        defe   = roll_defense(black=enemy.template.defense_black)
        result = CombatResult.resolve(atk, defe, armor_bonus=enemy.template.armor_passive)

        msg_parts = [f"{hero.name} tire sur {enemy.name} (dist: {dist}): {result.summary()}"]
        if result.damage > 0:
            dmg_msg = enemy.take_damage(result.damage)
            msg_parts.append(dmg_msg)
            if not enemy.is_alive:
                self.board.set_occupant(target_pos, None)
                msg_parts.append(f"*** {enemy.name} éliminé ! ***")
                self.overlord.remove_dead_enemies()

        msg = "\n".join(msg_parts)
        self.log(msg)
        return msg

    def action_rest(self, hero_id: str, gem_type_str: str) -> str:
        """Récupère les gems d'une rangée donnée."""
        hero = self.heroes.get(hero_id)
        if not hero or not hero.is_active:
            return "Action impossible."
        gem_type = GemType[gem_type_str.upper()]
        msg = hero.rest_row(gem_type)
        self.log(msg)
        return msg

    def action_pickup(self, hero_id: str) -> str:
        """Ramasse un objet sur la case courante."""
        hero = self.heroes.get(hero_id)
        if not hero:
            return "Héros inconnu."
        cell = self.board.get(*hero.position)
        if not cell or not cell.object_id:
            return f"{hero.name}: aucun objet ici."

        obj_id = cell.object_id
        cell.object_id = None

        # Appliquer l'effet de l'objet
        if obj_id == "healing_potion":
            msg = hero.heal(3)
        elif obj_id == "treasure_chest":
            msg = f"{hero.name} récupère le Trésor !"
            self._complete_objective("optional_treasure")
        else:
            msg = f"{hero.name} récupère : {obj_id}"

        self.log(msg)
        self._check_objectives()
        return msg

    def action_use_skill(self, hero_id: str, skill_id: str, **kwargs) -> str:
        """Active une compétence spéciale."""
        hero = self.heroes.get(hero_id)
        if not hero:
            return "Héros inconnu."
        skill = next((s for s in hero.skills if s.id == skill_id), None)
        if not skill:
            return f"{hero.name}: compétence {skill_id} inconnue."
        if not skill.passive and not hero.can_spend(skill.gem_type, skill.gem_cost):
            return f"{hero.name}: gems insuffisants pour {skill.name}."

        if not skill.passive:
            hero.spend_gems(skill.gem_type, skill.gem_cost)

        return self._resolve_skill(hero, skill, **kwargs)

    def _resolve_skill(self, hero: Hero, skill, **kwargs) -> str:
        eid = skill.effect_id
        if eid == "heal_ally":
            target_id = kwargs.get("target_id")
            target = self.heroes.get(target_id)
            if target and self.board.distance(hero.position, target.position) <= 1:
                msg = target.heal(2)
                self.log(msg)
                return msg
            return "Aucun allié adjacent."
        elif eid == "inspire_ally":
            target_id = kwargs.get("target_id")
            target = self.heroes.get(target_id)
            if target:
                target.movement_row.current = min(
                    target.movement_row.max_gems, target.movement_row.current + 1)
                return f"{hero.name} inspire {target.name} (+1 gem mouvement)"
        elif eid == "banish_enemy":
            target_pos = kwargs.get("target_pos")
            if target_pos:
                enemy = self._enemy_at(target_pos)
                if enemy and enemy.hp <= 2:
                    enemy.hp = 0
                    enemy.status.DEAD
                    self.board.set_occupant(target_pos, None)
                    self.overlord.remove_dead_enemies()
                    return f"{hero.name} bannit {enemy.name} !"
            return "Cible invalide ou trop résistante."
        elif eid == "charge_bonus":
            return f"{hero.name} se prépare à charger (+1 dé jaune prochain attaque)"
        return f"{hero.name} utilise {skill.name}."

    # ------------------------------------------------------------------
    # Objectifs
    # ------------------------------------------------------------------
    def _check_objectives(self):
        for obj_def in self.scenario.objectives:
            oid  = obj_def["id"]
            stat = next((o for o in self.objectives if o.id == oid), None)
            if not stat or stat.completed:
                continue

            otype = obj_def["type"]

            if otype == "reach_cell":
                target = tuple(obj_def["target_pos"])
                for hero in self.heroes.values():
                    if hero.is_alive and hero.position == target:
                        stat.completed = True
                        self.log(f"[OBJECTIF] {obj_def['description']} — ACCOMPLI !")
                        # Placer Ymira
                        if oid == "find_ymira":
                            self.npc_position = target
                            self.escorted_npc_id = "ymira"
                            self.log("Ymira retrouvée ! Escortez-la vers la sortie.")

            elif otype == "escort":
                exit_pos = tuple(obj_def["exit_pos"])
                if self.npc_position == exit_pos:
                    stat.completed = True
                    self.log(f"[OBJECTIF] {obj_def['description']} — ACCOMPLI !")

        self._check_win_lose()

    def _complete_objective(self, obj_id: str):
        stat = next((o for o in self.objectives if o.id == obj_id), None)
        if stat:
            stat.completed = True

    def _check_win_lose(self):
        if self.result != GameResult.IN_PROGRESS:
            return

        # Victoire des héros
        required = [o.id for o in [ObjectiveStatus(obj["id"])
                    for obj in self.scenario.objectives if obj.get("required")]
                    if not next((s for s in self.objectives if s.id == o.id
                                 and s.completed), None)]
        required_completed = all(
            next((s.completed for s in self.objectives
                  if s.id == obj["id"]), False)
            for obj in self.scenario.objectives
            if obj.get("required")
        )
        if required_completed:
            self.result = GameResult.HEROES_WIN
            self.phase  = Phase.END
            self.log("=== VICTOIRE DES HÉROS ! ===")
            self.pending_messages.append("=== VICTOIRE DES HÉROS ! ===")
            return

        # Défaite : tous les héros morts
        if all(not h.is_alive for h in self.heroes.values()):
            self.result = GameResult.OVERLORD_WINS
            self.phase  = Phase.END
            self.log("=== L'OVERLORD TRIOMPHE ! ===")
            self.pending_messages.append("=== L'OVERLORD TRIOMPHE ! ===")
            return

        # Défaite par limite de tours
        if self.scenario.turn_limit > 0 and self.turn > self.scenario.turn_limit:
            self.result = GameResult.OVERLORD_WINS
            self.phase  = Phase.END
            self.log(f"=== LIMITE DE TOURS ATTEINTE ({self.scenario.turn_limit}) — L'OVERLORD GAGNE ! ===")
            self.pending_messages.append("=== TEMPS ÉCOULÉ ! DÉFAITE ! ===")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _enemy_at(self, pos: tuple[int, int]) -> Optional[Enemy]:
        cell = self.board.get(*pos)
        if cell and cell.occupant_id:
            eid = cell.occupant_id
            return self.overlord.enemies.get(eid)
        return None

    def _hero_at(self, pos: tuple[int, int]) -> Optional[Hero]:
        cell = self.board.get(*pos)
        if cell and cell.occupant_id:
            return self.heroes.get(cell.occupant_id)
        return None

    def _check_trap(self, pos: tuple[int, int], hero: Hero) -> str:
        cell = self.board.get(*pos)
        if cell and cell.terrain == TerrainType.TRAP and cell.is_active_trap:
            damage = random.randint(1, 3)
            msg = hero.take_damage(damage)
            cell.is_active_trap = False
            return f"PIÈGE ! {msg}"
        return ""

    def _apply_push(self, enemy: Enemy, attacker_pos: tuple, dist: int) -> str:
        """Repousse un ennemi dans la direction opposée à l'attaquant."""
        ex, ey = enemy.position
        ax, ay = attacker_pos
        dx = 0 if ex == ax else (1 if ex > ax else -1)
        dy = 0 if ey == ay else (1 if ey > ay else -1)

        pushed = 0
        for _ in range(dist):
            new_pos = (ex + dx, ey + dy)
            new_cell = self.board.get(*new_pos)
            if new_cell and new_cell.is_passable and not new_cell.is_occupied:
                self.board.set_occupant(enemy.position, None)
                enemy.position = new_pos
                self.board.set_occupant(new_pos, enemy.id)
                ex, ey = new_pos
                pushed += 1
            else:
                break

        return f"{enemy.name} repoussé de {pushed} case(s)"

    def _escort_assignments(self) -> set[str]:
        """Héros actuellement en train d'escorter Ymira (adjacent)."""
        if not self.npc_position:
            return set()
        assigned = set()
        for hid, hero in self.heroes.items():
            if hero.is_alive and self.board.distance(hero.position, self.npc_position) <= 1:
                assigned.add(hid)
        return assigned

    def log(self, msg: str):
        self._log.append(LogEntry(
            turn=self.turn,
            phase=self.phase.name,
            message=msg,
        ))
        self.pending_messages.append(msg)

    def get_recent_log(self, n: int = 10) -> list[str]:
        return [e.message for e in self._log[-n:]]

    def get_hero_actions(self, hero_id: str) -> list[HeroActionType]:
        """Retourne les actions disponibles pour un héros."""
        hero = self.heroes.get(hero_id)
        if not hero or not hero.is_active:
            return [HeroActionType.PASS]
        actions = [HeroActionType.PASS]
        if hero.can_spend(GemType.MOVEMENT, 1):
            actions.append(HeroActionType.MOVE)
        if hero.can_spend(GemType.MELEE, 1):
            actions.append(HeroActionType.ATTACK)
        if hero.total_attack_range > 1 and hero.can_spend(GemType.RANGED, 1):
            actions.append(HeroActionType.SHOOT)
        actions.append(HeroActionType.REST)
        # Objet si quelque chose en dessous
        cell = self.board.get(*hero.position)
        if cell and cell.object_id:
            actions.append(HeroActionType.PICKUP)
        return actions
