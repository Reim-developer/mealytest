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

## Specification format

Specifications for the CLI are JSON objects:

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

All symbols are strings. The `name` field is optional and
informational.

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
- Data-carrying (extended) FSMs are out of scope for this
  version: inputs are abstract symbols. Guard-partitioned
  symbolic inputs are the standard bridge and are planned for
  a later version.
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
