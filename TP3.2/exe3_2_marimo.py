import marimo

__generated_with = "0.25.0"
app = marimo.App(width="medium", app_title="TP3 · Exercício 2 · Raiz quadrada inteira")


@app.cell
def _():
    import math
    import os
    import time
    from dataclasses import dataclass

    import marimo as mo
    import z3

    automatico = os.environ.get("TP3_EXECUTAR") == "1"
    return automatico, dataclass, math, mo, time, z3


@app.cell
def _(mo):
    mo.md(r"""
    # TP3 · Exercício 2 — Raiz quadrada inteira

    **Lógica Computacional · Verificação formal com Z3 / Spacer**

    Pretende-se calcular $\lfloor\sqrt n\rfloor$ somando números ímpares,
    com variáveis inteiras **sem sinal de $w$ bits, com $w$ par e positivo**. Queremos descobrir o maior
    limite de entrada que evita overflow, verificar essa segurança com CHCs
    e provar que o programa termina.

    ```text
    INPUT n
    assume 0 <= n < B
    r, s, t = 0, 1, 1
    while s <= n:
        r, t = r + 1, t + 2
        s = s + t
    OUTPUT r
    assert r² <= n < (r+1)²
    ```

    A soma usa **o valor de `t` já atualizado**. O local `error` significa
    overflow nessa soma; o `assert` da saída é uma propriedade diferente,
    cujos quadrados são interpretados em inteiros matemáticos.

    **Abordagem:** construir o CFA e os WP → codificar CHCs para a frente e
    para trás → determinar e provar $B_{max}$ → verificar a terminação.
    Os testes concretos complementam as consultas simbólicas; a prova geral
    não depende de enumerar todas as entradas.
    """)
    return


@app.cell
def _(mo):
    mo.output.append(
        mo.md(r"""
    ## 1 · CFA e weakest preconditions

    Separamos a atualização de `r,t` da soma. No local `add`, `t` já é
    `t_next`. Os locais `stop` e `error` são terminais.
    """)
    )
    mo.output.append(
        mo.mermaid("""
    flowchart TD
        init([init]) -->|"0 ≤ n < B; r,s,t := 0,1,1"| loop{loop}
        loop -->|"s ≤ n; r,t := r+1,t+2 mod 2^w"| add[add]
        loop -->|"s > n"| stop([stop: OUTPUT r])
        add -->|"sem overflow; s := s+t"| loop
        add -->|"overflow em s+t"| error([error])
        style stop fill:#dcfce7,stroke:#15803d,color:#14532d
        style error fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
    """)
    )
    return


@app.cell
def _(mo):
    mo.md(r"""
    Para uma aresta com guarda $g$ e atualização paralela $x:=e$ usamos

    $$WP(Q)=g\Rightarrow Q[x\leftarrow e].$$

    É o WP liberal para segurança de uma **aresta guardada**: uma aresta
    desativada não cria obrigações. Num local, tomamos a conjunção dos WP
    das arestas de saída. Para evitar overflow, atribuímos `False` a `error`
    e `True` a `stop`. Para provar o resultado, usamos o assert em `stop`.

    Em `BitVec`, `ULE`, `UGT` e `ULT` fazem comparações **sem sinal**.
    A condição inicial trata `B` como inteiro: se $B\ge2^w$, todos os valores
    de `n` são admissíveis. Por exemplo, `w=2, B=4` admite todos os valores de `n`, de 0 a 3.
    """)
    return


@app.cell
def _(mo):
    largura = mo.ui.dropdown([2, 4, 8, 12, 16], value=4, label="w (bits)")
    codificacao = mo.ui.dropdown(["BitVec", "Int"], value="BitVec", label="Codificação do CFA")
    mo.hstack([largura, codificacao], justify="start")
    return codificacao, largura


@app.cell
def _(largura, math, mo):
    w = int(largura.value)
    M = (1 << w) - 1
    B_max = math.isqrt(M) ** 2
    mo.hstack(
        [
            mo.stat(value=str(M), label="M · maior valor representável"),
            mo.stat(value=str(B_max), label="B_max · limite exclusivo seguro"),
            mo.stat(value=str(B_max + 1), label="Primeiro B inseguro"),
        ]
    )
    return B_max, M, w


@app.cell
def _(B_max, cfa_edges, codificacao, mo, w, z3):
    _state, _, _edges = cfa_edges(w, B_max, codificacao.value)
    _sort = _state[0].sort()
    _Q = z3.Function("Q", _sort, _sort, _sort, _sort, z3.BoolSort())(*_state)
    _rows = [
        {
            "Aresta": f"{e.source} → {e.target}",
            "Guarda": str(e.guard),
            "Atualização paralela": str(e.updates) if e.updates else "identidade",
            "WP(Q)": str(e.wp(_Q)),
        }
        for e in _edges
    ]
    mo.ui.table(_rows, selection=None, label=f"CFA executável · w={w}, B={B_max}")
    return


@app.cell
def _(mo):
    mo.md(r"""
    ### WP de cada local

    Uma aresta dá uma obrigação; um local com várias saídas exige **todas**
    essas obrigações. Escrevemos $Q_L$ para a condição exigida no local $L$,
    $I\equiv0\le n<B$, $G\equiv s\le n$ e $O$ para overflow em `s+t`
    no local `add`. As atribuições de `r,t` são modulares.

    | Local | Transformador / condição terminal |
    |---|---|
    | `init` | $I\Rightarrow Q_{loop}[r\leftarrow0,s\leftarrow1,t\leftarrow1]$ |
    | `loop` | $(G\Rightarrow Q_{add}[r\leftarrow(r+1)\bmod2^w,t\leftarrow(t+2)\bmod2^w])\land(\neg G\Rightarrow Q_{stop})$ |
    | `add` | $(O\Rightarrow Q_{error})\land(\neg O\Rightarrow Q_{loop}[s\leftarrow s+t])$ |
    | `error` | $Q_{error}=\mathrm{False}$ |
    | `stop` | $Q_{stop}=\mathrm{True}$ para segurança de overflow; $Q_{stop}\equiv r^2\le n<(r+1)^2$ para correção do resultado |

    Com $Q_{error}=\mathrm{False}$, o WP de `add` simplifica para
    $\neg O\land Q_{loop}[s\leftarrow s+t]$: é obrigatório evitar overflow.
    Os terminais têm condições fixadas, pois não executam mais instruções.
    Em `Int`, cada obrigação dos locais não terminais está condicionada ao
    domínio $D\equiv0\le n,r,s,t\le M$; em `BitVec` esse domínio é implícito.
    Os quadrados da condição de saída são sempre inteiros matemáticos.

    A tabela seguinte calcula estes WP a partir das próprias arestas.
    `Q_loop` e `Q_add` são condições simbólicas dos sucessores, não
    invariantes já resolvidos. A verificação global é feita pelas CHCs.
    """)
    return


