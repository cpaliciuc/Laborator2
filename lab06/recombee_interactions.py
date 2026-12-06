import argparse
import os
import random
from pathlib import Path

import dotenv
import pandas as pd
from recombee_api_client.api_client import RecombeeClient, Region
from recombee_api_client.api_requests import (
    AddDetailView,
    AddUserProperty,
    Batch,
    ListUserProperties,
    RecommendItemsToUser,
    SetUserValues,
)
from recombee_api_client.exceptions import APIException


PROJECT_DIR = Path(__file__).resolve().parent
LABORATOR_DIR = PROJECT_DIR.parent
dotenv.load_dotenv(LABORATOR_DIR / ".env")

DB_NAME = os.getenv("DB_NAME")
PRIVATE_TOKEN = os.getenv("PRIVATE_TOKEN")
REGION_NAME = os.getenv("REGION", "").strip().upper().replace("-", "_")
PATH_DATASET = LABORATOR_DIR / "dataset.csv"

ITEM_ID_COLUMN = "track_id"
DEMO_GENRE = "pop-film"
NUM_USERS = 20
NUM_RANDOM_INTERACTIONS = 150
DEMO_USER_ID = "demo_user"
USER_NAME_PROPERTY = "name"
USER_NAMES = (
    "Ana Popescu",
    "Mihai Ionescu",
    "Elena Dumitru",
    "Andrei Stan",
    "Ioana Radu",
    "Vlad Marin",
    "Maria Dobre",
    "Alexandru Pavel",
    "Teodora Ilie",
    "Stefan Matei",
    "Daria Tudor",
    "Radu Georgescu",
    "Irina Stoica",
    "David Munteanu",
    "Bianca Enache",
    "Cristian Barbu",
    "Gabriela Florea",
    "Paul Diaconu",
    "Denisa Neagu",
    "Sorin Preda",
)
BATCH_SIZE = 100
RANDOM_SEED = 42


def create_client() -> RecombeeClient:
    """Configureaza clientul Recombee din fisierul .env al laboratorului."""
    if not DB_NAME or not PRIVATE_TOKEN:
        raise ValueError(
            "DB_NAME si PRIVATE_TOKEN trebuie definite in Laborator2/.env."
        )

    try:
        region = Region[REGION_NAME] if REGION_NAME else None
    except KeyError as error:
        accepted_regions = ", ".join(
            value.name.lower().replace("_", "-") for value in Region
        )
        raise ValueError(
            f"Regiune Recombee invalida: '{REGION_NAME}'. "
            f"Folositi una dintre: {accepted_regions}."
        ) from error

    return RecombeeClient(DB_NAME, PRIVATE_TOKEN, region=region)


def load_items() -> pd.DataFrame:
    """Incarca item-urile unice si verifica informatiile necesare laboratorului."""
    if not PATH_DATASET.exists():
        raise FileNotFoundError(f"Datasetul nu a fost gasit: {PATH_DATASET}")

    items = pd.read_csv(PATH_DATASET)
    required_columns = {ITEM_ID_COLUMN, "track_genre", "popularity", "track_name"}
    missing_columns = required_columns.difference(items.columns)
    if missing_columns:
        raise ValueError(
            f"Lipsesc coloanele necesare din dataset: {sorted(missing_columns)}"
        )

    items = items.dropna(subset=[ITEM_ID_COLUMN, "track_genre", "popularity"])
    items[ITEM_ID_COLUMN] = items[ITEM_ID_COLUMN].astype(str).str.strip()
    items = items.loc[items[ITEM_ID_COLUMN] != ""]
    items = items.drop_duplicates(subset=[ITEM_ID_COLUMN], keep="first")

    if items.empty:
        raise ValueError("Nu s-au gasit item_id-uri valide in dataset.")

    print(f"Item-uri unice incarcate din dataset: {len(items)}.")
    return items.reset_index(drop=True)


def generate_interactions(items: pd.DataFrame) -> list[tuple[str, str]]:
    """Genereaza vizualizari sintetice si cateva vizualizari pentru demo_user."""
    demo_items = (
        items.loc[items["track_genre"] == DEMO_GENRE]
        .sort_values("popularity", ascending=False, kind="stable")
        .head(3)
    )
    if len(demo_items) < 3:
        raise ValueError(
            f"Datasetul trebuie sa contina cel putin 3 item-uri din genul "
            f"'{DEMO_GENRE}' pentru utilizatorul demonstrativ."
        )

    demo_item_ids = demo_items[ITEM_ID_COLUMN].tolist()
    print(f"Item-uri demo din genul '{DEMO_GENRE}':")
    for _, item in demo_items.iterrows():
        print(f"  - {item['track_name']} (itemId={item[ITEM_ID_COLUMN]})")

    users = [f"user_{index:03d}" for index in range(1, NUM_USERS + 1)]
    users.append(DEMO_USER_ID)
    rng = random.Random(RANDOM_SEED)
    item_ids = items[ITEM_ID_COLUMN].tolist()

    interactions = [(DEMO_USER_ID, item_id) for item_id in demo_item_ids]
    interactions.extend(
        (rng.choice(users), rng.choice(item_ids))
        for _ in range(NUM_RANDOM_INTERACTIONS)
    )
    return interactions


