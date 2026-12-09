"""Shared household checklist. Only completion is mutable, not official dates."""
from datetime import datetime, timedelta
from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .engine.model import TZ, events, uid
from .const import KINDS_EN, KINDS_FR


async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([CasudTodo(entry.runtime_data)])


class CasudTodo(CoordinatorEntity,TodoListEntity):
    _attr_supported_features=TodoListEntityFeature.UPDATE_TODO_ITEM
    _attr_icon="mdi:clipboard-check-outline"
    _attr_has_entity_name=True

    def __init__(self,c):
        super().__init__(c)
        self._attr_unique_id=c.entry.entry_id+"_todo"
        self._attr_device_info=c.device_info
        self._attr_name="À sortir" if c.language=="fr" else "Put out bins"
        self.entity_id="todo."+c.prefix+"_a_sortir"

    def rows(self):
        today=datetime.now(TZ).date()
        c=self.coordinator
        names=KINDS_FR if c.language=="fr" else KINDS_EN
        rows=[]
        for day,kind,_ in events(c.data,today-timedelta(days=1),today+timedelta(days=2)):
            if kind not in c.opts["types"]:
                continue
            key=uid(c.data,day,kind)
            record=c.completions.get(key,{})
            done=bool(record.get("done"))
            if day<today and not done:
                continue
            summary=("Sortir : " if c.language=="fr" else "Put out: ")+names[kind]
            completed=datetime.fromisoformat(record["changed_at"]) if done and record.get("changed_at") else None
            rows.append(TodoItem(uid=key,summary=summary,due=day,
                                 status=TodoItemStatus.COMPLETED if done else TodoItemStatus.NEEDS_ACTION,
                                 completed=completed))
        return rows

    @property
    def todo_items(self):
        return self.rows()

    async def async_update_todo_item(self,item):
        current=next((x for x in self.rows() if x.uid==item.uid),None)
        if current is None:
            raise HomeAssistantError("Unknown or expired CASUD task")
        if (item.summary not in (None,current.summary) or item.due not in (None,current.due)
                or item.description is not None):
            raise HomeAssistantError("Official CASUD task dates and titles are read-only")
        if item.status is not None:
            await self.coordinator.set_completed(item.uid,item.status==TodoItemStatus.COMPLETED)

