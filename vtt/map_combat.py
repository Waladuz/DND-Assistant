from uuid import UUID, uuid4

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, load_only

from . import map_fog, rules, spell_combat
from .character_state import apply_damage, slots_view
from .combat_options import manual_option, spell_option, weapon_options
from .dm import revision_check
from .errors import VttError, invalid, not_found
from .identity import validated_label
from .models import (
    AttackProfile, BattleMap, Campaign, Character, CharacterAccess, CharacterItem, CharacterSpell, CharacterStat, Encounter,
    ItemDefinition, MapToken, Monster, MonsterAction, Participant, Role, SpellDefinition, User,
)
from .play import boolean, change_slot, integer, record, uuid_value
from .progression import proficiency_bonus

PROFILE_KINDS = ("weapon", "spell", "ability")
PROFILE_LIMIT = 30
UNARMED_ID = "unarmed"
FREE_ATTACK_ID = "free"


def participant_match(board: BattleMap):
    return and_(Participant.id == MapToken.participant_id, Participant.encounter_id == board.encounter_id,
                Participant.campaign_id == board.campaign_id, Participant.monster_id == MapToken.monster_id)


def health(token: MapToken, character: Character | None, participant: Participant | None) -> tuple[int, int]:
    source = character or participant or token
    return source.hp_current, source.hp_max


def distance(board: BattleMap, attacker: MapToken, target: MapToken) -> int:
    ax = (attacker.x - board.origin_x) // board.cell_width
    ay = (attacker.y - board.origin_y) // board.cell_height
    tx = (target.x - board.origin_x) // board.cell_width
    ty = (target.y - board.origin_y) // board.cell_height
    return max(abs(ax - tx), abs(ay - ty))