@app.cell
def _(B_max, codificacao, location_wps, mo, w):
    _safety = location_wps(w, B_max, codificacao.value)
    _correctness = location_wps(w, B_max, codificacao.value, check_result=True)
    mo.ui.table(
        [{"Local": name, "WP · segurança": str(_safety[name]),
          "WP · segurança e resultado": str(_correctness[name])}
         for name in ("init", "loop", "add", "stop", "error")],
        selection=None, label="WP por local · conjunção das arestas de saída",
    )
    return


@app.cell
def _(mo):
    mo.md(r"""
    ### Código e escolhas de representação

    `expressions` reúne as expressões usadas no CFA e nas CHCs para que os dois
    modelos descrevam a mesma atualização. Devolve também `domain`: os `BitVec`
    já têm valores entre 0 e $2^w-1$, mas os `Int` precisam dessas restrições.

    - **`BitVecSort(w)`** reproduz a aritmética modular da máquina. Usamos
      `ULE`, `UGT` e `ULT` porque os operadores habituais de comparação dos
      vetores de bits em Z3 interpretam os valores como números com sinal.
    - **`IntSort()`** permite comparar com uma modelação em inteiros matemáticos.
      No CFA conservamos os módulos. Nas CHCs usamos uma simplificação
      justificada para os estados alcançáveis, explicada na secção seguinte.
    - **`ULT(total, s)`** deteta overflow: numa soma sem sinal, o resultado
      modular fica abaixo de `s` precisamente quando a soma ultrapassa `M`.
      Em `Int` testamos diretamente `total >= 2**w`.
    - **`admissible`** trata o limite exclusivo `B` à parte. Converter `B=2**w`
      para um vetor de `w` bits daria zero e excluiria indevidamente todas as entradas.

    `Edge` é uma `dataclass(frozen=True)` para guardar cada aresta com campos
    explícitos e impedir alterações acidentais. O tuplo `updates` permite que
    `z3.substitute` faça a substituição simultânea exigida pelo WP: os lados
    direitos referem-se ao estado anterior, mesmo que várias variáveis mudem.
    `Implies` representa a obrigação apenas quando a guarda está ativa.
    """)
    return


@app.cell
def _(z3):
    def expressions(w, encoding):
        """Vocabulário partilhado pelo CFA e pelas CHCs."""
        if w < 2 or w % 2:
            raise ValueError("w deve ser par e positivo")
        modulus = 1 << w
        sort = z3.BitVecSort(w) if encoding == "BitVec" else z3.IntSort()
        n, r, s, t = (z3.Const(name, sort) for name in ("n", "r", "s", "t"))
        bv = encoding == "BitVec"
        r_next, t_next = r + 1, t + 2
        total = s + t_next
        overflow = z3.ULT(total, s) if bv else total >= modulus
        enter = z3.ULE(s, n) if bv else s <= n
        domain = (
            z3.BoolVal(True) if bv else z3.And(*[z3.And(x >= 0, x < modulus) for x in (n, r, s, t)])
        )
        return (n, r, s, t), sort, r_next, t_next, total, overflow, enter, domain


    def admissible(n, w, bound, encoding):
        # Nunca converter B em BitVec: B=2**w reduzir-se-ia a zero.
        if encoding == "BitVec":
            if bound <= 0:
                return z3.BoolVal(False)
            if bound >= (1 << w):
                return z3.BoolVal(True)
            return z3.ULT(n, z3.BitVecVal(bound, w))
        return z3.And(0 <= n, n < bound, n < (1 << w))
    return expressions, admissible


@app.cell
def _(admissible, dataclass, expressions, z3):
    @dataclass(frozen=True)
    class Edge:
        source: str
        target: str
        guard: z3.BoolRef
        updates: tuple

        def wp(self, post):
            """Substituição simultânea: as expressões usam o estado antigo."""
            return z3.Implies(self.guard, z3.substitute(post, *self.updates))


    def cfa_edges(w, bound, encoding):
        state, _, rn, tn, _, _, enter, domain = expressions(w, encoding)
        n, r, s, t = state
        bv = encoding == "BitVec"
        if not bv:
            # CFA exato, mesmo em estados não alcançáveis.
            rn, tn = rn % (1 << w), tn % (1 << w)
        # Em add, t já contém t_next e r já contém r_next.
        add_overflow = z3.ULT(s + t, s) if bv else s + t >= (1 << w)
        exit_guard = z3.UGT(s, n) if bv else s > n

        def literal(x):
            return z3.BitVecVal(x, w) if bv else z3.IntVal(x)

        edges = [
            Edge(
                "init",
                "loop",
                admissible(n, w, bound, encoding),
                ((r, literal(0)), (s, literal(1)), (t, literal(1))),
            ),
            Edge("loop", "add", enter, ((r, rn), (t, tn))),
            Edge("loop", "stop", exit_guard, ()),
            Edge("add", "error", add_overflow, ()),
            Edge("add", "loop", z3.Not(add_overflow), ((s, s + t),)),
        ]
        return state, domain, edges
    def location_wps(w, bound, encoding, check_result=False):
        """WP por local: conjunção das obrigações de todas as saídas."""
        state, domain, edges = cfa_edges(w, bound, encoding)
        n, r, _, _ = state
        sort = n.sort()
        posts = {
            name: z3.Function(f"Q_{name}", sort, sort, sort, sort, z3.BoolSort())(*state)
            for name in ("init", "loop", "add")
        }
        ni, ri = (z3.BV2Int(n), z3.BV2Int(r)) if encoding == "BitVec" else (n, r)
        posts["error"] = z3.BoolVal(False)
        posts["stop"] = (
            z3.And(ri * ri <= ni, ni < (ri + 1) * (ri + 1))
            if check_result else z3.BoolVal(True)
        )
        obligations = {}
        for name in ("init", "loop", "add"):
            outgoing = [edge.wp(posts[edge.target]) for edge in edges if edge.source == name]
            # Restringimos as obrigações aos estados válidos da máquina.
            obligations[name] = z3.Implies(domain, z3.And(*outgoing))
        obligations["stop"] = posts["stop"]
        obligations["error"] = posts["error"]
        return obligations
    return Edge, cfa_edges, location_wps


