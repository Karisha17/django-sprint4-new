import functools

import torch
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
)

from core.constants import TOXICITY_THRESHOLD


MODEL_NAME = 'cointegrated/rubert-tiny-toxicity'


@functools.cache
def _load_model():
    """Ленивая загрузка токенизатора и модели: один раз на процесс."""
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME)
    return tokenizer, model


def get_toxicity_score(text: str) -> float:
    """Вернуть оценку токсичности от 0 до 1."""
    tokenizer, model = _load_model()

    inputs = tokenizer(
        text,
        return_tensors='pt',
        truncation=True,
        padding=True,
    )

    model.eval()
    with torch.inference_mode():
        logits = model(**inputs).logits[0]
        probabilities = torch.sigmoid(logits).cpu()

    non_toxic_probability = probabilities[0].item()
    dangerous_probability = probabilities[-1].item()

    return 1 - non_toxic_probability * (1 - dangerous_probability)


def is_toxic(text: str) -> bool:
    """Определить, достигла ли оценка заданного порога."""
    return get_toxicity_score(text) >= TOXICITY_THRESHOLD
