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
    model_config = ConfigDict(frozen=True) # Makes the System model immutable for hashing