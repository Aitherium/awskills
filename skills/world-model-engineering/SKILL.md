---
name: world-model-engineering
description: >-
  Apply predictive world models inside an agentic software and infrastructure
  engineering loop: pre-commit blast-radius simulation, Prometheus counterfactual
  rollouts against hard oracles, surprise-driven online learning (closing corpus
  silence), and unified multi-modal world state (awpredict / awgraph / awgit). Use when
  moving an agent fleet from reactive edit-and-retry loops to simulate-before-mutate
  engineering.
---

# world-model-engineering — simulate before you mutate

Most coding and operations agents still operate reactively: mutate files or restart a
container first, wait for CI or production to break, then burn tokens patching the blast
radius. Once local inference, zero-libc execution, and hard-oracle verification make
substrate cheap, a **world model** flips the loop to predictive simulation before acting.

This is not pixel-prediction video generation. An engineering world model predicts
**structural and runtime state transitions**.

## The four engineering pillars

Tag every experiment, commit, and build log with the pillar it advances:

1. **`[Y2-P1]` Pre-Commit Blast-Radius Simulation**
   - Fuse call-graph structure (`awgraph` / `CodeGraph`), function-level semantic diffs
     (`awgit`), and live runtime telemetry (VRAM, latency, ports, service health) to
     predict broken callers, port collisions, and OOMs *before* writing bytes or
     restarting services.
   - **Oracle:** measured drop in failed CI runs and failed service restarts per merged
     change on identical task suites, with calibrated failure-prediction precision/recall.

2. **`[Y2-P2]` Counterfactual Rollouts Against Hard Oracles**
   - Branch cheap counterfactual trajectories across adversarial failure seeds (network
     partition, cold-cache stall, concurrent worktree lease, truncated API response) and
     promote only plans that survive executable checks.
   - **Oracle:** verified pre-execution catch rate on injected failure seeds, enforcing
     an explicit `Could Not Judge` exit code so infra timeouts never masquerade as pass
     or fail.

3. **`[Y2-P3]` Surprise-Driven Online Learning (Closing Corpus Silence)**
   - Audits of failed fine-tunes showed 98.7% of regressions occur in *corpus silence* —
     operational edge cases absent from static SFT sets.
   - Record every divergence between world-model prediction and live execution
     (`prediction − observation`) as a base-anchored candidate training delta, gated by
     hard oracles before any weight or LoRA promotes.
   - **Oracle:** non-regressing continuous improvement on held-out live benchmarks with
     single-stream `batch=1` TPS/TTFT parity verified on target silicon.

4. **`[Y2-P4]` Unified Multi-Modal World State (`awpredict`)**
   - Maintain one queryable, verifiable transition surface across code repos, container
     fleets, browser DOMs, and 3D spatial simulations so learning updates the World
     directly instead of appending fragile prose to prompt files.
   - **Oracle:** deterministic state-transition replay reproduces predicted state or
     attributes exact environmental drift.

## The check before graduating any world-model change

```bash
# 1. Confirm world-model adapters satisfy the awpredict protocol
awkno awpredict --plain

# 2. Never promote on static perplexity or LLM-judge scores alone
#    Require executable hard oracles + batch=1 latency check + explicit surprise diff
awkno law 33 --plain && awkno law 35 --plain
```
