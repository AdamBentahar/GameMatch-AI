# GameMatch AI — REST API Contract

Base URL: `/api/v1`
Interactive Swagger Docs: `/api/v1/docs`

---

## 1. Authentication (`/auth`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/signup` | Register new user account | No |
| `POST` | `/auth/login` | Authenticate with email & password | No |
| `POST` | `/auth/refresh` | Exchange refresh token for new access token | No |
| `GET` | `/auth/me` | Retrieve authenticated user profile | Yes (Bearer) |

---

## 2. Games Catalog (`/games`)

| Method | Endpoint | Description | Query Parameters |
| :--- | :--- | :--- | :--- |
| `GET` | `/games/search` | Search & filter games | `q`, `genres`, `platforms`, `max_price`, `page`, `page_size` |
| `GET` | `/games/trending` | Get top trending games | `limit` (default: 8) |
| `GET` | `/games/{id_or_slug}` | Retrieve single game details | — |

---

## 3. Ratings (`/ratings`)

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `POST` | `/ratings` | Submit or update a single game rating | Yes |
| `POST` | `/ratings/batch` | Batch submit ratings (Onboarding) | Yes |
| `GET` | `/ratings` | Get all rated games for authenticated user | Yes |
| `DELETE`| `/ratings/{game_id}` | Delete rating & trigger vector recomputation | Yes |

---

## 4. Recommendations (`/recommendations`)

| Method | Endpoint | Description | Query Parameters |
| :--- | :--- | :--- | :--- |
| `GET` | `/recommendations` | Get personalized recommendations | `platforms`, `genres`, `max_content_rating`, `max_price`, `limit` |
| `GET` | `/recommendations/{game_id}/explain` | Get deterministic & AI explanation | `spoilers` (bool), `tone` ('balanced', 'concise', 'in_depth') |
| `POST` | `/recommendations/{id}/feedback` | Submit feedback (helpful / not_interested) | — |

---

## 5. Comparison & Profile (`/compare`, `/profile`, `/wishlist`, `/health`)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/compare` | Compare 2-4 games across all 11 dimensions |
| `GET` | `/profile/taste-profile` | Get user 11-D radar spectrum & archetype |
| `PUT` | `/profile/preferences` | Update custom dimension weights |
| `GET` | `/wishlist` | Get user wishlist |
| `POST` | `/wishlist/{game_id}` | Add game to wishlist |
| `DELETE`| `/wishlist/{game_id}` | Remove game from wishlist |
| `GET` | `/health` | Service health status & vector version |
