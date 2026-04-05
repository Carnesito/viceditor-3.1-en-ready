from abc import ABC, abstractmethod
from collections import deque


class Command(ABC):
    @abstractmethod
    def execute(self) -> None:
        ...

    @abstractmethod
    def undo(self) -> None:
        ...


class EditProvinceCommand(Command):
    def __init__(self, province, field: str, old_value, new_value, scenario_date: str = "1836.1.1", base_scenario: str = "1836.1.1", next_scenario: str = None):
        self.province = province
        self.field = field
        self.old_value = old_value
        self.new_value = new_value
        self.scenario_date = scenario_date
        self.base_scenario = base_scenario
        self.next_scenario = next_scenario

    def execute(self):
        setattr(self.province, self.field, self.new_value)
        if self.scenario_date != self.base_scenario:
            if self.scenario_date not in self.province.history_raw:
                self.province.history_raw[self.scenario_date] = {}
            self.province.history_raw[self.scenario_date][self.field] = self.new_value
            
            # Anti-Leak Checkpoint
            if self.next_scenario:
                if self.next_scenario not in self.province.history_raw:
                    self.province.history_raw[self.next_scenario] = {}
                if self.field not in self.province.history_raw[self.next_scenario]:
                    self.province.history_raw[self.next_scenario][self.field] = self.old_value
        else:
            self.province.base_attributes[self.field] = self.new_value
        self.province.dirty = True

    def undo(self):
        setattr(self.province, self.field, self.old_value)
        if self.scenario_date != self.base_scenario:
            if self.scenario_date in self.province.history_raw:
                self.province.history_raw[self.scenario_date][self.field] = self.old_value
        else:
            self.province.base_attributes[self.field] = self.old_value
        self.province.dirty = True

class UndoRedoStack:
    def __init__(self, max_size: int = 100):
        self._undo_stack: deque[Command] = deque(maxlen=max_size)
        self._redo_stack: deque[Command] = deque(maxlen=max_size)

    def execute(self, command: Command) -> None:
        command.execute()
        self._undo_stack.append(command)
        self._redo_stack.clear()

    def undo(self) -> bool:
        if not self._undo_stack:
            return False
        cmd = self._undo_stack.pop()
        cmd.undo()
        self._redo_stack.append(cmd)
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False
        cmd = self._redo_stack.pop()
        cmd.execute()
        self._undo_stack.append(cmd)
        return True
