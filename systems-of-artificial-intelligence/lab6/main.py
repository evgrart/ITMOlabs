# Titanic: https://www.kaggle.com/competitions/titanic/data
# CSV: https://github.com/datasciencedojo/datasets/blob/master/titanic.csv

import argparse
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
TARGET = "Survived"
NUMERIC = ["Age", "Fare", "SibSp", "Parch"]
CATEGORICAL = ["Pclass", "Sex", "Embarked"]
SEED = 42
RATES = (0.05, 0.2, 1.0)
STEPS = (5, 25, 100)
METHODS = ("gradient", "newton")
METHOD_NAMES = {"gradient": "Градиентный спуск", "newton": "Метод Ньютона"}
NUMERIC_NAMES = {
    "Age": "Возраст",
    "Fare": "Стоимость билета",
    "SibSp": "Братья, сёстры и супруги",
    "Parch": "Родители и дети",
}


@dataclass
class Result:
    method: str
    rate: float
    steps: int
    val_f1: float
    val_loss: float
    accuracy: float
    precision: float
    recall: float
    f1: float
    test_loss: float
    counts: tuple[int, int, int, int]


def split_indices(labels):
    """Стратифицированное разбиение train/validation/test ≈ 60/20/20."""
    rng = np.random.default_rng(SEED)
    train, validation, test = [], [], []
    for label in np.unique(labels):
        indices = rng.permutation(np.flatnonzero(labels == label))
        size = round(0.20 * len(indices))
        test.extend(indices[:size])
        validation.extend(indices[size:2 * size])
        train.extend(indices[2 * size:])
    return tuple(rng.permutation(indices) for indices in (train, validation, test))


def prepare_features(train, validation, test):
    """Оценивает медианы, масштабы и категории только по train."""
    medians = train[NUMERIC].median()
    train_filled = train[NUMERIC].fillna(medians)
    mean = train_filled.mean()
    std = train_filled.std(ddof=0).replace(0, 1)
    modes = {column: train[column].mode().iat[0] for column in CATEGORICAL}
    levels = {
        column: sorted(train[column].fillna(modes[column]).unique())
        for column in CATEGORICAL
    }

    def transform(frame):
        numeric = (frame[NUMERIC].fillna(medians) - mean) / std
        columns = [np.ones(len(frame)), numeric.to_numpy(float)]
        for column in CATEGORICAL:
            values = frame[column].fillna(modes[column]).to_numpy()
            # Первый уровень служит опорной категорией для свободного члена.
            columns.extend((values == value).astype(float) for value in levels[column][1:])
        return np.column_stack(columns)

    return tuple(transform(frame) for frame in (train, validation, test))


def sigmoid(logits):
    return np.exp(-np.logaddexp(0.0, -logits))


def log_loss(labels, logits):
    return float(np.mean(np.logaddexp(0.0, logits) - labels * logits))


def gradient(x, labels, probabilities):
    return x.T @ (probabilities - labels) / len(labels)


def hessian(x, probabilities):
    variances = probabilities * (1 - probabilities)
    return (x.T * variances) @ x / len(probabilities)


def fit_path(x, labels, method, rate, checkpoints):
    """Один запуск до максимума итераций с сохранением нужных состояний."""
    weights = np.zeros(x.shape[1])
    history = [log_loss(labels, x @ weights)]
    snapshots = {}
    for step in range(1, max(checkpoints) + 1):
        p = sigmoid(x @ weights)
        direction = gradient(x, labels, p)
        if method == "newton":
            direction = np.linalg.solve(hessian(x, p), direction)
        weights -= rate * direction
        history.append(log_loss(labels, x @ weights))
        if step in checkpoints:
            snapshots[step] = weights.copy()
    return snapshots, history


def classification_metrics(labels, logits):
    predicted = logits >= 0  # sigmoid(z) >= 0.5
    positive = labels == 1
    tp = int(np.count_nonzero(predicted & positive))
    tn = int(np.count_nonzero(~predicted & ~positive))
    fp = int(np.count_nonzero(predicted & ~positive))
    fn = int(np.count_nonzero(~predicted & positive))
    accuracy = (tp + tn) / len(labels)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0
    return accuracy, precision, recall, f1, (tn, fp, fn, tp)


def experiment(x, y, rates, steps):
    x_train, x_val, x_test = x
    y_train, y_val, y_test = y
    results, histories = [], {}
    for method, rate in product(METHODS, rates):
        snapshots, histories[method, rate] = fit_path(x_train, y_train, method, rate, steps)
        for count in steps:
            weights = snapshots[count]
            val_logits = x_val @ weights
            test_logits = x_test @ weights
            _, _, _, val_f1, _ = classification_metrics(y_val, val_logits)
            accuracy, precision, recall, f1, counts = classification_metrics(y_test, test_logits)
            results.append(Result(
                method, rate, count, val_f1, log_loss(y_val, val_logits),
                accuracy, precision, recall, f1, log_loss(y_test, test_logits), counts,
            ))
    return results, histories


