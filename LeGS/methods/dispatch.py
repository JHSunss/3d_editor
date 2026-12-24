"""One method per process. v4 and v5 both inherit v1, never one another."""
from orbit_roi import OrbitROI


class OriginalReward:
    active = False

    def prepare(self, *args):
        pass

    def mask(self, *args):
        return None

    def finish(self, *args):
        pass


class Method:
    def __init__(self, version, plan, dataset, scene, model):
        self.version, self.plan = version, plan
        self.output = dataset.model_path
        self.schedule = None
        cameras = scene.getTrainCameras()
        plan.check_split(cameras, scene.getTestCameras())
        model.orbit_roi = OrbitROI(dataset, cameras, plan)
        model.roi_reward = OriginalReward()
        if version == "v2":
            from .v2 import FrozenReward

            model.roi_reward = FrozenReward(self.output)
        elif version == "v3":
            from .v3 import FrozenReward

            model.roi_reward = FrozenReward(self.output)
        elif version == "v4":
            from .v4.selector import Selector

            model.v4 = Selector(cameras, plan, self.output)
        elif version == "v5":
            plan.require_panel()
        elif version != "v1":
            raise ValueError("Choose exactly one of v1, v2, v3, v4, v5")

    def next_view(self, step, regular):
        return regular if self.schedule is None else self.schedule.next(step, regular)

    def check_policy(self, step, cameras):
        if self.schedule is not None:
            self.schedule.verify_policy(step, cameras)

    def after_step(self, step, model, scene, stack, policy_pool):
        if self.version == "v5" and step in (3050, 7050, 14950):
            if step == 3050:
                from .v5.schedule import Schedule

                self.schedule = Schedule(
                    self.plan, scene.getTrainCameras(), stack, policy_pool, self.output
                )
            self.schedule.refresh(step, model)