def profiles_for(db: Session, campaign_id: UUID, controlled: list[tuple[MapToken, Character | None]], *, dm: bool) -> dict:
    if not controlled:
        return {}
    characters = {character.id: character for _, character in controlled if character is not None}
    character_ids = set(characters)
    monster_ids = {token.monster_id for token, _ in controlled if token.monster_id is not None}
    profiles = db.scalars(select(AttackProfile).where(
        AttackProfile.campaign_id == campaign_id,
        or_(AttackProfile.character_id.in_(character_ids), AttackProfile.monster_id.in_(monster_ids)),
    ).order_by(AttackProfile.kind, AttackProfile.name, AttackProfile.id)).all()
    items = {}
    spells = {}
    modifiers = {}
    if character_ids:
        for character_id, item in db.execute(select(CharacterItem.character_id, ItemDefinition)
                .join(ItemDefinition, ItemDefinition.id == CharacterItem.item_id)
                .options(load_only(ItemDefinition.name, ItemDefinition.combat_data))
                .where(CharacterItem.campaign_id == campaign_id, CharacterItem.equipped.is_(True),
                       ItemDefinition.category == "weapon", CharacterItem.character_id.in_(character_ids))
                .order_by(ItemDefinition.name, ItemDefinition.id)):
            items.setdefault(character_id, {})[item.id] = item
        for character_id, spell in db.execute(select(CharacterSpell.character_id, SpellDefinition)
                .join(SpellDefinition, SpellDefinition.id == CharacterSpell.spell_id)
                .options(load_only(SpellDefinition.name, SpellDefinition.level, SpellDefinition.range_text,
                                   SpellDefinition.combat_data, SpellDefinition.revision))
                .where(CharacterSpell.campaign_id == campaign_id, CharacterSpell.character_id.in_(character_ids))
                .order_by(SpellDefinition.name, SpellDefinition.id)):
            spells.setdefault(character_id, {})[spell.id] = spell
        for character_id, code, score in db.execute(select(CharacterStat.character_id, CharacterStat.code, CharacterStat.value)
                .where(CharacterStat.character_id.in_(character_ids), CharacterStat.kind == "ability",
                       CharacterStat.value.between(1, 40))):
            modifiers.setdefault(character_id, {})[code] = rules.ability_modifier(score)

    monster_actions = {}
    if monster_ids:
        for monster_id, position, name, revision in db.execute(select(
                MonsterAction.monster_id, MonsterAction.position, MonsterAction.name, Monster.revision)
                .join(Monster, Monster.id == MonsterAction.monster_id)
                .where(Monster.campaign_id == campaign_id, Monster.id.in_(monster_ids))
                .order_by(MonsterAction.position)):
            monster_actions.setdefault(monster_id, []).append(
                manual_option(f"monster:{position}", name, "ability", revision, can_roll=True),
            )

    slots = {key: slots_view(db, characters[key]) for key, entries in spells.items() if any(spell.level for spell in entries.values())}
    by_subject: dict[tuple[UUID | None, UUID | None], list[dict]] = {}
    item_overrides: set[tuple[UUID, UUID]] = set()
    spell_overrides: set[tuple[UUID, UUID]] = set()
    for profile in profiles:
        available = ((profile.item_id is None or profile.item_id in items.get(profile.character_id, {}))
                     and (profile.spell_id is None or profile.spell_id in spells.get(profile.character_id, {})))
        if not available and not dm:
            continue
        view = {"id": str(profile.id), "name": profile.name, "kind": profile.kind, "attackBonus": profile.attack_bonus,
                "damage": profile.damage_expression, "rangeCells": profile.range_cells, "revision": profile.revision,
                "mode": "roll", "available": available}
        if profile.save_ability:
            view.update(mode="save", attackBonus=None, savingThrow={
                "ability": profile.save_ability, "dc": profile.save_dc, "halfOnSuccess": profile.half_on_success,
            })
        if dm:
            view["editable"] = True
            view["itemId"] = str(profile.item_id) if profile.item_id else None
            view["spellId"] = str(profile.spell_id) if profile.spell_id else None
        if available and profile.item_id is not None:
            item_overrides.add((profile.character_id, profile.item_id))
        if available and profile.spell_id is not None:
            spell_overrides.add((profile.character_id, profile.spell_id))
            spell = spells[profile.character_id][profile.spell_id]
            view["casting"] = spell_combat.casting_view(spell.level, slots.get(profile.character_id, []))
        by_subject.setdefault((profile.character_id, profile.monster_id), []).append(view)

    ruleset = db.get(Campaign, campaign_id).ruleset_code if spells else None
    result = {}
    for token, character in controlled:
        options = list(by_subject.get((token.character_id, token.monster_id), []))
        proficiency = proficiency_bonus(character.level) if character else None
        if character:
            scores = modifiers.get(character.id, {})
            for item in items.get(character.id, {}).values():
                if (character.id, item.id) not in item_overrides:
                    options.extend(weapon_options(character, item, scores))
            for spell in spells.get(character.id, {}).values():
                if (character.id, spell.id) not in spell_overrides:
                    option = spell_option(character, spell, scores, ruleset)
                    option["casting"] = spell_combat.casting_view(spell.level, slots.get(character.id, []))
                    options.append(option)
            if "strength" in scores and proficiency is not None:
                modifier = scores["strength"]
                options.append({"id": UNARMED_ID, "name": "Waffenloser Schlag", "kind": "ability", "mode": "roll",
                                "attackBonus": modifier + proficiency, "damage": str(max(0, 1 + modifier)),
                                "rangeCells": 1, "revision": character.revision, "available": True})
        else:
            configured_names = {option["name"].casefold() for option in options}
            options.extend(option for option in monster_actions.get(token.monster_id, [])
                           if option["name"].casefold() not in configured_names)
        if dm:
            options.append(manual_option(FREE_ATTACK_ID, "Freier Angriff", "ability", 0, can_roll=True))
        result[token.id] = options
    return result


def profile_scope(token: MapToken):
    source = AttackProfile.character_id == token.character_id if token.character_id else AttackProfile.monster_id == token.monster_id
    return and_(AttackProfile.campaign_id == token.campaign_id, source)


def lock_profile_subject(db: Session, token: MapToken) -> None:
    model, subject_id = (Character, token.character_id) if token.character_id else (Monster, token.monster_id)
    db.execute(select(model.id).where(model.campaign_id == token.campaign_id, model.id == subject_id).with_for_update())


def managed_profile(db: Session, token: MapToken, value, revision) -> AttackProfile:
    profile = db.scalar(select(AttackProfile).where(profile_scope(token), AttackProfile.id == uuid_value(value)))
    if profile is None:
        raise not_found()
    revision_check(profile, integer(revision, 0, 2_147_483_647, "Angriffsrevision"))
    return profile


