# Theory

## Definitions

A **Mealy machine** is a tuple $(S, s_0, \Sigma, \Gamma, \delta,
\lambda)$ where $S$ is a finite set of states, $s_0 \in S$ is
the initial state, $\Sigma$ is the input alphabet, $\Gamma$ is
the output alphabet, $\delta: S \times \Sigma \to S$ is the
transition function, and $\lambda: S \times \Sigma \to \Gamma$
is the output function. The functions extend to input sequences
in the standard way; the output sequence for an input sequence
$x$ applied from state $s$ is written $\lambda^*(s, x)$, and
$\delta^*(s, x)$ is the state reached.

A machine is **complete** when $\delta$ and $\lambda$ are
defined on every (state, input) pair, and **deterministic**
when each pair has at most one transition. Two states $p, q$
are **equivalent** when $\lambda^*(p, x) = \lambda^*(q, x)$ for
every input sequence $x$; a machine is **minimal** when no two
distinct states are equivalent. Two machines over the same
alphabets are **equivalent** when their initial states produce
equal output sequences for every input sequence.

A **Moore machine** is a tuple $(S, s_0, \Sigma, \Gamma, \delta,
\lambda)$ with $\lambda: S \to \Gamma$: the output depends only
on the current state. Under the **Moore observation model**, the
observation of an input sequence $x = a_1 \cdots a_m$ from state
$s$ is the sequence of state outputs
$(\lambda(s), \lambda(\delta^*(s, a_1)), \ldots,
\lambda(\delta^*(s, x)))$ of length $m + 1$: the output of the
starting state (the **initial output** when $s = s_0$) followed
by the output of each state entered. Two Moore states are
**equivalent** when their observations agree on every input
sequence; a Moore machine is **minimal** when no two distinct
states are equivalent.

