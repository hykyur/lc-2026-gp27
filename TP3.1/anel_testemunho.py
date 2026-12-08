# /// script
# dependencies = ["marimo", "z3-solver", "pydantic"]
# requires-python = ">=3.14"
# ///

import marimo

__generated_with = "0.25.0"
app = marimo.App(width="medium")

with app.setup:
    from collections import deque

    import time

    import marimo as mo
    import z3
    from schemas import Process, System

    class SFOTS:
        """Σ ≡ ⟨X, I, T, E⟩. X = {nome: sort}; I, E: estado -> fórmula; T: (s, t) -> fórmula."""

        def __init__(self, X, I, T, E, N, regras, regenera, nome="Σ", prefixo="x"):
            self.X, self.I, self.T, self.E, self.N, self.regras, self.regenera, self.nome, self.prefixo= X, I, T, E, N, regras, regenera, nome, prefixo
            self._cache = {}
            self.base = {v: z3.Const(v, s) for v, s in X.items()}

        def clone(self, p, i):
            """next determinístico: X_i (p = 'X') ou Y_i (p = 'Y')."""
            if (p, i) not in self._cache:
                self._cache[(p, i)] = {v: z3.Const(f"{p}{i}.{v}", s) for v, s in self.X.items()}
            return self._cache[(p, i)]

        def traco(self, n, prefixo=None):
            """R_n ≡ I(X_0) ∧ T(X_0,X_1) ∧ … ∧ T(X_{n-1},X_n)  (traço de exatamente n transições)."""
            S = [self.clone(prefixo or "X", i) for i in range(n + 1)]
            return z3.And([self.I(S[0])] + [self.T(S[i], S[i + 1]) for i in range(n)]), S

        def em(self, f, st):
            """Instancia um predicado escrito nas variáveis base no estado st."""
            return z3.substitute(f, *[(self.base[v], st[v]) for v in self.X])

        def para_base(self, f, st):
            return z3.substitute(f, *[(st[v], self.base[v]) for v in self.X])

    def iguais(current_state, next_state):
        return z3.And([current_state[v] == next_state[v] for v in current_state])

    def iguais_except(current_state, next_state, changed: list[str]):
        return z3.And([current_state[v] == next_state[v] for v in current_state if v not in changed])

    def pedir(current_state, next_state, i):
        return z3.And(
            z3.Not(current_state[f"w{i}"]),
            z3.Not(current_state[f"c{i}"]),
            next_state[f"w{i}"],
            iguais_except(current_state, next_state, [f"w{i}"])
        )

    def entrar(current_state, next_state, i):
        return z3.And(
            current_state[f"w{i}"],
            current_state[f"t{i}"],
            z3.Not(next_state[f"w{i}"]),
            next_state[f"c{i}"],
            iguais_except(current_state, next_state, [f"w{i}", f"c{i}"])
        )

    def sair(current_state, next_state, i, N):
        j = (i + 1) % N
        return z3.And(
            current_state[f"c{i}"],
            z3.Not(next_state[f"c{i}"]),
            z3.Not(next_state[f"t{i}"]),
            next_state[f"t{j}"],
            iguais_except(current_state, next_state, [f"c{i}", f"t{i}", f"t{j}"])
        )

    def passar(current_state, next_state, i, N):
        j = (i + 1) % N
        return z3.And(
            z3.Not(current_state[f"w{i}"]),
            z3.Not(current_state[f"c{i}"]),
            current_state[f"t{i}"],
            z3.Not(next_state[f"t{i}"]),
            next_state[f"t{j}"],
            iguais_except(current_state, next_state, [f"t{i}", f"t{j}"])
        )

    def regenerar(current_state, next_state, i):
        return z3.And(
            current_state[f"w{i}"],
            z3.Not(current_state[f"t{i}"]),
            next_state[f"t{i}"],
            iguais_except(current_state, next_state, [f"t{i}"])
        )

    def anel(N, regenera=False):
        if N < 2:  # com N = 1 o sucessor é o próprio processo: sair/passar seriam contraditórias
            raise ValueError("o anel precisa de N >= 2 processos")
        BOOL = z3.BoolSort()
        X = {f"{v}{i}": BOOL for v in "wct" for i in range(N)}

        def I(current_state):
            return z3.And(
                *[
                    z3.And(
                        z3.Not(current_state[f"w{i}"]),
                        z3.Not(current_state[f"c{i}"]),
                        current_state[f"t{i}"] == (i == 0)
                    )
                    for i in range(N)
                ]
            )

        def regras(current_state, next_state):
            res = []
            for i in range(N):
                res += [
                    ("pedir", i, pedir(current_state, next_state, i)),
                    ("entrar", i, entrar(current_state, next_state, i)),
                    ("sair", i, sair(current_state, next_state, i, N)),
                    ("passar", i, passar(current_state, next_state, i, N)),
                ]
                if regenera:
                    res.append(("regenerar", i, regenerar(current_state, next_state, i)))
            return res

        def T(current_state, next_state):
            return z3.Or([f for _, _, f in regras(current_state, next_state)])

        def E(current_state):
            return z3.Or(
                *[
                    z3.And(current_state[f"c{i}"], current_state[f"c{j}"])
                    for i in range(N)
                    for j in range(i + 1, N)
                ]
            )

        S = SFOTS(X, I, T, E, N, regras, regenera)
        return S



@app.cell
def _():
    mo.md(r"""
    # TP3 — Exercício 1: exclusão mútua num anel com testemunho

    $N$ processos dispostos em anel partilham um único **testemunho**: só quem o tem entra na
    secção crítica e, ao sair, passa-o ao vizinho $i+1 \bmod N$. Cada processo $i$ tem três
    variáveis booleanas: $w_i$ (à espera), $c_i$ (na secção crítica) e $t_i$ (tem o
    testemunho). A propriedade de segurança é que **nunca há dois processos na secção crítica**.
    Na variante com **regeneração**, um processo à espera e sem testemunho pode criar um novo,
    e a propriedade deixa de valer.

    Correspondência entre os requisitos do enunciado e o notebook:

    | requisito | onde |
    |---|---|
    | R1 — SFOTS | `anel(N, regenera)` e a classe `SFOTS` (célula de *setup*) |
    | R2 — $k$-indução | `k_inducao(S, k)` |
    | R3 — PDR, interpolantes, verificação | `cfa_translator` + `PDR`, `itp_mc`, `e_invariante` |
    | R4 — traço de erro | `bmc(S, K)`, `traco_valido`, `traco_no_sfots` |
    | R5 — comparação | tabela da alínea 5 |
    | referência independente | `bfs` com `Process`/`System` de `schemas.py` (Python, sem Z3) |

    Todas as verificações pedidas em *"Como testar/validar"* são `assert`s: se o notebook corre
    até ao fim, passaram. Seguindo o enunciado, os testes usam $N \le 3$.
    """)
    return


