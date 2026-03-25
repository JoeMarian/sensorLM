import numpy as np

def generate_test_dataset():
    np.random.seed(42)
    base = 30
    noise = np.random.normal(0, 0.3, 30)
    trend = np.linspace(0, -2, 30)
    return list(base + noise + trend)
