"""Two invented lists. Changes last until the next start."""
from dataclasses import replace
from uuid import uuid4

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature as Feature

from . import Thing


class List(Thing, TodoListEntity):
    _attr_supported_features = Feature.CREATE_TODO_ITEM | Feature.UPDATE_TODO_ITEM | Feature.DELETE_TODO_ITEM | Feature.SET_DUE_DATE_ON_ITEM

    def begin(self, state, a):
        self._attr_todo_items = [TodoItem(uid=str(i), summary=text, status=TodoItemStatus.NEEDS_ACTION) for i, text in enumerate(state)]

    async def async_create_todo_item(self, item):
        self._attr_todo_items = [*self.todo_items, replace(item, uid=uuid4().hex)]
        self.async_write_ha_state()

    async def async_update_todo_item(self, item):
        self._attr_todo_items = [item if t.uid == item.uid else t for t in self.todo_items]
        self.async_write_ha_state()

    async def async_delete_todo_items(self, uids):
        self._attr_todo_items = [t for t in self.todo_items if t.uid not in uids]
        self.async_write_ha_state()


async def async_setup_platform(hass, config, add, info=None):
    add([List("todo.demo_tasks", ["Water the plants", "Water the plants"], {}),
         List("todo.demo_shopping", ["Bread", "Milk"], {})])