@app.cell
def _():
    mo.md(r"""
    ## Alínea 1 — O SFOTS $\Sigma = \langle \mathsf{X}, \mathsf{I}, \mathsf{T}, \mathsf{E}\rangle$

    O código está na célula de *setup*, para poder ser usado por todas as funções do notebook.

    **Variáveis.** $\mathsf{X} = \{w_i, c_i, t_i : 0 \le i < N\}$, todas `Bool`, guardadas como
    dicionário `nome → sort`, como nos notebooks do Capítulo 4. `S.clone(p, i)` cria, uma única
    vez, a cópia $\mathsf{X}_i$ (`p = "X"`) ou $\mathsf{Y}_i$ (`p = "Y"`): é o operador
    $\mathsf{next}$ determinístico. Com $\mathsf{X} =$ `S.clone("X", 0)`, a cópia
    $\mathsf{X}'$ é `S.clone("X", 1)`. Um estado é um dicionário `nome → variável`, e
    $\mathsf{I}$, $\mathsf{T}$, $\mathsf{E}$ são funções de estados, por isso instanciam-se em
    qualquer cópia $\mathsf{X}_0, \dots, \mathsf{X}_k$. `S.base` são as variáveis sem índice;
    `S.em` e `S.para_base` passam um predicado entre as variáveis base e uma cópia (são usadas
    pelo algoritmo de interpolantes). `S.traco(n)` constrói
    $\mathsf{R}_n \equiv \mathsf{I}(\mathsf{X}_0) \land \mathsf{T}(\mathsf{X}_0,\mathsf{X}_1)
    \land \dots \land \mathsf{T}(\mathsf{X}_{n-1},\mathsf{X}_n)$.

    **Estado inicial.** $\mathsf{I} \equiv \bigwedge_i (\neg w_i \land \neg c_i) \land t_0
    \land \bigwedge_{i \ne 0} \neg t_i$.

    **Transição.** $\mathsf{T}$ é a disjunção de uma fórmula por regra e por processo
    (`S.regras(X, X')` devolve a lista `(regra, processo, fórmula)`). Cada fórmula junta a
    **guarda** (sobre $\mathsf{X}$), o **efeito** (sobre $\mathsf{X}'$) e a *frame condition*:
    todas as variáveis que a regra não altera ficam iguais (`iguais_except`). É a *frame
    condition* que garante que, em cada transição, só um processo se move. Com
    `regenera=True` junta-se a regra **regenerar**.

    **Erro.** $\mathsf{E} \equiv \bigvee_{i<j} c_i \land c_j$.

    Exige-se $N \ge 2$: com $N = 1$ o sucessor de um processo é ele próprio, e **sair** e
    **passar** pediriam $t_0' = \mathtt{False}$ e $t_0' = \mathtt{True}$ ao mesmo tempo.

    **Estados concretos.** `schemas.py` define `Process` e `System` (modelos `pydantic`
    imutáveis, logo comparáveis e com *hash*). `System.successors(regenera)` implementa as mesmas
    regras em Python, sem Z3: é a referência independente usada para validar tudo o resto.
    """)
    return


@app.cell
def _():
    _S = anel(2)
    _x, _x1 = _S.clone("X", 0), _S.clone("X", 1)
    mo.md(f"""
    Para $N = 2$: `I` = `{z3.simplify(_S.I(_x))}`, `E` = `{_S.E(_x)}`;
    $\\mathsf{{T}}$ tem {len(_S.regras(_x, _x1))} disjunções (4 regras × 2 processos), e
    {len(anel(2, regenera=True).regras(_x, _x1))} com regeneração.
    """)
    return


@app.cell
def _():
    mo.md(r"""
    ### Referência independente: pesquisa em largura

    `bfs(n, regenera)` explora os estados acessíveis com as regras escritas em Python
    (`System.successors`), sem Z3. Devolve o conjunto de estados visitados e, se
    encontrar um estado de erro, o traço **mais curto** até ele, como lista de
    `(regra, processo, estado)`. Se o traço for `None`, todos os estados acessíveis
    foram visitados e o sistema é seguro. Com `parar_no_erro=False` visita sempre
    todos os estados acessíveis (o traço vem então `None`).
    """)
    return


@app.function
def bfs(n: int, regenera: bool = False, parar_no_erro: bool = True) -> tuple[set[System], list | None]:
    init = System.initial(n)
    parent = {init: None}  # estado -> (anterior, regra, processo); serve também de visitados
    queue = deque([init])
    while queue:
        current_state = queue.popleft()
        if parar_no_erro and current_state.in_error:
            trace = []
            while parent[current_state] is not None:
                prev, rule, i = parent[current_state]
                trace.append((rule, i, current_state))
                current_state = prev
            return set(parent), trace[::-1]
        for rule, i, nxt in current_state.successors(regenera):
            if nxt not in parent:
                parent[nxt] = (current_state, rule, i)
                queue.append(nxt)
    return set(parent), None


@app.cell
def _():
    _linhas = []
    for _n in range(2, 6):
        _seguro, _tr_seguro = bfs(_n)
        # um testemunho: detentor inativo/à espera/na SC (3·N), restantes inativos/à espera (2^(N-1))
        assert _tr_seguro is None and len(_seguro) == 3 * _n * 2 ** (_n - 1)
        _, _tr = bfs(_n, regenera=True)
        assert _tr is not None and len(_tr) == 5 and _tr[-1][2].in_error
        _linhas.append(
            f"| {_n} | {len(_seguro)} | {', '.join(f'{r}({i})' for r, i, _ in _tr)} |"
        )
    mo.md(
        "| N | estados acessíveis (seguro) | traço de erro mais curto (com regeneração) |\n"
        "|---|---|---|\n" + "\n".join(_linhas)
    )
    return


@app.cell
def _():
    mo.md(r"""
    ### O SFOTS em Z3 coincide com a referência

    Para cada estado acessível $s$ (obtido pela BFS, sem Z3), enumeram-se com
    $\mathsf{SAT}^+$ todos os modelos de $\mathsf{T}(s, \mathsf{X}')$, bloqueando cada
    um, e compara-se esse conjunto com `System.successors`. Verifica-se também que
    $\mathsf{I}$ só admite o estado inicial e que $\mathsf{E}$ coincide com `in_error`.
    Na variante com regeneração a BFS não para no primeiro erro, para cobrir todos
    os estados acessíveis.
    Por fim, `to_system` (modelo do Z3 → `System`) é testado em ida e volta:
    fixar as variáveis com `para_valores(st)` e descodificar o modelo devolve `st`.
    """)
    return


@app.function
def para_valores(system: System) -> dict[str, bool]:
    """Estado concreto -> valores das variáveis do SFOTS ("w0", "c0", "t0", ...)."""
    return {f"{v}{i}": getattr(p, v) for i, p in enumerate(system.processes) for v in "wct"}

@app.function
def to_system(model, state) -> System:
    processes = []
    N = len(state) // 3
    for i in range(N):
        w = z3.is_true(model.eval(state[f"w{i}"], model_completion=True))
        c = z3.is_true(model.eval(state[f"c{i}"], model_completion=True))
        t = z3.is_true(model.eval(state[f"t{i}"], model_completion=True))
        processes.append(Process(w=w, c=c, t=t))
    return System(n=N, processes=tuple(processes))

@app.function
def mostra(st: System) -> str:
    """Estado em texto: por processo, - inativo, W à espera, C na secção crítica; * testemunho."""
    return " ".join(("C" if p.c else "W" if p.w else "-") + ("*" if p.t else " ") for p in st.processes)


@app.cell
def _():
    def _fixa(estado, valores):
        return [estado[k] == v for k, v in valores.items()]

    def _sucessores_z3(S, s, t, valores):
        _sol = z3.Solver()
        _sol.add(S.T(s, t), *_fixa(s, valores))
        _res = set()
        while _sol.check() == z3.sat:
            _m = _sol.model()
            _nv = {k: z3.is_true(_m.eval(t[k], model_completion=True)) for k in t}
            _res.add(frozenset(_nv.items()))
            _sol.add(z3.Or([t[k] != v for k, v in _nv.items()]))
        return _res

    def _sat(*fs):
        _sol = z3.Solver()
        _sol.add(*fs)
        return _sol.check() == z3.sat

    _linhas = []
    for _reg in (False, True):
        for _n in range(2, 5):
            _S = anel(_n, _reg)
            _s, _t = _S.clone("X", 0), _S.clone("X", 1)
            _estados, _ = bfs(_n, _reg, parar_no_erro=False)
            for _st in _estados:
                _esperado = {frozenset(para_valores(y).items()) for _, _, y in _st.successors(_reg)}
                assert _sucessores_z3(_S, _s, _t, para_valores(_st)) == _esperado, _st
                assert _sat(_S.E(_s), *_fixa(_s, para_valores(_st))) == _st.in_error, _st
            _ini = para_valores(System.initial(_n))
            assert not _sat(_S.I(_s), z3.Or([_s[k] != v for k, v in _ini.items()]))
            assert not _sat(_S.I(_s), _S.E(_s))
            for _st in _estados:  # ida e volta de to_system
                _sol = z3.Solver()
                _sol.add(*_fixa(_s, para_valores(_st)))
                assert _sol.check() == z3.sat and to_system(_sol.model(), _s) == _st
            _linhas.append(f"| {_n} | {'sim' if _reg else 'não'} | {len(_estados)} | ✅ |")
    mo.md(
        "| N | regeneração | estados acessíveis | T, I e E coincidem com a referência |\n"
        "|---|---|---|---|\n" + "\n".join(_linhas)
    )
    return