The **converted Mealy machine** $M'$ of a Moore machine $M$ has
the same states and transition function, with output function
$\lambda'(s, a) = \lambda(\delta(s, a))$. The Moore observation
of $x$ decomposes as $(\lambda(s), \lambda'^*(s, x))$: the
initial output followed by the converted machine's output
sequence. Consequently Moore states $p, q$ are equivalent if
and only if $\lambda(p) = \lambda(q)$ and $p, q$ are equivalent
in $M'$. In particular $M'$ need not be minimal when $M$ is:
states distinguished only by their own output are equivalent in
$M'$, because $\lambda'$ never observes a state's own output.

A **characterization set** $W$ is a set of input sequences such
that for every pair of distinct states $p, q$ some sequence
$w \in W$ has $\lambda^*(p, w) \ne \lambda^*(q, w)$. A
characterization set exists if and only if the machine is
minimal. The **partial characterization set** $W_s$ of a state
$s$ is the subset of $W$ consisting of the sequences that
distinguish $s$ from at least one other state; $W_s$
distinguishes $s$ from every other state. Because every $W_s$
is derived from the single set $W$, the family $\{W_s\}$ is
harmonized in the sense of condition 2 below: a sequence of
$W$ distinguishing $s$ from $t$ lies in both $W_s$ and $W_t$.
A **state cover**
$P$ contains, for every state, an input sequence reaching it
from $s_0$.

A family of **harmonized state identifiers**
$\{\mathrm{HSI}(s)\}_{s \in S}$ assigns to every state $s$ a
set of input sequences such that, for every pair of distinct
states $s, t$:

1. $\mathrm{HSI}(s)$ distinguishes $s$ from $t$;
2. $\mathrm{HSI}(s) \cap \mathrm{HSI}(t)$ contains a sequence
   distinguishing $s$ from $t$ (harmonization).

Condition 2 makes state identification unique across identifier
sets: an implementation state reproducing the outputs of $s$ on
$\mathrm{HSI}(s)$ and of $t$ on $\mathrm{HSI}(t)$ would have to
reproduce two different output sequences for the shared
distinguishing sequence, which is impossible.

## Fault model

Conformance verdicts are stated relative to a fault model. An
implementation is in the fault domain $F(k)$ for a
specification with $n$ states when:

1. it is a complete deterministic Mealy machine over the
   specification alphabets;
2. it has at most $n + k$ states;
3. it provides a reliable reset to its initial state.

Output faults (a transition emits a wrong output), transfer
faults (a transition moves to a wrong state), and extra-state
faults (behavior requiring states beyond the specification's)
are the fault classes the domain covers. Faults outside the
domain — nondeterminism, unspecified inputs, more than $n + k$
states, unreliable reset — are not covered by the completeness
guarantee.

For a Moore specification, implementations are observed through
the Moore model. An implementation is in the Moore fault domain
$F_M(k)$ when:

1. it is deterministic and complete over the specification
   alphabets, observed as an initial output plus per-step
   outputs;
2. it has at most $n + k$ states;
3. it provides a reliable reset to its initial state.

Any such implementation is exactly a Mealy machine together with
an initial output, with the same state count: the per-step
behavior is a Mealy machine $I'$, and the initial output is the
output observed at the initial state after reset. Moore-shaped
implementations (output a function of state) are the special
case $\lambda_I(q, a) = \iota(\delta_I(q, a))$. Output faults
in $F_M(k)$ include state-output faults — one state's output is
wrong — which on the initial state is a wrong initial output.

## Completeness theorem

**Theorem (Vasilevskii 1973; Chow 1978).** Let the
specification be complete, deterministic, minimal, and fully
reachable from its initial state, with state cover $P$ and
characterization set $W$. The suite

$$
T = P \cdot \Sigma^{\le k+1} \cdot W
$$

has the property: an implementation in $F(k)$ passes $T$
(reproduces the specification outputs on every test case, each
applied after a reset) if and only if it is equivalent to the
specification. Such a suite is called **$k$-complete**.

**Wp-method (Fujiwara et al. 1991).** Replacing $W$ by the
partial set $W_s$ of the state $s = \delta^*(s_0, \alpha\beta)$
reached by each prefix $\alpha\beta$ ($\alpha \in P$,
$|\beta| \le k+1$) preserves $k$-completeness. Identification
after a prefix only needs to distinguish the reached state
from the remaining states, and harmonization of the family
$\{W_s\}$ makes that identification unique:

$$
T_{Wp} = \{\alpha\beta w : \alpha \in P,\ |\beta| \le k+1,\
w \in W_{\delta^*(s_0, \alpha\beta)}\}.
$$

**HSI-method (Luo, Petrenko, and Bochmann 1994).** The
identifiers $\mathrm{HSI}(s)$ are obtained from $W_s$ by
removing sequences while conditions 1 and 2 above are
preserved; hence $\mathrm{HSI}(s) \subseteq W_s$ for every
state. Replacing $W_s$ by $\mathrm{HSI}(s)$ preserves
$k$-completeness:

$$
T_{HSI} = \{\alpha\beta w : \alpha \in P,\ |\beta| \le k+1,\
w \in \mathrm{HSI}(\delta^*(s_0, \alpha\beta))\}.
$$

Harmonization is the property that carries the identification
argument: an implementation state reached by $\alpha\beta$
that reproduces the specification outputs on
$\mathrm{HSI}(s)$ is identified as $s$ uniquely, since matching
two distinct states $s \ne t$ on their identifier sets
contradicts the shared distinguishing sequence in
$\mathrm{HSI}(s) \cap \mathrm{HSI}(t)$.

Test cases that are a proper prefix of another test case may be
removed without affecting completeness: outputs are compared
at every step, so any fault detected by a prefix is detected
by each of its extensions.

**Moore suites.** Let $M$ be a complete, deterministic,
minimal, fully reachable Moore specification with $n$ states,
$M'$ its converted Mealy machine, and $\bar{M}$ the minimization
of $M'$ with $n' \le n$ states. The Moore suite for bound $k$
is the initial-output check $\lambda(s_0)$ attached to every
case of a $(k + n - n')$-complete Mealy suite for $\bar{M}$
(W-, Wp-, or HSI-method).

**Theorem (Moore completeness).** An implementation in
$F_M(k)$ passes the Moore suite if and only if it is
Moore-equivalent to $M$.

*Argument.* Write the implementation as a Mealy machine $I'$
with initial output $o_I$; $|I'| \le n + k$. By the observation
decomposition, Moore equivalence to $M$ holds if and only if
$o_I = \lambda(s_0)$ and $I'$ is equivalent to $M'$, hence to
$\bar{M}$. The Mealy part of the suite is
$(k + n - n')$-complete for $\bar{M}$, so it decides
$I' \equiv \bar{M}$ for every $I'$ with at most
$n' + (k + n - n') = n + k$ states; the attached check decides
$o_I = \lambda(s_0)$. The two together decide Moore
equivalence. $\square$

The minimization step is not optional: when $n' < n$ the
converted machine is not minimal and admits no characterization
set, so the Mealy construction cannot be applied to $M'$
directly. When $M'$ is already minimal ($n' = n$), the Moore
suite is a $k$-complete Mealy suite for $M'$ plus the
initial-output check.

## EFSM input abstraction

Data-carrying inputs are handled by abstraction. Let $C$ be the
concrete input domain and $\hat{\Sigma}$ a finite set of
abstract symbols. A **classifier** $\alpha: C \to \hat{\Sigma}$
partitions $C$ into classes $\alpha^{-1}(a)$; each class is
represented by sampled concrete **representatives**, one of
which is canonical. An **EFSM specification** is a Mealy machine
$\hat{M}$ over $\hat{\Sigma}$ modeling behavior per class. The
**concretization** of an abstract input sequence replaces each
symbol by its class's canonical representative.

**Soundness precondition.** The abstraction is **sound** for a
concrete system when behavior is uniform within each class:
for every reachable concrete state $q$ and every pair of
concrete inputs $c, c'$ with $\alpha(c) = \alpha(c')$, the
outputs on $c$ and $c'$ agree, and the successor states reached
by $c$ and $c'$ have the same abstract behavior (the same
outputs on every abstract input sequence, concretized). Under
soundness the concrete system's behavior factors through
$\alpha$: it has a well-defined abstraction, a Mealy machine
over $\hat{\Sigma}$.