@app.cell
def _(mo):
    mo.vstack([mo.md(r"""
    ## 2 · CHCs e Spacer

    Nas regras seguintes, `x = (n, r, s, t)` representa o estado.
    `I(n)` significa `0 ≤ n < B` e `G` significa `s ≤ n`.
    Os valores seguintes são `r′ = (r + 1) mod 2^w` e
    `t′ = (t + 2) mod 2^w`. A condição `O` significa
    `s + t′ ≥ 2^w`, com esta soma interpretada em inteiros matemáticos.

    """),
    mo.Html("""
    <style>
      table.chc-rules { width:100%; table-layout:fixed; border-collapse:collapse; margin:12px 0; }
      table.chc-rules th, table.chc-rules td { padding:10px 12px; text-align:left; vertical-align:middle; border-bottom:1px solid #d1d5db; }
      table.chc-rules th { background:#f1f5f9; }
      table.chc-rules tbody tr:nth-child(even) { background:#f8fafc; }
      table.chc-rules td:last-child { font-family:Georgia,serif; font-size:14px; white-space:nowrap; overflow-wrap:normal; word-break:normal; }
      table.chc-rules tr { break-inside:avoid; }
      @media print {
        table.chc-rules { width:100% !important; break-inside:avoid; }
        table.chc-rules th, table.chc-rules td { padding:8px 6px; }
        table.chc-rules td:last-child { font-size:11px; }
      }
    </style>
    <table class="chc-rules" aria-label="Regras CHC nos dois sentidos">
      <colgroup><col style="width:22%"><col style="width:78%"></colgroup>
      <thead><tr><th>Sentido</th><th>Regra</th></tr></thead>
      <tbody>
        <tr><td>Pós-condições</td><td>I(n) ⇒ Reach(n, 0, 1, 1)</td></tr>
        <tr><td>Pós-condições</td><td>Reach(x) ∧ G ∧ ¬O ⇒ Reach(n, r′, s + t′, t′)</td></tr>
        <tr><td>Pós-condições</td><td>Reach(x) ∧ G ∧ O ⇒ Bad</td></tr>
        <tr><td>Pré-condições</td><td>G ∧ O ⇒ Unsafe(x)</td></tr>
        <tr><td>Pré-condições</td><td>G ∧ ¬O ∧ Unsafe(n, r′, s + t′, t′) ⇒ Unsafe(x)</td></tr>
        <tr><td>Pré-condições</td><td>I(n) ∧ Unsafe(n, 0, 1, 1) ⇒ Bad</td></tr>
      </tbody>
    </table>
    """),
    mo.md(r"""
    As regras incluem os domínios `0..M` em `Int`. Fundimos as duas arestas
    do corpo nas CHCs, preservando a ordem: primeiro `r_next,t_next`, depois
    `s+t_next`. Em `BitVec`, $O$ é `ULT(s+t_next, s)`.

    **Consulta `Bad`:** `sat` significa overflow alcançável; `unsat` significa
    overflow inacessível; `unknown` ou timeout deixam a consulta inconclusiva.

    **Porquê Z3?** A interface Python permite escrever os dois sistemas de
    Horn e usar `Fixedpoint` com `engine="spacer"`, tanto com vetores de bits
    como com inteiros. Cada consulta tem um timeout independente.

    **Simplificação em Int.** Para $w\ge2$, antes do primeiro overflow,
    $s=(r+1)^2$ e $t=2r+1$. Na entrada no corpo, $r+1\le k=\lfloor\sqrt M\rfloor$;
    portanto $r'\le k$ e $t'\le2k+1\le M$. Não há wrap de `r,t`, nem na
    tentativa que causa overflow, pelo que podemos omitir esses módulos.
    Esta simplificação é usada nas CHCs; o CFA mantém os módulos em `Int`
    para descrever também estados arbitrários. As duas representações
    concordam nas execuções iniciadas em `init`.
    """)])
    return


@app.cell
def _(mo):
    mo.md(r"""
    ### Código e escolhas das consultas

    Usamos **`Fixedpoint`** porque as regras são cláusulas de Horn recursivas:
    `Reach` depende de estados anteriormente alcançáveis e `Unsafe` depende
    de sucessores inseguros. **Spacer** procura provar ou refutar a
    alcançabilidade sem enumerar previamente todas as entradas.

    `declare_var` dá às variáveis o papel de variáveis universais nas regras;
    `register_relation` identifica os predicados que o motor deve resolver.
    `Bad` e `BadRank` não têm argumentos porque perguntam apenas se existe
    alguma violação. No sentido `pre`, mantemos `Reach` para restringir a
    consulta de ranking aos estados realmente alcançáveis.

    A função `ranking` converte `s` com `BV2Int` quando necessário: uma medida
    de terminação tem de diminuir nos naturais, sem dar a volta a zero.
    Nas regras sobre `BitVec`, usamos o teste equivalente `ULE(sn,s)` para
    evitar misturar aritmética inteira e vetores de bits dentro do solver.

    `Result` guarda estado, duração e razão de uma consulta. `time.monotonic()`
    mede o tempo decorrido sem depender de acertos do relógio do sistema.
    Capturamos apenas exceções de timeout conhecidas; outras exceções são
    propagadas para não apresentar erros de programação como resultados
    inconclusivos. Um timeout nunca é convertido em `unsat`.
    """)
    return