@app.cell
def _():
    mo.md(r"""
    ## Alínea 2 — $k$-indução

    A propriedade é $P \equiv \neg\mathsf{E}$. Com as cópias $\mathsf{X}_0, \dots,
    \mathsf{X}_k$, sejam $P^k \equiv P(\mathsf{X}_0) \land \dots \land P(\mathsf{X}_{k-1})$ e
    $\mathsf{T}^k \equiv \bigwedge_{i<k} \mathsf{T}(\mathsf{X}_i, \mathsf{X}_{i+1})$. A
    $k$-indução prova $G\,P$ se forem insatisfazíveis

    - o **caso base** $\mathsf{I}(\mathsf{X}_0) \land \mathsf{T}^{k-1} \land \neg P^k$
      (nenhum traço a partir de $\mathsf{I}$ com $k$ estados viola $P$), e
    - o **passo indutivo** $P^k \land \mathsf{T}^k \land \neg P(\mathsf{X}_k)$ ($k$ estados
      seguidos sem erro nunca são seguidos de um erro).

    `k_inducao(S, k)` devolve `(caso base, passo, contra-exemplo)`. Quando o passo é `sat`, o
    contra-exemplo são os $k+1$ estados do modelo, descodificados com `to_system`.
    """)
    return


@app.function
def k_inducao(S: SFOTS, k):
    X = [S.clone("X", i) for i in range(k + 1)]
    P = [z3.Not(S.E(x)) for x in X]
    T = [S.T(X[i], X[i + 1]) for i in range(k)]

    # Base case check
    s = z3.Solver()
    s.add(S.I(X[0]))
    s.add(T[:k-1])
    s.add(z3.Not(z3.And(P[:k])))

    result_base = s.check()

    # Inductive step check
    s = z3.Solver()
    s.add(P[:k])
    s.add(T)
    s.add(z3.Not(P[k]))

    result_step = s.check()

    contra_exemplo = [to_system(s.model(), x) for x in X] if result_step == z3.sat else None
    return result_base, result_step, contra_exemplo

@app.cell
def _():
    def _viola(st):
        """O que o estado tem de impossível num estado acessível."""
        motivos = []
        _tokens = sum(p.t for p in st.processes)
        if _tokens != 1:
            motivos.append(f"tem {_tokens} testemunhos")
        motivos += [f"o processo {i} está na secção crítica sem testemunho"
                    for i, p in enumerate(st.processes) if p.c and not p.t]
        motivos += [f"o processo {i} está à espera e na secção crítica"
                    for i, p in enumerate(st.processes) if p.c and p.w]
        return "; ".join(motivos) or "não é acessível"

    _linhas = []
    for _n, _ks in ((2, range(1, 6)), (3, range(1, 7))):
        _S = anel(_n)
        _acessiveis = bfs(_n)[0]
        for _k in _ks:
            _base, _passo, _cex = k_inducao(_S, _k)
            assert _base == z3.unsat  # o anel é seguro: o caso base nunca falha
            if _cex is not None:
                assert _cex[0] not in _acessiveis  # o contra-exemplo ao passo não é acessível
            _linhas.append(f"| {_n} | {_k} | {_base} | {_passo} | {'prova' if _passo == z3.unsat else 'falha'} |")
    assert k_inducao(anel(2), 4)[1] == z3.sat and k_inducao(anel(2), 5)[1] == z3.unsat
    assert all(k_inducao(anel(3), _k)[1] == z3.sat for _k in range(1, 7))

    _, _, _cex = k_inducao(anel(2), 1)
    mo.md(
        "| N | k | caso base | passo indutivo | resultado |\n|---|---|---|---|---|\n"
        + "\n".join(_linhas)
        + f"""

    Com $N = 2$ a $k$-indução só prova a segurança a partir de $k = 5$; com $N = 3$ continua a
    falhar em $k = 6$. O caso base passa sempre, porque o anel é seguro.

    **Contra-exemplo ao passo indutivo, $N = 2$, $k = 1$** (`-` inativo, `W` à espera, `C` na
    secção crítica, `*` testemunho):

    | estado | processos 0, 1 |
    |---|---|
    | $\\mathsf{{X}}_0$ | `{mostra(_cex[0])}` |
    | $\\mathsf{{X}}_1$ | `{mostra(_cex[1])}` |

    **Por que não é acessível.** $\\mathsf{{X}}_0$ satisfaz $P$ (não há dois processos na
    secção crítica), mas não pertence ao conjunto de estados acessíveis calculado pela BFS:
    {_viola(_cex[0])}. Nos estados acessíveis há sempre exatamente um testemunho e quem está
    na secção crítica tem-no (ver o invariante da alínea 3). O passo indutivo só assume
    $\\neg\\mathsf{{E}}$, que é mais fraco, por isso o Z3 pode escolher um estado como este, a
    partir do qual uma única transição leva a dois processos na secção crítica. Aumentar $k$
    obriga o contra-exemplo a começar por $k$ estados seguidos sem erro, mas os estados
    inacessíveis também formam cadeias longas sem erro, e o $k$ necessário cresce com $N$.
    """
    )
    return


@app.cell
def _():
    mo.md(r"""
    ## Alínea 3 — Verificação da segurança

    ### Verificação independente: `e_invariante`

    `e_invariante(S, inv)` testa, sem usar nenhum dos algoritmos, que `inv` é um invariante
    indutivo que separa $\mathsf{I}$ de $\mathsf{E}$: as fórmulas
    $\mathsf{I} \land \neg\mathsf{inv}$, $\mathsf{inv} \land \mathsf{T} \land \neg\mathsf{inv}'$ e
    $\mathsf{inv} \land \mathsf{E}$ têm de ser **todas** insatisfazíveis, cada uma no seu
    *solver*. `inv` é uma fórmula sobre `S.clone("X", 0)`; $\mathsf{inv}'$ obtém-se trocando
    $\mathsf{X}_0$ por $\mathsf{X}_1$. `is_unsat` só aceita `unsat`, por isso um `unknown`
    conta como falha.

    **Invariante escrito à mão (extensão opcional).** O argumento informal do enunciado diz-se
    assim: há **exatamente um testemunho** e **quem está na secção crítica tem-no**,
    $$J \equiv \big(\textstyle\sum_i t_i = 1\big) \land \bigwedge_i (c_i \to t_i).$$
    Se dois processos estivessem na secção crítica, ambos teriam o testemunho, o que contradiz
    a unicidade; logo $J \land \mathsf{E}$ é insatisfazível. $J$ é indutivo: **pedir** não
    toca em $c$ nem $t$; **entrar** exige $t_i$; **sair** e **passar** movem o único
    testemunho de $i$ para $i+1$ e deixam $c_i$ falso. Com **regenerar** deixa de o ser:
    a regra cria um segundo testemunho. A célula seguinte confirma isto e testa também dois
    candidatos que não são invariantes.
    """)
    return


@app.function
def is_unsat(*P):
    s = z3.Solver()
    s.add(*P)
    r = s.check()
    if r == z3.unsat:
        return True

    return False


@app.function
def e_invariante(S: SFOTS, inv):
    s = S.clone("X", 0)
    t = S.clone("X", 1)
    inv_ = z3.substitute(inv, *zip(s.values(), t.values()))
    first = z3.And(S.I(s), z3.Not(inv))
    second = z3.And(inv, S.T(s, t), z3.Not(inv_))
    third = z3.And(inv, S.E(s))
    tests = [is_unsat(first), is_unsat(second), is_unsat(third)]
    return all(tests)