def save_profile(db: Session, token: MapToken, data: dict) -> None:
    kind = data["kind"]
    if kind not in PROFILE_KINDS:
        raise invalid("Wähle Waffe, Zauber oder Fähigkeit.")
    name = validated_label(data["name"], "Der Angriffsname", 120)
    bonus = integer(data["attackBonus"], -99, 99, "Angriffsbonus")
    reach = integer(data["rangeCells"], 1, 1024, "Reichweite")
    try:
        damage = rules.damage_expression(data["damage"])
    except ValueError:
        raise invalid("Gib Schaden wie 1d8+3 oder einen festen Wert an.") from None
    lock_profile_subject(db, token)
    item_id = uuid_value(data["itemId"]) if data["itemId"] is not None else None
    spell_id = uuid_value(data["spellId"]) if data["spellId"] is not None else None
    if item_id is not None and (kind != "weapon" or not token.character_id or db.scalar(
        select(CharacterItem.id).join(ItemDefinition, ItemDefinition.id == CharacterItem.item_id)
        .where(CharacterItem.campaign_id == token.campaign_id, CharacterItem.character_id == token.character_id,
               CharacterItem.item_id == item_id, ItemDefinition.category == "weapon").limit(1),
    ) is None):
        raise invalid("Wähle eine Waffe aus dem Inventar dieses Charakters.")
    if spell_id is not None and (kind != "spell" or not token.character_id or db.scalar(
        select(CharacterSpell.id).where(CharacterSpell.campaign_id == token.campaign_id,
                                       CharacterSpell.character_id == token.character_id, CharacterSpell.spell_id == spell_id),
    ) is None):
        raise invalid("Wähle einen Zauber, den dieser Charakter kennt.")
    if data["profileId"] is None:
        if data["profileRevision"] is not None:
            raise invalid("Ein neuer Angriff hat noch keine Revision.")
        if len(db.scalars(select(AttackProfile.id).where(profile_scope(token)).limit(PROFILE_LIMIT)).all()) >= PROFILE_LIMIT:
            raise invalid("Jede Figur kann bis zu 30 eigene Angriffe haben.")
        profile = AttackProfile(id=uuid4(), campaign_id=token.campaign_id, character_id=token.character_id,
                                monster_id=token.monster_id)
        db.add(profile)
    else:
        profile = managed_profile(db, token, data["profileId"], data["profileRevision"])
        profile.revision += 1
    profile.kind, profile.name = kind, name
    profile.attack_bonus, profile.range_cells, profile.damage_expression = bonus, reach, damage
    profile.item_id, profile.spell_id = item_id, spell_id
    if {"saveAbility", "saveDc", "halfOnSuccess"} & data.keys():
        ability = data.get("saveAbility")
        half = boolean(data.get("halfOnSuccess", False))
        if ability is None:
            if data.get("saveDc") is not None or half:
                raise invalid("Wähle ein Attribut für den Rettungswurf.")
            profile.save_ability, profile.save_dc, profile.half_on_success = None, None, False
        else:
            if ability not in rules.ABILITIES:
                raise invalid("Wähle ein gültiges Attribut für den Rettungswurf.")
            profile.save_ability = ability
            profile.save_dc = integer(data.get("saveDc"), 1, 99, "Rettungswurf-SG")
            profile.half_on_success = half


def remove_profile(db: Session, token: MapToken, data: dict) -> None:
    lock_profile_subject(db, token)
    db.delete(managed_profile(db, token, data["profileId"], data["profileRevision"]))


def linked_monster(db: Session, token: MapToken, encounter: Encounter | None) -> Participant | None:
    if token.participant_id is None or encounter is None:
        return None
    return db.scalar(select(Participant).where(
        Participant.id == token.participant_id, Participant.encounter_id == encounter.id,
        Participant.campaign_id == token.campaign_id, Participant.monster_id == token.monster_id,
    ))


def set_monster_hp(token: MapToken, participant: Participant | None, encounter: Encounter | None, value: int) -> None:
    token.hp_current = value
    if participant is not None:
        token.hp_max = participant.hp_max
        participant.hp_current = value
        encounter.revision += 1