@app.cell
def _(admissible, expressions, z3):
    def ranking(s, w, encoding):
        """rho é Int mesmo quando o estado é BitVec."""
        integer_s = z3.BV2Int(s) if encoding == "BitVec" else s
        return (1 << w) - 1 - integer_s


    def build_system(w, bound, encoding, direction, timeout_ms):
        state, sort, rn, tn, sn, overflow, enter, domain = expressions(w, encoding)
        n, r, s, t = state
        fp = z3.Fixedpoint()
        fp.set(engine="spacer", timeout=timeout_ms)
        reach = z3.Function("Reach", sort, sort, sort, sort, z3.BoolSort())
        unsafe = z3.Function("Unsafe", sort, sort, sort, sort, z3.BoolSort())
        bad = z3.Function("Bad", z3.BoolSort())
        bad_rank = z3.Function("BadRank", z3.BoolSort())
        fp.register_relation(reach, unsafe, bad, bad_rank)
        fp.declare_var(*state)
        initial = admissible(n, w, bound, encoding)
        safe_step = z3.And(domain, enter, z3.Not(overflow))

        # Forward Reach é também a base independente da consulta de ranking.
        fp.rule(reach(n, 0, 1, 1), initial)
        fp.rule(reach(n, rn, sn, tn), [reach(*state), safe_step])
        if direction == "post":
            fp.rule(bad(), [reach(*state), domain, enter, overflow])
        else:
            fp.rule(unsafe(*state), [domain, enter, overflow])
            fp.rule(unsafe(*state), [safe_step, unsafe(n, rn, sn, tn)])
            fp.rule(bad(), [initial, unsafe(n, 0, 1, 1)])

        # BV2Int é usado só na interpretação matemática da função de ranking.
        # O teste s_next<=s é equivalente a rho_next>=rho e evita conversões
        # BV/Int dentro do Spacer. rho<0 equivale a s>M (impossível em BV).
        rho, rho_next = ranking(s, w, encoding), ranking(sn, w, encoding)
        if encoding == "BitVec":
            negative_rank = z3.BoolVal(False)
            nondecreasing_rank = z3.ULE(sn, s)
        else:
            negative_rank = rho < 0
            nondecreasing_rank = rho_next >= rho
        fp.rule(bad_rank(), [reach(*state), negative_rank])
        fp.rule(bad_rank(), [reach(*state), safe_step, nondecreasing_rank])
        return fp, bad, bad_rank
    return ranking, build_system


@app.cell
def _(dataclass, time, z3):
    @dataclass(frozen=True)
    class Result:
        status: str
        seconds: float
        reason: str = ""


    def query(fp, relation):
        start = time.monotonic()
        try:
            answer = fp.query(relation())
            reason = fp.reason_unknown() if answer == z3.unknown else ""
            status = str(answer)
        except z3.Z3Exception as exc:
            # Spacer sinaliza frequentemente o seu timeout com 'canceled'.
            reason = str(exc)
            if "canceled" not in reason.lower() and "timeout" not in reason.lower():
                raise
            status = "timeout"
        if status == "unknown" and any(x in reason.lower() for x in ("timeout", "canceled")):
            status = "timeout"
        return Result(status, time.monotonic() - start, reason)
    return Result, query


@app.cell
def _(mo):
    mo.md(r"""
    ## 3 · Maior B seguro e correção do resultado

    $$M=2^w-1,\qquad k=\operatorname{isqrt}(M),\qquad B_{max}=k^2.$$

    Como $w$ é par, escrevemos $a=2^{w/2}$. Temos
    $(a-1)^2\le a^2-1=M<a^2$, logo $k=a-1$. Portanto,

    $$\boxed{B_{max}=(2^{w/2}-1)^2}.$$

    Este limite é exclusivo: todas as entradas $n<B_{max}$ são seguras;
    para $B=B_{max}+1$, a entrada $n=B_{max}$ já é admitida e provoca erro.

    Para $w\ge2$, o invariante na entrada do ciclo é
    $s=(r+1)^2$ e $t=2r+1$. Vale inicialmente e é preservado, sem overflow,
    porque $(r+1)^2+(2r+3)=(r+2)^2$.

    - **Segurança:** se $n<k^2$, a guarda só permite executar o corpo com
      $r+1\le k-1$. A soma seguinte produz no máximo $k^2\le M$.
    - **Insegurança:** para $n=k^2$, alcançamos $(r,s,t)=(k-1,k^2,2k-1)$.
      A próxima soma produz $(k+1)^2>M$. Logo `B_max+1` admite overflow.

    **Assert na saída normal.** A saída exige $s>n$, dando $n<(r+1)^2$.
    Para $r=0$, $r^2\le n$ segue da precondição. Depois de uma iteração,
    a antiga guarda dá $r_{novo}^2=s_{antigo}\le n$.
    Assim, o resultado devolvido é $\lfloor\sqrt n\rfloor$.

    ### Simulador de uma entrada

    Experimenta a última entrada segura `B_max−1` e a primeira que provoca
    overflow, `B_max`. O traço mostra estados na entrada do ciclo.
    """)
    return


@app.cell
def _(B_max, M, mo):
    entrada = mo.ui.number(start=0, stop=M, step=1, value=B_max, label="Entrada n")
    mo.output.replace(entrada)
    return (entrada,)


@app.cell
def _(M, concrete_trace, entrada, mo, w):
    n_teste = int(entrada.value)
    destino, traco, soma_erro = concrete_trace(w, n_teste)
    _rows = [
        {"Iteração": i, "r": r, "s": s, "t": t, "rho = M−s": M - s, "s ≤ n": s <= n_teste}
        for i, (r, s, t) in enumerate(traco)
    ]
    if destino == "error":
        _texto = f"**Overflow:** a próxima soma vale {soma_erro} > M={M}."
    else:
        _r = traco[-1][0]
        _texto = (
            f"**Saída normal: r={_r}.** Assert confirmado: {_r * _r} ≤ {n_teste} < {(_r + 1) ** 2}."
        )
    mo.vstack(
        [
            mo.callout(mo.md(_texto), kind="danger" if destino == "error" else "success"),
            mo.ui.table(_rows, selection=None, label="Traço concreto e ranking"),
        ]
    )
    return destino, n_teste, soma_erro, traco