@app.function
def invariante_manual(S: SFOTS):
    """J: exatamente um testemunho e c_i -> t_i, sobre S.clone("X", 0)."""
    s = S.clone("X", 0)
    um_testemunho = z3.PbEq([(s[f"t{i}"], 1) for i in range(S.N)], 1)
    return z3.And(um_testemunho, *[z3.Implies(s[f"c{i}"], s[f"t{i}"]) for i in range(S.N)])


@app.cell
def _():
    for _n in (2, 3):
        _S, _Sr = anel(_n), anel(_n, regenera=True)
        _x = _S.clone("X", 0)
        assert e_invariante(_S, invariante_manual(_S))
        assert not e_invariante(_Sr, invariante_manual(_Sr))
        assert not e_invariante(_S, z3.Not(_S.E(_x)))  # ¬E não é indutivo (alínea 2)
        assert not e_invariante(_S, z3.BoolVal(True))  # não separa I de E
    mo.md(
        "✅ Para $N = 2, 3$: $J$ é invariante do anel e deixa de o ser com regeneração; "
        "$\\neg\\mathsf{E}$ e $\\mathtt{True}$ são rejeitados."
    )
    return


@app.cell
def _():
    mo.md(r"""
    ### PDR (`pdr_lia.py`)

    As definições seguintes (`mbp`, `literais`, `conj`, `CFA`, `Limite`, `PDR`,
    `e_modelo`, `concretiza`, `spacer`) foram copiadas **sem alterações** de
    `cap4/pdr_lia.py` do [repositório LC](https://github.com/jmvalenca/LC.git)
    (commit `fafa7d4`). Só mudou o invólucro: deixaram de ser células e passaram a
    funções e classes do notebook, para poderem ser usadas por `cfa_translator`.
    """)
    return


@app.function
def mbp(model, elim, fml):
    """Model-based projection: elimina as variáveis `elim` de `fml`, guiado por `model`.
    O resultado R satisfaz  model ⊨ R  e  R → ∃ elim · fml."""
    n = len(elim)
    arr = (z3.z3types.Ast * n)(*[v.as_ast() for v in elim])
    r = z3.Z3_qe_model_project(fml.ctx_ref(), model.model, n, arr, fml.as_ast())
    return z3.ExprRef(r, fml.ctx)



@app.function
def literais(f):
    """Fórmula (conjunção) -> lista de literais; igualdades inteiras partidas em ≤ e ≥."""
    f = z3.simplify(f)
    if z3.is_true(f):
        return []
    if z3.is_and(f):
        return [l for c in f.children() for l in literais(c)]
    if z3.is_eq(f) and z3.is_int(f.arg(0)):
        return [f.arg(0) <= f.arg(1), f.arg(0) >= f.arg(1)]
    return [f]



@app.function
def conj(cubo):
    return z3.And(cubo) if len(cubo) > 1 else (cubo[0] if cubo else z3.BoolVal(True))
@app.class_definition
class CFA:
    """Variáveis inteiras, local inicial, local de erro e uma relação τ(X,X') por ramo."""

    def __init__(self, nomes, ramos, programa, init="system", error="error"):
        self.nomes = nomes
        self.X = [z3.Int(n) for n in nomes]
        self.Xp = [z3.Int(n + "'") for n in nomes]
        self.init, self.error = init, error
        self.ramos = ramos
        self.programa = programa
        self.locais = sorted({l for e in ramos for l in e},
                             key=lambda l: (l != init, l == error))

    def linha(self, f):                 # f(X) -> f(X')
        return z3.substitute(f, *zip(self.X, self.Xp))

    def entradas(self, l):              # ramos que chegam a l
        return [(a, t) for (a, b), t in self.ramos.items() if b == l]

@app.class_definition
class Limite(Exception):
    pass

@app.class_definition
class PDR:
    def __init__(self, S, generalizar=True, usar_mbp=True, max_N=10, max_passos=300):
        self.S, self.generalizar, self.usar_mbp = S, generalizar, usar_mbp
        self.max_N, self.max_passos = max_N, max_passos
        self.lemas = {l: [] for l in S.locais}    # local -> [[cubo, nível]] ; lema = ¬cubo
        self.N, self.passos, self.log = 0, 0, []

    def nota(self, acao, local, formula):
        self.log.append({"N": self.N, "ação": acao, "local": local, "fórmula": formula})

    def F(self, i, l):
        """Frame F_i(ℓ): conjunção dos lemas de nível ≥ i."""
        if l == self.S.init:
            return z3.BoolVal(True)
        if i == 0:
            return z3.BoolVal(False)
        return z3.And([z3.Not(conj(c)) for c, k in self.lemas[l] if k >= i])

    def tem_predecessor(self, cubo, l, i):
        """Algum ramo (a,l) com F_{i-1}(a) ∧ τ ∧ cubo' satisfazível?"""
        for a, tau in self.S.entradas(l):
            s = z3.Solver()
            s.add(self.F(i - 1, a), tau, self.S.linha(conj(cubo)))
            if s.check() == z3.sat:
                return a, tau, s.model()
        return None

    def predecessor(self, tau, cubo, m):
        S = self.S
        if self.usar_mbp:      # cubo de (des)igualdades lineares: cobre infinitos estados
            return literais(mbp(m, S.Xp, z3.And(tau, S.linha(conj(cubo)))))
        return [v == m.eval(v, model_completion=True) for v in S.X]   # um só estado

    def generaliza(self, cubo, l, i):
        """Retira literais enquanto o cubo continuar sem predecessores em F_{i-1}."""
        if not self.generalizar:
            return cubo
        cubo = list(cubo)
        for lit in list(cubo):
            menor = [k for k in cubo if not k.eq(lit)]
            if self.tem_predecessor(menor, l, i) is None:
                cubo = menor
        return cubo

    def novo_lema(self, cubo, l, nivel):
        for lem in self.lemas[l]:
            if len(lem[0]) == len(cubo) and all(a.eq(b) for a, b in zip(lem[0], cubo)):
                lem[1] = max(lem[1], nivel)
                return
        self.lemas[l].append([cubo, nivel])

    def bloqueia(self, cubo, l, i):
        """Trata a obrigação (cubo, l, i). Devolve None ou o caminho de um contra-exemplo."""
        S = self.S
        pilha = [(cubo, l, i, None)]
        while pilha:
            self.passos += 1
            if self.passos > self.max_passos:
                raise Limite
            ob = pilha[-1]
            cubo, l, i, _ = ob
            if l == S.init:                       # P_system = True: é um estado inicial
                caminho = []
                while ob:
                    caminho.append(ob[1])
                    ob = ob[3]
                self.nota("contra-exemplo", "", " → ".join(caminho))
                return caminho
            r = self.tem_predecessor(cubo, l, i)
            if r is None:
                g = self.generaliza(cubo, l, i)
                j = i                             # empurra o lema o mais longe possível
                while j < self.N and self.tem_predecessor(g, l, j + 1) is None:
                    j += 1
                self.novo_lema(g, l, j)
                self.nota(f"lema em F_{j}", l, str(z3.simplify(z3.Not(conj(g)))))
                pilha.pop()
            else:
                a, tau, m = r
                p = self.predecessor(tau, cubo, m)
                self.nota(f"obrigação de nível {i - 1}", a, str(conj(p)))
                pilha.append((p, a, i - 1, ob))
        return None

    def propaga(self):
        """Empurra lemas; devolve i se F_i = F_{i+1} em todos os locais."""
        for i in range(1, self.N + 1):
            for l in self.S.locais:
                for lem in self.lemas[l]:
                    if lem[1] == i and self.tem_predecessor(lem[0], l, i + 1) is None:
                        lem[1] = i + 1
            if all(k != i for l in self.S.locais for _, k in self.lemas[l]):
                return i
        return None

    def resolve(self):
        S = self.S
        try:
            while self.N < self.max_N:
                self.N += 1
                self.nota("novo frame", "", f"N = {self.N}")
                cex = self.bloqueia([], S.error, self.N)
                if cex:
                    return "unsat", cex
                i = self.propaga()
                if i is not None:
                    self.nota("ponto fixo", "", f"F_{i} = F_{i + 1}")
                    return "sat", {l: z3.simplify(self.F(i + 1, l)) for l in S.locais}
        except Limite:
            self.nota("limite de passos", "", f"{self.max_passos} obrigações tratadas")
        return "unknown", None