def set_token_hp(db: Session, token: MapToken, encounter: Encounter | None, current) -> None:
    if token.monster_id is None:
        raise invalid("Die Trefferpunkte eines Charakters änderst du im Charakterbogen.")
    participant = linked_monster(db, token, encounter)
    _, maximum = health(token, None, participant)
    set_monster_hp(token, participant, encounter, integer(current, 0, maximum, "Trefferpunkte"))


def attack_outcome(profile: dict, armor_class: int | None, data: dict) -> dict:
    bonus_damage = integer(data.get("bonusDamage", 0), 0, 9999, "Zusatzschaden")
    manual = profile["mode"] == "manual"
    entered_damage = "manualDamage" in data
    entered_roll = "manualRoll" in data
    if profile["mode"] == "effect":
        raise invalid("Werte den Effekt dieses Zaubers am Spieltisch aus.")
    if entered_damage:
        if not manual or entered_roll or bonus_damage:
            raise invalid("Direkter Schaden ist für diese Angriffsoption nicht verfügbar.")
        amount = integer(data["manualDamage"], 0, 9999, "Manueller Schaden")
        return {"outcome": "manual", "hitRoll": None,
                "damage": {"expression": str(amount), "rolls": [], "modifier": amount, "total": amount}}
    if manual:
        values = data.get("manualRoll")
        if not profile.get("canEnterRoll") or not isinstance(values, dict) or set(values) != {"attackBonus", "damage"}:
            raise invalid("Trage den ausgewürfelten Schaden oder die Werte für den Angriff ein.")
        bonus = integer(values["attackBonus"], -99, 99, "Angriffsbonus")
        try:
            dice = rules.damage_expression(values["damage"])
        except ValueError:
            raise invalid("Gib Schaden wie 1d8+3 oder einen festen Wert an.") from None
    else:
        if entered_roll:
            raise invalid("Verwende bei diesem Angriff die hinterlegten Werte.")
        bonus, dice = profile["attackBonus"], profile["damage"]
    if armor_class is None:
        raise invalid("Für das Ziel fehlt eine Rüstungsklasse.")
    result = rules.attack_roll(bonus, armor_class, dice)
    if result["damage"] is not None and bonus_damage:
        result["damage"]["bonus"] = bonus_damage
        result["damage"]["total"] += bonus_damage
    return result