@app.cell
def _(M, destino, mo, n_teste, soma_erro, traco):
    # SVG nativo: sem dependências de bibliotecas de gráficos.
    _max_x = max(1, len(traco) - 1 + (destino == "error"))
    _max_y = max(M, soma_erro or 0, 1)
    _points = [(i, s) for i, (_, s, _) in enumerate(traco)]
    if destino == "error":
        _points.append((len(traco), soma_erro))
    _xy = " ".join(f"{55 + 590 * i / _max_x:.1f},{245 - 200 * s / _max_y:.1f}" for i, s in _points)
    _yn = 245 - 200 * n_teste / _max_y
    _ym = 245 - 200 * M / _max_y
    mo.Html(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 300"
        role="img" aria-label="Evolução de s por iteração, com limites n e M"
        style="width:100%;background:#f8fafc;border-radius:12px">
        <text x="55" y="24" fill="#0f172a" font-size="16">Evolução de s · soma matemática</text>
        <path d="M55 40 V245 H650" fill="none" stroke="#64748b"/>
        <path d="M55 {_yn:.1f} H650" stroke="#059669" stroke-dasharray="5 4"/>
        <path d="M55 {_ym:.1f} H650" stroke="#dc2626" stroke-dasharray="5 4"/>
        <text x="655" y="{_yn + 4:.1f}" fill="#047857" font-size="12">n={n_teste}</text>
        <text x="655" y="{_ym - 7:.1f}" fill="#b91c1c" font-size="12">M={M}</text>
        <polyline points="{_xy}" fill="none" stroke="#2563eb" stroke-width="3"/>
        <text x="55" y="268" fill="#334155" font-size="12">0</text>
        <text x="500" y="285" fill="#334155" font-size="12">Iteração / tentativa de soma</text>
        </svg>''')
    return


@app.cell
def _(mo):
    mo.md(r"""
    ## 4 · Terminação

    $$\rho=M-s\quad\text{(valor inteiro, não modular).}$$

    `BadRank` procura um estado alcançável com $\rho<0$, ou uma iteração
    completa, sem overflow, com $\rho'\ge\rho$.

    Para as larguras pares positivas, $t'=2r+3>0$. Uma iteração que
    regressa ao ciclo tem $s'=s+t'>s$, logo $\rho'<\rho$. Como $s\le M$,
    o ranking é não negativo. Uma sequência decrescente nos naturais é
    finita, portanto não existem infinitas iterações completas.
    Uma transição para `error` termina imediatamente a execução; uma
    saída para `stop` também termina.

    Em `BitVec`, a implementação codifica as condições equivalentes
    `False` para $\rho<0$ e `ULE(s_next,s)` para $\rho'\ge\rho$.
    Isto evita misturar teorias no Spacer, mantendo a interpretação inteira
    de $\rho$. O sistema para trás usa um `Reach` independente para ranking.
    """)
    return


@app.cell
def _(mo):
    mo.md(r"""
    ### Porquê um simulador independente?

    `concrete_trace` executa o algoritmo com inteiros Python e aplica `% 2**w`
    às atualizações de `r` e `t`. Testa a soma antes de guardar `s`, para
    identificar a transição para `error`, e conserva o traço para inspeção.
    O `assert` verifica a especificação em inteiros matemáticos em cada saída
    normal: usar quadrados modulares poderia esconder um resultado incorreto.

    `check_concrete` enumera todas as entradas apenas para larguras pequenas.
    É uma verificação cruzada da codificação simbólica e do limite calculado;
    a prova para qualquer largura é a demonstração da secção 3.
    `math.isqrt(M)` calcula a raiz inteira exatamente, sem arredondamentos
    de vírgula flutuante perto da fronteira de segurança.
    """)
    return


@app.cell
def _(math):
    def concrete_trace(w, n):
        """Simulador exato; o tuplo associado a error é o último estado loop."""
        if w < 2 or w % 2:
            raise ValueError("w deve ser par e positivo")
        modulus = 1 << w
        r, s, t = 0, 1, 1
        trace = [(r, s, t)]
        while s <= n:
            rn, tn = (r + 1) % modulus, (t + 2) % modulus
            if s + tn >= modulus:
                return "error", trace, s + tn
            r, s, t = rn, s + tn, tn
            trace.append((r, s, t))
        assert r * r <= n < (r + 1) ** 2, (w, n, trace)
        return "stop", trace, None


    def check_concrete(w):
        """Controlo independente das CHCs para todas as entradas de w pequeno."""
        maximum = (1 << w) - 1
        bound = math.isqrt(maximum) ** 2
        for n in range(1 << w):
            outcome, _, _ = concrete_trace(w, n)
            assert (outcome == "stop") == (n < bound), (w, n, outcome)
        return 1 << w
    return concrete_trace, check_concrete


@app.cell
def _(mo):
    mo.md(r"""
    ## 5 · Testes de correção, eficiência e escalabilidade

    A bateria executa `Bad` e `BadRank` para **B_max e B_max+1**, nos dois
    sentidos e nas duas codificações: **16 consultas por largura**.
    Para $w\le10$, enumera também todas as entradas e compara o simulador
    com o limite provado, verificando o assert em cada saída normal.

    O caso `w=2` testa a menor largura permitida; `w=4` permite inspecionar
    o contraexemplo manualmente. `w=8` representa uma palavra de um byte.
    `w=12,16` permitem estudar escalabilidade sem enumerar o espaço inteiro.
    O algoritmo concreto requer $O(\sqrt n)$ iterações; os tempos do Spacer
    medem uma análise simbólica e não têm necessariamente o mesmo crescimento.

    O timeout é **por consulta**. Os valores por omissão admitem até cerca
    de 48 segundos no solver. Aumentar o timeout ou a largura pode tornar
    a execução mais demorada. `unknown` e timeout não são provas.
    """)
    return


@app.cell
def _(mo):
    larguras_teste = mo.ui.multiselect(
        [2, 4, 8, 12, 16], value=[2, 4, 8], label="Larguras a verificar"
    )
    timeout = mo.ui.number(
        start=100, stop=10000, step=100, value=1000, label="Timeout por consulta (ms)"
    )
    executar = mo.ui.run_button(label="Executar bateria de testes")
    mo.vstack([mo.hstack([larguras_teste, timeout], justify="start"), executar])
    return executar, larguras_teste, timeout


@app.cell
def _(automatico, build_system, check_concrete, concrete_trace, executar, larguras_teste, math, mo, query, time, timeout, z3):
    mo.stop(
        not (executar.value or automatico),
        mo.md(
            "Carrega em **Executar bateria de testes**. O registo anterior está disponível abaixo."
        ),
    )
    mo.stop(not larguras_teste.value, mo.md("Seleciona pelo menos uma largura."))
    resultados_vivos = []
    controlos = []
    _inicio = time.perf_counter()
    for _w in mo.status.progress_bar(larguras_teste.value, title="Verificação por largura"):
        _bmax = math.isqrt((1 << _w) - 1) ** 2
        for _b in (_bmax, _bmax + 1):
            for _encoding in ("BitVec", "Int"):
                for _direction in ("post", "pre"):
                    _fp, _bad, _rank = build_system(
                        _w, _b, _encoding, _direction, int(timeout.value)
                    )
                    _res, _ranking = query(_fp, _bad), query(_fp, _rank)
                    _expected = "unsat" if _b == _bmax else "sat"
                    _ok = _res.status == _expected and _ranking.status == "unsat"
                    _inconclusivo = any(
                        r.status in ("timeout", "unknown") for r in (_res, _ranking)
                    )
                    resultados_vivos.append(
                        {
                            "w": _w,
                            "B": _b,
                            "Codificação": _encoding,
                            "Sentido": _direction,
                            "Bad": _res.status,
                            "Bad esperado": _expected,
                            "BadRank": _ranking.status,
                            "Bad (s)": round(_res.seconds, 4),
                            "Rank (s)": round(_ranking.seconds, 4),
                            "Conclusão": "Confirmado"
                            if _ok
                            else ("Inconclusivo" if _inconclusivo else "Divergência"),
                            "Razão Bad": _res.reason,
                            "Razão Rank": _ranking.reason,
                        }
                    )
        if _w <= 10:
            _t = time.perf_counter()
            _count = check_concrete(_w)
            controlos.append(
                {
                    "w": _w,
                    "Entradas verificadas": _count,
                    "Tempo (s)": round(time.perf_counter() - _t, 4),
                    "Resultado": "Limite e assert confirmados",
                }
            )
        else:
            # Amostras nas fronteiras: teste concreto viável para palavras maiores.
            _samples = sorted({0, 1, _bmax - 1, _bmax, (1 << _w) - 1})
            for _n in _samples:
                _outcome, _, _ = concrete_trace(_w, _n)
                assert (_outcome == "stop") == (_n < _bmax)
            controlos.append(
                {
                    "w": _w,
                    "Entradas verificadas": len(_samples),
                    "Tempo (s)": None,
                    "Resultado": "Amostras de fronteira confirmadas",
                }
            )
    tempo_total = time.perf_counter() - _inicio
    mo.vstack(
        [
            mo.md(
                f"### Resultados desta execução · Z3 {z3.get_version_string()}\n\n"
                f"Timeout: **{int(timeout.value)} ms** por consulta. "
                f"Tempo total: **{tempo_total:.2f} s**."
            ),
            mo.ui.table(
                resultados_vivos, selection=None, label="Consultas efetivamente executadas"
            ),
            mo.ui.table(controlos, selection=None, label="Testes concretos independentes"),
        ]
    )
    return (resultados_vivos,)


@app.cell
def _(mo, resultados_vivos):
    _resumo = []
    for _w in sorted({r["w"] for r in resultados_vivos}):
        for _enc in ("BitVec", "Int"):
            _grupo = [r for r in resultados_vivos if r["w"] == _w and r["Codificação"] == _enc]
            _resumo.append(
                {
                    "w": _w,
                    "Codificação": _enc,
                    "Tempo total das consultas (s)": round(
                        sum(r["Bad (s)"] + r["Rank (s)"] for r in _grupo), 4
                    ),
                    "Consultas Bad inconclusivas": sum(
                        r["Bad"] in ("timeout", "unknown") for r in _grupo
                    ),
                    "Linhas confirmadas": sum(r["Conclusão"] == "Confirmado" for r in _grupo),
                }
            )
    mo.vstack(
        [
            mo.md(
                "### Eficiência e limites observados\n\n"
                "Compara os tempos por largura e codificação. As somas incluem ambos os sentidos "
                "e os dois valores de B. Um timeout mede o limite imposto, não o tempo necessário "
                "para resolver a consulta. Estes tempos dependem da máquina e da versão do Z3."
            ),
            mo.ui.table(_resumo, selection=None),
        ]
    )
    return


@app.cell
def _(mo):
    _text = """
Z3 5.1.0; timeout por consulta: 1000 ms
Bad: sat=overflow alcançável; unsat=inacessível. BadRank esperado: unsat.
w | B | codificação | sentido | Bad | BadRank | segundos (Bad/Rank)
2 | 1 | BitVec | post | unsat | unsat | 0.006/0.006
2 | 1 | BitVec | pre | unsat | unsat | 0.004/0.004
2 | 1 | Int | post | unsat | unsat | 0.005/0.005
2 | 1 | Int | pre | unsat | unsat | 0.006/0.005
2 | 2 | BitVec | post | sat | unsat | 0.003/0.004
2 | 2 | BitVec | pre | sat | unsat | 0.003/0.004
2 | 2 | Int | post | sat | unsat | 0.003/0.005
2 | 2 | Int | pre | sat | unsat | 0.004/0.005
M=3; B_max=1; n=1: (0, 1, 1) -> error (s+t_next=4)
Simulação exaustiva: 4 entradas; limite e assert nas saídas normais confirmados.
4 | 9 | BitVec | post | unsat | unsat | 0.126/0.029
4 | 9 | BitVec | pre | unsat | unsat | 0.027/0.035
4 | 9 | Int | post | unsat | unsat | 0.016/0.008
4 | 9 | Int | pre | unsat | unsat | 0.022/0.006
4 | 10 | BitVec | post | sat | unsat | 0.016/0.031
4 | 10 | BitVec | pre | sat | unsat | 0.012/0.031
4 | 10 | Int | post | sat | unsat | 0.013/0.007
4 | 10 | Int | pre | sat | unsat | 0.016/0.008
M=15; B_max=9; n=9: (0, 1, 1) -> (1, 4, 3) -> (2, 9, 5) -> error (s+t_next=16)
Simulação exaustiva: 16 entradas; limite e assert nas saídas normais confirmados.
8 | 225 | BitVec | post | timeout | unsat | 1.000/0.158
  Bad: b'canceled'
8 | 225 | BitVec | pre | timeout | unsat | 1.000/0.191
  Bad: b'canceled'
8 | 225 | Int | post | unsat | unsat | 0.567/0.025
8 | 225 | Int | pre | unsat | unsat | 0.464/0.027
8 | 226 | BitVec | post | timeout | unsat | 1.081/0.169
  Bad: b'canceled'
8 | 226 | BitVec | pre | timeout | unsat | 1.000/0.186
  Bad: b'canceled'
8 | 226 | Int | post | sat | unsat | 0.494/0.022
8 | 226 | Int | pre | sat | unsat | 0.411/0.023
M=255; B_max=225; n=225: (0, 1, 1) -> (1, 4, 3) -> (2, 9, 5) -> (3, 16, 7) -> (4, 25, 9) -> (5, 36, 11) -> (6, 49, 13) -> (7, 64, 15) -> (8, 81, 17) -> (9, 100, 19) -> (10, 121, 21) -> (11, 144, 23) -> (12, 169, 25) -> (13, 196, 27) -> (14, 225, 29) -> error (s+t_next=256)
Simulação exaustiva: 256 entradas; limite e assert nas saídas normais confirmados.


Escalabilidade · w=16
Z3 5.1.0; timeout por consulta: 1000 ms
Bad: sat=overflow alcançável; unsat=inacessível. BadRank esperado: unsat.
w | B | codificação | sentido | Bad | BadRank | segundos (Bad/Rank)
16 | 65025 | BitVec | post | timeout | unsat | 1.005/0.589
  Bad: b'canceled'
16 | 65025 | BitVec | pre | timeout | unsat | 1.001/0.585
  Bad: b'canceled'
16 | 65025 | Int | post | timeout | unsat | 1.001/0.059
  Bad: b'canceled'
16 | 65025 | Int | pre | timeout | unsat | 1.000/0.055
  Bad: b'canceled'
16 | 65026 | BitVec | post | timeout | unsat | 1.000/0.672
  Bad: b'canceled'
16 | 65026 | BitVec | pre | timeout | unsat | 1.000/0.707
  Bad: b'canceled'
16 | 65026 | Int | post | timeout | unsat | 1.000/0.057
  Bad: b'canceled'
16 | 65026 | Int | pre | timeout | unsat | 1.000/0.058
  Bad: b'canceled'
M=65535; B_max=65025; n=65025: (0, 1, 1) -> (1, 4, 3) -> (2, 9, 5) -> (3, 16, 7) -> (4, 25, 9) -> (5, 36, 11) -> (6, 49, 13) -> (7, 64, 15) -> (8, 81, 17) -> (9, 100, 19) -> (10, 121, 21) -> (11, 144, 23) -> (12, 169, 25) -> (13, 196, 27) -> (14, 225, 29) -> (15, 256, 31) -> (16, 289, 33) -> (17, 324, 35) -> (18, 361, 37) -> (19, 400, 39) -> (20, 441, 41) -> (21, 484, 43) -> (22, 529, 45) -> (23, 576, 47) -> (24, 625, 49) -> (25, 676, 51) -> (26, 729, 53) -> (27, 784, 55) -> (28, 841, 57) -> (29, 900, 59) -> (30, 961, 61) -> (31, 1024, 63) -> (32, 1089, 65) -> (33, 1156, 67) -> (34, 1225, 69) -> (35, 1296, 71) -> (36, 1369, 73) -> (37, 1444, 75) -> (38, 1521, 77) -> (39, 1600, 79) -> (40, 1681, 81) -> (41, 1764, 83) -> (42, 1849, 85) -> (43, 1936, 87) -> (44, 2025, 89) -> (45, 2116, 91) -> (46, 2209, 93) -> (47, 2304, 95) -> (48, 2401, 97) -> (49, 2500, 99) -> (50, 2601, 101) -> (51, 2704, 103) -> (52, 2809, 105) -> (53, 2916, 107) -> (54, 3025, 109) -> (55, 3136, 111) -> (56, 3249, 113) -> (57, 3364, 115) -> (58, 3481, 117) -> (59, 3600, 119) -> (60, 3721, 121) -> (61, 3844, 123) -> (62, 3969, 125) -> (63, 4096, 127) -> (64, 4225, 129) -> (65, 4356, 131) -> (66, 4489, 133) -> (67, 4624, 135) -> (68, 4761, 137) -> (69, 4900, 139) -> (70, 5041, 141) -> (71, 5184, 143) -> (72, 5329, 145) -> (73, 5476, 147) -> (74, 5625, 149) -> (75, 5776, 151) -> (76, 5929, 153) -> (77, 6084, 155) -> (78, 6241, 157) -> (79, 6400, 159) -> (80, 6561, 161) -> (81, 6724, 163) -> (82, 6889, 165) -> (83, 7056, 167) -> (84, 7225, 169) -> (85, 7396, 171) -> (86, 7569, 173) -> (87, 7744, 175) -> (88, 7921, 177) -> (89, 8100, 179) -> (90, 8281, 181) -> (91, 8464, 183) -> (92, 8649, 185) -> (93, 8836, 187) -> (94, 9025, 189) -> (95, 9216, 191) -> (96, 9409, 193) -> (97, 9604, 195) -> (98, 9801, 197) -> (99, 10000, 199) -> (100, 10201, 201) -> (101, 10404, 203) -> (102, 10609, 205) -> (103, 10816, 207) -> (104, 11025, 209) -> (105, 11236, 211) -> (106, 11449, 213) -> (107, 11664, 215) -> (108, 11881, 217) -> (109, 12100, 219) -> (110, 12321, 221) -> (111, 12544, 223) -> (112, 12769, 225) -> (113, 12996, 227) -> (114, 13225, 229) -> (115, 13456, 231) -> (116, 13689, 233) -> (117, 13924, 235) -> (118, 14161, 237) -> (119, 14400, 239) -> (120, 14641, 241) -> (121, 14884, 243) -> (122, 15129, 245) -> (123, 15376, 247) -> (124, 15625, 249) -> (125, 15876, 251) -> (126, 16129, 253) -> (127, 16384, 255) -> (128, 16641, 257) -> (129, 16900, 259) -> (130, 17161, 261) -> (131, 17424, 263) -> (132, 17689, 265) -> (133, 17956, 267) -> (134, 18225, 269) -> (135, 18496, 271) -> (136, 18769, 273) -> (137, 19044, 275) -> (138, 19321, 277) -> (139, 19600, 279) -> (140, 19881, 281) -> (141, 20164, 283) -> (142, 20449, 285) -> (143, 20736, 287) -> (144, 21025, 289) -> (145, 21316, 291) -> (146, 21609, 293) -> (147, 21904, 295) -> (148, 22201, 297) -> (149, 22500, 299) -> (150, 22801, 301) -> (151, 23104, 303) -> (152, 23409, 305) -> (153, 23716, 307) -> (154, 24025, 309) -> (155, 24336, 311) -> (156, 24649, 313) -> (157, 24964, 315) -> (158, 25281, 317) -> (159, 25600, 319) -> (160, 25921, 321) -> (161, 26244, 323) -> (162, 26569, 325) -> (163, 26896, 327) -> (164, 27225, 329) -> (165, 27556, 331) -> (166, 27889, 333) -> (167, 28224, 335) -> (168, 28561, 337) -> (169, 28900, 339) -> (170, 29241, 341) -> (171, 29584, 343) -> (172, 29929, 345) -> (173, 30276, 347) -> (174, 30625, 349) -> (175, 30976, 351) -> (176, 31329, 353) -> (177, 31684, 355) -> (178, 32041, 357) -> (179, 32400, 359) -> (180, 32761, 361) -> (181, 33124, 363) -> (182, 33489, 365) -> (183, 33856, 367) -> (184, 34225, 369) -> (185, 34596, 371) -> (186, 34969, 373) -> (187, 35344, 375) -> (188, 35721, 377) -> (189, 36100, 379) -> (190, 36481, 381) -> (191, 36864, 383) -> (192, 37249, 385) -> (193, 37636, 387) -> (194, 38025, 389) -> (195, 38416, 391) -> (196, 38809, 393) -> (197, 39204, 395) -> (198, 39601, 397) -> (199, 40000, 399) -> (200, 40401, 401) -> (201, 40804, 403) -> (202, 41209, 405) -> (203, 41616, 407) -> (204, 42025, 409) -> (205, 42436, 411) -> (206, 42849, 413) -> (207, 43264, 415) -> (208, 43681, 417) -> (209, 44100, 419) -> (210, 44521, 421) -> (211, 44944, 423) -> (212, 45369, 425) -> (213, 45796, 427) -> (214, 46225, 429) -> (215, 46656, 431) -> (216, 47089, 433) -> (217, 47524, 435) -> (218, 47961, 437) -> (219, 48400, 439) -> (220, 48841, 441) -> (221, 49284, 443) -> (222, 49729, 445) -> (223, 50176, 447) -> (224, 50625, 449) -> (225, 51076, 451) -> (226, 51529, 453) -> (227, 51984, 455) -> (228, 52441, 457) -> (229, 52900, 459) -> (230, 53361, 461) -> (231, 53824, 463) -> (232, 54289, 465) -> (233, 54756, 467) -> (234, 55225, 469) -> (235, 55696, 471) -> (236, 56169, 473) -> (237, 56644, 475) -> (238, 57121, 477) -> (239, 57600, 479) -> (240, 58081, 481) -> (241, 58564, 483) -> (242, 59049, 485) -> (243, 59536, 487) -> (244, 60025, 489) -> (245, 60516, 491) -> (246, 61009, 493) -> (247, 61504, 495) -> (248, 62001, 497) -> (249, 62500, 499) -> (250, 63001, 501) -> (251, 63504, 503) -> (252, 64009, 505) -> (253, 64516, 507) -> (254, 65025, 509) -> error (s+t_next=65536)
    """
    _rows = []
    for _line in _text.splitlines():
        _parts = [s.strip() for s in _line.split("|")]
        if len(_parts) == 7 and _parts[0].isdigit():
            _rows.append(
                dict(
                    zip(
                        ["w", "B", "Codificação", "Sentido", "Bad", "BadRank", "Segundos Bad/Rank"],
                        _parts,
                        strict=True,
                    )
                )
            )
    mo.vstack(
        [
            mo.md(
                "## 6 · Resultados de referência\n\n"
                "A tabela seguinte contém os registos de referência integrados neste documento: "
                "são registos anteriores, "
                "separados das novas execuções feitas pelo botão. A saída integral identifica "
                "a versão do solver, o timeout e as razões das consultas inconclusivas."
            ),
            mo.ui.table(_rows, selection=None, label="Resultados de referência"),
            mo.accordion({"Saída integral dos registos": mo.md("```text\n" + _text + "\n```")}),
            mo.md(r"""
        No registo de referência, `w=2,4` confirma segurança em `B_max` e
        insegurança em `B_max+1`, nos dois sentidos e codificações. Para `w=8`,
        `Int` conclui; `BitVec` atinge o timeout de 1 s. Todas as consultas
        `BadRank` dão `unsat`. Não extrapolamos esses tempos para outras máquinas.

        Para `w=16`, $B_{max}=65025$: as oito consultas `Bad` atingiram o
        timeout de 1 s, nas duas codificações e sentidos. As oito `BadRank`
        deram `unsat`. O traço concreto de `n=65025` termina em overflow
        ao tentar somar `65025+511=65536`. Este caso evidencia o limite
        observado da verificação simbólica com esse orçamento de tempo.

        Para `w=4, B=10, n=9`, o controlo é:

        **(0,1,1) → (1,4,3) → (2,9,5) → error**, pois **9+7=16 > 15**.

        """),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