@app.function
def e_modelo(S, inv):
    """Verificação independente: `inv` satisfaz todas as CHC's?"""
    if not z3.is_true(inv[S.init]):
        return False
    for (a, b), tau in S.ramos.items():
        s = z3.Solver()
        s.add(inv[a], tau, z3.Not(S.linha(inv[b])))
        if s.check() != z3.unsat:
            return False
    s = z3.Solver()
    s.add(inv[S.error])
    return s.check() == z3.unsat



@app.function
def concretiza(S, caminho):
    """Valores concretos ao longo do caminho do contra-exemplo (BMC sobre esse caminho)."""
    E = [[z3.Int(f"{n}_{i}") for n in S.nomes] for i in range(len(caminho))]
    s = z3.Solver()
    for i, e in enumerate(zip(caminho, caminho[1:])):
        s.add(z3.substitute(S.ramos[e], *zip(S.X, E[i]), *zip(S.Xp, E[i + 1])))
    if s.check() != z3.sat:
        return None
    m = s.model()
    return [{"local": caminho[i],
             **{n: m.eval(v, model_completion=True).as_long() for n, v in zip(S.nomes, E[i])}}
            for i in range(len(caminho))]



@app.function
def spacer(S, timeout_ms=10_000):
    """O mesmo sistema de CHC's entregue ao Spacer."""
    P = {l: z3.Function("P_" + l, *[z3.IntSort()] * len(S.X), z3.BoolSort()) for l in S.locais}
    s = z3.SolverFor("HORN")
    s.set("timeout", timeout_ms)
    s.add(z3.ForAll(S.X, P[S.init](*S.X)))
    for (a, b), tau in S.ramos.items():
        s.add(z3.ForAll(S.X + S.Xp, z3.Implies(z3.And(P[a](*S.X), tau), P[b](*S.Xp))))
    s.add(z3.ForAll(S.X, z3.Implies(P[S.error](*S.X), False)))
    r = s.check()
    inv = None
    if r == z3.sat:
        m = s.model()
        inv = {l: z3.simplify(m.eval(P[l](*S.X))) for l in S.locais}
    return str(r), inv


@app.cell
def _():
    mo.md(r"""
    #### Tradução do SFOTS para um CFA

    O `pdr_lia.py` só aceita variáveis `Int`. Cada booleano $b$ passa a um inteiro
    restringido a $\{0,1\}$, lido como $b \equiv (b = 1)$. Nenhuma fórmula é reescrita:
    `I`, `T` e `E` são chamadas com estados cujas entradas são `Int(b) == 1` (para
    $\mathsf{X}$) e `Int(b') == 1` (para $\mathsf{X}'$). Com
    $D(\mathsf{X}') \equiv \bigwedge_b 0 \le b' \le 1$, o CFA tem um só local de trabalho:

    | ramo | relação $\tau$ |
    |---|---|
    | `system → do` | $\mathsf{I}(\mathsf{X}') \land D(\mathsf{X}')$ |
    | `do → do` | $\mathsf{T}(\mathsf{X},\mathsf{X}') \land D(\mathsf{X}')$ |
    | `do → error` | $\mathsf{E}(\mathsf{X}) \land \mathsf{X}'=\mathsf{X} \land D(\mathsf{X}')$ |

    **Justificação.** Todos os ramos que escrevem em $\mathsf{X}'$ impõem $D$, por isso
    todo o estado que chega a `do` tem as variáveis em $\{0,1\}$. Nesse domínio,
    $b \mapsto (b=1)$ é uma bijeção entre os estados inteiros e os booleanos, e cada
    $\tau$ é a fórmula booleana correspondente. Os estados acessíveis em `do` são
    então exatamente os estados acessíveis do SFOTS, e `error` é acessível sse
    $\mathsf{E}$ o é. Sem $D$, o PDR podia chegar a estados com $b=2$ ou $b=-1$, que
    não existem no anel.

    **Leitura do resultado.** O `PDR` fala de CHCs: `"sat"` quer dizer que as CHCs
    têm modelo, ou seja, o anel é **seguro**, e `testemunha["do"]` é o invariante;
    `"unsat"` quer dizer que `error` é acessível (**inseguro**). Para verificar o
    invariante com `e_invariante`, `inv_para_bool` troca cada `Int(b)` por
    `If(b, 1, 0)` sobre `S.clone("X", 0)`.
    """)
    return


@app.function
def cfa_translator(S: SFOTS) -> CFA:
    nomes = list(S.X)
    X = {v: z3.Int(v) == 1 for v in nomes}
    Xp = {v: z3.Int(v + "'") == 1 for v in nomes}
    dominio = z3.And([z3.And(0 <= z3.Int(v + "'"), z3.Int(v + "'") <= 1) for v in nomes])
    fica = z3.And([z3.Int(v + "'") == z3.Int(v) for v in nomes])
    ramos = {
        ("system", "do"): z3.And(S.I(Xp), dominio),
        ("do", "do"): z3.And(S.T(X, Xp), dominio),
        ("do", "error"): z3.And(S.E(X), fica, dominio),
    }
    return CFA(nomes, ramos, "anel com testemunho")


@app.function
def inv_para_bool(S: SFOTS, inv):
    s = S.clone("X", 0)
    return z3.substitute(inv, *[(z3.Int(v), z3.If(s[v], 1, 0)) for v in S.X])

@app.cell
def _():
    _S = anel(2)
    _cfa = cfa_translator(_S)
    _pdr = PDR(_cfa, max_N=20, max_passos=5000)
    _res, _test = _pdr.resolve()
    assert _res == "sat" and e_modelo(_cfa, _test)
    assert e_invariante(_S, inv_para_bool(_S, _test["do"]))
    _lemas = [str(z3.simplify(z3.Not(conj(c)))) for c, _ in _pdr.lemas["do"]]
    mo.md(
        f"""
    **Exemplo, $N = 2$.** O PDR responde `{_res}` (seguro) com {_pdr.N} *frames*. O invariante
    de `do` é a conjunção de {len(_lemas)} lemas, cada um a negação de um cubo bloqueado;
    passa em `e_modelo` (CHCs) e, traduzido com `inv_para_bool`, em `e_invariante`:

    """
        + "\n".join(f"- `{l}`" for l in _lemas)
        + """

    Cada lema exclui uma combinação de valores que não ocorre em nenhum estado acessível,
    por exemplo dois testemunhos ao mesmo tempo ou a secção crítica sem testemunho: o
    invariante é construído aos pedaços, um cubo bloqueado de cada vez.
    """
    )
    return