def resolve_attack(db: Session, board: BattleMap, actor: User, role: str, attacker: MapToken, target: MapToken,
                   encounter: Encounter | None, data: dict, operation_id: UUID) -> dict:
    if attacker.id == target.id or (attacker.character_id and attacker.character_id == target.character_id):
        raise invalid("Wähle eine andere Figur als Ziel.")
    if role != Role.DM and target.monster_id is None:
        raise VttError(403, "forbidden", "Spieler können Monster auf der Karte angreifen.")
    # Lock both sheets in ID order. Character actions use the same row lock before changing resources or equipment.
    character_ids = {value for value in (attacker.character_id, target.character_id) if value is not None}
    characters = {character.id: character for character in db.scalars(select(Character).where(
        Character.campaign_id == board.campaign_id, Character.id.in_(character_ids),
    ).order_by(Character.id).with_for_update())} if character_ids else {}
    monster_ids = {value for value in (attacker.monster_id, target.monster_id) if value is not None}
    monsters = {monster.id: monster for monster in db.scalars(select(Monster).where(
        Monster.campaign_id == board.campaign_id, Monster.id.in_(monster_ids),
    ).order_by(Monster.id).with_for_update(read=True))} if monster_ids else {}
    attacker_character = characters.get(attacker.character_id)
    target_character = characters.get(target.character_id)
    if any(not character.active for character in characters.values()):
        raise not_found()
    if role == Role.PLAYER and db.get(
        CharacterAccess, (board.campaign_id, attacker.character_id, actor.id), with_for_update={"read": True},
    ) is None:
        raise VttError(403, "forbidden", "Du darfst diesen Token nicht steuern.")
    attacker_participant = linked_monster(db, attacker, encounter)
    target_participant = linked_monster(db, target, encounter)
    if health(attacker, attacker_character, attacker_participant)[0] == 0:
        raise invalid("Der angreifende Token hat keine Trefferpunkte mehr.")
    before, _ = health(target, target_character, target_participant)
    if before == 0:
        raise invalid("Das Ziel hat bereits keine Trefferpunkte mehr.")
    profile_id = data["profileId"]
    if not isinstance(profile_id, str) or not 1 <= len(profile_id) <= 64:
        raise invalid("Wähle einen gültigen Angriff aus.")
    if len(profile_id) == 36:
        profile_id = str(uuid_value(profile_id))
    options = profiles_for(db, board.campaign_id, [(attacker, attacker_character)], dm=role == Role.DM)[attacker.id]
    profile = next((option for option in options if option["id"] == profile_id and option["available"]), None)
    if profile is None:
        raise invalid("Dieser Angriff ist für den ausgewählten Token nicht verfügbar.")
    if profile["revision"] != integer(data["profileRevision"], 0, 2_147_483_647, "Angriffsrevision"):
        raise VttError(409, "revision_conflict", "Der Angriff wurde inzwischen geändert. Prüfe die aktuellen Werte.")
    reach = distance(board, attacker, target)
    if profile["rangeCells"] is not None and reach > profile["rangeCells"]:
        raise invalid(f"Das Ziel ist {reach} Rasterfelder entfernt. Der Angriff reicht {profile['rangeCells']} Felder weit.")
    dm = role == Role.DM
    slot_level = spell_combat.selected_slot(profile, data, dm=dm)
    profile = spell_combat.with_slot_damage(profile, slot_level)
    armor_class = None
    if profile["mode"] == "save":
        result = spell_combat.resolve_save(db, profile, target_character, monsters.get(target.monster_id), data, dm=dm)
    else:
        if "saveBonus" in data:
            raise invalid("Dieser Angriff verwendet keinen Rettungswurf.")
        if target_character is not None:
            armor_class = target_character.base_ac
            if armor_class is None:
                dexterity = db.get(CharacterStat, (target_character.id, "ability", "dexterity"))
                if dexterity is not None:
                    armor_class = 10 + rules.ability_modifier(dexterity.value)
        else:
            snapshot = target_participant.monster_snapshot if target_participant else None
            armor_class = (snapshot or {}).get("armorClass", monsters[target.monster_id].armor_class)
        result = attack_outcome(profile, armor_class, data)
    operation = {"mapId": str(board.id), "mapOperationId": str(operation_id)}
    if slot_level is not None:
        assert attacker_character is not None
        spent = change_slot(db, attacker_character, "spend_slot", slot_level)
        result["spellSlot"] = {"level": slot_level, "remaining": spent["remaining"]}
        record(db, attacker_character, actor, "map_spell_cast", uuid4(), operation,
               {**result["spellSlot"], "summary": f"{profile['name']} gewirkt · Zauberplatz Grad {slot_level} verbraucht"})
    damage = result["damage"]["total"] if result["damage"] else 0
    lost, absorbed = min(before, damage), 0
    if damage and target_character is not None:
        lost, absorbed = apply_damage(target_character, damage)
        effect = f"{lost} TP und {absorbed} temporäre TP verloren"
        history = {"summary": f"{profile['name']} von {attacker.name} · {effect}"}
        if not map_fog.visibility(board).reveals(attacker.x, attacker.y):
            history["playerSummary"] = f"Angriff aus dem Nebel · {effect}"
        record(db, target_character, actor, "map_damage", uuid4(), operation, history)
    elif damage:
        set_monster_hp(target, target_participant, encounter, before - lost)
    result.update(attacker=attacker.name, target=target.name, profile=profile["name"], targetDefeated=before == lost)
    result.update(hpLost=lost, tempHpLost=absorbed)
    if result["hitRoll"] is not None:
        result["armorClass"] = armor_class
    return result


def attack_view(result: dict, *, dm: bool) -> dict:
    if dm:
        return result
    public = {key: value for key, value in result.items() if key not in ("armorClass", "hpLost", "tempHpLost")}
    if "savingThrow" in public:
        public["savingThrow"] = {key: value for key, value in public["savingThrow"].items() if key != "roll"}
    return public
