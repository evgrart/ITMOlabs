# Mushroom, UCI Machine Learning Repository, CC BY 4.0.
# https://doi.org/10.24432/C5959T
# https://creativecommons.org/licenses/by/4.0/

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import groupby
from math import isqrt, log2
from pathlib import Path
from random import Random


ROOT = Path(__file__).resolve().parent
SEED = 42
TEST_SHARE = 0.20
FEATURES = (
    "cap-shape", "cap-surface", "cap-color", "bruises", "odor",
    "gill-attachment", "gill-spacing", "gill-size", "gill-color",
    "stalk-shape", "stalk-root", "stalk-surface-above-ring",
    "stalk-surface-below-ring", "stalk-color-above-ring", "stalk-color-below-ring",
    "veil-type", "veil-color", "ring-number", "ring-type", "spore-print-color",
    "population", "habitat",
)
Sample = tuple[tuple[str, ...], int]
Point = tuple[float, float]


@dataclass
class Node:
    total: int
    positives: int
    feature: int | None = None
    gain: float = 0.0
    children: dict[str, "Node"] = field(default_factory=dict)

    @property
    def score(self) -> float:
        return self.positives / self.total


def load_data():
    rows = []
    with (ROOT / "agaricus-lepiota.data").open(encoding="ascii", newline="") as file:
        for index, row in enumerate(csv.reader(file), start=1):
            if len(row) != len(FEATURES) + 1 or row[0] not in {"e", "p"}:
                raise ValueError(f"Некорректная запись датасета в строке {index}")
            rows.append((tuple(row[1:]), int(row[0] == "p")))
    return rows


def stratified_split(rows):
    by_class = defaultdict(list)
    for row in rows:
        by_class[row[1]].append(row)
    train, test = [], []
    rng = Random(SEED)
    for label in sorted(by_class):
        samples = by_class[label]
        if len(samples) < 2:
            raise ValueError("Для разбиения у каждого класса нужны хотя бы два объекта")
        rng.shuffle(samples)
        size = min(len(samples) - 1, max(1, round(TEST_SHARE * len(samples))))
        test.extend(samples[:size])
        train.extend(samples[size:])
    return train, test


def entropy(positives, total):
    if positives == 0 or positives == total:
        return 0.0
    p = positives / total
    return -p * log2(p) - (1 - p) * log2(1 - p)


def partition(rows, feature):
    groups = defaultdict(list)
    for values, target in rows:
        groups[values[feature]].append((values, target))
    return groups


def build_tree(rows: list[Sample], features: tuple[int, ...]) -> Node:
    """Рекурсивное многоветвевое разбиение по приросту информации."""
    total = len(rows)
    positives = sum(target for _, target in rows)
    node = Node(total, positives)
    base_entropy = entropy(positives, total)
    if base_entropy == 0 or not features:
        return node

    best_groups = None
    for feature in features:
        groups = partition(rows, feature)
        if len(groups) < 2:
            continue
        remaining_entropy = sum(
            len(group) / total * entropy(sum(target for _, target in group), len(group))
            for group in groups.values()
        )
        gain = base_entropy - remaining_entropy
        if gain > node.gain + 1e-12:
            node.feature, node.gain = feature, gain
            best_groups = groups

    if best_groups is not None:
        remaining = tuple(feature for feature in features if feature != node.feature)
        node.children = {
            value: build_tree(group, remaining)
            for value, group in sorted(best_groups.items())
        }
    return node


def predict_score(tree, values):
    node = tree
    while node.feature is not None:
        child = node.children.get(values[node.feature])
        if child is None:
            break
        node = child
    return node.score


def confusion(labels, scores, threshold=0.5):
    tp = tn = fp = fn = 0
    for target, score in zip(labels, scores, strict=True):
        if score >= threshold:
            if target == 1:
                tp += 1
            else:
                fp += 1
        elif target == 1:
            fn += 1
        else:
            tn += 1
    return tn, fp, fn, tp


