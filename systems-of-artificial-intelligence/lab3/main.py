# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["numpy==2.2.6", "pandas==2.2.3", "matplotlib==3.10.3"]
# ///

"""ЛР3. Линейная регрессия методом наименьших квадратов."""

import argparse
from math import fsum
from pathlib import Path
from zipfile import ZipFile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
DATA_ARCHIVE = ROOT / "california_housing.zip"
TARGET = "median_house_value"
BLOCK_FEATURES = [
    "housing_median_age", "total_rooms", "total_bedrooms", "population", "households",
]
ZONE_FEATURES = ["zone_central", "zone_north"]
MODEL_FEATURES = {
    "М1": ["median_income"],
    "М2": ["median_income", *BLOCK_FEATURES],
    "М3": ["median_income", *BLOCK_FEATURES, "longitude", "latitude", *ZONE_FEATURES],
}
MODEL_FEATURES["М3 + бонус"] = [*MODEL_FEATURES["М3"], "rooms_per_household"]

LABELS = {
    "longitude": "Долгота, °",
    "latitude": "Широта, °",
    "housing_median_age": "Медианный возраст жилья, лет",
    "total_rooms": "Всего комнат",
    "total_bedrooms": "Всего спален",
    "population": "Численность населения",
    "households": "Домохозяйства",
    "median_income": "Медианный доход, × $10 000",
    TARGET: "Медианная стоимость, $",
}


def read_split(split, data_dir):
    filename = f"california_housing_{split}.csv"
    if data_dir is not None:
        return pd.read_csv(data_dir / filename)
    with ZipFile(DATA_ARCHIVE) as archive, archive.open(filename) as csv_file:
        return pd.read_csv(csv_file)


def preprocess(train, test):
    """Медианы и параметры нормализации определяются на train."""
    predictors = [column for column in LABELS if column != TARGET]
    medians = train[predictors].median()
    if medians.isna().any():
        raise ValueError("В обучающей выборке есть полностью пустой столбец признака")

    def build_features(frame):
        features = frame[predictors].fillna(medians).copy()
        # Фиксированные границы. Юг задаётся нулями в обоих индикаторах.
        zone = pd.cut(
            features["latitude"], [-np.inf, 35, 38, np.inf],
            labels=["south", "central", "north"], right=False,
        )
        features["zone_central"] = (zone == "central").astype(float)
        features["zone_north"] = (zone == "north").astype(float)

        # У объектов с нулевым числом домохозяйств отношение не определено.
        denominator = features["households"].where(features["households"] > 0)
        features["rooms_per_household"] = features["total_rooms"] / denominator
        return features

    x_train, x_test = build_features(train), build_features(test)
    ratio = "rooms_per_household"
    median_ratio = x_train[ratio].median()
    if pd.isna(median_ratio):
        raise ValueError("В обучающей выборке отсутствует отношение комнат к домохозяйствам")
    numeric = [*predictors, ratio]
    for features in (x_train, x_test):
        features[ratio] = features[ratio].fillna(median_ratio)

    lower = x_train[numeric].min()
    span = x_train[numeric].max() - lower
    span = span.mask(span == 0, 1)
    for features in (x_train, x_test):
        features[numeric] = (features[numeric] - lower) / span
    return x_train, x_test


def gaussian_elimination(matrix, rhs):
    """Решает систему A w = b с выбором ведущего элемента по столбцу."""
    size = len(rhs)
    augmented = [row[:] + [value] for row, value in zip(matrix, rhs)]
    tolerance = 1e-12 * max(abs(value) for row in matrix for value in row)
    for col in range(size):
        pivot = max(range(col, size), key=lambda row: abs(augmented[row][col]))
        if abs(augmented[pivot][col]) <= tolerance:
            raise ValueError("Нормальная система вырождена: признаки линейно зависимы")
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        for row in range(col + 1, size):
            factor = augmented[row][col] / augmented[col][col]
            augmented[row][col] = 0.0
            for j in range(col + 1, size + 1):
                augmented[row][j] -= factor * augmented[col][j]

    weights = [0.0] * size
    for row in range(size - 1, -1, -1):
        contribution = fsum(
            augmented[row][j] * weights[j] for j in range(row + 1, size)
        )
        weights[row] = (augmented[row][-1] - contribution) / augmented[row][row]
    return weights


def fit_ols(features, target):
    """Составляет X^T X w = X^T y и вычисляет коэффициенты без решателя NumPy."""
    columns = [[1.0] * len(target), *features.T.to_numpy(dtype=float).tolist()]
    y = target.tolist()
    size = len(columns)
    gram = [[0.0] * size for _ in columns]
    for i, left in enumerate(columns):
        for j in range(i, size):
            product = fsum(a * b for a, b in zip(left, columns[j]))
            gram[i][j] = gram[j][i] = product
    rhs = [fsum(a * b for a, b in zip(column, y)) for column in columns]
    return gaussian_elimination(gram, rhs)


def predict(features, weights):
    return weights[0] + features.to_numpy(dtype=float) @ np.asarray(weights[1:])


def r_squared(target, prediction):
    y = np.asarray(target, dtype=float)
    residual = y - prediction
    centered = y - y.mean()
    total = centered @ centered
    if total == 0:
        raise ValueError("R² не определён для константной целевой переменной")
    return float(1 - (residual @ residual) / total)