@app.cell
def _():
    mo.md(r"""
    ### Algoritmo de interpolantes e invariantes: `itp_mc`

    Segue `model_check` de `cap4_1_mc_interpolantes.py` (1ª parte do Capítulo 4). Com
    $\mathsf{R}_n \equiv \mathsf{I} \land \mathsf{T}^n$ sobre $\mathsf{X}_0..\mathsf{X}_n$,
    $\mathsf{U}_m \equiv \mathsf{E} \land (\mathsf{T}^{-1})^m$ sobre $\mathsf{Y}_0..\mathsf{Y}_m$
    e $Q_{n,m} \equiv \mathsf{R}_n \land (\mathsf{X}_n = \mathsf{Y}_m) \land \mathsf{U}_m$:

    1. se $\mathsf{I} \land \mathsf{E}$ é satisfazível, o sistema é inseguro;
    2. se $Q_{n,m}$ é satisfazível, há um traço de $\mathsf{I}$ até $\mathsf{E}$ com $n+m$
       transições: **inseguro**, com o par $(n,m)$;
    3. $C$ é um interpolante de $(\mathsf{R}_n \land \mathsf{X}_n = \mathsf{Y}_m,\ \mathsf{U}_m)$:
       só fala de $\mathsf{Y}_m$, contém os estados acessíveis em $n$ passos e é disjunto dos
       que chegam ao erro em $m$ passos;
    4. se $C$ é invariante de $\mathsf{T}$, o sistema é **seguro**, com invariante $C$;
    5. **majorante**: $S \leftarrow C$; enquanto $S \land \mathsf{T} \land \mathsf{U}_m$ for
       insatisfazível, calcula-se o interpolante $C^*$ de
       $(S(\mathsf{X}_n) \land \mathsf{T}(\mathsf{X}_n, \mathsf{Y}_m),\ \mathsf{U}_m)$; se
       $C^* \to S$, $S$ é invariante (**seguro**); senão $S \leftarrow S \lor C^*$. No máximo
       `max_maj = 8` iterações;
    6. incrementa-se $n$ ou $m$ e volta-se ao passo 2, no máximo `max_iter = 10` vezes.

    **Estratégia.** `"alternada"` incrementa $n$ e $m$ à vez. A satisfazibilidade de $Q_{n,m}$ só
    depende de $n+m$ (o traço tem $n+m$ transições), por isso avançar um índice de cada vez
    cobre todos os comprimentos.

    **Interpolantes.** `interpolate` (e `free_vars`) foram copiados sem alterações de
    `cap4_3_chc_exemplos.py` (3ª parte): o interpolante é o modelo do Spacer para o sistema de
    CHCs $A \to \mathit{Itp}$, $\mathit{Itp} \land B \to \bot$.

    **Quantificadores.** O Spacer devolve interpolantes com $\exists$ sobre variáveis
    auxiliares. Reutilizados numa nova chamada (passos 4 e 5), levam o Spacer a responder
    `unknown`. `elimina_quantificadores` aplica `qe` seguido de `ctx-solver-simplify`, como
    `simplifica` no Capítulo 4, e não usa `qe2`, que devolve `True` para fórmulas sem
    quantificadores. Se sobrar algum quantificador ou a tática falhar, `expande_bool` usa o
    facto de o domínio ser finito: $\exists b\cdot\varphi \equiv \varphi[\mathtt{True}/b] \lor
    \varphi[\mathtt{False}/b]$ e $\forall b\cdot\varphi \equiv \varphi[\mathtt{True}/b] \land
    \varphi[\mathtt{False}/b]$, o que é exato. Nas nossas experiências o `qe` bastou sempre;
    a expansão é a rede de segurança e é testada abaixo.

    `itp_mc` devolve `("safe", (inv, n, m), registo)`, `("unsafe", (n, m), registo)` ou
    `("unknown", (n, m), registo)`. O invariante está sobre `S.base`; para o verificar usa-se
    `e_invariante(S, S.em(inv, S.clone("X", 0)))`.
    """)
    return


@app.function
def free_vars(fml):
    """Conjunto das constantes não interpretadas de uma fórmula."""
    seen, vs = set(), set()

    def fv(f):
        if f in seen:
            return
        seen.add(f)
        if z3.is_app(f):
            if f.num_args() == 0 and f.decl().kind() == z3.Z3_OP_UNINTERPRETED:
                vs.add(f)            # constante não interpretada: x, a, ...
            for ch in f.children():  # desce sempre, mesmo em f(x)
                fv(ch)
        elif z3.is_quantifier(f):
            fv(f.body())

    fv(fml)
    return vs

@app.function
def interpolate(A, B, timeout=10_000):
    """Interpolação de Craig binária por redução a CHC (cap4_3_chc_exemplos.py)."""
    As, Bs = free_vars(A), free_vars(B)
    shared = sorted(As & Bs, key=str)
    Itp = z3.Function("Itp", *([v.sort() for v in shared] + [z3.BoolSort()]))
    C = Itp(*shared)
    chc0 = z3.ForAll(list(As), z3.Implies(A, C))
    chc1 = z3.ForAll(list(Bs), z3.Implies(z3.And(C, B), z3.BoolVal(False)))
    solver = z3.SolverFor("HORN")
    solver.set("timeout", timeout)
    solver.add(chc0, chc1)
    r = solver.check()
    return r, (solver.model().eval(C) if r == z3.sat else None)


@app.function
def tem_quantificadores(f) -> bool:
    return z3.is_quantifier(f) or (z3.is_app(f) and any(tem_quantificadores(c) for c in f.children()))


@app.function
def expande_bool(f):
    """Elimina quantificadores sobre Bool por expansão (exata num domínio finito):
    ∃b·φ ≡ φ[True/b] ∨ φ[False/b]  e  ∀b·φ ≡ φ[True/b] ∧ φ[False/b]."""
    if z3.is_quantifier(f):
        if f.is_lambda():
            raise ValueError("lambda não é um quantificador que se possa expandir")
        vs = [z3.FreshConst(f.var_sort(i), "q") for i in range(f.num_vars())]
        corpo = expande_bool(z3.substitute_vars(f.body(), *reversed(vs)))  # Var(0) é a última variável
        junta = z3.Or if f.is_exists() else z3.And
        for v in vs:
            if not z3.is_bool(v):
                raise ValueError(f"só se expandem variáveis Bool, não {v.sort()}")
            corpo = z3.simplify(junta(z3.substitute(corpo, (v, z3.BoolVal(True))),
                                      z3.substitute(corpo, (v, z3.BoolVal(False)))))
        return corpo
    qs, vistos = [], set()

    def exteriores(g):  # quantificadores mais exteriores de g
        if g in vistos:
            return
        vistos.add(g)
        if z3.is_quantifier(g):
            qs.append(g)
        elif z3.is_app(g):
            for c in g.children():
                exteriores(c)

    exteriores(f)
    return z3.substitute(f, *[(q, expande_bool(q)) for q in qs]) if qs else f


@app.function
def elimina_quantificadores(f, timeout=10_000):
    """qe + ctx-solver-simplify (como `simplifica` do cap. 4); se sobrar algum quantificador
    ou a tática falhar, expande os booleanos."""
    if not tem_quantificadores(f):
        return z3.simplify(f)  # qe2 devolveria True para fórmulas sem quantificadores
    g = z3.Goal()
    g.add(f)
    try:
        r = z3.TryFor(z3.Then("qe", "ctx-solver-simplify"), timeout)(g)
        out = z3.simplify(z3.Or([sg.as_expr() for sg in r]))
    except z3.Z3Exception:  # tempo esgotado ou tática falhou
        out = f
    if tem_quantificadores(out):
        out = z3.simplify(expande_bool(out))
    return out


