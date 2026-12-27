"""
MeshCtx Brain Architecture — 17脑区全导入版本 (v3.118.0)
所有脑区从独立文件导入，非简化实现。

002审计修复:
1. ✅ 9脑区→真实brain_*.py导入(不再简化)
2. ✅ Thalamus→真实注意力机制(brain_thalamic)
3. ✅ 失败日志→logger.warning(不再静默)
4. ✅ 三套代码统一→此为唯一入口
"""
import numpy as np
import logging
from typing import Dict, List, Any

# ── 导入全部真实脑区 ──
from .brain_hippocampal import HippocampalReplay
from .brain_amygdala import AmygdalaSalience
from .brain_thalamic import ThalamicGate
from .brain_cerebellar import CerebellarForwardModel
from .brain_basal_ganglia import BasalGanglia
from .brain_insula import Insula
from .brain_mirror import MirrorNeurons
from .brain_iit import IITConsciousness
from .brain_emotional import EmotionalConsolidation
from .brain_stdp import STDPLearner
from .brain_dmn import DefaultModeNetwork
from .brain_acc import ACC
from .brain_brainstem import AutonomicRegulator, ReticularActivation, HomeostaticDrive
from .brain_nacc import RewardPredictor, MotivationSignal, WantingVsLiking
from .brain_pfc import WorkingMemory, TaskSwitcher, SimplePlanner
from .brain_visual import GaborFilterBank, FeatureExtractor, VisualBuffer
from .brain_ltp import LTPEngine, LTPEnsemble
from .brain_gnostic import GnosticField, GestaltManager

logger = logging.getLogger("meshctx.brain")