def experiment(x_train, y_train, x_test, y_test):
    scores, predictions = {}, {}
    for model, features in MODEL_FEATURES.items():
        weights = fit_ols(x_train[features], y_train)
        prediction = predict(x_test[features], weights)
        test_score = r_squared(y_test, prediction)
        scores[model] = (r_squared(y_train, predict(x_train[features], weights)), test_score)
        predictions[model] = prediction
        print(f"\n{model} | R² train = {scores[model][0]:.6f} | R² test = {test_score:.6f}")
        print(f"  Свободный член: {weights[0]:.2f}")
        for feature, weight in zip(features, weights[1:]):
            print(f"  {feature}: {weight:.2f}")

        groups = [(feature,) for feature in features if feature not in ZONE_FEATURES]
        if all(feature in features for feature in ZONE_FEATURES):
            groups.append(tuple(ZONE_FEATURES))
        impacts = []
        for group in groups:
            keep = [feature for feature in features if feature not in group]
            reduced = fit_ols(x_train[keep], y_train)
            reduced_score = r_squared(y_test, predict(x_test[keep], reduced))
            impacts.append((" + ".join(group), test_score - reduced_score))
        print("  ΔR² при исключении и переобучении:")
        for feature, impact in sorted(impacts, key=lambda item: -item[1]):
            print(f"  {feature}: {impact:+.6f}")
    return scores, predictions


def draw_statistics(data, stats):
    figure, axes = plt.subplots(3, 3, figsize=(11.7, 8.3), layout="constrained")
    figure.suptitle("Описательная статистика California Housing", fontsize=17)
    figure.supxlabel("Коробка: Q25–Q75 и медиана. Усы: минимум и максимум. Ромб: среднее ± стандартное отклонение.")
    for axis, (column, label) in zip(axes.flat, LABELS.items()):
        s = stats.loc[column]
        axis.boxplot(
            data[column].dropna(), orientation="horizontal", whis=(0, 100),
            widths=0.28, patch_artist=True,
            boxprops={"facecolor": "#cfe2f3"}, medianprops={"color": "#174d77"},
        )
        axis.errorbar(
            s["mean"], 0.68, xerr=s["std"], fmt="D", color="#a34d12",
            markersize=4, capsize=3,
        )
        axis.set_ylim(0.42, 1.24)
        axis.set_yticks([])
        count = f"{int(s['count']):,}".replace(",", " ")
        axis.set_title(f"{label}\nn = {count}", fontsize=10)
        axis.ticklabel_format(axis="x", style="plain", useOffset=False)
        axis.tick_params(axis="x", labelsize=8)
        axis.grid(axis="x", alpha=0.2)
    return figure


def draw_results(scores, predictions, target):
    figure, (bars, scatter) = plt.subplots(1, 2, figsize=(11.7, 5.3), layout="constrained")
    figure.suptitle("Оценка линейной регрессии", fontsize=17)
    positions = np.arange(len(scores))
    test_scores = [value[1] for value in scores.values()]
    columns = bars.bar(positions, test_scores, color=["#6487a2"] * 3 + ["#9b682f"])
    bars.bar_label(columns, fmt="%.3f", padding=3)
    bars.set_xticks(positions, scores.keys())
    bars.set_ylabel("R² на тестовой выборке")
    bars.set_ylim(min(0, min(test_scores) - 0.05), max(1, max(test_scores) + 0.1))
    bars.grid(axis="y", alpha=0.18)
    bars.set_axisbelow(True)

    observed = target.to_numpy() / 1000
    predicted = predictions["М3"] / 1000
    scatter.scatter(observed, predicted, s=9, alpha=0.27, color="#174d77", linewidths=0)
    limits = [min(observed.min(), predicted.min()), max(observed.max(), predicted.max())]
    scatter.plot(limits, limits, "--", color="#a34d12", label="Идеальный прогноз")
    scatter.set_xlim(limits)
    scatter.set_ylim(limits)
    scatter.set_aspect("equal", adjustable="box")
    scatter.set_title("М3 на тестовой выборке")
    scatter.set_xlabel("Фактическая стоимость, тыс. $")
    scatter.set_ylabel("Прогноз, тыс. $")
    scatter.legend(loc="upper left")
    scatter.grid(alpha=0.18)
    return figure


def main():
    parser = argparse.ArgumentParser(description="ЛР3. Линейная регрессия на California Housing")
    parser.add_argument("--data-dir", type=Path, help="Папка с исходными CSV вместо архива")
    args = parser.parse_args()
    train, test = (read_split(name, args.data_dir) for name in ("train", "test"))
    data = pd.concat([train, test], ignore_index=True)
    stats = data.describe().T
    print("Описательная статистика (исходные train и test):")
    print(stats.to_string(float_format=lambda value: f"{value:.4f}"))
    print("\nПропуски:", data.isna().sum().to_dict())

    train, test = train.dropna(subset=[TARGET]), test.dropna(subset=[TARGET])
    print(f"\nОбучающая выборка: {len(train)}, тестовая: {len(test)}")
    x_train, x_test = preprocess(train, test)
    scores, predictions = experiment(x_train, train[TARGET], x_test, test[TARGET])

    output = ROOT / "figures.pdf"
    with PdfPages(output) as pdf:
        for figure in (draw_statistics(data, stats), draw_results(scores, predictions, test[TARGET])):
            pdf.savefig(figure)
            plt.close(figure)
    print(f"\nГрафики: {output}")


if __name__ == "__main__":
    main()

