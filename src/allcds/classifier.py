from functools import lru_cache
from pathlib import Path

MODEL_VERSION = "ALLCDS-base-v1"
MODEL_DIR = Path(__file__).resolve().parents[2] / "inference" / "model"


@lru_cache(maxsize=1)
def load_model():
    import tensorflow as tf

    return tf.keras.models.load_model(MODEL_DIR, compile=False)


def predict_bytes(content):
    import tensorflow as tf

    model = load_model()
    try:
        image = tf.io.decode_image(content, channels=3, expand_animations=False)
    except tf.errors.InvalidArgumentError as error:
        raise ValueError("Unsupported image. Use BMP, JPEG or PNG.") from error
    image = tf.image.resize(image, (180, 180))
    score = float(model(image[None, ...], training=False)[0, 0])
    return score, "HEM" if score > 0.5 else "ALL"
