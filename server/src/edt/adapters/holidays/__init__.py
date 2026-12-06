"""Sources des jours fériés (story 2.6) : un adaptateur ``HolidaySource`` par source.

- France : ``calendrier.api.gouv.fr`` (:mod:`.france`) ;
- Japon : CSV du Cabinet Office (:mod:`.japan`) ;
- tous les pays, et repli : python-holidays (:mod:`.python_holidays`), embarquée, sans
  réseau.

Le registre (:mod:`.registry`) associe à chaque pays sa source officielle.
"""
