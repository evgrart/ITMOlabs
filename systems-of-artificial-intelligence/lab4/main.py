# Wine: S. Aeberhard and M. Forina, UCI, CC BY 4.0.
# https://archive.ics.uci.edu/dataset/109/wine
# https://creativecommons.org/licenses/by/4.0/
# WineDataset.csv: https://www.kaggle.com/datasets/davorbudimir/winedataset

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
TARGET = "Wine"
TEST_FRACTION = 0.20
SPLIT_SEED = 42
FEATURE_SEED = 42
K_VALUES = (1, 3, 5, 10, 15)
FIXED_FEATURES = ("Alcohol", "Flavanoids", "Color intensity")
LABELS = {
    "Alcohol": "Алкоголь",
    "Malic Acid": "Яблочная кислота",
    "Ash": "Зола",
    "Alcalinity of ash": "Щёлочность золы",
    "Magnesium": "Магний",
    "Total phenols": "Общие фенолы",
    "Flavanoids": "Флавоноиды",
    "Nonflavanoid phenols": "Нефлавоноидные фенолы",
    "Proanthocyanins": "Проантоцианидины",
    "Color intensity": "Интенсивность цвета",
    "Hue": "Тон",
    "OD280/OD315 of diluted wines": "OD280 / OD315",
    "Proline": "Пролин",
}
COLORS = ("#25658a", "#aa5a19", "#487146")


def split_indices(labels):
    """Формирует тест примерно из 20 % каждого класса и перемешивает выборки."""
    rng = np.random.default_rng(SPLIT_SEED)
    train, test = [], []
    for label in np.unique(labels):
        indices = rng.permutation(np.flatnonzero(labels == label))
        if len(indices) < 2:
            raise ValueError(f"Недостаточно наблюдений в классе {label}")
        size = min(len(indices) - 1, max(1, round(TEST_FRACTION * len(indices))))
        test.extend(indices[:size])
        train.extend(indices[size:])
    return rng.permutation(train), rng.permutation(test)


def prepare_features(train, test, scale=True):
    """Возвращает матрицы расстояний с предобработкой по правилам train."""
    numeric = train.select_dtypes(include="number").columns
    medians = train[numeric].median().fillna(0)
    train_num, test_num = (frame[numeric].fillna(medians) for frame in (train, test))

    if scale:
        means = train_num.mean()
        std = train_num.std(ddof=0).replace(0, 1)
        train_num, test_num = ((frame - means) / std for frame in (train_num, test_num))

    train_parts, test_parts = [train_num.to_numpy(float)], [test_num.to_numpy(float)]
    for column in train.columns.difference(numeric, sort=False):
        known = train[column].dropna()
        fill = known.mode().iat[0] if not known.empty else "<пропуск>"
        train_values, test_values = (frame[column].fillna(fill) for frame in (train, test))
        levels = pd.unique(train_values)
        train_parts.append(train_values.to_numpy()[:, None] == levels)
        test_parts.append(test_values.to_numpy()[:, None] == levels)
    return np.column_stack(train_parts), np.column_stack(test_parts)


def rank_neighbors(x_train, x_test, metric="euclidean"):
    """Ранжирует индексы обучающих объектов по расстоянию для каждой строки test."""
    difference = x_test[:, None, :] - x_train[None, :, :]
    if metric == "euclidean":
        distance = np.sum(difference ** 2, axis=2)
    elif metric == "manhattan":
        distance = np.sum(np.abs(difference), axis=2)
    else:
        raise ValueError(f"Неизвестная метрика: {metric}")
    return np.argsort(distance, axis=1, kind="stable")


def predict(neighbors, y_train, k, n_classes):
    """Голосование по k соседям. Ничью решает ближайший из лидирующих классов."""
    if not 1 <= k <= len(y_train):
        raise ValueError("k должно быть от 1 до размера обучающей выборки")
    prediction = np.empty(len(neighbors), dtype=int)
    for i, neighbor_indices in enumerate(neighbors[:, :k]):
        labels = y_train[neighbor_indices]
        votes = np.bincount(labels, minlength=n_classes)
        prediction[i] = labels[votes[labels] == votes.max()][0]
    return prediction


def confusion_matrix(truth, prediction, n_classes):
    matrix = np.zeros((n_classes, n_classes), dtype=int)
    np.add.at(matrix, (truth, prediction), 1)
    return matrix


def evaluate(neighbors, y_train, y_test, k, n_classes):
    prediction = predict(neighbors, y_train, k, n_classes)
    matrix = confusion_matrix(y_test, prediction, n_classes)
    return np.trace(matrix) / matrix.sum(), matrix


def statistics_figure(features, stats):
    figure, axes = plt.subplots(4, 4, figsize=(11.7, 8.3), layout="constrained")
    figure.suptitle("Описательная статистика Wine Dataset", fontsize=17)
    figure.supxlabel("Коробка: Q25–Q75 и медиана. Усы: минимум и максимум. Ромб: среднее ± стандартное отклонение.")
    for axis, (column, label) in zip(axes.flat, LABELS.items()):
        s = stats.loc[column]
        axis.boxplot(
            features[column].dropna(), orientation="horizontal", whis=(0, 100),
            widths=0.25, patch_artist=True, boxprops={"facecolor": "#cfe2f3"},
            medianprops={"color": "#174d77"},
        )
        axis.errorbar(s["mean"], 0.69, xerr=s["std"], fmt="D", color="#a34d12", markersize=4, capsize=3)
        axis.set_ylim(0.45, 1.21)
        axis.set_yticks([])
        axis.set_title(f"{label} · n={int(s['count'])}", fontsize=9)
        axis.tick_params(axis="x", labelsize=8)
        axis.grid(axis="x", alpha=0.2)
    for axis in list(axes.flat)[len(LABELS):]:
        axis.set_visible(False)
    return figure


