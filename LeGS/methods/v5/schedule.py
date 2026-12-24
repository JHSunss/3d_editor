"""The selected v5 D schedule. Stay on the ordinary v1 stream until step 3050."""
import random
from pathlib import Path

from ..panel import record


def slots(names, stack, probes, policy_pool, state):
    # Predict the regular sampler using a private copy of Python's RNG.
    rng = random.Random()
    rng.setstate(state)
    stack = list(stack)
    expected, policy, focus = {}, {}, {}
    for step in range(3051, 30001):
        if not stack:
            stack = list(names)
        expected[step] = stack.pop(rng.randint(0, len(stack) - 1))
        if step % 100 == 0 and step < 15000:
            policy[step] = rng.sample(policy_pool, 10)
    for start in range(3051, 29951, 100):
        pool = [j for j in range(start, start + 100) if expected[j] not in probes]
        if len(pool) < 25:
            raise ValueError("Insufficient non-probe slots for the fixed v5 schedule")
        picked = sorted(random.Random(632510 + start).sample(pool, 25))
        focus.update({step: rank for rank, step in enumerate(picked)})
    assert len(focus) == 6725 and len(policy) == 119
    return expected, policy, focus


class Schedule:
    def __init__(self, plan, cameras, stack, policy_pool, output):
        import diff_gaussian_rasterization_fastgs as fast

        plan.require_panel()
        self.native = fast._C
        self.root = Path(output)
        self.plan = plan
        self.cams = {plan.number(c): c for c in cameras}
        self.base, self.policy, self.focus = slots(
            list(self.cams),
            [plan.number(c) for c in stack],
            plan.probes,
            [plan.number(c) for c in policy_pool],
            random.getstate(),
        )
        self.order = None

    def refresh(self, step, model):
        from .camera_features import prepare_epoch

        data = prepare_epoch(step, self, model)
        self.order = data["arms"]["D"]
        assert len(set(self.order)) == 25 and self.plan.probes.isdisjoint(self.order)

    def next(self, step, cam):
        nominal = self.plan.number(cam)
        if self.base[step] != nominal:
            raise RuntimeError("Base sampler drift at step %d" % step)
        if step not in self.focus:
            return cam
        chosen = self.order[self.focus[step]]
        record(self.root / "v5_focus.jsonl", dict(step=step, base=nominal, used=chosen))
        return self.cams[chosen]

    def verify_policy(self, step, cameras):
        if self.policy[step] != [self.plan.number(c) for c in cameras]:
            raise RuntimeError("PPO camera sampler drift at step %d" % step)