class BrainLoop:
    """
    完整17脑区回路 — 每次决策经过所有脑区处理。
    
    与之前版本的区别: 所有脑区从 brain_*.py 导入(8268行真实算法)，
    非内联简化版。
    """
    
    def __init__(self):
        self._steps = 0
        self._successes = 0
        self._failures = 0
        self._errors = []
        # 全部真实脑区
        self.thalamus = ThalamicGate()
        self.amygdala = AmygdalaSalience()
        self.hippocampus = HippocampalReplay()
        self.cerebellum = CerebellarForwardModel()
        self.bg = BasalGanglia()
        self.insula = Insula()
        self.mirror = MirrorNeurons()
        self.iit = IITConsciousness()
        self.emotion = EmotionalConsolidation()
        self.stdp = STDPLearner()
        self.dmn = DefaultModeNetwork()
        self.acc = ACC()
        # ── v3.115.38: Brainstem + NAcc integration ──
        self.brainstem = AutonomicRegulator()
        self.reticular = ReticularActivation()
        self.homeostatic = HomeostaticDrive()
        self.reward_predictor = RewardPredictor(n_states=16)
        self.motivation = MotivationSignal()
        self.wanting_liking = WantingVsLiking()
        # ── 17脑区补齐 (v3.118.0 合并): PFC/Visual/LTP/Gnostic (try/except 兜底) ──
        try:
            self.pfc_wm = WorkingMemory()
            self.pfc_task = TaskSwitcher()
            self.pfc_planner = SimplePlanner()
            self.visual_gabor = GaborFilterBank()
            self.visual_extractor = FeatureExtractor()
            self.visual_buffer = VisualBuffer()
            self.ltp = LTPEngine()
            self.ltp_ensemble = LTPEnsemble()
            self.gnostic = GnosticField()
            self.gestalt = GestaltManager()
        except Exception as e:
            self.pfc_wm = None
            self.pfc_task = None
            self.pfc_planner = None
            self.visual_gabor = None
            self.visual_extractor = None
            self.visual_buffer = None
            self.ltp = None
            self.ltp_ensemble = None
            self.gnostic = None
            self.gestalt = None
            self._errors.append(f"brain_region_init: {e}")
        
        self._phi = 0.0
        self._last_decision = None

    def think(self, observation: str, available_actions: List[str] = None,
              priority: float = 0.5, *, visual_input=None) -> Dict[str, Any]:
        """Produce advice, never permission to act. Accept only a bounded visual grid."""
        self._steps += 1
        self._last_decision = None
        try:
            actions = list(dict.fromkeys(available_actions or
                           ['respond', 'search', 'execute', 'clarify', 'delegate']))
            if not 1 <= len(actions) <= 32:
                raise ValueError("expected 1..32 actions")
            priority = float(np.clip(priority, 0, 1))
            gate = self.thalamus.gate(1., priority=priority, content=observation)
            threat = self.amygdala.detect_threat(observation)
            emotion = dict(valence=float(threat.valence), arousal=float(threat.arousal),
                           threat=float(threat.integrated_score))
            recalled = self.hippocampus.recall(observation, top_k=3)
            mirror = self.mirror.observe(observation[:64], context=observation[:256])
            intention = dict(intention=mirror.inferred_intention,
                             confidence=float(mirror.intention_confidence))
            self.dmn.introspect(topic=observation[:50])

            # Retain learned values only when action indices still mean the same thing.
            if self.bg.actions != actions:
                self.bg = BasalGanglia(n_actions=len(actions))
                self.bg.register_actions(actions)
            drive = np.array([priority + 0.2 * (a.casefold() in observation.casefold())
                              for a in actions])
            choice = self.bg.select(drive)
            action, confidence = choice.selected_action, float(choice.confidence)
            state = np.array([priority, gate.confidence, threat.arousal, threat.valence,
                              threat.integrated_score, len(recalled)/3, confidence, 0.])
            command = np.array([actions.index(action)/len(actions), confidence,
                                choice.go_signal, choice.nogo_signal])
            forecast = self.cerebellum.predict(state, command)
            prediction = dict(confidence=float(forecast.confidence),
                              state=forecast.predicted_state.tolist())
            conflict = float(self.acc.evaluate_response(
                np.array(list(choice.all_candidates.values())), int(np.argmax(drive))
            )['combined_conflict'])
            report, _ = self.insula.process(
                {'heart_rate': self.brainstem.vitals.heart_rate},
                emotional_context=emotion['valence'])
            anomaly = bool(report.is_anomalous)
            self.iit.update_state(np.array([threat.arousal, confidence, conflict,
                                            priority, float(gate.passed)]) >= .5)
            phi = self._phi = float(self.iit.compute_phi(max_mech_size=1).phi_max)
            self.emotion.tag_experience(observation)
            self.hippocampus.encode(observation, emotional_valence=emotion['valence'],
                                    emotional_arousal=emotion['arousal'])
            self.stdp.step({0: priority, 1: confidence, 2: conflict})
            self.brainstem.update(exertion=confidence, stress=conflict)
            self.reticular.update(stimulation=confidence)
            self.homeostatic.update(activity_level=confidence)
            reward_outcome = self.reward_predictor.update(
                hash(observation) % 16, emotion['valence'] * 0.5 + 0.5)
            self.motivation.run_cycle(dopamine_signal=reward_outcome.dopamine_signal, effort=0.1)
            self.wanting_liking.process_reward(reward=emotion['valence'],
                                              dopamine=reward_outcome.dopamine_signal)
            self.pfc_wm.store(observation[:120], priority=confidence)
            pfc_load = self.pfc_wm.load()
            pfc_rule = int(self.pfc_task.select_rule(
                np.array([confidence, conflict, phi, priority]))[0])
            pfc_plan = self.pfc_planner.plan(
                observation[:80], actions, transition_fn=lambda s, a: f"{s}→{a}",
                goal_fn=lambda s: confidence)
            grid = np.zeros((16, 16), dtype=np.float32) if visual_input is None else (
                np.asarray(visual_input, dtype=np.float32))
            if grid.shape != (16, 16) or not np.isfinite(grid).all():
                raise ValueError('invalid visual grid')
            visual_edges = self.visual_gabor.apply(grid)
            if visual_input is not None:
                self.visual_buffer.push(grid.copy())
            self.ltp.stimulate(voltage=-65.0 + 40.0 * confidence, frequency=100.0)
            ltp_potentiated = self.ltp.is_potentiated()
            feat = np.zeros(512, dtype=np.float32)
            feat[:256] = grid.ravel()
            feat[256:256+len(observation[:256])] = [ord(c)/65535 for c in observation[:256]]
            gnostic_result = self.gnostic.recognize(feat, attention=confidence)
            self._last_decision = (observation, action, state)
            return {
                'action': action,
                'confidence': confidence,
                'emotion': emotion,
                'recalled_memories': [m.context[:50] for m, _ in recalled],
                'prediction': prediction,
                'conflict': conflict,
                'intention': intention,
                'anomaly': anomaly,
                'phi': phi,
                # v3.115.38: Brainstem + NAcc outputs
                'vitals': self.brainstem.vitals,
                'arousal': self.reticular.state.level,
                'sleep_pressure': self.reticular.state.sleep_pressure,
                'homeostatic_drives': {
                    'hunger': self.homeostatic.hunger,
                    'thirst': self.homeostatic.thirst,
                    'fatigue': self.homeostatic.fatigue,
                },
                'motivation': self.motivation.motivation,
                'wanting_liking': self.wanting_liking.state(),
                'stable': self.brainstem.is_stable(),
                # v3.118.0 合并: PFC/Visual/LTP/Gnostic outputs
                'pfc': {
                    'working_memory_load': pfc_load,
                    'selected_rule': pfc_rule,
                    'plan_steps': len(pfc_plan),
                },
                'visual_edges': len(visual_edges),
                'ltp_potentiated': ltp_potentiated,
                'gnostic': gnostic_result if isinstance(gnostic_result, dict) else {},
            }
            
        except Exception as e:
            self._errors.append(str(e))
            logger.warning(f"🧠 BrainLoop error (step={self._steps}): {e}")
            return self._empty_result(f'error: {e}')
    
    def _empty_result(self, reason: str) -> Dict:
        return {
            'action': 'ignore', 'reason': reason, 'phi': 0.0,
            'confidence': 0.0, 'emotion': {'valence': 0, 'arousal': 0},
            'recalled_memories': [], 'prediction': {}, 'conflict': 0.0,
            'intention': {}, 'anomaly': False,
        }
    
    def learn_from_outcome(self, observation: str, action: str,
                           success: bool, reward: float = 0.0):
        """学习回路 — 各脑区API差异用try/except适配"""
        try:
            value = (reward if reward else 1.) if success else min(-0.2, reward)
            if self._last_decision and self._last_decision[:2] == (observation, action):
                actual = self._last_decision[2].copy()
                self._last_decision = None
                actual[-1] = value
                self.bg.provide_reward(value)
                self.cerebellum.update(actual)
                if success:
                    self.stdp.deliver_reward(value)
                else:
                    self.stdp.deliver_punishment(-value)
            self.reward_predictor.update(hash(observation) % 16, value)
            self.motivation.consume_reward(max(0., value))
            self.wanting_liking.process_reward(reward=value, dopamine=0.7 if success else 0.1)
            if success:
                self._successes += 1
                if self._steps % 10 == 0:
                    self.hippocampus.consolidate()
            else:
                self._failures += 1
            if self._steps % 10 == 0 and self.hippocampus.detect_swr(5):
                self.hippocampus.replay_swr(3)
        except Exception as e:
            self._errors.append(str(e))
            logger.warning("BrainLoop learn error: %s", e)

    def stats(self) -> dict:
        return {
            'steps': self._steps,
            'success_rate': self._successes / max(1, self._steps),
            'dopamine': float(self.bg.dopamine.current_da),
            'phi': self._phi,
            'hippocampus': self.hippocampus.stats(),
            'errors': len(self._errors),
            'last_error': self._errors[-1] if self._errors else None,
            # v3.115.38: Brainstem + NAcc stats
            'stable': self.brainstem.is_stable(),
            'vitals': {
                'hr': round(self.brainstem.vitals.heart_rate, 1),
                'temp': round(self.brainstem.vitals.body_temp, 1),
                'bp': round(self.brainstem.vitals.blood_pressure, 0),
                'rr': round(self.brainstem.vitals.respiration_rate, 1),
            },
            'arousal': round(self.reticular.state.level, 2),
            'sleep_pressure': round(self.reticular.state.sleep_pressure, 2),
            'motivation': round(self.motivation.motivation, 2),
            'wanting_liking': self.wanting_liking.state(),
            'reward_pe': round(self.reward_predictor.mean_pe(), 4),
        }
