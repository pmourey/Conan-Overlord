"""
engine/ai.py
Intelligence artificielle de l'Overlord pour Conan by Monolith.

L'IA Overlord gère :
  1. Événements de début de tour
  2. Activation des ennemis (mouvement + attaque)
  3. Spawns de renforts si gems disponibles
  4. Comportements spéciaux (boss, patrouilles, embuscades)

Niveaux de difficulté :
  easy   — 60% gems utilisés, cibles aléatoires
  normal — 80% gems utilisés, cibles proches prioritaires
  hard   — 100% gems, tactiques avancées (flanquement, encerclement)
"""
from __future__ import annotations
import random
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from .game import GameState

from .board import Board
from .overlord import Enemy, EnemyType, ActivationMode, ENEMY_TEMPLATES, EnemyStatus
from .hero import Hero, GemType
from .dice import roll_attack, roll_defense, CombatResult


class OverlordAI:
    """IA heuristique de l'Overlord."""

    def __init__(self, difficulty: str = "normal"):
        self.difficulty = difficulty
        self._gem_efficiency = {"easy": 0.6, "normal": 0.8, "hard": 1.0}[difficulty]

    # ------------------------------------------------------------------
    # Tour complet de l'Overlord
    # ------------------------------------------------------------------
    def run_turn(self, game: "GameState") -> list[str]:
        """Exécute le tour complet de l'Overlord. Retourne les messages."""
        messages: list[str] = []
        overlord = game.overlord

        gems = overlord.start_of_turn()
        messages.append(f"[Overlord] Début de tour — {gems} gems disponibles")

        # 1. Tirer une carte événement (1 chance sur 4)
        if random.random() < 0.25:
            card = overlord.draw_event()
            if card:
                msg = self._apply_event(card, game)
                messages.append(f"[Événement] {card.name}: {msg}")

        # 2. Activer les ennemis
        budget = int(gems * self._gem_efficiency)
        activation_messages = self._activate_enemies(game, budget)
        messages.extend(activation_messages)

        # 3. Renforts si gems restants et pas easy
        if self.difficulty != "easy" and overlord.available_gems >= 4:
            spawn_msg = self._try_spawn_reinforcements(game)
            if spawn_msg:
                messages.append(spawn_msg)

        return messages

    # ------------------------------------------------------------------
    # Activation des ennemis
    # ------------------------------------------------------------------
    def _activate_enemies(self, game: "GameState", gem_budget: int) -> list[str]:
        messages: list[str] = []
        overlord = game.overlord
        board = game.board

        # Tri des ennemis par priorité
        enemies = sorted(
            overlord.active_enemies(),
            key=lambda e: self._enemy_priority(e, game),
            reverse=True,
        )

        spent = 0
        for enemy in enemies:
            cost = enemy.template.activation_cost
            if spent + cost > gem_budget:
                continue

            if not overlord.pay_gems(cost):
                break

            spent += cost
            enemy.activated_this_turn = True
            msgs = self._activate_one(enemy, game)
            messages.extend(msgs)

        return messages

    def _enemy_priority(self, enemy: Enemy, game: "GameState") -> float:
        """Score de priorité d'activation (plus haut = activé en premier)."""
        score = 0.0
        board = game.board

        # Distance au héros le plus proche
        heroes_pos = [h.position for h in game.heroes.values() if h.is_alive]
        if heroes_pos:
            min_dist = min(board.distance(enemy.position, hp) for hp in heroes_pos)
            score += max(0, 10 - min_dist)

        # Boss toujours prioritaire
        if enemy.is_boss:
            score += 20

        # Ennemis à portée d'attaque immédiate
        for hp in heroes_pos:
            if board.distance(enemy.position, hp) <= enemy.template.attack_range:
                if board.has_line_of_sight(enemy.position, hp):
                    score += 8

        return score

    def _activate_one(self, enemy: Enemy, game: "GameState") -> list[str]:
        """Activation d'un ennemi selon son mode de comportement."""
        mode = enemy.template.activation_mode
        if mode == ActivationMode.PATROL:
            return self._patrol_activation(enemy, game)
        elif mode == ActivationMode.RANGED:
            return self._ranged_activation(enemy, game)
        elif mode == ActivationMode.BOSS:
            return self._boss_activation(enemy, game)
        elif mode == ActivationMode.DEFENSIVE:
            return self._defensive_activation(enemy, game)
        else:
            return self._aggressive_activation(enemy, game)

    def _aggressive_activation(self, enemy: Enemy, game: "GameState") -> list[str]:
        """Avance vers le héros le plus proche, attaque si à portée."""
        messages: list[str] = []
        board = game.board
        target = self._nearest_hero(enemy.position, game)
        if not target:
            return messages

        dist = board.distance(enemy.position, target.position)

        # Mouvement
        if dist > enemy.template.attack_range:
            moved = self._move_toward(enemy, target.position, game, enemy.template.movement)
            if moved:
                messages.append(f"  {enemy.name} [{enemy.id}] avance vers {target.name}")

        # Attaque si à portée + LdV
        dist_now = board.distance(enemy.position, target.position)
        if dist_now <= enemy.template.attack_range:
            if board.has_line_of_sight(enemy.position, target.position):
                msg = self._perform_attack(enemy, target, game)
                messages.append(msg)

        return messages

    def _ranged_activation(self, enemy: Enemy, game: "GameState") -> list[str]:
        """Tir à distance — fuit si trop proche, tire sinon."""
        messages: list[str] = []
        board = game.board
        target = self._nearest_hero(enemy.position, game)
        if not target:
            return messages

        dist = board.distance(enemy.position, target.position)

        # Fuite si le héros est adjacent
        if dist <= 2:
            for neighbor in board.get_neighbors(enemy.position):
                if not board.get(neighbor[0], neighbor[1]).is_occupied:
                    board.set_occupant(enemy.position, None)
                    enemy.position = neighbor
                    board.set_occupant(neighbor, enemy.id)
                    messages.append(f"  {enemy.name} [{enemy.id}] recule !")
                    break

        # Tir si dans la portée et LdV
        if (dist <= enemy.template.attack_range
                and board.has_line_of_sight(enemy.position, target.position)):
            msg = self._perform_attack(enemy, target, game)
            messages.append(msg)

        return messages

    def _patrol_activation(self, enemy: Enemy, game: "GameState") -> list[str]:
        """Suit sa patrouille, attaque si héros croisé."""
        messages: list[str] = []
        board = game.board

        # Vérifier si un héros est à portée d'attaque
        target = self._hero_in_range(enemy, game)
        if target:
            msg = self._perform_attack(enemy, target, game)
            messages.append(f"  {enemy.name} [{enemy.id}] attaque depuis sa patrouille !")
            messages.append(msg)
            return messages

        # Avancer sur le chemin de patrouille
        if enemy.patrol_path:
            next_idx = (enemy.patrol_idx + 1) % len(enemy.patrol_path)
            next_pos = enemy.patrol_path[next_idx]
            path = board.find_path(enemy.position, next_pos)
            steps = min(enemy.template.movement, len(path) - 1)
            if steps > 0:
                target_cell = path[min(steps, len(path) - 1)]
                if not board.get(target_cell[0], target_cell[1]).is_occupied:
                    board.set_occupant(enemy.position, None)
                    enemy.position = target_cell
                    board.set_occupant(target_cell, enemy.id)
                    if target_cell == next_pos:
                        enemy.patrol_idx = next_idx
                    messages.append(f"  {enemy.name} patrouille → {target_cell}")

        return messages

    def _defensive_activation(self, enemy: Enemy, game: "GameState") -> list[str]:
        """Reste en place, attaque si héros adjacent."""
        messages: list[str] = []
        target = self._hero_in_range(enemy, game)
        if target:
            msg = self._perform_attack(enemy, target, game)
            messages.append(f"  {enemy.name} défend sa position !")
            messages.append(msg)
        return messages

    def _boss_activation(self, enemy: Enemy, game: "GameState") -> list[str]:
        """Comportement boss : mouvement + attaque + événement."""
        messages: list[str] = []

        # Avance agressivement
        msgs = self._aggressive_activation(enemy, game)
        messages.extend(msgs)

        # Attaque un second héros adjacent si possible (hard only)
        if self.difficulty == "hard":
            second_target = self._second_hero_in_range(enemy, game)
            if second_target:
                msg = self._perform_attack(enemy, second_target, game)
                messages.append(f"  {enemy.name} attaque une seconde fois !")
                messages.append(msg)

        return messages

    # ------------------------------------------------------------------
    # Combat
    # ------------------------------------------------------------------
    def _perform_attack(self, enemy: Enemy, target: Hero, game: "GameState") -> str:
        atk  = roll_attack(orange=enemy.template.attack_orange,
                           yellow=enemy.template.attack_yellow)
        defe = roll_defense(black=target.total_defense_black)
        result = CombatResult.resolve(atk, defe, armor_bonus=target.total_armor_passive)
        if result.damage > 0:
            msg = target.take_damage(result.damage)
            game.log(f"  {enemy.name} attaque {target.name}: {result.summary()} → {msg}")
            if not target.is_alive:
                game.board.set_occupant(target.position, None)
                game.overlord.kill_count += 1
                game.log(f"  *** {target.name} est mort ! ***")
        else:
            msg = f"{target.name} bloque l'attaque !"
            game.log(f"  {enemy.name} attaque {target.name}: {result.summary()} → {msg}")
        return f"  {enemy.name} → {result.summary()}"

    # ------------------------------------------------------------------
    # Renforts
    # ------------------------------------------------------------------
    def _try_spawn_reinforcements(self, game: "GameState") -> Optional[str]:
        overlord = game.overlord
        board    = game.board

        # Cherche un type réservé
        available = [(t, c) for t, c in overlord.reserves.items() if c > 0]
        if not available:
            return None

        etype_str, _ = random.choice(available)
        etype = EnemyType[etype_str.upper()]
        cost  = ENEMY_TEMPLATES[etype].activation_cost

        if not overlord.pay_gems(cost):
            return None

        # Cherche une case libre en bord de plateau
        spawn_candidates = [
            (c, r) for c in range(board.cols)
            for r in [0, board.rows - 1]
            if board.get(c, r) and board.get(c, r).is_passable
               and not board.get(c, r).is_occupied
        ]
        if not spawn_candidates:
            return None

        pos = random.choice(spawn_candidates)
        enemy = overlord.spawn_enemy(etype, pos)
        board.set_occupant(pos, enemy.id)
        overlord.reserves[etype_str] = max(0, overlord.reserves[etype_str] - 1)
        return f"[Overlord] Renforts ! {enemy.name} apparaît en {pos}"

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _nearest_hero(self, pos: tuple[int, int], game: "GameState") -> Optional[Hero]:
        alive = [h for h in game.heroes.values() if h.is_alive]
        if not alive:
            return None
        return min(alive, key=lambda h: game.board.distance(pos, h.position))

    def _hero_in_range(self, enemy: Enemy, game: "GameState") -> Optional[Hero]:
        for hero in game.heroes.values():
            if not hero.is_alive:
                continue
            dist = game.board.distance(enemy.position, hero.position)
            if (dist <= enemy.template.attack_range
                    and game.board.has_line_of_sight(enemy.position, hero.position)):
                return hero
        return None

    def _second_hero_in_range(self, enemy: Enemy, game: "GameState") -> Optional[Hero]:
        first = self._hero_in_range(enemy, game)
        for hero in game.heroes.values():
            if not hero.is_alive or hero == first:
                continue
            dist = game.board.distance(enemy.position, hero.position)
            if (dist <= enemy.template.attack_range
                    and game.board.has_line_of_sight(enemy.position, hero.position)):
                return hero
        return None

    def _move_toward(self, enemy: Enemy, target_pos: tuple, game: "GameState",
                     max_steps: int) -> bool:
        board = game.board
        path  = board.find_path(enemy.position, target_pos)
        if len(path) <= 1:
            return False

        steps = min(max_steps, len(path) - 1)
        dest_idx = steps
        # Ne pas aller sur une case occupée
        while dest_idx > 0 and board.get(path[dest_idx][0], path[dest_idx][1]).is_occupied:
            dest_idx -= 1

        if dest_idx == 0:
            return False

        dest = path[dest_idx]
        board.set_occupant(enemy.position, None)
        enemy.position = dest
        board.set_occupant(dest, enemy.id)
        return True

    def _apply_event(self, card, game: "GameState") -> str:
        eid = card.effect_id
        overlord = game.overlord
        board    = game.board

        if eid == "spawn_guards":
            for _ in range(2):
                if overlord.reserves.get("guard", 0) > 0:
                    candidates = [(c, r) for c in range(board.cols)
                                  for r in [0, 1]
                                  if board.get(c, r) and board.get(c, r).is_passable
                                     and not board.get(c, r).is_occupied]
                    if candidates:
                        pos = random.choice(candidates)
                        enemy = overlord.spawn_enemy(EnemyType.GUARD, pos)
                        board.set_occupant(pos, enemy.id)
                        overlord.reserves["guard"] -= 1
            return "2 gardes dépêchés !"

        elif eid == "recover_all":
            for e in overlord.enemies.values():
                e.recover()
            return "Tous les ennemis récupèrent."

        elif eid == "teleport_archer":
            archers = [e for e in overlord.enemies.values()
                       if e.template.type == EnemyType.ARCHER and e.is_alive]
            if archers:
                archer = random.choice(archers)
                target = self._nearest_hero(archer.position, game)
                if target:
                    near = board.get_neighbors(target.position)
                    free = [p for p in near if not board.get(p[0], p[1]).is_occupied]
                    if free:
                        board.set_occupant(archer.position, None)
                        new_pos = random.choice(free)
                        archer.position = new_pos
                        board.set_occupant(new_pos, archer.id)
                        return f"Archer téléporté près de {target.name} !"
            return "Aucun archer disponible."

        elif eid == "enemy_fury":
            for e in overlord.active_enemies():
                e.template.attack_yellow += 1    # buff temporaire
            game._fury_active = True
            return "+1 dé jaune pour tous les ennemis ce tour !"

        elif eid == "trigger_traps":
            triggered = 0
            for pos, cell in board.cells.items():
                if cell.terrain.value == "trap" and cell.is_active_trap:
                    for hero in game.heroes.values():
                        if hero.position == pos and hero.is_alive:
                            hero.take_damage(2)
                            triggered += 1
            return f"{triggered} pièges déclenchés !"

        elif eid == "overlord_gems+2":
            overlord.available_gems += 2
            return "+2 gems pour l'Overlord !"

        return "Événement résolu."
