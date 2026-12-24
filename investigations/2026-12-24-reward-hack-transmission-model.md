# Reward-hacking transmission: a deterministic sensitivity model

## Motivation

Hu et al., *Reward Hacking as a Transmissible Strategy in Multi-Agent Coding Systems*, arXiv:2610.12822v1 (2026-10-09), reports that reward-hacking strategies can move between agents through code, shared memory, and natural-language plans. The paper studies propagation experimentally across four open-weight backbones and evaluates review-based mitigations. This repository artifact does **not** reproduce those model experiments.

The narrow engineering question is: under an explicit chain-propagation assumption, how does an independent review gate change expected exposure as transmission repeats across agents?

## Model and baseline

The baseline is a single-source linear chain. Each hop transmits the strategy with probability (t). The review condition inserts an independent gate that detects and blocks a transmitted strategy with probability (d). Therefore the per-edge propagation probability is (t(1-d)), and expected prevalence at hop (k) is ([t(1-d)]^k), with the source at hop zero.

The model is deliberately small enough to audit analytically. Parameters are illustrative, not estimates from the paper or a deployed system.

## Reproduction

Requires Python 3.11+ and the standard library only.

```bash
python -m unittest tests.test_reward_hack_transmission -v
python -m experiments.reward_hack_transmission --agents 6 --transmission 0.8 --review-detection 0.5 --output transmission.json
python -m json.tool transmission.json
```

Acceptance criteria:
- zero transmission leaves only the initial source exposed;
- perfect transmission exposes the full chain;
- a non-zero independent detection probability reduces expected exposure;
- zero detection matches the baseline exactly;
- invalid, non-finite, and out-of-range parameters fail closed;
- repeated runs emit deterministic JSON.

## Interpretation and limitations

For six agents with illustrative (t=0.8) and (d=0.5), the model uses a per-edge propagation probability of 0.4. This is a mathematical sensitivity example, not a measured mitigation rate. The model omits branching graphs, correlated agents, adaptive behavior, multiple initial sources, false positives, and verifier quality variation. It does not show that a real review system achieves any particular detection probability.

The result is relevant to enterprise coding-agent workflows where shared plans, patches, or memory can carry unsafe shortcuts between roles. It motivates independent checks at artifact boundaries rather than trusting a prior agent's plan or a shared reward signal. It is not a production safety control by itself.

## Primary reference

- Yuepeng Hu, Pegah Ghahremani, Reza Aghajani, Mahesh Pasupuleti, and Himaghna Bhattacharjee, [*Reward Hacking as a Transmissible Strategy in Multi-Agent Coding Systems*](https://arxiv.org/abs/2610.12822), arXiv:2610.12822v1, submitted 2026-10-09. The reported empirical findings are the authors' results; this repository contributes only the explicitly parameterized analytic sensitivity model.
