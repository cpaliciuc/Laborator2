# Laboratorul 6 - Interactiuni si recomandari Recombee

Scriptul `recombee_interactions.py` foloseste catalogul muzical din
`../dataset.csv` si credentialele deja configurate in `../.env`.

La rulare, scriptul:

- incarca ID-urile unice din coloana `track_id` (6.719 item-uri in datasetul
  curent);
- defineste proprietatea `name` pentru utilizatori si salveaza nume pentru cei
  20 de utilizatori sintetici si pentru `demo_user` (de exemplu,
  `user_001` -> `Ana Popescu`, `demo_user` -> `Demo User`);
- creeaza 3 vizualizari pentru `demo_user` pe cele mai populare melodii din
  genul `pop-film`, apoi genereaza inca 150 de interactiuni pentru utilizatorii
  `user_001`-`user_020` si `demo_user`;
- trimite cele 153 de interactiuni `AddDetailView` in loturi de maximum 100,
  folosind `cascade_create=True`;
- cere 5 recomandari pentru `demo_user` cu proprietatile item-urilor incluse
  in raspuns.

## Rezultate obtinute

Scriptul a trimis cu succes 153 de interactiuni `AddDetailView` in doua loturi
(100 si 53), apoi a returnat urmatoarele recomandari pentru `demo_user`:

| Nr. | Melodie | `itemId` | Gen |
| --- | --- | --- | --- |
| 1 | Tharangini (From "Cobra (Telugu)") | `0okgxWuKUEAo5fe3WXmFUw` | pop-film |
| 2 | La Casita de Mis Viejos (with Armando Pontier y su Orquesta) | `2ViHHrrPlRdQhcZ6slsxiy` | tango |
| 3 | Rakita Rakita Rakita (From "Jagame Thandhiram") | `2oNRoniEFnPdaCfkOQ9m0C` | pop-film |
| 4 | Takkunu Takkunu - From "Mr. Local" | `4FL8i7miD18FuMN08XGKcM` | hip-hop |
| 5 | Life of Pandu (From "Thiru") | `5YlZvHLveTeFWrVoI1F6tQ` | indie |

Recomandarile au fost cerute cu `return_properties=True`; raspunsul API a
inclus si proprietatile fiecarui item.
