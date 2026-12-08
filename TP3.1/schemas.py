from typing import Self
from pydantic import (
    BaseModel,
    PositiveInt,
    computed_field,
    model_validator,
    ConfigDict,
    Field
)


class Process(BaseModel):
    w: bool
    c: bool
    t: bool

    @computed_field
    @property
    def active(self) -> bool: # We can get inactive state using not p.active
        return self.w or self.c

    model_config = ConfigDict(frozen=True)

class System(BaseModel):
    n: int = Field(ge=2)
    processes: tuple[Process, ...] # The index on the tuple is the index of the process

    @model_validator(mode="after")
    def check_processes_index_bound(self) -> Self:
        if len(self.processes) != self.n:
            raise ValueError("Number of processes differs from the given n")
        return self

    def successor(self, index: int) -> Process:
        return self.processes[(index + 1) % self.n]
    
    def successor_index(self, i: int):
        return (i + 1) % self.n
    
    @classmethod
    def initial(cls, n: PositiveInt) -> Self:
        processes = tuple(
            Process(w=False, c=False, t=(i == 0))
            for i in range(n)
        )
        return cls(n=n, processes=processes)

    @property
    def in_error(self) -> bool:
        has_one_in_critical_state = False
        for p in self.processes:
            if p.c and has_one_in_critical_state:
                return True
            if p.c:
                has_one_in_critical_state = True
        return False
    
    def with_changes(self, changes: dict[int, dict[str, bool]]):

        p_list = list(self.processes)
        for index, fields in changes.items():
            if not fields.keys() <= {"w", "c", "t"}:  # model_copy silently ignores unknown keys
                raise ValueError("Wrong keys, needs to be lowercase w, c, t")
            p_list[index] = self.processes[index].model_copy(update=fields)
        return System(n=self.n, processes=tuple(p_list))

    def successors(self, regenera=False):
        successors_l = []
        for i in range(self.n):
            p = self.processes[i]

            #pedir
            if not p.active:
                successors_l.append(("pedir", i, self.with_changes({i:{"w":True}})))

            #entrar
            if p.w and p.t:
                successors_l.append(("entrar", i, self.with_changes({i:{"w": False, "c":True}})))

            #sair
            if p.c:
                j = (i + 1) % self.n
                successors_l.append(("sair", i, self.with_changes({i:{"c": False, "t": False}, j:{"t":True}})))

            #passar
            if not p.active and p.t:
                j = (i + 1) % self.n
                successors_l.append(("passar", i, self.with_changes({i: {"t": False}, j: {"t": True}})))

            #regenerar
            if regenera and p.w and not p.t:
                successors_l.append(("regenerar", i, self.with_changes({i:{"t": True}})))

        return successors_l

    model_config = ConfigDict(frozen=True) # Makes the System model immutable for hashing