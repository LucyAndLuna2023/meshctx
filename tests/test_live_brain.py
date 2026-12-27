"""Observe actual calls and outcomes for all 17 region modules plus STDP."""
import numpy as np
import pytest


def test_loop_reaches_all_regions_and_learns(monkeypatch):
    from src.core.brain_architecture import BrainLoop
    loop = BrainLoop()
    calls = set()
    methods = ("thalamus.gate amygdala.detect_threat hippocampus.encode cerebellum.predict "
               "bg.select insula.process mirror.observe iit.compute_phi emotion.tag_experience "
               "dmn.introspect acc.evaluate_response brainstem.update motivation.run_cycle "
               "pfc_task.select_rule visual_gabor.apply ltp.stimulate gnostic.recognize stdp.step")
    for name in methods.split():
        region, method = name.split(".")
        instance = getattr(loop, region)
        cls = type(instance)
        original = getattr(cls, method)

        def observe(self, *args, original=original, name=name, **kwargs):
            value = original(self,*args,**kwargs)
            calls.add(name)
            return value
        monkeypatch.setattr(cls, method, observe)
    grid = np.eye(16)
    for i in range(2):
        actions = ["guide"] if i == 0 else ["draft","hold","guide"]
        result = loop.think("guide", actions, visual_input=grid)
        assert result["action"] in actions, result.get("reason")
        assert result["visual_edges"] > 0
        assert len(result["prediction"]["state"]) == 8
        assert result["phi"] == loop.stats()["phi"]
        assert calls == set(methods.split())
        calls.clear()
        loop.learn_from_outcome("guide", result["action"], i == 0)
        assert loop.cerebellum.total_updates == i+1
        assert loop.stats()["errors"] == 0
    assert loop.stats()["success_rate"] == .5


def test_loop_exposes_region_failure(monkeypatch):
    from src.core.brain_architecture import BrainLoop
    loop = BrainLoop()
    def broken(*a, **k):
        raise RuntimeError("offline")
    monkeypatch.setattr(loop.mirror,"observe",broken)
    assert loop.think("preview")["action"] == "ignore"
    assert loop.stats()["errors"] == 1


def test_unavailable_speech_is_not_success(monkeypatch):
    from src.core.voice_chat import VoiceChat
    voice = VoiceChat()
    monkeypatch.setattr(voice, "_system_stt", lambda audio: "  ")
    assert not voice.transcribe_sync(bytes(32000)).success


def test_batched_effective_information_matches_scalar_reference():
    from itertools import combinations
    from src.core.brain_iit import DiscreteSystem, IITPhiComputer
    system = DiscreteSystem(n_elements=5)
    computer = IITPhiComputer(system)
    parts = [part for k in range(6) for part in combinations(range(5), k)]
    for part in parts + [(4, 2, 0), (3, 1)]:
        conditionals = [system.marginalize(i, list(part)) for i in range(32)]
        mean = np.clip(sum(conditionals)/32, 1e-12, 1.)
        reference = 0.
        for conditional in conditionals:
            p = np.clip(conditional,1e-12,1.)
            reference += np.sum(p*np.log(p/mean))/32
        assert computer.compute_effective_information(part) == pytest.approx(reference,abs=1e-12,rel=1e-12)
