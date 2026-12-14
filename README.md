# Jarvis : assistant vocal IA à inférence 100 % locale

![Docker](https://img.shields.io/badge/Docker_Compose-4_conteneurs-2496ED?logo=docker&logoColor=white)
![GPU](https://img.shields.io/badge/GPU-NVIDIA_CUDA-76B900?logo=nvidia&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![Licence](https://img.shields.io/badge/licence-MIT-green)

Assistant vocal en français qui tourne entièrement sur mon PC : la reconnaissance vocale (Whisper), le modèle de langage (Gemma) et la synthèse vocale (Piper) s'exécutent en local, sans service d'IA dans le cloud. Whisper et Gemma tournent sur la carte graphique. En fonctionnement, seules la recherche web et la météo sortent sur Internet (en dehors du téléchargement initial des images et des modèles).

Projet personnel réalisé pendant ma reconversion vers l'administration systèmes et réseaux (TSSR), pour pratiquer Docker, le réseau et le diagnostic de performance.

<!-- Démo à ajouter ici : GIF ou vidéo de 10 à 20 secondes (touche, question, réponse vocale) -->

## En bref

- **4 conteneurs Docker** orchestrés avec Docker Compose, dont 2 accélérés par le GPU
- **De 7 s à 1 s par réponse** grâce à un diagnostic réseau (IPv4 / IPv6)
- **Aucun port exposé** au réseau local : tout est publié sur `127.0.0.1`

## Fonctionnement

1. Une touche du Stream Deck lance `jarvis.py`.
2. Le script enregistre le micro jusqu'au silence.
3. Whisper transcrit la question.
4. Gemma décide si une recherche est utile (météo, actualité, web ou rien).
5. Si besoin, le script interroge SearXNG ou Open-Meteo.
6. Gemma rédige la réponse, Piper la lit à voix haute.

Une interface web (Open WebUI) permet aussi le chat texte et l'appel vocal dans le navigateur. Sa liaison avec la voix (Speaches) et la recherche (SearXNG) est réglée dans son interface d'administration, par le réseau interne de Docker Compose.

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

Traits pleins avec un port : ports publiés sur `127.0.0.1`. Traits pleins HTTPS : sorties vers Internet. Pointillés : réseau interne de Docker Compose.

| Conteneur | Logiciel | Rôle | Port publié |
|---|---|---|---|
| `jarvis-llm` | llama.cpp, Gemma 4 12B (quantifié 4 bits) | Comprend la question et rédige la réponse | `127.0.0.1:8080` |
| `jarvis-voice` | Speaches (Whisper large-v3-turbo, Piper voix siwis) | Voix vers texte, texte vers voix | `127.0.0.1:8000` |
| `jarvis-search` | SearXNG | Métamoteur de recherche auto-hébergé | `127.0.0.1:8888` |
| `jarvis-webui` | Open WebUI | Interface de chat dans le navigateur | `127.0.0.1:3000` |

Entre eux, les conteneurs se joignent par leur nom sur le réseau interne de Docker Compose (par exemple `http://llm:8080`).

## Le problème de latence : de 7 s à 1 s

Au début, chaque réponse prenait environ 7 secondes, mesurées à chaud (modèles déjà chargés).

**1. Mesurer.** J'ai chronométré chaque étape séparément : chacun des trois appels HTTP (transcription, réponse, synthèse) perdait environ 2 secondes, toujours la même durée.

**2. Analyser.** Un retard aussi régulier, indépendant de la taille de la question, ne ressemble pas à du calcul. Il oriente vers le réseau.

**3. Trouver la cause.** Le script appelait `http://localhost`. Sous Windows, `localhost` est d'abord résolu en IPv6 (`::1`), alors que les ports Docker n'étaient publiés qu'en IPv4. Chaque connexion échouait d'abord en IPv6 avant de réessayer en IPv4.

**4. Corriger.** Remplacer `localhost` par `127.0.0.1` : la réponse complète est passée à environ 1 seconde. Un commentaire explique ce choix dans le code (`app/jarvis.py`).

Le script `app/bench.py` illustre la même méthode : il mesure la synthèse vocale (2 essais par format) et la transcription (3 essais), pour séparer le temps de chargement du temps de calcul.

### Temps mesurés (journal du 12/12/2026)

| Étape | Durée typique |
|---|---|
| Transcription (Whisper) | 0,4 à 0,5 s |
| Décision de recherche (Gemma) | 0,3 à 0,4 s |
| Recherche web ou météo, si nécessaire | 0,6 à 3 s |
| Réponse (Gemma) | 0,6 à 2,7 s |
| Synthèse vocale (Piper) | 0,1 s |

Juste après la correction, une réponse prenait environ 1 seconde. Une étape de décision (faut-il chercher sur le web ?) a été ajoutée ensuite : sans recherche web, une réponse prend aujourd'hui environ 2 secondes.

## Sécurité

- Tous les ports sont publiés sur `127.0.0.1` uniquement : rien n'est exposé au réseau local.
- L'API du modèle est protégée par une clé, lue dans une variable d'environnement.
- Le fichier `.env` et la vraie configuration SearXNG ne sont pas versionnés (voir `.gitignore`). Le dépôt ne contient que des fichiers d'exemple.
- Les résultats web sont présentés au modèle comme des données à exploiter et non comme des consignes, ce qui limite le risque d'injection de consignes sans l'éliminer.

## Ce que j'ai appris

- **Réseau :** sous Windows, `localhost` et `127.0.0.1` ne sont pas équivalents. Une connexion IPv6 refusée coûte du temps avant le repli en IPv4.
- **Docker :** réseau interne de Compose, résolution par nom de service, ports publiés sur une seule interface, accès au GPU depuis un conteneur.
- **Méthode :** mesurer chaque étape avant de corriger, et séparer le temps de chargement du temps de calcul.

## Installation

### Prérequis

- Windows 11 avec WSL2 (distribution Ubuntu) et Docker Desktop (backend WSL2)
- Carte graphique NVIDIA avec un pilote à jour et environ 12 Go de mémoire vidéo libre
- Python 3.14 sous Windows

### 1. Conteneurs (dans Ubuntu WSL)

Le dépôt est cloné dans `~/jarvis`, le dossier utilisé par les scripts du Stream Deck.

```bash
git clone https://github.com/thomas-besnard-it/jarvis-assistant-local.git ~/jarvis
cd ~/jarvis
openssl rand -hex 32                                 # à lancer deux fois : une clé pour .env, une pour settings.yml
cp .env.example .env                                 # puis remplacer CHANGE_ME par une clé générée
cp searxng/settings.yml.example searxng/settings.yml # puis remplacer CHANGE_ME
docker volume create hf-hub-cache
docker compose up -d
docker compose ps                                    # les 4 conteneurs doivent être démarrés
```

Au premier lancement, llama.cpp télécharge le modèle Gemma dans `models/`. Les modèles Whisper et Piper se téléchargent via l'API de Speaches (`POST /v1/models/{id}`), avant le premier usage du script. Les identifiants utilisés par `app/jarvis.py` sont `deepdml/faster-whisper-large-v3-turbo-ct2` et `speaches-ai/piper-fr_FR-siwis-medium`.

### 2. Script vocal (sous Windows)

Le script tourne côté Windows, dans un dossier à part (par exemple `C:\Users\<utilisateur>\jarvis-app`). Copier dans ce dossier le contenu du dossier `app` du dépôt, puis, depuis ce dossier :

```powershell
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Créer ensuite une variable d'environnement utilisateur Windows `LLAMA_API_KEY` avec la même clé que dans `.env`, puis tester avec `.venv\Scripts\python.exe jarvis.py`.

### 3. Stream Deck

- `streamdeck/jarvis-start.bat` démarre Docker Desktop si besoin, puis les conteneurs.
- `streamdeck/jarvis-stop.bat` arrête les conteneurs.
- Une touche « Parler » ouvre un raccourci Windows dont la cible est `C:\Users\<utilisateur>\jarvis-app\.venv\Scripts\pythonw.exe C:\Users\<utilisateur>\jarvis-app\jarvis.py` (`pythonw` lance le script sans fenêtre).

Les deux fichiers `.bat` passent par `wsl.exe -d Ubuntu` et supposent que le dépôt est cloné dans `~/jarvis`, comme à l'étape 1. `jarvis-start.bat` cherche Docker Desktop dans `%LOCALAPPDATA%\Programs\DockerDesktop` : adapter ce chemin si Docker Desktop est installé ailleurs.

## Structure du dépôt

```text
jarvis/
├── README.md
├── LICENSE
├── .gitignore                    # exclut .env, settings.yml, models/ et les journaux
├── compose.yaml                  # les 4 services Docker
├── .env.example                  # modèle du fichier de clés
├── app/
│   ├── jarvis.py                 # script vocal
│   ├── bench.py                  # mesure des temps de réponse
│   └── requirements.txt
├── searxng/
│   └── settings.yml.example
└── streamdeck/
    ├── jarvis-start.bat
    └── jarvis-stop.bat
```

## Pistes d'amélioration

- Mémoire de conversation entre deux questions
- Mot d'éveil (« Jarvis ») à la place de la touche
- Voix de synthèse plus naturelle

## Auteur

**Thomas Besnard**, en reconversion vers l'administration systèmes et réseaux. Ancien militaire, puis 8 ans en maintenance industrielle. Titre professionnel TIP obtenu, stage DevOps chez Carrefour SI.

En recherche d'alternance TSSR (formation à distance avec l'ENI), Strasbourg, Haguenau et environs : [LinkedIn](https://www.linkedin.com/in/besnard-thomas).

## Licence

Ce projet est distribué sous licence MIT (voir le fichier [LICENSE](LICENSE)).
