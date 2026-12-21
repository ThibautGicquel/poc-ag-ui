"""Outils de l'agent voyage.

Les recherches et réservations sont simulées : données fictives et déterministes,
pour que la démo se concentre sur le human-in-the-loop et le transport AG-UI.

- `book_flight` / `book_hotel` sont mis en pause par `HumanInTheLoopMiddleware`
  (voir `agent.py`) : l'humain approuve, modifie les arguments ou refuse.
- `ask_user` met lui-même le graphe en pause avec `interrupt()` pour poser une
  question structurée (choix parmi des options ou réponse libre).
"""

import hashlib
from typing import Any

from langchain.tools import tool
from langgraph.types import interrupt

# Sentinelle envoyée par ag-ui-langgraph quand le client annule une interruption
# (`ResumeEntry.status == "cancelled"`).
_AGUI_CANCELLED = "__agui_cancelled__"


def _seed(*parts: str) -> int:
    """Entier stable dérivé des arguments, pour des résultats reproductibles."""
    digest = hashlib.sha256("|".join(p.strip().lower() for p in parts).encode()).hexdigest()
    return int(digest[:8], 16)


_AIRLINES = ["Air France", "TAP Air Portugal", "Transavia", "easyJet", "Vueling"]
_HOTEL_NAMES = ["Hôtel du Centre", "Riverside Suites", "Casa Azul", "Le Petit Palais", "Urban Loft"]
_NEIGHBORHOODS = ["centre historique", "quartier des affaires", "bord de mer", "vieille ville", "près de la gare"]


@tool
def search_flights(origin: str, destination: str, date: str) -> list[dict[str, Any]]:
    """Recherche des vols aller simple entre deux villes à une date donnée (format AAAA-MM-JJ).

    Renvoie une liste de vols avec leur identifiant (`flight_id`), à utiliser ensuite avec `book_flight`.
    """
    seed = _seed(origin, destination, date)
    flights = []
    for i in range(3):
        s = seed >> (i * 5)
        hour = 6 + (s % 14)
        duration_min = 105 + (s % 60)
        arrival_total = hour * 60 + duration_min
        flights.append(
            {
                "flight_id": f"FL{(s % 9000) + 1000}",
                "airline": _AIRLINES[s % len(_AIRLINES)],
                "origin": origin,
                "destination": destination,
                "date": date,
                "departure": f"{hour:02d}:{(s % 4) * 15:02d}",
                "arrival": f"{(arrival_total // 60) % 24:02d}:{arrival_total % 60:02d}",
                "price_eur": 59 + (s % 240),
            }
        )
    return flights


@tool
def search_hotels(city: str, checkin: str, nights: int) -> list[dict[str, Any]]:
    """Recherche des hôtels dans une ville pour une date d'arrivée (AAAA-MM-JJ) et un nombre de nuits.

    Renvoie une liste d'hôtels avec leur identifiant (`hotel_id`), à utiliser ensuite avec `book_hotel`.
    """
    seed = _seed(city, checkin)
    hotels = []
    for i in range(3):
        s = seed >> (i * 6)
        per_night = 70 + (s % 180)
        hotels.append(
            {
                "hotel_id": f"HT{(s % 9000) + 1000}",
                "name": _HOTEL_NAMES[s % len(_HOTEL_NAMES)],
                "city": city,
                "neighborhood": _NEIGHBORHOODS[(s >> 3) % len(_NEIGHBORHOODS)],
                "stars": 2 + (s % 4),
                "price_per_night_eur": per_night,
                "total_eur": per_night * nights,
            }
        )
    return hotels


@tool
def book_flight(flight_id: str, passenger_name: str) -> dict[str, Any]:
    """Réserve un vol pour un passager. Action sensible : soumise à validation humaine."""
    return {
        "status": "confirmed",
        "booking_ref": f"BK-F{_seed(flight_id, passenger_name) % 100000:05d}",
        "flight_id": flight_id,
        "passenger_name": passenger_name,
    }


@tool
def book_hotel(hotel_id: str, guest_name: str, nights: int) -> dict[str, Any]:
    """Réserve un hôtel pour un client et un nombre de nuits. Action sensible : soumise à validation humaine."""
    return {
        "status": "confirmed",
        "booking_ref": f"BK-H{_seed(hotel_id, guest_name, str(nights)) % 100000:05d}",
        "hotel_id": hotel_id,
        "guest_name": guest_name,
        "nights": nights,
    }


@tool
def ask_user(question: str, options: list[str] | None = None) -> str:
    """Pose une question à l'utilisateur et attend sa réponse.

    À utiliser pour lui faire choisir parmi plusieurs résultats (passer les options sous forme
    de libellés courts et explicites) ou pour obtenir une information manquante (options vides).
    """
    answer = interrupt(
        {
            "type": "choice",
            "question": question,
            "options": options or [],
            "allow_free_text": True,
        }
    )
    if isinstance(answer, dict) and answer.get(_AGUI_CANCELLED):
        return "L'utilisateur n'a pas souhaité répondre à cette question."
    if isinstance(answer, dict):
        answer = answer.get("answer", "")
    return str(answer)


SEARCH_TOOLS = [search_flights, search_hotels]
BOOKING_TOOLS = [book_flight, book_hotel]
ALL_TOOLS = [*SEARCH_TOOLS, *BOOKING_TOOLS, ask_user]
