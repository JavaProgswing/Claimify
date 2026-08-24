from dataclasses import dataclass
from threading import Lock
from typing import Any

from app.schemas import EvidenceStance


class NLIModelError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class NLIPrediction:
    stance: EvidenceStance
    confidence: float
    supported: float
    contradicted: float
    insufficient: float


class LocalNLIClassifier:
    """Lazy local natural-language inference classifier."""

    def __init__(self, model_name: str, device: str = "auto", max_length: int = 512) -> None:
        self.model_name = model_name
        self.requested_device = device
        self.max_length = max_length
        self._tokenizer: Any | None = None
        self._model: Any | None = None
        self._torch: Any | None = None
        self._resolved_device = "cpu"
        self._load_lock = Lock()
        self._inference_lock = Lock()

    @property
    def loaded(self) -> bool:
        return self._model is not None and self._tokenizer is not None

    @property
    def device(self) -> str:
        return self._resolved_device

    def _ensure_loaded(self) -> None:
        if self.loaded:
            return

        with self._load_lock:
            if self.loaded:
                return
            try:
                import torch
                from transformers import AutoModelForSequenceClassification, AutoTokenizer

                if self.requested_device == "auto":
                    resolved_device = "cuda" if torch.cuda.is_available() else "cpu"
                elif self.requested_device == "cuda" and not torch.cuda.is_available():
                    raise NLIModelError("NLI_DEVICE=cuda was requested, but CUDA is unavailable")
                else:
                    resolved_device = self.requested_device

                tokenizer = AutoTokenizer.from_pretrained(self.model_name)
                model = AutoModelForSequenceClassification.from_pretrained(self.model_name)
                model.to(resolved_device)
                model.eval()
            except NLIModelError:
                raise
            except Exception as exc:
                raise NLIModelError(f"Could not load NLI model {self.model_name}: {exc}") from exc

            self._torch = torch
            self._tokenizer = tokenizer
            self._model = model
            self._resolved_device = resolved_device

    @staticmethod
    def _canonical_label(label: str) -> EvidenceStance:
        normalized = label.lower()
        if "entail" in normalized:
            return EvidenceStance.SUPPORTED
        if "contra" in normalized:
            return EvidenceStance.CONTRADICTED
        if "neutral" in normalized:
            return EvidenceStance.INSUFFICIENT
        raise NLIModelError(f"Unsupported NLI label from model config: {label}")

    def classify(self, evidence: str, claim: str) -> NLIPrediction:
        self._ensure_loaded()
        assert self._tokenizer is not None
        assert self._model is not None
        assert self._torch is not None

        try:
            with self._inference_lock, self._torch.inference_mode():
                encoded = self._tokenizer(
                    evidence,
                    claim,
                    return_tensors="pt",
                    truncation="only_first",
                    max_length=self.max_length,
                )
                encoded = {key: value.to(self._resolved_device) for key, value in encoded.items()}
                logits = self._model(**encoded).logits[0]
                raw_probabilities = self._torch.softmax(logits, dim=-1).detach().cpu().tolist()
        except Exception as exc:
            raise NLIModelError(f"NLI inference failed: {exc}") from exc

        probabilities = {
            EvidenceStance.SUPPORTED: 0.0,
            EvidenceStance.CONTRADICTED: 0.0,
            EvidenceStance.INSUFFICIENT: 0.0,
        }
        id2label = self._model.config.id2label
        for index, probability in enumerate(raw_probabilities):
            label = id2label.get(index, id2label.get(str(index), f"LABEL_{index}"))
            stance = self._canonical_label(str(label))
            probabilities[stance] = float(probability)

        stance = max(probabilities, key=probabilities.get)
        return NLIPrediction(
            stance=stance,
            confidence=round(probabilities[stance], 4),
            supported=round(probabilities[EvidenceStance.SUPPORTED], 4),
            contradicted=round(probabilities[EvidenceStance.CONTRADICTED], 4),
            insufficient=round(probabilities[EvidenceStance.INSUFFICIENT], 4),
        )
