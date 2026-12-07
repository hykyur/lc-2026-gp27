# /// script
# dependencies = ["marimo", "z3-solver", "pydantic"]
# requires-python = ">=3.14"
# ///

import marimo

__generated_with = "0.25.0"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo
    from schemas import Process

    class SFOTS:
        def __init__(self, X, I, T, E, name="Σ", prefix="x"):
            self.X, self.I, self.T, self.E, self.name, self.prefix = X, I, T, E, name, prefix
            self._cache = {}





if __name__ == "__main__":
    app.run()