**Theorem (relative completeness).** Let $\hat{T}$ be a
$k$-complete suite for $\hat{M}$ and $T$ its concretization. A
concrete implementation whose abstraction is sound passes $T$
if and only if its abstraction is equivalent to $\hat{M}$,
provided the abstraction lies in $F(k)$.

*Argument.* Under soundness, the concrete output sequence on a
concretized case equals the abstraction's output sequence on
the abstract case, for the specification and for the
implementation alike. Verdicts therefore coincide, and the
claim is the $k$-completeness of $\hat{T}$. $\square$

Soundness is a precondition, not a conclusion: an implementation
whose behavior varies within a class (for example, a backdoor
value inside a "wrong PIN" class) is outside the guarantee, and
the concretized suite may pass it while its behavior differs
from the specification on non-representative inputs.
`check_abstraction` probes the precondition by sampling: for
every transition-cover prefix of $\hat{M}$ (concretized
canonically), every class with at least two sampled
representatives, and every characterization-set suffix, it
compares the observed outputs of each representative against
the canonical representative's. A mismatch witnesses
non-uniformity in that context. The probe covers output and
transfer non-uniformity distinguishable by the characterization
suffixes from the probed prefixes; it is sampling evidence, not
a proof of soundness, and classes with a single sampled
representative are reported as unprobed.

## Suite size

Before prefix pruning, the W-method suite has at most

$$
|P| \cdot (1 + |\Sigma| + \cdots + |\Sigma|^{k+1}) \cdot |W|
$$