def create_user_profiles() -> dict[str, str]:
    """Asociaza fiecarui utilizator sintetic un nume afisabil."""
    profiles = {
        f"user_{index:03d}": name
        for index, name in enumerate(USER_NAMES[:NUM_USERS], start=1)
    }
    if len(profiles) != NUM_USERS:
        raise ValueError(
            f"Sunt necesare {NUM_USERS} nume pentru utilizatorii sintetici."
        )
    profiles[DEMO_USER_ID] = "Demo User"
    return profiles


def ensure_user_name_property(client: RecombeeClient) -> None:
    """Asigura existenta proprietatii string folosita pentru numele utilizatorilor."""
    try:
        properties = client.send(ListUserProperties())
    except APIException as error:
        raise RuntimeError(
            f"Nu s-au putut obtine proprietatile utilizatorilor: {error}"
        ) from error

    name_property = next(
        (prop for prop in properties if prop.get("name") == USER_NAME_PROPERTY),
        None,
    )
    if name_property:
        if name_property.get("type") != "string":
            raise ValueError(
                f"Proprietatea '{USER_NAME_PROPERTY}' exista, dar nu este de tip "
                "'string'."
            )
        return

    try:
        client.send(AddUserProperty(USER_NAME_PROPERTY, "string"))
    except APIException as error:
        raise RuntimeError(
            f"Nu s-a putut crea proprietatea '{USER_NAME_PROPERTY}': {error}"
        ) from error


def send_user_profiles(
    client: RecombeeClient, profiles: dict[str, str]
) -> None:
    """Salveaza numele utilizatorilor in Recombee intr-un singur lot."""
    requests = [
        SetUserValues(
            user_id,
            {USER_NAME_PROPERTY: name},
            cascade_create=True,
        )
        for user_id, name in profiles.items()
    ]
    try:
        client.send(Batch(requests))
    except APIException as error:
        raise RuntimeError(
            f"Trimiterea profilurilor celor {len(requests)} utilizatori a esuat: "
            f"{error}"
        ) from error
    print(f"Au fost salvate numele pentru {len(requests)} utilizatori.")


def send_detail_views(
    client: RecombeeClient, interactions: list[tuple[str, str]]
) -> None:
    """Trimite AddDetailView in loturi si raporteaza erorile API."""
    print(f"Se trimit {len(interactions)} interactiuni AddDetailView...")
    requests = []
    batch_number = 0

    for user_id, item_id in interactions:
        requests.append(AddDetailView(user_id, item_id, cascade_create=True))
        if len(requests) == BATCH_SIZE:
            batch_number += 1
            _send_batch(client, requests, batch_number)
            requests = []

    if requests:
        batch_number += 1
        _send_batch(client, requests, batch_number)

    print("Toate interactiunile AddDetailView au fost trimise cu succes.")


def _send_batch(
    client: RecombeeClient, requests: list[AddDetailView], batch_number: int
) -> None:
    try:
        client.send(Batch(requests))
    except APIException as error:
        raise RuntimeError(
            f"Trimiterea lotului {batch_number} ({len(requests)} interactiuni) "
            f"a esuat: {error}"
        ) from error
    print(f"Lotul {batch_number} trimis: {len(requests)} interactiuni.")


def get_recommendations_for_user(
    client: RecombeeClient, user_id: str, count: int = 5
) -> None:
    """Cere recomandari cu proprietatile item-urilor si le afiseaza."""
    try:
        response = client.send(
            RecommendItemsToUser(
                user_id,
                count,
                cascade_create=True,
                return_properties=True,
            )
        )
    except APIException as error:
        raise RuntimeError(
            f"Obtinerea recomandarilor pentru '{user_id}' a esuat: {error}"
        ) from error

    recommendations = response.get("recomms", [])
    if not recommendations:
        print(f"Recombee nu a returnat recomandari pentru '{user_id}'.")
        return

    print(f"\nRecomandari pentru '{user_id}':")
    for index, recommendation in enumerate(recommendations, start=1):
        item_id = recommendation.get("id")
        properties = recommendation.get("values", {})
        print(f"  {index}. itemId={item_id} | proprietati={properties}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Trimite profiluri de utilizatori, interactiuni si recomandari."
    )
    parser.add_argument(
        "--profiles-only",
        action="store_true",
        help="Actualizeaza numele utilizatorilor fara a retrimite interactiunile.",
    )
    args = parser.parse_args()

    client = create_client()
    user_profiles = create_user_profiles()
    ensure_user_name_property(client)
    send_user_profiles(client, user_profiles)

    if args.profiles_only:
        return

    items = load_items()
    interactions = generate_interactions(items)
    send_detail_views(client, interactions)
    get_recommendations_for_user(client, DEMO_USER_ID)


if __name__ == "__main__":
    main()