@app.function
def itp_mc(S, strat="alternada", max_iter=10, max_maj=8):
    X = lambda i: S.clone("X", i)
    Y = lambda j: S.clone("Y", j)
    reg = []

    def nota(n, m, passo, texto):
        reg.append((n, m, passo, texto))

    def itp(A, B, topo):
        r, C = interpolate(A, B)
        if r != z3.sat:
            raise RuntimeError(f"interpolate respondeu {r}")
        return S.para_base(elimina_quantificadores(C), topo)

    def unsat(*fs, timeout=10_000):
        s = z3.Solver()
        s.set("timeout", timeout)
        s.add(*fs)
        r = s.check()
        if r == z3.unknown:
            raise RuntimeError("o solver respondeu 'unknown'")
        return r == z3.unsat

    if not unsat(S.I(S.base), S.E(S.base)):
        nota(0, 0, "0", "I ∧ E é sat: trivialmente inseguro")
        return "unsafe", (0, 0), reg
    n = m = 0
    Rn, Um = S.I(X(0)), S.E(Y(0))
    for it in range(max_iter):
        # passo 2
        A = z3.And(Rn, iguais(X(n), Y(m)))
        if not unsat(A, Um):
            nota(n, m, "2", f"Q_{{{n},{m}}} é sat: traço de I a E com {n + m} transições")
            return "unsafe", (n, m), reg
        # passo 3
        C = itp(A, Um, Y(m))
        nota(n, m, "3", f"C = {C}")
        # passo 4
        if unsat(S.em(C, X(n)), S.T(X(n), X(n + 1)), z3.Not(S.em(C, X(n + 1)))):
            nota(n, m, "4", "C é invariante de T")
            return "safe", (C, n, m), reg
        nota(n, m, "4", "C não é invariante")
        # passo 5: rotina do majorante
        S_ = C
        for k in range(max_maj):
            A5 = z3.And(S.em(S_, X(n)), S.T(X(n), Y(m)))
            if not unsat(A5, Um):
                nota(n, m, f"5({k})", "S ∧ T ∧ U_m é sat: o majorante falha")
                break
            Cs = itp(A5, Um, Y(m))
            if unsat(Cs, z3.Not(S_)):
                nota(n, m, f"5({k})", f"C* → S: S é invariante; S = {S_}")
                return "safe", (S_, n, m), reg
            S_ = z3.simplify(z3.Or(S_, Cs))
            nota(n, m, f"5({k})", f"S ← S ∨ C*,  C* = {Cs}")
        else:
            nota(n, m, "5", "limite de iterações do majorante")
        # passo 6
        if strat == "só n" or (strat == "alternada" and it % 2 == 0):
            Rn = z3.And(Rn, S.T(X(n), X(n + 1)))
            n += 1
        else:
            Um = z3.And(Um, S.T(Y(m + 1), Y(m)))
            m += 1
    return "unknown", (n, m), reg

@app.cell
def _():
    def _equivalentes(a, b):
        return is_unsat(z3.Xor(a, b))

    # um interpolante real (N = 2, Q_{2,1}): as duas formas de eliminar quantificadores
    _S = anel(2)
    _X = [_S.clone("X", i) for i in range(3)]
    _Y = [_S.clone("Y", j) for j in range(2)]
    _A = z3.And(_S.traco(2)[0], iguais(_X[2], _Y[1]))
    _B = z3.And(_S.E(_Y[0]), _S.T(_Y[1], _Y[0]))
    _r, _C = interpolate(_A, _B)
    assert _r == z3.sat and tem_quantificadores(_C)
    for _f in (elimina_quantificadores(_C), z3.simplify(expande_bool(_C))):
        assert not tem_quantificadores(_f) and _equivalentes(_C, _f)
    _a, _b, _c = z3.Bools("a b c")  # ∀ e ∃ misturados, para os dois ramos da expansão
    _g = z3.And(z3.ForAll([_a], z3.Or(_a, _b)), z3.Exists([_a, _c], z3.And(_a, _c, _b)))
    assert _equivalentes(_g, expande_bool(_g))

    _res, (_inv, _n, _m), _reg = itp_mc(_S)
    assert _res == "safe" and e_invariante(_S, _S.em(_inv, _S.clone("X", 0)))
    _res_r, _nm, _ = itp_mc(anel(2, regenera=True))
    assert _res_r == "unsafe" and sum(_nm) == 5
    _cubos = len(_inv.children()) if z3.is_or(_inv) else 1
    mo.vstack([mo.md(
        f"""
    ✅ Num interpolante real ($N = 2$, $Q_{{2,1}}$) as duas eliminações dão fórmulas sem
    quantificadores equivalentes à original.

    **Exemplo, $N = 2$.** O `itp_mc` responde `safe` em $(n, m) = ({_n}, {_m})$, depois de
    {len({(a, b) for a, b, _, _ in _reg})} pares; o invariante passa em `e_invariante`. É uma
    disjunção de {_cubos} cubos, cada um uma descrição completa de estados: o interpolante
    enumera, praticamente, os estados permitidos, em vez de os resumir como $J$.

    Com regeneração responde `unsafe` em $(n, m) = {_nm}$: $n + m = 5$ é o comprimento do traço
    de erro mais curto (alínea 4).
    """
    ), mo.accordion({"Invariante encontrado pelo itp_mc (N = 2)": mo.md(f"`{_inv}`")})])
    return


@app.cell
def _():
    mo.md(r"""
    ## Alínea 4 — Variante com regeneração e BMC

    `bmc(S, K)` testa $\mathsf{R}_k \land \mathsf{E}(\mathsf{X}_k)$ para $k = 0, 1, \dots, K$ e
    para no primeiro `sat`. Como se começa em $k = 0$, o traço é o mais curto, e basta exigir
    $\mathsf{E}$ no último estado: um erro mais cedo teria parado num $k$ menor. Um `sat` é
    sempre um erro real (o traço começa em $\mathsf{I}$ e cada passo satisfaz $\mathsf{T}$),
    mas `None` para todo o $k \le K$ só exclui traços curtos.

    A regra e o processo de cada passo são a única entrada de `S.regras(X_i, X_{i+1})`
    verdadeira no modelo (as guardas excluem-se mutuamente). O traço tem o mesmo formato da
    BFS, uma lista de `(regra, processo, estado)`, e é verificado de duas formas: `traco_valido`
    refaz cada passo com as regras em Python (sem Z3), e `traco_no_sfots` confirma com o Z3 que
    o traço é do SFOTS.
    """)
    return


@app.function
def bmc(S: SFOTS, K: int) -> list | None:
    for k in range(K + 1):
        R, X = S.traco(k)
        s = z3.Solver()
        s.add(R, S.E(X[k]))  # E só no último estado: um erro mais cedo teria parado num k menor
        if s.check() != z3.sat:
            continue
        m = s.model()
        estados = [to_system(m, x) for x in X]
        traco = []
        for i in range(k):
            rotulo = [(r, p) for r, p, f in S.regras(X[i], X[i + 1])
                      if z3.is_true(m.eval(f, model_completion=True))]
            assert len(rotulo) == 1, rotulo  # as guardas das regras excluem-se mutuamente
            traco.append((*rotulo[0], estados[i + 1]))
        return traco
    return None


@app.function
def traco_valido(S: SFOTS, traco: list) -> bool:
    estado = System.initial(S.N)
    for r, p, seguinte in traco:
        if (r, p, seguinte) not in estado.successors(S.regenera):
            return False
        estado = seguinte
    return estado.in_error


@app.function
def traco_no_sfots(S: SFOTS, traco: list) -> bool:
    """O traço visto pelo Z3: o 1º estado satisfaz I, cada passo satisfaz T e o último satisfaz E."""
    s, t = S.clone("X", 0), S.clone("X", 1)

    def fixa(estado, st):
        return [estado[k] == v for k, v in para_valores(st).items()]

    estados = [System.initial(S.N)] + [st for _, _, st in traco]
    passos_ok = all(not is_unsat(S.T(s, t), *fixa(s, a), *fixa(t, b)) for a, b in zip(estados, estados[1:]))
    return (not is_unsat(S.I(s), *fixa(s, estados[0])) and passos_ok
            and not is_unsat(S.E(s), *fixa(s, estados[-1])))