cases. Suite size therefore grows exponentially in $k$ and
polynomially in the alphabet size. The Wp- and HSI-methods
replace $|W|$ by the average $|W_s|$ resp.
$|\mathrm{HSI}(s)|$, each at most $|W|$, with
$\mathrm{HSI}(s) \subseteq W_s$; HSI suites are therefore no
larger than Wp suites. On the verification corpus every
sequence of $W$ distinguishes every state from some other
state, so $W_s = W$ throughout and the Wp suites coincide
with the W suites; the reduction comes from the HSI
identifiers. Measured sizes ($k = 1$, after prefix pruning;
steps are total input symbols across all cases):

| Specification | States | Inputs | W cases | Wp cases | HSI cases | W steps | Wp steps | HSI steps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| vending controller | 2 | 3 | 15 | 15 | 15 | 54 | 54 | 54 |
| PIN lock | 5 | 3 | 66 | 66 | 49 | 339 | 339 | 242 |
| connection protocol | 4 | 5 | 255 | 255 | 158 | 1170 | 1170 | 736 |

Moore suite sizes are those of the $(k + n - n')$-complete
Mealy suite for the minimized conversion; the initial-output
check adds no cases. When $n' < n$ the effective bound grows:
the Moore vending controller below has $n = 2$, $n' = 1$ (its
states are distinguished only by their own output), so its
$k = 1$ suite is a $k' = 2$ suite for a one-state conversion.
Measured Moore sizes ($k = 1$, after prefix pruning):

| Moore specification | $n$ | $n'$ | Inputs | W cases | Wp cases | HSI cases | W steps | Wp steps | HSI steps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| traffic light | 3 | 3 | 2 | 8 | 8 | 8 | 34 | 34 | 34 |
| vending controller | 2 | 1 | 3 | 27 | 27 | 27 | 81 | 81 | 81 |
| PIN lock | 5 | 5 | 3 | 66 | 66 | 62 | 339 | 339 | 311 |
| output-only pair | 2 | 1 | 2 | 8 | 8 | 8 | 24 | 24 | 24 |

EFSM suite sizes are the abstract suite sizes; concretization
preserves case and step counts. The EFSM PIN-lock example
(5 abstract states, 4 abstract inputs) measures 128 cases /
648 steps (W and Wp) and 93 cases / 447 steps (HSI) at $k = 1$.

## Verification method

The completeness claim is verified three independent ways in
this project's test suite:

1. **Mutant kill.** Every mutant in the enumerated fault
   classes (output, transfer, single-extra-state) must be
   killed by the generated suites; behaviorally equivalent
   mutants are excluded by an equivalence check, since no suite
   can kill them.
2. **Exhaustive cross-check.** For two- and three-state
   specifications, every implementation in $F(k)$ is enumerated
   (46,912 implementations for the two-state $k = 1$ case) and
   the suite verdict is compared against a direct equivalence
   decision for each one.
3. **Sampled cross-check.** Where exhaustive enumeration is
   infeasible, seeded random implementations are checked the
   same way.

All three checks apply to the W-, Wp-, and HSI-method suites.

The Moore and EFSM constructions are verified the same way:

1. **Mutant kill.** Moore mutants (state-output, transfer, and
   extra-state faults, including wrong-initial-output mutants)
   are killed at rate 1.0 on the Moore corpus at $k = 0$ and
   $k = 1$ (traffic light: 54/54 at $k = 1$; Moore PIN lock:
   280/280). EFSM abstract mutants are killed at rate 1.0
   through the concretized suite (PIN-lock example: 700/700 at
   $k = 1$).
