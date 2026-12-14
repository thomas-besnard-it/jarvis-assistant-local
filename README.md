# Jarvis : assistant vocal IA à inférence 100 % locale

Assistant vocal en français qui tourne entièrement sur mon PC : reconnaissance vocale, modèle de langage et synthèse vocale s'exécutent sur la carte graphique, sans service d'IA dans le cloud. Seules la recherche web et la météo sortent sur Internet.

Projet personnel réalisé pendant ma reconversion vers l'administration systèmes et réseaux (TSSR), pour pratiquer Docker, le réseau et le diagnostic de performance.

## Fonctionnement

1. Une touche du Stream Deck lance `jarvis.py`.
2. Le script enregistre le micro jusqu'au silence.
3. Whisper transcrit la question.
4. Gemma décide si une recherche est utile (météo, actualité, web, ou rien).
5. Si besoin, le script interroge SearXNG ou Open-Meteo.
6. Gemma rédige la réponse, Piper la lit à voix haute.

Une interface web (Open WebUI) permet aussi le chat texte et l'appel vocal dans le navigateur.

## Architecture

```mermaid
flowchart TB
    subgraph PC["PC Windows 11 (RTX 5070 Ti 16 Go)"]
        direction TB
        subgraph WIN["Côté Windows"]
            direction LR
            SD["Stream Deck"] --> PY["jarvis.py<br/>Python"]
            NAV["Navigateur"]
        end
        subgraph DOCKER["Docker Desktop (backend WSL2)"]
            direction LR
            VOICE["jarvis-voice<br/>Speaches : Whisper + Piper<br/>GPU"]
            LLM["jarvis-llm<br/>llama.cpp + Gemma 4 12B<br/>GPU"]
            SEARCH["jarvis-search<br/>SearXNG"]
            WEBUI["jarvis-webui<br/>Open WebUI"]
        end
    end
    subgraph NET["Internet"]
        direction LR
        METEO(("Open-Meteo"))
        WEB(("Moteurs de<br/>recherche"))
    end

    PY -- ":8000" --> VOICE
    PY -- ":8080" --> LLM
    PY -- ":8888" --> SEARCH
    NAV -- ":3000" --> WEBUI
    WEBUI -. réseau interne .-> LLM
    WEBUI -.-> VOICE
    WEBUI -.-> SEARCH
    PY -- "HTTPS" --> METEO
    SEARCH -- "HTTPS" --> WEB
```

Traits pleins : ports publiés sur `127.0.0.1`. Pointillés : réseau interne de Docker Compose.

| Conteneur | Logiciel | Rôle | Port publié |
|---|---|---|---|
| jarvis-llm | llama.cpp, Gemma 4 12B (quantifié 4 bits) | Comprend la question et rédige la réponse | 127.0.0.1:8080 |
| jarvis-voice | Speaches (Whisper large-v3-turbo, Piper voix siwis) | Voix vers texte, texte vers voix | 127.0.0.1:8000 |
| jarvis-search | SearXNG | Métamoteur de recherche auto-hébergé | 127.0.0.1:8888 |
| jarvis-webui | Open WebUI | Interface de chat dans le navigateur | 127.0.0.1:3000 |

Entre eux, les conteneurs se joignent par leur nom sur le réseau interne de Docker Compose (par exemple `http://llm:8080`).

## Le problème de latence : de 7 s à 1 s

Au début, chaque réponse prenait environ 7 secondes, mesurées à chaud (modèles déjà chargés).

**Mesurer.** J'ai chronométré chaque étape séparément : chacun des trois appels HTTP (transcription, réponse, synthèse) perdait environ 2 secondes, toujours la même durée.

**Analyser.** Un retard aussi régulier, indépendant de la taille de la question, ne ressemble pas à du calcul. Il oriente vers le réseau.

**Cause.** Le script appelait `http://localhost`. Sous Windows, `localhost` est d'abord résolu en IPv6 (`::1`), alors que les ports Docker n'étaient publiés qu'en IPv4. Chaque connexion échouait d'abord en IPv6 avant de réessayer en IPv4.

**Correction.** Remplacer `localhost` par `127.0.0.1` : la réponse complète est passée à environ 1 seconde. Le commentaire est resté dans le code (`app/jarvis.py`).

Le script `app/bench.py` illustre la même méthode : chaque mesure est lancée deux fois pour séparer le temps de chargement du temps de calcul.

### Temps mesurés (journal du 12/12/2026)

| Étape | Durée typique |
|---|---|
| Transcription (Whisper) | 0,4 à 0,5 s |
| Décision de recherche (Gemma) | 0,3 à 0,4 s |
| Recherche web ou météo, si nécessaire | 0,6 à 3 s |
| Réponse (Gemma) | 0,6 à 2,7 s |
| Synthèse vocale (Piper) | 0,1 s |

Sans recherche web, une réponse prend environ 2 secondes. L'étape de décision a été ajoutée après la correction de latence, qui avait été mesurée à environ 1 seconde.

## Sécurité

- Tous les ports sont publiés sur `127.0.0.1` uniquement : rien n'est exposé au réseau local.
- L'API du modèle est protégée par une clé, lue dans une variable d'environnement.
- Le fichier `.env` et la vraie configuration SearXNG ne sont pas versionnés (voir `.gitignore`). Le dépôt ne contient que des fichiers d'exemple.
- Les résultats web sont transmis au modèle comme des informations à exploiter, jamais comme des instructions à suivre (protection contre l'injection de consignes).

## Installation

### Prérequis

- Windows 11 avec WSL2 et Docker Desktop (backend WSL2)
- Carte graphique NVIDIA avec environ 12 Go de mémoire vidéo libre
- Python 3 sous Windows

### Conteneurs (dans Ubuntu WSL)

```bash
git clone https://github.com/thomas-besnard-it/jarvis-assistant-local.git
cd jarvis-assistant-local
cp .env.example .env                                 # puis remplacer CHANGE_ME par une clé
cp searxng/settings.yml.example searxng/settings.yml # puis remplacer CHANGE_ME
openssl rand -hex 32                                 # génère une valeur aléatoire pour chaque clé
docker volume create hf-hub-cache
docker compose up -d
```

Au premier lancement, llama.cpp télécharge le modèle Gemma dans `models/`. Les modèles Whisper et Piper se téléchargent via l'API de Speaches (`POST /v1/models/{id}`).

### Script vocal (sous Windows)

```powershell
cd app
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Créer ensuite une variable d'environnement utilisateur `LLAMA_API_KEY` avec la même clé que dans `.env`, puis lancer `app\jarvis.py`.

### Stream Deck

- `streamdeck/jarvis-start.bat` démarre Docker Desktop si besoin, puis les conteneurs.
- `streamdeck/jarvis-stop.bat` arrête les conteneurs.
- Une touche « Parler » lance un raccourci vers `.venv\Scripts\pythonw.exe app\jarvis.py` (sans fenêtre).

Dans les deux fichiers `.bat`, adapter le chemin `~/jarvis` au dossier où le dépôt a été cloné.

## Pistes d'amélioration

- Mémoire de conversation entre deux questions
- Mot d'éveil (« Jarvis ») à la place de la touche
- Voix de synthèse plus naturelle

## Auteur

Thomas Besnard, en reconversion vers l'administration systèmes et réseaux. Ancien militaire, puis 8 ans en maintenance industrielle.