def scatter_figure(features, labels, classes, feature_sets):
    figure = plt.figure(figsize=(11.7, 5.2), layout="constrained")
    figure.suptitle("Образцы вина в трёхмерном пространстве признаков", fontsize=16)
    for position, (title, columns) in enumerate(feature_sets.items(), 1):
        axis = figure.add_subplot(1, 2, position, projection="3d")
        for code, (name, color) in enumerate(zip(classes, COLORS)):
            x, y, z = (features.loc[labels == code, column] for column in columns)
            axis.scatter(x, y, z, s=22, alpha=0.75, color=color, label=f"Класс {name}")
        axis.set(xlabel=LABELS[columns[0]], ylabel=LABELS[columns[1]], zlabel=LABELS[columns[2]])
        axis.tick_params(labelsize=8)
        axis.set_title(title, fontsize=11, pad=2)
        axis.legend(loc="upper left", fontsize=8)
    return figure


def accuracy_figure(results, majority):
    figure, axis = plt.subplots(figsize=(8, 4.3), layout="constrained")
    for (model, scores), color in zip(results.items(), COLORS):
        axis.plot(K_VALUES, [scores[k][0] for k in K_VALUES], "o-", color=color, label=model)
    axis.axhline(majority, linestyle="--", color="#777777", label="Самый частый класс train")
    axis.set(title="Влияние числа соседей на точность", xlabel="Число соседей k", ylabel="Accuracy на тесте")
    axis.set_xticks(K_VALUES)
    axis.set_ylim(0, 1.05)
    axis.grid(alpha=0.22)
    axis.legend(loc="lower right")
    return figure


def confusion_figure(results, classes):
    figure, axes = plt.subplots(
        len(results), len(K_VALUES), figsize=(11.7, 6.0),
    )
    figure.subplots_adjust(left=0.075, right=0.99, top=0.86, bottom=0.12, wspace=0.35, hspace=0.6)
    figure.suptitle("Матрицы ошибок на тестовой выборке", fontsize=17)
    figure.supxlabel("Предсказанный класс")
    figure.supylabel("Истинный класс")
    vmax = max(result[1].max() for scores in results.values() for result in scores.values())
    for row, (model, scores) in zip(axes, results.items()):
        for axis, k in zip(row, K_VALUES):
            accuracy, matrix = scores[k]
            axis.imshow(matrix, cmap="Blues", vmin=0, vmax=vmax)
            axis.set_title(f"{model.split()[0]}, k={k}\nAccuracy={accuracy:.3f}", fontsize=9)
            axis.set_xticks(range(len(classes)), classes)
            axis.set_yticks(range(len(classes)), classes)
            for i, values in enumerate(matrix):
                for j, value in enumerate(values):
                    axis.text(j, i, str(value), ha="center", va="center",
                              color="white" if value > vmax / 2 else "black")
    return figure


def main():
    dataset = pd.read_csv(ROOT / "WineDataset.csv")
    print("Пропуски:", dataset.isna().sum().to_dict())
    dataset = dataset.dropna(subset=[TARGET])
    features = dataset.drop(columns=TARGET)
    classes, labels = np.unique(dataset[TARGET], return_inverse=True)
    stats = features.describe().T
    print("\nОписательная статистика:")
    print(stats.to_string(float_format=lambda value: f"{value:.4f}"))

    train, test = split_indices(labels)
    y_train, y_test = labels[train], labels[test]
    majority = np.mean(y_test == np.bincount(y_train).argmax())
    print(f"\nРазмер обучающей выборки: {len(train)}, тестовой: {len(test)}")
    for code, name in enumerate(classes):
        print(f"Класс {name}: train={np.sum(y_train == code)}, test={np.sum(y_test == code)}")
    print(f"Базовая точность по самому частому классу: {majority:.6f}")

    random = np.random.default_rng(FEATURE_SEED)
    feature_sets = {
        "М1 случайные признаки": tuple(random.choice(features.columns, size=len(FIXED_FEATURES), replace=False)),
        "М2 фиксированные признаки": FIXED_FEATURES,
    }
    results = {}
    for model, columns in feature_sets.items():
        subset = features[list(columns)]
        raw_train, raw_test = subset.iloc[train], subset.iloc[test]
        x_train, x_test = prepare_features(raw_train, raw_test)
        neighbors = rank_neighbors(x_train, x_test)
        print(f"\n{model}: {', '.join(columns)}")
        results[model] = {}
        for k in K_VALUES:
            accuracy, matrix = evaluate(neighbors, y_train, y_test, k, len(classes))
            results[model][k] = (accuracy, matrix)
            print(f"k={k:2}  accuracy={accuracy:.6f}\n{matrix}")

        # Сравнение метрик и масштабирования использует одинаковый k и разбиение.
        unscaled = rank_neighbors(*prepare_features(raw_train, raw_test, scale=False))
        manhattan = rank_neighbors(x_train, x_test, metric="manhattan")
        print("Контроль при k=5:")
        for scheme, order in (("Евклидово без масштабирования", unscaled),
                              ("Манхэттенское со стандартизацией", manhattan)):
            score, _ = evaluate(order, y_train, y_test, 5, len(classes))
            print(f"  {scheme}: {score:.6f}")

    output = ROOT / "figures.pdf"
    with PdfPages(output) as pdf:
        for figure in (
            statistics_figure(features, stats),
            scatter_figure(features, labels, classes, feature_sets),
            accuracy_figure(results, majority),
            confusion_figure(results, classes),
        ):
            pdf.savefig(figure)
            plt.close(figure)
    print(f"\nГрафики: {output}")


if __name__ == "__main__":
    main()

