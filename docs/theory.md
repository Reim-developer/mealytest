# Theory

## Definitions

A **Mealy machine** is a tuple (S, s0, Sigma, Gamma, delta,
lambda) where S is a finite set of states, s0 in S is the initial
state, Sigma is the input alphabet, Gamma is the output alphabet,
delta: S x Sigma -> S is the transition function, and
lambda: S x Sigma -> Gamma is the output function. The functions
extend to input sequences in the standard way; the output
sequence for an input sequence is written lambda*(s, x).

A machine is **complete** when delta and lambda are defined on
every (state, input) pair, and **deterministic** when each pair
has at most one transition. Two states p, q are **equivalent**
when lambda*(p, x) = lambda*(q, x) for every input sequence x; a
machine is **minimal** when no two distinct states are
equivalent. Two machines over the same alphabets are
**equivalent** when their initial states produce equal output
sequences for every input sequence.

A **characterization set** W is a set of input sequences such
that for every pair of distinct states p, q some sequence w in W
has lambda*(p, w) != lambda*(q, w). A characterization set
exists if and only if the machine is minimal. The **partial
characterization set** W_s of a state s distinguishes s from
every other state. A **state cover** P contains, for every
state, an input sequence reaching it from s0.

## Fault model

Conformance verdicts are stated relative to a fault model. An
implementation is in the fault domain F(k) for a specification
with n states when:

1. it is a complete deterministic Mealy machine over the
   specification alphabets;
2. it has at most n + k states;
3. it provides a reliable reset to its initial state.

Output faults (a transition emits a wrong output), transfer
faults (a transition moves to a wrong state), and extra-state
faults (behavior requiring states beyond the specification's)
are the fault classes the domain covers. Faults outside the
domain — nondeterminism, unspecified inputs, more than n + k
states, unreliable reset — are not covered by the completeness
guarantee.

## Completeness theorem

**Theorem (Vasilevskii 1973; Chow 1978).** Let the specification
be complete, deterministic, minimal, and fully reachable from
its initial state, with state cover P and characterization set
W. The suite

    T = P . Sigma^<=(k+1) . W

has the property: an implementation in F(k) passes T (reproduces
the specification outputs on every test case, each applied
after a reset) if and only if it is equivalent to the
specification. Such a suite is called **k-complete**.

**Wp-method (Fujiwara et al. 1991).** Replacing W by the partial
set W_s of the state s reached by each prefix alpha.beta
(alpha in P, |beta| <= k+1) preserves k-completeness and
typically reduces suite size, because state identification after
a prefix only needs to distinguish the reached state from the
remaining states.

Test cases that are a proper prefix of another test case may be
removed without affecting completeness: outputs are compared at
every step, so any fault detected by a prefix is detected by
each of its extensions.

## Suite size

Before prefix pruning, the W-method suite has at most
|P| . (1 + |Sigma| + ... + |Sigma|^(k+1)) . |W| cases. Suite
size therefore grows exponentially in k and polynomially in the
alphabet size. The Wp-method replaces |W| by the average |W_s|,
which is at most |W| and typically smaller. Measured sizes on
the verification corpus (k = 1, after prefix pruning):

| Specification | States | Inputs | W cases | Wp cases |
|---|---:|---:|---:|---:|
| vending controller | 2 | 3 | 15 | 15 |
| PIN lock | 5 | 3 | 66 | 33 |
| connection protocol | 4 | 5 | 255 | 110 |

## Verification method

The completeness claim is verified three independent ways in
this project's test suite:

1. **Mutant kill.** Every mutant in the enumerated fault
   classes (output, transfer, single-extra-state) must be
   killed by the generated suites; behaviorally equivalent
   mutants are excluded by an equivalence check, since no suite
   can kill them.
2. **Exhaustive cross-check.** For two- and three-state
   specifications, every implementation in F(k) is enumerated
   (46,912 implementations for the two-state k=1 case) and the
   suite verdict is compared against a direct equivalence
   decision for each one.
3. **Sampled cross-check.** Where exhaustive enumeration is
   infeasible, seeded random implementations are checked the
   same way.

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
  implementation with more than n + k states may pass a
  k-complete suite while differing from the specification;
  increasing k strengthens the guarantee at exponential suite
  cost.
- Data-carrying (extended) FSMs are out of scope for this
  version: inputs are abstract symbols. Guard-partitioned
  symbolic inputs are the standard bridge and are planned for a
  later version.
- Reset must be reliable. Implementations without reset require
  different methods (checking sequences) and are out of scope.

## References

- S. S. Vasilevskii, "Failure diagnosis of automata," 1973.
- T. S. Chow, "Testing software design modeled by finite-state
  machines," IEEE Transactions on Software Engineering, 1978.
- S. Fujiwara, G. von Bochmann, F. Khendek, M. Amalou, A.
  Ghedamsi, "Test selection based on finite state models,"
  IEEE Transactions on Software Engineering, 1991.
- D. Lee, M. Yannakakis, "Principles and methods of testing
  finite state machines — a survey," Proceedings of the IEEE,
  1996.