@app.cell
def _():
    for _n in (2, 3):
        _tr = bmc(anel(_n, regenera=True), 8)
        assert _tr is not None and traco_valido(anel(_n, regenera=True), _tr)
        assert traco_no_sfots(anel(_n, regenera=True), _tr)
        assert len(_tr) == len(bfs(_n, regenera=True)[1]) == 5  # = n+m do itp_mc
        assert bmc(anel(_n), 6) is None  # versão segura: nenhum erro com <= 6 transições

    _tr = bmc(anel(3, regenera=True), 8)
    _linhas = [f"| 0 | | | `{mostra(System.initial(3))}` |"] + [
        f"| {_i} | {_r} | {_p} | `{mostra(_st)}` |" for _i, (_r, _p, _st) in enumerate(_tr, 1)
    ]
    mo.md(
        r"""
    ## Alínea 4 — BMC na variante com regeneração

    `bmc(S, K)` testa $\mathsf{R}_k \land \mathsf{E}(\mathsf{X}_k)$ para $k = 0, 1, \dots, K$ e
    para no primeiro `sat`, por isso o traço é o mais curto. A regra e o processo de cada passo
    são a única entrada de `S.regras(X_i, X_{i+1})` verdadeira no modelo. `traco_valido`
    confirma o traço com as regras em Python (sem Z3).

    `traco_no_sfots` repete a verificação pedida no enunciado com o próprio Z3: o primeiro
    estado satisfaz $\mathsf{I}$, cada par de estados consecutivos satisfaz $\mathsf{T}$ e o
    último satisfaz $\mathsf{E}$.

    Para $N = 2, 3$ o traço tem 5 transições, o mesmo comprimento da BFS e o $n+m$ em que
    o `itp_mc` deteta a insegurança; o PDR também a deteta (resultado `unsat`, ver a tabela da
    alínea 5). São precisas duas regras **entrar** e dois **pedir**, e uma **regenerar** para
    criar o segundo testemunho: 5 é o mínimo. Na versão segura, `bmc` devolve `None` até
    $K = 6$, o que **não** prova a segurança: só exclui traços curtos. Traço para $N = 3$
    (`-` inativo, `W` à espera, `C` na secção crítica, `*` testemunho):

    | passo | regra | processo | estado (processos 0, 1, 2) |
    |---|---|---|---|
    """
        + "\n".join(_linhas)
        + "\n\nNo último estado há dois processos em `C`: é um estado de erro."
    )
    return


@app.cell
def _():
    mo.md(r"""
    ## Alínea 5 — Comparação

    Para $N = 2, 3$, na versão segura e com regeneração, correm-se os três algoritmos sobre o
    mesmo sistema:

    - **PDR**: `PDR` de `pdr_lia.py` sobre `cfa_translator(S)`, com `max_N = 20` e
      `max_passos = 5000`;
    - **interpolantes**: `itp_mc(S)` com a estratégia alternada, `max_iter = 10`, `max_maj = 8`;
    - **Spacer**: `spacer` de `pdr_lia.py` sobre o mesmo CFA, com 60 s de limite.

    Colunas: o resultado; o tempo; as iterações (*frames* do PDR, pares $(n,m)$ visitados pelo
    `itp_mc`; a função `spacer` não expõe iterações); a dimensão do invariante, como número de
    lemas do PDR e, para os três, número de cláusulas da CNF do invariante (tática
    `tseitin-cnf`), uma medida comum. Verifica-se automaticamente que cada resultado coincide com
    a BFS, que os três algoritmos concordam e que todos os invariantes passam em `e_invariante`.
    """)
    return


@app.function
def n_clausulas(f) -> int:
    """Número de cláusulas da CNF de f (Tseitin), como medida da dimensão de um invariante."""
    g = z3.Goal()
    g.add(f)
    return sum(len(sg) for sg in z3.Then("simplify", "tseitin-cnf")(g))


@app.cell
def _():
    _linhas = []
    for _reg in (False, True):
        for _n in (2, 3):
            _S = anel(_n, _reg)
            _x0 = _S.clone("X", 0)
            _seguro = bfs(_n, _reg)[1] is None
            _cfa = cfa_translator(_S)
            _veredictos = []

            _pdr = PDR(_cfa, max_N=20, max_passos=5000)
            _t0 = time.perf_counter()
            _res, _test = _pdr.resolve()
            _dt = time.perf_counter() - _t0
            _ok = _res == "sat"
            _dim = "—"
            if _ok:
                _inv = inv_para_bool(_S, _test["do"])
                assert e_modelo(_cfa, _test) and e_invariante(_S, _inv)
                _dim = f"{len(_pdr.lemas['do'])} lemas, {n_clausulas(_inv)} cláusulas"
            _veredictos.append(_ok)
            _linhas.append(("PDR", _res, _dt, f"{_pdr.N} frames", _dim))

            _t0 = time.perf_counter()
            _res, _cert, _r = itp_mc(_S)
            _dt = time.perf_counter() - _t0
            _ok = _res == "safe"
            _dim = "—"
            if _ok:
                _inv = _S.em(_cert[0], _x0)
                assert e_invariante(_S, _inv)
                _dim = f"{n_clausulas(_inv)} cláusulas"
            _pares = len({(a, b) for a, b, _, _ in _r})
            _veredictos.append(_ok)
            _linhas.append((f"interpolantes", _res, _dt, f"{_pares} pares (n,m)", _dim))

            _t0 = time.perf_counter()
            _res, _inv_sp = spacer(_cfa, timeout_ms=60_000)
            _dt = time.perf_counter() - _t0
            _ok = _res == "sat"
            _dim = "—"
            if _ok:
                _inv = inv_para_bool(_S, _inv_sp["do"])
                assert e_invariante(_S, _inv)
                _dim = f"{n_clausulas(_inv)} cláusulas"
            _veredictos.append(_ok)
            _linhas.append(("Spacer", _res, _dt, "—", _dim))

            assert _res in ("sat", "unsat")  # o Spacer respondeu dentro do limite
            assert all(v == _seguro for v in _veredictos), (_n, _reg, _veredictos)
            for _i in range(3):
                _alg, _res, _dt, _it, _dim = _linhas[-3 + _i]
                _linhas[-3 + _i] = (
                    f"| {_n} | {'sim' if _reg else 'não'} | {_alg} | `{_res}` → "
                    f"{'seguro' if _seguro else 'inseguro'} | {_dt:.2f} s | {_it} | {_dim} |"
                )
    mo.md(
        "| N | regeneração | algoritmo | resultado | tempo | iterações | dimensão do invariante |\n"
        "|---|---|---|---|---|---|---|\n" + "\n".join(_linhas)
        + "\n\n✅ Em todos os casos os três algoritmos concordam entre si e com a BFS, e todos"
        " os invariantes passam em `e_invariante`."
    )
    return


@app.cell
def _():
    mo.md(r"""
    ### Observações

    - **Resultados.** Os três algoritmos dizem que o anel é seguro e que a variante com
      regeneração é insegura. O `itp_mc` deteta a insegurança em $n + m = 5$, que é o
      comprimento do traço mais curto encontrado pelo BMC e pela BFS.
    - **Tempo e escala.** Na tabela, o Spacer é o mais rápido e o `itp_mc` também responde
      depressa, porque precisa de poucos pares $(n,m)$. O PDR de `pdr_lia.py` é didático e o mais lento:
      bloqueia um cubo de cada vez, e o número de lemas cresce depressa com $N$. Numa medição
      à parte, com $N = 4$ na versão segura, o PDR precisou de cerca de 7 minutos (539 lemas),
      enquanto os outros dois responderam em segundos. Por isso, e como o enunciado indica, a
      tabela para em $N = 3$: é o maior $N$ em que os três algoritmos respondem num tempo
      razoável dentro do notebook.
    - **Invariantes.** Os três são invariantes indutivos que excluem $\mathsf{E}$ (todos
      passam em `e_invariante`), mas com formas e tamanhos muito diferentes. O Spacer dá o
      mais compacto, com poucas cláusulas. O PDR dá uma conjunção de lemas, um por cubo
      bloqueado, cujo número cresce com $N$ (e pode variar ligeiramente entre execuções).
      O `itp_mc` dá o maior: uma disjunção de cubos que enumera estados, porque os
      interpolantes do Spacer para $Q_{n,m}$ descrevem conjuntos concretos de estados e não
      os generalizam.
    - **$k$-indução.** Sem um invariante auxiliar, precisa de um $k$ que cresce com $N$
      ($k = 5$ para $N = 2$, mais de 6 para $N = 3$), porque o passo indutivo admite estados
      inacessíveis. Os algoritmos desta alínea descobrem esse invariante sozinhos.
    """)
    return


if __name__ == "__main__":
    app.run()