2. **Exhaustive cross-check.** For Moore specifications, every
   implementation in $F_M(k)$ is enumerated as a Mealy machine
   plus an initial output (93,824 implementations for the
   two-state $k = 1$ case; 93,312 for the three-state $k = 0$
   case) and the suite verdict is compared against Moore
   equivalence. The output-only-pair specification ($n' < n$)
   is checked exhaustively at $k = 0$ and by sampling at
   $k = 1$. For the EFSM construction, every abstract
   implementation of a two-state abstract machine is enumerated
   (46,912 implementations at $k = 1$) and the concretized
   suite verdict is compared against abstract equivalence.
3. **Abstraction probe checks.** Deliberately unsound
   implementations — a backdoor value inside one class (output
   non-uniformity) and a value that does not count as an attempt
   (transfer non-uniformity) — are caught by
   `check_abstraction`, while sound implementations probe
   uniform.

## Specification format

Specifications for the CLI are JSON objects with an optional
`kind` field: `"mealy"` (the default), `"moore"`, or `"efsm"`.

```json
{
  "name": "pin-lock",
  "states": ["try0", "try1", "try2", "open", "blocked"],
  "initial": "try0",
  "inputs": ["correct", "wrong", "lock"],
  "outputs": ["denied", "granted", "locked_out", "ok"],
  "transitions": [
    {"from": "try0", "input": "correct", "to": "open", "output": "granted"}
  ]
}
```

Moore specifications replace transition outputs with a
`state_outputs` object mapping every state to its output:

```json
{
  "kind": "moore",
  "states": ["green", "red"],
  "initial": "green",
  "inputs": ["tick"],
  "outputs": ["green", "red"],
  "state_outputs": {"green": "green", "red": "red"},
  "transitions": [
    {"from": "green", "input": "tick", "to": "red"}
  ]
}
```

EFSM specifications range over abstract symbols; `partition`
maps each abstract symbol to its concrete representatives (JSON
scalars: strings, finite numbers, booleans, or null). The
abstract input alphabet is the set of partition keys.

```json
{
  "kind": "efsm",
  "states": ["locked", "open"],
  "initial": "locked",
  "outputs": ["denied", "granted"],
  "partition": {"correct": ["1234"], "wrong": ["0000", "9999"]},
  "transitions": [
    {"from": "locked", "input": "correct", "to": "open", "output": "granted"}
  ]
}
```

All state, input, and output symbols are strings. The `name`
field is optional and informational.

## Assumptions and limits

- Specifications must be complete. Partial specifications are
  handled by explicit completion (`with_sink_state`), which
  defines unspecified behavior as sink entry; suites then test
  that definition.
- The fault domain bounds implementation state count. An
  implementation with more than $n + k$ states may pass a
  $k$-complete suite while differing from the specification;
  increasing $k$ strengthens the guarantee at exponential
  suite cost.
- Data-carrying (extended) FSMs are supported through input
  abstraction only, under the soundness precondition stated
  above: behavior must be uniform within each input class.
  Guard semantics beyond class uniformity (data-dependent
  guards whose outcome varies inside a class, data outputs,
  register updates) are not modeled; the abstraction must be
  refined until uniformity holds. `check_abstraction` samples
  the precondition but cannot prove it.
- Moore implementations are decided under the Moore observation
  model. An implementation whose initial output is not
  observable after reset cannot be tested for initial-output
  faults; the adapter contract requires `initial_output()`.
- Reset must be reliable. Implementations without reset
  require different methods (checking sequences) and are out
  of scope.

## References

- S. S. Vasilevskii, "Failure diagnosis of automata," 1973.
- T. S. Chow, "Testing software design modeled by finite-state
  machines," IEEE Transactions on Software Engineering, 1978.
- S. Fujiwara, G. von Bochmann, F. Khendek, M. Amalou, A.
  Ghedamsi, "Test selection based on finite state models,"
  IEEE Transactions on Software Engineering, 1991.
- G. Luo, A. Petrenko, G. v. Bochmann, "Selecting test
  sequences for partially-specified nondeterministic finite
  state machines," 1994.
- D. Lee, M. Yannakakis, "Principles and methods of testing
  finite state machines — a survey," Proceedings of the IEEE,
  1996.