def statistics_figure(data, stats):
    figure, axes = plt.subplots(2, 4, figsize=(11.7, 7.0), layout="constrained")
    figure.suptitle("Описательная статистика Titanic", fontsize=17)
    figure.supxlabel("Коробка: Q25–Q75 и медиана. Усы: минимум и максимум. Ромб: среднее ± стандартное отклонение.")
    for axis, column in zip(axes[0], NUMERIC):
        s = stats.loc[column]
        axis.boxplot(
            data[column].dropna(), orientation="horizontal", whis=(0, 100),
            widths=0.25, patch_artist=True, boxprops={"facecolor": "#cfe2f3"},
            medianprops={"color": "#174d77"},
        )
        axis.errorbar(s["mean"], 0.69, xerr=s["std"], fmt="D", color="#a34d12", markersize=4, capsize=3)
        axis.set_ylim(0.43, 1.24)
        axis.set_yticks([])
        axis.set_title(f"{NUMERIC_NAMES[column]}\nn={int(s['count'])}, пропуски={data[column].isna().sum()}",
                       fontsize=10)
        axis.grid(axis="x", alpha=0.2)

    counts = [
        ("Класс билета", data["Pclass"].value_counts().sort_index()),
        ("Пол", data["Sex"].map({"female": "ж", "male": "м"}).value_counts().sort_index()),
        ("Порт посадки", data["Embarked"].fillna("нет данных").value_counts().sort_index()),
        ("Выжил", data[TARGET].map({0: "нет", 1: "да"}).value_counts().reindex(["нет", "да"])),
    ]
    for axis, (label, values) in zip(axes[1], counts):
        bars = axis.bar([str(index) for index in values.index], values, color="#386c8c")
        axis.bar_label(bars, padding=3, fontsize=9)
        axis.set_ylim(0, values.max() * 1.17)
        axis.set_title(label, fontsize=10)
        axis.grid(axis="y", alpha=0.2)
        axis.set_axisbelow(True)
    return figure


def loss_figure(histories):
    figure, axes = plt.subplots(1, 2, figsize=(11.7, 4.7), sharey=True, layout="constrained")
    figure.suptitle("Сходимость логистической регрессии", fontsize=17)
    for axis, method in zip(axes, METHODS):
        for (name, rate), history in histories.items():
            if name == method:
                axis.plot(range(len(history)), history, label=f"α = {rate:g}")
        axis.set(xlabel="Итерация", title=METHOD_NAMES[method])
        axis.set_xscale("symlog", linthresh=1)
        axis.grid(alpha=0.25)
        axis.legend()
    axes[0].set_ylabel("Log loss на обучающей выборке")
    return figure


def read_args():
    parser = argparse.ArgumentParser(description="ЛР6. Логистическая регрессия на Titanic")
    parser.add_argument("--rates", nargs="+", type=float, default=RATES, help="Скорости обучения")
    parser.add_argument("--steps", nargs="+", type=int, default=STEPS, help="Числа итераций")
    args = parser.parse_args()
    if any(not np.isfinite(rate) or not 0 < rate <= 1 for rate in args.rates):
        parser.error("Скорость обучения должна быть в интервале (0, 1]")
    if any(step < 1 for step in args.steps):
        parser.error("Число итераций должно быть положительным")
    return sorted(set(args.rates)), sorted(set(args.steps))


def main():
    rates, steps = read_args()
    data = pd.read_csv(ROOT / "titanic.csv")
    labels = data[TARGET].to_numpy(dtype=int)
    stats = data[NUMERIC].describe().T
    print("Описательная статистика до предобработки:")
    print(stats.to_string(float_format=lambda value: f"{value:.4f}"))
    print("Пропуски:", data.isna().sum().to_dict())

    partitions = split_indices(labels)
    y = tuple(labels[indices] for indices in partitions)
    x = prepare_features(*(data.iloc[indices] for indices in partitions))
    for title, subset in zip(("Обучение", "Валидация", "Тест"), y):
        print(f"{title}: n={len(subset)}, выжили={sum(subset)}")

    results, histories = experiment(x, y, rates, steps)
    print("\nМетод        alpha  iter  val_F1  val_loss  accuracy  precision  recall  test_F1  test_loss")
    for item in results:
        print(
            f"{item.method:9} {item.rate:8.2f} {item.steps:5d} {item.val_f1:7.4f}"
            f" {item.val_loss:9.4f} {item.accuracy:9.4f} {item.precision:10.4f}"
            f" {item.recall:7.4f} {item.f1:8.4f} {item.test_loss:10.4f}"
        )
    best = min(results, key=lambda item: (-item.val_f1, item.val_loss, item.steps))
    print(
        f"\nПо валидации: {METHOD_NAMES[best.method]}, α={best.rate:g}, итераций={best.steps}"
        f"\nF1 валидации={best.val_f1:.6f}, F1 теста={best.f1:.6f}"
        f"\nМатрица теста (TN, FP, FN, TP): {best.counts}"
    )

    output = ROOT / "figures.pdf"
    with PdfPages(output) as pdf:
        for figure in (statistics_figure(data, stats), loss_figure(histories)):
            pdf.savefig(figure)
            plt.close(figure)
    print(f"\nГрафики: {output}")


if __name__ == "__main__":
    main()

