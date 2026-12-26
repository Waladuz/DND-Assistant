from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from .errors import VttError, invalid, not_found
from .models import Character, CharacterItem, ItemDefinition, ItemRequest


def adjust_stack(db: Session, character: Character, item_id: UUID, amount: int, *, equipped: bool = False):
    stack = db.scalar(select(CharacterItem).where(
        CharacterItem.character_id == character.id, CharacterItem.item_id == item_id,
        CharacterItem.equipped == equipped,
    ))
    quantity = (stack.quantity if stack else 0) + amount
    if not 0 <= quantity <= 2_147_483_647:
        raise invalid("Die gewünschte Menge steht für diesen Stapel nicht zur Verfügung.")
    if stack is None and quantity:
        db.add(CharacterItem(campaign_id=character.campaign_id, character_id=character.id, item_id=item_id,
                             equipped=equipped, quantity=quantity))
    elif stack is not None:
        if quantity:
            stack.quantity = quantity
        else:
            db.delete(stack)
    return quantity


def inventory_action(db: Session, character: Character, action: str, stack_id: UUID, quantity: int) -> dict:
    row = db.execute(select(CharacterItem, ItemDefinition)
                     .join(ItemDefinition, ItemDefinition.id == CharacterItem.item_id)
                     .where(CharacterItem.character_id == character.id, CharacterItem.id == stack_id)).one_or_none()
    if row is None:
        raise not_found()
    stack, item = row
    if quantity > stack.quantity:
        raise invalid("Im Stapel sind weniger Gegenstände vorhanden.")
    if action == "equip" and (stack.equipped or item.category not in ("weapon", "armor")):
        raise invalid("Nur Waffen und Rüstungen aus dem Inventar können ausgerüstet werden.")
    if action == "unequip" and not stack.equipped:
        raise invalid("Der Gegenstand ist nicht ausgerüstet.")
    if action == "consume" and (stack.equipped or item.category != "replenishable"):
        raise invalid("Verbrauch ist für Verbrauchsgüter im Inventar möglich.")
    if action == "remove_item" and stack.equipped:
        raise invalid("Lege den Gegenstand zuerst ab.")
    remaining = adjust_stack(db, character, item.id, -quantity, equipped=stack.equipped)
    if action in ("equip", "unequip"):
        adjust_stack(db, character, item.id, quantity, equipped=not stack.equipped)
    label = {"equip": "ausgerüstet", "unequip": "abgelegt", "consume": "verbraucht", "remove_item": "entfernt"}[action]
    return {"summary": f"{quantity} × {item.name} {label}", "quantity": quantity, "remaining": remaining}


def request_item(db: Session, character: Character, item_id: UUID, user_id: UUID, quantity: int) -> dict:
    item = db.scalar(select(ItemDefinition).where(
        ItemDefinition.id == item_id, ItemDefinition.campaign_id == character.campaign_id,
    ))
    if item is None:
        raise not_found()
    request_id = uuid4()
    db.add(ItemRequest(id=request_id, campaign_id=character.campaign_id, character_id=character.id,
                       item_id=item_id, requested_by=user_id, quantity=quantity))
    return {"summary": f"{quantity} × {item.name} angefragt", "requestId": str(request_id)}


def decide_item(db: Session, character: Character, request_id: UUID, user_id: UUID, approved: bool, time: datetime):
    record = db.scalar(select(ItemRequest).where(
        ItemRequest.id == request_id, ItemRequest.character_id == character.id,
    ))
    if record is None:
        raise not_found()
    status = "approved" if approved else "denied"
    if record.status == status:
        return None
    if record.status != "pending":
        raise VttError(409, "request_decided", "Diese Anfrage wurde bereits entschieden.")
    if approved:
        adjust_stack(db, character, record.item_id, record.quantity)
    record.status, record.decided_by, record.decided_at = status, user_id, time
    item = db.get(ItemDefinition, record.item_id)
    label = "freigegeben" if approved else "abgelehnt"
    return {"summary": f"{record.quantity} × {item.name} {label}", "quantity": record.quantity, "status": status}


def requests_view(db: Session, campaign_id: UUID, character_id: UUID | None = None) -> list[dict]:
    statement = select(ItemRequest, ItemDefinition.name, Character.name).join(
        ItemDefinition, ItemDefinition.id == ItemRequest.item_id,
    ).join(Character, Character.id == ItemRequest.character_id).where(ItemRequest.campaign_id == campaign_id)
    if character_id is None:
        statement = statement.where(ItemRequest.status == "pending")
    else:
        statement = statement.where(ItemRequest.character_id == character_id)
    return [
        {"id": str(row.id), "characterId": str(row.character_id), "characterName": name,
         "itemName": item, "quantity": row.quantity, "status": row.status}
        for row, item, name in db.execute(statement.order_by(ItemRequest.created_at.desc(), ItemRequest.id).limit(100))
    ]