def divide(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def classification_metrics(tn, fp, fn, tp):
    accuracy = divide(tp + tn, tn + fp + fn + tp)
    precision = divide(tp, tp + fp)
    recall = divide(tp, tp + fn)
    return accuracy, precision, recall


def threshold_curves(labels, scores) -> tuple[list[Point], list[Point]]:
    positives = sum(labels)
    negatives = len(labels) - positives
    if not positives or not negatives:
        raise ValueError("Для ROC и PR в тестовой выборке нужны оба класса")

    ranked = sorted(zip(scores, labels, strict=True), key=lambda item: -item[0])
    roc, pr = [(0.0, 0.0)], [(0.0, 1.0)]
    tp = fp = 0
    for _, tied in groupby(ranked, key=lambda item: item[0]):
        # Объекты с одинаковой оценкой меняют класс одновременно.
        for _, target in tied:
            tp += target
            fp += 1 - target
        recall = tp / positives
        roc.append((fp / negatives, recall))
        pr.append((recall, tp / (tp + fp)))
    return roc, pr


def trapezoid_area(points):
    return sum(
        (x1 - x0) * (y0 + y1) / 2
        for (x0, y0), (x1, y1) in zip(points, points[1:])
    )


def tree_size(node):
    if node.feature is None:
        return 1, 1, 0, 0

    sizes = [tree_size(child) for child in node.children.values()]
    return (
        1 + sum(size[0] for size in sizes),
        sum(size[1] for size in sizes),
        1 + max(size[2] for size in sizes),
        max(len(node.children), *(size[3] for size in sizes)),
    )


def main():
    rows = load_data()
    chosen = tuple(Random(SEED).sample(range(len(FEATURES)), isqrt(len(FEATURES))))
    train, test = stratified_split(rows)
    tree = build_tree(train, chosen)
    labels = [target for _, target in test]
    scores = [predict_score(tree, values) for values, _ in test]
    tn, fp, fn, tp = confusion(labels, scores)
    accuracy, precision, recall = classification_metrics(tn, fp, fn, tp)
    roc, pr = threshold_curves(labels, scores)
    size, leaves, depth, fanout = tree_size(tree)

    print(f"Объекты: {len(rows)}, признаки: {len(FEATURES)}")
    print(f"Классы e/p: {len(rows) - sum(target for _, target in rows)}/{sum(target for _, target in rows)}")
    missing = Counter(FEATURES[i] for values, _ in rows for i, value in enumerate(values) if value == "?")
    print("Пропуски по признакам:", dict(missing))
    print("Отобранные признаки:", ", ".join(FEATURES[i] for i in chosen))
    for title, subset in (("Обучение", train), ("Тест", test)):
        positive_count = sum(target for _, target in subset)
        print(f"{title}: {len(subset)} (e={len(subset) - positive_count}, p={positive_count})")

    print(f"Дерево: {size} узлов, {leaves} листьев, глубина {depth}, максимум ветвей {fanout}")
    if tree.feature is not None:
        print(f"Корень: {FEATURES[tree.feature]}, прирост {tree.gain:.6f}")
        for value, child in tree.children.items():
            decision = FEATURES[child.feature] if child.feature is not None else "лист"
            print(f"  {value}: n={child.total}, p={child.positives}, следующий шаг: {decision}")

    print("\nМатрица ошибок (строки — факт, столбцы — прогноз, порядок e/p):")
    print(f"  {tn:4} {fp:4}\n  {fn:4} {tp:4}")
    print(f"Accuracy:  {accuracy:.6f}")
    print(f"Precision: {precision:.6f}")
    print(f"Recall:    {recall:.6f}")
    print(f"ROC AUC:   {trapezoid_area(roc):.6f}")
    print(f"PR AUC:    {trapezoid_area(pr):.6f}")
    print(f"Доля p:    {sum(labels) / len(labels):.6f}")


if __name__ == "__main__":
    main()

