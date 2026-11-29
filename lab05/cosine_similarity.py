import argparse
import csv
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: List[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def remove_html_tags(value: str) -> str:
    parser = HTMLTextExtractor()
    parser.feed(value)
    return " ".join(" ".join(parser.parts).split())


def load_products(dataset_path: Path) -> List[Dict[str, str]]:
    with dataset_path.open(encoding="utf-8") as dataset_file:
        products = json.load(dataset_file)

    if not isinstance(products, list):
        raise ValueError("Dataset-ul JSON trebuie sa contina o lista de produse.")

    unique_products: Dict[str, Dict[str, str]] = {}
    for row_number, product in enumerate(products, start=1):
        if not isinstance(product, dict):
            raise ValueError(f"Inregistrarea {row_number} nu este un obiect JSON.")

        product_id = str(product.get("sku") or "").strip()
        name = str(product.get("name") or "").strip()
        description = remove_html_tags(str(product.get("description") or ""))
        if not product_id or not name or not description:
            raise ValueError(
                f"Inregistrarea {row_number} trebuie sa contina sku, name si description."
            )

        normalized = {
            "sku": product_id,
            "name": name,
            "text": f"{name}. {description}",
        }
        existing = unique_products.get(product_id)
        if existing and existing != normalized:
            raise ValueError(
                f"SKU-ul {product_id!r} apare cu date diferite in dataset."
            )
        unique_products[product_id] = normalized

    if len(unique_products) < 2:
        raise ValueError("Dataset-ul trebuie sa contina cel putin doua produse unice.")
    return list(unique_products.values())


def save_similarity_matrix(
    output_path: Path, product_ids: List[str], similarities
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as output_file:
        writer = csv.writer(output_file)
        writer.writerow(["sku"] + product_ids)
        for product_id, scores in zip(product_ids, similarities):
            writer.writerow(
                [product_id] + [f"{score:.6f}" for score in scores]
            )


def main() -> int:
    lab_directory = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Calculeaza cosine similarity pentru descrierile produselor Tesco."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=lab_directory / "tesco_sample.json",
        help="Calea catre dataset-ul JSON Tesco.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=lab_directory / "similarity_matrix.csv",
        help="Calea unde va fi salvata matricea de similaritate.",
    )
    args = parser.parse_args()

    try:
        products = load_products(args.dataset)
        product_ids = [product["sku"] for product in products]
        product_texts = [product["text"] for product in products]

        vectorizer = TfidfVectorizer(stop_words="english")
        tfidf_matrix = vectorizer.fit_transform(product_texts)
        similarities = cosine_similarity(tfidf_matrix)
        save_similarity_matrix(args.output, product_ids, similarities)

        best_score = -1.0
        best_pair: Tuple[int, int] = (0, 1)
        for left in range(len(products)):
            for right in range(left + 1, len(products)):
                if similarities[left, right] > best_score:
                    best_score = float(similarities[left, right])
                    best_pair = (left, right)

        left, right = best_pair
        print(f"Produse unice analizate: {len(products)}")
        print(f"Termeni TF-IDF: {len(vectorizer.get_feature_names_out())}")
        print(
            "Perechea cea mai asemanatoare: "
            f"{products[left]['name']} (SKU {product_ids[left]}) - "
            f"{products[right]['name']} (SKU {product_ids[right]}), "
            f"similaritate cosine = {best_score:.4f}"
        )
        print(f"Matricea completa a fost salvata in: {args.output}")
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Eroare: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
